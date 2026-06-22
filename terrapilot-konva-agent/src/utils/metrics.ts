import type { DesignMetrics, DesignState, Point } from '../types/designState'

export function polygonArea(points: Point[]): number {
  if (points.length < 3) return 0
  const sum = points.reduce((total, point, index) => {
    const next = points[(index + 1) % points.length]
    return total + point.x * next.y - next.x * point.y
  }, 0)
  return Math.abs(sum) / 2
}

export function polygonPerimeter(points: Point[]): number {
  if (points.length < 2) return 0
  return points.reduce((total, point, index) => {
    const next = points[(index + 1) % points.length]
    return total + Math.hypot(next.x - point.x, next.y - point.y)
  }, 0)
}

export function calculateMetrics(
  state: Omit<DesignState, 'metrics'> | DesignState,
): DesignMetrics {
  const siteArea = polygonArea(state.sitePolygon)
  const footprintArea = polygonArea(state.footprint)
  const gfa = footprintArea * state.floors
  return {
    siteArea,
    footprintArea,
    gfa,
    fsr: siteArea ? gfa / siteArea : 0,
    siteCoverage: siteArea ? footprintArea / siteArea : 0,
    openSpace: Math.max(0, siteArea - footprintArea),
    perimeter: polygonPerimeter(state.footprint),
    height: state.floors * state.floorHeight + state.roofHeight,
  }
}

export function withMetrics(
  state: Omit<DesignState, 'metrics'> | DesignState,
): DesignState {
  return { ...state, metrics: calculateMetrics(state) }
}
