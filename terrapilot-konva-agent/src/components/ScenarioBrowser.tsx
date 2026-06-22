import type { ScenarioState } from '../types/designState'

type Props = {
  scenarios: ScenarioState[]
  activeScenarioId: string | null
  selectedScenarioId: string | null
  isBusy: boolean
  onPreview: (scenario: ScenarioState) => void
  onChoose: (scenario: ScenarioState) => void
}

function formatArea(value: number) {
  return `${Math.round(value).toLocaleString()} m²`
}

export default function ScenarioBrowser({
  scenarios,
  activeScenarioId,
  selectedScenarioId,
  isBusy,
  onPreview,
  onChoose,
}: Props) {
  const initial = scenarios.filter((scenario) => scenario.status === 'initial')
  const derived = scenarios.filter((scenario) => scenario.status === 'derived')

  if (scenarios.length === 0) {
    return (
      <section className="scenario-browser empty-scenarios">
        <div className="panel-heading">
          <span>Scenarios</span>
          <h2>No options yet</h2>
        </div>
        <p>Draw a site polygon on the map, then send a prompt to generate 3 options.</p>
      </section>
    )
  }

  const renderCard = (scenario: ScenarioState) => {
    const isActive = activeScenarioId === scenario.scenario_id
    const isSelected = selectedScenarioId === scenario.scenario_id
    const hasSelection = selectedScenarioId !== null
    const canPreview = !isBusy && (!hasSelection || isSelected)
    const cardClass = [
      'scenario-card',
      isActive ? 'active' : '',
      isSelected ? 'selected' : '',
    ].filter(Boolean).join(' ')

    return (
      <article className={cardClass} key={scenario.scenario_id}>
        <button
          type="button"
          className="scenario-preview"
          onClick={() => onPreview(scenario)}
          disabled={!canPreview}
        >
          <span>{scenario.name}</span>
          <small>Score {(scenario.score * 100).toFixed(0)}%</small>
          <strong>{scenario.strategy.replaceAll('_', ' ')}</strong>
        </button>
        {(isSelected || isActive) && (
          <div className="scenario-status">
            {isSelected ? 'Selected' : 'Previewing'}
          </div>
        )}
        <dl>
          <div>
            <dt>GFA</dt>
            <dd>{formatArea(scenario.metrics.gfa)}</dd>
          </div>
          <div>
            <dt>Coverage</dt>
            <dd>{(scenario.metrics.siteCoverage * 100).toFixed(1)}%</dd>
          </div>
        </dl>
        <p>{scenario.reasoning}</p>
        {scenario.status === 'initial' && (
          isSelected ? (
            <button type="button" className="choose-scenario selected" disabled>
              Selected
            </button>
          ) : hasSelection ? (
            <button type="button" className="choose-scenario preview-only" disabled>
              Not selected
            </button>
          ) : (
            <button
              type="button"
              className="choose-scenario"
              onClick={() => onChoose(scenario)}
              disabled={isBusy}
            >
              Choose
            </button>
          )
        )}
      </article>
    )
  }

  return (
    <section className="scenario-browser">
      <div className="panel-heading">
        <span>Scenario set</span>
        <h2>{selectedScenarioId ? 'Iterations' : 'Initial options'}</h2>
      </div>
      {initial.length > 0 && (
        <div className="scenario-list">
          <small className="scenario-group-label">Initial options</small>
          {initial.map(renderCard)}
        </div>
      )}
      {derived.length > 0 && (
        <div className="scenario-list">
          <small className="scenario-group-label">Derived from selected scenario</small>
          {derived.map(renderCard)}
        </div>
      )}
    </section>
  )
}
