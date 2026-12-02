import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { useI18n } from '@/lib/i18n'
import { markTourDone, tourSteps } from '@/lib/tour-content'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

interface Rect {
  top: number
  left: number
  width: number
  height: number
}

const CARD_W = 372
const PAD = 8

function findTarget(name?: string): HTMLElement | null {
  if (!name) return null
  const els = Array.from(document.querySelectorAll<HTMLElement>(`[data-tour="${name}"]`))
  // Ignora elementos ocultos (ex.: a sidebar no celular).
  return els.find((el) => el.getClientRects().length > 0 && el.getBoundingClientRect().width > 0) ?? null
}

/** Tour guiado: destaca elementos reais da tela, passo a passo, no idioma atual. */
export function Tour({ onClose }: { onClose: () => void }) {
  const { lang, t } = useI18n()
  const navigate = useNavigate()
  const steps = tourSteps(lang)
  const [i, setI] = useState(0)
  const [rect, setRect] = useState<Rect | null>(null)
  const [cardH, setCardH] = useState(260)
  const [, setTick] = useState(0)
  const card = useRef<HTMLDivElement>(null)
  const step = steps[i]
  const last = i === steps.length - 1

  const finish = useCallback(() => {
    markTourDone()
    onClose()
  }, [onClose])

  const measure = useCallback(() => {
    setTick((n) => n + 1) // recalcula a posição do cartão ao redimensionar
    const el = findTarget(step.target)
    if (!el) return setRect(null)
    el.scrollIntoView({ block: 'nearest' })
    const r = el.getBoundingClientRect()
    setRect({ top: r.top - PAD, left: r.left - PAD, width: r.width + PAD * 2, height: r.height + PAD * 2 })
  }, [step.target])

  useLayoutEffect(() => {
    measure()
    window.addEventListener('resize', measure)
    window.addEventListener('scroll', measure, true)
    return () => {
      window.removeEventListener('resize', measure)
      window.removeEventListener('scroll', measure, true)
    }
  }, [measure])

  useLayoutEffect(() => {
    if (card.current) setCardH(card.current.offsetHeight)
  }, [i, lang])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') finish()
      else if (e.key === 'ArrowRight') setI((n) => Math.min(n + 1, steps.length - 1))
      else if (e.key === 'ArrowLeft') setI((n) => Math.max(n - 1, 0))
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [finish, steps.length])

  const vw = document.documentElement.clientWidth
  const vh = document.documentElement.clientHeight
  const cardW = Math.min(CARD_W, vw - 24)
  let style: React.CSSProperties
  if (!rect) {
    style = { top: Math.max(12, (vh - cardH) / 2), left: (vw - cardW) / 2, width: cardW }
  } else {
    const place = step.placement ?? 'bottom'
    let top = rect.top
    let left = rect.left
    if (place === 'right') {
      left = rect.left + rect.width + 16
      top = rect.top + rect.height / 2 - cardH / 2
    } else if (place === 'left') {
      left = rect.left - cardW - 16
      top = rect.top + rect.height / 2 - cardH / 2
    } else if (place === 'top') {
      top = rect.top - cardH - 16
      left = rect.left + rect.width / 2 - cardW / 2
    } else {
      top = rect.top + rect.height + 16
      left = rect.left + rect.width / 2 - cardW / 2
    }
    style = {
      top: Math.min(Math.max(12, top), vh - cardH - 12),
      left: Math.min(Math.max(12, left), vw - cardW - 12),
      width: cardW,
    }
  }

  return (
    <div className="fixed inset-0 z-[80]" role="dialog" aria-modal="true" aria-labelledby="tour-title">
      {rect ? (
        <div
          className="pointer-events-none fixed rounded-xl ring-2 ring-saffron transition-all duration-300 motion-reduce:transition-none"
          style={{ top: rect.top, left: rect.left, width: rect.width, height: rect.height, boxShadow: '0 0 0 9999px rgb(5 16 14 / 0.62)' }}
        />
      ) : (
        <div className="absolute inset-0 bg-[rgb(5_16_14/0.62)]" />
      )}
      {/* Bloqueia cliques no resto da tela durante o tour. */}
      <div className="absolute inset-0" onClick={(e) => e.stopPropagation()} />
      <div
        ref={card}
        style={style}
        className="fixed rounded-xl border bg-popover p-5 text-popover-foreground shadow-2xl transition-all duration-300 motion-reduce:transition-none"
      >
        <div className="mb-3 flex items-center justify-between">
          <div className="flex gap-1.5" aria-hidden="true">
            {steps.map((_, n) => (
              <span key={n} className={cn('h-1.5 rounded-full transition-all', n === i ? 'w-5 bg-saffron' : n < i ? 'w-1.5 bg-primary' : 'w-1.5 bg-border')} />
            ))}
          </div>
          <span className="num text-xs text-muted-foreground">
            {i + 1} / {steps.length}
          </span>
        </div>
        <h2 id="tour-title" className="text-lg font-semibold tracking-[-0.01em]">
          {step.title}
        </h2>
        <p className="mt-2 text-sm leading-6 text-muted-foreground">{step.body}</p>
        {step.points && (
          <ol className="mt-3 space-y-2 text-sm">
            {step.points.map((p, n) => (
              <li key={p} className="flex gap-2.5">
                <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-cite text-xs font-semibold text-cite-foreground">{n + 1}</span>
                <span>{p}</span>
              </li>
            ))}
          </ol>
        )}
        <div className="mt-5 flex items-center justify-between gap-2">
          <button type="button" onClick={finish} className="text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline">
            {t('Skip tour')}
          </button>
          <div className="flex gap-2">
            {i > 0 && (
              <Button variant="secondary" className="h-9" onClick={() => setI(i - 1)}>
                {t('Back')}
              </Button>
            )}
            {last && step.cta ? (
              <Button
                className="h-9"
                autoFocus
                onClick={() => {
                  finish()
                  navigate(step.cta!.to)
                }}
              >
                {step.cta.label}
              </Button>
            ) : (
              <Button className="h-9" autoFocus onClick={() => (last ? finish() : setI(i + 1))}>
                {last ? t('Finish') : t('Next')}
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
