import { useEffect, useRef, useState, type FormEvent } from 'react'
import { X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import type { Organization } from '@/lib/types'

/** Cria uma nova organização (um workspace separado) e troca para ela. */
export function NewOrgDialog({ onClose }: { onClose: () => void }) {
  const { t } = useI18n()
  const { refreshMe, setOrg } = useAuth()
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    input.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (name.trim().length < 2) return
    setBusy(true)
    setError(null)
    try {
      const org = await api.post<Organization>('/organizations', { name: name.trim() })
      await refreshMe()
      setOrg(org.id)
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error')
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-[70] flex items-start justify-center bg-black/50 p-4 pt-[14vh]" role="dialog" aria-modal="true" aria-labelledby="neworg-title">
      <form onSubmit={submit} className="w-full max-w-md rounded-xl border bg-popover p-6 text-popover-foreground shadow-xl">
        <div className="mb-3 flex items-center justify-between">
          <h2 id="neworg-title" className="text-base font-semibold">
            {t('New organization')}
          </h2>
          <button type="button" aria-label={t('Close')} onClick={onClose} className="flex size-8 items-center justify-center rounded-md hover:bg-accent">
            <X className="size-4" />
          </button>
        </div>
        <p id="neworg-help" className="mb-4 text-sm text-muted-foreground">
          {t('Each organization is a separate workspace, for example one per company or client. Documents are never shared between them.')}
        </p>
        <Label htmlFor="neworg-name">{t('Organization name')}</Label>
        <Input
          id="neworg-name"
          ref={input}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder={t('e.g. Acme Capital research')}
          aria-describedby="neworg-help"
          maxLength={200}
          className="mt-2 h-10"
        />
        {error && (
          <p role="alert" className="mt-3 text-sm text-negative">
            {error}
          </p>
        )}
        <div className="mt-6 flex justify-end gap-2">
          <Button type="button" variant="secondary" className="h-9" onClick={onClose}>
            {t('Cancel')}
          </Button>
          <Button type="submit" className="h-9" disabled={busy || name.trim().length < 2}>
            {busy ? t('Creating…') : t('Create organization')}
          </Button>
        </div>
      </form>
    </div>
  )
}
