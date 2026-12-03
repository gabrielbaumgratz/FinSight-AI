import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Empty, ErrorLine, MockBadge, PageHeader, Panel, Rows } from '@/components/common'
import { api } from '@/lib/api'
import { relativeTime } from '@/lib/format'
import { useI18n } from '@/lib/i18n'
import type { EvaluationRun } from '@/lib/types'

const CONFIG_LABEL: Record<string, string> = {
  vector_only: 'Vector only',
  fts_only: 'Full-text only',
  hybrid_rrf_fusion_order: 'Hybrid, RRF order',
  hybrid_rrf_heuristic: 'Hybrid + heuristic rerank',
  hybrid_rrf_cross_encoder: 'Hybrid + cross-encoder',
  hybrid_weighted_cross_encoder: 'Weighted fusion + cross-encoder',
}
const GROUNDING: Record<string, string> = {
  grounded: 'Grounded',
  partially_grounded: 'Partly verified',
  insufficient_evidence: 'Not in documents',
  failed_validation: 'Unverified',
}
const COLS = ['recall@1', 'recall@3', 'recall@5', 'precision@5', 'mrr', 'ndcg@5', 'latency_ms'] as const
const GEN: [string, string][] = [
  ['faithfulness', 'Faithfulness'],
  ['citation_correctness', 'Citation correctness'],
  ['context_relevance', 'Context relevance'],
  ['answer_relevance', 'Answer relevance'],
  ['unanswerable_abstention_rate', 'Abstains when the answer is absent'],
  ['false_abstention_rate', 'Abstains when the answer exists'],
  ['invalid_citation_total', 'Fabricated citations removed'],
]

export function Evaluation() {
  const { t, pick } = useI18n()
  const runs = useQuery({ queryKey: ['eval-runs'], queryFn: () => api.get<EvaluationRun[]>('/evaluation/runs') })
  const [runId, setRunId] = useState<string | null>(null)
  const id = runId ?? runs.data?.[0]?.id ?? null
  const run = useQuery({ queryKey: ['eval-run', id], queryFn: () => api.get<EvaluationRun>(`/evaluation/runs/${id}`), enabled: !!id })
  const r = run.data
  const retrieval = r ? Object.entries(r.summary_metrics.retrieval) : []
  const best = retrieval.reduce<[string, number] | null>((acc, [name, m]) => (!acc || m.mrr > acc[1] ? [name, m.mrr] : acc), null)
  const chart = retrieval.map(([name, m]) => ({ name: t(CONFIG_LABEL[name] ?? name), mrr: m.mrr, best: best?.[0] === name }))
  const gen = r?.summary_metrics.generation

  return (
    <>
      <PageHeader
        title={t('Evaluation')}
        line={
          r && best
            ? pick(
                `Best ranking: ${t(CONFIG_LABEL[best[0]] ?? best[0])} (MRR ${best[1].toFixed(3)}) on ${r.dataset_name}, embeddings ${r.providers.embedding}.`,
                `Melhor ranking: ${t(CONFIG_LABEL[best[0]] ?? best[0])} (MRR ${best[1].toFixed(3)}) em ${r.dataset_name}, embeddings ${r.providers.embedding}.`,
                `Mejor ranking: ${t(CONFIG_LABEL[best[0]] ?? best[0])} (MRR ${best[1].toFixed(3)}) en ${r.dataset_name}, embeddings ${r.providers.embedding}.`,
              )
            : t('Measured retrieval and answer quality on the curated question set.')
        }
        actions={
          (runs.data?.length ?? 0) > 1 && (
            <select aria-label={t('Evaluation run')} value={id ?? ''} onChange={(e) => setRunId(e.target.value)} className="h-9 rounded-md border bg-card px-2.5 text-sm">
              {runs.data!.map((x) => (
                <option key={x.id} value={x.id}>{relativeTime(x.created_at)} · {x.providers.embedding}</option>
              ))}
            </select>
          )
        }
      />
      {runs.isError && <ErrorLine error={runs.error} />}
      {runs.isLoading ? (
        <Rows n={6} />
      ) : !runs.data?.length ? (
        <Panel>
          <Empty>
            {t('No evaluation has run yet. Run')} <code className="rounded bg-muted px-1">uv run python -m app.evaluation.runner</code> {t('in the backend, or start one from the API.')}
          </Empty>
        </Panel>
      ) : (
        <div className="grid gap-3">
          <div className="grid items-start gap-3 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <Panel title={t('Mean reciprocal rank by configuration')} aside={t('Higher is better')}>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chart} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 8 }}>
                    <CartesianGrid horizontal={false} stroke="var(--border)" />
                    <XAxis type="number" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: 'var(--muted-foreground)' }} />
                    <YAxis type="category" dataKey="name" width={200} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: 'var(--foreground)' }} />
                    <Tooltip cursor={{ fill: 'var(--accent)' }} contentStyle={{ background: 'var(--popover)', border: '1px solid var(--border)', borderRadius: 6, fontSize: 12 }} formatter={(v) => [Number(v).toFixed(3), 'MRR']} />
                    <Bar dataKey="mrr" barSize={14} radius={[0, 3, 3, 0]}>
                      {chart.map((d) => <Cell key={d.name} fill={d.best ? 'var(--data)' : 'var(--chart-2)'} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
            <Panel title={t('Answer quality')} aside={r?.providers.llm ?? t('not run')}>
              {r?.summary_metrics.generation_is_mock && (
                <p className="mb-3 flex items-center gap-2 text-xs text-muted-foreground">
                  <MockBadge /> {t('Answers came from the extractive mock, so these numbers measure the pipeline, not a language model.')}
                </p>
              )}
              {gen ? (
                <dl className="text-sm">
                  {GEN.map(([k, label]) => (
                    <div key={k} className="flex justify-between gap-4 border-t border-rule py-2 first:border-t-0">
                      <dt className="text-muted-foreground">{t(label)}</dt>
                      <dd className="num">{gen[k] === null || gen[k] === undefined ? '—' : k === 'invalid_citation_total' ? gen[k] : Number(gen[k]).toFixed(3)}</dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <Empty>{t('Generation was not evaluated in this run.')}</Empty>
              )}
            </Panel>
          </div>

          <Panel title={t('Retrieval metrics')} aside={t('Answerable questions only')} bodyClassName="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead>
                <tr className="text-left text-xs text-muted-foreground">
                  <th className="pb-2 font-normal">{t('Configuration')}</th>
                  {COLS.map((c) => (
                    <th key={c} className="pb-2 pl-4 text-right font-normal">{c === 'latency_ms' ? t('Latency ms') : c.replace('recall', 'Recall').replace('precision', 'Precision').replace('mrr', 'MRR').replace('ndcg', 'nDCG')}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="num">
                {retrieval.map(([name, m]) => (
                  <tr key={name} className="border-t border-rule">
                    <td className="py-2.5 font-sans">{t(CONFIG_LABEL[name] ?? name)}</td>
                    {COLS.map((c) => (
                      <td key={c} className={`py-2.5 pl-4 text-right ${best?.[0] === name && c === 'mrr' ? 'font-medium text-data' : ''}`}>
                        {c === 'latency_ms' ? Math.round(m[c]) : m[c]?.toFixed(3)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>

          {!!r?.results?.length && (
            <Panel title={t('Per question')} bodyClassName="overflow-x-auto">
              <table className="w-full min-w-[720px] text-sm">
                <thead>
                  <tr className="text-left text-xs text-muted-foreground">
                    <th className="pb-2 font-normal">{t('Question')}</th>
                    <th className="pb-2 font-normal">{t('Expected')}</th>
                    <th className="pb-2 font-normal">{t('Outcome')}</th>
                    <th className="pb-2 pl-4 text-right font-normal">{t('Citations correct')}</th>
                  </tr>
                </thead>
                <tbody>
                  {r.results.map((q) => {
                    const m = q.metrics as { answerable: boolean; abstained: boolean; citation_correctness: number | null; grounding_status: string }
                    const ok = m.answerable ? !m.abstained : m.abstained
                    return (
                      <tr key={q.question_id} className="border-t border-rule align-top">
                        <td className="max-w-md py-2.5 pr-4">{q.question}</td>
                        <td className="py-2.5 pr-4 text-muted-foreground">{m.answerable ? t('Answer') : t('Abstain')}</td>
                        <td className={`py-2.5 ${ok ? '' : 'text-negative'}`}>{m.abstained ? t('Abstained') : t(GROUNDING[m.grounding_status] ?? m.grounding_status)}</td>
                        <td className="num py-2.5 pl-4 text-right">{m.citation_correctness === null ? '—' : m.citation_correctness.toFixed(2)}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </Panel>
          )}
        </div>
      )}
    </>
  )
}
