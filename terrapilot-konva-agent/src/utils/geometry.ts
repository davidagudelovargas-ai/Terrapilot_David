import type { Point, SiteShape } from '../types/designState'

export function rectangle(width: number, depth: number): Point[] {
  return [
    { x: -width / 2, y: -depth / 2 },
    { x: width / 2, y: -depth / 2 },
    { x: width / 2, y: depth / 2 },
    { x: -width / 2, y: depth / 2 },
  ]
}

export function lShape(width: number, depth: number, notch = 0.42): Point[] {
  const left = -width / 2
  const right = width / 2
  const bottom = -depth / 2
  const top = depth / 2
  const innerX = left + width * (1 - notch)
  const innerY = bottom + depth * (1 - notch)
  return [
    { x: left, y: bottom },
    { x: right, y: bottom },
    { x: right, y: innerY },
    { x: innerX, y: innerY },
    { x: innerX, y: top },
    { x: left, y: top },
  ]
}

export function courtyardShape(width: number, depth: number): Point[] {
  const wing = Math.min(width, depth) * 0.24
  return [
    { x: -width / 2, y: -depth / 2 },
    { x: width / 2, y: -depth / 2 },
    { x: width / 2, y: depth / 2 },
    { x: width / 2 - wing, y: depth / 2 },
    { x: width / 2 - wing, y: -depth / 2 + wing },
    { x: -width / 2 + wing, y: -depth / 2 + wing },
    { x: -width / 2 + wing, y: depth / 2 },
    { x: -width / 2, y: depth / 2 },
  ]
}

export function hShape(width: number, depth: number): Point[] {
  const wing = width * 0.24
  const bridge = depth * 0.22
  return [
    { x: -width / 2, y: -depth / 2 },
    { x: -width / 2 + wing, y: -depth / 2 },
    { x: -width / 2 + wing, y: -bridge / 2 },
    { x: width / 2 - wing, y: -bridge / 2 },
    { x: width / 2 - wing, y: -depth / 2 },
    { x: width / 2, y: -depth / 2 },
    { x: width / 2, y: depth / 2 },
    { x: width / 2 - wing, y: depth / 2 },
    { x: width / 2 - wing, y: bridge / 2 },
    { x: -width / 2 + wing, y: bridge / 2 },
    { x: -width / 2 + wing, y: depth / 2 },
    { x: -width / 2, y: depth / 2 },
  ]
}

export const createSite = (width: number, depth: number, shape: SiteShape) =>
  shape === 'l-shape' ? lShape(width, depth) : rectangle(width, depth)

export function centroid(points: Point[]): Point {
  return points.reduce(
    (sum, point) => ({
      x: sum.x + point.x / points.length,
      y: sum.y + point.y / points.length,
    }),
    { x: 0, y: 0 },
  )
}

export function bounds(points: Point[]) {
  const xs = points.map((point) => point.x)
  const ys = points.map((point) => point.y)
  return {
    width: Math.max(...xs) - Math.min(...xs),
    depth: Math.max(...ys) - Math.min(...ys),
  }
}

export function scalePolygon(
  points: Point[],
  factorX: number,
  factorY = factorX,
): Point[] {
  const center = centroid(points)
  return points.map((point) => ({
    x: center.x + (point.x - center.x) * factorX,
    y: center.y + (point.y - center.y) * factorY,
  }))
}

export function rotatePolygon(points: Point[], degrees: number): Point[] {
  const center = centroid(points)
  const angle = degrees * Math.PI / 180
  return points.map((point) => {
    const x = point.x - center.x
    const y = point.y - center.y
    return {
      x: center.x + x * Math.cos(angle) - y * Math.sin(angle),
      y: center.y + x * Math.sin(angle) + y * Math.cos(angle),
    }
  })
}

export function frenchHouseFootprint(siteWidth: number, siteDepth: number): Point[] {
  const targetArea = siteWidth * siteDepth * 0.42
  const width = Math.sqrt(targetArea * 1.35)
  const depth = targetArea / width
  return rectangle(Math.min(width, siteWidth - 2), Math.min(depth, siteDepth - 2))
}
