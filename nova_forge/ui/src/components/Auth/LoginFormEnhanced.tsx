"use client"

import { useState } from "react"
import { Eye, EyeOff, Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Checkbox } from "@/components/ui/checkbox"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { authService, type LoginCredentials } from "@/lib/auth-enhanced"
import { useRouter } from "next/navigation"

interface LoginFormProps {
  onSubmit?: (data: LoginCredentials) => Promise<void>
  loading?: boolean
  redirectTo?: string
}

export function LoginFormEnhanced({ onSubmit, loading = false, redirectTo = "/dashboard" }: LoginFormProps) {
  const router = useRouter()
  const [formData, setFormData] = useState<LoginCredentials>({
    username: "",
    password: "",
    remember_me: false,
  })
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState("")
  const [isLoading, setIsLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError("")
    setIsLoading(true)

    if (!formData.username || !formData.password) {
      setError("Please fill in all fields")
      setIsLoading(false)
      return
    }

    try {
      if (onSubmit) {
        await onSubmit(formData)
      } else {
        // Default login behavior
        const response = await authService.login(formData)
        if (response.access_token) {
          router.push(redirectTo)
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed")
    } finally {
      setIsLoading(false)
    }
  }

  const isSubmitDisabled = loading || isLoading

  return (
    <Card className="w-full max-w-md mx-auto">
      <CardHeader className="space-y-1">
        <CardTitle className="text-2xl text-center">Sign in to Nova Forge</CardTitle>
        <CardDescription className="text-center">
          Enter your credentials to access the AI orchestration platform
        </CardDescription>
      </CardHeader>
      <form onSubmit={handleSubmit}>
        <CardContent className="space-y-4">
          {error && (
            <div className="text-sm text-destructive bg-destructive/10 p-3 rounded-md border border-destructive/20">
              {error}
            </div>
          )}

          <div className="space-y-2">
            <label htmlFor="username" className="text-sm font-medium">
              Username or Email
            </label>
            <Input
              id="username"
              type="text"
              placeholder="Enter your username or email"
              value={formData.username}
              onChange={(e) => setFormData(prev => ({ ...prev, username: e.target.value }))}
              disabled={isSubmitDisabled}
              required
              autoComplete="username"
            />
          </div>

          <div className="space-y-2">
            <label htmlFor="password" className="text-sm font-medium">
              Password
            </label>
            <div className="relative">
              <Input
                id="password"
                type={showPassword ? "text" : "password"}
                placeholder="Enter your password"
                value={formData.password}
                onChange={(e) => setFormData(prev => ({ ...prev, password: e.target.value }))}
                disabled={isSubmitDisabled}
                required
                autoComplete="current-password"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="absolute right-0 top-0 h-full px-3 py-2 hover:bg-transparent"
                onClick={() => setShowPassword(!showPassword)}
                disabled={isSubmitDisabled}
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
                <span className="sr-only">
                  {showPassword ? "Hide password" : "Show password"}
                </span>
              </Button>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <Checkbox
              id="remember"
              checked={formData.remember_me}
              onCheckedChange={(checked) =>
                setFormData(prev => ({ ...prev, remember_me: checked as boolean }))
              }
              disabled={isSubmitDisabled}
            />
            <label
              htmlFor="remember"
              className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
            >
              Remember me for 30 days
            </label>
          </div>
        </CardContent>

        <CardFooter className="flex flex-col space-y-4">
          <Button type="submit" className="w-full" disabled={isSubmitDisabled}>
            {isSubmitDisabled && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            Sign In
          </Button>

          <div className="flex flex-col space-y-2 text-center text-sm text-muted-foreground">
            <a href="/auth/forgot-password" className="text-primary hover:underline">
              Forgot your password?
            </a>
            <div>
              Don&apos;t have an account?{" "}
              <a href="/auth/register" className="text-primary hover:underline">
                Sign up
              </a>
            </div>
          </div>
        </CardFooter>
      </form>
    </Card>
  )
}