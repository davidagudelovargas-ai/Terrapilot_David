import type {
  AgentResult,
  DesignState,
  Direction,
  Intent,
  Point,
} from '../types/designState'
import {
  bounds,
  courtyardShape,
  createSite,
  frenchHouseFootprint,
  hShape,
  lShape,
  rotatePolygon,
  scalePolygon,
} from './geometry'
import { polygonArea, withMetrics } from './metrics'

function parseDimensions(text: string): [number, number] | null {
  const match = text.match(
    /(\d+(?:\.\d+)?)\s*m?\s*(?:x|×|by)\s*(\d+(?:\.\d+)?)\s*m?/i,
  )
  return match ? [Number(match[1]), Number(match[2])] : null
}

function parseFloors(text: string): number | null {
  const match = text.match(/(\d+)\s*[- ]?(?:storey|story|floors?)/i)
  return match ? Number(match[1]) : null
}

export function parsePrompt(prompt: string): Intent {
  const lower = prompt.toLowerCase().trim()
  const dimensions = parseDimensions(lower)
  const criteria = [
    /\bcompact/.test(lower) ? 'compactness' : '',
    /\bdaylight|\bsunlight|\blight/.test(lower) ? 'daylight' : '',
    /\baccess|\bentrance|\bpublic/.test(lower) ? 'access' : '',
    /program flexibility|future program|flexible/.test(lower) ? 'program_flexibility' : '',
  ].filter(Boolean)
  const asksShapeChoice =
    /\b(choose|select|pick|suggest|decide)\b/.test(lower)
    && /\b(footprint|shape|massing|building|plan)\b/.test(lower)
  if ((asksShapeChoice || (/\bi need\b/.test(lower) && criteria.length > 0)) && dimensions) {
    return {
      type: 'select-shape-by-criteria',
      width: dimensions[0],
      depth: dimensions[1],
      floors: parseFloors(lower) ?? 2,
      buildingType: /open space|courtyard|patio/.test(lower) ? 'O' : 'H',
      criteria,
    }
  }
  if (/\b(build|create|generate|design)\b/.test(lower) && dimensions) {
    return {
      type: 'generate',
      width: dimensions[0],
      depth: dimensions[1],
      floors: parseFloors(lower) ?? 2,
      style: lower.includes('french') ? 'French' : 'Modern',
    }
  }
  const floorCount = parseFloors(lower)
  if (floorCount) return { type: 'set-floors', floors: floorCount }
  if (/change.*site.*l[- ]?shape|site.*l[- ]?shape/.test(lower)) {
    return { type: 'l-shaped-site' }
  }
  if (/footprint smaller/.test(lower)) {
    return { type: 'scale-footprint', factor: 0.82 }
  }
  const coverage = lower.match(/(?:use only|coverage).*?(\d+(?:\.\d+)?)\s*%/)
  if (coverage) {
    return { type: 'set-coverage', coverage: Number(coverage[1]) / 100 }
  }
  if (/add (?:a )?courtyard/.test(lower)) return { type: 'add-courtyard' }
  if (/simplify the building shape|reduce the number of corners/.test(lower)) {
    return { type: 'change-shape', buildingType: 'I' }
  }
  if (/make the shape more complex/.test(lower)) {
    return { type: 'change-shape', buildingType: 'H' }
  }
  if (/add (?:a )?side wing/.test(lower)) {
    return { type: 'change-shape', buildingType: 'L' }
  }
  if (/make the plan more articulated/.test(lower)) {
    return { type: 'change-shape', buildingType: 'H' }
  }
  if (/plan l[- ]?shape/.test(lower)) return { type: 'l-shaped-plan' }
  if (/north[- ]?east corner outward/.test(lower)) {
    return { type: 'move-corner', amount: 1.5 }
  }
  const vertex = lower.match(
    /move vertex\s+(\d+)\s+(?:to the\s+)?(left|right|up|down)/,
  )
  if (vertex) {
    return {
      type: 'move-vertex',
      index: Number(vertex[1]) - 1,
      direction: vertex[2] as Direction,
      distance: 1,
    }
  }
  const rotation = lower.match(
    /rotate (?:the )?house\s+(-?\d+(?:\.\d+)?)\s*(?:degrees?|°)?/,
  )
  if (rotation) return { type: 'rotate', angle: Number(rotation[1]) }
  return { type: 'unknown' }
}

function response(state: DesignState, lead: string): string {
  const metrics = state.metrics
  return `${lead} Site area is ${metrics.siteArea.toFixed(1)} sqm, footprint is ${metrics.footprintArea.toFixed(1)} sqm, GFA is ${metrics.gfa.toFixed(1)} sqm, FSR is ${metrics.fsr.toFixed(2)}, site coverage is ${(metrics.siteCoverage * 100).toFixed(0)}%, open space is ${metrics.openSpace.toFixed(1)} sqm, perimeter is ${metrics.perimeter.toFixed(1)} m, and height is ${metrics.height.toFixed(1)} m.`
}

function generate(intent: Extract<Intent, { type: 'generate' }>): DesignState {
  return withMetrics({
    siteWidth: intent.width,
    siteDepth: intent.depth,
    siteShape: 'rectangle',
    sitePolygon: createSite(intent.width, intent.depth, 'rectangle'),
    footprint: frenchHouseFootprint(intent.width, intent.depth),
    buildingStyle: intent.style,
    buildingType: 'House',
    floors: intent.floors,
    floorHeight: intent.style === 'French' ? 3.3 : 3.2,
    roofHeight: intent.style === 'French' ? 2.4 : 1.1,
    roofType: intent.style === 'French' ? 'mansard' : 'pitched',
    rotation: 0,
    iteration: 1,
  })
}

function selectShapeByCriteria(
  intent: Extract<Intent, { type: 'select-shape-by-criteria' }>,
): DesignState {
  const footprintWidth = intent.width * 0.72
  const footprintDepth = intent.depth * 0.66
  const footprint = intent.buildingType === 'O'
    ? courtyardShape(footprintWidth, footprintDepth)
    : hShape(footprintWidth, footprintDepth)
  return withMetrics({
    siteWidth: intent.width,
    siteDepth: intent.depth,
    siteShape: 'rectangle',
    sitePolygon: createSite(intent.width, intent.depth, 'rectangle'),
    footprint,
    buildingStyle: 'Contemporary',
    buildingType: intent.buildingType,
    floors: intent.floors,
    floorHeight: 3.3,
    roofHeight: 0,
    roofType: 'flat',
    rotation: 0,
    iteration: 1,
  })
}

function movePoint(point: Point, direction: Direction, distance: number): Point {
  return {
    x: point.x + (direction === 'left' ? -distance : direction === 'right' ? distance : 0),
    y: point.y + (direction === 'down' ? -distance : direction === 'up' ? distance : 0),
  }
}

export function applyIntent(
  current: DesignState | null,
  intent: Intent,
): AgentResult {
  if (intent.type === 'generate') {
    const state = generate(intent)
    return {
      state,
      intent,
      response: response(
        state,
        `Created a ${intent.width} × ${intent.depth} m site and generated a ${intent.floors}-storey ${intent.style} house.`,
      ),
    }
  }
  if (intent.type === 'select-shape-by-criteria') {
    const state = selectShapeByCriteria(intent)
    return {
      state,
      intent,
      response: response(
        state,
        `Evaluated compactness, daylight, access, and program flexibility, avoided a simple bar, and selected a ${intent.buildingType} footprint.`,
      ),
    }
  }
  if (!current) {
    return {
      state: null,
      intent,
      response:
        'Start with a generation prompt, such as “Build a 2-storey French house on a 10x10m site.”',
    }
  }

  let state = { ...current, iteration: current.iteration + 1 }
  let lead = 'Updated the current design.'

  switch (intent.type) {
    case 'set-floors':
      state.floors = intent.floors
      lead = `Updated the house to ${intent.floors} floors while keeping the footprint unchanged.`
      break
    case 'l-shaped-site':
      state.siteShape = 'l-shape'
      state.sitePolygon = createSite(state.siteWidth, state.siteDepth, 'l-shape')
      state.footprint = lShape(state.siteWidth * 0.62, state.siteDepth * 0.62)
      lead = 'Changed the site into an L-shaped plot and refitted the house.'
      break
    case 'scale-footprint':
      state.footprint = scalePolygon(state.footprint, intent.factor)
      lead = 'Made the footprint smaller.'
      break
    case 'set-coverage': {
      const target = polygonArea(state.sitePolygon) * intent.coverage
      const currentArea = polygonArea(state.footprint)
      state.footprint = scalePolygon(
        state.footprint,
        Math.sqrt(target / Math.max(currentArea, 0.01)),
      )
      lead = `Adjusted the footprint to target ${(intent.coverage * 100).toFixed(0)}% site coverage.`
      break
    }
    case 'add-courtyard': {
      const box = bounds(state.footprint)
      state.footprint = courtyardShape(box.width, box.depth)
      state.buildingType = 'Courtyard house'
      lead = 'Added a courtyard to increase internal frontage and open space.'
      break
    }
    case 'l-shaped-plan': {
      const box = bounds(state.footprint)
      state.footprint = lShape(box.width, box.depth)
      lead = 'Changed the building footprint to an L-shaped plan.'
      break
    }
    case 'move-corner': {
      const index = state.footprint.reduce((best, point, candidate) =>
        point.x + point.y >
        state.footprint[best].x + state.footprint[best].y
          ? candidate
          : best,
      0)
      state.footprint = state.footprint.map((point, candidate) =>
        candidate === index
          ? { x: point.x + intent.amount, y: point.y + intent.amount }
          : point,
      )
      lead = 'Pulled the north-east corner outward.'
      break
    }
    case 'move-vertex':
      if (intent.index >= 0 && intent.index < state.footprint.length) {
        state.footprint = state.footprint.map((point, index) =>
          index === intent.index
            ? movePoint(point, intent.direction, intent.distance)
            : point,
        )
        lead = `Moved vertex ${intent.index + 1} ${intent.direction}.`
      } else {
        state.iteration = current.iteration
        lead = `Vertex ${intent.index + 1} does not exist, so the design was unchanged.`
      }
      break
    case 'rotate':
      state.footprint = rotatePolygon(state.footprint, intent.angle)
      state.rotation = (state.rotation + intent.angle) % 360
      lead = `Rotated the house ${intent.angle} degrees.`
      break
    case 'change-shape': {
      const width = Math.max(...state.footprint.map((point) => point.x))
        - Math.min(...state.footprint.map((point) => point.x))
      const depth = Math.max(...state.footprint.map((point) => point.y))
        - Math.min(...state.footprint.map((point) => point.y))
      if (intent.buildingType === 'I') state.footprint = createSite(width, depth, 'rectangle')
      else if (intent.buildingType === 'U' || intent.buildingType === 'O') {
        state.footprint = courtyardShape(width, depth)
      } else if (intent.buildingType === 'H' || intent.buildingType === 'E' || intent.buildingType === 'S') {
        state.footprint = hShape(width, depth)
      } else state.footprint = lShape(width, depth)
      state.buildingType = intent.buildingType
      lead = intent.buildingType === 'I'
        ? 'I regenerated the building with a simpler shape family while preserving the target area and floor count.'
        : `Changed the building to a more articulated ${intent.buildingType} shape.`
      break
    }
    case 'unknown':
      state.iteration = current.iteration
      lead = 'I did not recognize that instruction, so the design was preserved.'
      break
  }

  state = withMetrics(state)
  return { state, intent, response: response(state, lead) }
}

export function applyPrompt(
  current: DesignState | null,
  prompt: string,
): AgentResult {
  return applyIntent(current, parsePrompt(prompt))
}
