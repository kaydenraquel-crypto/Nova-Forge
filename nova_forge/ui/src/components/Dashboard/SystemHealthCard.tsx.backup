"use client"

import { useEffect, useState } from 'react'
import { TrendingUp, TrendingDown, Minus, Activity, Database, Server, Zap, AlertTriangle, CheckCircle } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useSystemMetrics } from '@/hooks/useSystemMetrics'
import { cn } from '@/lib/utils'

interface MetricItemProps {
  label: string
  value: number
  unit: string
  trend: 'up' | 'down' | 'stable'
  threshold?: { warning: number; critical: number }
  icon?: React.ComponentType<{ className?: string }>
}

function MetricItem({ label, value, unit, trend, threshold, icon: Icon }: MetricItemProps) {
  const getTrendIcon = () => {
    switch (trend) {
      case 'up': return TrendingUp
      case 'down': return TrendingDown
      default: return Minus
    }
  }

  const getTrendColor = () => {
    switch (trend) {
      case 'up': return 'text-green-500'
      case 'down': return 'text-red-500'
      default: return 'text-gray-500'
    }
  }

  const getValueColor = () => {
    if (!threshold) return 'text-foreground'

    if (value >= threshold.critical) return 'text-red-500'
    if (value >= threshold.warning) return 'text-yellow-500'
    return 'text-green-500'
  }

  const TrendIcon = getTrendIcon()

  return (
    <div className="flex items-center justify-between p-3 rounded-lg border bg-card">
      <div className="flex items-center space-x-3">
        {Icon && <Icon className="h-4 w-4 text-muted-foreground" />}
        <div>
          <p className="text-sm font-medium">{label}</p>
          <p className={cn("text-lg font-bold", getValueColor())}>
            {value.toFixed(1)}{unit}
          </p>
        </div>
      </div>
      <TrendIcon className={cn("h-4 w-4", getTrendColor())} />
    </div>
  )
}

interface HealthStatusProps {
  status: 'healthy' | 'warning' | 'critical' | 'unknown'
}

function HealthStatus({ status }: HealthStatusProps) {
  const getStatusConfig = () => {
    switch (status) {
      case 'healthy':
        return {
          icon: CheckCircle,
          text: 'All Systems Operational',
          color: 'text-green-500',
          background: 'bg-green-500/10'
        }
      case 'warning':
        return {
          icon: AlertTriangle,
          text: 'Performance Issues Detected',
          color: 'text-yellow-500',
          background: 'bg-yellow-500/10'
        }
      case 'critical':
        return {
          icon: AlertTriangle,
          text: 'Critical Issues Detected',
          color: 'text-red-500',
          background: 'bg-red-500/10'
        }
      default:
        return {
          icon: Activity,
          text: 'Status Unknown',
          color: 'text-gray-500',
          background: 'bg-gray-500/10'
        }
    }
  }

  const config = getStatusConfig()
  const StatusIcon = config.icon

  return (
    <div className={cn("flex items-center space-x-2 p-3 rounded-lg", config.background)}>
      <StatusIcon className={cn("h-5 w-5", config.color)} />
      <span className={cn("font-medium", config.color)}>{config.text}</span>
    </div>
  )
}

export function SystemHealthCard() {
  const { currentMetrics, loading, error, getMetricTrend, getSystemHealth, refreshMetrics, isConnected } = useSystemMetrics()

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>System Health</CardTitle>
          <CardDescription>Loading system metrics...</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-8">
            <Activity className="h-6 w-6 animate-pulse" />
          </div>
        </CardContent>
      </Card>
    )
  }

  if (error || !currentMetrics) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>System Health</CardTitle>
          <CardDescription>Failed to load system metrics</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8">
            <AlertTriangle className="h-8 w-8 text-red-500 mx-auto mb-2" />
            <p className="text-sm text-muted-foreground">{error || 'No metrics available'}</p>
          </div>
        </CardContent>
      </Card>
    )
  }

  const systemHealth = getSystemHealth()
  const { system, application, database, queue } = currentMetrics

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>System Health</CardTitle>
            <CardDescription>
              {isConnected ? 'Real-time monitoring' : 'Last snapshot'}
              <span className="ml-2 text-xs text-muted-foreground">
                Updated: {new Date(currentMetrics.timestamp).toLocaleTimeString()}
              </span>
            </CardDescription>
          </div>
          {!isConnected && (
            <span className="inline-flex items-center px-2 py-1 text-xs bg-yellow-100 text-yellow-800 rounded-full">
              Offline
            </span>
          )}
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Overall Health Status */}
        <HealthStatus status={systemHealth} />

        {/* System Metrics */}
        <div>
          <h3 className="text-sm font-semibold mb-3 flex items-center">
            <Server className="h-4 w-4 mr-2" />
            System Resources
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <MetricItem
              label="CPU Usage"
              value={system.cpu}
              unit="%"
              trend={getMetricTrend('system.cpu')}
              threshold={{ warning: 75, critical: 90 }}
              icon={Activity}
            />
            <MetricItem
              label="Memory Usage"
              value={system.memory}
              unit="%"
              trend={getMetricTrend('system.memory')}
              threshold={{ warning: 85, critical: 95 }}
            />
            <MetricItem
              label="Disk Usage"
              value={system.disk}
              unit="%"
              trend={getMetricTrend('system.disk')}
              threshold={{ warning: 80, critical: 90 }}
            />
            <MetricItem
              label="Network I/O"
              value={system.network.incoming + system.network.outgoing}
              unit=" MB/s"
              trend={getMetricTrend('system.network.incoming')}
            />
          </div>
        </div>

        {/* Application Metrics */}
        <div>
          <h3 className="text-sm font-semibold mb-3 flex items-center">
            <Zap className="h-4 w-4 mr-2" />
            Application Performance
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <MetricItem
              label="Active Connections"
              value={application.activeConnections}
              unit=""
              trend={getMetricTrend('application.activeConnections')}
            />
            <MetricItem
              label="Requests/sec"
              value={application.requestsPerSecond}
              unit=""
              trend={getMetricTrend('application.requestsPerSecond')}
            />
            <MetricItem
              label="Avg Response Time"
              value={application.averageResponseTime}
              unit="ms"
              trend={getMetricTrend('application.averageResponseTime')}
              threshold={{ warning: 500, critical: 1000 }}
            />
            <MetricItem
              label="Error Rate"
              value={application.errorRate}
              unit="%"
              trend={getMetricTrend('application.errorRate')}
              threshold={{ warning: 2, critical: 5 }}
            />
          </div>
        </div>

        {/* Database Metrics */}
        <div>
          <h3 className="text-sm font-semibold mb-3 flex items-center">
            <Database className="h-4 w-4 mr-2" />
            Database Performance
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <MetricItem
              label="DB Connections"
              value={database.connections}
              unit=""
              trend={getMetricTrend('database.connections')}
            />
            <MetricItem
              label="Query Time"
              value={database.queryTime}
              unit="ms"
              trend={getMetricTrend('database.queryTime')}
              threshold={{ warning: 100, critical: 250 }}
            />
            <MetricItem
              label="Cache Hit Rate"
              value={database.cacheHitRate}
              unit="%"
              trend={getMetricTrend('database.cacheHitRate')}
              threshold={{ warning: 85, critical: 70 }}
            />
          </div>
        </div>

        {/* Queue Status */}
        <div>
          <h3 className="text-sm font-semibold mb-3">Queue Status</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="text-center p-2 rounded border">
              <p className="text-lg font-bold">{queue.pending}</p>
              <p className="text-xs text-muted-foreground">Pending</p>
            </div>
            <div className="text-center p-2 rounded border">
              <p className="text-lg font-bold text-blue-500">{queue.processing}</p>
              <p className="text-xs text-muted-foreground">Processing</p>
            </div>
            <div className="text-center p-2 rounded border">
              <p className="text-lg font-bold text-green-500">{queue.completed}</p>
              <p className="text-xs text-muted-foreground">Completed</p>
            </div>
            <div className="text-center p-2 rounded border">
              <p className="text-lg font-bold text-red-500">{queue.failed}</p>
              <p className="text-xs text-muted-foreground">Failed</p>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}