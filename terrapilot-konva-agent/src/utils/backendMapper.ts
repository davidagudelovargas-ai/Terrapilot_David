import type {
  BackendControlPoint,
  DesignState,
  Point,
  RoofType,
} from '../types/designState'

type AdapterData = {
  boundary: number[][]
  boundary_area_sqm: number
  perimeter_m: number
  control_points?: BackendControlPoint[]
  editable_edges?: Record<string, unknown>[]
  semantic_profile?: Record<string, unknown>
  shape_graph?: Record<string, unknown>
  wing_zones?: Record<string, unknown>[]
  voids?: number[][][]
  height_summary?: Record<string, unknown>
  parameters?: Record<string, unknown>
  shape_type?: string
}

type BackendEnvelope = {
  data?: AdapterData
  metrics?: DesignState['metrics']
  state?: DesignState
  message?: string
  action?: string
}

const boundaryToPoints = (boundary: number[][]): Point[] => {
  const points = boundary.map((point) => ({ x: point[0], y: point[1] }))
  if (
    points.length > 1
    && points[0].x === points.at(-1)?.x
    && points[0].y === points.at(-1)?.y
  ) points.pop()
  return points
}

export function normalizeBackendState(state: DesignState): DesignState {
  const footprint = state.building?.footprint ?? state.footprint
  const sitePolygon = state.site?.boundary ?? state.sitePolygon
  const site = state.site ?? {
    area: state.metrics.siteArea,
    width: state.siteWidth,
    depth: state.siteDepth,
    shape: state.siteShape,
    shape_type: state.siteShape,
    boundary: sitePolygon,
    polygon: sitePolygon,
    setbacks: {},
  }
  const building = state.building ?? {
    footprint,
    boundary: footprint,
    controlPoints: state.backend?.control_points ?? [],
    editableEdges: state.backend?.editable_edges ?? [],
    style: state.buildingStyle,
    buildingType: state.buildingType,
    floors: state.floors,
    floorHeight: state.floorHeight,
    roofHeight: state.roofHeight,
    roofType: state.roofType,
    rotation: state.rotation,
    rotation_degrees: state.rotation,
    location_xy: state.backend?.location_xy ?? [0, 0],
    height_m: state.metrics.height,
    area_target: state.metrics.footprintArea,
    semanticProfile: state.backend?.semantic_profile ?? {},
    shapeGraph: state.backend?.shape_graph ?? {},
    wingZones: [],
    voids: [],
    heightSummary: {},
  }
  return {
    ...state,
    site,
    building,
    constraints: state.constraints ?? {
      target_site_coverage: null,
      target_fsr: null,
      target_gfa: null,
      max_height: null,
      preserve_gfa: false,
      preserve_style: true,
      preserve_site_shape: true,
    },
    ui: state.ui ?? {
      control_handle_mode: 'corner',
      active_view: '2D',
      visible_control_points: [],
    },
    history: state.history ?? [],
    footprint,
    sitePolygon,
    siteWidth: state.site?.width ?? state.siteWidth,
    siteDepth: state.site?.depth ?? state.siteDepth,
    buildingStyle: state.building?.style ?? state.buildingStyle,
    buildingType: state.building?.buildingType ?? state.buildingType,
    floors: state.building?.floors ?? state.floors,
    floorHeight: state.building?.floorHeight ?? state.floorHeight,
    roofHeight: state.building?.roofHeight ?? state.roofHeight,
    roofType: state.building?.roofType ?? state.roofType,
    rotation: state.building?.rotation ?? state.rotation,
  }
}

export function normalizeLocalState(
  state: DesignState,
  previous: DesignState | null,
  prompt: string,
  action: string,
  reasoning: string,
): DesignState {
  const base = normalizeBackendState(previous ?? state)
  const normalized = normalizeBackendState({
    ...base,
    ...state,
    site: {
      ...base.site!,
      area: state.metrics.siteArea,
      width: state.siteWidth,
      depth: state.siteDepth,
      shape: state.siteShape,
      shape_type: state.siteShape,
      boundary: state.sitePolygon,
      polygon: state.sitePolygon,
    },
    building: {
      ...base.building!,
      footprint: state.footprint,
      boundary: state.footprint,
      style: state.buildingStyle,
      buildingType: state.buildingType,
      floors: state.floors,
      floorHeight: state.floorHeight,
      roofHeight: state.roofHeight,
      roofType: state.roofType,
      rotation: state.rotation,
      rotation_degrees: state.rotation,
      height_m: state.metrics.height,
      area_target: state.metrics.footprintArea,
    },
    constraints: { ...base.constraints! },
    ui: { ...base.ui! },
    history: [...base.history!],
  })
  const coverage = prompt.match(/(\d+(?:\.\d+)?)\s*%\s*(?:site\s*)?coverage|(?:use only|coverage).*?(\d+(?:\.\d+)?)\s*%/i)
  if (coverage) {
    normalized.constraints!.target_site_coverage =
      Number(coverage[1] ?? coverage[2]) / 100
  }
  normalized.history!.push({
    command: prompt,
    command_type: 'local_fallback',
    action,
    before_metrics: previous ? { ...previous.metrics } : {},
    after_metrics: { ...normalized.metrics },
    reasoning,
  })
  normalized.reasoning = { message: reasoning, action, source: 'local' }
  return normalized
}

export function mapBackendResponse(
  response: BackendEnvelope,
  current?: DesignState | null,
): DesignState | null {
  if (response.state) {
    const normalized = normalizeBackendState(response.state)
    if (!current) return normalized
    const existing = normalizeBackendState(current)
    return normalizeBackendState({
      ...normalized,
      site: existing.site,
      siteWidth: existing.siteWidth,
      siteDepth: existing.siteDepth,
      siteShape: existing.siteShape,
      sitePolygon: existing.sitePolygon,
      constraints: existing.constraints,
      ui: existing.ui,
      history: existing.history,
      iteration: existing.iteration,
      building: normalized.building ? {
        ...normalized.building,
        style: existing.building?.style ?? normalized.building.style,
        roofType: existing.building?.roofType ?? normalized.building.roofType,
        roofHeight: existing.building?.roofHeight ?? normalized.building.roofHeight,
      } : normalized.building,
      buildingStyle: existing.buildingStyle,
      roofType: existing.roofType,
      roofHeight: existing.roofHeight,
      metrics: {
        ...normalized.metrics,
        siteArea: existing.metrics.siteArea,
        fsr: existing.metrics.siteArea
          ? normalized.metrics.gfa / existing.metrics.siteArea : 0,
        siteCoverage: existing.metrics.siteArea
          ? normalized.metrics.footprintArea / existing.metrics.siteArea : 0,
        openSpace: Math.max(
          0,
          existing.metrics.siteArea - normalized.metrics.footprintArea,
        ),
      },
    })
  }
  if (!response.data) return current ?? null
  const data = response.data
  const footprint = boundaryToPoints(data.boundary)
  const controlPoints = data.control_points ?? []
  const parameters = data.parameters ?? {}
  const floors = Number(parameters.floors ?? current?.floors ?? 2)
  const height = Number(parameters.height_m ?? current?.metrics.height ?? 9)
  const floorHeight = height / Math.max(floors, 1)
  const siteArea = response.metrics?.siteArea
    ?? current?.metrics.siteArea
    ?? data.boundary_area_sqm * 2.2
  const side = Math.sqrt(siteArea)
  const sitePolygon = current?.sitePolygon ?? [
    { x: -side / 2, y: -side / 2 },
    { x: side / 2, y: -side / 2 },
    { x: side / 2, y: side / 2 },
    { x: -side / 2, y: side / 2 },
  ]
  const roofType = (current?.roofType ?? 'flat') as RoofType
  const metrics = response.metrics ?? {
    siteArea,
    footprintArea: data.boundary_area_sqm,
    gfa: data.boundary_area_sqm * floors,
    fsr: data.boundary_area_sqm * floors / siteArea,
    siteCoverage: data.boundary_area_sqm / siteArea,
    openSpace: siteArea - data.boundary_area_sqm,
    perimeter: data.perimeter_m,
    height,
  }
  return {
    siteWidth: side,
    siteDepth: side,
    siteShape: 'generated',
    sitePolygon,
    footprint,
    buildingStyle: current?.buildingStyle ?? 'Contemporary',
    buildingType: data.shape_type ?? 'I',
    floors,
    floorHeight,
    roofHeight: current?.roofHeight ?? 0,
    roofType,
    rotation: Number(parameters.rotation_degrees ?? 0),
    iteration: (current?.iteration ?? 0) + 1,
    metrics,
    site: {
      area: siteArea,
      width: side,
      depth: side,
      shape: 'generated',
      boundary: sitePolygon,
    },
    building: {
      footprint,
      controlPoints,
      editableEdges: data.editable_edges ?? [],
      style: current?.buildingStyle ?? 'Contemporary',
      buildingType: data.shape_type ?? 'I',
      floors,
      floorHeight,
      roofHeight: current?.roofHeight ?? 0,
      roofType,
      rotation: Number(parameters.rotation_degrees ?? 0),
      semanticProfile: data.semantic_profile ?? {},
      shapeGraph: data.shape_graph ?? {},
      wingZones: data.wing_zones ?? [],
      voids: data.voids ?? [],
      heightSummary: data.height_summary ?? {},
    },
    reasoning: {
      message: response.message ?? 'Updated from architectural shape backend.',
      action: response.action ?? 'shape_update',
      source: 'backend',
    },
  }
}
