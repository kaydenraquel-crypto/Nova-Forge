"use client"

import { useState, useEffect, useCallback } from 'react'
import { useWebSocket } from './useWebSocket'

export interface Agent {
  id: string
  name: string
  type: string
  status: 'online' | 'offline' | 'busy' | 'error'
  lastSeen: string
  currentTask?: string
  capabilities: string[]
  performance: {
    tasksCompleted: number
    averageResponseTime: number
    successRate: number
  }
  health: {
    cpu: number
    memory: number
    uptime: number
  }
}

export interface AgentStatusUpdate {
  agentId: string
  status: Agent['status']
  currentTask?: string
  health?: Partial<Agent['health']>
  timestamp: string
}

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8100/ws'

export function useAgentStatus() {
  const [agents, setAgents] = useState<Agent[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // WebSocket connection for real-time updates
  const { sendMessage, lastMessage, readyState } = useWebSocket(
    `${WS_URL}/agents`,
    {
      onMessage: (message) => {
        handleWebSocketMessage(message)
      },
      onError: () => {
        setError('WebSocket connection failed')
      },
      onOpen: () => {
        setError(null)
        // Request initial agent status
        sendMessage({ type: 'get_agents' })
      }
    }
  )

  const handleWebSocketMessage = useCallback((message: any) => {
    switch (message.type) {
      case 'agents_list':
        setAgents(message.data)
        setLoading(false)
        break

      case 'agent_status_update':
        const update: AgentStatusUpdate = message.data
        setAgents(prev => prev.map(agent =>
          agent.id === update.agentId
            ? {
                ...agent,
                status: update.status,
                currentTask: update.currentTask,
                lastSeen: update.timestamp,
                health: update.health ? { ...agent.health, ...update.health } : agent.health
              }
            : agent
        ))
        break

      case 'agent_connected':
        const newAgent: Agent = message.data
        setAgents(prev => {
          const existing = prev.find(a => a.id === newAgent.id)
          if (existing) {
            return prev.map(a => a.id === newAgent.id ? newAgent : a)
          }
          return [...prev, newAgent]
        })
        break

      case 'agent_disconnected':
        const disconnectedId = message.data.agentId
        setAgents(prev => prev.map(agent =>
          agent.id === disconnectedId
            ? { ...agent, status: 'offline' as const, lastSeen: message.data.timestamp }
            : agent
        ))
        break

      default:
        console.log('Unknown message type:', message.type)
    }
  }, [])

  // Fetch initial agent data via REST API if WebSocket fails
  const fetchAgents = useCallback(async () => {
    try {
      setLoading(true)
      const response = await fetch('/api/agents')
      if (!response.ok) throw new Error('Failed to fetch agents')
      const data = await response.json()
      setAgents(data)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch agents')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // If WebSocket connection fails, fallback to REST API
    if (readyState === WebSocket.CLOSED && agents.length === 0) {
      fetchAgents()
    }
  }, [readyState, agents.length, fetchAgents])

  const getAgentsByStatus = useCallback((status: Agent['status']) => {
    return agents.filter(agent => agent.status === status)
  }, [agents])

  const getAgentStats = useCallback(() => {
    const total = agents.length
    const online = agents.filter(a => a.status === 'online').length
    const busy = agents.filter(a => a.status === 'busy').length
    const offline = agents.filter(a => a.status === 'offline').length
    const error = agents.filter(a => a.status === 'error').length

    return {
      total,
      online,
      busy,
      offline,
      error,
      healthyPercentage: total > 0 ? ((online + busy) / total) * 100 : 0
    }
  }, [agents])

  const refreshAgents = useCallback(() => {
    if (readyState === WebSocket.OPEN) {
      sendMessage({ type: 'get_agents' })
    } else {
      fetchAgents()
    }
  }, [readyState, sendMessage, fetchAgents])

  return {
    agents,
    loading,
    error,
    getAgentsByStatus,
    getAgentStats,
    refreshAgents,
    isConnected: readyState === WebSocket.OPEN
  }
}