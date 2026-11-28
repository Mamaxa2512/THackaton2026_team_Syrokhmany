import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { NoteFolder, NoteItem } from '@/entities/domain'
import {
  createNoteFolder,
  deleteNote,
  getFolderWithNotes,
  listNoteFolders,
  reorderNoteFolders,
  reorderNotes,
  saveNote,
} from '@/shared/api/notes'

export const noteFoldersKey = ['notes', 'folders'] as const
export const noteFolderKey = (folderId: string) =>
  ['notes', 'folder', folderId] as const

export function useNoteFolders() {
  return useQuery({
    queryKey: noteFoldersKey,
    queryFn: listNoteFolders,
  })
}

export function useCreateNoteFolder() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (name: string) => createNoteFolder(name),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: noteFoldersKey })
    },
  })
}

export function useReorderNoteFolders() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (orderedIds: string[]) => reorderNoteFolders(orderedIds),
    onMutate: async (orderedIds) => {
      await queryClient.cancelQueries({ queryKey: noteFoldersKey })
      const prev = queryClient.getQueryData<NoteFolder[]>(noteFoldersKey)
      if (prev) {
        const map = new Map(prev.map((f) => [f.id, f]))
        const next = orderedIds
          .map((id) => map.get(id))
          .filter((f): f is NoteFolder => Boolean(f))
        queryClient.setQueryData(noteFoldersKey, next)
      }
      return { prev }
    },
    onSuccess: (folders) => {
      queryClient.setQueryData(noteFoldersKey, folders)
    },
  })
}

export function useNoteFolder(folderId: string | undefined) {
  return useQuery({
    queryKey: noteFolderKey(folderId ?? ''),
    queryFn: () => getFolderWithNotes(folderId ?? ''),
    enabled: Boolean(folderId),
  })
}

export function useReorderNotes(folderId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (orderedIds: string[]) => reorderNotes(folderId, orderedIds),
    onMutate: async (orderedIds) => {
      await queryClient.cancelQueries({ queryKey: noteFolderKey(folderId) })
      const prev = queryClient.getQueryData<{
        folder: NoteFolder
        notes: NoteItem[]
      }>(noteFolderKey(folderId))
      if (prev) {
        const map = new Map(prev.notes.map((n) => [n.id, n]))
        const nextNotes: NoteItem[] = orderedIds
          .map((id, idx): NoteItem | null => {
            const item = map.get(id)
            return item ? { ...item, position: idx } : null
          })
          .filter((n): n is NoteItem => n !== null)
        queryClient.setQueryData(noteFolderKey(folderId), {
          ...prev,
          notes: nextNotes,
        })
      }
      return { prev }
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: noteFolderKey(folderId) })
    },
  })
}

export function useSaveNote(folderId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: { id?: string; title: string; body: string }) =>
      saveNote(folderId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: noteFolderKey(folderId) })
      void queryClient.invalidateQueries({ queryKey: noteFoldersKey })
    },
  })
}

export function useDeleteNote(folderId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (noteId: string) => deleteNote(noteId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: noteFolderKey(folderId) })
      void queryClient.invalidateQueries({ queryKey: noteFoldersKey })
    },
  })
}
