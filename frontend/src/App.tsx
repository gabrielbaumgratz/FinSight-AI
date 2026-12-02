import { createBrowserRouter, RouterProvider } from 'react-router'
import { AppShell } from '@/components/AppShell'
import { Rows } from '@/components/common'
import { useAuth } from '@/lib/auth'
import { Compare } from '@/pages/Compare'
import { Dashboard } from '@/pages/Dashboard'
import { DocumentDetail } from '@/pages/DocumentDetail'
import { Documents } from '@/pages/Documents'
import { Evaluation } from '@/pages/Evaluation'
import { Login } from '@/pages/Login'
import { Research } from '@/pages/Research'
import { Settings } from '@/pages/Settings'

const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { path: '/', element: <Dashboard /> },
      { path: '/documents', element: <Documents /> },
      { path: '/documents/:id', element: <DocumentDetail /> },
      { path: '/research', element: <Research /> },
      { path: '/research/:id', element: <Research /> },
      { path: '/compare', element: <Compare /> },
      { path: '/evaluation', element: <Evaluation /> },
      { path: '/settings', element: <Settings /> },
      { path: '*', element: <p className="text-muted-foreground">Page not found.</p> },
    ],
  },
])

export function App() {
  const { me, loading } = useAuth()
  if (loading)
    return (
      <div className="mx-auto max-w-md p-10">
        <Rows n={3} />
      </div>
    )
  if (!me) return <Login />
  return <RouterProvider router={router} />
}
