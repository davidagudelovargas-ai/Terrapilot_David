import type {
  DesignState,
  GeoContext,
  ScenarioCollection,
  ScenarioState,
  SiteGeoJson,
} from '../types/designState'

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
const TIMEOUT_MS = 8000
const CHAT_TIMEOUT_MS = 60000

export type ApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; message: string; status?: number; timedOut?: boolean }

type AgentChatBackendResponse = {
  message: string
  action: string
  command_type: string
  state: DesignState | null
  metrics_delta: Record<string, number>
  reasoning: string
  raw_backend_result: Record<string, unknown>
  derived_scenario?: ScenarioState
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T | null> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), TIMEOUT_MS)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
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

function errorMessageFromBody(body: unknown, fallback: string) {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail?: unknown }).detail
    if (typeof detail === 'string') return detail
    if (detail) return JSON.stringify(detail)
  }
  if (body && typeof body === 'object' && 'message' in body) {
    const message = (body as { message?: unknown }).message
    if (typeof message === 'string') return message
  }
  return fallback
}

async function requestApiResult<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = TIMEOUT_MS,
): Promise<ApiResult<T>> {
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
      signal: controller.signal,
    })
    const body = await response.json().catch(() => null)
    if (!response.ok) {
      return {
        ok: false,
        status: response.status,
        message: errorMessageFromBody(body, `Backend request failed with status ${response.status}.`),
      }
    }
    return { ok: true, data: body as T }
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      return {
        ok: false,
        timedOut: true,
        message: `LLM request timed out after ${Math.round(timeoutMs / 1000)}s.`,
      }
    }
    return {
      ok: false,
      message: error instanceof Error ? error.message : 'Could not reach the backend.',
    }
  } finally {
    window.clearTimeout(timeout)
  }
}

export function checkBackendHealth() {
  return requestJson<{ ok: boolean; service: string }>('/api/health')
}

export function generateShapeFromBackend(request: Record<string, unknown>) {
  return requestJson<Record<string, unknown>>('/api/shape/generate', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

export function editControlPointOnBackend(request: Record<string, unknown>) {
  return requestJson<Record<string, unknown>>('/api/shape/edit-control-point', {
    method: 'POST',
    body: JSON.stringify(request),
  })
}

export function sendAgentChatToBackend(
  prompt: string,
  state: DesignState | null,
  parentScenarioId?: string | null,
) {
  return requestApiResult<AgentChatBackendResponse>('/api/agent/chat', {
    method: 'POST',
    body: JSON.stringify({
      prompt,
      state,
      parent_scenario_id: parentScenarioId ?? null,
    }),
  }, CHAT_TIMEOUT_MS)
}

export function generateScenariosOnBackend(
  prompt: string,
  siteGeoJson: SiteGeoJson,
  geoContext?: GeoContext,
) {
  return requestJson<ScenarioCollection>('/api/agent/scenarios', {
    method: 'POST',
    body: JSON.stringify({
      prompt,
      site_geojson: siteGeoJson,
      geo_context: geoContext ?? {},
    }),
  })
}
