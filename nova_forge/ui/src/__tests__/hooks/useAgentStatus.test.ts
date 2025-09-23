import { renderHook, act, waitFor } from '@testing-library/react'
import { useAgentStatus } from '@/hooks/useAgentStatus'

// Mock WebSocket
const mockWebSocket = {
  readyState: WebSocket.OPEN,
  send: jest.fn(),
  close: jest.fn(),
  addEventListener: jest.fn(),
  removeEventListener: jest.fn(),
}

global.WebSocket = jest.fn(() => mockWebSocket) as any

// Mock useWebSocket hook
jest.mock('@/hooks/useWebSocket', () => ({
  useWebSocket: jest.fn(() => ({
    sendMessage: jest.fn(),
    lastMessage: null,
    readyState: WebSocket.OPEN,
    reconnect: jest.fn(),
    disconnect: jest.fn(),
  })),
}))

const mockAgentData = [
  {
    id: 'agent-1',
    name: 'Test Agent 1',
    type: 'analyzer',
    status: 'online' as const,
    lastSeen: '2025-01-01T00:00:00Z',
    currentTask: 'Processing data',
    capabilities: ['analysis', 'reporting'],
    performance: {
      tasksCompleted: 100,
      averageResponseTime: 250,
      successRate: 95.5,
    },
    health: {
      cpu: 45.2,
      memory: 68.7,
      uptime: 86400,
    },
  },
  {
    id: 'agent-2',
    name: 'Test Agent 2',
    type: 'executor',
    status: 'busy' as const,
    lastSeen: '2025-01-01T00:05:00Z',
    currentTask: 'Running workflow',
    capabilities: ['execution', 'monitoring'],
    performance: {
      tasksCompleted: 85,
      averageResponseTime: 180,
      successRate: 98.2,
    },
    health: {
      cpu: 72.1,
      memory: 81.3,
      uptime: 3600,
    },
  },
]

describe('useAgentStatus', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('initializes with empty agents array', () => {
    const { result } = renderHook(() => useAgentStatus())

    expect(result.current.agents).toEqual([])
    expect(result.current.loading).toBe(true)
    expect(result.current.error).toBe(null)
  })

  it('calculates agent statistics correctly', () => {
    const { result } = renderHook(() => useAgentStatus())

    // Simulate receiving agent data
    act(() => {
      // This would normally come from WebSocket
      result.current.agents = mockAgentData
    })

    const stats = result.current.getAgentStats()

    expect(stats.total).toBe(2)
    expect(stats.online).toBe(1)
    expect(stats.busy).toBe(1)
    expect(stats.offline).toBe(0)
    expect(stats.error).toBe(0)
    expect(stats.healthyPercentage).toBe(100)
  })

  it('filters agents by status correctly', () => {
    const { result } = renderHook(() => useAgentStatus())

    act(() => {
      result.current.agents = mockAgentData
    })

    const onlineAgents = result.current.getAgentsByStatus('online')
    const busyAgents = result.current.getAgentsByStatus('busy')

    expect(onlineAgents).toHaveLength(1)
    expect(onlineAgents[0].id).toBe('agent-1')
    expect(busyAgents).toHaveLength(1)
    expect(busyAgents[0].id).toBe('agent-2')
  })

  it('handles WebSocket connection status', () => {
    const { result } = renderHook(() => useAgentStatus())

    expect(result.current.isConnected).toBe(true)
  })

  it('refreshes agents when refresh function is called', async () => {
    const mockSendMessage = jest.fn()
    const mockFetchAgents = jest.fn()

    jest.doMock('@/hooks/useWebSocket', () => ({
      useWebSocket: () => ({
        sendMessage: mockSendMessage,
        readyState: WebSocket.OPEN,
        reconnect: jest.fn(),
        disconnect: jest.fn(),
      }),
    }))

    const { result } = renderHook(() => useAgentStatus())

    act(() => {
      result.current.refreshAgents()
    })

    expect(mockSendMessage).toHaveBeenCalledWith({ type: 'get_agents' })
  })

  it('handles connection errors gracefully', () => {
    jest.doMock('@/hooks/useWebSocket', () => ({
      useWebSocket: () => ({
        sendMessage: jest.fn(),
        readyState: WebSocket.CLOSED,
        reconnect: jest.fn(),
        disconnect: jest.fn(),
      }),
    }))

    const { result } = renderHook(() => useAgentStatus())

    expect(result.current.isConnected).toBe(false)
  })
})