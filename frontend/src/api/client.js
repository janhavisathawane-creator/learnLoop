// Thin fetch wrapper for the Spring Boot API.
// Every error the backend sends uses { error, message, details[] } (docs/contracts/README.md),
// so callers only ever deal with ApiError.

const BASE_URL = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const DEFAULT_TIMEOUT_MS = 15_000

export class ApiError extends Error {
  constructor({ status, code, message, details = [] }) {
    super(message)
    this.name = 'ApiError'
    this.status = status // 0 when no HTTP response arrived
    this.code = code
    this.details = details
  }
}

/**
 * @param {string} path e.g. "/students"
 * @param {{ method?: string, json?: unknown, form?: FormData, timeoutMs?: number }} options
 * @returns {Promise<{ data: any, mock: boolean }>}
 */
export async function request(path, { method = 'GET', json, form, timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  const headers = { Accept: 'application/json' }
  let body
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form) {
    body = form // the browser sets the multipart boundary itself
  }

  let response
  try {
    response = await fetch(`${BASE_URL}${path}`, { method, headers, body, signal: controller.signal })
  } catch (err) {
    throw err?.name === 'AbortError'
      ? new ApiError({ status: 0, code: 'TIMEOUT', message: 'The server took too long to answer.' })
      : new ApiError({ status: 0, code: 'NETWORK_ERROR', message: 'Could not reach the server.' })
  } finally {
    clearTimeout(timer)
  }

  const data = await readBody(response)
  if (!response.ok) {
    throw toApiError(response.status, data)
  }
  return { data, mock: response.headers.get('X-Mock-Data') === 'true' }
}

async function readBody(response) {
  if (response.status === 204) return null
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

export function toApiError(status, body) {
  if (body && typeof body === 'object' && typeof body.error === 'string') {
    return new ApiError({
      status,
      code: body.error,
      message: body.message || 'Something went wrong.',
      details: Array.isArray(body.details) ? body.details.map(String) : [],
    })
  }
  return new ApiError({ status, code: 'UNEXPECTED_RESPONSE', message: `Unexpected response from the server (HTTP ${status}).` })
}
