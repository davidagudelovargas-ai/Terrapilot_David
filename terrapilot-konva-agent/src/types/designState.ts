export type Point = { x: number; y: number }
export type SiteShape = 'rectangle' | 'l-shape' | 'generated' | 'drawn'
export type Direction = 'left' | 'right' | 'up' | 'down'
export type RoofType = 'flat' | 'pitched' | 'mansard'
export type ControlPointMode = 'corner' | 'semantic' | 'full'

export type BackendControlPoint = {
  id: string
  coordinate: [number, number, number?]
  label_en?: string
  aliases?: string[]
  vertex_index?: number
  ring_kind?: string
  point_type?: string
  related_wings?: string[]
  [key: string]: unknown
}

export type HiddenDependentPoint = {
  id: string
  originalPosition: Point
  edgeStartId: string
  edgeEndId: string
  t: number
}

export type EditHandle = {
  id: string
  label: string
  position: Point
  backendControlPointIds: string[]
  mode: 'corner' | 'edge' | 'semantic'
  hiddenDependentPoints?: HiddenDependentPoint[]
}

export type SiteData = {
  area: number
  width: number
  depth: number
  shape: string
  shape_type?: string
  boundary: Point[]
  polygon?: Point[]
  setbacks?: Record<string, number>
}

export type BuildingData = {
  footprint: Point[]
  controlPoints: BackendControlPoint[]
  editableEdges: Record<string, unknown>[]
  style: string
  buildingType: string
  floors: number
  floorHeight: number
  roofHeight: number
  roofType: RoofType
  rotation: number
  semanticProfile: Record<string, unknown>
  shapeGraph: Record<string, unknown>
  wingZones: Record<string, unknown>[]
  voids: number[][][]
  heightSummary: Record<string, unknown>
  boundary?: Point[]
  area_target?: number
  height_m?: number
  location_xy?: [number, number]
  rotation_degrees?: number
}

export type BackendData = {
  area: number
  building_type: string
  building_depth: number
  shape_ratio: number
  height_m: number
  floors: number
  wing_parameters: Record<string, Record<string, number>>
  location_xy: [number, number]
  rotation_degrees: number
  control_points: BackendControlPoint[]
  editable_edges: Record<string, unknown>[]
  semantic_profile: Record<string, unknown>
  shape_graph: Record<string, unknown>
  control_point_edits?: Record<string, unknown>[]
  raw_backend_result?: Record<string, unknown>
  backend_parameters?: Record<string, unknown>
  latest_shape_graph?: Record<string, unknown>
  semantic_memory?: Record<string, unknown>
}

export type IntentEvaluation = {
  intent_family?: string
  targets?: Record<string, unknown>
  operation_sequence?: string[]
  design_goals?: string[]
  constraints?: Record<string, unknown>
  avoid?: string[]
  candidate_shapes?: Record<string, unknown>[]
  llm_trace?: {
    provider?: string
    model?: string
    called?: boolean
    valid_json?: boolean
    retry_count?: number
    error?: string
  }
  scores?: Record<string, number>
  overall_score?: number
  tradeoff?: string
  site_check?: SiteCheckResult
  autofit_proposal?: AutofitProposal
  agent_loop?: AgentLoopMetadata
  selected_tool?: string
  tool_parameters?: Record<string, unknown>
  preserved_constraints?: Record<string, unknown>
  exact_result?: string
  autofit_attempted?: boolean
  shape_alternatives_tested?: string[]
  tool_result?: {
    final_result?: string
    site_fit?: SiteCheckResult
    message?: string
  }
}

export type CandidateScore = {
  candidate_id?: string | null
  building_type?: string | null
  strategy?: string | null
  score?: number | null
  scores?: Record<string, number>
}

export type RejectedCandidate = {
  candidate_id?: string | null
  building_type?: string | null
  score?: number | null
}

export type AgentLoopMetadata = {
  graph_trace: string[]
  reason_source: 'llm' | 'fallback' | string
  iterations: number
  candidate_count: number
  candidate_scores: CandidateScore[]
  selected_candidate_id?: string | null
  rejected_candidates: RejectedCandidate[]
  final_route: 'commit' | 'replan' | 'clarify' | string
  final_decision: string
}

export type SiteCheckResult = {
  fits_inside_site: boolean
  outside_vertex_count: number
  outside_vertices?: number[]
  edge_crossing_count: number
  edge_crossings?: Record<string, unknown>[]
  tolerance_m: number
  message: string
}

export type AutofitProposal = {
  available?: boolean
  applied?: boolean
  cancelled?: boolean
  message?: string
  autofit?: Record<string, unknown>
  site_check?: SiteCheckResult
}

export type ReasoningData = {
  message: string
  action: string
  source: string
  intent_family?: string | null
  target_elements?: Record<string, unknown>
  evaluation?: IntentEvaluation
}

export type ConstraintData = {
  target_site_coverage: number | null
  target_fsr: number | null
  target_gfa: number | null
  max_height: number | null
  preserve_gfa: boolean
  preserve_style: boolean
  preserve_site_shape: boolean
}

export type UiData = {
  control_handle_mode: ControlPointMode
  active_view: '2D' | '3D' | 'JSON'
  visible_control_points: string[]
}

export type HistoryEntry = {
  command: string
  command_type: string
  action: string
  before_metrics: Record<string, number>
  after_metrics: Record<string, number>
  reasoning: string
}

export type DesignMetrics = {
  siteArea: number
  footprintArea: number
  gfa: number
  fsr: number
  siteCoverage: number
  openSpace: number
  perimeter: number
  height: number
}

export type DesignState = {
  siteWidth: number
  siteDepth: number
  siteShape: SiteShape
  sitePolygon: Point[]
  footprint: Point[]
  buildingStyle: string
  buildingType: string
  floors: number
  floorHeight: number
  roofHeight: number
  roofType: RoofType
  rotation: number
  iteration: number
  metrics: DesignMetrics
  site?: SiteData
  building?: BuildingData
  backend?: BackendData
  reasoning?: ReasoningData
  constraints?: ConstraintData
  ui?: UiData
  history?: HistoryEntry[]
  localEdited?: boolean
}

export type SiteGeoJson = {
  type: 'Feature'
  properties: Record<string, unknown>
  geometry: {
    type: 'Polygon'
    coordinates: number[][][]
  }
}

export type GeoContext = {
  center_lng?: number
  center_lat?: number
  zoom?: number
  bearing?: number
  pitch?: number
  source?: string
}

export type ScenarioState = {
  scenario_id: string
  name: string
  strategy: 'balanced' | 'open_space' | 'compact' | 'cli_rework' | string
  state: DesignState
  metrics: DesignMetrics
  score: number
  reasoning: string
  status: 'initial' | 'derived' | 'stale' | string
  parent_scenario_id?: string
  iteration_index?: number
  derived_state?: DesignState
}

export type ScenarioCollection = {
  source_prompt: string
  site_geojson: SiteGeoJson
  geo_context?: GeoContext
  active_scenario_id: string
  scenarios: ScenarioState[]
}

export type ChatMessage = {
  id: number
  role: 'user' | 'assistant'
  text: string
}

export type Intent =
  | { type: 'generate'; width: number; depth: number; floors: number; style: string }
  | {
      type: 'select-shape-by-criteria'
      width: number
      depth: number
      floors: number
      buildingType: 'H' | 'U' | 'O'
      criteria: string[]
    }
  | { type: 'set-floors'; floors: number }
  | { type: 'l-shaped-site' }
  | { type: 'scale-footprint'; factor: number }
  | { type: 'set-coverage'; coverage: number }
  | { type: 'add-courtyard' }
  | { type: 'l-shaped-plan' }
  | { type: 'move-corner'; amount: number }
  | { type: 'move-vertex'; index: number; direction: Direction; distance: number }
  | { type: 'rotate'; angle: number }
  | { type: 'change-shape'; buildingType: 'I' | 'L' | 'U' | 'H' | 'T' | 'E' | 'O' | 'S' }
  | { type: 'unknown' }

export type AgentResult = {
  state: DesignState | null
  intent: Intent
  response: string
}

export type AgentChatResponse = {
  state: DesignState | null
  intent: string
  action: string
  reasoning: string
  response: string
}
