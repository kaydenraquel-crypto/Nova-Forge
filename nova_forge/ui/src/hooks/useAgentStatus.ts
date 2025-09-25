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

const rawWsUrl = process.env.NEXT_PUBLIC_WS_URL?.trim()
const WS_URL = rawWsUrl ? rawWsUrl.replace(/\/$/, '') : null

export function useAgentStatus() {
  const [agents, setAgents] = useState<Agent[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [realtimeAvailable, setRealtimeAvailable] = useState<boolean>(Boolean(WS_URL))

  const handleWebSocketMessage = useCallback((message: any) => {
    switch (message.type) {
      case 'agents_list':
        setAgents(message.data)
        setLoading(false)
        break

      case 'agent_status_update':
        const update: AgentStatusUpdate = message.data
        setAgents(prev =>
          prev.map(agent =>
            agent.id === update.agentId
              ? {
                  ...agent,
                  status: update.status,
                  currentTask: update.currentTask,
                  lastSeen: update.timestamp,
                  health: update.health ? { ...agent.health, ...update.health } : agent.health
                }
              : agent
          )
        )
        break

      case 'agent_connected':
        setAgents(prev => {
          const newAgent: Agent = message.data
          const existing = prev.find(a => a.id === newAgent.id)
          if (existing) {
            return prev.map(a => (a.id === newAgent.id ? newAgent : a))
          }
          return [...prev, newAgent]
        })
        break

      case 'agent_disconnected':
        setAgents(prev =>
          prev.map(agent =>
            agent.id === message.data.agentId
              ? { ...agent, status: 'offline', lastSeen: message.data.timestamp }
              : agent
          )
        )
        break

      default:
        console.log('Unknown message type:', message.type)
    }
  }, [])

  const fetchAgents = useCallback(async () => {
    try {
      setLoading(true)
      const response = await fetch('/api/connectors')
      if (!response.ok) throw new Error('Failed to fetch agents')
      const data = await response.json()

      // Transform connector data to Agent interface format
      const transformedAgents: Agent[] = data.map((connector: any) => ({
        id: connector.name,
        name: connector.name.charAt(0).toUpperCase() + connector.name.slice(1) + ' AI',
        type: connector.mode === 'subprocess' ? 'AI CLI Agent' : 'Simulated Agent',
        status: connector.available && connector.healthy ? 'online' : 'offline',
        lastSeen: new Date().toISOString(),
        currentTask: undefined,
        capabilities: connector.capabilities || [],
        performance: {
          tasksCompleted: 0, // Real task count would come from backend metrics
          averageResponseTime: 0,
          successRate: 100
        },
        health: {
          cpu: connector.available && connector.healthy ? 100 : 0,
          memory: connector.available && connector.healthy ? 75 : 0,
          uptime: 0
        }
      }))

      setAgents(transformedAgents)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch agents')
      // Show empty array on error - no fake data
      setAgents([])
    } finally {
      setLoading(false)
    }
  }, [])

  const websocketUrl = WS_URL ? `${WS_URL}/agents` : null

  const { sendMessage, readyState } = useWebSocket(
    websocketUrl,
    WS_URL
      ? {
          onMessage: handleWebSocketMessage,
          onError: () => {
            console.warn('Agent status WebSocket unavailable, using REST fallback')
            setRealtimeAvailable(false)
          },
          onClose: () => setRealtimeAvailable(false)
        }
      : undefined
  )

  useEffect(() => {
    if (!WS_URL) {
      fetchAgents()
      return
    }

    if (readyState === WebSocket.CLOSED && agents.length === 0) {
      fetchAgents()
    }
  }, [readyState, agents.length, fetchAgents])

  useEffect(() => {
    if (readyState === WebSocket.OPEN && WS_URL) {
      setRealtimeAvailable(true)
      setError(null)
      sendMessage({ type: 'get_agents' })
    }
  }, [readyState, sendMessage])

  const getAgentsByStatus = useCallback((status: Agent['status']) => {
    return agents.filter(agent => agent.status === status)
  }, [agents])

  const getAgentStats = useCallback(() => {
    const total = agents.length
    const online = agents.filter(a => a.status === 'online').length
    const busy = agents.filter(a => a.status === 'busy').length
    const offline = agents.filter(a => a.status === 'offline').length
    const errorAgents = agents.filter(a => a.status === 'error').length

    return {
      total,
      online,
      busy,
      offline,
      error: errorAgents,
      healthyPercentage: total > 0 ? ((online + busy) / total) * 100 : 0
    }
  }, [agents])

  const refreshAgents = useCallback(() => {
    if (readyState === WebSocket.OPEN && WS_URL) {
      sendMessage({ type: 'get_agents' })
    } else {
      fetchAgents()
    }
  }, [readyState, sendMessage, fetchAgents])

  const isRealtimeConnected = realtimeAvailable && readyState === WebSocket.OPEN

  return {
    agents,
    loading,
    error,
    getAgentsByStatus,
    getAgentStats,
    refreshAgents,
    isConnected: isRealtimeConnected,
    realtimeAvailable
  }
}
