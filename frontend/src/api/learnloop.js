// The calls the onboarding flow makes to Spring Boot.
//
// The public request/response shapes are not in docs/contracts yet (requested on PR #2).
// Until they are, the shapes below are our working assumption, based on the shared rules in
// docs/contracts/README.md and the /ai/topics contract. They live only in this file and in
// src/fixtures, so aligning with the final contract is a one-file change.

import { request } from './client'
import * as fixtures from './fixtures'

export const USE_FIXTURES = import.meta.env.VITE_USE_FIXTURES === 'true'

// Topic extraction is the slowest call: Python answers within 50 s and Spring waits up to 60 s.
const SUBJECT_UPLOAD_TIMEOUT_MS = 65_000

/** POST /students  { name, minutesPerDay } -> { id, name, minutesPerDay } */
export async function createStudent({ name, minutesPerDay }) {
  if (USE_FIXTURES) return fixtures.createStudent({ name, minutesPerDay })
  return request('/students', { method: 'POST', json: { name, minutesPerDay } })
}

/**
 * POST /subjects (multipart: file, name, examDate, studentId)
 * -> { id, studentId, name, examDate, topics: Topic[], warnings: {code, message}[] }
 * Topic: { id, name, examWeight, baseMinutes, mastery, prerequisiteIds, sourcePages }
 */
export async function createSubject({ file, name, examDate, studentId }) {
  if (USE_FIXTURES) return fixtures.createSubject({ file, name, examDate, studentId })
  const form = new FormData()
  form.append('file', file)
  form.append('name', name)
  form.append('examDate', examDate)
  form.append('studentId', String(studentId))
  return request('/subjects', { method: 'POST', form, timeoutMs: SUBJECT_UPLOAD_TIMEOUT_MS })
}

/**
 * PUT /subjects/{id}/topics  { topics: [{ id, examWeight, baseMinutes, prerequisiteIds }] }
 * -> the subject, as returned by POST /subjects
 */
export async function updateTopics(subjectId, topics) {
  const payload = {
    topics: topics.map(({ id, examWeight, baseMinutes, prerequisiteIds }) => ({
      id,
      examWeight,
      baseMinutes,
      prerequisiteIds,
    })),
  }
  if (USE_FIXTURES) return fixtures.updateTopics(subjectId, payload)
  return request(`/subjects/${subjectId}/topics`, { method: 'PUT', json: payload })
}
