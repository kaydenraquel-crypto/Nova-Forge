import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { LoginFormEnhanced } from '@/components/Auth/LoginFormEnhanced'
import '@testing-library/jest-dom'

// Mock Next.js router
const mockPush = jest.fn()
jest.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
  }),
}))

// Mock auth service
jest.mock('@/lib/auth-enhanced', () => ({
  authService: {
    login: jest.fn(),
  },
}))

describe('LoginFormEnhanced', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('renders login form with all required fields', () => {
    render(<LoginFormEnhanced />)

    expect(screen.getByText('Sign in to Nova Forge')).toBeInTheDocument()
    expect(screen.getByLabelText(/username or email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
    expect(screen.getByText(/remember me/i)).toBeInTheDocument()
  })

  it('shows validation error when fields are empty', async () => {
    const user = userEvent.setup()
    render(<LoginFormEnhanced />)

    const submitButton = screen.getByRole('button', { name: /sign in/i })
    await user.click(submitButton)

    expect(screen.getByText('Please fill in all fields')).toBeInTheDocument()
  })

  it('calls onSubmit with correct data when form is valid', async () => {
    const user = userEvent.setup()
    const mockOnSubmit = jest.fn().mockResolvedValue(undefined)

    render(<LoginFormEnhanced onSubmit={mockOnSubmit} />)

    const usernameInput = screen.getByLabelText(/username or email/i)
    const passwordInput = screen.getByLabelText(/password/i)
    const rememberCheckbox = screen.getByRole('checkbox', { name: /remember me/i })
    const submitButton = screen.getByRole('button', { name: /sign in/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'password123')
    await user.click(rememberCheckbox)
    await user.click(submitButton)

    await waitFor(() => {
      expect(mockOnSubmit).toHaveBeenCalledWith({
        username: 'testuser',
        password: 'password123',
        remember_me: true,
      })
    })
  })

  it('toggles password visibility when eye icon is clicked', async () => {
    const user = userEvent.setup()
    render(<LoginFormEnhanced />)

    const passwordInput = screen.getByLabelText(/password/i)
    const toggleButton = screen.getByRole('button', { name: /show password/i })

    expect(passwordInput).toHaveAttribute('type', 'password')

    await user.click(toggleButton)
    expect(passwordInput).toHaveAttribute('type', 'text')

    await user.click(toggleButton)
    expect(passwordInput).toHaveAttribute('type', 'password')
  })

  it('displays error message when login fails', async () => {
    const user = userEvent.setup()
    const mockOnSubmit = jest.fn().mockRejectedValue(new Error('Invalid credentials'))

    render(<LoginFormEnhanced onSubmit={mockOnSubmit} />)

    const usernameInput = screen.getByLabelText(/username or email/i)
    const passwordInput = screen.getByLabelText(/password/i)
    const submitButton = screen.getByRole('button', { name: /sign in/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'wrongpassword')
    await user.click(submitButton)

    await waitFor(() => {
      expect(screen.getByText('Invalid credentials')).toBeInTheDocument()
    })
  })

  it('disables form when loading', () => {
    render(<LoginFormEnhanced loading={true} />)

    const usernameInput = screen.getByLabelText(/username or email/i)
    const passwordInput = screen.getByLabelText(/password/i)
    const submitButton = screen.getByRole('button', { name: /sign in/i })

    expect(usernameInput).toBeDisabled()
    expect(passwordInput).toBeDisabled()
    expect(submitButton).toBeDisabled()
  })

  it('shows loading spinner when submitting', async () => {
    const user = userEvent.setup()
    const mockOnSubmit = jest.fn().mockImplementation(() => new Promise(() => {})) // Never resolves

    render(<LoginFormEnhanced onSubmit={mockOnSubmit} />)

    const usernameInput = screen.getByLabelText(/username or email/i)
    const passwordInput = screen.getByLabelText(/password/i)
    const submitButton = screen.getByRole('button', { name: /sign in/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'password123')
    await user.click(submitButton)

    expect(screen.getByTestId('loading-spinner')).toBeInTheDocument()
  })
})