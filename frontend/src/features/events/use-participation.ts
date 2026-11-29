import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  answerEventQuestion,
  createEventQuestion,
  getMyEventExpectation,
  listEventQuestionsForManager,
  listMyEventQuestions,
  setMyEventExpectation,
} from '@/shared/api/participation'

export const participationKeys = {
  myQuestions: (slug: string) => ['events', 'my-questions', slug] as const,
  managerQuestions: (slug: string) => ['events', 'manager-questions', slug] as const,
  expectation: (slug: string) => ['events', 'expectation', slug] as const,
}

export function useMyEventQuestions(slug: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: participationKeys.myQuestions(slug ?? ''),
    queryFn: () => listMyEventQuestions(slug ?? ''),
    enabled: Boolean(slug) && enabled,
  })
}

export function useCreateEventQuestion(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (question: string) => createEventQuestion(slug, question),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: participationKeys.myQuestions(slug),
      })
      void queryClient.invalidateQueries({
        queryKey: participationKeys.managerQuestions(slug),
      })
    },
  })
}

export function useEventQuestionsForManager(
  slug: string | undefined,
  enabled: boolean,
) {
  return useQuery({
    queryKey: participationKeys.managerQuestions(slug ?? ''),
    queryFn: () => listEventQuestionsForManager(slug ?? ''),
    enabled: Boolean(slug) && enabled,
  })
}

export function useAnswerEventQuestion(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ questionId, answer }: { questionId: string; answer: string }) =>
      answerEventQuestion(slug, questionId, answer),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: participationKeys.managerQuestions(slug),
      })
      void queryClient.invalidateQueries({
        queryKey: participationKeys.myQuestions(slug),
      })
    },
  })
}

export function useMyEventExpectation(
  slug: string | undefined,
  enabled: boolean,
) {
  return useQuery({
    queryKey: participationKeys.expectation(slug ?? ''),
    queryFn: () => getMyEventExpectation(slug ?? ''),
    enabled: Boolean(slug) && enabled,
  })
}

export function useSetMyEventExpectation(slug: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (expectation: string) =>
      setMyEventExpectation(slug, expectation),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: participationKeys.expectation(slug),
      })
    },
  })
}
