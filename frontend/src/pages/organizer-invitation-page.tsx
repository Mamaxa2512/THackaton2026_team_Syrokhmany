import { useEffect, useRef } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { useCurrentUser } from '@/features/auth/use-auth'
import { useAcceptOrganizerInvitation } from '@/features/organizers/use-organizers'
import { Button } from '@/shared/ui/button'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

export function OrganizerInvitationPage() {
  const { invitationId = '' } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const currentUserQuery = useCurrentUser()
  const acceptMutation = useAcceptOrganizerInvitation()
  const redirectStarted = useRef(false)
  const token = new URLSearchParams(location.hash.slice(1)).get('token') ?? ''

  useEffect(() => {
    if (
      currentUserQuery.isPending ||
      currentUserQuery.isError ||
      currentUserQuery.data ||
      redirectStarted.current
    ) {
      return
    }

    redirectStarted.current = true
    const next = encodeURIComponent(
      `${location.pathname}${location.search}${location.hash}`,
    )
    navigate(`/auth?next=${next}`, { replace: true })
  }, [
    currentUserQuery.data,
    currentUserQuery.isError,
    currentUserQuery.isPending,
    location.hash,
    location.pathname,
    location.search,
    navigate,
  ])

  const handleAccept = async () => {
    try {
      await acceptMutation.mutateAsync({ invitationId, token })
      showToast('You joined the organizer team.', 'success')
      navigate('/', { replace: true })
    } catch (error) {
      showToast(
        error instanceof Error ? error.message : 'Could not accept the invitation.',
        'error',
      )
    }
  }

  return (
    <ScreenLayout headerVariant="back" title="Team invitation" tabRole="global">
      <div className="space-y-4 pt-3">
        {currentUserQuery.isPending ? (
          <p className="text-sm text-muted-foreground">
            Checking your sign-in...
          </p>
        ) : currentUserQuery.isError ? (
          <p role="alert" className="text-sm text-destructive">
            Could not check your sign-in. Please try again.
          </p>
        ) : !token ? (
          <p role="alert" className="text-sm text-destructive">
            This invitation link is missing its token. Ask the team owner to
            send you a new invitation.
          </p>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">
              Accept this one-time invitation to join the organizer team. Sign in
              with the email address that received the link.
            </p>
            <Button
              type="button"
              variant="primary"
              fullWidth
              disabled={acceptMutation.isPending}
              onClick={handleAccept}
            >
              {acceptMutation.isPending ? 'Joining team...' : 'Join team'}
            </Button>
          </>
        )}
      </div>
    </ScreenLayout>
  )
}
