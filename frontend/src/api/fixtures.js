// Sample-data mode (VITE_USE_FIXTURES=true): answers like the backend would, with a short delay,
// so every screen can be built and demoed before the Spring mocks exist.
//
// Upload a file whose name contains "no-text", "not-syllabus" or "offline" to see those error states.

import { ApiError } from './client'
import subjectFixture from '../fixtures/subject.created.json'
import noTextError from '../fixtures/subject.no-text.error.json'

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

let nextStudentId = 1

export async function createStudent({ name, minutesPerDay }) {
  await wait(300)
  return { data: { id: nextStudentId++, name, minutesPerDay }, mock: true }
}

export async function createSubject({ file, name, examDate, studentId }) {
  await wait(2500) // topic extraction is slow for real; keep the loading state visible
  const fileName = (file?.name || '').toLowerCase()
  if (fileName.includes('no-text')) throw new ApiError({ status: 422, ...noTextError, code: noTextError.error })
  if (fileName.includes('not-syllabus')) {
    throw new ApiError({
      status: 422,
      code: 'NO_TOPICS_FOUND',
      message: 'This PDF does not look like a syllabus.',
    })
  }
  if (fileName.includes('offline')) {
    throw new ApiError({
      status: 502,
      code: 'PYTHON_SERVICE_UNAVAILABLE',
      message: 'The AI service did not answer.',
    })
  }
  return { data: { ...structuredClone(subjectFixture), name, examDate, studentId }, mock: true }
}

export async function updateTopics(subjectId, payload) {
  await wait(600)
  const byId = new Map(payload.topics.map((t) => [t.id, t]))
  const topics = subjectFixture.topics.map((t) => ({ ...t, ...byId.get(t.id) }))
  return { data: { ...structuredClone(subjectFixture), id: subjectId, topics, warnings: [] }, mock: true }
}
