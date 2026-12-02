import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { Button } from '@/components/ui/button'

export function LinkButton({
  to,
  children,
  variant = 'default',
  className = 'h-9',
}: {
  to: string
  children: ReactNode
  variant?: 'default' | 'secondary' | 'outline' | 'ghost'
  className?: string
}) {
  return (
    <Button variant={variant} className={className} nativeButton={false} render={<Link to={to} />}>
      {children}
    </Button>
  )
}
