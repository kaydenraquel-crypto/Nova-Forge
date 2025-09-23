"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { authService, type User } from "@/lib/auth"
import { LoadingSpinner } from "@/components/ui/loading-spinner"

interface AuthGuardProps {
  children: React.ReactNode
  fallback?: React.ReactNode
  requirePermission?: string
}

export function AuthGuard({ children, fallback, requirePermission }: AuthGuardProps) {
  const [isAuthenticated, setIsAuthenticated] = useState<boolean | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const router = useRouter()

  useEffect(() => {
    const checkAuth = async () => {
      setIsLoading(true)

      try {
        // Check if user is authenticated
        if (!authService.isAuthenticated()) {
          setIsAuthenticated(false)
          router.push("/auth/login")
          return
        }

        // Get current user info from backend
        const currentUser = await authService.getCurrentUser()

        if (!currentUser) {
          setIsAuthenticated(false)
          router.push("/auth/login")
          return
        }

        // Check permission if required
        if (requirePermission && !currentUser.permissions.includes(requirePermission)) {
          // User doesn't have required permission
          router.push("/dashboard?error=insufficient_permissions")
          return
        }

        setUser(currentUser)
        setIsAuthenticated(true)
      } catch (error) {
        console.error("Authentication check failed:", error)
        authService.clearTokens()
        setIsAuthenticated(false)
        router.push("/auth/login")
      } finally {
        setIsLoading(false)
      }
    }

    checkAuth()
  }, [router, requirePermission])

  if (isLoading || isAuthenticated === null) {
    return (
      fallback || (
        <div className="flex items-center justify-center min-h-screen">
          <div className="text-center space-y-4">
            <LoadingSpinner size="lg" />
            <p className="text-muted-foreground">Verifying authentication...</p>
          </div>
        </div>
      )
    )
  }

  if (!isAuthenticated) {
    return null // Will redirect to login
  }

  return <>{children}</>
}