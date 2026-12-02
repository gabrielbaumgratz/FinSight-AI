import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/TextLayer.css'
import 'react-pdf/dist/Page/AnnotationLayer.css'
import { ChevronLeft, ChevronRight, Minus, Plus } from 'lucide-react'
import { Rows } from '@/components/common'

pdfjs.GlobalWorkerOptions.workerSrc = new URL('pdfjs-dist/build/pdf.worker.min.mjs', import.meta.url).toString()

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9%.,]+/g, ' ').replace(/\s+/g, ' ').trim()
const escapeHtml = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)

/** Visualizador de PDF com destaque do trecho citado na camada de texto. */
export function PdfViewer({
  file,
  page,
  onPageChange,
  highlight,
}: {
  file: Blob
  page: number
  onPageChange: (p: number) => void
  highlight?: string | null
}) {
  const [numPages, setNumPages] = useState(0)
  const [scale, setScale] = useState(1)
  const [width, setWidth] = useState(700)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([entry]) => setWidth(Math.min(entry.contentRect.width - 2, 900)))
    ro.observe(box.current)
    return () => ro.disconnect()
  }, [])

  const target = useMemo(() => (highlight ? norm(highlight) : ''), [highlight])
  const renderText = useCallback(
    ({ str }: { str: string }) => {
      const n = norm(str)
      if (target && n.length >= 4 && target.includes(n)) return `<mark>${escapeHtml(str)}</mark>`
      return escapeHtml(str)
    },
    [target],
  )

  return (
    <div className="flex flex-col">
      <div className="flex items-center justify-between gap-2 pb-3">
        <div className="flex items-center gap-1">
          <button type="button" aria-label="Previous page" disabled={page <= 1} onClick={() => onPageChange(page - 1)} className="flex size-8 items-center justify-center rounded-md border bg-card disabled:opacity-40">
            <ChevronLeft className="size-4" />
          </button>
          <span className="num min-w-24 text-center text-sm">
            Page {page} of {numPages || '…'}
          </span>
          <button type="button" aria-label="Next page" disabled={!numPages || page >= numPages} onClick={() => onPageChange(page + 1)} className="flex size-8 items-center justify-center rounded-md border bg-card disabled:opacity-40">
            <ChevronRight className="size-4" />
          </button>
        </div>
        <div className="flex items-center gap-1">
          <button type="button" aria-label="Zoom out" onClick={() => setScale((s) => Math.max(0.6, s - 0.15))} className="flex size-8 items-center justify-center rounded-md border bg-card">
            <Minus className="size-4" />
          </button>
          <span className="num w-12 text-center text-sm">{Math.round(scale * 100)}%</span>
          <button type="button" aria-label="Zoom in" onClick={() => setScale((s) => Math.min(2, s + 0.15))} className="flex size-8 items-center justify-center rounded-md border bg-card">
            <Plus className="size-4" />
          </button>
        </div>
      </div>
      <div ref={box} className="overflow-auto rounded-md border bg-muted/50 p-0">
        <Document
          file={file}
          onLoadSuccess={({ numPages: n }) => setNumPages(n)}
          loading={<div className="p-6"><Rows n={8} /></div>}
          error={<p className="p-6 text-sm text-negative">The PDF could not be displayed.</p>}
        >
          <Page pageNumber={Math.min(page, numPages || page)} width={width * scale} customTextRenderer={renderText} />
        </Document>
      </div>
    </div>
  )
}
