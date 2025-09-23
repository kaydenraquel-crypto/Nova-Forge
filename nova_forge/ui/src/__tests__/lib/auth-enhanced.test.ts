import { authService } from '@/lib/auth-enhanced'

// Mock fetch globally
const mockFetch = jest.fn()
global.fetch = mockFetch

// Mock localStorage
const mockLocalStorage = {
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
  clear: jest.fn(),
}
Object.defineProperty(window, 'localStorage', {
  value: mockLocalStorage,
})

// Mock location for redirects
const mockLocation = {
  href: '',
}
Object.defineProperty(window, 'location', {
  value: mockLocation,
  writable: true,
})

describe('AuthService', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockLocalStorage.getItem.mockReturnValue(null)
  })

  describe('login', () => {
    it('successfully logs in and stores tokens', async () => {
      const mockResponse = {
        access_token: 'mock-access-token',
        refresh_token: 'mock-refresh-token',
        token_type: 'Bearer',
        expires_in: 3600,
        user: {
          id: '123',
          username: 'testuser',
          email: 'test@example.com',
          full_name: 'Test User',
          role: 'user',
          status: 'active',
          provider: 'local',
          email_verified: true,
          created_at: '2025-01-01T00:00:00Z',
          updated_at: '2025-01-01T00:00:00Z',
          last_login_at: null,
        },
      }

      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
      })

      const credentials = {
        username: 'testuser',
        password: 'password123',
        remember_me: true,
      }

      const result = await authService.login(credentials)

      expect(mockFetch).toHaveBeenCalledWith(
        'http://localhost:8000/auth/login',
        expect.objectContaining({
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            username: 'testuser',
            password: 'password123',
            remember_me: true,
            device_info: expect.any(String),
          }),
        })
      )

      expect(mockLocalStorage.setItem).toHaveBeenCalledWith(
        'nova_forge_token',
        'mock-access-token'
      )
      expect(mockLocalStorage.setItem).toHaveBeenCalledWith(
        'nova_forge_refresh_token',
        'mock-refresh-token'
      )
      expect(mockLocalStorage.setItem).toHaveBeenCalledWith(
        'nova_forge_user',
        JSON.stringify(mockResponse.user)
      )

      expect(result).toEqual(mockResponse)
    })

    it('throws error on failed login', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        json: () => Promise.resolve({ detail: 'Invalid credentials' }),
      })

      const credentials = {
        username: 'testuser',
        password: 'wrongpassword',
      }

      await expect(authService.login(credentials)).rejects.toThrow(
        'Invalid credentials'
      )
    })
  })

  describe('logout', () => {
    it('calls logout endpoint and clears tokens', async () => {
      mockLocalStorage.getItem.mockReturnValue('mock-token')
      mockFetch.mockResolvedValueOnce({
        ok: true,
      })

      await authService.logout()

      expect(mockFetch).toHaveBeenCalledWith(
        'http://localhost:8000/auth/logout',
        expect.objectContaining({
          method: 'POST',
          headers: {
            Authorization: 'Bearer mock-token',
          },
        })
      )

      expect(mockLocalStorage.removeItem).toHaveBeenCalledWith('nova_forge_token')
      expect(mockLocalStorage.removeItem).toHaveBeenCalledWith('nova_forge_refresh_token')
      expect(mockLocalStorage.removeItem).toHaveBeenCalledWith('nova_forge_user')
    })

    it('clears tokens even if API call fails', async () => {
      mockLocalStorage.getItem.mockReturnValue('mock-token')
      mockFetch.mockRejectedValueOnce(new Error('Network error'))

      await authService.logout()

      expect(mockLocalStorage.removeItem).toHaveBeenCalledWith('nova_forge_token')
      expect(mockLocalStorage.removeItem).toHaveBeenCalledWith('nova_forge_refresh_token')
      expect(mockLocalStorage.removeItem).toHaveBeenCalledWith('nova_forge_user')
    })
  })

  describe('refreshToken', () => {
    it('successfully refreshes token', async () => {
      mockLocalStorage.getItem
        .mockReturnValueOnce('mock-refresh-token')
        .mockReturnValueOnce('mock-refresh-token')

      const mockResponse = {
        access_token: 'new-access-token',
        refresh_token: 'new-refresh-token',
        expires_in: 3600,
      }

      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: () => Promise.resolve(mockResponse),
      })

      const result = await authService.refreshToken()

      expect(mockFetch).toHaveBeenCalledWith(
        'http://localhost:8000/auth/refresh',
        expect.objectContaining({
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            refresh_token: 'mock-refresh-token',
          }),
        })
      )

      expect(mockLocalStorage.setItem).toHaveBeenCalledWith(
        'nova_forge_token',
        'new-access-token'
      )
      expect(result).toBe('new-access-token')
    })

    it('returns null when no refresh token available', async () => {
      mockLocalStorage.getItem.mockReturnValue(null)

      const result = await authService.refreshToken()

      expect(result).toBe(null)
      expect(mockFetch).not.toHaveBeenCalled()
    })
  })

  describe('isAuthenticated', () => {
    it('returns true for valid token', () => {
      const futureTime = Math.floor(Date.now() / 1000) + 3600 // 1 hour from now
      const mockToken = btoa(JSON.stringify({ exp: futureTime }))
      const fullToken = `header.${mockToken}.signature`

      mockLocalStorage.getItem.mockReturnValue(fullToken)

      expect(authService.isAuthenticated()).toBe(true)
    })

    it('returns false for expired token', () => {
      const pastTime = Math.floor(Date.now() / 1000) - 3600 // 1 hour ago
      const mockToken = btoa(JSON.stringify({ exp: pastTime }))
      const fullToken = `header.${mockToken}.signature`

      mockLocalStorage.getItem.mockReturnValue(fullToken)

      expect(authService.isAuthenticated()).toBe(false)
    })

    it('returns false when no token available', () => {
      mockLocalStorage.getItem.mockReturnValue(null)

      expect(authService.isAuthenticated()).toBe(false)
    })
  })

  describe('getCachedUser', () => {
    it('returns cached user data', () => {
      const mockUser = {
        id: '123',
        username: 'testuser',
        email: 'test@example.com',
      }

      mockLocalStorage.getItem.mockReturnValue(JSON.stringify(mockUser))

      const result = authService.getCachedUser()

      expect(result).toEqual(mockUser)
    })

    it('returns null for invalid cached data', () => {
      mockLocalStorage.getItem.mockReturnValue('invalid-json')

      const result = authService.getCachedUser()

      expect(result).toBe(null)
    })
  })
})