/**
 * Normalize API errors to a consistent shape.
 */

export interface NormalizedError {
  message: string;
  status?: number;
  details?: Record<string, any>;
}

export function parseApiError(error: any): NormalizedError {
  // Handle network errors
  if (error instanceof TypeError && error.message === 'Failed to fetch') {
    return {
      message: 'Network error. Check your connection and try again.',
      status: 0,
    };
  }

  // Handle HTTP errors from fetch
  if (error.status !== undefined && error.message) {
    return {
      message: error.message,
      status: error.status,
      details: error.details,
    };
  }

  // Handle generic errors
  if (error instanceof Error) {
    return {
      message: error.message || 'An unexpected error occurred.',
    };
  }

  // Fallback for unknown error shapes
  return {
    message: typeof error === 'string' ? error : 'Unknown error occurred.',
  };
}

/**
 * Helper to throw formatted API errors.
 */
export function createApiError(
  message: string,
  status?: number,
  details?: Record<string, any>
): Error & NormalizedError {
  const error = new Error(message) as Error & NormalizedError;
  error.status = status;
  error.details = details;
  return error;
}
