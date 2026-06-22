import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from 'react'
import mapboxgl from 'mapbox-gl'
import MapboxDraw from '@mapbox/mapbox-gl-draw'
import type {
  ControlPointMode,
  DesignState,
  EditHandle,
  Point,
  SiteGeoJson,
} from '../types/designState'
import { selectEditHandles } from '../utils/controlPoints'

type Props = {
  design: DesignState | null
  siteGeoJson: SiteGeoJson | null
  controlPointMode: ControlPointMode
  onHandleMove: (handle: EditHandle, point: Point) => void
  onVertexCommit?: (handle: EditHandle, point: Point) => void
  onSiteChange: (site: SiteGeoJson | null) => void
}

const token = import.meta.env.VITE_MAPBOX_ACCESS_TOKEN as string | undefined

function polygonCenter(site: SiteGeoJson) {
  const ring = site.geometry.coordinates[0].slice(0, -1)
  const center = ring.reduce(
    (sum, point) => ({
      lng: sum.lng + point[0] / ring.length,
      lat: sum.lat + point[1] / ring.length,
    }),
    { lng: 0, lat: 0 },
  )
  return center
}

function localToLngLat(point: Point, site: SiteGeoJson): [number, number] {
  const center = polygonCenter(site)
  const metersPerDegreeLat = 111_320
  const metersPerDegreeLng =
    metersPerDegreeLat * Math.cos(center.lat * Math.PI / 180)
  return [
    center.lng + point.x / metersPerDegreeLng,
    center.lat + point.y / metersPerDegreeLat,
  ]
}

function lngLatToLocal(lng: number, lat: number, site: SiteGeoJson): Point {
  const center = polygonCenter(site)
  const metersPerDegreeLat = 111_320
  const metersPerDegreeLng =
    metersPerDegreeLat * Math.cos(center.lat * Math.PI / 180)
  return {
    x: (lng - center.lng) * metersPerDegreeLng,
    y: (lat - center.lat) * metersPerDegreeLat,
  }
}

function footprintFeature(design: DesignState | null, site: SiteGeoJson | null) {
  if (!design || !site || design.footprint.length < 3) return null
  const coordinates = design.footprint.map((point) => localToLngLat(point, site))
  coordinates.push(coordinates[0])
  return {
    type: 'Feature' as const,
    properties: {},
    geometry: {
      type: 'Polygon' as const,
      coordinates: [coordinates],
    },
  }
}

function emptyFootprintFeature() {
  return {
    type: 'Feature' as const,
    properties: {},
    geometry: { type: 'Polygon' as const, coordinates: [[]] },
  }
}

type ProjectedControlPoint = {
  id: string
  label: string
  mode: EditHandle['mode']
  x: number
  y: number
}

export default function MapboxSiteCanvas({
  design,
  siteGeoJson,
  controlPointMode,
  onHandleMove,
  onVertexCommit,
  onSiteChange,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<mapboxgl.Map | null>(null)
  const drawRef = useRef<MapboxDraw | null>(null)
  const onSiteChangeRef = useRef(onSiteChange)
  const footprintRef = useRef<ReturnType<typeof footprintFeature>>(null)
  const siteRef = useRef<SiteGeoJson | null>(null)
  const controlPointHandlesRef = useRef<EditHandle[]>([])
  const onHandleMoveRef = useRef(onHandleMove)
  const onVertexCommitRef = useRef(onVertexCommit)
  const draggingRef = useRef<{
    handle: EditHandle
    pointerId: number
  } | null>(null)
  const [projectedControlPoints, setProjectedControlPoints] = useState<
    ProjectedControlPoint[]
  >([])
  const [draggingHandleId, setDraggingHandleId] = useState<string | null>(null)
  const footprint = useMemo(
    () => footprintFeature(design, siteGeoJson),
    [design, siteGeoJson],
  )
  const controlPointHandles = useMemo(
    () => design && siteGeoJson
      ? selectEditHandles(design, controlPointMode)
      : [],
    [controlPointMode, design, siteGeoJson],
  )

  useEffect(() => {
    onSiteChangeRef.current = onSiteChange
  }, [onSiteChange])

  useEffect(() => {
    onHandleMoveRef.current = onHandleMove
    onVertexCommitRef.current = onVertexCommit
  }, [onHandleMove, onVertexCommit])

  const syncFootprintSource = useCallback(() => {
    const map = mapRef.current
    if (!map || !map.isStyleLoaded()) return
    const source = map.getSource('active-footprint') as mapboxgl.GeoJSONSource | undefined
    source?.setData(footprintRef.current ?? emptyFootprintFeature())
  }, [])

  const updateProjectedControlPoints = useCallback(() => {
    const map = mapRef.current
    const site = siteRef.current
    if (!map || !site) {
      setProjectedControlPoints([])
      return
    }
    setProjectedControlPoints(
      controlPointHandlesRef.current.map((handle) => {
        const projected = map.project(localToLngLat(handle.position, site))
        return {
          id: handle.id,
          label: handle.label,
          mode: handle.mode,
          x: projected.x,
          y: projected.y,
        }
      }),
    )
  }, [])

  const pointFromClientPosition = useCallback((
    clientX: number,
    clientY: number,
  ): Point | null => {
    const map = mapRef.current
    const site = siteRef.current
    const container = containerRef.current
    if (!map || !site || !container) return null
    const rect = container.getBoundingClientRect()
    const lngLat = map.unproject([
      clientX - rect.left,
      clientY - rect.top,
    ])
    return lngLatToLocal(lngLat.lng, lngLat.lat, site)
  }, [])

  const startControlPointDrag = useCallback((
    handle: EditHandle,
    event: ReactPointerEvent<HTMLButtonElement>,
  ) => {
    event.preventDefault()
    event.stopPropagation()
    draggingRef.current = { handle, pointerId: event.pointerId }
    setDraggingHandleId(handle.id)
    event.currentTarget.setPointerCapture(event.pointerId)
  }, [])

  const moveControlPointDrag = useCallback((
    event: PointerEvent | MouseEvent,
  ) => {
    const dragging = draggingRef.current
    if (!dragging) return
    if ('pointerId' in event && dragging.pointerId !== event.pointerId) return
    event.preventDefault()
    const point = pointFromClientPosition(event.clientX, event.clientY)
    if (!point) return
    onHandleMoveRef.current(dragging.handle, point)
  }, [pointFromClientPosition])

  const stopControlPointDrag = useCallback((
    event: PointerEvent | MouseEvent,
  ) => {
    const dragging = draggingRef.current
    if (!dragging) return
    if ('pointerId' in event && dragging.pointerId !== event.pointerId) return
    event.preventDefault()
    const point = pointFromClientPosition(event.clientX, event.clientY)
    draggingRef.current = null
    setDraggingHandleId(null)
    if (point) onVertexCommitRef.current?.(dragging.handle, point)
  }, [pointFromClientPosition])

  useEffect(() => {
    window.addEventListener('pointermove', moveControlPointDrag, { passive: false })
    window.addEventListener('pointerup', stopControlPointDrag, { passive: false })
    window.addEventListener('pointercancel', stopControlPointDrag, { passive: false })
    window.addEventListener('mousemove', moveControlPointDrag, { passive: false })
    window.addEventListener('mouseup', stopControlPointDrag, { passive: false })
    return () => {
      window.removeEventListener('pointermove', moveControlPointDrag)
      window.removeEventListener('pointerup', stopControlPointDrag)
      window.removeEventListener('pointercancel', stopControlPointDrag)
      window.removeEventListener('mousemove', moveControlPointDrag)
      window.removeEventListener('mouseup', stopControlPointDrag)
    }
  }, [moveControlPointDrag, stopControlPointDrag])

  useEffect(() => {
    if (!token || !containerRef.current || mapRef.current) return
    mapboxgl.accessToken = token
    const map = new mapboxgl.Map({
      container: containerRef.current,
      style: 'mapbox://styles/mapbox/light-v11',
      center: [2.1945, 41.4036],
      zoom: 16,
      pitch: 0,
      bearing: 0,
    })
    const draw = new MapboxDraw({
      displayControlsDefault: false,
      controls: {
        polygon: true,
        trash: true,
      },
    })
    map.addControl(draw, 'top-left')
    map.addControl(new mapboxgl.NavigationControl({ showCompass: true }), 'bottom-right')
    mapRef.current = map
    drawRef.current = draw

    const readSite = () => {
      const feature = draw.getAll().features.find(
        (candidate) => candidate.geometry.type === 'Polygon',
      )
      if (!feature) {
        onSiteChangeRef.current(null)
        return
      }
      draw.getAll().features
        .filter((candidate) => candidate.id !== feature.id)
        .forEach((candidate) => {
          if (candidate.id) draw.delete(String(candidate.id))
        })
      onSiteChangeRef.current({
        type: 'Feature',
        properties: {},
        geometry: feature.geometry as SiteGeoJson['geometry'],
      })
    }

    map.on('draw.create', readSite)
    map.on('draw.update', readSite)
    map.on('draw.delete', () => onSiteChangeRef.current(null))
    map.on('load', () => {
      map.addSource('active-footprint', {
        type: 'geojson',
        data: emptyFootprintFeature(),
      })
      map.addLayer({
        id: 'active-footprint-fill',
        type: 'fill',
        source: 'active-footprint',
        paint: { 'fill-color': '#c99736', 'fill-opacity': 0.58 },
      })
      map.addLayer({
        id: 'active-footprint-outline',
        type: 'line',
        source: 'active-footprint',
        paint: { 'line-color': '#25313a', 'line-width': 2.5 },
      })
      syncFootprintSource()
      updateProjectedControlPoints()
    })
    map.on('move', updateProjectedControlPoints)
    map.on('resize', updateProjectedControlPoints)

    return () => {
      map.off('move', updateProjectedControlPoints)
      map.off('resize', updateProjectedControlPoints)
      map.remove()
      mapRef.current = null
      drawRef.current = null
    }
  }, [syncFootprintSource, updateProjectedControlPoints])

  useEffect(() => {
    const map = mapRef.current
    footprintRef.current = footprint
    siteRef.current = siteGeoJson
    controlPointHandlesRef.current = controlPointHandles
    updateProjectedControlPoints()
    if (!map) return
    if (map.isStyleLoaded()) {
      syncFootprintSource()
      return
    }
    const syncOverlays = () => {
      syncFootprintSource()
      updateProjectedControlPoints()
    }
    map.once('idle', syncOverlays)
    return () => {
      map.off('idle', syncOverlays)
    }
  }, [
    controlPointHandles,
    footprint,
    siteGeoJson,
    syncFootprintSource,
    updateProjectedControlPoints,
  ])

  useEffect(() => {
    if (!siteGeoJson || !drawRef.current || !mapRef.current) return
    const draw = drawRef.current
    if (draw.getAll().features.length === 0) {
      draw.add(siteGeoJson)
    }
    const bounds = new mapboxgl.LngLatBounds()
    siteGeoJson.geometry.coordinates[0].forEach((point) => {
      bounds.extend(point as [number, number])
    })
    mapRef.current.fitBounds(bounds, { padding: 80, maxZoom: 18, duration: 600 })
  }, [siteGeoJson])

  if (!token) {
    return (
      <section className="mapbox-panel mapbox-missing">
        <strong>Mapbox token required</strong>
        <span>Add VITE_MAPBOX_ACCESS_TOKEN to use the real map and draw the site boundary.</span>
      </section>
    )
  }

  return (
    <section className="mapbox-panel">
      <div className="mapbox-caption">
        <span>Map context</span>
        <strong>{siteGeoJson ? 'Drawn site boundary active' : 'Draw one closed site polygon'}</strong>
      </div>
      <div className="mapbox-container" ref={containerRef} />
      <div
        className="map-control-point-layer"
        role="group"
        aria-label="Mapbox control point handles"
      >
        {projectedControlPoints.map((point) => {
          const handle = controlPointHandles.find((candidate) => candidate.id === point.id)
          if (!handle) return null
          return (
          <button
            type="button"
            aria-label={`Move ${point.label} on Mapbox`}
            className={`map-control-point ${point.mode}${draggingHandleId === point.id ? ' dragging' : ''}`}
            data-handle-id={point.id}
            key={point.id}
            style={{ left: point.x, top: point.y }}
            onPointerDown={(event) => startControlPointDrag(handle, event)}
          >
            <span className="map-control-point-dot" />
            <span className="map-control-point-label">{point.label}</span>
          </button>
          )
        })}
      </div>
    </section>
  )
}
