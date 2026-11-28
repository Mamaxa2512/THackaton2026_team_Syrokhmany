import { GripVertical, Trash2 } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import type { NoteItem } from '@/entities/domain'
import { useDraggableOrder } from '@/features/notes/use-draggable-order'
import {
  useDeleteNote,
  useNoteFolder,
  useReorderNotes,
  useSaveNote,
} from '@/features/notes/use-notes'
import { cn } from '@/shared/lib/cn'
import { formatRelativeLabel } from '@/shared/lib/date'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { Input, Textarea } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

const NOTE_ACCENTS = [
  'border-l-primary',
  'border-l-[#2563EB]',
  'border-l-[#141416]',
]

export function NotesFolderPage() {
  const { folderId = '' } = useParams()
  const { showToast } = useToast()
  const { data, isPending } = useNoteFolder(folderId)
  const saveNoteMutation = useSaveNote(folderId)
  const deleteNoteMutation = useDeleteNote(folderId)
  const reorderNotesMutation = useReorderNotes(folderId)

  const [editorOpen, setEditorOpen] = useState(false)
  const [editingNote, setEditingNote] = useState<NoteItem | null>(null)
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')

  const handleCommitOrder = useCallback(
    (orderedIds: string[]) => {
      reorderNotesMutation.mutate(orderedIds)
      showToast('Note order saved', 'success')
    },
    [reorderNotesMutation, showToast],
  )

  const {
    orderedItems: orderedNotes,
    draggingId,
    dragOffsetY,
    registerItemRef,
    getPointerHandlers,
    wasDraggedRecently,
  } = useDraggableOrder(data?.notes ?? [], handleCommitOrder)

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
        {!isPending && orderedNotes.length > 1 && (
          <p className="text-[13px] text-muted-foreground">
            Drag any note card to prioritize your takeaways.
          </p>
        )}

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

        {!isPending && data && orderedNotes.length === 0 && (
          <div className="card-elevated rounded-[16px] border border-black/[0.045] bg-surface p-6 text-center text-[14px] text-muted-foreground">
            No notes yet. Tap “New note” to capture takeaways during sessions.
          </div>
        )}

        {orderedNotes.map((note, idx) => {
          const firstLine = note.body.split('\n')[0] || 'No details'
          const isDragging = draggingId === note.id
          const handlers = getPointerHandlers(note.id)

          return (
            <div
              key={note.id}
              ref={(node) => registerItemRef(note.id, node)}
              {...handlers}
              style={
                isDragging
                  ? {
                      transform: `translate3d(0, ${dragOffsetY}px, 0) scale(1.03) rotate(${idx % 2 === 0 ? '-1.1deg' : '1.1deg'})`,
                    }
                  : undefined
              }
              className={cn(
                'card-elevated relative flex select-none items-start gap-2 rounded-[16px] border border-black/[0.045] border-l-[3.5px] bg-surface p-3.5 transition-[box-shadow,border-color,transform] duration-150',
                NOTE_ACCENTS[idx % NOTE_ACCENTS.length],
                isDragging
                  ? 'z-30 cursor-grabbing bg-white/95 shadow-[0_20px_40px_rgba(20,20,22,0.16)] backdrop-blur-md transition-none'
                  : 'cursor-grab hover:-translate-y-0.5 hover:border-black/[0.1]',
              )}
            >
              <span
                aria-hidden="true"
                className="mt-0.5 inline-flex h-7 w-6 shrink-0 touch-none items-center justify-center rounded-md text-muted-foreground/60"
              >
                <GripVertical className="h-4 w-4" />
              </span>

              <button
                type="button"
                onClick={() => {
                  if (wasDraggedRecently()) return
                  openExistingNote(note)
                }}
                className="min-w-0 flex-1 cursor-pointer text-left focus-visible:outline-2 focus-visible:outline-ring"
              >
                <div className="flex items-baseline justify-between gap-3">
                  <p className="truncate text-[16px] font-bold text-foreground">
                    {note.title}
                  </p>
                  <span className="shrink-0 text-[13px] text-muted-foreground">
                    {formatRelativeLabel(note.updatedAt)}
                  </span>
                </div>
                <p className="mt-1.5 line-clamp-2 text-[14px] text-muted-foreground">
                  {firstLine}
                </p>
              </button>
            </div>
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
