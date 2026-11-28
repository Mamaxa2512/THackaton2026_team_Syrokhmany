import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createNoteFolder,
  deleteNote,
  getFolderWithNotes,
  listNoteFolders,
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

export function useNoteFolder(folderId: string | undefined) {
  return useQuery({
    queryKey: noteFolderKey(folderId ?? ''),
    queryFn: () => getFolderWithNotes(folderId ?? ''),
    enabled: Boolean(folderId),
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
