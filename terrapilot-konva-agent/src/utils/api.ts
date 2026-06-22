import type {
  AgentChatResponse,
  DesignState,
  Point,
} from '../types/designState'

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'
const REQUEST_TIMEOUT = 1200

async function postJson<T>(path: string, body: unknown): Promise<T | null> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    })
    if (!response.ok) return null
    return await response.json() as T
  } catch {
    return null
  } finally {
    window.clearTimeout(timeout)
  }
}

export function chatWithBackend(
  prompt: string,
  state: DesignState | null,
): Promise<AgentChatResponse | null> {
  return postJson<AgentChatResponse>('/api/agent/chat', { prompt, state })
}

export function moveVertexWithBackend(
  state: DesignState,
  vertexIndex: number,
  point: Point,
): Promise<DesignState | null> {
  return postJson<DesignState>('/api/geometry/move-vertex', {
    state,
    vertexIndex,
    point,
  })
}

export function updateMetricsWithBackend(
  state: DesignState,
): Promise<DesignState | null> {
  return postJson<DesignState>('/api/metrics/update', { state })
}
