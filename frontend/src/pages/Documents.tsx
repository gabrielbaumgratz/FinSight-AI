import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { Upload, X } from 'lucide-react'
import { Empty, ErrorLine, PageHeader, Panel, Rows, StatusPill } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api, ApiError } from '@/lib/api'
import { can, useAuth } from '@/lib/auth'
import { DOC_TYPE_LABEL, bytes, period, relativeTime } from '@/lib/format'
import { useI18n } from '@/lib/i18n'
import type { Company, DocumentItem, Job, Page } from '@/lib/types'

const SELECT =
  'h-9 rounded-md border bg-card px-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/60'

function UploadDialog({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient()
  const { t } = useI18n()
  const [file, setFile] = useState<File | null>(null)
  const [error, setError] = useState<string | null>(null)
  const first = useRef<HTMLInputElement>(null)
  useEffect(() => {
    first.current?.focus()
  }, [])

  const upload = useMutation({
    mutationFn: (form: FormData) => api.upload<{ document: DocumentItem; job: Job }>('/documents', form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['documents'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      onClose()
    },
    onError: (e) => {
      if (e instanceof ApiError && e.status === 409) setError(t('This exact file is already in the library.'))
      else setError(e instanceof Error ? e.message : 'Upload failed')
    },
  })

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!file) return setError(t('Choose a PDF, DOCX or TXT file.'))
    const f = new FormData(e.currentTarget)
    const form = new FormData()
    form.append('file', file)
    for (const key of ['title', 'company_name', 'document_type', 'fiscal_year', 'fiscal_period', 'currency']) {
      const v = String(f.get(key) ?? '').trim()
      if (v) form.append(key, v)
    }
    upload.mutate(form)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 p-4 pt-[10vh]" role="dialog" aria-modal="true" aria-labelledby="upload-title">
      <form onSubmit={submit} className="w-full max-w-lg rounded-lg border bg-popover p-6 shadow-lg">
        <div className="mb-5 flex items-center justify-between">
          <h2 id="upload-title" className="text-base font-medium">{t('Upload a financial report')}</h2>
          <button type="button" aria-label="Close" onClick={onClose} className="flex size-8 items-center justify-center rounded-md hover:bg-accent">
            <X className="size-4" />
          </button>
        </div>
        <label
          className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-md border border-dashed px-4 py-8 text-center hover:bg-accent/50"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            setFile(e.dataTransfer.files[0] ?? null)
          }}
        >
          <Upload className="size-5 text-muted-foreground" strokeWidth={1.5} />
          <span className="text-sm">{file ? `${file.name} · ${bytes(file.size)}` : t('Drop a file here or choose one')}</span>
          <span className="text-xs text-muted-foreground" id="file-rule">{t('PDF, DOCX or TXT, up to 50 MB')}</span>
          <input
            ref={first}
            type="file"
            accept=".pdf,.docx,.txt"
            aria-describedby="file-rule"
            className="sr-only"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
        </label>
        <p className="mt-4 text-xs text-muted-foreground">
          {t('Leave fields empty to let FinSight detect them from the document. Values you enter always win.')}
        </p>
        <div className="mt-4 grid grid-cols-2 gap-3">
          <div className="col-span-2 space-y-1.5">
            <Label htmlFor="title">{t('Title')}</Label>
            <Input id="title" name="title" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="company_name">{t('Company')}</Label>
            <Input id="company_name" name="company_name" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="document_type">{t('Type')}</Label>
            <select id="document_type" name="document_type" className={`${SELECT} w-full`} defaultValue="">
              <option value="">{t('Detect')}</option>
              {Object.entries(DOC_TYPE_LABEL).map(([v, l]) => (
                <option key={v} value={v}>{t(l)}</option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="fiscal_year">{t('Fiscal year')}</Label>
            <Input id="fiscal_year" name="fiscal_year" inputMode="numeric" pattern="(19|20)\d{2}" placeholder="2024" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="fiscal_period">{t('Period')}</Label>
            <select id="fiscal_period" name="fiscal_period" className={`${SELECT} w-full`} defaultValue="">
              <option value="">{t('Detect')}</option>
              {['FY', 'Q1', 'Q2', 'Q3', 'Q4', 'H1', 'H2'].map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </div>
        </div>
        {error && <p role="alert" className="mt-4 text-sm text-negative">{error}</p>}
        <div className="mt-6 flex justify-end gap-2">
          <Button type="button" variant="secondary" className="h-9" onClick={onClose}>{t('Cancel')}</Button>
          <Button type="submit" className="h-9" disabled={upload.isPending}>
            {upload.isPending ? t('Uploading…') : t('Upload and index')}
          </Button>
        </div>
      </form>
    </div>
  )
}

export function Documents() {
  const { role } = useAuth()
  const { t } = useI18n()
  const [params, setParams] = useSearchParams()
  const [uploadOpen, setUploadOpen] = useState(params.get('upload') === '1')
  const filters = {
    q: params.get('q') ?? '',
    company_id: params.get('company_id') ?? '',
    document_type: params.get('document_type') ?? '',
    fiscal_year: params.get('fiscal_year') ?? '',
    status: params.get('status') ?? '',
  }
  const qs = new URLSearchParams(Object.entries(filters).filter(([, v]) => v)).toString()
  const docs = useQuery({
    queryKey: ['documents', qs],
    queryFn: () => api.get<Page<DocumentItem>>(`/documents?limit=100&${qs}`),
    refetchInterval: (q) =>
      q.state.data?.items.some((d) => d.status === 'queued' || d.status === 'processing') ? 2500 : false,
  })
  const companies = useQuery({ queryKey: ['companies'], queryFn: () => api.get<Company[]>('/companies') })

  function setFilter(key: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    next.delete('upload')
    setParams(next, { replace: true })
  }

  const items = docs.data?.items ?? []
  const pending = items.filter((d) => d.status === 'queued' || d.status === 'processing').length
  const years = [...new Set(items.map((d) => d.fiscal_year).filter(Boolean))].sort().reverse()

  return (
    <>
      <PageHeader
        title={t('Documents')}
        line={
          docs.data
            ? `${docs.data.total} ${docs.data.total === 1 ? 'report' : 'reports'} in this workspace${pending ? ` · ${pending} being indexed` : ''}`
            : undefined
        }
        actions={
          can(role, 'analyst') && (
            <Button className="h-9" onClick={() => setUploadOpen(true)}>
              <Upload className="size-4" strokeWidth={1.5} /> {t('Upload report')}
            </Button>
          )
        }
      />
      <div className="mb-3 flex flex-wrap gap-2">
        <Input
          aria-label={t('Search documents')}
          placeholder={t('Search title or company')}
          defaultValue={filters.q}
          onChange={(e) => setFilter('q', e.target.value)}
          className="h-9 w-full bg-card sm:w-64"
        />
        <select aria-label="Company" className={SELECT} value={filters.company_id} onChange={(e) => setFilter('company_id', e.target.value)}>
          <option value="">{t('All companies')}</option>
          {companies.data?.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <select aria-label="Document type" className={SELECT} value={filters.document_type} onChange={(e) => setFilter('document_type', e.target.value)}>
          <option value="">{t('All types')}</option>
          {Object.entries(DOC_TYPE_LABEL).map(([v, l]) => (
            <option key={v} value={v}>{t(l)}</option>
          ))}
        </select>
        <select aria-label="Fiscal year" className={SELECT} value={filters.fiscal_year} onChange={(e) => setFilter('fiscal_year', e.target.value)}>
          <option value="">{t('All years')}</option>
          {years.map((y) => (
            <option key={y} value={String(y)}>{y}</option>
          ))}
        </select>
        <select aria-label="Status" className={SELECT} value={filters.status} onChange={(e) => setFilter('status', e.target.value)}>
          <option value="">{t('Any status')}</option>
          <option value="ready">{t('Indexed')}</option>
          <option value="processing">{t('Processing')}</option>
          <option value="queued">{t('Queued')}</option>
          <option value="failed">{t('Failed')}</option>
        </select>
      </div>

      <Panel bodyClassName="overflow-x-auto">
        {docs.isError && <ErrorLine error={docs.error} />}
        {docs.isLoading ? (
          <Rows n={6} />
        ) : items.length === 0 ? (
          <Empty
            action={
              can(role, 'analyst') && !qs ? (
                <Button variant="secondary" className="h-9" onClick={() => setUploadOpen(true)}> {t('Upload report')}</Button>
              ) : undefined
            }
          >
            {qs ? t('No documents match these filters.') : t('No reports yet. Annual reports, quarterly filings and earnings decks all work.')}
          </Empty>
        ) : (
          <table className="w-full min-w-[760px] text-sm">
            <thead>
              <tr className="text-left text-xs text-muted-foreground">
                <th className="w-[30%] pb-2 font-normal">{t('Document')}</th>
                <th className="pb-2 font-normal">{t('Company')}</th>
                <th className="pb-2 font-normal">{t('Type')}</th>
                <th className="pb-2 text-right font-normal">{t('Period')}</th>
                <th className="pb-2 text-right font-normal">{t('Pages')}</th>
                <th className="pb-2 text-right font-normal">{t('Chunks')}</th>
                <th className="pb-2 pl-6 font-normal">{t('Status')}</th>
                <th className="pb-2 text-right font-normal">{t('Added')}</th>
              </tr>
            </thead>
            <tbody>
              {items.map((d) => {
                const v = d.current_version
                return (
                  <tr key={d.id} className="border-t border-rule hover:bg-accent/40">
                    <td className="max-w-0 py-3 pr-4">
                      <Link to={`/documents/${d.id}`} className="block truncate font-medium hover:underline">{d.title}</Link>
                      <span className="block truncate text-xs text-muted-foreground">{v?.original_filename}</span>
                    </td>
                    <td className="py-3 pr-4">{d.company?.name ?? <span className="text-muted-foreground">—</span>}</td>
                    <td className="py-3 pr-4 text-muted-foreground">{t(DOC_TYPE_LABEL[d.document_type])}</td>
                    <td className="num py-3 text-right">{period(d.fiscal_year, d.fiscal_period)}</td>
                    <td className="num py-3 text-right">{v?.page_count ?? '—'}</td>
                    <td className="num py-3 text-right">{v?.extracted_metadata.chunks ?? '—'}</td>
                    <td className="py-3 pl-6">
                      <StatusPill status={d.status} />
                      {d.status === 'failed' && v?.error_message && (
                        <span className="mt-1 block max-w-56 truncate text-xs text-negative" title={v.error_message}>{v.error_message}</span>
                      )}
                    </td>
                    <td className="py-3 text-right text-xs text-muted-foreground">{relativeTime(d.created_at)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </Panel>
      {uploadOpen && (
        <UploadDialog
          onClose={() => {
            setUploadOpen(false)
            setFilter('upload', '')
          }}
        />
      )}
    </>
  )
}
