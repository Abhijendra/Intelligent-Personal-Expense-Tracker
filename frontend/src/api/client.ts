// Every call to the backend goes through this file.
import type { CategoryResult, Dashboard, UploadResult, User } from './types'

const GENERIC_ERROR = 'Something went wrong. Please try again.'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR
}

// AuthProvider sets this so that an expired session signs the user out.
let handleUnauthorized = () => {}

export function onUnauthorized(handler: () => void) {
  handleUnauthorized = handler
}

function toApiError(status: number, body: unknown): ApiError {
  if (status === 401) handleUnauthorized()
  // FastAPI puts its message in `detail`; validation errors send a list there instead
  const detail = (body as { detail?: unknown } | null)?.detail
  return new ApiError(status, typeof detail === 'string' ? detail : GENERIC_ERROR)
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, options)
  if (!response.ok) {
    throw toApiError(response.status, await response.json().catch(() => null))
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
}

export const getMe = () => request<User>('/me')

export const login = (email: string, password: string) => post<User>('/login', { email, password })

export const logout = () => post<void>('/logout')

export function getDashboard(startDate: string, endDate: string, signal: AbortSignal) {
  const params = new URLSearchParams({ start_date: startDate, end_date: endDate })
  return request<Dashboard>(`/dashboard?${params}`, { signal })
}

export const refreshCategories = () => post<{ status: string; updated: number }>('/refresh-categories')

export const setTransactionCategory = (id: number, category: string) =>
  post<CategoryResult>(`/transactions/${id}/category`, { category })

/** Uses XMLHttpRequest because fetch cannot report upload progress. */
export function uploadStatement(file: File, onProgress: (percent: number) => void) {
  return new Promise<UploadResult>((resolve, reject) => {
    const form = new FormData()
    form.append('statement', file)

    const xhr = new XMLHttpRequest()
    xhr.open('POST', '/api/upload')
    xhr.responseType = 'json'
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress((e.loaded / e.total) * 100)
    }
    xhr.onload = () => {
      if (xhr.status === 200) resolve(xhr.response)
      else reject(toApiError(xhr.status, xhr.response))
    }
    xhr.onerror = () => reject(new Error('Network error'))
    xhr.send(form)
  })
}
