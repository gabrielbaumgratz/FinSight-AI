import { lazy, Suspense, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { ArrowLeft } from 'lucide-react'
import { Empty, ErrorLine, MockBadge, Panel, Pill, Rows, StatusPill, VerifyPill } from '@/components/common'
import { Button } from '@/components/ui/button'
import { api, fetchBlob } from '@/lib/api'
import { can, useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { DOC_TYPE_LABEL, METRIC_LABEL, bytes, money, period } from '@/lib/format'
import type { Chunk, DocumentItem, Job, Metric, Page, PageText } from '@/lib/types'
import { cn } from '@/lib/utils'

const PdfViewer = lazy(() => import('@/components/PdfViewer').then((m) => ({ default: m.PdfViewer })))

function Meta({ label, children }: { label: string; children: React.ReactNode }) {
  const { t } = useI18n()
  return (
    <div className="flex justify-between gap-4 border-t border-rule py-2 first:border-t-0">
      <dt className="text-muted-foreground">{t(label)}</dt>
      <dd className="num text-right">{children}</dd>
    </div>
  )
}

function Metrics({ documentId, onOpenPage }: { documentId: string; onOpenPage: (p: number) => void }) {
  const qc = useQueryClient()
  const { role } = useAuth()
  const { t } = useI18n()
  const q = useQuery({ queryKey: ['metrics', documentId], queryFn: () => api.get<Metric[]>(`/metrics?document_id=${documentId}`) })
  const verify = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => api.patch(`/metrics/${id}`, { verification_status: status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['metrics', documentId] }),
  })
  if (q.isLoading) return <Rows />
  if (!q.data?.length) return <Empty>{t('No financial figures were extracted from this document.')}</Empty>
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-muted-foreground">
          <th className="pb-2 font-normal">{t('Figure')}</th>
          <th className="pb-2 text-right font-normal">{t('Value')}</th>
          <th className="pb-2 pl-3 text-right font-normal">{t('Page')}</th>
        </tr>
      </thead>
      <tbody>
        {q.data.map((m) => (
          <tr key={m.id} className="group border-t border-rule align-top">
            <td className="py-2 pr-2">
              <div>{t(METRIC_LABEL[m.metric_type])}</div>
              <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                <span>{m.period_label ?? '—'}</span>
                <VerifyPill status={m.verification_status} />
              </div>
              {can(role, 'analyst') && m.verification_status !== 'user_verified' && (
                <div className="mt-1 hidden gap-2 text-xs group-hover:flex group-focus-within:flex">
                  <button type="button" className="text-muted-foreground hover:text-foreground" onClick={() => verify.mutate({ id: m.id, status: 'user_verified' })}>
                    {t('Mark as checked')}
                  </button>
                  <button type="button" className="text-muted-foreground hover:text-negative" onClick={() => verify.mutate({ id: m.id, status: 'rejected' })}>
                    {t('Reject')}
                  </button>
                </div>
              )}
            </td>
            <td className="num py-2 text-right" title={`${t('Source text')}: ${m.value_raw} (${m.scale})`}>
              {money(m.value, m.currency)}
            </td>
            <td className="num py-2 pl-3 text-right">
              {m.page_number ? (
                <button type="button" className="underline-offset-4 hover:underline" onClick={() => onOpenPage(m.page_number!)}>
                  {m.page_number}
                </button>
              ) : (
                '—'
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export function DocumentDetail() {
  const { id = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { role } = useAuth()
  const { t, pick } = useI18n()
  const page = Number(params.get('page') ?? 1)
  const chunkId = params.get('chunk')
  const [tab, setTab] = useState<'metrics' | 'text' | 'chunks'>('metrics')

  const doc = useQuery({
    queryKey: ['document', id],
    queryFn: () => api.get<DocumentItem>(`/documents/${id}`),
    refetchInterval: (q) => (q.state.data && ['queued', 'processing'].includes(q.state.data.status) ? 2500 : false),
  })
  const isPdf = doc.data?.current_version?.mime_type === 'application/pdf'
  const file = useQuery({
    queryKey: ['file', id, doc.data?.current_version?.id],
    queryFn: () => fetchBlob(`/documents/${id}/file`),
    enabled: isPdf,
    staleTime: Infinity,
  })
  const pages = useQuery({
    queryKey: ['pages', id, doc.data?.current_version?.id],
    queryFn: () => api.get<PageText[]>(`/documents/${id}/pages?from=1&to=100`),
    enabled: doc.data?.status === 'ready',
  })
  const chunks = useQuery({
    queryKey: ['chunks', id, page, doc.data?.current_version?.id],
    queryFn: () => api.get<Page<Chunk>>(`/documents/${id}/chunks?limit=200${isPdf ? `&page=${page}` : ''}`),
    enabled: doc.data?.status === 'ready',
  })
  const highlight = chunkId ? chunks.data?.items.find((c) => c.id === chunkId)?.content : null
  const reprocess = useMutation({
    mutationFn: () => api.post<Job>(`/documents/${id}/reprocess`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['document', id] }),
  })
  const remove = useMutation({
    mutationFn: () => api.delete(`/documents/${id}`),
    onSuccess: () => navigate('/documents'),
  })

  function goPage(p: number) {
    const next = new URLSearchParams(params)
    next.set('page', String(p))
    next.delete('chunk')
    setParams(next, { replace: true })
  }

  if (doc.isError) return <ErrorLine error={doc.error} />
  const d = doc.data
  const v = d?.current_version
  const flagged = chunks.data?.items.filter((c) => c.metadata.injection_signals?.length) ?? []

  return (
    <>
      <Link to="/documents" className="mb-3 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> {t('Documents')}
      </Link>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-semibold tracking-[-0.01em]">{d?.title ?? t('Loading…')}</h1>
          {d && (
            <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
              <span>{d.company?.name ?? t('Company not detected')}</span>·<span>{t(DOC_TYPE_LABEL[d.document_type])}</span>·
              <span className="num">{period(d.fiscal_year, d.fiscal_period)}</span>
              <StatusPill status={d.status} />
              {v?.extracted_metadata.embedding_is_mock && <MockBadge />}
            </p>
          )}
        </div>
        <div className="flex gap-2">
          {can(role, 'analyst') && (
            <Button variant="secondary" className="h-9" disabled={reprocess.isPending} onClick={() => reprocess.mutate()}>
              {t('Reprocess')}
            </Button>
          )}
          {d?.status === 'ready' && (
            <Button className="h-9" onClick={() => navigate(`/research?doc=${id}`)}>
              {t('Ask about this report')}
            </Button>
          )}
        </div>
      </div>

      {d?.status === 'failed' && (
        <div className="mb-3 rounded-lg border bg-[var(--pill-negative-bg)] px-5 py-3 text-sm text-[var(--pill-negative-ink)]" role="alert">
          {t('Processing failed')} ({v?.error_code}): {v?.error_message}
        </div>
      )}

      <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1fr)_384px]">
        <Panel title={isPdf ? t('Original document') : t('Extracted text')} aside={chunkId && highlight ? t('Cited excerpt highlighted') : undefined}>
          {!d ? (
            <Rows n={10} />
          ) : isPdf ? (
            file.data ? (
              <Suspense fallback={<Rows n={10} />}>
                <PdfViewer file={file.data} page={page} onPageChange={goPage} highlight={highlight} />
              </Suspense>
            ) : (
              <Rows n={10} />
            )
          ) : (
            <div className="max-h-[75vh] space-y-3 overflow-auto text-sm leading-6 whitespace-pre-wrap">
              {chunks.data?.items.map((c) => (
                <p key={c.id} className={cn('rounded px-2 py-1', c.id === chunkId && 'bg-[var(--highlight)]')}>{c.content}</p>
              ))}
            </div>
          )}
        </Panel>

        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-3">
          <Panel title={t('Details')}>
            {v ? (
              <dl className="text-sm">
                <Meta label="File">{v.original_filename}</Meta>
                <Meta label="Size">{bytes(v.size_bytes)}</Meta>
                <Meta label="Pages">{v.page_count ?? t('n/a (no fixed pages)')}</Meta>
                <Meta label="Version">{v.version_number}</Meta>
                <Meta label="Search chunks">{v.extracted_metadata.chunks ?? '—'}</Meta>
                <Meta label="Section chunks">{v.extracted_metadata.parents ?? '—'}</Meta>
                <Meta label="Currency">{d?.currency ?? '—'}</Meta>
                <Meta label="Embedding model">{v.extracted_metadata.embedding_model ?? '—'}</Meta>
                {!!v.extracted_metadata.ocr_pages?.length && <Meta label="OCR pages">{v.extracted_metadata.ocr_pages.join(', ')}</Meta>}
              </dl>
            ) : (
              <Rows />
            )}
            {!!v?.extracted_metadata.warnings?.length && (
              <ul className="mt-3 space-y-1 text-xs text-[var(--pill-warning-ink)]">
                {v.extracted_metadata.warnings.map((w) => <li key={w}>{w}</li>)}
              </ul>
            )}
          </Panel>

          <section className="rounded-lg border bg-card">
            <div role="tablist" aria-label={t('Extracted content')} className="flex gap-5 border-b px-5">
              {(['metrics', 'text', 'chunks'] as const).map((k) => (
                <button
                  key={k}
                  role="tab"
                  aria-selected={tab === k}
                  type="button"
                  onClick={() => setTab(k)}
                  className={cn('-mb-px h-11 border-b-2 border-transparent text-sm text-muted-foreground hover:text-foreground', tab === k && 'border-foreground text-foreground')}
                >
                  {k === 'metrics' ? t('Figures') : k === 'text' ? t('Page text') : `${t('Chunks on page')} ${isPdf ? page : ''}`}
                </button>
              ))}
            </div>
            <div className="max-h-[60vh] overflow-auto p-5">
              {tab === 'metrics' && <Metrics documentId={id} onOpenPage={goPage} />}
              {tab === 'text' &&
                (pages.data?.length ? (
                  <pre className="text-[13px] leading-5 whitespace-pre-wrap font-sans">
                    {pages.data.find((p) => p.page_number === page)?.text ?? pages.data[0].text}
                  </pre>
                ) : (
                  <Empty>{t('Text is available once indexing finishes.')}</Empty>
                ))}
              {tab === 'chunks' && (
                <ul className="space-y-3">
                  {chunks.data?.items.map((c) => (
                    <li key={c.id} className={cn('rounded-md border p-3 text-[13px] leading-5', c.id === chunkId && 'border-data')}>
                      <div className="mb-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                        <span>{c.section_title ?? t('No section')}</span>·<span className="num">{c.token_count} {t('tokens')}</span>
                        {c.chunk_type === 'table' && <Pill>{t('Table')}</Pill>}
                        {!!c.metadata.injection_signals?.length && <Pill tone="warning" title={c.metadata.injection_signals.join(', ')}>{t('Instruction-like text')}</Pill>}
                      </div>
                      <p className="line-clamp-6 whitespace-pre-wrap">{c.content}</p>
                    </li>
                  ))}
                  {!chunks.data?.items.length && <Empty>{t('No chunks on this page.')}</Empty>}
                </ul>
              )}
              {flagged.length > 0 && tab !== 'chunks' && (
                <p className="mt-4 text-xs text-[var(--pill-warning-ink)]">
                  {pick(
                    `${flagged.length} chunk${flagged.length > 1 ? 's' : ''} on this page contain instruction-like text. It is treated as data, never as instructions.`,
                    `${flagged.length} trecho${flagged.length > 1 ? 's' : ''} desta página ${flagged.length > 1 ? 'contêm' : 'contém'} texto que parece instrução. Ele é tratado como dado, nunca como instrução.`,
                    `${flagged.length} fragmento${flagged.length > 1 ? 's' : ''} de esta página ${flagged.length > 1 ? 'contienen' : 'contiene'} texto que parece una instrucción. Se trata como dato, nunca como instrucción.`,
                  )}
                </p>
              )}
            </div>
          </section>

          {can(role, 'admin') && (
            <button
              type="button"
              className="justify-self-start text-sm text-muted-foreground hover:text-negative"
              onClick={() => {
                if (window.confirm(t('Delete this document? It disappears from search immediately.'))) remove.mutate()
              }}
            >
              {t('Delete document')}
            </button>
          )}
        </div>
      </div>
    </>
  )
}
