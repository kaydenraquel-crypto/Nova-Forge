export interface User {
  id: string
  username: string
  email: string
  full_name: string | null
  role: string
  status: string
  provider: string
  email_verified: boolean
  created_at: string
  updated_at: string
  last_login_at: string | null
}

export interface LoginCredentials {
  username: string
  password: string
  remember_me?: boolean
  device_info?: string
}

export interface AuthResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: User
}

export interface RefreshTokenRequest {
  refresh_token: string
}

export interface RefreshTokenResponse {
  access_token: string
  refresh_token: string
  expires_in: number
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"

class AuthService {
  private baseUrl = `${API_BASE}/auth`

  async login(credentials: LoginCredentials): Promise<AuthResponse> {
    const response = await fetch(`${this.baseUrl}/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        username: credentials.username,
        password: credentials.password,
        remember_me: credentials.remember_me || false,
        device_info: credentials.device_info || (typeof navigator !== 'undefined' ? navigator.userAgent : 'Unknown')
      }),
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Login failed" }))
      throw new Error(error.detail || error.message || "Login failed")
    }

    const data = await response.json()

    // Store tokens and user data
    localStorage.setItem("nova_forge_token", data.access_token)
    localStorage.setItem("nova_forge_refresh_token", data.refresh_token)
    localStorage.setItem("nova_forge_user", JSON.stringify(data.user))

    return data
  }

  async logout(): Promise<void> {
    try {
      const token = this.getToken()
      if (token) {
        await fetch(`${this.baseUrl}/logout`, {
          method: "POST",
          headers: {
            "Authorization": `Bearer ${token}`,
          },
        })
      }
    } catch (error) {
      console.error("Logout error:", error)
    } finally {
      this.clearTokens()
    }
  }

  async refreshToken(): Promise<string | null> {
    const refreshToken = localStorage.getItem("nova_forge_refresh_token")
    if (!refreshToken) {
      return null
    }

    try {
      const response = await fetch(`${this.baseUrl}/refresh`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })

      if (!response.ok) {
        throw new Error("Token refresh failed")
      }

      const data: RefreshTokenResponse = await response.json()
      localStorage.setItem("nova_forge_token", data.access_token)
      if (data.refresh_token) {
        localStorage.setItem("nova_forge_refresh_token", data.refresh_token)
      }

      return data.access_token
    } catch (error) {
      console.error("Token refresh error:", error)
      this.clearTokens()
      return null
    }
  }

  async getCurrentUser(): Promise<User | null> {
    const token = this.getToken()
    if (!token) {
      return null
    }

    try {
      const response = await fetch(`${this.baseUrl}/me`, {
        headers: {
          "Authorization": `Bearer ${token}`,
        },
      })

      if (!response.ok) {
        if (response.status === 401) {
          // Try to refresh token
          const newToken = await this.refreshToken()
          if (newToken) {
            // Retry with new token
            const retryResponse = await fetch(`${this.baseUrl}/me`, {
              headers: {
                "Authorization": `Bearer ${newToken}`,
              },
            })
            if (retryResponse.ok) {
              const userData = await retryResponse.json()
              localStorage.setItem("nova_forge_user", JSON.stringify(userData))
              return userData
            }
          }
        }
        throw new Error("Failed to get user info")
      }

      const userData = await response.json()
      localStorage.setItem("nova_forge_user", JSON.stringify(userData))
      return userData
    } catch (error) {
      console.error("Get user error:", error)
      return null
    }
  }

  getToken(): string | null {
    if (typeof window === "undefined") return null
    return localStorage.getItem("nova_forge_token")
  }

  isAuthenticated(): boolean {
    const token = this.getToken()
    if (!token) return false

    try {
      const payload = JSON.parse(atob(token.split('.')[1]))
      return payload.exp * 1000 > Date.now()
    } catch {
      return false
    }
  }

  clearTokens(): void {
    if (typeof window !== "undefined") {
      localStorage.removeItem("nova_forge_token")
      localStorage.removeItem("nova_forge_refresh_token")
      localStorage.removeItem("nova_forge_user")
    }
  }

  getCachedUser(): User | null {
    if (typeof window === "undefined") return null
    const userStr = localStorage.getItem("nova_forge_user")
    if (!userStr) return null
    try {
      return JSON.parse(userStr)
    } catch {
      return null
    }
  }

  // Helper method to get authenticated headers for API calls
  getAuthHeaders(): Record<string, string> {
    const token = this.getToken()
    return token ? { "Authorization": `Bearer ${token}` } : {}
  }

  // Helper method for authenticated API calls
  async apiCall(endpoint: string, options: RequestInit = {}): Promise<Response> {
    const token = this.getToken()
    const headers = {
      "Content-Type": "application/json",
      ...options.headers,
      ...(token ? { "Authorization": `Bearer ${token}` } : {}),
    }

    const response = await fetch(`${API_BASE}${endpoint}`, {
      ...options,
      headers,
    })

    // Handle token refresh on 401
    if (response.status === 401 && token) {
      const newToken = await this.refreshToken()
      if (newToken) {
        // Retry with new token
        return fetch(`${API_BASE}${endpoint}`, {
          ...options,
          headers: {
            ...headers,
            "Authorization": `Bearer ${newToken}`,
          },
        })
      } else {
        // Refresh failed, redirect to login
        this.clearTokens()
        if (typeof window !== "undefined") {
          window.location.href = "/auth/login"
        }
      }
    }

    return response
  }
}

export const authService = new AuthService()
export default authService