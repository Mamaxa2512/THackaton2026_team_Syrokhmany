import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  getCurrentUser,
  requestVerificationCode,
  signInWithCode,
  signInWithPassword,
  signOut,
  updateProfile,
  type ProfileUpdatePayload,
} from '@/shared/api/auth'

export const currentUserKey = ['auth', 'me'] as const

export function useCurrentUser() {
  return useQuery({
    queryKey: currentUserKey,
    queryFn: getCurrentUser,
    staleTime: 0,
    retry: false,
  })
}

export function useRequestCode() {
  return useMutation({
    mutationFn: ({ email, name }: { email: string; name?: string }) =>
      requestVerificationCode(email, name),
  })
}

export function useSignInWithCode() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ email, code }: { email: string; code: string }) =>
      signInWithCode(email, code),
    onSuccess: async (user) => {
      await queryClient.cancelQueries()
      queryClient.setQueryData(currentUserKey, user)
      await queryClient.resetQueries({ predicate: (query) => query.queryKey[0] !== 'auth' })
    },
  })
}

export function useSignInWithPassword() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ email, password }: { email: string; password: string }) =>
      signInWithPassword(email, password),
    onSuccess: async (user) => {
      await queryClient.cancelQueries()
      queryClient.setQueryData(currentUserKey, user)
      await queryClient.resetQueries({ predicate: (query) => query.queryKey[0] !== 'auth' })
    },
  })
}

export function useSignOut() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: signOut,
    onSuccess: async () => {
      await queryClient.cancelQueries()
      queryClient.setQueryData(currentUserKey, null)
      await queryClient.resetQueries({ predicate: (query) => query.queryKey[0] !== 'auth' })
    },
  })
}

export function useUpdateProfile() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: ProfileUpdatePayload) => updateProfile(payload),
    onSuccess: (user) => {
      queryClient.setQueryData(currentUserKey, user)
    },
  })
}
