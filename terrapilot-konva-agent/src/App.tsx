import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type PointerEvent as ReactPointerEvent,
} from 'react'
import './App.css'
import ChatPanel from './components/ChatPanel'
import KonvaPlanEditor from './components/KonvaPlanEditor'
import MapboxSiteCanvas from './components/MapboxSiteCanvas'
import MetricsPanel from './components/MetricsPanel'
import ScenarioBrowser from './components/ScenarioBrowser'
import ThreeMassingViewer from './components/ThreeMassingViewer'
import type {
  ChatMessage,
  ControlPointMode,
  DesignState,
  EditHandle,
  Point,
  ScenarioCollection,
  ScenarioState,
  SiteGeoJson,
} from './types/designState'
import {
  checkBackendHealth,
  editControlPointOnBackend,
  generateScenariosOnBackend,
  sendAgentChatToBackend,
} from './api/backend'
import {
  mapBackendResponse,
  normalizeBackendState,
} from './utils/backendMapper'
import { withMetrics } from './utils/metrics'
import {
  applyResolvedHandleMove,
  controlPointModeFromPrompt,
  resolveEditHandleMove,
  selectEditHandles,
} from './utils/controlPoints'

const samples = [
  'Generate 3 compact housing options with daylight and open space',
  'Quiero 3 alternativas con patio y buena fachada urbana',
  'Choose a buildable option with lower site coverage',
  'Make the east wing bigger',
  'Aumenta el area en 30%',
  'Hazlo mas compacto',
  'Rotate the house 15 degrees',
  'Show fewer control points',
  'Show every angle point',
]

type ViewMode = 'map' | 'plan' | 'massing' | 'json'

export default function App() {
  const [design, setDesign] = useState<DesignState | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [prompt, setPrompt] = useState('')
  const [activeView, setActiveView] = useState<ViewMode>('map')
  const [apiMode, setApiMode] = useState<'checking' | 'backend' | 'local'>('checking')
  const [controlPointMode, setControlPointMode] =
    useState<ControlPointMode>('corner')
  const [siteGeoJson, setSiteGeoJson] = useState<SiteGeoJson | null>(null)
  const [scenarioCollection, setScenarioCollection] =
    useState<ScenarioCollection | null>(null)
  const [scenarios, setScenarios] = useState<ScenarioState[]>([])
  const [activeScenarioId, setActiveScenarioId] = useState<string | null>(null)
  const [selectedScenarioId, setSelectedScenarioId] = useState<string | null>(null)
  const [isAgentBusy, setIsAgentBusy] = useState(false)
  const [leftChatHeight, setLeftChatHeight] = useState<number | null>(null)
  const messageId = useRef(1)
  const leftStackRef = useRef<HTMLElement | null>(null)
  const leftResizePointerRef = useRef<number | null>(null)

  const pushMessage = (role: ChatMessage['role'], text: string) => {
    setMessages((current) => [
      ...current,
      { id: messageId.current++, role, text },
    ])
  }

  const applyUiProjection = (
    state: DesignState,
    mode: ControlPointMode,
    view: ViewMode = activeView,
  ) => {
    const normalized = normalizeBackendState(state)
    normalized.ui!.control_handle_mode = mode
    normalized.ui!.active_view =
      view === 'massing' ? '3D' : view === 'json' ? 'JSON' : '2D'
    normalized.ui!.visible_control_points =
      selectEditHandles(normalized, mode).map((handle) => handle.id)
    return normalized
  }

  useEffect(() => {
    void checkBackendHealth().then((health) => {
      setApiMode(health?.ok ? 'backend' : 'local')
    })
  }, [])

  const handleSiteChange = useCallback((site: SiteGeoJson | null) => {
    setSiteGeoJson(site)
    if (siteGeoJson && JSON.stringify(siteGeoJson) !== JSON.stringify(site)) {
      setScenarios((current) =>
        current.map((scenario) => ({ ...scenario, status: 'stale' })),
      )
      setSelectedScenarioId(null)
      setActiveScenarioId(null)
      setDesign(null)
    }
  }, [siteGeoJson])

  const activateScenario = (scenario: ScenarioState) => {
    if (selectedScenarioId && scenario.status === 'initial' && scenario.scenario_id !== selectedScenarioId) {
      return
    }
    const nextMode = scenario.state.ui?.control_handle_mode ?? controlPointMode
    setActiveScenarioId(scenario.scenario_id)
    setDesign(applyUiProjection(scenario.state, nextMode))
    setControlPointMode(nextMode)
  }

  const chooseScenario = (scenario: ScenarioState) => {
    if (isAgentBusy) return
    activateScenario(scenario)
    setSelectedScenarioId(scenario.scenario_id)
    pushMessage('assistant', `${scenario.name} selected. Continue refining it with the prompt.`)
  }

  const sendPrompt = async () => {
    if (isAgentBusy) return
    const text = prompt.trim()
    if (!text) return
    setPrompt('')
    pushMessage('user', text)

    const requestedMode = controlPointModeFromPrompt(text)
    if (requestedMode && design) {
      const normalized = normalizeBackendState(design)
      normalized.ui!.control_handle_mode = requestedMode
      normalized.history!.push({
        command: text,
        command_type: 'ui',
        action: 'set_handle_mode',
        before_metrics: { ...normalized.metrics },
        after_metrics: { ...normalized.metrics },
        reasoning: 'Changed display state only.',
      })
      setDesign(applyUiProjection(normalized, requestedMode))
      setControlPointMode(requestedMode)
      pushMessage(
        'assistant',
        requestedMode === 'corner'
          ? 'Corner mode keeps every real footprint angle editable.'
          : `Changed control handles to ${requestedMode} mode without changing geometry.`,
      )
      return
    }

    if (selectedScenarioId && design) {
      const selectedScenario = scenarios.find(
        (scenario) => scenario.scenario_id === selectedScenarioId,
      )
      if (!selectedScenario) {
        pushMessage('assistant', 'The selected scenario is no longer available. Choose a scenario again.')
        return
      }
      setIsAgentBusy(true)
      try {
        const backendResult = await sendAgentChatToBackend(
          text,
          selectedScenario.state,
          selectedScenario.scenario_id,
        )
        if (!backendResult.ok) {
          pushMessage('assistant', backendResult.message)
          return
        }
        const result = backendResult.data
        if (result.derived_scenario) {
          const derived = {
            ...result.derived_scenario,
            state: normalizeBackendState(result.derived_scenario.state),
          }
          setScenarios((current) => [...current, derived])
          setActiveScenarioId(derived.scenario_id)
          setSelectedScenarioId(derived.scenario_id)
          setDesign(applyUiProjection(derived.state, controlPointMode))
          setApiMode('backend')
          pushMessage('assistant', result.message ?? 'Generated 1 derived alternative from the selected scenario.')
          return
        }
        if (result.state) {
          const nextState = normalizeBackendState(result.state)
          setActiveScenarioId(selectedScenario.scenario_id)
          setDesign(applyUiProjection(nextState, controlPointMode))
          setScenarios((current) =>
            current.map((scenario) =>
              scenario.scenario_id === selectedScenario.scenario_id
                ? {
                    ...scenario,
                    state: nextState,
                    metrics: nextState.metrics,
                    score: nextState.reasoning?.evaluation?.overall_score ?? scenario.score,
                  }
                : scenario,
            ),
          )
          setApiMode('backend')
          pushMessage('assistant', result.message ?? 'Updated the selected scenario.')
          return
        }
        pushMessage(
          'assistant',
          result.message ?? 'The backend completed the request but did not return a usable state.',
        )
      } finally {
        setIsAgentBusy(false)
      }
      return
    }

    if (!siteGeoJson) {
      pushMessage('assistant', 'Draw a closed site polygon on the Mapbox canvas first.')
      return
    }

    setIsAgentBusy(true)
    try {
      const collection = await generateScenariosOnBackend(text, siteGeoJson, {
        source: 'mapbox_draw',
      })
      if (!collection) {
        pushMessage('assistant', 'I could not generate scenarios from this site. Check the backend and the drawn boundary.')
        return
      }
      const normalizedScenarios = collection.scenarios.map((scenario) => ({
        ...scenario,
        state: normalizeBackendState(scenario.state),
      }))
      setScenarioCollection({ ...collection, scenarios: normalizedScenarios })
      setScenarios(normalizedScenarios)
      setActiveScenarioId(collection.active_scenario_id)
      setSelectedScenarioId(null)
      const active = normalizedScenarios.find(
        (scenario) => scenario.scenario_id === collection.active_scenario_id,
      ) ?? normalizedScenarios[0]
      setDesign(applyUiProjection(active.state, controlPointMode))
      setApiMode('backend')
      pushMessage('assistant', 'Generated 3 initial scenarios. Choose one to continue iterating with the prompt.')
    } finally {
      setIsAgentBusy(false)
    }
  }

  const moveHandle = (handle: EditHandle, point: Point) => {
    if (!design) return
    const resolved = resolveEditHandleMove(design, handle, point)
    setDesign(withMetrics(applyResolvedHandleMove(design, resolved)))
  }

  const commitVertex = async (
    handle: EditHandle,
    point: Point,
  ) => {
    if (!design) return
    const resolved = resolveEditHandleMove(design, handle, point)
    const localState = withMetrics(applyResolvedHandleMove(design, resolved))
    if (!design.backend) {
      setApiMode('local')
      return
    }
    const backendResponse = await editControlPointOnBackend({
      area: design.backend.area,
      building_type: design.backend.building_type,
      building_depth: design.backend.building_depth,
      shape_ratio: design.backend.shape_ratio,
      height_m: design.backend.height_m,
      floors: design.backend.floors,
      location_xy: design.backend.location_xy,
      rotation_degrees: design.backend.rotation_degrees,
      wing_parameters: design.backend.wing_parameters,
      site_area: design.site?.area ?? design.metrics.siteArea,
      style: design.building?.style ?? design.buildingStyle,
      roof_type: design.building?.roofType ?? design.roofType,
      control_point_edits: [
        ...(design.backend.control_point_edits ?? []),
        ...resolved.edits,
      ],
    })
    const backendState = mapBackendResponse(backendResponse ?? {}, localState)
    if (backendResponse && backendState) {
      const normalized = normalizeBackendState(backendState)
      setDesign(normalized)
      setApiMode('backend')
      setScenarios((current) =>
        current.map((scenario) =>
          scenario.scenario_id === activeScenarioId
            ? { ...scenario, state: normalized, metrics: normalized.metrics }
            : scenario,
        ),
      )
      pushMessage('assistant', `Updated edit handle ${handle.id}. The 2D plan, map overlay, 3D massing, and live metrics are synchronized.`)
    } else {
      setApiMode('local')
    }
  }

  const reset = () => {
    setDesign(null)
    setMessages([])
    setPrompt('')
    setActiveView('map')
    setApiMode('checking')
    setControlPointMode('corner')
    setScenarioCollection(null)
    setScenarios([])
    setActiveScenarioId(null)
    setSelectedScenarioId(null)
    setIsAgentBusy(false)
    messageId.current = 1
  }

  const changeControlPointMode = (mode: ControlPointMode) => {
    setControlPointMode(mode)
    if (design) {
      setDesign(applyUiProjection(design, mode))
    }
  }

  const changeActiveView = (view: ViewMode) => {
    setActiveView(view)
    if (design) {
      setDesign(applyUiProjection(design, controlPointMode, view))
    }
  }

  const clampLeftChatHeight = useCallback((nextHeight: number) => {
    const stack = leftStackRef.current
    if (!stack) return null
    const handleHeight = 14
    const minChatHeight = 240
    const minScenarioHeight = 220
    const maxChatHeight = stack.getBoundingClientRect().height - minScenarioHeight - handleHeight
    if (maxChatHeight <= minChatHeight) return null
    return Math.min(Math.max(nextHeight, minChatHeight), maxChatHeight)
  }, [])

  const resizeLeftPanels = useCallback((clientY: number) => {
    const stack = leftStackRef.current
    if (!stack) return
    const rect = stack.getBoundingClientRect()
    const nextHeight = clampLeftChatHeight(clientY - rect.top)
    if (nextHeight !== null) setLeftChatHeight(nextHeight)
  }, [clampLeftChatHeight])

  const startLeftPanelResize = useCallback((
    event: ReactPointerEvent<HTMLButtonElement>,
  ) => {
    event.preventDefault()
    leftResizePointerRef.current = event.pointerId
    event.currentTarget.setPointerCapture(event.pointerId)
    resizeLeftPanels(event.clientY)
  }, [resizeLeftPanels])

  const moveLeftPanelResize = useCallback((
    event: ReactPointerEvent<HTMLButtonElement>,
  ) => {
    if (leftResizePointerRef.current !== event.pointerId) return
    resizeLeftPanels(event.clientY)
  }, [resizeLeftPanels])

  const stopLeftPanelResize = useCallback((
    event: ReactPointerEvent<HTMLButtonElement>,
  ) => {
    if (leftResizePointerRef.current !== event.pointerId) return
    leftResizePointerRef.current = null
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId)
    }
  }, [])

  const nudgeLeftPanelResize = useCallback((delta: number) => {
    const stack = leftStackRef.current
    if (!stack) return
    const currentHeight = leftChatHeight ?? stack.getBoundingClientRect().height * 0.55
    const nextHeight = clampLeftChatHeight(currentHeight + delta)
    if (nextHeight !== null) setLeftChatHeight(nextHeight)
  }, [clampLeftChatHeight, leftChatHeight])

  const handleLeftResizerKeyDown = useCallback((
    event: ReactKeyboardEvent<HTMLButtonElement>,
  ) => {
    if (event.key === 'ArrowUp') {
      event.preventDefault()
      nudgeLeftPanelResize(-24)
    }
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      nudgeLeftPanelResize(24)
    }
  }, [nudgeLeftPanelResize])

  const activeScenario = scenarios.find(
    (scenario) => scenario.scenario_id === activeScenarioId,
  ) ?? null
  const selectedScenario = scenarios.find(
    (scenario) => scenario.scenario_id === selectedScenarioId,
  ) ?? null
  const leftStackStyle = leftChatHeight === null
    ? undefined
    : ({ '--left-chat-height': `${leftChatHeight}px` } as CSSProperties)

  return (
    <main className="app-shell scenario-workspace">
      <header className="topbar">
        <div className="brand-mark">
          <span>TerraPilot</span>
          <strong>Mapbox Scenario Workspace</strong>
        </div>
        <div className="topbar-center">
          <span>{scenarioCollection?.source_prompt ?? 'Draw site -> prompt -> choose scenario'}</span>
        </div>
        <div className="hero-controls">
          <span className={`api-status ${apiMode}`}>
            {apiMode === 'backend' ? 'FastAPI connected' : apiMode === 'local' ? 'Local fallback' : 'API optional'}
          </span>
          <button type="button" onClick={reset}>New project</button>
        </div>
      </header>

      <div className="workspace">
        <aside
          className="left-stack"
          ref={leftStackRef}
          style={leftStackStyle}
        >
          <ChatPanel
            messages={messages}
            prompt={prompt}
            samples={samples}
            isBusy={isAgentBusy}
            onPromptChange={setPrompt}
            onSend={sendPrompt}
          />
          <button
            type="button"
            className="left-resizer"
            aria-label="Resize chat and scenarios"
            onPointerDown={startLeftPanelResize}
            onPointerMove={moveLeftPanelResize}
            onPointerUp={stopLeftPanelResize}
            onPointerCancel={stopLeftPanelResize}
            onKeyDown={handleLeftResizerKeyDown}
          >
            <span className="left-resizer-icon" aria-hidden="true">
              <span className="left-resizer-arrow up" />
              <span className="left-resizer-arrow down" />
            </span>
          </button>
          <ScenarioBrowser
            scenarios={scenarios}
            activeScenarioId={activeScenarioId}
            selectedScenarioId={selectedScenarioId}
            isBusy={isAgentBusy}
            onPreview={activateScenario}
            onChoose={chooseScenario}
          />
        </aside>

        <section className="design-viewer">
          <nav className="view-tabs" aria-label="Design views">
            {(['map', 'plan', 'massing', 'json'] as const).map((view) => (
              <button
                type="button"
                key={view}
                className={activeView === view ? 'active' : ''}
                onClick={() => changeActiveView(view)}
              >
                {view === 'map' ? 'Mapbox Site' : view === 'plan' ? '2D Control Points' : view === 'massing' ? '3D Massing' : 'Design JSON'}
              </button>
            ))}
          </nav>
          <div className="view-content">
            {activeView === 'map' && (
              <MapboxSiteCanvas
                design={design}
                siteGeoJson={siteGeoJson}
                controlPointMode={controlPointMode}
                onHandleMove={moveHandle}
                onVertexCommit={commitVertex}
                onSiteChange={handleSiteChange}
              />
            )}
            {activeView === 'plan' && design && (
              <KonvaPlanEditor
                design={design}
                controlPointMode={controlPointMode}
                onControlPointModeChange={changeControlPointMode}
                onHandleMove={moveHandle}
                onVertexCommit={commitVertex}
              />
            )}
            {activeView === 'plan' && !design && (
              <section className="empty-view">Choose or generate a scenario to edit 2D control points.</section>
            )}
            {activeView === 'massing' && design && <ThreeMassingViewer design={design} />}
            {activeView === 'massing' && !design && (
              <section className="empty-view">Choose or generate a scenario to see 3D massing.</section>
            )}
            {activeView === 'json' && (
              <pre className="json-view">{JSON.stringify(design ?? scenarioCollection ?? {}, null, 2)}</pre>
            )}
          </div>
        </section>

        {design ? (
          <MetricsPanel
            design={design}
            activeScenario={activeScenario}
            selectedScenario={selectedScenario}
          />
        ) : (
          <aside className="metrics-panel live-empty">
            <div className="panel-heading">
              <span>Live calculation</span>
              <h2>Awaiting scenario</h2>
            </div>
            <p>Draw one site polygon and send a prompt. Metrics will update when a scenario is active.</p>
          </aside>
        )}
      </div>
    </main>
  )
}
