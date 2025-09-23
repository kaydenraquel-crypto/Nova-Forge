"use client"

import { useState } from 'react'
import { Activity, RefreshCw, Settings, Download, Bell, AlertTriangle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { useMonitoring } from '@/hooks/useMonitoring'

export function MonitoringHeader() {
  const { refreshDashboard, loading, systemHealth, activeAlertsCount } = useMonitoring()
  const [isRefreshing, setIsRefreshing] = useState(false)

  const handleRefresh = async () => {
    setIsRefreshing(true)
    await refreshDashboard()
    setIsRefreshing(false)
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'green': return 'bg-green-500'
      case 'yellow': return 'bg-yellow-500'
      case 'red': return 'bg-red-500'
      default: return 'bg-gray-500'
    }
  }

  return (
    <div className="flex items-center justify-between">
      <div className="flex items-center space-x-4">
        <div>
          <h2 className="text-3xl font-bold tracking-tight flex items-center">
            <Activity className="h-8 w-8 mr-3 text-blue-500" />
            Monitoring Dashboard
          </h2>
          <p className="text-muted-foreground">
            Real-time monitoring of Nova Forge orchestration system
          </p>
        </div>

        {/* System Status Indicator */}
        {systemHealth && (
          <div className="flex items-center space-x-2">
            <div className={`w-3 h-3 rounded-full ${getStatusColor(systemHealth.status)}`}></div>
            <span className="text-sm font-medium">
              {systemHealth.status === 'green' ? 'All Systems Operational' :
               systemHealth.status === 'yellow' ? 'Minor Issues Detected' :
               systemHealth.status === 'red' ? 'Critical Issues' : 'Status Unknown'}
            </span>
          </div>
        )}
      </div>

      <div className="flex items-center space-x-3">
        {/* Active Alerts Badge */}
        {activeAlertsCount > 0 && (
          <Badge variant="destructive" className="flex items-center space-x-1">
            <AlertTriangle className="h-3 w-3" />
            <span>{activeAlertsCount} Active Alert{activeAlertsCount !== 1 ? 's' : ''}</span>
          </Badge>
        )}

        {/* Action Buttons */}
        <Button
          variant="outline"
          size="sm"
          onClick={handleRefresh}
          disabled={isRefreshing || loading}
          className="flex items-center space-x-2"
        >
          <RefreshCw className={`h-4 w-4 ${isRefreshing ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </Button>

        <Button variant="outline" size="sm" className="flex items-center space-x-2">
          <Download className="h-4 w-4" />
          <span>Export Report</span>
        </Button>

        <Button variant="outline" size="sm" className="flex items-center space-x-2">
          <Settings className="h-4 w-4" />
          <span>Settings</span>
        </Button>
      </div>
    </div>
  )
}