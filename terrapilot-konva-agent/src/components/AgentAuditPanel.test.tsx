import AgentAuditPanel from './AgentAuditPanel'
import type { IntentEvaluation } from '../types/designState'

const evaluation: IntentEvaluation = {
  intent_family: 'scenario_generation',
  overall_score: 0.86,
  agent_loop: {
    graph_trace: ['reason_node', 'plan_node', 'tool_node', 'evaluate_node', 'commit_node'],
    reason_source: 'fallback',
    iterations: 1,
    candidate_count: 3,
    candidate_scores: [
      {
        candidate_id: 'candidate-1',
        building_type: 'O',
        strategy: 'courtyard',
        score: 0.86,
        scores: { site_fit: 0.9 },
      },
    ],
    selected_candidate_id: 'candidate-1',
    rejected_candidates: [
      { candidate_id: 'candidate-2', building_type: 'I', score: 0.64 },
    ],
    final_route: 'commit',
    final_decision: 'Selected O from 3 evaluated candidates.',
  },
}

export const agentAuditPanelTypeCheck = <AgentAuditPanel evaluation={evaluation} />
