"use client"

import { Activity, AlertTriangle, CheckCircle, Clock, TrendingUp, Users } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import { useMonitoring } from '@/hooks/useMonitoring'
import { cn } from '@/lib/utils'

interface StatusCardProps {
  title: string
  status: 'green' | 'yellow' | 'red'
  score: number
  description: string
  icon: React.ComponentType<{ className?: string }>
}

function StatusCard({ title, status, score, description, icon: Icon }: StatusCardProps) {
  const getStatusColor = () => {
    switch (status) {
      case 'green': return 'text-green-500 border-green-500/20 bg-green-500/5'
      case 'yellow': return 'text-yellow-500 border-yellow-500/20 bg-yellow-500/5'
      case 'red': return 'text-red-500 border-red-500/20 bg-red-500/5'
    }
  }

  const getProgressColor = () => {
    switch (status) {
      case 'green': return 'bg-green-500'
      case 'yellow': return 'bg-yellow-500'
      case 'red': return 'bg-red-500'
    }
  }

  return (
    <Card className={cn("border-2", getStatusColor())}>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg flex items-center">
            <Icon className="h-5 w-5 mr-2" />
            {title}
          </CardTitle>
          <Badge variant={status === 'green' ? 'default' : status === 'yellow' ? 'secondary' : 'destructive'}>
            {status.toUpperCase()}
          </Badge>
        </div>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-2xl font-bold">{score.toFixed(1)}%</span>
            {status === 'green' ? (
              <CheckCircle className="h-6 w-6 text-green-500" />
            ) : (
              <AlertTriangle className="h-6 w-6 text-yellow-500" />
            )}
          </div>
          <Progress value={score} className="h-2" />
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>
      </CardContent>
    </Card>
  )
}

interface MetricCardProps {
  title: string
  value: string | number
  trend?: 'up' | 'down' | 'stable'
  description: string
  icon: React.ComponentType<{ className?: string }>
}

function MetricCard({ title, value, trend, description, icon: Icon }: MetricCardProps) {
  const getTrendIcon = () => {
    switch (trend) {
      case 'up': return TrendingUp
      case 'down': return Activity
      default: return Clock
    }
  }

  const getTrendColor = () => {
    switch (trend) {
      case 'up': return 'text-green-500'
      case 'down': return 'text-red-500'
      default: return 'text-gray-500'
    }
  }

  const TrendIcon = getTrendIcon()

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium flex items-center">
          <Icon className="h-4 w-4 mr-2 text-muted-foreground" />
          {title}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between">
          <span className="text-2xl font-bold">{value}</span>
          {trend && <TrendIcon className={cn("h-4 w-4", getTrendColor())} />}
        </div>
        <p className="text-xs text-muted-foreground mt-1">{description}</p>
      </CardContent>
    </Card>
  )
}

export function SystemOverview() {
  const { dashboardData, loading, error } = useMonitoring()

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
          {[...Array(4)].map((_, i) => (
            <Card key={i} className="animate-pulse">
              <CardHeader>
                <div className="h-4 bg-muted rounded w-3/4"></div>
              </CardHeader>
              <CardContent>
                <div className="h-8 bg-muted rounded w-1/2 mb-2"></div>
                <div className="h-2 bg-muted rounded w-full mb-2"></div>
                <div className="h-3 bg-muted rounded w-full"></div>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    )
  }

  if (error || !dashboardData) {
    return (
      <Card>
        <CardContent className="flex items-center justify-center py-8">
          <div className="text-center">
            <AlertTriangle className="h-8 w-8 text-red-500 mx-auto mb-2" />
            <p className="text-muted-foreground">{error || 'Failed to load monitoring data'}</p>
          </div>
        </CardContent>
      </Card>
    )
  }

  const {
    compliance_score,
    progress_velocity,
    quality_score,
    integration_health_score,
    compliance_status,
    progress_status,
    quality_status,
    integration_status,
    critical_alerts_count,
    active_alerts,
    recent_progress,
    timestamp
  } = dashboardData

  return (
    <div className="space-y-6">
      {/* System Status Overview */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        <StatusCard
          title="Compliance"
          status={compliance_status}
          score={compliance_score * 100}
          description="Foundation compliance adherence"
          icon={CheckCircle}
        />
        <StatusCard
          title="Progress"
          status={progress_status}
          score={(progress_velocity / 5) * 100} // Assume max velocity of 5 tasks/day
          description={`${progress_velocity.toFixed(1)} tasks/day velocity`}
          icon={TrendingUp}
        />
        <StatusCard
          title="Quality"
          status={quality_status}
          score={quality_score}
          description="Code quality and test coverage"
          icon={Activity}
        />
        <StatusCard
          title="Integration"
          status={integration_status}
          score={integration_health_score * 100}
          description="System integrations health"
          icon={Users}
        />
      </div>

      {/* Key Metrics */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="Active Alerts"
          value={active_alerts.length}
          trend={critical_alerts_count > 0 ? 'up' : 'stable'}
          description={`${critical_alerts_count} critical alerts`}
          icon={AlertTriangle}
        />
        <MetricCard
          title="Tasks Today"
          value={recent_progress?.tasks_completed || 0}
          trend="up"
          description="Tasks completed today"
          icon={CheckCircle}
        />
        <MetricCard
          title="Blocked Tasks"
          value={recent_progress?.tasks_blocked || 0}
          trend={(recent_progress?.tasks_blocked || 0) > 0 ? 'up' : 'stable'}
          description="Currently blocked"
          icon={Clock}
        />
        <MetricCard
          title="Agent Utilization"
          value={`${(recent_progress?.agent_utilization || 0).toFixed(0)}%`}
          trend="stable"
          description="Current agent activity"
          icon={Users}
        />
      </div>

      {/* Recent Alerts Preview */}
      {active_alerts.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center">
              <AlertTriangle className="h-5 w-5 mr-2 text-yellow-500" />
              Recent Alerts
            </CardTitle>
            <CardDescription>
              Latest alerts requiring attention
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {active_alerts.slice(0, 3).map((alert, index) => (
                <div key={index} className="flex items-center justify-between p-3 border rounded-lg">
                  <div className="flex items-center space-x-3">
                    <Badge variant={
                      alert.severity === 'critical' ? 'destructive' :
                      alert.severity === 'high' ? 'destructive' :
                      alert.severity === 'medium' ? 'secondary' : 'outline'
                    }>
                      {alert.severity}
                    </Badge>
                    <div>
                      <p className="font-medium">{alert.title}</p>
                      <p className="text-sm text-muted-foreground">{alert.description}</p>
                    </div>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {new Date(alert.created_at).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
            {active_alerts.length > 3 && (
              <p className="text-sm text-muted-foreground mt-3 text-center">
                And {active_alerts.length - 3} more alerts...
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {/* System Information */}
      <Card>
        <CardHeader>
          <CardTitle>System Information</CardTitle>
          <CardDescription>
            Last updated: {new Date(timestamp).toLocaleString()}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <p className="text-sm font-medium">Monitoring Agents</p>
              <p className="text-2xl font-bold">4</p>
              <p className="text-xs text-muted-foreground">All active</p>
            </div>
            <div>
              <p className="text-sm font-medium">Data Points</p>
              <p className="text-2xl font-bold">24/7</p>
              <p className="text-xs text-muted-foreground">Continuous monitoring</p>
            </div>
            <div>
              <p className="text-sm font-medium">Coverage</p>
              <p className="text-2xl font-bold">100%</p>
              <p className="text-xs text-muted-foreground">All systems monitored</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}