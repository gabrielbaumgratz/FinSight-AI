import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Check, X } from 'lucide-react'
import { Link } from 'react-router'
import { Empty, ErrorLine, PageHeader, Panel, Rows, StatusPill } from '@/components/common'
import { LinkButton } from '@/components/LinkButton'
import { api } from '@/lib/api'
import { relativeTime } from '@/lib/format'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/lib/i18n'
import { tourDone } from '@/lib/tour-content'
import { useTour } from '@/lib/tour-context'
import type { DashboardSummary } from '@/lib/types'

const ACTION: Record<string, string> = {
  'document.upload': 'Uploaded a document',
  'document.reprocess': 'Reprocessed a document',
  'document.delete': 'Deleted a document',
  'document.update': 'Edited document details',
  'document.download': 'Opened an original file',
  'document.new_version': 'Uploaded a new version',
  'metric.verify': 'Reviewed an extracted figure',
  'settings.ai_update': 'Changed AI settings',
  'member.add': 'Added a member',
  'user.login': 'Signed in',
  'user.register': 'Created the workspace',
  'organization.create': 'Created an organization',
}

function kpiLabel(label: string, pick: (en: string, pt: string, es: string) => string, t: (s: string) => string): string {
  if (label === 'Indexed') return pick('Indexed', 'Indexados', 'Indexados')
  if (label === 'Failed') return pick('Failed', 'Falhas', 'Fallos')
  return t(label)
}

export function Dashboard() {
  const { t, pick } = useI18n()
  const tour = useTour()
  const [dismissed, setDismissed] = useState(() => {
    try {
      return localStorage.getItem('finsight.checklist.dismissed') === '1'
    } catch {
      return false
    }
  })
  const dismiss = () => {
    setDismissed(true)
    try {
      localStorage.setItem('finsight.checklist.dismissed', '1')
    } catch {
      /* vale só para esta visita */
    }
  }
  const q = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => api.get<DashboardSummary>('/dashboard/summary'),
    refetchInterval: (query) => ((query.state.data?.active_jobs ?? 0) > 0 ? 3000 : false),
  })
  const d = q.data
  const by = d?.documents.by_status ?? {}
  const ready = by.ready ?? 0
  const working = (by.processing ?? 0) + (by.queued ?? 0)
  const failed = by.failed ?? 0

  const n = (one: string, many: string) => (failed === 1 ? one : many)
  const finding = !d
    ? undefined
    : d.documents.total === 0
      ? t('No documents yet. Upload an annual or quarterly report to start.')
      : failed > 0
        ? pick(
            `${failed} ${failed === 1 ? 'document' : 'documents'} failed to process and ${failed === 1 ? 'is' : 'are'} not searchable.`,
            `${failed} ${failed === 1 ? 'documento falhou' : 'documentos falharam'} no processamento e ${failed === 1 ? 'não pode' : 'não podem'} ser pesquisado${failed === 1 ? '' : 's'}.`,
            `${failed} ${n('documento falló', 'documentos fallaron')} al procesarse y no ${n('se puede', 'se pueden')} buscar.`,
          )
        : working > 0
          ? pick(
              `${working} ${working === 1 ? 'document is' : 'documents are'} still being indexed; answers will not cite ${working === 1 ? 'it' : 'them'} yet.`,
              `${working} ${working === 1 ? 'documento ainda está' : 'documentos ainda estão'} sendo indexado${working === 1 ? '' : 's'}; as respostas ainda não ${working === 1 ? 'o' : 'os'} citam.`,
              `${working} ${working === 1 ? 'documento sigue' : 'documentos siguen'} en indexación; las respuestas aún no ${working === 1 ? 'lo' : 'los'} citan.`,
            )
          : pick(
              `All ${ready} ${ready === 1 ? 'document is' : 'documents are'} indexed and searchable.`,
              ready === 1 ? 'O documento está indexado e pesquisável.' : `Todos os ${ready} documentos estão indexados e pesquisáveis.`,
              ready === 1 ? 'El documento está indexado y listo para buscar.' : `Los ${ready} documentos están indexados y listos para buscar.`,
            )

  const steps = [
    { done: (d?.documents.total ?? 0) > 0, title: t('Upload a report'), text: t('Any annual or quarterly report works (PDF, Word or text).'), to: '/documents?upload=1', cta: t('Upload report') },
    { done: (d?.recent_conversations.length ?? 0) > 0, title: t('Ask your first question'), text: t('Try: Why did revenue change this year?'), to: '/research', cta: t('Ask a question') },
    { done: tourDone(), title: t('See how it works'), text: t('A one-minute tour of every screen.'), onClick: tour.start, cta: t('Start') },
  ]
  const doneCount = steps.filter((x) => x.done).length
  const showChecklist = !!d && !dismissed && doneCount < steps.length

  return (
    <>
      <PageHeader
        title={t('Overview')}
        line={finding}
        actions={
          <>
            <LinkButton variant="secondary" to="/documents?upload=1">{t('Upload report')}</LinkButton>
            <LinkButton to="/research">{t('Ask a question')}</LinkButton>
          </>
        }
      />
      {q.isError && <ErrorLine error={q.error} />}

      {showChecklist && (
        <section className="mb-3 rounded-xl border bg-card p-5" aria-labelledby="start-title">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 id="start-title" className="text-base font-semibold">{t('Get started in three steps')}</h2>
              <p className="num mt-0.5 text-xs text-muted-foreground">{t('{done} of {total} done', { done: doneCount, total: steps.length })}</p>
            </div>
            <button type="button" onClick={dismiss} aria-label={t('Hide this guide')} title={t('Hide this guide')} className="flex size-8 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground">
              <X className="size-4" />
            </button>
          </div>
          <ol className="mt-4 grid gap-3 md:grid-cols-3">
            {steps.map((s, i) => (
              <li key={s.title} className={`flex flex-col rounded-lg border p-4 ${s.done ? 'bg-muted/50' : 'bg-background'}`}>
                <div className="flex items-center gap-2.5">
                  <span className={`flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${s.done ? 'bg-primary text-primary-foreground' : 'bg-cite text-cite-foreground'}`}>
                    {s.done ? <Check className="size-3.5" aria-hidden="true" /> : i + 1}
                  </span>
                  <span className="text-sm font-medium">{s.title}</span>
                </div>
                <p className="mt-2 flex-1 text-sm text-muted-foreground">{s.text}</p>
                {!s.done && (
                  <div className="mt-3">
                    {s.to ? (
                      <LinkButton variant={i === 0 ? 'default' : 'secondary'} to={s.to} className="h-8">{s.cta}</LinkButton>
                    ) : (
                      <Button variant="secondary" className="h-8" onClick={s.onClick}>{s.cta}</Button>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ol>
        </section>
      )}

      <div className="mb-3 grid grid-cols-2 rounded-lg border bg-card sm:grid-cols-4">
        {[
          ['Documents', d?.documents.total],
          ['Indexed', ready],
          ['Being indexed', working],
          ['Failed', failed],
        ].map(([label, value], i) => (
          <div key={String(label)} className={`px-5 py-4 ${i > 0 ? 'sm:border-l' : ''} ${i % 2 === 1 ? 'border-l sm:border-l' : ''} ${i >= 2 ? 'border-t sm:border-t-0' : ''}`}>
            <div className="text-xs text-muted-foreground">{kpiLabel(String(label), pick, t)}</div>
            <div
              className={`num mt-1 text-[30px] leading-9 font-medium ${label === 'Indexed' && Number(value) > 0 ? 'text-data' : ''} ${label === 'Failed' && Number(value) > 0 ? 'text-negative' : ''} ${Number(value) === 0 ? 'text-muted-foreground' : ''}`}
            >
              {d ? value : '—'}
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-3 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel className="min-w-0" title={t('Recent documents')} aside={<Link className="hover:text-foreground" to="/documents">{t('View all')}</Link>}>
          {q.isLoading ? (
            <Rows />
          ) : !d?.recent_documents.length ? (
            <Empty action={<LinkButton variant="secondary" to="/documents?upload=1">{t('Upload report')}</LinkButton>}>
              {t('Reports you upload appear here with their indexing status.')}
            </Empty>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-muted-foreground">
                  <th className="w-[48%] pb-2 font-normal">{t('Document')}</th>
                  <th className="hidden pb-2 font-normal sm:table-cell">{t('Company')}</th>
                  <th className="pb-2 text-right font-normal">{t('Year')}</th>
                  <th className="pb-2 pl-4 font-normal">{t('Status')}</th>
                </tr>
              </thead>
              <tbody>
                {d.recent_documents.map((doc) => (
                  <tr key={doc.id} className="border-t border-rule">
                    <td className="max-w-0 py-2.5 pr-3">
                      <Link to={`/documents/${doc.id}`} className="block truncate hover:underline">
                        {doc.title}
                      </Link>
                    </td>
                    <td className="hidden py-2.5 pr-3 text-muted-foreground sm:table-cell">{doc.company ?? '—'}</td>
                    <td className="num py-2.5 text-right">{doc.fiscal_year ?? '—'}</td>
                    <td className="py-2.5 pl-4">
                      <StatusPill status={doc.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-3">
          <Panel title={t('Recent research')} aside={<Link className="hover:text-foreground" to="/research">{t('Open workspace')}</Link>}>
            {q.isLoading ? (
              <Rows n={3} />
            ) : !d?.recent_conversations.length ? (
              <Empty>{t('No questions asked yet.')}</Empty>
            ) : (
              <ul>
                {d.recent_conversations.map((c) => (
                  <li key={c.id} className="flex items-baseline justify-between gap-3 border-t border-rule py-2.5 first:border-t-0 first:pt-0">
                    <Link to={`/research/${c.id}`} className="truncate hover:underline">
                      {c.title}
                    </Link>
                    <span className="shrink-0 text-xs text-muted-foreground">{relativeTime(c.updated_at)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
          <Panel title={t('Activity')}>
            {q.isLoading ? (
              <Rows n={3} />
            ) : !d?.recent_activity.length ? (
              <Empty>{t('Nothing has happened in this workspace yet.')}</Empty>
            ) : (
              <ul>
                {d.recent_activity.slice(0, 6).map((a, i) => (
                  <li key={i} className="flex items-baseline justify-between gap-3 border-t border-rule py-2 first:border-t-0 first:pt-0">
                    <span>{t(ACTION[a.action] ?? a.action)}</span>
                    <span className="shrink-0 text-xs text-muted-foreground">{relativeTime(a.created_at)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </>
  )
}
