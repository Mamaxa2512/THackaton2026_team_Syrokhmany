import {
  CheckCircle2,
  MapPinCheckInside,
  QrCode as QrCodeIcon,
  RotateCcw,
  Search,
  ShieldCheck,
  UserCheck,
  Users,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import type { EventAttendeeRecord } from '@/entities/domain'
import { useCurrentUser } from '@/features/auth/use-auth'
import {
  useCheckInParticipant,
  useEventAttendance,
  useEventDetail,
  useSelfStaffCheckIn,
  useSelfStaffCheckOut,
  useUndoCheckIn,
  useUpdateEventStaff,
} from '@/features/events/use-events'
import { ApiError } from '@/shared/api/client'
import { cn } from '@/shared/lib/cn'
import { formatTimeInTimezone } from '@/shared/lib/date'
import { Avatar } from '@/shared/ui/avatar'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { Chip } from '@/shared/ui/chip'
import { Input } from '@/shared/ui/input'
import { QrScanner } from '@/shared/ui/qr-scanner'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { SegmentedControl } from '@/shared/ui/segmented-control'
import { useToast } from '@/shared/ui/toast'

type RoleFilter = 'ALL' | 'ATTENDEE' | 'STAFF'
type StatusFilter = 'ALL' | 'CHECKED_IN' | 'WAITING'

function formatRecordSubtitle(record: EventAttendeeRecord): string {
  const prefix =
    record.role === 'STAFF' && record.roleLabel
      ? record.roleLabel
      : (record.company ?? '')
  if (!record.passCode) return prefix
  return prefix ? `${prefix} · ${record.passCode}` : record.passCode
}

export function OrganizerAttendancePage() {
  const { slug = '' } = useParams()
  const [searchParams, setSearchParams] = useSearchParams()
  const { showToast } = useToast()

  const { data: currentUser } = useCurrentUser()
  const { data: event } = useEventDetail(slug)
  const { data: attendance, isPending } = useEventAttendance(slug)
  const checkInMutation = useCheckInParticipant(slug)
  const undoCheckInMutation = useUndoCheckIn(slug)
  const selfCheckInMutation = useSelfStaffCheckIn(slug)
  const selfCheckOutMutation = useSelfStaffCheckOut(slug)
  const updateStaffMutation = useUpdateEventStaff(slug)

  const [roleFilter, setRoleFilter] = useState<RoleFilter>('ALL')
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('ALL')
  const [query, setQuery] = useState('')
  const [scannerOpen, setScannerOpen] = useState(false)
  const [manualCode, setManualCode] = useState('')
  const [lastScanned, setLastScanned] = useState<EventAttendeeRecord | null>(
    null,
  )

  const handledQueryScanRef = useRef<string | null>(null)

  const processScanCode = useCallback(
    async (rawCode: string) => {
      if (!rawCode.trim()) return
      try {
        const result = await checkInMutation.mutateAsync({ passCode: rawCode })
        setLastScanned(result.record)
        setManualCode('')
        if (result.alreadyCheckedIn) {
          showToast(`${result.record.name} is already checked in`, 'default')
        } else {
          const who = result.record.role === 'STAFF' ? 'Staff' : 'Attendee'
          showToast(`${who} checked in: ${result.record.name}`, 'success')
        }
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.message
            : 'Could not verify this QR pass.'
        showToast(message, 'error')
      }
    },
    [checkInMutation, showToast],
  )

  const showActionError = useCallback(
    (err: unknown) => {
      const message =
        err instanceof ApiError
          ? err.message
          : 'Could not update this check-in. Please try again.'
      showToast(message, 'error')
    },
    [showToast],
  )

  // Handle direct QR deep-link scan (?scan=CODE)
  useEffect(() => {
    const scanParam = searchParams.get('scan')
    if (!scanParam || handledQueryScanRef.current === scanParam) return
    handledQueryScanRef.current = scanParam

    void checkInMutation
      .mutateAsync({ passCode: scanParam })
      .then((result) => {
        setLastScanned(result.record)
        showToast(
          result.alreadyCheckedIn
            ? `${result.record.name} already checked in`
            : `QR verified: ${result.record.name} checked in`,
          result.alreadyCheckedIn ? 'default' : 'success',
        )
        const nextParams = new URLSearchParams(searchParams)
        nextParams.delete('scan')
        setSearchParams(nextParams, { replace: true })
      })
      .catch(() => {
        showToast('QR pass code not recognized for this event', 'error')
      })
  }, [checkInMutation, searchParams, setSearchParams, showToast])

  const handleManualSubmit = async (e: FormEvent) => {
    e.preventDefault()
    await processScanCode(manualCode)
  }

  const handleSimulateScan = async (targetRole: 'ATTENDEE' | 'STAFF') => {
    const waiting = attendance?.records.find(
      (r) => r.role === targetRole && r.checkedInAt === null,
    )
    if (!waiting) {
      showToast(
        `All demo ${targetRole === 'STAFF' ? 'staff' : 'attendees'} are already checked in`,
      )
      return
    }
    await processScanCode(waiting.passCode)
  }

  const handleToggleRow = async (record: EventAttendeeRecord) => {
    try {
      if (record.role === 'STAFF') {
        const member = await updateStaffMutation.mutateAsync({
          userId: record.userId,
          payload: { checkedIn: !record.checkedInAt },
        })
        showToast(
          member.checkedInAt
            ? `${record.name} checked in`
            : `Check-in undone for ${record.name}`,
          member.checkedInAt ? 'success' : 'default',
        )
        return
      }

      if (record.checkedInAt) {
        await undoCheckInMutation.mutateAsync(record.registrationId)
        showToast(`Check-in undone for ${record.name}`)
        return
      }

      const result = await checkInMutation.mutateAsync({
        registrationId: record.registrationId,
      })
      setLastScanned(result.record)
      showToast(`${record.name} checked in`, 'success')
    } catch (err) {
      showActionError(err)
    }
  }

  const myStaffRecord = attendance?.records.find(
    (record) =>
      record.role === 'STAFF' &&
      currentUser !== null &&
      currentUser !== undefined &&
      record.userId === currentUser.id,
  )

  const handleSelfStaffToggle = async () => {
    if (!myStaffRecord) return
    try {
      if (myStaffRecord.checkedInAt) {
        await selfCheckOutMutation.mutateAsync()
        showToast('Marked yourself as off-site')
        return
      }
      const member = await selfCheckInMutation.mutateAsync()
      setLastScanned({
        ...myStaffRecord,
        status: 'ATTENDED',
        checkedInAt: member.checkedInAt,
      })
      showToast('You are checked in as Staff on-site', 'success')
    } catch (err) {
      showActionError(err)
    }
  }

  const attendeesPct = attendance?.attendeesRegistered
    ? Math.round(
        (attendance.attendeesCheckedIn / attendance.attendeesRegistered) * 100,
      )
    : 0
  const staffPct = attendance?.staffTotal
    ? Math.round((attendance.staffCheckedIn / attendance.staffTotal) * 100)
    : 0

  const filteredRecords = (attendance?.records ?? []).filter((record) => {
    if (roleFilter !== 'ALL' && record.role !== roleFilter) return false
    if (statusFilter === 'CHECKED_IN' && !record.checkedInAt) return false
    if (statusFilter === 'WAITING' && record.checkedInAt) return false
    if (query.trim()) {
      const q = query.trim().toLowerCase()
      return (
        record.name.toLowerCase().includes(q) ||
        record.email.toLowerCase().includes(q) ||
        record.passCode.toLowerCase().includes(q) ||
        (record.company?.toLowerCase().includes(q) ?? false)
      )
    }
    return true
  })

  const eventTz = event?.timezone ?? 'Europe/Berlin'

  return (
    <ScreenLayout
      headerVariant="back"
      title="Attendance & Check-in"
      tabRole="organizer"
      activeTab="overview"
      eventSlug={slug}
      bottomAction={
        <Button
          variant="primary"
          fullWidth
          onClick={() => setScannerOpen(true)}
        >
          <QrCodeIcon className="h-5 w-5" aria-hidden="true" />
          Scan Attendee QR Pass
        </Button>
      }
    >
      <div className="space-y-4 pt-2">
        <div className="grid grid-cols-2 gap-3">
          <section className="card-elevated rounded-[18px] border border-black/[0.045] bg-surface p-4">
            <div className="flex items-center justify-between text-[13px] font-medium text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <Users className="h-4 w-4 text-primary" aria-hidden="true" />
                Attendees
              </span>
              <span className="font-bold text-primary">{attendeesPct}%</span>
            </div>
            <p className="mt-2 text-[24px] leading-none font-bold tracking-tight text-foreground">
              {attendance?.attendeesCheckedIn ?? 0}
              <span className="text-[15px] font-medium text-muted-foreground">
                {' '}
                / {attendance?.attendeesRegistered ?? 0}
              </span>
            </p>
            <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-muted">
              <div
                className="h-full rounded-full bg-primary transition-all duration-300"
                style={{ width: `${attendeesPct}%` }}
              />
            </div>
            <p className="mt-2 text-[12px] text-muted-foreground">
              Scanned via QR pass
            </p>
          </section>

          <section className="card-elevated rounded-[18px] border border-black/[0.045] bg-surface p-4">
            <div className="flex items-center justify-between text-[13px] font-medium text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck
                  className="h-4 w-4 text-[#15803D]"
                  aria-hidden="true"
                />
                Staff
              </span>
              <span className="font-bold text-[#15803D]">{staffPct}%</span>
            </div>
            <p className="mt-2 text-[24px] leading-none font-bold tracking-tight text-foreground">
              {attendance?.staffCheckedIn ?? 0}
              <span className="text-[15px] font-medium text-muted-foreground">
                {' '}
                / {attendance?.staffTotal ?? 0}
              </span>
            </p>
            <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-muted">
              <div
                className="h-full rounded-full bg-[#15803D] transition-all duration-300"
                style={{ width: `${staffPct}%` }}
              />
            </div>
            <p className="mt-2 text-[12px] text-muted-foreground">
              Self check-in on-site
            </p>
          </section>
        </div>

        {/* 1-tap Staff Self Check-in Card */}
        {myStaffRecord && (
          <section
            aria-label="Your staff check-in status"
            className={cn(
              'glass-panel flex items-center justify-between gap-3 rounded-[18px] p-3.5',
              myStaffRecord.checkedInAt
                ? 'border-[#15803D]/20'
                : 'border-primary/25',
            )}
          >
            <div className="flex min-w-0 items-center gap-3">
              <span
                className={cn(
                  'inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full',
                  myStaffRecord.checkedInAt
                    ? 'bg-[#E6F7ED] text-[#15803D]'
                    : 'bg-primary-soft text-primary',
                )}
              >
                <MapPinCheckInside className="h-5 w-5" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-[14px] font-bold text-foreground">
                  {myStaffRecord.checkedInAt
                    ? "You're on-site (Staff)"
                    : 'Arrived at the venue?'}
                </p>
                <p className="truncate text-[12px] text-muted-foreground">
                  {myStaffRecord.checkedInAt
                    ? `Checked in at ${formatTimeInTimezone(myStaffRecord.checkedInAt, eventTz)} · ${myStaffRecord.roleLabel ?? 'Staff'}`
                    : 'Tap to mark yourself present as staff'}
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled={
                selfCheckInMutation.isPending ||
                selfCheckOutMutation.isPending
              }
              onClick={() => void handleSelfStaffToggle()}
              className={cn(
                'inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 rounded-[12px] px-3.5 text-[13px] font-semibold transition-all active:scale-95 focus-visible:outline-2 focus-visible:outline-ring',
                myStaffRecord.checkedInAt
                  ? 'bg-muted text-muted-foreground hover:bg-surface-strong hover:text-foreground'
                  : 'bg-[#15803D] text-white hover:bg-[#126b33]',
              )}
            >
              {myStaffRecord.checkedInAt ? 'Leave site' : "I'm on-site"}
            </button>
          </section>
        )}

        {lastScanned && (
          <div
            role="status"
            aria-live="polite"
            className="glass-panel flex items-center justify-between gap-3 rounded-[16px] p-3.5"
          >
            <div className="flex min-w-0 items-center gap-3">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#E6F7ED] text-[#15803D]">
                <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-[14px] font-bold text-foreground">
                  Last check-in: {lastScanned.name}
                </p>
                <p className="truncate text-[12px] text-muted-foreground">
                  {lastScanned.role === 'STAFF'
                    ? (lastScanned.roleLabel ?? 'Staff')
                    : 'Attendee'}{' '}
                  · {lastScanned.passCode}
                </p>
              </div>
            </div>
            <span className="shrink-0 rounded-full bg-[#E6F7ED] px-2.5 py-1 text-[11px] font-bold text-[#15803D]">
              VERIFIED
            </span>
          </div>
        )}

        <SegmentedControl<RoleFilter>
          ariaLabel="Filter people by role"
          value={roleFilter}
          onChange={setRoleFilter}
          options={[
            { value: 'ALL', label: 'All' },
            { value: 'ATTENDEE', label: 'Attendees' },
            { value: 'STAFF', label: 'Staff' },
          ]}
        />

        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <Search
              className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              aria-hidden="true"
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search name, email, or pass code..."
              aria-label="Search attendees and staff"
              className="flex min-h-[44px] w-full rounded-[12px] border border-input-border bg-white/95 py-2.5 pr-3 pl-10 text-[14px] text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {(
            [
              { value: 'ALL', label: 'All statuses' },
              { value: 'CHECKED_IN', label: 'Checked in' },
              { value: 'WAITING', label: 'Not checked in' },
            ] as const
          ).map((item) => (
            <Chip
              key={item.value}
              active={statusFilter === item.value}
              onClick={() => setStatusFilter(item.value)}
            >
              {item.label}
            </Chip>
          ))}
        </div>

        {isPending && (
          <div className="space-y-2.5">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="h-[74px] animate-pulse rounded-[16px] bg-surface"
              />
            ))}
          </div>
        )}

        <div className="space-y-2.5">
          {filteredRecords.map((record) => {
            const isCheckedIn = Boolean(record.checkedInAt)
            return (
              <div
                key={record.registrationId}
                className="card-elevated flex items-center justify-between gap-3 rounded-[16px] border border-black/[0.045] bg-surface p-3.5 transition-all"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <Avatar name={record.name} size={40} />
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <p className="truncate text-[15px] font-bold text-foreground">
                        {record.name}
                      </p>
                      <span
                        className={cn(
                          'shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase',
                          record.role === 'STAFF'
                            ? 'bg-primary-soft text-primary'
                            : 'bg-muted text-muted-foreground',
                        )}
                      >
                        {record.role === 'STAFF' ? 'Staff' : 'Guest'}
                      </span>
                    </div>
                    <p className="truncate text-[12px] text-muted-foreground">
                      {formatRecordSubtitle(record)}
                    </p>
                    {record.checkedInAt ? (
                      <p className="mt-0.5 text-[12px] font-medium text-[#15803D]">
                        Checked in ·{' '}
                        {formatTimeInTimezone(record.checkedInAt, eventTz)}
                      </p>
                    ) : (
                      <p className="mt-0.5 text-[12px] text-muted-foreground">
                        Waiting at entrance
                      </p>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  disabled={
                    checkInMutation.isPending ||
                    undoCheckInMutation.isPending ||
                    updateStaffMutation.isPending
                  }
                  onClick={() => void handleToggleRow(record)}
                  className={cn(
                    'inline-flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 rounded-[10px] px-3 text-[13px] font-semibold transition-all active:scale-95 focus-visible:outline-2 focus-visible:outline-ring',
                    isCheckedIn
                      ? 'bg-muted text-muted-foreground hover:bg-surface-strong hover:text-foreground'
                      : 'bg-primary text-white hover:bg-[#c80066]',
                  )}
                >
                  {isCheckedIn ? (
                    <>
                      <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      Undo
                    </>
                  ) : (
                    <>
                      <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      Check in
                    </>
                  )}
                </button>
              </div>
            )
          })}

          {!isPending && filteredRecords.length === 0 && (
            <div className="card-elevated rounded-[16px] border border-black/[0.045] bg-surface p-6 text-center text-[14px] text-muted-foreground">
              No matching attendees or staff found.
            </div>
          )}
        </div>
      </div>

      <BottomSheet
        open={scannerOpen}
        title="Scan QR Pass"
        onClose={() => setScannerOpen(false)}
      >
        <div className="space-y-4">
          <QrScanner
            active={scannerOpen}
            stopOnScan={false}
            hint="Aim at attendee's QR Pass"
            onScan={(decoded) => {
              void processScanCode(decoded)
            }}
          />

          <form onSubmit={handleManualSubmit} className="space-y-3">
            <Input
              label="Or enter pass code / QR link"
              placeholder="e.g. DT-DEV-1003 or STF-DT-0005"
              value={manualCode}
              onChange={(e) => setManualCode(e.target.value)}
            />
            <Button
              type="submit"
              variant="primary"
              fullWidth
              disabled={!manualCode.trim() || checkInMutation.isPending}
            >
              Verify & check in
            </Button>
          </form>

          <div className="space-y-2 border-t border-border pt-3">
            <p className="text-[12px] font-medium text-muted-foreground">
              Quick demo simulation
            </p>
            <div className="grid grid-cols-2 gap-2">
              <Button
                variant="outline"
                onClick={() => void handleSimulateScan('ATTENDEE')}
              >
                Scan attendee
              </Button>
              <Button
                variant="outline"
                onClick={() => void handleSimulateScan('STAFF')}
              >
                Scan staff
              </Button>
            </div>
          </div>
        </div>
      </BottomSheet>
    </ScreenLayout>
  )
}
