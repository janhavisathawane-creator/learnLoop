import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import subject from '../fixtures/subject.created.json'
import { addDaysISO, todayISO } from '../lib/dates'
import { SessionProvider } from '../state/session'
import Onboarding from './Onboarding'
import TopicReview from './TopicReview'

const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

function renderApp() {
  const router = createMemoryRouter(
    [
      { path: '/', element: <Onboarding /> },
      { path: '/topics', element: <TopicReview /> },
    ],
    { initialEntries: ['/'] },
  )
  render(
    <SessionProvider>
      <RouterProvider router={router} />
    </SessionProvider>,
  )
}

function fillForm() {
  fireEvent.change(screen.getByLabelText('Your name'), { target: { value: 'Asha' } })
  fireEvent.change(screen.getByLabelText(/Study time per day/), { target: { value: '120' } })
  fireEvent.change(screen.getByLabelText(/Exam date/), { target: { value: addDaysISO(todayISO(), 9) } })
  fireEvent.change(screen.getByLabelText('Subject'), { target: { value: 'Data Structures' } })
  const file = new File(['%PDF-1.4'], 'syllabus.pdf', { type: 'application/pdf' })
  fireEvent.change(screen.getByLabelText(/Syllabus/), { target: { files: [file] } })
}

afterEach(() => vi.unstubAllGlobals())

describe('onboarding flow', () => {
  it('shows field errors and sends nothing when the form is empty', () => {
    vi.stubGlobal('fetch', vi.fn())
    renderApp()
    fireEvent.click(screen.getByRole('button', { name: 'Extract topics' }))
    expect(screen.getByText('Enter your name.')).toBeTruthy()
    expect(screen.getByText('Choose your syllabus PDF.')).toBeTruthy()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('creates the student and subject, then shows the topics to review', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn()
        .mockResolvedValueOnce(json(201, { id: 1, name: 'Asha', minutesPerDay: 120 }))
        .mockResolvedValueOnce(json(201, subject)),
    )
    renderApp()
    fillForm()
    fireEvent.click(screen.getByRole('button', { name: 'Extract topics' }))

    expect(await screen.findByRole('heading', { name: 'Check your topics' })).toBeTruthy()
    expect(screen.getByRole('rowheader', { name: /Binary Search/ })).toBeTruthy()
    expect(screen.getByText(/study times are estimates/)).toBeTruthy()

    const [studentCall, subjectCall] = fetch.mock.calls
    expect(studentCall[0]).toBe('/api/students')
    expect(JSON.parse(studentCall[1].body)).toEqual({ name: 'Asha', minutesPerDay: 120 })
    expect(subjectCall[0]).toBe('/api/subjects')
    expect(subjectCall[1].body.get('studentId')).toBe('1')
  })

  it('shows a file error next to the upload and reuses the student on retry', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn()
        .mockResolvedValueOnce(json(201, { id: 1, name: 'Asha', minutesPerDay: 120 }))
        .mockResolvedValueOnce(json(422, { error: 'NO_TEXT_IN_PDF', message: 'No text.', details: [] }))
        .mockResolvedValueOnce(json(201, subject)),
    )
    renderApp()
    fillForm()
    fireEvent.click(screen.getByRole('button', { name: 'Extract topics' }))
    expect(await screen.findByText(/may be a scanned image/)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Extract topics' }))
    await screen.findByRole('heading', { name: 'Check your topics' })
    expect(fetch.mock.calls.map((c) => c[0])).toEqual(['/api/students', '/api/subjects', '/api/subjects'])
  })

  it('blocks saving when prerequisites form a loop', async () => {
    sessionStorage.setItem('learnloop.onboarding', JSON.stringify({ student: { id: 1 }, subject }))
    vi.stubGlobal('fetch', vi.fn())
    const router = createMemoryRouter([{ path: '/topics', element: <TopicReview /> }], { initialEntries: ['/topics'] })
    render(
      <SessionProvider>
        <RouterProvider router={router} />
      </SessionProvider>,
    )
    // Recursion (3) already comes before Trees (4); making Recursion need Trees closes a loop.
    fireEvent.change(screen.getByLabelText('Add a prerequisite to Recursion'), { target: { value: '4' } })
    expect(screen.getByText(/go round in a loop/)).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Save topics' }).disabled).toBe(true)
    await waitFor(() => expect(fetch).not.toHaveBeenCalled())
  })
})
