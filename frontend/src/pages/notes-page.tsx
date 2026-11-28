import { ChevronRight, Folder } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCreateNoteFolder, useNoteFolders } from '@/features/notes/use-notes'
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

  const [sheetOpen, setSheetOpen] = useState(false)
  const [folderName, setFolderName] = useState('')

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
          A folder is created automatically for every event you join or create.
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
          {folders.map((folder) => (
            <button
              key={folder.id}
              type="button"
              onClick={() => navigate(`/notes/${folder.id}`)}
              className="flex w-full cursor-pointer items-center justify-between gap-3 rounded-[16px] bg-surface p-3.5 text-left transition-colors hover:bg-surface-strong/70 focus-visible:outline-2 focus-visible:outline-ring"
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
          ))}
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
