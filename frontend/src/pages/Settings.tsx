import { useEffect, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check } from 'lucide-react'
import { LangToggle } from '@/components/LangToggle'
import { ProviderCredential } from '@/components/ProviderCredential'
import { ErrorLine, PageHeader, Pill, Rows } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api } from '@/lib/api'
import { can, useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { useTheme, type Theme } from '@/lib/theme'
import type { AISettings, ProviderInfo } from '@/lib/types'
import { cn } from '@/lib/utils'

const FIELD = 'h-10 w-full rounded-md border bg-card px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:opacity-60'

function Section({ title, description, children }: { title: string; description: ReactNode; children: ReactNode }) {
  return (
    <section className="grid gap-4 border-t py-8 first:border-t-0 first:pt-0 md:grid-cols-[minmax(0,300px)_minmax(0,1fr)] md:gap-10">
      <div>
        <h2 className="text-base font-semibold">{title}</h2>
        <div className="mt-1 text-sm text-muted-foreground">{description}</div>
      </div>
      <div className="min-w-0 rounded-xl border bg-card p-5">{children}</div>
    </section>
  )
}

function Toggle({ label, checked, onChange, disabled }: { label: string; checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="flex items-center justify-between gap-4 py-2.5">
      <span className="text-sm">{label}</span>
      <input type="checkbox" role="switch" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} className="size-4 accent-[var(--primary)]" />
    </label>
  )
}

export function Settings() {
  const qc = useQueryClient()
  const { role } = useAuth()
  const { t } = useI18n()
  const { theme, setTheme } = useTheme()
  const admin = can(role, 'admin')
  const providers = useQuery({ queryKey: ['providers'], queryFn: () => api.get<ProviderInfo[]>('/settings/providers') })
  const settings = useQuery({ queryKey: ['ai-settings'], queryFn: () => api.get<AISettings>('/settings/ai') })
  const [draft, setDraft] = useState<AISettings | null>(null)
  useEffect(() => {
    if (settings.data) setDraft(settings.data)
  }, [settings.data])
  const save = useMutation({
    mutationFn: (body: AISettings) => api.put<AISettings>('/settings/ai', body),
    onSuccess: (data) => {
      qc.setQueryData(['ai-settings'], data)
    },
  })

  const byKind = (kind: ProviderInfo['kind']) => providers.data?.filter((p) => p.kind === kind) ?? []
  const llms = byKind('llm')
  const llm = llms.find((p) => p.name === draft?.llm_provider)
  const emb = byKind('embedding').find((p) => p.name === draft?.embedding_provider)
  const embeddingChanged = draft && settings.data && (draft.embedding_provider !== settings.data.embedding_provider || draft.embedding_model !== settings.data.embedding_model)
  const set = (patch: Partial<AISettings>) => draft && setDraft({ ...draft, ...patch })
  const setRag = (patch: Partial<AISettings['rag_config']>) => draft && setDraft({ ...draft, rag_config: { ...draft.rag_config, ...patch } })
  const providerName = (p: ProviderInfo) => p.label ?? p.name

  return (
    <div className="max-w-[1100px]">
      <PageHeader
        title={t('Settings')}
        line={admin ? t('Changes apply to everyone in this organization.') : t('Only admins can change AI settings for this organization.')}
        actions={
          admin && (
            <Button className="h-9" disabled={!draft || save.isPending} onClick={() => draft && save.mutate(draft)}>
              {save.isPending ? t('Saving…') : save.isSuccess ? t('Saved') : t('Save changes')}
            </Button>
          )
        }
      />
      {(settings.isError || save.isError) && <ErrorLine error={settings.error ?? save.error} />}
      {!draft ? (
        <Rows n={8} />
      ) : (
        <>
          <Section
            title={t('Language model')}
            description={t('Writes the answers from the retrieved passages. API keys are saved encrypted on the server and never shown without your password.')}
          >
            <h3 className="mb-1 text-sm font-medium">{t('Connect another provider')}</h3>
            <p className="mb-3 text-sm text-muted-foreground">
              {t('Gemini, Claude, GPT, a local Ollama model, or any OpenAI-compatible service (DeepSeek, Groq, OpenRouter, Mistral…). Pick one to see what it needs.')}
            </p>
            <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-label={t('Provider')}>
              {llms.map((p) => {
                const selected = draft.llm_provider === p.name
                return (
                  <button
                    key={p.name}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    disabled={!admin}
                    onClick={() => set({ llm_provider: p.name, llm_model: p.models[0] ?? '' })}
                    className={cn(
                      'flex items-center justify-between gap-3 rounded-lg border p-3 text-left transition-colors hover:bg-accent disabled:opacity-60',
                      selected && 'border-primary bg-accent ring-1 ring-primary',
                    )}
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{providerName(p)}</span>
                      <span className="block truncate text-xs text-muted-foreground">{p.models.slice(0, 2).join(', ') || (p.name === 'custom' ? 'OpenAI-compatible' : '—')}</span>
                    </span>
                    {p.is_mock ? <Pill tone="warning">Mock</Pill> : p.configured ? <Pill tone="positive">{t('Connected')}</Pill> : <Pill>{t('Not connected')}</Pill>}
                    {selected && <Check className="sr-only" />}
                  </button>
                )
              })}
            </div>

            {llm && <ProviderCredential provider={llm} name={providerName(llm)} admin={admin} />}

            {llm && !llm.configured && !llm.is_mock && (
              <div className="mt-4 rounded-lg border border-ember/50 bg-cite/50 p-4 text-sm" role="note">
                <p className="mb-2 text-cite-foreground">
                  {llm.accepts_saved_key || llm.accepts_base_url
                    ? t('Or add these to the server settings (.env) and restart the API:')
                    : t('To connect it, add these to the server settings (.env) and restart the API:')}
                </p>
                <pre className="overflow-x-auto rounded-md bg-background p-3 font-mono text-[13px] leading-6 text-foreground">
                  {llm.env_vars.map((v) => `${v}=...`).join('\n')}
                </pre>
              </div>
            )}
            {llm?.is_mock && <p className="mt-4 text-sm text-[var(--pill-warning-ink)]">{t('Mock: answers are extracted sentences, not generated text')}</p>}

            <label className="mt-5 block space-y-2 text-sm font-medium">
              {t('Model')}
              <Input
                list="llm-models"
                className="h-10 font-normal"
                disabled={!admin}
                value={draft.llm_model}
                placeholder={t('Type or pick a model name')}
                onChange={(e) => set({ llm_model: e.target.value })}
              />
              <datalist id="llm-models">
                {(llm?.models ?? []).map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
            </label>
          </Section>

          <Section
            title={t('Embeddings')}
            description={t('Turns passages and questions into vectors. Each vector records the model that made it, so models are never mixed.')}
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="space-y-2 text-sm font-medium">
                {t('Provider')}
                <select
                  className={FIELD}
                  disabled={!admin}
                  value={draft.embedding_provider}
                  onChange={(e) => {
                    const p = byKind('embedding').find((x) => x.name === e.target.value)
                    set({ embedding_provider: e.target.value, embedding_model: p?.models[0] ?? '' })
                  }}
                >
                  {byKind('embedding').map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.name} {p.configured ? '' : `(${t('Not connected')})`}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-2 text-sm font-medium">
                {t('Model')}
                <select className={FIELD} disabled={!admin} value={draft.embedding_model} onChange={(e) => set({ embedding_model: e.target.value })}>
                  {(emb?.models ?? [draft.embedding_model]).map((m) => (
                    <option key={m}>{m}</option>
                  ))}
                </select>
              </label>
            </div>
            {emb && !emb.configured && emb.env_vars.length > 0 && (
              <p className="mt-3 text-sm text-muted-foreground">
                {t('To connect it, add these to the server settings (.env) and restart the API:')} <code className="font-mono">{emb.env_vars.join(', ')}</code>
              </p>
            )}
            {embeddingChanged && (
              <p className="mt-3 text-sm text-[var(--pill-warning-ink)]">
                {t('Existing documents keep their current vectors. Reprocess them to search with the new model; until then, search falls back to full-text.')}
              </p>
            )}
          </Section>

          <Section title={t('Retrieval')} description={t('How candidates are found, fused and reranked before the model sees them.')}>
            <div className="grid gap-4 sm:grid-cols-3">
              <label className="space-y-2 text-sm font-medium">
                {t('Reranker')}
                <select className={FIELD} disabled={!admin} value={draft.reranker} onChange={(e) => set({ reranker: e.target.value })}>
                  {byKind('reranker').map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.name} {p.configured ? '' : `(${t('Not connected')})`}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-2 text-sm font-medium">
                {t('Fusion')}
                <select className={FIELD} disabled={!admin} value={draft.rag_config.fusion} onChange={(e) => setRag({ fusion: e.target.value as 'rrf' | 'weighted' })}>
                  <option value="rrf">Reciprocal rank fusion</option>
                  <option value="weighted">Weighted scores</option>
                </select>
              </label>
              <label className="space-y-2 text-sm font-medium">
                {t('Sources per answer')}
                <Input type="number" min={1} max={30} disabled={!admin} className="h-10" value={draft.rag_config.final_sources} onChange={(e) => setRag({ final_sources: Number(e.target.value) })} />
              </label>
            </div>
            <div className="mt-4 divide-y divide-[var(--rule)]">
              <Toggle label={t('Vector search')} checked={draft.rag_config.use_vector} disabled={!admin} onChange={(v) => setRag({ use_vector: v })} />
              <Toggle label={t('Full-text search')} checked={draft.rag_config.use_fts} disabled={!admin} onChange={(v) => setRag({ use_fts: v })} />
              <Toggle label={t('Query expansion with financial synonyms')} checked={draft.rag_config.query_expansion} disabled={!admin} onChange={(v) => setRag({ query_expansion: v })} />
              <Toggle label={t('Multi-query retrieval (needs a language model)')} checked={draft.rag_config.multi_query} disabled={!admin} onChange={(v) => setRag({ multi_query: v })} />
              <Toggle label={t('Expand to the surrounding section')} checked={draft.rag_config.parent_expansion} disabled={!admin} onChange={(v) => setRag({ parent_expansion: v })} />
            </div>
          </Section>

          <Section title={t('Appearance')} description={t('Theme and language are saved in this browser.')}>
            <div className="space-y-5">
              <div>
                <div className="mb-2 text-sm font-medium">{t('Theme')}</div>
                <div role="radiogroup" aria-label={t('Theme')} className="flex gap-2">
                  {(['light', 'dark', 'system'] as Theme[]).map((v) => (
                    <button
                      key={v}
                      type="button"
                      role="radio"
                      aria-checked={theme === v}
                      onClick={() => setTheme(v)}
                      className={cn('h-9 rounded-md border px-4 text-sm capitalize', theme === v ? 'border-primary bg-primary text-primary-foreground' : 'text-muted-foreground hover:text-foreground')}
                    >
                      {t(v === 'light' ? 'Light' : v === 'dark' ? 'Dark' : 'System')}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <div className="mb-2 text-sm font-medium">{t('Language')}</div>
                <LangToggle className="w-fit" />
              </div>
            </div>
          </Section>
        </>
      )}
    </div>
  )
}
