"use client"

import { useState, useEffect } from 'react'
import { Bell, AlertTriangle, Info, CheckCircle, XCircle, Clock, X, MoreHorizontal } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { useWebSocket } from '@/hooks/useWebSocket'
import { cn } from '@/lib/utils'

export interface Alert {
  id: string
  type: 'info' | 'warning' | 'error' | 'success'
  title: string
  message: string
  source: string
  timestamp: string
  acknowledged: boolean
  priority: 'low' | 'medium' | 'high' | 'critical'
  category: 'system' | 'agent' | 'task' | 'security' | 'performance'
  metadata?: Record<string, any>
}

const alertIcons = {
  info: Info,
  warning: AlertTriangle,
  error: XCircle,
  success: CheckCircle
}

const alertColors = {
  info: 'text-blue-500 bg-blue-50 border-blue-200',
  warning: 'text-yellow-500 bg-yellow-50 border-yellow-200',
  error: 'text-red-500 bg-red-50 border-red-200',
  success: 'text-green-500 bg-green-50 border-green-200'
}

const priorityColors = {
  low: 'bg-gray-100 text-gray-600',
  medium: 'bg-blue-100 text-blue-600',
  high: 'bg-orange-100 text-orange-600',
  critical: 'bg-red-100 text-red-600'
}

interface AlertItemProps {
  alert: Alert
  onAcknowledge: (id: string) => void
  onDismiss: (id: string) => void
}

function AlertItem({ alert, onAcknowledge, onDismiss }: AlertItemProps) {
  const AlertIcon = alertIcons[alert.type]

  const formatTimestamp = (timestamp: string) => {
    const now = new Date()
    const alertTime = new Date(timestamp)
    const diffMs = now.getTime() - alertTime.getTime()
    const diffMinutes = Math.floor(diffMs / 60000)

    if (diffMinutes < 1) return 'Just now'
    if (diffMinutes < 60) return `${diffMinutes}m ago`
    const diffHours = Math.floor(diffMinutes / 60)
    if (diffHours < 24) return `${diffHours}h ago`
    return alertTime.toLocaleDateString()
  }

  return (
    <div className={cn(
      "flex items-start space-x-3 p-3 rounded-lg border transition-all",
      alertColors[alert.type],
      alert.acknowledged && "opacity-60"
    )}>
      <AlertIcon className="h-5 w-5 flex-shrink-0 mt-0.5" />

      <div className="flex-1 min-w-0 space-y-1">
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <div className="flex items-center space-x-2">
              <h3 className="font-medium text-sm">{alert.title}</h3>
              <span className={cn(
                "px-1.5 py-0.5 text-xs font-medium rounded",
                priorityColors[alert.priority]
              )}>
                {alert.priority}
              </span>
            </div>
            <p className="text-sm text-muted-foreground mt-1">{alert.message}</p>
          </div>

          <div className="flex items-center space-x-1">
            {!alert.acknowledged && (
              <Button
                size="sm"
                variant="ghost"
                onClick={() => onAcknowledge(alert.id)}
                className="h-6 w-6 p-0"
              >
                <CheckCircle className="h-3 w-3" />
              </Button>
            )}
            <Button
              size="sm"
              variant="ghost"
              onClick={() => onDismiss(alert.id)}
              className="h-6 w-6 p-0"
            >
              <X className="h-3 w-3" />
            </Button>
          </div>
        </div>

        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <div className="flex items-center space-x-3">
            <span className="capitalize">{alert.category}</span>
            <span>{alert.source}</span>
          </div>
          <div className="flex items-center space-x-1">
            <Clock className="h-3 w-3" />
            <span>{formatTimestamp(alert.timestamp)}</span>
          </div>
        </div>
      </div>
    </div>
  )
}

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8100/ws'

export function AlertsPanel() {
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [filter, setFilter] = useState<'all' | 'unacknowledged' | 'critical'>('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const { sendMessage, lastMessage, readyState } = useWebSocket(
    `${WS_URL}/alerts`,
    {
      onMessage: (message) => {
        handleWebSocketMessage(message)
      },
      onError: () => {
        setError('Failed to connect to alerts')
      },
      onOpen: () => {
        setError(null)
        sendMessage({ type: 'get_alerts' })
      }
    }
  )

  const handleWebSocketMessage = (message: any) => {
    switch (message.type) {
      case 'alerts_list':
        setAlerts(message.data)
        setLoading(false)
        break

      case 'new_alert':
        const newAlert: Alert = message.data
        setAlerts(prev => [newAlert, ...prev])
        break

      case 'alert_acknowledged':
        const acknowledgedId = message.data.alertId
        setAlerts(prev => prev.map(alert =>
          alert.id === acknowledgedId ? { ...alert, acknowledged: true } : alert
        ))
        break

      case 'alert_dismissed':
        const dismissedId = message.data.alertId
        setAlerts(prev => prev.filter(alert => alert.id !== dismissedId))
        break

      default:
        console.log('Unknown alert message type:', message.type)
    }
  }

  // Fallback API fetch
  useEffect(() => {
    if (readyState === WebSocket.CLOSED && alerts.length === 0) {
      fetch('/api/alerts')
        .then(res => res.json())
        .then(data => {
          setAlerts(data)
          setLoading(false)
        })
        .catch(err => {
          setError('Failed to fetch alerts')
          setLoading(false)
        })
    }
  }, [readyState, alerts.length])

  const handleAcknowledge = (alertId: string) => {
    if (readyState === WebSocket.OPEN) {
      sendMessage({ type: 'acknowledge_alert', alertId })
    } else {
      // Optimistic update for offline mode
      setAlerts(prev => prev.map(alert =>
        alert.id === alertId ? { ...alert, acknowledged: true } : alert
      ))
    }
  }

  const handleDismiss = (alertId: string) => {
    if (readyState === WebSocket.OPEN) {
      sendMessage({ type: 'dismiss_alert', alertId })
    } else {
      // Optimistic update for offline mode
      setAlerts(prev => prev.filter(alert => alert.id !== alertId))
    }
  }

  const handleClearAll = () => {
    if (readyState === WebSocket.OPEN) {
      sendMessage({ type: 'clear_all_alerts' })
    } else {
      setAlerts([])
    }
  }

  const filteredAlerts = alerts.filter(alert => {
    if (filter === 'unacknowledged') return !alert.acknowledged
    if (filter === 'critical') return alert.priority === 'critical'
    return true
  })

  const getAlertCounts = () => {
    return {
      total: alerts.length,
      unacknowledged: alerts.filter(a => !a.acknowledged).length,
      critical: alerts.filter(a => a.priority === 'critical').length,
      error: alerts.filter(a => a.type === 'error').length
    }
  }

  const counts = getAlertCounts()

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>System Alerts</CardTitle>
          <CardDescription>Loading alerts...</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {[...Array(3)].map((_, i) => (
              <div key={i} className="h-16 bg-muted rounded animate-pulse" />
            ))}
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Bell className="h-5 w-5" />
            <div>
              <CardTitle>System Alerts</CardTitle>
              <CardDescription>
                {readyState === WebSocket.OPEN ? 'Real-time notifications' : 'Cached alerts'}
              </CardDescription>
            </div>
          </div>

          {alerts.length > 0 && (
            <Button
              size="sm"
              variant="outline"
              onClick={handleClearAll}
            >
              Clear All
            </Button>
          )}
        </div>

        {/* Alert counts */}
        <div className="grid grid-cols-4 gap-2 mt-4">
          <div className="text-center">
            <p className="text-lg font-bold">{counts.total}</p>
            <p className="text-xs text-muted-foreground">Total</p>
          </div>
          <div className="text-center">
            <p className="text-lg font-bold text-orange-600">{counts.unacknowledged}</p>
            <p className="text-xs text-muted-foreground">Unacked</p>
          </div>
          <div className="text-center">
            <p className="text-lg font-bold text-red-600">{counts.critical}</p>
            <p className="text-xs text-muted-foreground">Critical</p>
          </div>
          <div className="text-center">
            <p className="text-lg font-bold text-red-500">{counts.error}</p>
            <p className="text-xs text-muted-foreground">Errors</p>
          </div>
        </div>

        {/* Filter tabs */}
        <div className="flex space-x-1 bg-muted p-1 rounded-lg mt-4">
          {(['all', 'unacknowledged', 'critical'] as const).map((filterType) => (
            <button
              key={filterType}
              onClick={() => setFilter(filterType)}
              className={cn(
                "px-3 py-1 text-xs font-medium rounded transition-colors flex-1",
                filter === filterType
                  ? "bg-background text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              {filterType === 'all' ? 'All' :
               filterType === 'unacknowledged' ? 'Unacked' :
               'Critical'}
            </button>
          ))}
        </div>
      </CardHeader>

      <CardContent>
        {error && (
          <div className="text-center py-4 mb-4 bg-red-50 border border-red-200 rounded-lg">
            <AlertTriangle className="h-6 w-6 text-red-500 mx-auto mb-2" />
            <p className="text-sm text-red-600">{error}</p>
          </div>
        )}

        {filteredAlerts.length === 0 ? (
          <div className="text-center py-8">
            <Bell className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
            <p className="text-sm text-muted-foreground">
              {filter === 'all' ? 'No alerts' :
               filter === 'unacknowledged' ? 'No unacknowledged alerts' :
               'No critical alerts'}
            </p>
          </div>
        ) : (
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {filteredAlerts.map((alert) => (
              <AlertItem
                key={alert.id}
                alert={alert}
                onAcknowledge={handleAcknowledge}
                onDismiss={handleDismiss}
              />
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}