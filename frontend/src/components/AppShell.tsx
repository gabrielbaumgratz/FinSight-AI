import { useEffect, useMemo, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import {
  BarChart3,
  Check,
  ChevronsUpDown,
  FileText,
  FlaskConical,
  Globe,
  HelpCircle,
  LayoutGrid,
  LogOut,
  Menu as MenuIcon,
  MessagesSquare,
  Monitor,
  Moon,
  Plus,
  Settings,
  Sun,
  X,
} from 'lucide-react'
import { Menu, MenuItem, MenuLabel, MenuSeparator } from '@/components/Menu'
import { NewOrgDialog } from '@/components/NewOrgDialog'
import { Tour } from '@/components/Tour'
import { Mark } from '@/components/common'
import { useAuth } from '@/lib/auth'
import { LANGS, useI18n } from '@/lib/i18n'
import { tourDone } from '@/lib/tour-content'
import { TourContext } from '@/lib/tour-context'
import { useTheme, type Theme } from '@/lib/theme'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutGrid, end: true, tour: 'nav-overview' },
  { to: '/documents', label: 'Documents', icon: FileText, tour: 'nav-documents' },
  { to: '/research', label: 'Research', icon: MessagesSquare, tour: 'nav-research' },
  { to: '/compare', label: 'Compare', icon: BarChart3, tour: 'nav-compare' },
  { to: '/evaluation', label: 'Evaluation', icon: FlaskConical, tour: 'nav-evaluation' },
]

const FRAME_BTN =
  'flex size-8 items-center justify-center rounded-lg text-frame-muted transition-colors hover:bg-frame-active hover:text-frame-foreground focus-visible:outline-2 focus-visible:outline-saffron'

function navClass({ isActive }: { isActive: boolean }) {
  return cn(
    'flex h-9 items-center gap-2.5 rounded-lg px-3 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-saffron',
    isActive ? 'bg-frame-active font-medium text-frame-foreground' : 'text-frame-muted hover:bg-frame-active hover:text-frame-foreground',
  )
}

function OrgSwitcher({ onNew }: { onNew: () => void }) {
  const { me, orgId, setOrg, role } = useAuth()
  const { t } = useI18n()
  const orgs = me?.memberships ?? []
  const current = orgs.find((m) => m.organization.id === orgId)?.organization
  return (
    <Menu
      label={t('Organization')}
      tour="org-switcher"
      width="w-[216px]"
      buttonClassName="flex h-12 w-full items-center gap-2.5 rounded-xl bg-frame-active px-2.5 text-left transition-colors hover:bg-white/15 focus-visible:outline-2 focus-visible:outline-saffron"
      button={
        <>
          <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-saffron text-sm font-bold text-frame-ink">
            {(current?.name ?? '?').slice(0, 1).toUpperCase()}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium text-frame-foreground">{current?.name}</span>
            <span className="block truncate text-xs text-frame-muted capitalize">{role}</span>
          </span>
          <ChevronsUpDown className="size-4 shrink-0 text-frame-muted" aria-hidden="true" />
        </>
      }
    >
      {(close) => (
        <>
          <MenuLabel>{t('Organizations')}</MenuLabel>
          {orgs.map((m) => (
            <MenuItem
              key={m.organization.id}
              active={m.organization.id === orgId}
              onClick={() => {
                setOrg(m.organization.id)
                close()
              }}
            >
              <span className="flex size-6 shrink-0 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-foreground">
                {m.organization.name.slice(0, 1).toUpperCase()}
              </span>
              <span className="min-w-0 flex-1 truncate">{m.organization.name}</span>
              {m.organization.id === orgId && <Check className="size-4 text-data" aria-hidden="true" />}
            </MenuItem>
          ))}
          <MenuSeparator />
          <MenuItem
            onClick={() => {
              close()
              onNew()
            }}
          >
            <Plus className="size-4" aria-hidden="true" />
            {t('New organization')}
          </MenuItem>
        </>
      )}
    </Menu>
  )
}

function SidebarBody({ onNavigate, onNewOrg, onTour }: { onNavigate?: () => void; onNewOrg: () => void; onTour: () => void }) {
  const { t } = useI18n()
  return (
    <div className="flex h-full flex-col gap-5 px-3 py-4">
      <div className="flex items-center gap-2.5 px-2">
        <Mark className="size-7" />
        <span className="text-base font-semibold tracking-[-0.01em] text-frame-foreground">FinSight</span>
      </div>
      <OrgSwitcher onNew={onNewOrg} />
      <nav aria-label={t('Main')} className="space-y-1">
        {NAV.map(({ to, label, icon: Icon, end, tour }) => (
          <NavLink key={to} to={to} end={end} onClick={onNavigate} data-tour={tour} className={navClass}>
            {({ isActive }) => (
              <>
                <Icon className="size-4" strokeWidth={1.6} aria-hidden="true" />
                {t(label)}
                {isActive && <span className="ml-auto size-1.5 rounded-full bg-saffron" aria-hidden="true" />}
              </>
            )}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto space-y-1">
        <button type="button" onClick={onTour} className={cn(navClass({ isActive: false }), 'w-full')}>
          <HelpCircle className="size-4" strokeWidth={1.6} aria-hidden="true" />
          {t('Guided tour')}
        </button>
        <NavLink to="/settings" onClick={onNavigate} data-tour="nav-settings" className={navClass}>
          <Settings className="size-4" strokeWidth={1.6} aria-hidden="true" />
          {t('Settings')}
        </NavLink>
      </div>
    </div>
  )
}

function useIsDark(): boolean {
  const { theme } = useTheme()
  const [sys, setSys] = useState(() => window.matchMedia('(prefers-color-scheme: dark)').matches)
  useEffect(() => {
    const m = window.matchMedia('(prefers-color-scheme: dark)')
    const on = () => setSys(m.matches)
    m.addEventListener('change', on)
    return () => m.removeEventListener('change', on)
  }, [])
  return theme === 'dark' || (theme === 'system' && sys)
}

const THEMES: { value: Theme; icon: typeof Sun; label: string }[] = [
  { value: 'light', icon: Sun, label: 'Light' },
  { value: 'dark', icon: Moon, label: 'Dark' },
  { value: 'system', icon: Monitor, label: 'System' },
]

function TopControls({ onTour }: { onTour: () => void }) {
  const { me, role, logout } = useAuth()
  const { t, lang, setLang } = useI18n()
  const { theme, setTheme } = useTheme()
  const dark = useIsDark()
  const navigate = useNavigate()
  const initials = useMemo(
    () => (me?.full_name ?? '?').split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase(),
    [me?.full_name],
  )
  return (
    <div className="flex items-center gap-1" data-tour="topbar-controls">
      <button type="button" className={FRAME_BTN} aria-label={t('Guided tour')} title={t('Guided tour')} onClick={onTour}>
        <HelpCircle className="size-[18px]" strokeWidth={1.6} />
      </button>
      <button
        type="button"
        className={FRAME_BTN}
        aria-label={dark ? t('Switch to light theme') : t('Switch to dark theme')}
        title={dark ? t('Switch to light theme') : t('Switch to dark theme')}
        onClick={() => setTheme(dark ? 'light' : 'dark')}
      >
        {dark ? <Sun className="size-[18px]" strokeWidth={1.6} /> : <Moon className="size-[18px]" strokeWidth={1.6} />}
      </button>
      <Menu
        label={t('Language')}
        align="right"
        width="w-44"
        buttonClassName={cn(FRAME_BTN, 'w-auto gap-1.5 px-2 text-xs font-medium')}
        button={
          <>
            <Globe className="size-[18px]" strokeWidth={1.6} aria-hidden="true" />
            {lang.toUpperCase()}
          </>
        }
      >
        {(close) =>
          LANGS.map((l) => (
            <MenuItem
              key={l.value}
              active={lang === l.value}
              onClick={() => {
                setLang(l.value)
                close()
              }}
            >
              <span className="flex-1">{l.full}</span>
              {lang === l.value && <Check className="size-4 text-data" aria-hidden="true" />}
            </MenuItem>
          ))
        }
      </Menu>
      <Menu
        label={t('Account menu')}
        align="right"
        width="w-64"
        buttonClassName="ml-1 flex size-8 items-center justify-center rounded-full bg-saffron text-xs font-bold text-frame-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-saffron"
        button={initials}
      >
        {(close) => (
          <>
            <div className="px-2.5 py-2">
              <div className="truncate text-sm font-medium">{me?.full_name}</div>
              <div className="truncate text-xs text-muted-foreground">
                {me?.email} · <span className="capitalize">{role}</span>
              </div>
            </div>
            <MenuSeparator />
            <MenuItem
              onClick={() => {
                close()
                navigate('/settings')
              }}
            >
              <Settings className="size-4" aria-hidden="true" />
              {t('Settings')}
            </MenuItem>
            <MenuLabel>{t('Theme')}</MenuLabel>
            {THEMES.map(({ value, icon: Icon, label }) => (
              <MenuItem key={value} active={theme === value} onClick={() => setTheme(value)}>
                <Icon className="size-4" aria-hidden="true" />
                <span className="flex-1">{t(label)}</span>
                {theme === value && <Check className="size-4 text-data" aria-hidden="true" />}
              </MenuItem>
            ))}
            <MenuSeparator />
            <MenuItem
              danger
              onClick={() => {
                close()
                void logout()
              }}
            >
              <LogOut className="size-4" aria-hidden="true" />
              {t('Sign out')}
            </MenuItem>
          </>
        )}
      </Menu>
    </div>
  )
}

export function AppShell() {
  const [drawer, setDrawer] = useState(false)
  const [newOrg, setNewOrg] = useState(false)
  const [tourOpen, setTourOpen] = useState(false)
  const { t } = useI18n()
  const { me, orgId } = useAuth()
  const location = useLocation()
  const research = location.pathname.startsWith('/research')
  const section = [...NAV, { to: '/settings', label: 'Settings' }].find((n) =>
    n.to === '/' ? location.pathname === '/' : location.pathname.startsWith(n.to),
  )
  const orgName = me?.memberships.find((m) => m.organization.id === orgId)?.organization.name

  // Primeira visita: abre o tour na Visão geral.
  useEffect(() => {
    if (location.pathname !== '/' || tourDone()) return
    const id = window.setTimeout(() => setTourOpen(true), 900)
    return () => window.clearTimeout(id)
    // Só na montagem: o tour não deve reabrir ao navegar.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const startTour = () => {
    setDrawer(false)
    setTourOpen(true)
  }

  return (
    <TourContext.Provider value={{ start: startTour }}>
      <div className="flex min-h-svh bg-frame text-frame-foreground lg:h-svh lg:overflow-hidden">
        <aside className="hidden w-[232px] shrink-0 lg:block">
          <SidebarBody onNewOrg={() => setNewOrg(true)} onTour={startTour} />
        </aside>
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-12 shrink-0 items-center justify-between px-3 lg:px-4">
            <div className="flex min-w-0 items-center gap-2">
              <button type="button" className={cn(FRAME_BTN, 'lg:hidden')} aria-label={t('Open menu')} onClick={() => setDrawer(true)}>
                <MenuIcon className="size-5" strokeWidth={1.6} />
              </button>
              <Mark className="size-6 lg:hidden" />
              <div className="flex min-w-0 items-center gap-2 text-sm">
                <span className="hidden max-w-[200px] truncate text-frame-muted lg:inline">{orgName}</span>
                <span className="hidden text-frame-muted lg:inline" aria-hidden="true">/</span>
                <span className="truncate font-medium">{section ? t(section.label) : 'FinSight'}</span>
              </div>
            </div>
            <TopControls onTour={startTour} />
          </header>
          <main
            className={cn(
              'min-h-0 flex-1 rounded-t-2xl bg-background text-foreground lg:mr-2 lg:mb-2 lg:rounded-2xl',
              research ? 'overflow-hidden' : 'overflow-auto',
            )}
          >
            {research ? <Outlet /> : <div className="px-4 py-6 sm:px-8 lg:px-10 lg:py-9"><Outlet /></div>}
          </main>
        </div>
      </div>
      {drawer && (
        <div className="fixed inset-0 z-40 bg-frame text-frame-foreground lg:hidden" role="dialog" aria-modal="true" aria-label={t('Menu')}>
          <button type="button" aria-label={t('Close menu')} onClick={() => setDrawer(false)} className={cn(FRAME_BTN, 'absolute top-3 right-3')}>
            <X className="size-5" />
          </button>
          <SidebarBody onNavigate={() => setDrawer(false)} onNewOrg={() => { setDrawer(false); setNewOrg(true) }} onTour={startTour} />
        </div>
      )}
      {newOrg && <NewOrgDialog onClose={() => setNewOrg(false)} />}
      {tourOpen && <Tour onClose={() => setTourOpen(false)} />}
    </TourContext.Provider>
  )
}
