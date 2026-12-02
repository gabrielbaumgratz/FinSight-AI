import { useState, type FormEvent } from 'react'
import { LangToggle } from '@/components/LangToggle'
import { Mark } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'

export function Login() {
  const { login, register } = useAuth()
  const { t } = useI18n()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    setBusy(true)
    setError(null)
    try {
      if (mode === 'login') await login(String(f.get('email')), String(f.get('password')))
      else await register(String(f.get('email')), String(f.get('password')), String(f.get('name')), String(f.get('org')))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('Could not sign in'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-svh lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div className="relative flex flex-col justify-center px-6 py-12 sm:px-16">
        <LangToggle className="absolute top-4 right-4 sm:right-8" />
        <div className="mx-auto w-full max-w-sm">
          <div className="mb-10 flex items-center gap-2">
            <Mark />
            <span className="text-[15px] font-semibold">FinSight</span>
          </div>
          <h1 className="text-2xl font-semibold tracking-[-0.01em]">
            {mode === 'login' ? t('Sign in to your research workspace') : t('Create your workspace')}
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {t('Answers from your own financial reports, each linked to the page it came from.')}
          </p>
          <form onSubmit={submit} className="mt-8 space-y-4">
            {mode === 'register' && (
              <>
                <div className="space-y-2">
                  <Label htmlFor="name">{t('Full name')}</Label>
                  <Input id="name" name="name" required autoComplete="name" />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="org">
                    {t('Organization')} <span className="font-normal text-muted-foreground">{t('(optional)')}</span>
                  </Label>
                  <Input id="org" name="org" placeholder={t('e.g. Equity research team')} aria-describedby="org-help" />
                  <p id="org-help" className="text-xs text-muted-foreground">
                    {t('Optional. Leave it empty and we create a personal workspace for you. You can invite others later.')}
                  </p>
                </div>
              </>
            )}
            <div className="space-y-2">
              <Label htmlFor="email">{t('Email')}</Label>
              <Input id="email" name="email" type="email" required autoComplete="email" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">{t('Password')}</Label>
              <Input
                id="password"
                name="password"
                type="password"
                required
                minLength={mode === 'register' ? 10 : undefined}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                aria-describedby={mode === 'register' ? 'pw-rule' : undefined}
              />
              {mode === 'register' && (
                <p id="pw-rule" className="text-xs text-muted-foreground">
                  {t('At least 10 characters, mixing letters with digits or symbols.')}
                </p>
              )}
            </div>
            {error && (
              <p role="alert" className="text-sm text-negative">
                {error}
              </p>
            )}
            <Button type="submit" className="h-10 w-full" disabled={busy}>
              {busy ? t('Please wait…') : mode === 'login' ? t('Sign in') : t('Create account')}
            </Button>
          </form>
          <button
            type="button"
            className="mt-6 text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
            onClick={() => setMode(mode === 'login' ? 'register' : 'login')}
          >
            {mode === 'login' ? t('New here? Create an account') : t('Already have an account? Sign in')}
          </button>
        </div>
      </div>
      <aside className="hidden bg-frame text-frame-foreground lg:flex lg:flex-col lg:justify-center lg:px-16" aria-label={t('Example of a finished answer')}>
        <div className="max-w-lg">
          <h2 className="text-base font-semibold">{t('Example of a finished answer')}</h2>
          <p className="mt-1 mb-5 text-sm text-frame-muted">
            {t('Every answer shows where it came from. The yellow S1 tag is a citation: it opens the exact page and excerpt of your document.')}
          </p>
          <figure className="rounded-xl bg-background p-6 text-foreground shadow-lg">
            <p className="text-sm text-muted-foreground">Why did revenue decline in 2024?</p>
            <p className="mt-3 leading-6">
              Revenue fell 8.0% to USD 1,141.3 million, mainly because the Harbor Retail Group contract was not renewed in
              March 2024{' '}
              <span className="rounded bg-cite px-1 text-xs font-medium text-cite-foreground">S1</span>
            </p>
            <figcaption className="mt-5 border-t pt-4 text-sm">
              <div className="flex justify-between text-muted-foreground">
                <span>S1 · Northwind Annual Report 2024</span>
                <span className="num">p. 1</span>
              </div>
              <p className="mt-2 rounded bg-muted px-3 py-2 text-[13px] leading-5">
                “The revenue decline was primarily caused by the non-renewal of the Harbor Retail Group contract in March
                2024…”
              </p>
            </figcaption>
          </figure>
          <p className="mt-4 text-xs text-frame-muted">
            {t('Example from the synthetic evaluation corpus (fictional company).')}
          </p>
        </div>
      </aside>
    </div>
  )
}
