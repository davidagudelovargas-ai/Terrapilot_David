import { useEffect, useMemo, useRef, useState } from 'react'
import { Circle, Group, Layer, Line, Rect, Stage, Text } from 'react-konva'
import type {
  ControlPointMode,
  DesignState,
  EditHandle,
  Point,
} from '../types/designState'
import { selectEditHandles } from '../utils/controlPoints'

type Props = {
  design: DesignState
  controlPointMode: ControlPointMode
  onControlPointModeChange: (mode: ControlPointMode) => void
  onHandleMove: (handle: EditHandle, point: Point) => void
  onVertexCommit?: (
    handle: EditHandle,
    point: Point,
    originalPoint?: Point,
  ) => void
}

export default function KonvaPlanEditor({
  design,
  controlPointMode,
  onControlPointModeChange,
  onHandleMove,
  onVertexCommit,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const dragStartRef = useRef<Record<string, Point>>({})
  const [size, setSize] = useState({ width: 760, height: 620 })

  useEffect(() => {
    if (!containerRef.current) return
    const observer = new ResizeObserver(([entry]) => {
      setSize({
        width: Math.max(320, entry.contentRect.width),
        height: Math.max(480, entry.contentRect.height),
      })
    })
    observer.observe(containerRef.current)
    return () => observer.disconnect()
  }, [])

  const viewport = useMemo(() => {
    const extent = Math.max(design.siteWidth, design.siteDepth)
    const scale = (Math.min(size.width, size.height) * 0.72) / extent
    return { scale, x: size.width / 2, y: size.height / 2 }
  }, [design, size])

  const visibleHandles = useMemo(
    () => selectEditHandles(design, controlPointMode),
    [controlPointMode, design],
  )

  const toCanvas = (point: Point) => ({
    x: viewport.x + point.x * viewport.scale,
    y: viewport.y - point.y * viewport.scale,
  })
  const toModel = (point: Point) => ({
    x: (point.x - viewport.x) / viewport.scale,
    y: (viewport.y - point.y) / viewport.scale,
  })
  const flatten = (points: Point[]) =>
    points.flatMap((point) => {
      const canvas = toCanvas(point)
      return [canvas.x, canvas.y]
    })

  return (
    <section className="plan-panel">
      <div className="panel-heading plan-heading">
        <div>
          <span>Editable plan</span>
          <h2>Site + footprint</h2>
        </div>
        <div className="handle-controls">
          <small>Control handles:</small>
          {(['corner', 'semantic', 'full'] as const).map((mode) => (
            <button
              type="button"
              key={mode}
              className={controlPointMode === mode ? 'active' : ''}
              onClick={() => onControlPointModeChange(mode)}
            >
              {mode[0].toUpperCase() + mode.slice(1)}
            </button>
          ))}
        </div>
      </div>
      <div className="stage-container" ref={containerRef}>
        <Stage width={size.width} height={size.height}>
          <Layer listening={false}>
            <Rect width={size.width} height={size.height} fill="#f8f8f5" />
            {Array.from({ length: 20 }, (_, index) => (
              <Line
                key={`x-${index}`}
                points={[index * size.width / 19, 0, index * size.width / 19, size.height]}
                stroke="#e9e7e1"
              />
            ))}
            {Array.from({ length: 16 }, (_, index) => (
              <Line
                key={`y-${index}`}
                points={[0, index * size.height / 15, size.width, index * size.height / 15]}
                stroke="#e9e7e1"
              />
            ))}
          </Layer>
          <Layer>
            <Line
              points={flatten(design.sitePolygon)}
              closed
              fill="#dfe9d9"
              stroke="#637367"
              strokeWidth={2}
              dash={[8, 5]}
            />
            <Line
              points={flatten(design.footprint)}
              closed
              fill="rgba(218, 94, 48, 0.34)"
              stroke="#d95f32"
              strokeWidth={3}
            />
            {visibleHandles.map((handle) => {
              const canvas = toCanvas(handle.position)
              return (
                <Group key={handle.id}>
                  <Circle
                    x={canvas.x}
                    y={canvas.y}
                    radius={8}
                    fill="#fff"
                    stroke="#d95f32"
                    strokeWidth={3}
                    draggable
                    onDragStart={() => {
                      dragStartRef.current[handle.id] = handle.position
                    }}
                    onDragMove={(event) => {
                      onHandleMove(
                        handle,
                        toModel({ x: event.target.x(), y: event.target.y() }),
                      )
                    }}
                    onDragEnd={(event) => {
                      onVertexCommit?.(
                        handle,
                        toModel({ x: event.target.x(), y: event.target.y() }),
                        dragStartRef.current[handle.id],
                      )
                    }}
                  />
                  <Text
                    text={handle.label}
                    x={canvas.x + 10}
                    y={canvas.y - 20}
                    fontSize={11}
                    fontStyle="bold"
                    fill="#25313a"
                    listening={false}
                  />
                </Group>
              )
            })}
          </Layer>
        </Stage>
      </div>
    </section>
  )
}
