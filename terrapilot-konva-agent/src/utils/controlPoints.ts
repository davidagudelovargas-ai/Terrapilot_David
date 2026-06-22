import type {
  BackendControlPoint,
  ControlPointMode,
  DesignState,
  EditHandle,
  HiddenDependentPoint,
  Point,
} from '../types/designState'

export type ResolvedHandleMove = {
  positions: Map<string, Point>
  edits: Array<{ target: string; move_to_xy: [number, number] }>
}

const STRAIGHT_ANGLE_MIN = 170
const STRAIGHT_ANGLE_MAX = 190
const MATCH_TOLERANCE = 1e-4

const coordinateOf = (point: BackendControlPoint): Point => ({
  x: Number(point.coordinate[0]),
  y: Number(point.coordinate[1]),
})

const samePoint = (a: Point, b: Point, tolerance = 1e-6) =>
  Math.abs(a.x - b.x) <= tolerance && Math.abs(a.y - b.y) <= tolerance

const openRing = (points: Point[]): Point[] => {
  if (points.length > 1 && samePoint(points[0], points[points.length - 1])) {
    return points.slice(0, -1)
  }
  return points
}

export function vertexAngleDegrees(
  previous: Point,
  current: Point,
  next: Point,
): number {
  const ax = previous.x - current.x
  const ay = previous.y - current.y
  const bx = next.x - current.x
  const by = next.y - current.y
  const lengthA = Math.hypot(ax, ay)
  const lengthB = Math.hypot(bx, by)
  if (lengthA < 1e-8 || lengthB < 1e-8) return 180
  const cosine = Math.max(-1, Math.min(1, (ax * bx + ay * by) / (lengthA * lengthB)))
  return Math.acos(cosine) * 180 / Math.PI
}

export function nonCollinearVertexIndexes(points: Point[]): number[] {
  const ring = openRing(points)
  if (ring.length < 3) return ring.map((_, index) => index)
  return ring.flatMap((_, index) => {
    const angle = vertexAngleDegrees(
      ring[(index - 1 + ring.length) % ring.length],
      ring[index],
      ring[(index + 1) % ring.length],
    )
    return angle >= STRAIGHT_ANGLE_MIN && angle <= STRAIGHT_ANGLE_MAX
      ? []
      : [index]
  })
}

function availablePoints(design: DesignState): BackendControlPoint[] {
  const backend = design.building?.controlPoints ?? design.backend?.control_points
  if (backend?.length) return backend
  return design.footprint.map((point, index) => ({
    id: `local_outer_v${String(index + 1).padStart(2, '0')}`,
    coordinate: [point.x, point.y, 0],
    vertex_index: index,
    ring_kind: 'outer',
    point_type: 'outer_corner',
  }))
}

function ringControlPoints(
  all: BackendControlPoint[],
  ringKind: 'outer' | 'void',
  ringIndex = 0,
) {
  const matching = all.filter((point) => point.ring_kind === ringKind)
  if (ringKind === 'outer') return matching
  const ringId = `void${String(ringIndex + 1).padStart(2, '0')}`
  const exact = matching.filter((point) =>
    String(point.id).toLowerCase().includes(ringId))
  return exact.length ? exact : matching
}

function nearestControlPoint(
  point: Point,
  controlPoints: BackendControlPoint[],
): BackendControlPoint | undefined {
  return controlPoints.reduce<BackendControlPoint | undefined>((nearest, candidate) => {
    if (!nearest) return candidate
    const a = coordinateOf(nearest)
    const b = coordinateOf(candidate)
    return Math.hypot(b.x - point.x, b.y - point.y)
      < Math.hypot(a.x - point.x, a.y - point.y)
      ? candidate
      : nearest
  }, undefined)
}

function matchedRing(
  points: Point[],
  controls: BackendControlPoint[],
): BackendControlPoint[] | null {
  const matched = points.map((point) => nearestControlPoint(point, controls))
  if (matched.some((point) => !point)) return null
  const resolved = matched as BackendControlPoint[]
  const uniqueIds = new Set(resolved.map((point) => point.id))
  if (uniqueIds.size !== points.length) return null
  const safe = resolved.every((control, index) => {
    const coordinate = coordinateOf(control)
    return Math.hypot(
      coordinate.x - points[index].x,
      coordinate.y - points[index].y,
    ) <= MATCH_TOLERANCE
  })
  return safe ? resolved : null
}

function cyclicIndexes(start: number, end: number, length: number): number[] {
  const indexes: number[] = []
  let index = start
  while (index !== end) {
    index = (index + 1) % length
    if (index !== end) indexes.push(index)
    if (indexes.length > length) return []
  }
  return indexes
}

function edgeParameter(point: Point, start: Point, end: Point): number {
  const dx = end.x - start.x
  const dy = end.y - start.y
  const denominator = dx * dx + dy * dy
  if (denominator < 1e-10) return 0
  return ((point.x - start.x) * dx + (point.y - start.y) * dy) / denominator
}

function distanceFromEdge(point: Point, start: Point, end: Point): number {
  const t = edgeParameter(point, start, end)
  const projected = {
    x: start.x + t * (end.x - start.x),
    y: start.y + t * (end.y - start.y),
  }
  return Math.hypot(point.x - projected.x, point.y - projected.y)
}

function completeRingHandles(
  points: Point[],
  controls: BackendControlPoint[],
  ringKind: 'outer' | 'void',
): EditHandle[] {
  return points.map((position, index) => ({
    id: controls[index]?.id ?? `local_${ringKind}_v${index + 1}`,
    label: `V${index + 1}`,
    position,
    backendControlPointIds: [controls[index]?.id ?? `local_${ringKind}_v${index + 1}`],
    mode: nonCollinearVertexIndexes(points).includes(index) ? 'corner' : 'edge',
  }))
}

function ringCornerHandles(
  rawPoints: Point[],
  controls: BackendControlPoint[],
  ringKind: 'outer' | 'void',
): EditHandle[] {
  const points = openRing(rawPoints)
  const matched = matchedRing(points, controls)
  if (!matched) {
    // Unsafe to hide any point: expose the complete ring.
    return completeRingHandles(points, controls, ringKind)
  }

  const corners = nonCollinearVertexIndexes(points)
  if (corners.length < 3) {
    return completeRingHandles(points, matched, ringKind)
  }

  const segments = corners.map((startIndex, cornerPosition) => {
    const endIndex = corners[(cornerPosition + 1) % corners.length]
    const intermediateIndexes = cyclicIndexes(startIndex, endIndex, points.length)
    const start = points[startIndex]
    const end = points[endIndex]
    const safe = intermediateIndexes.every((index) => {
      const t = edgeParameter(points[index], start, end)
      return (
        t > -1e-6
        && t < 1 + 1e-6
        && distanceFromEdge(points[index], start, end) <= MATCH_TOLERANCE
      )
    })
    return { startIndex, endIndex, intermediateIndexes, safe }
  })
  if (segments.some((segment) => !segment.safe)) {
    return completeRingHandles(points, matched, ringKind)
  }

  const dependenciesByCorner = new Map<number, HiddenDependentPoint[]>()
  corners.forEach((corner) => dependenciesByCorner.set(corner, []))

  segments.forEach(({ startIndex, endIndex, intermediateIndexes }) => {
    const edgeStart = points[startIndex]
    const edgeEnd = points[endIndex]
    const edgeStartId = matched[startIndex].id
    const edgeEndId = matched[endIndex].id
    const dependents = intermediateIndexes.map((index) => ({
      id: matched[index].id,
      originalPosition: points[index],
      edgeStartId,
      edgeEndId,
      t: edgeParameter(points[index], edgeStart, edgeEnd),
    }))
    dependenciesByCorner.get(startIndex)?.push(...dependents)
    dependenciesByCorner.get(endIndex)?.push(...dependents)
  })

  return corners.map((index, displayIndex) => {
    const dependencies = dependenciesByCorner.get(index) ?? []
    return {
      id: matched[index].id,
      label: `V${displayIndex + 1}`,
      position: points[index],
      backendControlPointIds: [
        matched[index].id,
        ...new Set(dependencies.map((point) => point.id)),
      ],
      mode: 'corner',
      hiddenDependentPoints: dependencies,
    }
  })
}

function cornerHandles(design: DesignState): EditHandle[] {
  const all = availablePoints(design)
  const outer = ringCornerHandles(
    design.footprint,
    ringControlPoints(all, 'outer'),
    'outer',
  )
  const voids = (design.building?.voids ?? []).flatMap((ring, ringIndex) =>
    ringCornerHandles(
      ring.map((point) => ({ x: point[0], y: point[1] })),
      ringControlPoints(all, 'void', ringIndex),
      'void',
    ))
  return [...outer, ...voids]
}

function semanticHandles(design: DesignState): EditHandle[] {
  const corners = cornerHandles(design)
  // Non-collinear corners cannot be safely hidden. Semantic mode therefore
  // keeps the clean corner topology and marks those handles semantically.
  return corners.map((handle) => ({ ...handle, mode: 'semantic' }))
}

function fullHandles(design: DesignState): EditHandle[] {
  const cornerIds = new Set(cornerHandles(design).map((handle) => handle.id))
  return availablePoints(design).map((point, index) => ({
    id: point.id,
    label: `V${index + 1}`,
    position: coordinateOf(point),
    backendControlPointIds: [point.id],
    mode: cornerIds.has(point.id) ? 'corner' : 'edge',
  }))
}

export function selectEditHandles(
  design: DesignState,
  mode: ControlPointMode,
): EditHandle[] {
  if (mode === 'corner') return cornerHandles(design)
  if (mode === 'semantic') return semanticHandles(design)
  return fullHandles(design)
}

export function resolveEditHandleMove(
  design: DesignState,
  handle: EditHandle,
  newPosition: Point,
): ResolvedHandleMove {
  const positions = new Map(
    availablePoints(design).map((point) => [point.id, coordinateOf(point)]),
  )
  positions.set(handle.id, newPosition)

  handle.hiddenDependentPoints?.forEach((dependent) => {
    const start = positions.get(dependent.edgeStartId)
    const end = positions.get(dependent.edgeEndId)
    if (!start || !end) return
    positions.set(dependent.id, {
      x: start.x + dependent.t * (end.x - start.x),
      y: start.y + dependent.t * (end.y - start.y),
    })
  })

  const affectedIds = new Set(handle.backendControlPointIds)
  affectedIds.add(handle.id)
  const edits = [...affectedIds].flatMap((id) => {
    const point = positions.get(id)
    return point
      ? [{ target: id, move_to_xy: [point.x, point.y] as [number, number] }]
      : []
  })
  return { positions, edits }
}

export function applyResolvedHandleMove(
  design: DesignState,
  resolved: ResolvedHandleMove,
): DesignState {
  const existingControlPoints = design.building?.controlPoints
    ?? design.backend?.control_points
    ?? []
  const sourceControlPoints = existingControlPoints.length
    ? existingControlPoints
    : availablePoints(design)
  const controlPoints = sourceControlPoints.map((point) => {
    const position = resolved.positions.get(point.id)
    return position
      ? { ...point, coordinate: [position.x, position.y, 0] as [number, number, number] }
      : point
  })

  const outerByIndex = new Map<number, Point>()
  const voidByRing = new Map<string, Map<number, Point>>()
  controlPoints.forEach((point) => {
    const position = coordinateOf(point)
    if (point.ring_kind === 'outer' && point.vertex_index !== undefined) {
      outerByIndex.set(point.vertex_index, position)
    } else if (point.ring_kind === 'void' && point.vertex_index !== undefined) {
      const ringMatch = point.id.match(/_(void\d+)_/i)
      const ringId = ringMatch?.[1]?.toLowerCase() ?? 'void01'
      const ring = voidByRing.get(ringId) ?? new Map<number, Point>()
      ring.set(point.vertex_index, position)
      voidByRing.set(ringId, ring)
    }
  })

  const footprint = design.footprint.map((point, index) =>
    outerByIndex.get(index) ?? point)
  const voids = (design.building?.voids ?? []).map((ring, ringIndex) => {
    const ringId = `void${String(ringIndex + 1).padStart(2, '0')}`
    const updates = voidByRing.get(ringId)
    return ring.map((point, index) => {
      const updated = updates?.get(index)
      return updated ? [updated.x, updated.y, point[2] ?? 0] : point
    })
  })

  return {
    ...design,
    footprint,
    building: design.building ? {
      ...design.building,
      footprint,
      controlPoints,
      voids,
    } : undefined,
    backend: design.backend ? {
      ...design.backend,
      control_points: controlPoints,
    } : undefined,
  }
}

export function controlPointModeFromPrompt(
  prompt: string,
): ControlPointMode | null {
  const lower = prompt.toLowerCase()
  if (/show corner points|show every angle point|show all footprint corners/.test(lower)) {
    return 'corner'
  }
  if (
    /show semantic handles|show fewer control points|show only main corners|simplify the editing handles|make the shape easier to edit/.test(lower)
  ) return 'semantic'
  if (/show all control points/.test(lower)) return 'full'
  return null
}
