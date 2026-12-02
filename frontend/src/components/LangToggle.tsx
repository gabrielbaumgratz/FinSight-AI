import { LANGS, useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** Seletor segmentado EN | PT | ES (login e configurações). */
export function LangToggle({ className }: { className?: string }) {
  const { lang, setLang, t } = useI18n()
  return (
    <div role="radiogroup" aria-label={t('Language')} className={cn('flex rounded-md border bg-card p-0.5', className)}>
      {LANGS.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={lang === o.value}
          aria-label={o.full}
          title={o.full}
          onClick={() => setLang(o.value)}
          className={cn(
            'h-7 min-w-9 rounded px-2 text-xs font-medium text-muted-foreground hover:text-foreground',
            lang === o.value && 'bg-primary text-primary-foreground hover:text-primary-foreground',
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}
