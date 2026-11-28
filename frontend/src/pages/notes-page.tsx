import { ChevronRight, Folder, GripVertical } from 'lucide-react'
import { useCallback, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useDraggableOrder } from '@/features/notes/use-draggable-order'
import {
  useCreateNoteFolder,
  useNoteFolders,
  useReorderNoteFolders,
} from '@/features/notes/use-notes'
import { USE_MOCK_API } from '@/shared/api/config'
import { cn } from '@/shared/lib/cn'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

export function NotesPage() {
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: folders = [], isPending } = useNoteFolders()
  const createFolder = useCreateNoteFolder()
  const reorderFolders = useReorderNoteFolders()

  const [sheetOpen, setSheetOpen] = useState(false)
  const [folderName, setFolderName] = useState('')

  const handleCommitOrder = useCallback(
    (orderedIds: string[]) => {
      reorderFolders.mutate(orderedIds)
      showToast('Folder order saved', 'success')
    },
    [reorderFolders, showToast],
  )

  const {
    orderedItems: orderedFolders,
    draggingId,
    dragOffsetY,
    registerItemRef,
    getPointerHandlers,
    wasDraggedRecently,
  } = useDraggableOrder(folders, handleCommitOrder)

  const handleCreateFolder = async (e: FormEvent) => {
    e.preventDefault()
    if (!folderName.trim()) return
    const created = await createFolder.mutateAsync(folderName)
    setFolderName('')
    setSheetOpen(false)
    showToast(`Folder "${created.name}" created`, 'success')
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Notes"
      tabRole="global"
      activeTab="notes"
      bottomAction={
        <Button
          variant="secondary"
          fullWidth
          onClick={() => setSheetOpen(true)}
        >
          New folder
        </Button>
      }
    >
      <div className="space-y-4 pt-2">
        <p className="text-[14px] leading-snug text-muted-foreground">
          {USE_MOCK_API
            ? 'A folder is created automatically for every event you join or create.'
            : 'Folders and notes are stored privately in this browser, not synced to the server.'}{' '}
          Drag cards by the grip handle to reorder.
        </p>

        {isPending && (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-[74px] animate-pulse rounded-[16px] bg-surface"
              />
            ))}
          </div>
        )}

        <div className="space-y-3">
          {orderedFolders.map((folder) => {
            const isDragging = draggingId === folder.id
            const handlers = getPointerHandlers(folder.id)

            return (
              <div
                key={folder.id}
                ref={(node) => registerItemRef(folder.id, node)}
                style={
                  isDragging
                    ? {
                        transform: `translate3d(0, ${dragOffsetY}px, 0) scale(1.025) rotate(0.8deg)`,
                      }
                    : undefined
                }
                className={cn(
                  'card-elevated relative flex items-center gap-2 rounded-[16px] border border-black/[0.045] bg-surface p-2 transition-[box-shadow,border-color,transform] duration-150',
                  isDragging
                    ? 'z-30 border-primary/40 bg-white/95 shadow-[0_18px_36px_rgba(20,20,22,0.14)] backdrop-blur-md transition-none'
                    : 'hover:-translate-y-0.5 hover:border-black/[0.09]',
                )}
              >
                <div
                  role="button"
                  tabIndex={0}
                  aria-label={`Reorder ${folder.name}`}
                  {...handlers}
                  className="inline-flex h-11 w-9 shrink-0 cursor-grab touch-none items-center justify-center rounded-[10px] text-muted-foreground/70 transition-colors hover:bg-muted hover:text-foreground active:cursor-grabbing"
                >
                  <GripVertical className="h-4 w-4" aria-hidden="true" />
                </div>

                <button
                  type="button"
                  onClick={() => {
                    if (wasDraggedRecently()) return
                    navigate(`/notes/${folder.id}`)
                  }}
                  className="flex min-w-0 flex-1 cursor-pointer items-center justify-between gap-3 rounded-[12px] py-1.5 pr-2 text-left focus-visible:outline-2 focus-visible:outline-ring"
                >
                  <div className="flex min-w-0 items-center gap-3.5">
                    <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-[12px] bg-primary-soft text-primary">
                      <Folder className="h-5 w-5" strokeWidth={2} />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-[16px] font-bold text-foreground">
                        {folder.name}
                      </p>
                      <p className="mt-0.5 text-[13px] text-muted-foreground">
                        {folder.noteCount === 0
                          ? 'No notes yet'
                          : `${folder.noteCount} ${folder.noteCount === 1 ? 'note' : 'notes'}`}
                      </p>
                    </div>
                  </div>
                  <ChevronRight
                    className="h-5 w-5 shrink-0 text-muted-foreground"
                    aria-hidden="true"
                  />
                </button>
              </div>
            )
          })}
        </div>
      </div>

      <BottomSheet
        open={sheetOpen}
        title="New folder"
        onClose={() => setSheetOpen(false)}
      >
        <form onSubmit={handleCreateFolder} className="space-y-4">
          <Input
            label="Folder name"
            placeholder="e.g. Architecture notes"
            value={folderName}
            onChange={(e) => setFolderName(e.target.value)}
            autoFocus
          />
          <Button
            type="submit"
            fullWidth
            disabled={!folderName.trim() || createFolder.isPending}
          >
            Create folder
          </Button>
        </form>
      </BottomSheet>
    </ScreenLayout>
  )
}
