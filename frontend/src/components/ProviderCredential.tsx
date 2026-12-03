import { useEffect, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Eye, EyeOff, KeyRound } from 'lucide-react'
import { ErrorLine } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import type { ProviderInfo } from '@/lib/types'

const REVEAL_SECONDS = 30

/** Chave de API do provedor, guardada cifrada no servidor. Oculta por padrão; ver exige a senha da conta. */
export function ProviderCredential({ provider, name, admin }: { provider: ProviderInfo; name: string; admin: boolean }) {
  const { t } = useI18n()
  const qc = useQueryClient()
  const [key, setKey] = useState('')
  const [url, setUrl] = useState(provider.base_url ?? '')
  const [replacing, setReplacing] = useState(false)
  const [asking, setAsking] = useState(false)
  const [password, setPassword] = useState('')
  const [revealed, setRevealed] = useState<string | null>(null)

  useEffect(() => {
    setKey('')
    setUrl(provider.base_url ?? '')
    setReplacing(false)
    setAsking(false)
    setPassword('')
    setRevealed(null)
  }, [provider.name, provider.base_url])

  useEffect(() => {
    if (!revealed) return
    const id = window.setTimeout(() => setRevealed(null), REVEAL_SECONDS * 1000)
    return () => window.clearTimeout(id)
  }, [revealed])

  const base = `/settings/credentials/${provider.name}`
  const refresh = (list: ProviderInfo[]) => qc.setQueryData(['providers'], list)
  const save = useMutation({
    mutationFn: () => api.put<ProviderInfo[]>(base, { api_key: key || null, base_url: provider.accepts_base_url ? url : null }),
    onSuccess: (list) => {
      refresh(list)
      setKey('')
      setReplacing(false)
      setRevealed(null)
    },
  })
  const remove = useMutation({
    mutationFn: () => api.delete<ProviderInfo[]>(base),
    onSuccess: (list) => {
      refresh(list)
      setRevealed(null)
    },
  })
  const reveal = useMutation({
    mutationFn: () => api.post<{ api_key: string }>(`${base}/reveal`, { password }),
    onSuccess: (r) => {
      setRevealed(r.api_key)
      setAsking(false)
      setPassword('')
    },
  })

  if (!provider.accepts_saved_key && !provider.accepts_base_url) return null
  const showKeyInput = provider.accepts_saved_key && (!provider.key_saved || replacing)
  const canSave = (provider.accepts_saved_key ? key.trim().length > 0 || (provider.key_saved && !replacing) : true) && !save.isPending
  const urlChanged = provider.accepts_base_url && url.trim() !== (provider.base_url ?? '')

  return (
    <div className="mt-4 rounded-lg border bg-background/60 p-4" data-tour="api-key">
      <h3 className="flex items-center gap-2 text-sm font-medium">
        <KeyRound className="size-4 text-muted-foreground" aria-hidden /> {provider.accepts_saved_key ? t('API key') : t('Server address')} · {name}
      </h3>
      <p className="mt-1 text-xs text-muted-foreground">
        {provider.accepts_saved_key
          ? t('Saved encrypted on the server. It is never shown again unless you confirm your password.')
          : t('Where your Ollama server is running, for example http://localhost:11434.')}
      </p>

      {provider.accepts_saved_key && provider.key_saved && !replacing && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <code className="min-w-0 flex-1 truncate rounded-md border bg-card px-3 py-2 font-mono text-sm" aria-label={t('Saved API key')}>
            {revealed ?? `${'•'.repeat(18)}${provider.key_hint ?? ''}`}
          </code>
          {admin && (
            <>
              {revealed ? (
                <Button type="button" variant="secondary" className="h-9" onClick={() => setRevealed(null)}>
                  <EyeOff className="size-4" /> {t('Hide')}
                </Button>
              ) : (
                <Button type="button" variant="secondary" className="h-9" onClick={() => setAsking(!asking)}>
                  <Eye className="size-4" /> {t('Show')}
                </Button>
              )}
              <Button type="button" variant="secondary" className="h-9" onClick={() => setReplacing(true)}>
                {t('Replace')}
              </Button>
              <Button type="button" variant="secondary" className="h-9" disabled={remove.isPending} onClick={() => window.confirm(t('Remove the saved key?')) && remove.mutate()}>
                {t('Remove')}
              </Button>
            </>
          )}
        </div>
      )}

      {asking && !revealed && (
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (password) reveal.mutate()
          }}
        >
          <label className="min-w-[200px] flex-1 space-y-1 text-xs font-medium">
            {t('Confirm your account password to view the key')}
            <Input type="password" autoComplete="current-password" autoFocus className="h-9 font-normal" value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <Button type="submit" className="h-9" disabled={!password || reveal.isPending}>
            {reveal.isPending ? t('Checking…') : t('Confirm')}
          </Button>
        </form>
      )}
      {revealed && <p className="mt-2 text-xs text-muted-foreground">{t('Hidden again in {n} seconds.', { n: REVEAL_SECONDS })}</p>}

      {admin && showKeyInput && (
        <label className="mt-3 block space-y-1 text-xs font-medium">
          {provider.key_saved ? t('New API key') : t('Paste your API key')}
          <Input
            type="password"
            autoComplete="off"
            spellCheck={false}
            className="h-9 font-mono font-normal"
            value={key}
            onChange={(e) => setKey(e.target.value)}
            placeholder="sk-…"
          />
        </label>
      )}
      {admin && provider.accepts_base_url && (
        <label className="mt-3 block space-y-1 text-xs font-medium">
          {t('Server address')}
          <Input className="h-9 font-normal" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="http://localhost:11434" />
        </label>
      )}
      {admin && (showKeyInput || urlChanged) && (
        <div className="mt-3 flex gap-2">
          <Button type="button" className="h-9" disabled={!canSave || (!showKeyInput && !urlChanged)} onClick={() => save.mutate()}>
            {save.isPending ? t('Saving…') : t('Save')}
          </Button>
          {replacing && (
            <Button type="button" variant="secondary" className="h-9" onClick={() => { setReplacing(false); setKey('') }}>
              {t('Cancel')}
            </Button>
          )}
        </div>
      )}
      {(save.isError || remove.isError || reveal.isError) && <div className="mt-2"><ErrorLine error={save.error ?? remove.error ?? reveal.error} /></div>}
      {!admin && <p className="mt-2 text-xs text-muted-foreground">{t('Only admins can change or view keys.')}</p>}
    </div>
  )
}
