// Turns an ApiError into something a student can act on.

const MESSAGES = {
  // Upload problems the student can fix
  INVALID_FILE: 'That file could not be read as a PDF. It may be damaged or password-protected. Try another file.',
  FILE_TOO_LARGE: 'That PDF is larger than 10 MB. Please upload a smaller file.',
  NO_TEXT_IN_PDF: 'No text could be read from this PDF. It may be a scanned image. Please upload a PDF with selectable text.',
  NO_TOPICS_FOUND: 'This PDF does not look like a syllabus. Please upload the syllabus for this subject.',
  // Input problems
  VALIDATION_FAILED: 'Some fields are invalid.',
  MALFORMED_JSON: 'The request could not be read. Please try again.',
  // Server / service problems the student cannot fix
  AI_ERROR: 'The topic extractor had a problem. Please try again in a minute.',
  ENGINE_ERROR: 'The planner had a problem. Please try again in a minute.',
  PYTHON_SERVICE_UNAVAILABLE: 'The AI service is not responding right now. Please try again in a minute.',
  INTERNAL_ERROR: 'Something went wrong on the server. Please try again.',
  NOT_FOUND: 'That item no longer exists. Please start again.',
  NETWORK_ERROR: 'Could not reach the server. Check that the backend is running, then try again.',
  TIMEOUT: 'The server took too long to answer. Please try again.',
}

/** Codes that are about the uploaded file, so the UI shows them next to the file field. */
export const FILE_ERROR_CODES = new Set(['INVALID_FILE', 'FILE_TOO_LARGE', 'NO_TEXT_IN_PDF', 'NO_TOPICS_FOUND', 'MISSING_PART'])

/** Codes where trying again can help. */
const RETRYABLE = new Set(['AI_ERROR', 'ENGINE_ERROR', 'PYTHON_SERVICE_UNAVAILABLE', 'INTERNAL_ERROR', 'NETWORK_ERROR', 'TIMEOUT'])

export function describeError(error) {
  const code = error?.code || 'UNEXPECTED'
  return {
    code,
    message: MESSAGES[code] || error?.message || 'Something went wrong. Please try again.',
    details: Array.isArray(error?.details) ? error.details : [],
    retryable: RETRYABLE.has(code),
  }
}
