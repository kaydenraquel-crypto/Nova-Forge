export interface User {
  id: string
  email: string
  name: string
  role: string
  permissions: string[]
}

export interface LoginCredentials {
  email: string
  password: string
}

export interface AuthResponse {
  access_token: string
  refresh_token: string
  user: User
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8100"

class AuthService {
  private baseUrl = `${API_BASE}/api/auth`

  async login(credentials: LoginCredentials): Promise<AuthResponse> {
    const response = await fetch(`${this.baseUrl}/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(credentials),
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ message: "Login failed" }))
      throw new Error(error.message || "Login failed")
    }

    const data = await response.json()

    // Store tokens
    localStorage.setItem("nova_forge_token", data.access_token)
    localStorage.setItem("nova_forge_refresh_token", data.refresh_token)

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

      const data = await response.json()
      localStorage.setItem("nova_forge_token", data.access_token)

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
              return retryResponse.json()
            }
          }
        }
        throw new Error("Failed to get user info")
      }

      return response.json()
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
    }
  }

  // Helper method to get authenticated headers for API calls
  getAuthHeaders(): Record<string, string> {
    const token = this.getToken()
    return token ? { "Authorization": `Bearer ${token}` } : {}
  }
}

export const authService = new AuthService()
export default authService