import { apiMessages } from '@/shared/i18n/api'

export interface ApiErrorPayload {
  error?: {
    code?: string
    message?: string
  }
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

const API_BASE_URL =
  (import.meta.env.VITE_API_URL || '/api/v1').replace(/\/$/, '')

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { body, headers, ...rest } = options
  const url = path.startsWith('http') ? path : `${API_BASE_URL}${path}`

  let response: Response
  try {
    response = await fetch(url, {
      ...rest,
      credentials: 'include',
      headers: {
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(0, 'NETWORK_ERROR', apiMessages.networkError)
  }

  if (!response.ok) {
    let code = 'HTTP_ERROR'
    let message = response.statusText || apiMessages.requestFailed

    try {
      const data: unknown = await response.json()
      if (typeof data === 'object' && data !== null && 'error' in data) {
        const detail = data.error
        if (typeof detail === 'object' && detail !== null) {
          if ('code' in detail && typeof detail.code === 'string') code = detail.code
          if ('message' in detail && typeof detail.message === 'string') message = detail.message
        }
      }
    } catch {
      // Keep fallback status error when response body is not JSON
    }

    throw new ApiError(response.status, code, message)
  }

  if (response.status === 204) {
    return undefined as T
  }

  try {
    return (await response.json()) as T
  } catch {
    throw new ApiError(response.status, 'INVALID_RESPONSE', apiMessages.invalidResponse)
  }
}
