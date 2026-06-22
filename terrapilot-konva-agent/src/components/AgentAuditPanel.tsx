import { useState } from 'react'
import type {
  CandidateScore,
  IntentEvaluation,
  RejectedCandidate,
} from '../types/designState'

type Props = { evaluation: IntentEvaluation }
type AuditTab = 'design' | 'developer'

function formatLabel(value: string | null | undefined, fallback: string) {
  if (!value) return fallback
  return value.replaceAll('_', ' ')
}

function formatPercent(value: number | null | undefined) {
  return typeof value === 'number' ? `${(value * 100).toFixed(0)}%` : 'n/a'
}

function formatValue(value: unknown) {
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'boolean') return value ? 'yes' : 'no'
  if (value && typeof value === 'object') return JSON.stringify(value)
  return value === undefined || value === null || value === '' ? 'n/a' : String(value)
}

function candidateName(candidate: CandidateScore | RejectedCandidate) {
  const id = candidate.candidate_id ?? 'candidate'
  const type = candidate.building_type ? ` ${candidate.building_type}` : ''
  return `${id}${type}`
}

export default function AgentAuditPanel({ evaluation }: Props) {
  const [activeTab, setActiveTab] = useState<AuditTab>('design')
  const loop = evaluation.agent_loop
  if (!loop) return null

  const selected = loop.candidate_scores.find(
    (candidate) => candidate.candidate_id === loop.selected_candidate_id,
  )
  const selectedLabel = selected
    ? `${candidateName(selected)} at ${formatPercent(selected.score)}`
    : loop.selected_candidate_id ?? 'Selected candidate'
  const rejected = loop.rejected_candidates.slice(0, 4)
  const graphTrace = loop.graph_trace.map((node) => formatLabel(node, 'node')).join(' -> ')
  const toolParameters = Object.entries(evaluation.tool_parameters ?? {})
    .filter(([key]) => key !== 'must_fit_site')
    .map(([key, value]) => `${formatLabel(key, key)}: ${formatValue(value)}`)
    .join(' | ')
  const alternatives = evaluation.shape_alternatives_tested?.join(', ') ?? ''

  return (
    <section className="agent-audit-panel">
      <div className="agent-audit-heading">
        <small>Agent audit</small>
        <div className="agent-audit-tabs" role="tablist" aria-label="Agent audit views">
          <button
            type="button"
            className={activeTab === 'design' ? 'active' : ''}
            onClick={() => setActiveTab('design')}
            role="tab"
            aria-selected={activeTab === 'design'}
          >
            Design
          </button>
          <button
            type="button"
            className={activeTab === 'developer' ? 'active' : ''}
            onClick={() => setActiveTab('developer')}
            role="tab"
            aria-selected={activeTab === 'developer'}
          >
            Developer
          </button>
        </div>
      </div>

      {activeTab === 'design' ? (
        <div className="agent-audit-design" role="tabpanel">
          <strong>{formatLabel(evaluation.intent_family, 'Design intent')}</strong>
          <span>{loop.final_decision}</span>
          <dl className="agent-audit-facts">
            {evaluation.selected_tool && (
              <div>
                <dt>Tool</dt>
                <dd>{formatLabel(evaluation.selected_tool, 'tool')}</dd>
              </div>
            )}
            {evaluation.tool_result?.final_result && (
              <div>
                <dt>Result</dt>
                <dd>{formatLabel(evaluation.tool_result.final_result, 'result')}</dd>
              </div>
            )}
            <div>
              <dt>Selected</dt>
              <dd>{selectedLabel}</dd>
            </div>
            <div>
              <dt>Score</dt>
              <dd>{formatPercent(evaluation.overall_score ?? selected?.score)}</dd>
            </div>
          </dl>
          {toolParameters && (
            <div className="agent-audit-rejections">
              <small>Tool parameters</small>
              <span>{toolParameters}</span>
            </div>
          )}
          {rejected.length > 0 && (
            <div className="agent-audit-rejections">
              <small>Discarded alternatives</small>
              {rejected.map((candidate) => (
                <span key={candidate.candidate_id ?? candidateName(candidate)}>
                  {candidateName(candidate)} - {formatPercent(candidate.score)}
                </span>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="agent-audit-developer" role="tabpanel">
          <dl className="agent-audit-facts">
            <div>
              <dt>Source</dt>
              <dd>{loop.reason_source}</dd>
            </div>
            <div>
              <dt>Route</dt>
              <dd>{loop.final_route}</dd>
            </div>
            <div>
              <dt>Iterations</dt>
              <dd>{loop.iterations}</dd>
            </div>
            <div>
              <dt>Candidates</dt>
              <dd>{loop.candidate_count}</dd>
            </div>
          </dl>
          {graphTrace && <code className="agent-audit-trace">{graphTrace}</code>}
          {(evaluation.exact_result || typeof evaluation.autofit_attempted === 'boolean' || alternatives) && (
            <dl className="agent-audit-facts">
              {evaluation.exact_result && (
                <div>
                  <dt>Exact</dt>
                  <dd>{formatLabel(evaluation.exact_result, 'result')}</dd>
                </div>
              )}
              {typeof evaluation.autofit_attempted === 'boolean' && (
                <div>
                  <dt>Auto-fit</dt>
                  <dd>{evaluation.autofit_attempted ? 'attempted' : 'not needed'}</dd>
                </div>
              )}
              {alternatives && (
                <div>
                  <dt>Alternatives</dt>
                  <dd>{alternatives}</dd>
                </div>
              )}
              {evaluation.tool_result?.site_fit?.message && (
                <div>
                  <dt>Site fit</dt>
                  <dd>{evaluation.tool_result.site_fit.message}</dd>
                </div>
              )}
            </dl>
          )}
          <div className="agent-audit-score-list">
            {loop.candidate_scores.map((candidate) => {
              const isSelected = candidate.candidate_id === loop.selected_candidate_id
              return (
                <div
                  className={`agent-audit-score-row ${isSelected ? 'selected' : ''}`}
                  key={candidate.candidate_id ?? candidateName(candidate)}
                >
                  <span>{candidateName(candidate)}</span>
                  <small>{formatLabel(candidate.strategy, 'strategy')}</small>
                  <strong>{formatPercent(candidate.score)}</strong>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </section>
  )
}
