import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, request } from './client'

const respond = (status, body, headers = {}) =>
  vi.fn().mockResolvedValue(new Response(body === undefined ? null : JSON.stringify(body), { status, headers }))

afterEach(() => vi.unstubAllGlobals())

describe('request', () => {
  it('returns data and reads the X-Mock-Data header', async () => {
    vi.stubGlobal('fetch', respond(200, { id: 7 }, { 'X-Mock-Data': 'true' }))
    await expect(request('/students', { method: 'POST', json: { name: 'A' } })).resolves.toEqual({ data: { id: 7 }, mock: true })
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('/api/students')
    expect(init.headers['Content-Type']).toBe('application/json')
  })

  it('turns the shared error body into an ApiError', async () => {
    vi.stubGlobal('fetch', respond(400, { error: 'VALIDATION_FAILED', message: 'Some fields are invalid.', details: ['minutesPerDay: too small'] }))
    const err = await request('/students').catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 400, code: 'VALIDATION_FAILED', details: ['minutesPerDay: too small'] })
  })

  it('handles a body that is not the shared error shape', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>Bad gateway</html>', { status: 502 })))
    await expect(request('/plan')).rejects.toMatchObject({ status: 502, code: 'UNEXPECTED_RESPONSE' })
  })

  it('reports a network failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(request('/plan')).rejects.toMatchObject({ status: 0, code: 'NETWORK_ERROR' })
  })

  it('does not set a JSON content type for uploads', async () => {
    vi.stubGlobal('fetch', respond(201, { id: 1 }))
    const form = new FormData()
    await request('/subjects', { method: 'POST', form })
    expect(fetch.mock.calls[0][1].headers['Content-Type']).toBeUndefined()
    expect(fetch.mock.calls[0][1].body).toBe(form)
  })
})
