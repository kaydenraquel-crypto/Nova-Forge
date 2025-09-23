"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import { LoginForm } from "@/components/Auth/LoginForm"
import { authService } from "@/lib/auth"

export default function LoginPage() {
  const [loading, setLoading] = useState(false)
  const router = useRouter()

  const handleLogin = async (credentials: { email: string; password: string }) => {
    setLoading(true)
    try {
      await authService.login(credentials)
      router.push("/dashboard")
    } catch (error) {
      throw error // Let LoginForm handle the error display
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-background px-4">
      <div className="w-full max-w-md space-y-8">
        <div className="text-center">
          <div className="mx-auto h-12 w-12 rounded-md bg-primary flex items-center justify-center mb-4">
            <span className="text-xl font-bold text-primary-foreground">N</span>
          </div>
          <h1 className="text-3xl font-bold">Welcome to Nova Forge</h1>
          <p className="text-muted-foreground mt-2">
            AI Orchestration Platform
          </p>
        </div>

        <LoginForm onSubmit={handleLogin} loading={loading} />
      </div>
    </div>
  )
}