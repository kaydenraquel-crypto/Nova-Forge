"use client"

import { useState, useEffect, useCallback } from 'react'
import { useWebSocket } from './useWebSocket'

export interface SystemMetrics {
  timestamp: string
  system: {
    cpu: number
    memory: number
    disk: number
    network: {
      incoming: number
      outgoing: number
    }
  }
  application: {
    activeConnections: number
    requestsPerSecond: number
    averageResponseTime: number
    errorRate: number
  }
  database: {
    connections: number
    queryTime: number
    cacheHitRate: number
  }
  queue: {
    pending: number
    processing: number
    completed: number
    failed: number
  }
}

export interface MetricsHistory {
  metrics: SystemMetrics[]
  maxPoints: number
}

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8100/ws'

export function useSystemMetrics(maxHistoryPoints = 50) {
  const [currentMetrics, setCurrentMetrics] = useState<SystemMetrics | null>(null)
  const [metricsHistory, setMetricsHistory] = useState<SystemMetrics[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const { sendMessage, lastMessage, readyState } = useWebSocket(
    `${WS_URL}/metrics`,
    {
      onMessage: (message) => {
        handleWebSocketMessage(message)
      },
      onError: () => {
        setError('Metrics WebSocket connection failed')
      },
      onOpen: () => {
        setError(null)
        // Subscribe to metrics updates
        sendMessage({ type: 'subscribe_metrics', interval: 5000 })
      }
    }
  )

  const handleWebSocketMessage = useCallback((message: any) => {
    switch (message.type) {
      case 'metrics_update':
        const metrics: SystemMetrics = message.data
        setCurrentMetrics(metrics)
        setMetricsHistory(prev => {
          const newHistory = [...prev, metrics]
          return newHistory.slice(-maxHistoryPoints)
        })
        setLoading(false)
        break

      case 'metrics_history':
        const history: SystemMetrics[] = message.data
        setMetricsHistory(history.slice(-maxHistoryPoints))
        if (history.length > 0) {
          setCurrentMetrics(history[history.length - 1])
        }
        setLoading(false)
        break

      default:
        console.log('Unknown metrics message type:', message.type)
    }
  }, [maxHistoryPoints])

  // Fallback to REST API if WebSocket fails
  const fetchMetrics = useCallback(async () => {
    try {
      setLoading(true)
      const response = await fetch('/api/metrics/current')
      if (!response.ok) throw new Error('Failed to fetch metrics')
      const data = await response.json()
      setCurrentMetrics(data)
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch metrics')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // Fallback to REST API if WebSocket connection fails
    if (readyState === WebSocket.CLOSED && !currentMetrics) {
      fetchMetrics()
    }
  }, [readyState, currentMetrics, fetchMetrics])

  const getMetricTrend = useCallback((metricPath: string) => {
    if (metricsHistory.length < 2) return 'stable'

    const getValue = (metrics: SystemMetrics, path: string) => {
      return path.split('.').reduce((obj: any, key) => obj?.[key], metrics)
    }

    const recent = getValue(metricsHistory[metricsHistory.length - 1], metricPath)
    const previous = getValue(metricsHistory[metricsHistory.length - 2], metricPath)

    if (recent > previous * 1.1) return 'up'
    if (recent < previous * 0.9) return 'down'
    return 'stable'
  }, [metricsHistory])

  const getAverageMetric = useCallback((metricPath: string, points = 10) => {
    const recentHistory = metricsHistory.slice(-points)
    if (recentHistory.length === 0) return 0

    const values = recentHistory.map(metrics => {
      return metricPath.split('.').reduce((obj: any, key) => obj?.[key], metrics) || 0
    })

    return values.reduce((sum, val) => sum + val, 0) / values.length
  }, [metricsHistory])

  const getSystemHealth = useCallback(() => {
    if (!currentMetrics) return 'unknown'

    const { system, application, database } = currentMetrics

    // Check critical thresholds
    if (system.cpu > 90 || system.memory > 95 || application.errorRate > 10) {
      return 'critical'
    }

    if (system.cpu > 75 || system.memory > 85 || application.errorRate > 5) {
      return 'warning'
    }

    if (database.cacheHitRate < 80 || application.averageResponseTime > 1000) {
      return 'warning'
    }

    return 'healthy'
  }, [currentMetrics])

  const refreshMetrics = useCallback(() => {
    if (readyState === WebSocket.OPEN) {
      sendMessage({ type: 'get_current_metrics' })
    } else {
      fetchMetrics()
    }
  }, [readyState, sendMessage, fetchMetrics])

  return {
    currentMetrics,
    metricsHistory,
    loading,
    error,
    getMetricTrend,
    getAverageMetric,
    getSystemHealth,
    refreshMetrics,
    isConnected: readyState === WebSocket.OPEN
  }
}