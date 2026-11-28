import { zodResolver } from '@hookform/resolvers/zod'
import { CheckCircle2, Mail, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { z } from 'zod'
import {
  useRequestCode,
  useSignInWithCode,
  useSignInWithPassword,
} from '@/features/auth/use-auth'
import { ApiError } from '@/shared/api/client'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { SegmentedControl } from '@/shared/ui/segmented-control'
import { useToast } from '@/shared/ui/toast'

type AuthMode = 'code' | 'password' | 'register'

const emailSchema = z.object({
  email: z.string().trim().email('Enter a valid email address'),
})

const registerSchema = z.object({
  name: z.string().trim().min(2, 'Enter your full name'),
  email: z.string().trim().email('Enter a valid email address'),
})

const codeSchema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{8}$/, 'Enter the 8-digit code from your email'),
})

const passwordSchema = z.object({
  email: z.string().trim().email('Enter a valid email address'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
})

export function AuthPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { showToast } = useToast()
  const redirectTo = searchParams.get('next') || '/'

  const [mode, setMode] = useState<AuthMode>('code')
  const [step, setStep] = useState<'email' | 'verify'>('email')
  const [pendingEmail, setPendingEmail] = useState('')
  const [devCode, setDevCode] = useState<string | null>(null)
  const [serverError, setServerError] = useState<string | null>(null)

  const requestCodeMutation = useRequestCode()
  const signInCodeMutation = useSignInWithCode()
  const signInPasswordMutation = useSignInWithPassword()

  const emailForm = useForm<z.infer<typeof emailSchema>>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: 'name@telekom.com' },
  })

  const registerForm = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(registerSchema),
    defaultValues: { name: '', email: '' },
  })

  const codeForm = useForm<z.infer<typeof codeSchema>>({
    resolver: zodResolver(codeSchema),
    defaultValues: { code: '' },
  })

  const passwordForm = useForm<z.infer<typeof passwordSchema>>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { email: 'admin@demo.telekom.test', password: '' },
  })

  const handleModeChange = (next: AuthMode) => {
    setMode(next)
    setStep('email')
    setServerError(null)
    setDevCode(null)
  }

  const handleSendCode = async (email: string, name?: string) => {
    setServerError(null)
    try {
      const res = await requestCodeMutation.mutateAsync({ email, name })
      setPendingEmail(email)
      setDevCode(res.devCode ?? null)
      if (res.devCode) {
        codeForm.setValue('code', res.devCode)
      }
      setStep('verify')
      showToast('8-digit sign-in code sent to your email', 'success')
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.message : 'Could not send code.',
      )
    }
  }

  const handleVerifyCode = codeForm.handleSubmit(async ({ code }) => {
    setServerError(null)
    try {
      await signInCodeMutation.mutateAsync({ email: pendingEmail, code })
      showToast('Signed in successfully', 'success')
      navigate(redirectTo, { replace: true })
    } catch (err) {
      setServerError(
        err instanceof ApiError ? err.message : 'Invalid verification code.',
      )
    }
  })

  const handlePasswordSubmit = passwordForm.handleSubmit(
    async ({ email, password }) => {
      setServerError(null)
      try {
        await signInPasswordMutation.mutateAsync({ email, password })
        showToast('Signed in as organizer', 'success')
        navigate(redirectTo, { replace: true })
      } catch (err) {
        setServerError(
          err instanceof ApiError ? err.message : 'Invalid email or password.',
        )
      }
    },
  )

  return (
    <ScreenLayout headerVariant="back" title="Sign in" tabRole={null}>
      <div className="mt-2 space-y-6">
        <div className="space-y-2">
          <div className="inline-flex h-12 w-12 items-center justify-center rounded-[12px] bg-primary text-[22px] font-bold text-white">
            T
          </div>
          <h2 className="text-[28px] leading-tight font-bold tracking-tight text-foreground">
            {mode === 'register'
              ? 'Create your account'
              : 'Welcome to DT Events'}
          </h2>
          <p className="text-[14px] leading-relaxed text-muted-foreground">
            {mode === 'password'
              ? 'Organizers can sign in with email and password.'
              : 'No password required — we send a one-time 8-digit code to your email.'}
          </p>
        </div>

        <SegmentedControl<AuthMode>
          ariaLabel="Sign in method"
          value={mode}
          onChange={handleModeChange}
          options={[
            { value: 'code', label: 'Email code' },
            { value: 'register', label: 'Register' },
            { value: 'password', label: 'Password' },
          ]}
        />

        {serverError && (
          <div
            role="alert"
            className="rounded-[12px] border border-red-200 bg-red-50 px-4 py-3 text-[13px] font-medium text-destructive"
          >
            {serverError}
          </div>
        )}

        {mode === 'code' && step === 'email' && (
          <form
            onSubmit={emailForm.handleSubmit(({ email }) =>
              handleSendCode(email),
            )}
            className="space-y-4"
            noValidate
          >
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              placeholder="name@telekom.com"
              error={emailForm.formState.errors.email?.message}
              {...emailForm.register('email')}
            />
            <Button
              type="submit"
              fullWidth
              disabled={requestCodeMutation.isPending}
            >
              <Mail className="h-4 w-4" aria-hidden="true" />
              {requestCodeMutation.isPending
                ? 'Sending code...'
                : 'Send 8-digit code'}
            </Button>
          </form>
        )}

        {mode === 'register' && step === 'email' && (
          <form
            onSubmit={registerForm.handleSubmit(({ email, name }) =>
              handleSendCode(email, name),
            )}
            className="space-y-4"
            noValidate
          >
            <Input
              label="Full name"
              type="text"
              autoComplete="name"
              placeholder="Alex Muller"
              error={registerForm.formState.errors.name?.message}
              {...registerForm.register('name')}
            />
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              placeholder="alex.muller@telekom.com"
              error={registerForm.formState.errors.email?.message}
              {...registerForm.register('email')}
            />
            <Button
              type="submit"
              fullWidth
              disabled={requestCodeMutation.isPending}
            >
              {requestCodeMutation.isPending
                ? 'Creating account...'
                : 'Continue with email code'}
            </Button>
          </form>
        )}

        {(mode === 'code' || mode === 'register') && step === 'verify' && (
          <form onSubmit={handleVerifyCode} className="space-y-4" noValidate>
            <div className="rounded-[14px] bg-surface p-4 text-[13px] text-muted-foreground">
              <p>
                We sent an 8-digit code to{' '}
                <strong className="text-foreground">{pendingEmail}</strong>.
                Valid for 10 minutes.
              </p>
              {devCode && (
                <p className="mt-2 flex items-center gap-1.5 font-medium text-primary">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  Mock code prefilled: <span className="font-mono">{devCode}</span>
                </p>
              )}
            </div>

            <Input
              label="8-digit verification code"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={8}
              placeholder="48291037"
              error={codeForm.formState.errors.code?.message}
              {...codeForm.register('code')}
            />

            <Button
              type="submit"
              fullWidth
              disabled={signInCodeMutation.isPending}
            >
              {signInCodeMutation.isPending
                ? 'Verifying...'
                : mode === 'register'
                  ? 'Verify & create account'
                  : 'Verify & sign in'}
            </Button>

            <Button
              variant="ghost"
              fullWidth
              onClick={() => {
                setStep('email')
                setServerError(null)
              }}
            >
              Use a different email
            </Button>
          </form>
        )}

        {mode === 'password' && (
          <form onSubmit={handlePasswordSubmit} className="space-y-4" noValidate>
            <Input
              label="Organizer email"
              type="email"
              autoComplete="email"
              placeholder="admin@demo.telekom.test"
              error={passwordForm.formState.errors.email?.message}
              {...passwordForm.register('email')}
            />
            <Input
              label="Password"
              type="password"
              autoComplete="current-password"
              placeholder="Demo1234!"
              error={passwordForm.formState.errors.password?.message}
              {...passwordForm.register('password')}
            />
            <Button
              type="submit"
              fullWidth
              disabled={signInPasswordMutation.isPending}
            >
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              {signInPasswordMutation.isPending ? 'Signing in...' : 'Sign in'}
            </Button>
          </form>
        )}

        <div className="border-t border-border pt-4 text-center">
          <Button variant="ghost" fullWidth onClick={() => navigate('/')}>
            Browse public events without signing in
          </Button>
        </div>
      </div>
    </ScreenLayout>
  )
}
