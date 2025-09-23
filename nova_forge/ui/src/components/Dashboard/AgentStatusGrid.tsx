"use client"

import { useEffect, useState } from 'react'
import { RefreshCw, Cpu, MemoryStick, Clock, CheckCircle, XCircle, AlertCircle, Loader } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { useAgentStatus, type Agent } from '@/hooks/useAgentStatus'
import { cn } from '@/lib/utils'

const statusIcons = {
  online: CheckCircle,
  offline: XCircle,
  busy: Loader,
  error: AlertCircle
}

const statusColors = {
  online: 'text-green-500',
  offline: 'text-gray-400',
  busy: 'text-blue-500',
  error: 'text-red-500'
}

const statusBackgrounds = {
  online: 'bg-green-500/10 border-green-500/20',
  offline: 'bg-gray-500/10 border-gray-500/20',
  busy: 'bg-blue-500/10 border-blue-500/20',
  error: 'bg-red-500/10 border-red-500/20'
}

interface AgentCardProps {
  agent: Agent
}

function AgentCard({ agent }: AgentCardProps) {
  const StatusIcon = statusIcons[agent.status]
  const formatUptime = (seconds: number) => {
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    return `${hours}h ${minutes}m`
  }

  const formatLastSeen = (timestamp: string) => {
    const now = new Date()
    const lastSeen = new Date(timestamp)
    const diffMs = now.getTime() - lastSeen.getTime()
    const diffMinutes = Math.floor(diffMs / 60000)

    if (diffMinutes < 1) return 'Just now'
    if (diffMinutes < 60) return `${diffMinutes}m ago`
    const diffHours = Math.floor(diffMinutes / 60)
    if (diffHours < 24) return `${diffHours}h ago`
    const diffDays = Math.floor(diffHours / 24)
    return `${diffDays}d ago`
  }

  return (
    <Card className={cn(
      "transition-all duration-200 hover:shadow-md",
      statusBackgrounds[agent.status]
    )}>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <StatusIcon className={cn("h-4 w-4", statusColors[agent.status])} />
            <CardTitle className="text-sm font-medium">{agent.name}</CardTitle>
          </div>
          <span className="text-xs text-muted-foreground uppercase tracking-wide">
            {agent.type}
          </span>
        </div>
        <CardDescription className="text-xs">
          Last seen: {formatLastSeen(agent.lastSeen)}
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-3">
        {/* Current Task */}
        {agent.currentTask && (
          <div>
            <p className="text-xs font-medium text-muted-foreground">Current Task</p>
            <p className="text-sm truncate" title={agent.currentTask}>
              {agent.currentTask}
            </p>
          </div>
        )}

        {/* Performance Metrics */}
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div>
            <p className="text-muted-foreground">Tasks</p>
            <p className="font-medium">{agent.performance.tasksCompleted}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Success Rate</p>
            <p className="font-medium">{agent.performance.successRate.toFixed(1)}%</p>
          </div>
        </div>

        {/* Health Metrics */}
        <div className="space-y-1">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center space-x-1">
              <Cpu className="h-3 w-3" />
              <span>CPU</span>
            </div>
            <span className="font-medium">{agent.health.cpu.toFixed(1)}%</span>
          </div>

          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center space-x-1">
              <MemoryStick className="h-3 w-3" />
              <span>Memory</span>
            </div>
            <span className="font-medium">{agent.health.memory.toFixed(1)}%</span>
          </div>

          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center space-x-1">
              <Clock className="h-3 w-3" />
              <span>Uptime</span>
            </div>
            <span className="font-medium">{formatUptime(agent.health.uptime)}</span>
          </div>
        </div>

        {/* Capabilities */}
        {agent.capabilities.length > 0 && (
          <div>
            <p className="text-xs font-medium text-muted-foreground mb-1">Capabilities</p>
            <div className="flex flex-wrap gap-1">
              {agent.capabilities.slice(0, 3).map((capability) => (
                <span
                  key={capability}
                  className="px-1.5 py-0.5 text-xs bg-secondary text-secondary-foreground rounded"
                >
                  {capability}
                </span>
              ))}
              {agent.capabilities.length > 3 && (
                <span className="px-1.5 py-0.5 text-xs bg-secondary text-secondary-foreground rounded">
                  +{agent.capabilities.length - 3}
                </span>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

export function AgentStatusGrid() {
  const { agents, loading, error, getAgentStats, refreshAgents, isConnected } = useAgentStatus()
  const [refreshing, setRefreshing] = useState(false)

  const handleRefresh = async () => {
    setRefreshing(true)
    refreshAgents()
    // Add a small delay for visual feedback
    setTimeout(() => setRefreshing(false), 1000)
  }

  const stats = getAgentStats()

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Agent Status</CardTitle>
          <CardDescription>Loading agent information...</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-8">
            <Loader className="h-6 w-6 animate-spin" />
          </div>
        </CardContent>
      </Card>
    )
  }

  if (error) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Agent Status</CardTitle>
          <CardDescription>Failed to load agent information</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto mb-2" />
            <p className="text-sm text-muted-foreground">{error}</p>
            <Button onClick={handleRefresh} className="mt-4" size="sm">
              <RefreshCw className="h-4 w-4 mr-2" />
              Retry
            </Button>
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <div className="space-y-4">
      {/* Header with Stats */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Agent Status</CardTitle>
              <CardDescription>
                {isConnected ? 'Real-time updates' : 'Last updated manually'}
                {!isConnected && (
                  <span className="ml-2 inline-flex items-center px-2 py-1 text-xs bg-yellow-100 text-yellow-800 rounded-full">
                    Offline Mode
                  </span>
                )}
              </CardDescription>
            </div>
            <Button
              onClick={handleRefresh}
              disabled={refreshing}
              size="sm"
              variant="outline"
            >
              <RefreshCw className={cn("h-4 w-4 mr-2", refreshing && "animate-spin")} />
              Refresh
            </Button>
          </div>
        </CardHeader>

        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="text-center">
              <p className="text-2xl font-bold">{stats.total}</p>
              <p className="text-xs text-muted-foreground">Total Agents</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold text-green-600">{stats.online}</p>
              <p className="text-xs text-muted-foreground">Online</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold text-blue-600">{stats.busy}</p>
              <p className="text-xs text-muted-foreground">Busy</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold text-gray-600">{stats.offline}</p>
              <p className="text-xs text-muted-foreground">Offline</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold text-red-600">{stats.error}</p>
              <p className="text-xs text-muted-foreground">Error</p>
            </div>
          </div>

          <div className="mt-4 bg-gray-200 rounded-full h-2">
            <div
              className="bg-green-500 h-2 rounded-full transition-all duration-300"
              style={{ width: `${stats.healthyPercentage}%` }}
            />
          </div>
          <p className="text-center text-sm text-muted-foreground mt-2">
            {stats.healthyPercentage.toFixed(1)}% agents healthy
          </p>
        </CardContent>
      </Card>

      {/* Agent Grid */}
      {agents.length === 0 ? (
        <Card>
          <CardContent className="text-center py-8">
            <p className="text-muted-foreground">No agents connected</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {agents.map((agent) => (
            <AgentCard key={agent.id} agent={agent} />
          ))}
        </div>
      )}
    </div>
  )
}