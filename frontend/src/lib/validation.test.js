import { describe, expect, it } from 'vitest'
import { findPrerequisiteCycle, validateOnboarding, validateTopics } from './validation'

const pdf = (size = 1000, name = 'syllabus.pdf', type = 'application/pdf') => ({ size, name, type })
const valid = { name: 'Asha', minutesPerDay: '90', examDate: '2026-12-28', subjectName: 'Data Structures', syllabus: pdf() }
const TODAY = '2026-12-19'

describe('validateOnboarding', () => {
  it('accepts a complete form', () => {
    expect(validateOnboarding(valid, TODAY)).toEqual({})
  })

  it('requires every field', () => {
    const errors = validateOnboarding({ name: ' ', minutesPerDay: '', examDate: '', subjectName: '', syllabus: null }, TODAY)
    expect(Object.keys(errors).sort()).toEqual(['examDate', 'minutesPerDay', 'name', 'subjectName', 'syllabus'])
  })

  it.each([
    ['14', true],
    ['15', false],
    ['600', false],
    ['601', true],
    ['90.5', true],
    ['-20', true],
    ['abc', true],
  ])('minutesPerDay %s -> error: %s', (minutes, hasError) => {
    expect(!!validateOnboarding({ ...valid, minutesPerDay: minutes }, TODAY).minutesPerDay).toBe(hasError)
  })

  it.each([
    ['2026-12-18', true],
    ['2026-12-19', true],
    ['2026-12-20', false],
  ])('examDate %s -> error: %s', (examDate, hasError) => {
    expect(!!validateOnboarding({ ...valid, examDate }, TODAY).examDate).toBe(hasError)
  })

  it('rejects non-PDF, empty and oversized files', () => {
    expect(validateOnboarding({ ...valid, syllabus: pdf(10, 'notes.docx', 'application/msword') }, TODAY).syllabus).toMatch(/PDF/)
    expect(validateOnboarding({ ...valid, syllabus: pdf(0) }, TODAY).syllabus).toMatch(/empty/)
    expect(validateOnboarding({ ...valid, syllabus: pdf(10 * 1024 * 1024 + 1) }, TODAY).syllabus).toMatch(/10 MB/)
    expect(validateOnboarding({ ...valid, syllabus: pdf(10 * 1024 * 1024) }, TODAY).syllabus).toBeUndefined()
  })

  it('accepts a .pdf name when the browser gives no MIME type', () => {
    expect(validateOnboarding({ ...valid, syllabus: pdf(10, 'Syllabus.PDF', '') }, TODAY).syllabus).toBeUndefined()
  })
})

describe('validateTopics', () => {
  it('flags weights and minutes out of range', () => {
    const errors = validateTopics([
      { id: 1, examWeight: '0', baseMinutes: '14' },
      { id: 2, examWeight: '100', baseMinutes: '600' },
    ])
    expect(errors).toEqual({ 1: { examWeight: '1–100', baseMinutes: '15–600' } })
  })
})

describe('findPrerequisiteCycle', () => {
  it('returns null when there is a valid order', () => {
    expect(findPrerequisiteCycle([
      { id: 1, prerequisiteIds: [] },
      { id: 2, prerequisiteIds: [1] },
      { id: 3, prerequisiteIds: [1, 2] },
    ])).toBeNull()
  })

  it('finds a loop and closes it', () => {
    expect(findPrerequisiteCycle([
      { id: 1, prerequisiteIds: [3] },
      { id: 2, prerequisiteIds: [1] },
      { id: 3, prerequisiteIds: [2] },
    ])).toEqual([1, 3, 2, 1])
  })

  it('treats a self-reference as a loop', () => {
    expect(findPrerequisiteCycle([{ id: 4, prerequisiteIds: [4] }])).toEqual([4, 4])
  })

  it('ignores ids that are not topics', () => {
    expect(findPrerequisiteCycle([{ id: 1, prerequisiteIds: [99] }])).toBeNull()
  })
})
