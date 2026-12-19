// Dates are plain yyyy-MM-dd strings (docs/contracts/README.md), taken from the student's local calendar.

const pad = (n) => String(n).padStart(2, '0')

export function toISODate(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function todayISO(now = new Date()) {
  return toISODate(now)
}

export function addDaysISO(isoDate, days) {
  const [y, m, d] = isoDate.split('-').map(Number)
  return toISODate(new Date(y, m - 1, d + days))
}

/** Whole days from `fromISO` to `toISO` (both yyyy-MM-dd). */
export function daysBetween(fromISO, toISO) {
  const toUTC = (iso) => {
    const [y, m, d] = iso.split('-').map(Number)
    return Date.UTC(y, m - 1, d)
  }
  return Math.round((toUTC(toISO) - toUTC(fromISO)) / 86_400_000)
}

export function formatLongDate(isoDate) {
  const [y, m, d] = isoDate.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
}
