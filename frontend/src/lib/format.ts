// Formatação de números, períodos e datas. Valores financeiros vêm do backend como string Decimal.

const SCALE_LABEL: Record<string, string> = { units: '', thousands: 'k', millions: 'm', billions: 'bn' }

export const METRIC_LABEL: Record<string, string> = {
  revenue: 'Revenue',
  operating_income: 'Operating income',
  net_income: 'Net income',
  ebitda: 'EBITDA',
  total_assets: 'Total assets',
  total_liabilities: 'Total liabilities',
  total_debt: 'Total debt',
  operating_cash_flow: 'Operating cash flow',
  operating_expenses: 'Operating expenses',
  gross_profit: 'Gross profit',
}

export const DOC_TYPE_LABEL: Record<string, string> = {
  annual_report: 'Annual report',
  quarterly_report: 'Quarterly report',
  financial_statement: 'Financial statement',
  earnings_presentation: 'Earnings presentation',
  management_report: 'Management report',
  research: 'Research',
  disclosure: 'Disclosure',
  other: 'Other',
}

/** Valor em unidades base -> "1,141.3 m" (escala escolhida pela magnitude). */
export function money(value: string | number | null | undefined, currency?: string | null): string {
  if (value === null || value === undefined || value === '') return '—'
  const n = Number(value)
  const abs = Math.abs(n)
  const [div, suffix] =
    abs >= 1e9 ? [1e9, 'bn'] : abs >= 1e6 ? [1e6, 'm'] : abs >= 1e3 ? [1e3, 'k'] : [1, '']
  const digits = div === 1 ? 0 : div === 1e9 ? 2 : 1
  const body = (n / div).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
  return `${currency ? currency + ' ' : ''}${body}${suffix ? ' ' + suffix : ''}`
}

export function signedPct(pct: string | number | null | undefined): string {
  if (pct === null || pct === undefined) return '—'
  const n = Number(pct)
  if (n === 0) return '0.0%'
  return `${n > 0 ? '+' : '−'}${Math.abs(n).toFixed(1)}%`
}

export function scaleLabel(scale: string): string {
  return SCALE_LABEL[scale] ?? scale
}

export function period(year: number | null, p: string | null): string {
  if (!year) return '—'
  return !p || p === 'FY' ? `FY${year}` : `${p} ${year}`
}

export function bytes(n: number): string {
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`
  return `${(n / 1024 / 1024).toFixed(1)} MB`
}

export function relativeTime(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000
  if (diff < 60) return 'just now'
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export function score(v: number | null | undefined, digits = 3): string {
  return v === null || v === undefined ? '—' : v.toFixed(digits)
}
