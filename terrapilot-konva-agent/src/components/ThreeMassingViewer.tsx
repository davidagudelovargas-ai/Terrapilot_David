import { Canvas } from '@react-three/fiber'
import { ContactShadows, Environment, Line, OrbitControls } from '@react-three/drei'
import { useMemo } from 'react'
import * as THREE from 'three'
import type { DesignState, Point } from '../types/designState'
import { bounds, centroid, scalePolygon } from '../utils/geometry'

type Props = { design: DesignState }

function polygonShape(points: Point[]) {
  const shape = new THREE.Shape()
  points.forEach((point, index) => {
    if (index === 0) shape.moveTo(point.x, point.y)
    else shape.lineTo(point.x, point.y)
  })
  shape.closePath()
  return shape
}

function polygonLinePoints(points: Point[], height = 0) {
  return points.concat(points[0]).map((point) => new THREE.Vector3(point.x, height, -point.y))
}

function SiteBoundary({ design }: Props) {
  const linePoints = useMemo(
    () => polygonLinePoints(design.sitePolygon, 0.05),
    [design.sitePolygon],
  )
  return <Line points={linePoints} color="#172129" lineWidth={3.5} />
}

function BuildingMass({ design }: Props) {
  const wallHeight = design.floors * design.floorHeight
  const geometry = useMemo(
    () => new THREE.ExtrudeGeometry(polygonShape(design.footprint), {
      depth: wallHeight,
      bevelEnabled: false,
    }),
    [design.footprint, wallHeight],
  )
  const edgeGeometry = useMemo(
    () => new THREE.EdgesGeometry(geometry, 1),
    [geometry],
  )
  const topCapGeometry = useMemo(
    () => new THREE.ShapeGeometry(polygonShape(design.footprint)),
    [design.footprint],
  )
  const glassMaterial = useMemo(
    () => new THREE.MeshPhysicalMaterial({
      color: '#1f272d',
      transparent: true,
      opacity: 0.5,
      roughness: 0.32,
      metalness: 0,
      clearcoat: 0.28,
      clearcoatRoughness: 0.44,
      depthWrite: true,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: 1,
      polygonOffsetUnits: 1,
    }),
    [],
  )
  const materials = useMemo(
    () => [
      new THREE.MeshStandardMaterial({ visible: false, colorWrite: false, depthWrite: false }),
      glassMaterial,
    ],
    [glassMaterial],
  )
  return (
    <>
      <mesh
        geometry={geometry}
        material={materials}
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, 0.04, 0]}
        renderOrder={1}
        castShadow
        receiveShadow
      >
        <lineSegments geometry={edgeGeometry} renderOrder={3}>
          <lineBasicMaterial color="#384047" transparent opacity={0.92} />
        </lineSegments>
      </mesh>
      <mesh
        geometry={topCapGeometry}
        material={glassMaterial}
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, wallHeight + 0.045, 0]}
        renderOrder={2}
        castShadow
      />
    </>
  )
}

function MansardRoof({ design }: Props) {
  const wallHeight = design.floors * design.floorHeight
  const center = centroid(design.footprint)
  const box = bounds(design.footprint)
  const geometry = useMemo(() => {
    const lower = scalePolygon(design.footprint, 0.94)
    return new THREE.ExtrudeGeometry(polygonShape(lower), {
        depth: design.roofHeight * 0.72,
        bevelEnabled: true,
        bevelSegments: 2,
        bevelSize: Math.min(0.35, design.roofHeight * 0.16),
        bevelThickness: Math.min(0.35, design.roofHeight * 0.16),
      })
  }, [design.footprint, design.roofHeight])
  return (
    <group>
      <mesh
        geometry={geometry}
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, wallHeight, 0]}
        castShadow
      >
        <meshStandardMaterial color="#59656f" roughness={0.78} />
      </mesh>
      <mesh
        position={[center.x, wallHeight + design.roofHeight * 0.82, -center.y]}
        castShadow
      >
        <boxGeometry args={[box.width * 0.62, design.roofHeight * 0.28, box.depth * 0.62]} />
        <meshStandardMaterial color="#4f5a63" roughness={0.8} />
      </mesh>
    </group>
  )
}

function Roof({ design }: Props) {
  const wallHeight = design.floors * design.floorHeight
  const center = centroid(design.footprint)
  const box = bounds(design.footprint)
  if (design.roofType === 'mansard') return <MansardRoof design={design} />
  if (design.roofType === 'flat') return null
  const radius = Math.max(box.width, box.depth) * 0.54
  return (
    <mesh
      position={[center.x, wallHeight + design.roofHeight / 2, -center.y]}
      rotation={[0, Math.PI / 4, 0]}
      castShadow
    >
      <coneGeometry args={[radius, design.roofHeight, 4]} />
      <meshStandardMaterial color="#66727b" roughness={0.8} />
    </mesh>
  )
}

export default function ThreeMassingViewer({ design }: Props) {
  const extent = Math.max(design.siteWidth, design.siteDepth)
  return (
    <section className="three-panel">
      <div className="viewer-caption">
        <span>Live massing</span>
        <strong>{design.floors} floors · {design.metrics.height.toFixed(1)} m total height</strong>
      </div>
      <Canvas
        shadows
        camera={{ position: [extent * 0.85, extent * 0.7, extent * 0.95], fov: 42 }}
      >
        <color attach="background" args={['#f8f8f5']} />
        <ambientLight intensity={1.4} />
        <directionalLight
          castShadow
          position={[extent * 0.5, extent, extent * 0.35]}
          intensity={2.4}
          shadow-mapSize-width={2048}
          shadow-mapSize-height={2048}
        />
        <group>
          <SiteBoundary design={design} />
          <BuildingMass design={design} />
          <Roof design={design} />
        </group>
        <ContactShadows
          position={[0, -0.01, 0]}
          opacity={0.28}
          scale={extent * 1.5}
          blur={2.5}
          far={extent}
        />
        <Environment preset="city" />
        <OrbitControls makeDefault target={[0, design.metrics.height * 0.28, 0]} />
      </Canvas>
    </section>
  )
}
