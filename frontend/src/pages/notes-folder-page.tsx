import { Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import type { NoteItem } from '@/entities/domain'
import {
  useDeleteNote,
  useNoteFolder,
  useSaveNote,
} from '@/features/notes/use-notes'
import { formatRelativeLabel } from '@/shared/lib/date'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { Input, Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

export function NotesFolderPage() {
  const { folderId = '' } = useParams()
  const { showToast } = useToast()
  const { data, isPending } = useNoteFolder(folderId)
  const saveNoteMutation = useSaveNote(folderId)
  const deleteNoteMutation = useDeleteNote(folderId)

  const [editorOpen, setEditorOpen] = useState(false)
  const [editingNote, setEditingNote] = useState<NoteItem | null>(null)
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')

  const openNewNote = () => {
    setEditingNote(null)
    setTitle('')
    setBody('')
    setEditorOpen(true)
  }

  const openExistingNote = (note: NoteItem) => {
    setEditingNote(note)
    setTitle(note.title)
    setBody(note.body)
    setEditorOpen(true)
  }

  const handleSave = async (e: FormEvent) => {
    e.preventDefault()
    if (!title.trim()) return
    await saveNoteMutation.mutateAsync({
      id: editingNote?.id,
      title,
      body,
    })
    setEditorOpen(false)
    showToast(editingNote ? 'Note updated' : 'Note saved', 'success')
  }

  const handleDelete = async () => {
    if (!editingNote) return
    await deleteNoteMutation.mutateAsync(editingNote.id)
    setEditorOpen(false)
    showToast('Note deleted')
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title={data?.folder.name ?? 'Notes'}
      tabRole="global"
      activeTab="notes"
      bottomAction={
        <Button variant="primary" fullWidth onClick={openNewNote}>
          New note
        </Button>
      }
    >
      <div className="space-y-3 pt-2">
        {isPending && (
          <div className="space-y-3">
            {[1, 2].map((i) => (
              <div
                key={i}
                className="h-[80px] animate-pulse rounded-[16px] bg-surface"
              />
            ))}
          </div>
        )}

        {!isPending && data && data.notes.length === 0 && (
          <div className="rounded-[16px] bg-surface p-6 text-center text-[14px] text-muted-foreground">
            No notes yet. Tap “New note” to capture takeaways during sessions.
          </div>
        )}

        {data?.notes.map((note) => {
          const firstLine = note.body.split('\n')[0] || 'No details'
          return (
            <button
              key={note.id}
              type="button"
              onClick={() => openExistingNote(note)}
              className="w-full cursor-pointer rounded-[16px] border border-border bg-background p-4 text-left transition-colors hover:border-primary/50 focus-visible:outline-2 focus-visible:outline-ring"
            >
              <div className="flex items-baseline justify-between gap-3">
                <p className="truncate text-[16px] font-bold text-foreground">
                  {note.title}
                </p>
                <span className="shrink-0 text-[13px] text-muted-foreground">
                  {formatRelativeLabel(note.updatedAt)}
                </span>
              </div>
              <p className="mt-1.5 truncate text-[14px] text-muted-foreground">
                {firstLine}
              </p>
            </button>
          )
        })}
      </div>

      <BottomSheet
        open={editorOpen}
        title={editingNote ? 'Edit note' : 'New note'}
        onClose={() => setEditorOpen(false)}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <Input
            label="Title"
            placeholder="Keynote takeaways"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            autoFocus
          />
          <Textarea
            label="Note"
            rows={5}
            placeholder="Write down ideas, questions, or follow-ups..."
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
          <div className="flex items-center gap-2">
            {editingNote && (
              <Button
                variant="danger"
                onClick={handleDelete}
                disabled={deleteNoteMutation.isPending}
                aria-label="Delete note"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            )}
            <Button
              type="submit"
              fullWidth
              disabled={!title.trim() || saveNoteMutation.isPending}
            >
              Save note
            </Button>
          </div>
        </form>
      </BottomSheet>
    </ScreenLayout>
  )
}
