import { LogOut } from 'lucide-react'
import { useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import type { Language, User } from '@/entities/domain'
import {
  useCurrentUser,
  useSignOut,
  useUpdateProfile,
} from '@/features/auth/use-auth'
import { CalendarConnections } from '@/features/calendar/calendar-connections'
import { USE_MOCK_API } from '@/shared/api/config'
import { getShortTimezoneName, getUserTimezone } from '@/shared/lib/date'
import { Avatar } from '@/shared/ui/avatar'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { Switch } from '@/shared/ui/switch'
import { useToast } from '@/shared/ui/toast'

const LANGUAGE_LABELS: Record<Language, string> = {
  EN: 'English',
  SK: 'Slovak',
  RU: 'Russian',
  OTHER: 'Other',
}

interface ProfileFormProps {
  user: User
}

function ProfileForm({ user }: ProfileFormProps) {
  const navigate = useNavigate()
  const { showToast } = useToast()
  const updateProfileMutation = useUpdateProfile()
  const signOutMutation = useSignOut()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [nickname, setNickname] = useState(user.nickname ?? '')
  const [fullName, setFullName] = useState(user.name ?? '')
  const [company, setCompany] = useState(user.company ?? '')
  const [contacts, setContacts] = useState(user.contacts ?? '')
  const [avatarUrl, setAvatarUrl] = useState<string | null>(
    user.avatarUrl ?? null,
  )
  const [locale, setLocale] = useState<Language>(user.locale)
  const [notificationsEnabled, setNotificationsEnabled] = useState(
    user.notificationsEnabled,
  )
  const [showName, setShowName] = useState(user.showNameToAttendees ?? true)
  const [showCalendarSync, setShowCalendarSync] = useState(false)

  const detectedTz = getShortTimezoneName()

  const handlePhotoChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setAvatarUrl(reader.result)
      }
    }
    reader.readAsDataURL(file)
  }

  const handleSave = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await updateProfileMutation.mutateAsync(
        USE_MOCK_API
          ? {
              nickname,
              name: fullName,
              company,
              contacts,
              avatarUrl,
              locale,
              timezone: getUserTimezone(),
              notificationsEnabled,
              showNameToAttendees: showName,
            }
          : {
              name: fullName.trim() || null,
              locale,
              timezone: getUserTimezone(),
              notificationsEnabled,
            },
      )
      showToast('Profile saved', 'success')
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : 'Could not save your profile.',
        'error',
      )
    }
  }

  const handleSignOut = async () => {
    await signOutMutation.mutateAsync()
    showToast('Signed out')
    navigate('/auth')
  }

  return (
    <form onSubmit={handleSave} className="space-y-4 pt-2 pb-4">
      {!USE_MOCK_API && (
        <p
          role="status"
          className="rounded-[14px] bg-surface px-4 py-3 text-[13px] text-muted-foreground"
        >
          Name, language, time zone, and notification settings are saved to your
          account. The remaining profile fields are not supported by the
          connected backend.
        </p>
      )}

      <div className="flex items-center gap-4">
        <Avatar
          initials={fullName ? undefined : 'ME'}
          name={fullName || undefined}
          imageUrl={avatarUrl}
          size={80}
        />
        <div className="space-y-1">
          <p className="text-[14px] text-foreground">Profile photo</p>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={handlePhotoChange}
            disabled={!USE_MOCK_API}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={!USE_MOCK_API}
            className="cursor-pointer text-[16px] font-semibold text-primary hover:underline"
          >
            Change photo
          </button>
        </div>
      </div>

      <Input
        label="Nickname"
        value={nickname}
        onChange={(e) => setNickname(e.target.value)}
        placeholder="your_nickname"
        disabled={!USE_MOCK_API}
      />

      <Input
        label="Full name"
        value={fullName}
        onChange={(e) => setFullName(e.target.value)}
        placeholder="Your name"
      />

      <Input
        label="Email (used for sign-in)"
        value={user.email}
        readOnly
        disabled
      />

      <Input
        label="Company"
        value={company}
        onChange={(e) => setCompany(e.target.value)}
        placeholder="Deutsche Telekom"
        disabled={!USE_MOCK_API}
      />

      <Input
        label="Contacts"
        value={contacts}
        onChange={(e) => setContacts(e.target.value)}
        placeholder="linkedin.com/in/your-profile"
        disabled={!USE_MOCK_API}
      />

      <div className="space-y-3.5 rounded-[16px] bg-surface p-4">
        <div className="flex items-center justify-between gap-3">
          <label
            htmlFor="profile-language"
            className="text-[15px] font-medium text-foreground"
          >
            Language
          </label>
          <select
            id="profile-language"
            value={locale}
            onChange={(e) => setLocale(e.target.value as Language)}
            className="cursor-pointer bg-transparent text-right text-[15px] text-muted-foreground focus:outline-none"
          >
            {(Object.keys(LANGUAGE_LABELS) as Language[]).map((key) => (
              <option key={key} value={key}>
                {LANGUAGE_LABELS[key]}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center justify-between gap-3">
          <span className="text-[15px] font-medium text-foreground">
            Event notifications
          </span>
          <Switch
            checked={notificationsEnabled}
            onChange={setNotificationsEnabled}
            ariaLabel="Enable event notifications"
          />
        </div>

        <div className="flex items-center justify-between gap-3">
          <span className="text-[15px] font-medium text-foreground">
            Time zone (detected)
          </span>
          <span className="text-[15px] text-muted-foreground">
            {detectedTz}
          </span>
        </div>

        <div className="flex items-center justify-between gap-3">
          <span className="text-[15px] font-medium text-foreground">
            Show my name to other attendees
          </span>
          <Switch
            checked={showName}
            onChange={setShowName}
            ariaLabel="Show my name to other attendees"
            disabled={!USE_MOCK_API}
          />
        </div>
      </div>

      <Button
        type="submit"
        variant="primary"
        fullWidth
        disabled={updateProfileMutation.isPending}
      >
        {updateProfileMutation.isPending
          ? 'Saving...'
          : 'Save profile'}
      </Button>

      <div className="flex items-center justify-between pt-2">
        <button
          type="button"
          onClick={() => setShowCalendarSync((prev) => !prev)}
          className="cursor-pointer text-[14px] font-medium text-muted-foreground hover:text-foreground"
        >
          {showCalendarSync ? 'Hide calendar sync' : 'External calendar sync'}
        </button>

        <button
          type="button"
          onClick={handleSignOut}
          className="inline-flex cursor-pointer items-center gap-1.5 text-[14px] font-semibold text-destructive hover:underline"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          Sign out
        </button>
      </div>

      {showCalendarSync && (
        <div className="rounded-[16px] border border-border p-4">
          <CalendarConnections />
        </div>
      )}
    </form>
  )
}

export function ProfilePage() {
  const navigate = useNavigate()
  const { data: user, isPending } = useCurrentUser()

  if (!isPending && !user) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Profile"
        tabRole="global"
        activeTab="profile"
      >
        <div className="mt-8 space-y-4 rounded-[18px] bg-surface p-6 text-center">
          <Avatar initials="ME" size={80} className="mx-auto" />
          <h2 className="text-[20px] font-bold">Sign in to manage your profile</h2>
          <p className="text-[14px] text-muted-foreground">
            Save your personal agenda, notes, and offline event pass across
            sessions.
          </p>
          <Button
            variant="primary"
            fullWidth
            onClick={() => navigate('/auth?next=/profile')}
          >
            Sign in with email
          </Button>
        </div>
      </ScreenLayout>
    )
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Profile"
      tabRole="global"
      activeTab="profile"
    >
      {user ? (
        <ProfileForm key={user.id} user={user} />
      ) : (
        <div className="space-y-4 pt-2">
          <div className="h-20 animate-pulse rounded-2xl bg-surface" />
          <div className="h-14 animate-pulse rounded-xl bg-surface" />
          <div className="h-14 animate-pulse rounded-xl bg-surface" />
        </div>
      )}
    </ScreenLayout>
  )
}
