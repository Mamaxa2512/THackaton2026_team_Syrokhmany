import type { Language, User } from '@/entities/domain'
import { apiRequest, ApiError } from '@/shared/api/client'
import { mockDelay, USE_MOCK_API } from '@/shared/api/config'
import { readMockDb, writeMockDb } from '@/shared/api/mock-db'
import { getUserTimezone } from '@/shared/lib/date'

export interface VerificationCodeResponse {
  expiresAt: string
  /** Exposed only in mock mode so testers can read the 8-digit code without Mailpit. */
  devCode?: string
}

export interface ProfileUpdatePayload {
  nickname?: string
  name?: string
  company?: string
  contacts?: string
  avatarUrl?: string | null
  locale?: Language
  showNameToAttendees?: boolean
  timezone?: string
  notificationsEnabled?: boolean
}

interface ProfileUpdateBody {
  name?: string
  locale?: Language
  timezone?: string
  notificationsEnabled?: boolean
}

function toProfileUpdateBody(payload: ProfileUpdatePayload): ProfileUpdateBody {
  const body: ProfileUpdateBody = {}
  if (payload.name !== undefined) body.name = payload.name
  if (payload.locale !== undefined) body.locale = payload.locale
  if (payload.timezone !== undefined) body.timezone = payload.timezone
  if (payload.notificationsEnabled !== undefined) {
    body.notificationsEnabled = payload.notificationsEnabled
  }
  return body
}

export async function getCurrentUser(): Promise<User | null> {
  if (USE_MOCK_API) {
    await mockDelay(60)
    return readMockDb().currentUser
  }

  try {
    return await apiRequest<User>('/users/me')
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      return null
    }
    throw err
  }
}

export async function requestVerificationCode(
  email: string,
  name?: string,
): Promise<VerificationCodeResponse> {
  if (USE_MOCK_API) {
    await mockDelay(180)
    const db = readMockDb()
    const normalized = email.trim().toLowerCase()
    const code = '48291037'
    const expiresAt = new Date(Date.now() + 10 * 60 * 1000).toISOString()
    db.pendingCodes[normalized] = {
      code,
      name: name?.trim() || undefined,
      expiresAt: Date.now() + 10 * 60 * 1000,
    }
    writeMockDb(db)
    return { expiresAt, devCode: code }
  }

  return apiRequest<VerificationCodeResponse>('/auth/verification-codes', {
    method: 'POST',
    body: { email },
  })
}

export async function signInWithCode(
  email: string,
  code: string,
): Promise<User> {
  if (USE_MOCK_API) {
    await mockDelay(200)
    const db = readMockDb()
    const normalized = email.trim().toLowerCase()
    const entry = db.pendingCodes[normalized]

    if (!entry || entry.code !== code.trim()) {
      throw new ApiError(401, 'INVALID_CODE', 'Invalid or expired 8-digit code.')
    }
    if (Date.now() > entry.expiresAt) {
      throw new ApiError(401, 'EXPIRED_CODE', 'This code has expired. Request a new one.')
    }

    delete db.pendingCodes[normalized]

    const existing = db.currentUser
    const user: User = {
      id: existing?.email === normalized ? existing.id : `user-${Date.now()}`,
      email: normalized,
      name: entry.name ?? existing?.name ?? normalized.split('@')[0],
      nickname: existing?.nickname ?? normalized.split('@')[0],
      company: existing?.company ?? 'Deutsche Telekom',
      contacts: existing?.contacts ?? '',
      avatarUrl: existing?.avatarUrl ?? null,
      showNameToAttendees: existing?.showNameToAttendees ?? true,
      locale: existing?.locale ?? 'EN',
      timezone: getUserTimezone(),
      globalRole: normalized.includes('admin') ? 'ADMIN' : 'USER',
      status: 'ACTIVE',
      notificationsEnabled: true,
    }

    db.currentUser = user
    writeMockDb(db)
    return user
  }

  const session = await apiRequest<{ user: User; expiresAt: string }>('/auth/sessions', {
    method: 'POST',
    body: { email, code },
  })
  return session.user
}

export async function signInWithPassword(
  email: string,
  password: string,
): Promise<User> {
  if (USE_MOCK_API) {
    await mockDelay(200)
    if (password.length < 6) {
      throw new ApiError(401, 'INVALID_CREDENTIALS', 'Invalid email or password.')
    }
    const db = readMockDb()
    const normalized = email.trim().toLowerCase()
    const user: User = {
      id: 'user-me',
      email: normalized,
      name: normalized.startsWith('admin') ? 'Ada Admin' : 'Your name',
      nickname: normalized.split('@')[0],
      company: 'Deutsche Telekom',
      contacts: 'linkedin.com/in/your-profile',
      avatarUrl: null,
      showNameToAttendees: true,
      locale: 'EN',
      timezone: getUserTimezone(),
      globalRole: 'ADMIN',
      status: 'ACTIVE',
      notificationsEnabled: true,
    }
    db.currentUser = user
    writeMockDb(db)
    return user
  }

  const session = await apiRequest<{ user: User; expiresAt: string }>('/auth/sessions', {
    method: 'POST',
    body: { email, password },
  })
  return session.user
}

export async function signOut(): Promise<void> {
  if (USE_MOCK_API) {
    await mockDelay(100)
    const db = readMockDb()
    db.currentUser = null
    writeMockDb(db)
    return
  }

  await apiRequest<void>('/auth/sessions/current', { method: 'DELETE' })
}

export async function updateProfile(
  payload: ProfileUpdatePayload,
): Promise<User> {
  if (USE_MOCK_API) {
    await mockDelay(150)
    const db = readMockDb()
    if (!db.currentUser) {
      throw new ApiError(401, 'UNAUTHENTICATED', 'Please sign in first.')
    }
    db.currentUser = {
      ...db.currentUser,
      ...payload,
      timezone: getUserTimezone(),
    }
    writeMockDb(db)
    return db.currentUser
  }

  return apiRequest<User>('/users/me', {
    method: 'PATCH',
    body: toProfileUpdateBody(payload),
  })
}
