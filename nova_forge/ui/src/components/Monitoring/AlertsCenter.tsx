"use client"

import { useState } from 'react'
import { AlertTriangle, CheckCircle, Clock, X, Plus, Filter } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { useMonitoring } from '@/hooks/useMonitoring'
import { cn } from '@/lib/utils'

interface AlertCardProps {
  alert: any // Should be MonitoringAlert from hook
  onResolve: (id: number) => void
}

function AlertCard({ alert, onResolve }: AlertCardProps) {
  const [resolving, setResolving] = useState(false)

  const handleResolve = async () => {
    if (!alert.id) return

    setResolving(true)
    try {
      await onResolve(alert.id)
    } catch (err) {
      console.error('Failed to resolve alert:', err)
    } finally {
      setResolving(false)
    }
  }

  const getSeverityColor = () => {
    switch (alert.severity) {
      case 'critical': return 'border-red-500 bg-red-500/5'
      case 'high': return 'border-orange-500 bg-orange-500/5'
      case 'medium': return 'border-yellow-500 bg-yellow-500/5'
      case 'low': return 'border-blue-500 bg-blue-500/5'
      default: return 'border-gray-500 bg-gray-500/5'
    }
  }

  const getTypeIcon = () => {
    switch (alert.alert_type) {
      case 'compliance': return CheckCircle
      case 'progress': return Clock
      case 'quality': return AlertTriangle
      case 'integration': return AlertTriangle
      default: return AlertTriangle
    }
  }

  const TypeIcon = getTypeIcon()

  return (
    <Card className={cn("border-2", getSeverityColor())}>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <TypeIcon className="h-5 w-5" />
            <CardTitle className="text-lg">{alert.title}</CardTitle>
          </div>
          <div className="flex items-center space-x-2">
            <Badge variant={
              alert.severity === 'critical' ? 'destructive' :
              alert.severity === 'high' ? 'destructive' :
              alert.severity === 'medium' ? 'secondary' : 'outline'
            }>
              {alert.severity.toUpperCase()}
            </Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={handleResolve}
              disabled={resolving}
              className="h-7 w-7 p-0"
            >
              {resolving ? (
                <Clock className="h-3 w-3 animate-spin" />
              ) : (
                <X className="h-3 w-3" />
              )}
            </Button>
          </div>
        </div>
        <CardDescription>
          {alert.alert_type.toUpperCase()} • Created {new Date(alert.created_at).toLocaleString()}
          {alert.assigned_to && ` • Assigned to ${alert.assigned_to}`}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          <div>
            <h4 className="font-medium mb-1">Description</h4>
            <p className="text-sm text-muted-foreground">{alert.description}</p>
          </div>
          <div>
            <h4 className="font-medium mb-1">Recommendation</h4>
            <p className="text-sm text-green-600 bg-green-50 p-2 rounded">{alert.recommendation}</p>
          </div>
          {Object.keys(alert.metadata || {}).length > 0 && (
            <div>
              <h4 className="font-medium mb-1">Details</h4>
              <pre className="text-xs bg-muted p-2 rounded overflow-x-auto">
                {JSON.stringify(alert.metadata, null, 2)}
              </pre>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

export function AlertsCenter() {
  const { activeAlerts, resolveAlert, createAlert, loading } = useMonitoring()
  const [filter, setFilter] = useState<string>('all')
  const [severityFilter, setSeverityFilter] = useState<string>('all')

  const filteredAlerts = activeAlerts.filter(alert => {
    const typeMatch = filter === 'all' || alert.alert_type === filter
    const severityMatch = severityFilter === 'all' || alert.severity === severityFilter
    return typeMatch && severityMatch
  })

  const alertCounts = {
    all: activeAlerts.length,
    critical: activeAlerts.filter(a => a.severity === 'critical').length,
    high: activeAlerts.filter(a => a.severity === 'high').length,
    medium: activeAlerts.filter(a => a.severity === 'medium').length,
    low: activeAlerts.filter(a => a.severity === 'low').length,
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Card>
          <CardContent className="flex items-center justify-center py-8">
            <div className="text-center">
              <Clock className="h-8 w-8 animate-spin mx-auto mb-2" />
              <p className="text-muted-foreground">Loading alerts...</p>
            </div>
          </CardContent>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Alert Statistics */}
      <div className="grid gap-4 md:grid-cols-5">
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold">{alertCounts.all}</p>
              <p className="text-sm text-muted-foreground">Total Active</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-red-500">{alertCounts.critical}</p>
              <p className="text-sm text-muted-foreground">Critical</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-orange-500">{alertCounts.high}</p>
              <p className="text-sm text-muted-foreground">High</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-yellow-500">{alertCounts.medium}</p>
              <p className="text-sm text-muted-foreground">Medium</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-blue-500">{alertCounts.low}</p>
              <p className="text-sm text-muted-foreground">Low</p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Filters and Actions */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Active Alerts</CardTitle>
              <CardDescription>
                Monitor and manage system alerts across all monitoring areas
              </CardDescription>
            </div>
            <Button className="flex items-center space-x-2">
              <Plus className="h-4 w-4" />
              <span>Create Alert</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex items-center space-x-4 mb-6">
            <div className="flex items-center space-x-2">
              <Filter className="h-4 w-4" />
              <span className="text-sm font-medium">Filters:</span>
            </div>
            <Select value={filter} onValueChange={setFilter}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="Alert Type" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Types</SelectItem>
                <SelectItem value="compliance">Compliance</SelectItem>
                <SelectItem value="progress">Progress</SelectItem>
                <SelectItem value="quality">Quality</SelectItem>
                <SelectItem value="integration">Integration</SelectItem>
              </SelectContent>
            </Select>
            <Select value={severityFilter} onValueChange={setSeverityFilter}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="Severity" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Severities</SelectItem>
                <SelectItem value="critical">Critical</SelectItem>
                <SelectItem value="high">High</SelectItem>
                <SelectItem value="medium">Medium</SelectItem>
                <SelectItem value="low">Low</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* Alert List */}
          {filteredAlerts.length === 0 ? (
            <div className="text-center py-8">
              <CheckCircle className="h-12 w-12 text-green-500 mx-auto mb-4" />
              <h3 className="text-lg font-semibold mb-2">No Active Alerts</h3>
              <p className="text-muted-foreground">
                {filter === 'all' && severityFilter === 'all'
                  ? 'All systems are operating normally.'
                  : 'No alerts match the current filters.'}
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {filteredAlerts.map((alert, index) => (
                <AlertCard
                  key={alert.id || index}
                  alert={alert}
                  onResolve={resolveAlert}
                />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}