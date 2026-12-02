import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api, refreshAccess, session } from '@/lib/api'
import type { Me, Role } from '@/lib/types'

interface AuthState {
  me: Me | null
  loading: boolean
  orgId: string | null
  role: Role | null
  setOrg: (id: string) => void
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string, fullName: string, orgName: string) => Promise<void>
  logout: () => Promise<void>
  refreshMe: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)
const ORG_KEY = 'finsight.org'

function storedOrg(): string | null {
  try {
    return localStorage.getItem(ORG_KEY)
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)
  const [orgId, setOrgId] = useState<string | null>(storedOrg())

  const applyMe = useCallback((data: Me) => {
    setMe(data)
    const ids = data.memberships.map((m) => m.organization.id)
    const chosen = orgId && ids.includes(orgId) ? orgId : (ids[0] ?? null)
    session.setOrganization(chosen)
    setOrgId(chosen)
  }, [orgId])

  const refreshMe = useCallback(async () => {
    applyMe(await api.get<Me>('/auth/me'))
  }, [applyMe])

  useEffect(() => {
    session.onLost(() => {
      session.setToken(null)
      setMe(null)
    })
    // Sessão anterior: o cookie de refresh (HttpOnly) devolve um access token novo.
    refreshAccess()
      .then(async (ok) => {
        if (ok) applyMe(await api.get<Me>('/auth/me'))
      })
      .finally(() => setLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const setOrg = useCallback(
    (id: string) => {
      session.setOrganization(id)
      setOrgId(id)
      try {
        localStorage.setItem(ORG_KEY, id)
      } catch {
        /* armazenamento indisponível: só a sessão atual lembra */
      }
      qc.clear()
    },
    [qc],
  )

  const login = useCallback(
    async (email: string, password: string) => {
      const t = await api.post<{ access_token: string }>('/auth/login', { email, password })
      session.setToken(t.access_token)
      await refreshMe()
    },
    [refreshMe],
  )

  const register = useCallback(
    async (email: string, password: string, fullName: string, orgName: string) => {
      const t = await api.post<{ access_token: string }>('/auth/register', {
        email,
        password,
        full_name: fullName,
        organization_name: orgName || undefined,
      })
      session.setToken(t.access_token)
      await refreshMe()
    },
    [refreshMe],
  )

  const logout = useCallback(async () => {
    await api.post('/auth/logout').catch(() => undefined)
    session.setToken(null)
    setMe(null)
    qc.clear()
  }, [qc])

  const role = me?.memberships.find((m) => m.organization.id === orgId)?.role ?? null
  const value = useMemo(
    () => ({ me, loading, orgId, role, setOrg, login, register, logout, refreshMe }),
    [me, loading, orgId, role, setOrg, login, register, logout, refreshMe],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth outside AuthProvider')
  return ctx
}

const RANK: Record<Role, number> = { viewer: 0, analyst: 1, admin: 2, owner: 3 }
export function can(role: Role | null, minimum: Role): boolean {
  return role !== null && RANK[role] >= RANK[minimum]
}
