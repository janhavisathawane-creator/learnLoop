// Client-side checks. The backend validates again; these only give faster, clearer feedback.

import { daysBetween } from './dates'

export const LIMITS = {
  nameMax: 80,
  subjectNameMax: 100,
  minutesPerDayMin: 15,
  minutesPerDayMax: 600,
  pdfMaxBytes: 10 * 1024 * 1024,
  examWeightMin: 1,
  examWeightMax: 100,
  baseMinutesMin: 15,
  baseMinutesMax: 600,
}

const isWholeNumber = (value) => /^\d+$/.test(String(value).trim())

/** @returns {Record<string, string>} field name -> message; empty when valid */
export function validateOnboarding(values, today) {
  const errors = {}

  const name = values.name.trim()
  if (!name) errors.name = 'Enter your name.'
  else if (name.length > LIMITS.nameMax) errors.name = `Keep your name under ${LIMITS.nameMax} characters.`

  const minutes = String(values.minutesPerDay).trim()
  if (!minutes) errors.minutesPerDay = 'Enter how many minutes you can study each day.'
  else if (!isWholeNumber(minutes)) errors.minutesPerDay = 'Use whole minutes, for example 90.'
  else if (Number(minutes) < LIMITS.minutesPerDayMin || Number(minutes) > LIMITS.minutesPerDayMax) {
    errors.minutesPerDay = `Choose between ${LIMITS.minutesPerDayMin} and ${LIMITS.minutesPerDayMax} minutes a day.`
  }

  if (!values.examDate) errors.examDate = 'Pick your exam date.'
  else if (daysBetween(today, values.examDate) < 1) errors.examDate = 'The exam date must be after today.'

  const subjectName = values.subjectName.trim()
  if (!subjectName) errors.subjectName = 'Enter the subject name.'
  else if (subjectName.length > LIMITS.subjectNameMax) {
    errors.subjectName = `Keep the subject name under ${LIMITS.subjectNameMax} characters.`
  }

  const file = values.syllabus
  if (!file) errors.syllabus = 'Choose your syllabus PDF.'
  else if (!isPdf(file)) errors.syllabus = 'The syllabus must be a PDF file.'
  else if (file.size === 0) errors.syllabus = 'That file is empty.'
  else if (file.size > LIMITS.pdfMaxBytes) errors.syllabus = 'The PDF must be 10 MB or smaller.'

  return errors
}

function isPdf(file) {
  return file.type === 'application/pdf' || /\.pdf$/i.test(file.name || '')
}

/** @returns {Record<string, {examWeight?: string, baseMinutes?: string}>} topic id -> field messages */
export function validateTopics(topics) {
  const errors = {}
  for (const topic of topics) {
    const fieldErrors = {}
    const w = String(topic.examWeight).trim()
    if (!isWholeNumber(w) || Number(w) < LIMITS.examWeightMin || Number(w) > LIMITS.examWeightMax) {
      fieldErrors.examWeight = `${LIMITS.examWeightMin}–${LIMITS.examWeightMax}`
    }
    const m = String(topic.baseMinutes).trim()
    if (!isWholeNumber(m) || Number(m) < LIMITS.baseMinutesMin || Number(m) > LIMITS.baseMinutesMax) {
      fieldErrors.baseMinutes = `${LIMITS.baseMinutesMin}–${LIMITS.baseMinutesMax}`
    }
    if (Object.keys(fieldErrors).length) errors[topic.id] = fieldErrors
  }
  return errors
}

/**
 * Finds one prerequisite loop, if any.
 * `a -> b` means topic a lists b as a prerequisite (same direction as docs/contracts/engine-plan.md).
 * @returns {number[] | null} e.g. [1, 2, 3, 1], or null when there is no loop
 */
export function findPrerequisiteCycle(topics) {
  const requires = new Map(topics.map((t) => [t.id, t.prerequisiteIds || []]))
  const state = new Map() // undefined = unvisited, 1 = on the current path, 2 = done
  const path = []

  const visit = (id) => {
    state.set(id, 1)
    path.push(id)
    for (const next of requires.get(id) || []) {
      if (!requires.has(next)) continue
      if (state.get(next) === 1) return [...path.slice(path.indexOf(next)), next]
      if (state.get(next) === undefined) {
        const found = visit(next)
        if (found) return found
      }
    }
    path.pop()
    state.set(id, 2)
    return null
  }

  for (const id of [...requires.keys()].sort((a, b) => a - b)) {
    if (state.get(id) === undefined) {
      const found = visit(id)
      if (found) return found
    }
  }
  return null
}
