import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import ReactMarkdown from 'react-markdown'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { ArrowUp, FileText, Plus, Square } from 'lucide-react'
import { Empty, ErrorLine, GroundingPill, MockBadge, Pill, Rows } from '@/components/common'
import { Button } from '@/components/ui/button'
import { api, streamSSE } from '@/lib/api'
import { period, relativeTime, score } from '@/lib/format'
import { useI18n } from '@/lib/i18n'
import type { Citation, Conversation, ConversationDetail, DocumentItem, GroundingStatus, Message, Page } from '@/lib/types'
import { cn } from '@/lib/utils'

interface LiveAnswer {
  id: string | null
  question: string
  content: string
  citations: Citation[]
  status: 'streaming' | 'done' | 'error'
  grounding?: GroundingStatus
  isMock?: boolean
  retrieval?: { candidates: number; sources: number; fallbacks: string[]; standalone_question: string }
  error?: string
}

/** Troca [S#] validados por links que viram chips; marcadores não validados ficam como texto. */
export function withChips(text: string, valid: Set<string>): string {
  return text.replace(/\[(S\d{1,3})\]/g, (m, s) => (valid.has(s) ? `[${s}](#cite-${s})` : m))
}

function AnswerBody({ content, citations, onCite, active }: { content: string; citations: Citation[]; onCite: (m: string) => void; active: string | null }) {
  const valid = useMemo(() => new Set(citations.map((c) => c.marker)), [citations])
  const flagged = useMemo(() => new Set(citations.filter((c) => !c.verified).map((c) => c.marker)), [citations])
  return (
    <div className="answer leading-6">
      <ReactMarkdown
        components={{
          a: ({ href, children }) => {
            const marker = href?.startsWith('#cite-') ? href.slice(6) : null
            if (!marker) return <span>{children}</span>
            return (
              <button
                type="button"
                onClick={() => onCite(marker)}
                aria-label={`Show source ${marker}`}
                className={cn(
                  'mx-0.5 inline-flex h-5 items-center rounded px-1 align-[1px] text-xs font-medium',
                  flagged.has(marker) ? 'bg-[var(--pill-negative-bg)] text-[var(--pill-negative-ink)]' : 'bg-cite text-cite-foreground',
                  active === marker && 'ring-2 ring-saffron',
                )}
              >
                {marker}
              </button>
            )
          },
        }}
      >
        {withChips(content, valid)}
      </ReactMarkdown>
    </div>
  )
}

function CiteInline({ citation }: { citation: Citation | undefined }) {
  const { t } = useI18n()
  if (!citation) return null
  return (
    <div className="mt-3 rounded-md border p-3 text-[13px] leading-5 xl:hidden">
      <div className="mb-1 flex justify-between gap-2 text-xs text-muted-foreground">
        <span className="truncate">{citation.marker} · {citation.document_title}</span>
        <span className="num shrink-0">{citation.page_number ? `p. ${citation.page_number}` : 'no page'}</span>
      </div>
      <p className="line-clamp-6 whitespace-pre-wrap">{citation.excerpt}</p>
      {citation.document_id && (
        <Link className="mt-2 inline-block text-xs underline-offset-4 hover:underline" to={`/documents/${citation.document_id}?page=${citation.page_number ?? 1}${citation.chunk_id ? `&chunk=${citation.chunk_id}` : ''}`}>
          {t('Open page')}
        </Link>
      )}
    </div>
  )
}

function ScopePicker({ value, onChange, disabled }: { value: string[]; onChange: (ids: string[]) => void; disabled?: boolean }) {
  const { t, pick } = useI18n()
  const [open, setOpen] = useState(false)
  const docs = useQuery({ queryKey: ['documents', 'ready'], queryFn: () => api.get<Page<DocumentItem>>('/documents?status=ready&limit=100') })
  const items = docs.data?.items ?? []
  const label = value.length === 0 ? t('All indexed documents') : value.length === 1 ? items.find((d) => d.id === value[0])?.title ?? pick('1 document', '1 documento', '1 documento') : `${value.length} ${pick('documents', 'documentos', 'documentos')}`
  return (
    <div className="relative">
      <button
        type="button"
        disabled={disabled}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex h-8 max-w-full items-center gap-2 rounded-md border bg-card px-2.5 text-sm disabled:opacity-60"
      >
        <FileText className="size-4 shrink-0 text-muted-foreground" strokeWidth={1.5} />
        <span className="truncate">{pick('Scope', 'Escopo', 'Alcance')}: {label}</span>
      </button>
      {open && (
        <div className="absolute top-9 left-0 z-20 w-[min(420px,85vw)] rounded-lg border bg-popover p-2 shadow-lg">
          <button type="button" className="w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent" onClick={() => onChange([])}>
            {t('All indexed documents')}
          </button>
          <div className="my-1 border-t" />
          <div className="max-h-72 overflow-auto">
            {items.map((d) => (
              <label key={d.id} className="flex cursor-pointer items-start gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-accent">
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={value.includes(d.id)}
                  onChange={(e) => onChange(e.target.checked ? [...value, d.id] : value.filter((x) => x !== d.id))}
                />
                <span className="min-w-0">
                  <span className="block truncate">{d.title}</span>
                  <span className="text-xs text-muted-foreground">{d.company?.name ?? '—'} · {period(d.fiscal_year, d.fiscal_period)}</span>
                </span>
              </label>
            ))}
            {!items.length && <p className="px-2 py-2 text-sm text-muted-foreground">{pick('No indexed documents yet.', 'Nenhum documento indexado ainda.', 'Aún no hay documentos indexados.')}</p>}
          </div>
          <div className="mt-2 flex justify-end">
            <Button className="h-8" onClick={() => setOpen(false)}>{t('Done')}</Button>
          </div>
        </div>
      )}
    </div>
  )
}

function Evidence({ citations, active, onSelect, messageId, isMock }: { citations: Citation[]; active: string | null; onSelect: (m: string) => void; messageId: string | null; isMock?: boolean }) {
  const { t, pick } = useI18n()
  const [showTrace, setShowTrace] = useState(false)
  const trace = useQuery({
    queryKey: ['trace', messageId],
    queryFn: () => api.get<{ trace: { candidates?: { chunk_id: string; page: number | null; vector_rank: number | null; fts_rank: number | null; fused_score: number; rerank_score: number | null }[]; reranker?: string; embedding_model?: string; timings_ms?: Record<string, number>; fallbacks?: string[]; query?: { expansions?: string[] } } }>(`/messages/${messageId}/trace`),
    enabled: !!messageId && showTrace,
  })
  const refs = useRef<Record<string, HTMLLIElement | null>>({})
  useEffect(() => {
    if (active) refs.current[active]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [active])

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between px-5 pt-4 pb-3">
        <h2 className="text-base font-medium">{t('Evidence')}</h2>
        {isMock && <MockBadge />}
      </div>
      <div className="min-h-0 flex-1 overflow-auto px-5 pb-5">
        {citations.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t('Sources cited by the selected answer appear here, with the page and the exact excerpt.')}</p>
        ) : (
          <ol className="space-y-3">
            {citations.map((c) => (
              <li
                key={c.marker}
                ref={(el) => {
                  refs.current[c.marker] = el
                }}
                className={cn('rounded-md border p-3 transition-colors', active === c.marker && 'border-data bg-data-soft/40')}
              >
                <button type="button" onClick={() => onSelect(c.marker)} className="flex w-full items-baseline justify-between gap-2 text-left">
                  <span className="min-w-0">
                    <span className="mr-1.5 rounded bg-cite px-1 text-xs font-medium text-cite-foreground">{c.marker}</span>
                    <span className="text-sm font-medium">{c.document_title}</span>
                  </span>
                  <span className="num shrink-0 text-xs text-muted-foreground">{c.page_number ? `p. ${c.page_number}` : pick('no page', 'sem página', 'sin página')}</span>
                </button>
                {c.section_title && <div className="mt-1 text-xs text-muted-foreground">{c.section_title}</div>}
                <blockquote className="mt-2 line-clamp-[8] rounded bg-muted px-3 py-2 text-[13px] leading-5 whitespace-pre-wrap">{c.excerpt}</blockquote>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
                  <span className="num">{pick('Relevance', 'Relevância', 'Relevancia')} {score(c.rerank_score, 2)}</span>
                  {!c.verified && <Pill tone="warning" title={`${pick('Not found in this source', 'Não encontrado nesta fonte', 'No encontrado en esta fuente')}: ${c.unverified_figures.join(', ')}`}>{t('Figure not matched')}</Pill>}
                  {c.document_id && (
                    <Link className="text-foreground underline-offset-4 hover:underline" to={`/documents/${c.document_id}?page=${c.page_number ?? 1}${c.chunk_id ? `&chunk=${c.chunk_id}` : ''}`}>
                      {t('Open page')}
                    </Link>
                  )}
                </div>
              </li>
            ))}
          </ol>
        )}
        {messageId && (
          <div className="mt-5 border-t pt-4">
            <button type="button" className="text-sm text-muted-foreground hover:text-foreground" aria-expanded={showTrace} onClick={() => setShowTrace(!showTrace)}>
              {showTrace ? t('Hide retrieval trace') : t('Show retrieval trace')}
            </button>
            {showTrace && (trace.isLoading ? <Rows n={3} /> : trace.data && (
              <div className="mt-3 text-xs">
                <p className="text-muted-foreground">
                  {trace.data.trace.embedding_model} · reranker {trace.data.trace.reranker} · {Math.round(trace.data.trace.timings_ms?.total ?? 0)} ms
                </p>
                {!!trace.data.trace.query?.expansions?.length && (
                  <p className="mt-1 text-muted-foreground">Expanded with: {trace.data.trace.query.expansions.join(', ')}</p>
                )}
                {!!trace.data.trace.fallbacks?.length && <p className="mt-1 text-[var(--pill-warning-ink)]">Fallbacks: {trace.data.trace.fallbacks.join(', ')}</p>}
                <table className="mt-2 w-full">
                  <thead>
                    <tr className="text-left text-muted-foreground">
                      <th className="py-1 font-normal">#</th>
                      <th className="py-1 text-right font-normal">Page</th>
                      <th className="py-1 text-right font-normal">Vector</th>
                      <th className="py-1 text-right font-normal">Text</th>
                      <th className="py-1 text-right font-normal">RRF</th>
                      <th className="py-1 text-right font-normal">Rerank</th>
                    </tr>
                  </thead>
                  <tbody className="num">
                    {trace.data.trace.candidates?.slice(0, 12).map((c, i) => (
                      <tr key={c.chunk_id} className="border-t border-rule">
                        <td className="py-1">{i + 1}</td>
                        <td className="py-1 text-right">{c.page ?? '—'}</td>
                        <td className="py-1 text-right">{c.vector_rank ?? '—'}</td>
                        <td className="py-1 text-right">{c.fts_rank ?? '—'}</td>
                        <td className="py-1 text-right">{c.fused_score.toFixed(4)}</td>
                        <td className="py-1 text-right">{score(c.rerank_score, 3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

/** A rota remonta a tela ao trocar de conversa (estado de streaming zerado sem efeitos). */
export function Research() {
  const { id } = useParams()
  return <ResearchView key={id ?? 'new'} />
}

function ResearchView() {
  const { id } = useParams()
  const { t, pick } = useI18n()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [scope, setScope] = useState<string[]>(params.get('doc') ? [params.get('doc')!] : [])
  const [input, setInput] = useState('')
  const [live, setLive] = useState<LiveAnswer | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [activeCite, setActiveCite] = useState<string | null>(null)
  const abort = useRef<AbortController | null>(null)
  const bottom = useRef<HTMLDivElement>(null)

  const convs = useQuery({ queryKey: ['conversations'], queryFn: () => api.get<Conversation[]>('/conversations') })
  const conv = useQuery({ queryKey: ['conversation', id], queryFn: () => api.get<ConversationDetail>(`/conversations/${id}`), enabled: !!id })
  const suggestions = useQuery({
    queryKey: ['suggestions', scope],
    queryFn: () => api.get<{ questions: string[] }>(`/suggested-questions?${scope.map((d) => `document_ids=${d}`).join('&')}`),
  })

  useEffect(() => {
    if (conv.data) setScope(conv.data.scope.document_ids ?? [])
  }, [conv.data])
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'end' })
  }, [live?.content, conv.data?.messages.length])

  const messages = conv.data?.messages ?? []
  const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant')
  const shownId = selected ?? live?.id ?? lastAssistant?.id ?? null
  const shown: Pick<Message, 'citations' | 'is_mock'> | undefined =
    live && (shownId === live.id || !selected) ? { citations: live.citations, is_mock: !!live.isMock } : messages.find((m) => m.id === shownId)

  async function ask(question: string) {
    if (!question.trim() || live?.status === 'streaming') return
    let convId = id
    if (!convId) {
      const created = await api.post<Conversation>('/conversations', { scope: { document_ids: scope } })
      convId = created.id
    } else if (JSON.stringify(scope) !== JSON.stringify(conv.data?.scope.document_ids ?? [])) {
      await api.patch(`/conversations/${convId}`, { scope: { document_ids: scope } })
    }
    setInput('')
    setSelected(null)
    setActiveCite(null)
    const state: LiveAnswer = { id: null, question, content: '', citations: [], status: 'streaming' }
    setLive({ ...state })
    abort.current = new AbortController()
    try {
      for await (const ev of streamSSE(`/conversations/${convId}/messages`, { content: question }, abort.current.signal)) {
        if (ev.event === 'meta') {
          state.id = String(ev.data.message_id)
          state.retrieval = ev.data.retrieval as LiveAnswer['retrieval']
          state.isMock = Boolean((ev.data.provider as { is_mock: boolean }).is_mock)
        } else if (ev.event === 'token') state.content += String(ev.data.text)
        else if (ev.event === 'citations') {
          state.content = String(ev.data.content)
          state.citations = ev.data.citations as Citation[]
        } else if (ev.event === 'done') {
          state.status = 'done'
          state.grounding = ev.data.grounding_status as GroundingStatus
        } else if (ev.event === 'error') {
          state.status = 'error'
          state.error = String(ev.data.detail)
        }
        setLive({ ...state })
      }
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) {
        state.status = 'error'
        state.error = e instanceof Error ? e.message : 'The answer could not be generated.'
        setLive({ ...state })
      }
    } finally {
      await qc.invalidateQueries({ queryKey: ['conversation', convId] })
      qc.invalidateQueries({ queryKey: ['conversations'] })
      // Conversa nova: a URL muda só depois da resposta, para não remontar a tela no meio do stream.
      if (!id) navigate(`/research/${convId}`, { replace: true })
      else if (state.status === 'done') setLive(null)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    ask(input)
  }

  const streaming = live?.status === 'streaming'

  return (
    <div className="grid h-[calc(100svh-48px)] lg:h-full lg:grid-cols-[232px_minmax(0,1fr)] xl:grid-cols-[232px_minmax(0,1fr)_360px]">
      <aside className="hidden flex-col border-r lg:flex" aria-label={t('Conversations')}>
        <div className="flex items-center justify-between px-4 pt-5 pb-3">
          <h1 className="text-base font-semibold">{t('Research')}</h1>
          <Button variant="secondary" size="icon" aria-label={t('New question')} title={t('New question')} onClick={() => navigate('/research')}>
            <Plus className="size-4" />
          </Button>
        </div>
        <ul className="min-h-0 flex-1 overflow-auto px-2 pb-4">
          {convs.data?.map((c) => (
            <li key={c.id}>
              <Link
                to={`/research/${c.id}`}
                className={cn('block rounded-md px-2.5 py-2 text-sm hover:bg-accent', c.id === id && 'bg-sidebar-accent')}
              >
                <span className="line-clamp-2">{c.title}</span>
                <span className="text-xs text-muted-foreground">{relativeTime(c.updated_at)}</span>
              </Link>
            </li>
          ))}
          {convs.data?.length === 0 && <li className="px-2.5 text-sm text-muted-foreground">{t('No conversations yet.')}</li>}
        </ul>
      </aside>

      <section className="flex min-h-0 flex-col" aria-label="Conversation">
        <div className="flex flex-wrap items-center gap-2 border-b px-4 py-3 sm:px-6">
          <ScopePicker value={scope} onChange={setScope} disabled={streaming} />
          <span className="text-xs text-muted-foreground">{t('Answers cite only documents in scope. Earlier answers are never used as evidence.')}</span>
        </div>
        <div className="min-h-0 flex-1 overflow-auto px-4 py-6 sm:px-6">
          <div className="mx-auto max-w-[760px] space-y-6">
            {conv.isError && <ErrorLine error={conv.error} />}
            {!id && !live && (
              <div className="pt-[6vh]">
                <h2 className="text-2xl font-semibold tracking-[-0.01em]">{t('Ask your reports')}</h2>
                <p className="mt-1 text-muted-foreground">{t('Every answer cites the page it came from, or says the documents do not cover it.')}</p>
                <div className="mt-6 grid gap-2 sm:grid-cols-2">
                  {(suggestions.data?.questions ?? []).map((q) => (
                    <button key={q} type="button" onClick={() => ask(q)} className="rounded-md border bg-card px-3 py-2.5 text-left text-sm hover:bg-accent">
                      {q}
                    </button>
                  ))}
                </div>
                {suggestions.data?.questions.length === 0 && <Empty>{t('Upload and index a report to start asking questions.')}</Empty>}
              </div>
            )}
            {id && conv.isLoading && <Rows n={6} />}
            {messages.map((m) =>
              m.role === 'user' ? (
                <p key={m.id} className="ml-auto w-fit max-w-[85%] rounded-lg bg-secondary px-4 py-2.5">{m.content}</p>
              ) : (
                <article
                  key={m.id}
                  onClick={() => setSelected(m.id)}
                  className={cn('rounded-lg border bg-card p-5', shownId === m.id && !live && 'border-foreground/30')}
                >
                  {m.status === 'failed' ? (
                    <p className="text-sm text-negative">{m.content}</p>
                  ) : (
                    <>
                      <AnswerBody content={m.content} citations={m.citations} onCite={(c) => { setSelected(m.id); setActiveCite(c) }} active={shownId === m.id ? activeCite : null} />
                      {shownId === m.id && <CiteInline citation={m.citations.find((c) => c.marker === activeCite)} />}
                    </>
                  )}
                  <footer className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    {m.grounding_status && <GroundingPill status={m.grounding_status} />}
                    {m.is_mock && <MockBadge />}
                    <span>{m.citations.length} {m.citations.length === 1 ? pick('source', 'fonte', 'fuente') : pick('sources', 'fontes', 'fuentes')}</span>
                    {m.latency_ms !== null && <span className="num">· {(m.latency_ms / 1000).toFixed(1)} s</span>}
                    {m.llm_model && <span>· {m.llm_provider}/{m.llm_model}</span>}
                  </footer>
                </article>
              ),
            )}
            {live && (
              <>
                {!messages.some((m) => m.role === 'user' && m.content === live.question && live.status !== 'streaming') && (
                  <p className="ml-auto w-fit max-w-[85%] rounded-lg bg-secondary px-4 py-2.5">{live.question}</p>
                )}
                <article className="rounded-lg border bg-card p-5" aria-live="polite" aria-busy={streaming}>
                  {live.retrieval && (
                    <p className="mb-3 text-xs text-muted-foreground">
                      Retrieved {live.retrieval.candidates} passages, kept {live.retrieval.sources} as evidence
                      {live.retrieval.fallbacks.length ? ` · ${live.retrieval.fallbacks.join(', ')}` : ''}
                    </p>
                  )}
                  {!live.content && streaming && <Rows n={3} />}
                  {live.content && <AnswerBody content={live.content} citations={live.citations} onCite={setActiveCite} active={activeCite} />}
                  <CiteInline citation={live.citations.find((c) => c.marker === activeCite)} />
                  {live.status === 'error' && <p className="text-sm text-negative" role="alert">{live.error}</p>}
                  <footer className="mt-3 flex items-center gap-2 text-xs text-muted-foreground">
                    {live.grounding && <GroundingPill status={live.grounding} />}
                    {live.isMock && <MockBadge />}
                    {streaming && <span>{t('Writing… citations are checked when the answer completes')}</span>}
                  </footer>
                </article>
              </>
            )}
            <div ref={bottom} />
          </div>
        </div>
        <form onSubmit={submit} className="border-t px-4 py-3 sm:px-6">
          <div className="mx-auto flex max-w-[760px] items-end gap-2 rounded-lg border bg-card p-2 focus-within:ring-2 focus-within:ring-ring/50">
            <label htmlFor="question" className="sr-only">{t('Question')}</label>
            <textarea
              id="question"
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  ask(input)
                }
              }}
              placeholder={t('Ask about revenue drivers, debt, risks, changes between periods…')}
              className="max-h-40 min-h-9 flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none placeholder:text-muted-foreground"
            />
            {streaming ? (
              <Button type="button" variant="secondary" size="icon" aria-label={t('Stop')} onClick={() => abort.current?.abort()}>
                <Square className="size-4" />
              </Button>
            ) : (
              <Button type="submit" size="icon" aria-label={t('Send question')} disabled={!input.trim()}>
                <ArrowUp className="size-4" />
              </Button>
            )}
          </div>
        </form>
      </section>

      <aside className="hidden min-h-0 border-l bg-card xl:block" aria-label={t('Evidence')}>
        <Evidence
          citations={shown?.citations ?? []}
          active={activeCite}
          onSelect={setActiveCite}
          messageId={live?.status === 'streaming' ? null : shownId}
          isMock={shown?.is_mock}
        />
      </aside>
    </div>
  )
}
