"use client"

import { useState, useMemo } from 'react'
import { TrendingUp, TrendingDown, Activity, BarChart3 } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useSystemMetrics } from '@/hooks/useSystemMetrics'
import { cn } from '@/lib/utils'

interface SimpleLineChartProps {
  data: number[]
  height?: number
  color?: string
  label?: string
}

function SimpleLineChart({ data, height = 60, color = "#3b82f6", label }: SimpleLineChartProps) {
  if (data.length === 0) {
    return (
      <div className={cn("flex items-center justify-center text-muted-foreground", `h-[${height}px]`)}>
        <span className="text-xs">No data</span>
      </div>
    )
  }

  const max = Math.max(...data)
  const min = Math.min(...data)
  const range = max - min || 1

  const width = 300
  const padding = 10

  const points = data.map((value, index) => {
    const x = (index / (data.length - 1)) * (width - 2 * padding) + padding
    const y = height - padding - ((value - min) / range) * (height - 2 * padding)
    return `${x},${y}`
  }).join(' ')

  return (
    <div className="relative">
      <svg width={width} height={height} className="w-full">
        <polyline
          fill="none"
          stroke={color}
          strokeWidth="2"
          points={points}
        />
        {/* Data points */}
        {data.map((value, index) => {
          const x = (index / (data.length - 1)) * (width - 2 * padding) + padding
          const y = height - padding - ((value - min) / range) * (height - 2 * padding)
          return (
            <circle
              key={index}
              cx={x}
              cy={y}
              r="2"
              fill={color}
            />
          )
        })}
      </svg>
      {label && (
        <div className="absolute top-2 left-2 text-xs text-muted-foreground">
          {label}
        </div>
      )}
      <div className="absolute bottom-1 right-2 text-xs text-muted-foreground">
        Latest: {data[data.length - 1]?.toFixed(1)}
      </div>
    </div>
  )
}

interface MetricChartCardProps {
  title: string
  data: number[]
  unit: string
  icon?: React.ComponentType<{ className?: string }>
  color?: string
  trend?: 'up' | 'down' | 'stable'
}

function MetricChartCard({ title, data, unit, icon: Icon, color = "#3b82f6", trend }: MetricChartCardProps) {
  const currentValue = data[data.length - 1] || 0
  const previousValue = data[data.length - 2] || 0
  const change = currentValue - previousValue

  const getTrendIcon = () => {
    if (trend === 'up') return TrendingUp
    if (trend === 'down') return TrendingDown
    return Activity
  }

  const getTrendColor = () => {
    if (trend === 'up') return 'text-green-500'
    if (trend === 'down') return 'text-red-500'
    return 'text-gray-500'
  }

  const TrendIcon = getTrendIcon()

  return (
    <Card>
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            {Icon && <Icon className="h-4 w-4 text-muted-foreground" />}
            <CardTitle className="text-sm font-medium">{title}</CardTitle>
          </div>
          <TrendIcon className={cn("h-4 w-4", getTrendColor())} />
        </div>
      </CardHeader>
      <CardContent>
        <div className="space-y-2">
          <div className="flex items-baseline space-x-2">
            <span className="text-2xl font-bold">
              {currentValue.toFixed(1)}
            </span>
            <span className="text-sm text-muted-foreground">{unit}</span>
          </div>

          {change !== 0 && (
            <div className="flex items-center space-x-1 text-xs">
              <span className={cn(
                change > 0 ? 'text-green-600' : 'text-red-600'
              )}>
                {change > 0 ? '+' : ''}{change.toFixed(1)}{unit}
              </span>
              <span className="text-muted-foreground">from last</span>
            </div>
          )}

          <SimpleLineChart
            data={data}
            color={color}
            height={80}
          />
        </div>
      </CardContent>
    </Card>
  )
}

export function MetricsChart() {
  const { currentMetrics, metricsHistory, loading, error, getMetricTrend } = useSystemMetrics()
  const [selectedTimeframe, setSelectedTimeframe] = useState<'5m' | '1h' | '6h' | '24h'>('1h')

  // Extract time series data for charts
  const chartData = useMemo(() => {
    if (!metricsHistory.length) return {}

    // Limit data based on timeframe
    const dataPoints = {
      '5m': 10,   // Last 10 points (50 seconds at 5s intervals)
      '1h': 30,   // Last 30 points (2.5 minutes at 5s intervals)
      '6h': 100,  // Last 100 points (8.3 minutes at 5s intervals)
      '24h': 288  // Last 288 points (24 hours at 5m intervals)
    }

    const points = dataPoints[selectedTimeframe]
    const recentHistory = metricsHistory.slice(-points)

    return {
      cpuUsage: recentHistory.map(m => m.system.cpu),
      memoryUsage: recentHistory.map(m => m.system.memory),
      requestsPerSecond: recentHistory.map(m => m.application.requestsPerSecond),
      responseTime: recentHistory.map(m => m.application.averageResponseTime),
      errorRate: recentHistory.map(m => m.application.errorRate),
      activeConnections: recentHistory.map(m => m.application.activeConnections),
      queuePending: recentHistory.map(m => m.queue.pending),
      cacheHitRate: recentHistory.map(m => m.database.cacheHitRate)
    }
  }, [metricsHistory, selectedTimeframe])

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Performance Metrics</CardTitle>
          <CardDescription>Loading metrics data...</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {[...Array(6)].map((_, i) => (
              <div key={i} className="h-32 bg-muted rounded animate-pulse" />
            ))}
          </div>
        </CardContent>
      </Card>
    )
  }

  if (error || !currentMetrics) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Performance Metrics</CardTitle>
          <CardDescription>Failed to load metrics</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8">
            <BarChart3 className="h-8 w-8 text-red-500 mx-auto mb-2" />
            <p className="text-sm text-muted-foreground">{error || 'No metrics available'}</p>
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>Performance Metrics</CardTitle>
            <CardDescription>Real-time system and application metrics</CardDescription>
          </div>

          {/* Timeframe selector */}
          <div className="flex space-x-1 bg-muted p-1 rounded-lg">
            {(['5m', '1h', '6h', '24h'] as const).map((timeframe) => (
              <button
                key={timeframe}
                onClick={() => setSelectedTimeframe(timeframe)}
                className={cn(
                  "px-3 py-1 text-xs font-medium rounded transition-colors",
                  selectedTimeframe === timeframe
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                {timeframe}
              </button>
            ))}
          </div>
        </div>
      </CardHeader>

      <CardContent>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <MetricChartCard
            title="CPU Usage"
            data={chartData.cpuUsage || []}
            unit="%"
            color="#ef4444"
            trend={getMetricTrend('system.cpu')}
            icon={Activity}
          />

          <MetricChartCard
            title="Memory Usage"
            data={chartData.memoryUsage || []}
            unit="%"
            color="#f59e0b"
            trend={getMetricTrend('system.memory')}
          />

          <MetricChartCard
            title="Requests/sec"
            data={chartData.requestsPerSecond || []}
            unit="/s"
            color="#3b82f6"
            trend={getMetricTrend('application.requestsPerSecond')}
          />

          <MetricChartCard
            title="Response Time"
            data={chartData.responseTime || []}
            unit="ms"
            color="#8b5cf6"
            trend={getMetricTrend('application.averageResponseTime')}
          />

          <MetricChartCard
            title="Error Rate"
            data={chartData.errorRate || []}
            unit="%"
            color="#dc2626"
            trend={getMetricTrend('application.errorRate')}
          />

          <MetricChartCard
            title="Active Connections"
            data={chartData.activeConnections || []}
            unit=""
            color="#059669"
            trend={getMetricTrend('application.activeConnections')}
          />
        </div>

        {/* Queue metrics as a footer */}
        <div className="mt-6 pt-4 border-t">
          <h3 className="text-sm font-semibold mb-3">Task Queue</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="text-center">
              <p className="text-lg font-bold">{currentMetrics.queue.pending}</p>
              <p className="text-xs text-muted-foreground">Pending</p>
            </div>
            <div className="text-center">
              <p className="text-lg font-bold text-blue-500">{currentMetrics.queue.processing}</p>
              <p className="text-xs text-muted-foreground">Processing</p>
            </div>
            <div className="text-center">
              <p className="text-lg font-bold text-green-500">{currentMetrics.queue.completed}</p>
              <p className="text-xs text-muted-foreground">Completed</p>
            </div>
            <div className="text-center">
              <p className="text-lg font-bold text-red-500">{currentMetrics.queue.failed}</p>
              <p className="text-xs text-muted-foreground">Failed</p>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}