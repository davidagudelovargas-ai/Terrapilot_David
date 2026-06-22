import type { DesignState, ScenarioState } from '../types/designState'
import AgentAuditPanel from './AgentAuditPanel'

type Props = {
  design: DesignState
  activeScenario?: ScenarioState | null
  selectedScenario?: ScenarioState | null
}

function formatPercent(value: number) {
  return `${(value * 100).toFixed(0)}%`
}

export default function MetricsPanel({ design, activeScenario, selectedScenario }: Props) {
  const metrics = design.metrics
  const evaluation = design.reasoning?.evaluation
  const targets = evaluation?.targets ?? {}
  const operations = evaluation?.operation_sequence ?? []
  const llmTrace = evaluation?.llm_trace
  const goals = evaluation?.design_goals ?? []
  const avoid = evaluation?.avoid ?? []
  const candidates = evaluation?.candidate_shapes ?? []
  const siteCheck = evaluation?.site_check
  const autofitProposal = evaluation?.autofit_proposal
  const targetSummary = Object.entries(targets)
    .map(([key, value]) => `${key.replaceAll('_', ' ')}: ${String(value)}`)
    .join(' · ')
  const candidateSummary = candidates
    .map((candidate) => {
      const shape = candidate.shape ?? candidate.target_shape ?? 'shape'
      const score = typeof candidate.score === 'number' ? ` ${(candidate.score * 100).toFixed(0)}%` : ''
      return `${String(shape)}${score}`
    })
    .join(' | ')
  const hasSiteFit = typeof siteCheck?.fits_inside_site === 'boolean'
  const scenarioForLabel = selectedScenario ?? activeScenario
  const scenarioLabel = scenarioForLabel
    ? `${scenarioForLabel.name} - ${scenarioForLabel.strategy.replaceAll('_', ' ')} ${scenarioForLabel.state.buildingType} - ${formatPercent(scenarioForLabel.score)}`
    : ''
  const scenarioLabelPrefix = selectedScenario ? 'Selected scenario' : 'Active scenario'
  const cards = [
    ['Site area', `${metrics.siteArea.toFixed(1)} m²`],
    ['Footprint', `${metrics.footprintArea.toFixed(1)} m²`],
    ['GFA', `${metrics.gfa.toFixed(1)} m²`],
    ['FSR', metrics.fsr.toFixed(2)],
    ['Site coverage', `${(metrics.siteCoverage * 100).toFixed(1)}%`],
    ['Open space', `${metrics.openSpace.toFixed(1)} m²`],
    ['Perimeter', `${metrics.perimeter.toFixed(1)} m`],
    ['Height', `${metrics.height.toFixed(1)} m`],
  ]

  return (
    <aside className="metrics-panel">
      <div className="panel-heading">
        <span>Live calculation</span>
        <h2>Design metrics</h2>
      </div>
      <div className="metric-grid">
        {cards.map(([label, value]) => (
          <div className="metric-card" key={label}>
            <small>{label}</small>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="design-summary">
        <small>Current design</small>
        <strong>{design.buildingStyle} {design.buildingType}</strong>
        <span>{design.floors} floors · Iteration {design.iteration}</span>
        {scenarioLabel && <span>{scenarioLabelPrefix}: {scenarioLabel}</span>}
      </div>
      {evaluation && (
        <>
          <div className="intent-evaluation">
            <small>Intent evaluation</small>
            <strong>{evaluation.intent_family?.replaceAll('_', ' ') ?? 'semantic intent'}</strong>
            {llmTrace?.provider && (
              <span>
                LLM provider: {llmTrace.provider}
                {llmTrace.model ? ` - Model: ${llmTrace.model}` : ''}
              </span>
            )}
            {goals.length > 0 && <span>Goals: {goals.map((goal) => goal.replaceAll('_', ' ')).join(', ')}</span>}
            {avoid.length > 0 && <span>Avoid: {avoid.map((item) => item.replaceAll('_', ' ')).join(', ')}</span>}
            {candidateSummary && <span>Candidates: {candidateSummary}</span>}
            {targetSummary && <span>{targetSummary}</span>}
            {siteCheck && hasSiteFit && (
              <span>
                Site fit: {siteCheck.fits_inside_site ? 'inside boundary' : siteCheck.message}
              </span>
            )}
            {autofitProposal?.available && <span>Auto-fit pending: {autofitProposal.message}</span>}
            {typeof evaluation.overall_score === 'number' && (
              <span>Score {(evaluation.overall_score * 100).toFixed(0)}%</span>
            )}
            {operations.length > 0 && <em>{operations.join(' -> ')}</em>}
          </div>
          <AgentAuditPanel evaluation={evaluation} />
        </>
      )}
    </aside>
  )
}
