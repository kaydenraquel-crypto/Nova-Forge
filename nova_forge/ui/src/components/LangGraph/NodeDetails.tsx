"use client"

import { useState } from 'react'
import {
  Code,
  Clock,
  User,
  Cpu,
  Database,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Activity,
  Copy,
  Download,
  ChevronDown,
  ChevronRight
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

export interface NodeExecutionMetrics {
  startTime: string
  endTime?: string
  executionTime: number
  cpuTime?: number
  memoryUsed?: number
  peakMemory?: number
  apiCalls?: number
  dbQueries?: number
  cacheHits?: number
  cacheMisses?: number
}

export interface NodeError {
  type: string
  message: string
  stackTrace?: string
  retryCount?: number
  lastRetryTime?: string
}

export interface NodeDetails {
  id: string
  type: 'start' | 'end' | 'condition' | 'action' | 'agent' | 'tool'
  name: string
  description?: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped'

  // Execution data
  input?: any
  output?: any
  intermediateStates?: any[]

  // Agent/Tool specific
  agentId?: string
  toolName?: string
  toolVersion?: string

  // Metrics
  metrics?: NodeExecutionMetrics

  // Error information
  error?: NodeError

  // Configuration
  config?: Record<string, any>

  // Dependencies
  dependencies?: string[]
  dependents?: string[]

  // Custom metadata
  metadata?: Record<string, any>
}

interface NodeDetailsProps {
  node: NodeDetails | null
  onClose?: () => void
  onRetry?: (nodeId: string) => void
  onEdit?: (nodeId: string, config: any) => void
  className?: string
}

const statusIcons = {
  pending: Clock,
  running: Activity,
  completed: CheckCircle,
  failed: XCircle,
  skipped: AlertTriangle
}

const statusColors = {
  pending: 'text-yellow-500 bg-yellow-50 border-yellow-200',
  running: 'text-blue-500 bg-blue-50 border-blue-200',
  completed: 'text-green-500 bg-green-50 border-green-200',
  failed: 'text-red-500 bg-red-50 border-red-200',
  skipped: 'text-gray-500 bg-gray-50 border-gray-200'
}

const typeIcons = {
  start: Activity,
  end: Activity,
  condition: AlertTriangle,
  action: Code,
  agent: User,
  tool: Database
}

function JsonViewer({ data, title }: { data: any; title: string }) {
  const [isExpanded, setIsExpanded] = useState(false)

  const copyToClipboard = () => {
    navigator.clipboard.writeText(JSON.stringify(data, null, 2))
  }

  const downloadJson = () => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${title.toLowerCase().replace(/\s+/g, '-')}-${Date.now()}.json`
    link.click()
    URL.revokeObjectURL(url)
  }

  if (!data) {
    return (
      <div className="text-center py-4 text-gray-500">
        No {title.toLowerCase()} available
      </div>
    )
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <button
          onClick={() => setIsExpanded(!isExpanded)}
          className="flex items-center space-x-2 text-sm font-medium hover:text-blue-600"
        >
          {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          <span>{title}</span>
        </button>

        <div className="flex items-center space-x-1">
          <Button size="sm" variant="ghost" onClick={copyToClipboard} className="h-6 w-6 p-0">
            <Copy className="h-3 w-3" />
          </Button>
          <Button size="sm" variant="ghost" onClick={downloadJson} className="h-6 w-6 p-0">
            <Download className="h-3 w-3" />
          </Button>
        </div>
      </div>

      {isExpanded && (
        <pre className="bg-gray-50 p-3 rounded-lg text-xs overflow-auto max-h-60 font-mono">
          {JSON.stringify(data, null, 2)}
        </pre>
      )}
    </div>
  )
}

export function NodeDetails({ node, onClose, onRetry, onEdit, className }: NodeDetailsProps) {
  if (!node) {
    return (
      <Card className={cn("w-full", className)}>
        <CardContent className="p-8 text-center text-gray-500">
          <Activity className="h-12 w-12 mx-auto mb-4 opacity-50" />
          <p>Select a node to view details</p>
        </CardContent>
      </Card>
    )
  }

  const StatusIcon = statusIcons[node.status]
  const TypeIcon = typeIcons[node.type]

  const formatDuration = (ms: number) => {
    if (ms < 1000) return `${ms}ms`
    const seconds = ms / 1000
    if (seconds < 60) return `${seconds.toFixed(1)}s`
    const minutes = Math.floor(seconds / 60)
    const remainingSeconds = Math.floor(seconds % 60)
    return `${minutes}m ${remainingSeconds}s`
  }

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes}B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`
    return `${(bytes / 1024 / 1024).toFixed(1)}MB`
  }

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className={cn(
              "w-10 h-10 rounded-lg border-2 flex items-center justify-center",
              statusColors[node.status]
            )}>
              <TypeIcon className="h-5 w-5" />
            </div>

            <div>
              <CardTitle className="flex items-center space-x-2">
                <span>{node.name}</span>
                <Badge variant="outline" className="capitalize">
                  {node.type}
                </Badge>
              </CardTitle>
              {node.description && (
                <p className="text-sm text-gray-600 mt-1">{node.description}</p>
              )}
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <div className={cn(
              "flex items-center space-x-2 px-3 py-1 rounded-lg border",
              statusColors[node.status]
            )}>
              <StatusIcon className="h-4 w-4" />
              <span className="text-sm font-medium capitalize">{node.status}</span>
            </div>

            {onClose && (
              <Button size="sm" variant="outline" onClick={onClose}>
                ✕
              </Button>
            )}
          </div>
        </div>

        {/* Action buttons */}
        {(node.status === 'failed' || node.status === 'completed') && (
          <div className="flex items-center space-x-2 pt-2">
            {onRetry && node.status === 'failed' && (
              <Button size="sm" variant="outline" onClick={() => onRetry(node.id)}>
                Retry Node
              </Button>
            )}
            {onEdit && (
              <Button size="sm" variant="outline" onClick={() => onEdit(node.id, node.config)}>
                Edit Config
              </Button>
            )}
          </div>
        )}
      </CardHeader>

      <CardContent>
        <Tabs defaultValue="overview" className="w-full">
          <TabsList className="grid w-full grid-cols-5">
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="execution">Execution</TabsTrigger>
            <TabsTrigger value="data">Data</TabsTrigger>
            <TabsTrigger value="config">Config</TabsTrigger>
            <TabsTrigger value="metrics">Metrics</TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="space-y-4 mt-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <h4 className="font-medium mb-2">Basic Information</h4>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-gray-600">Node ID:</span>
                    <code className="bg-gray-100 px-1 rounded">{node.id}</code>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-gray-600">Type:</span>
                    <span className="capitalize">{node.type}</span>
                  </div>
                  {node.agentId && (
                    <div className="flex justify-between">
                      <span className="text-gray-600">Agent:</span>
                      <span>{node.agentId}</span>
                    </div>
                  )}
                  {node.toolName && (
                    <div className="flex justify-between">
                      <span className="text-gray-600">Tool:</span>
                      <span>{node.toolName} {node.toolVersion && `v${node.toolVersion}`}</span>
                    </div>
                  )}
                </div>
              </div>

              <div>
                <h4 className="font-medium mb-2">Dependencies</h4>
                <div className="space-y-2 text-sm">
                  {node.dependencies && node.dependencies.length > 0 ? (
                    <div>
                      <span className="text-gray-600 block mb-1">Depends on:</span>
                      <div className="space-y-1">
                        {node.dependencies.map(dep => (
                          <Badge key={dep} variant="outline" className="text-xs">
                            {dep}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <span className="text-gray-500 italic">No dependencies</span>
                  )}

                  {node.dependents && node.dependents.length > 0 && (
                    <div className="mt-3">
                      <span className="text-gray-600 block mb-1">Required by:</span>
                      <div className="space-y-1">
                        {node.dependents.map(dep => (
                          <Badge key={dep} variant="outline" className="text-xs">
                            {dep}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {node.error && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                <h4 className="font-medium text-red-800 mb-2 flex items-center">
                  <XCircle className="h-4 w-4 mr-2" />
                  Error Details
                </h4>
                <div className="text-sm space-y-2">
                  <div>
                    <span className="font-medium">Type:</span> {node.error.type}
                  </div>
                  <div>
                    <span className="font-medium">Message:</span> {node.error.message}
                  </div>
                  {node.error.retryCount && (
                    <div>
                      <span className="font-medium">Retry Count:</span> {node.error.retryCount}
                    </div>
                  )}
                  {node.error.stackTrace && (
                    <details className="mt-2">
                      <summary className="cursor-pointer font-medium">Stack Trace</summary>
                      <pre className="mt-2 text-xs bg-white p-2 rounded border overflow-auto">
                        {node.error.stackTrace}
                      </pre>
                    </details>
                  )}
                </div>
              </div>
            )}
          </TabsContent>

          <TabsContent value="execution" className="space-y-4 mt-4">
            {node.metrics ? (
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <h4 className="font-medium mb-2">Timing</h4>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-gray-600">Start Time:</span>
                      <span>{new Date(node.metrics.startTime).toLocaleString()}</span>
                    </div>
                    {node.metrics.endTime && (
                      <div className="flex justify-between">
                        <span className="text-gray-600">End Time:</span>
                        <span>{new Date(node.metrics.endTime).toLocaleString()}</span>
                      </div>
                    )}
                    <div className="flex justify-between">
                      <span className="text-gray-600">Duration:</span>
                      <span className="font-mono">{formatDuration(node.metrics.executionTime)}</span>
                    </div>
                    {node.metrics.cpuTime && (
                      <div className="flex justify-between">
                        <span className="text-gray-600">CPU Time:</span>
                        <span className="font-mono">{formatDuration(node.metrics.cpuTime)}</span>
                      </div>
                    )}
                  </div>
                </div>

                <div>
                  <h4 className="font-medium mb-2">Resources</h4>
                  <div className="space-y-2 text-sm">
                    {node.metrics.memoryUsed && (
                      <div className="flex justify-between">
                        <span className="text-gray-600">Memory Used:</span>
                        <span className="font-mono">{formatBytes(node.metrics.memoryUsed)}</span>
                      </div>
                    )}
                    {node.metrics.peakMemory && (
                      <div className="flex justify-between">
                        <span className="text-gray-600">Peak Memory:</span>
                        <span className="font-mono">{formatBytes(node.metrics.peakMemory)}</span>
                      </div>
                    )}
                    {node.metrics.apiCalls && (
                      <div className="flex justify-between">
                        <span className="text-gray-600">API Calls:</span>
                        <span>{node.metrics.apiCalls}</span>
                      </div>
                    )}
                    {node.metrics.dbQueries && (
                      <div className="flex justify-between">
                        <span className="text-gray-600">DB Queries:</span>
                        <span>{node.metrics.dbQueries}</span>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500">
                No execution metrics available
              </div>
            )}

            {node.intermediateStates && node.intermediateStates.length > 0 && (
              <div>
                <h4 className="font-medium mb-2">Intermediate States</h4>
                <div className="space-y-2">
                  {node.intermediateStates.map((state, index) => (
                    <div key={index} className="bg-gray-50 p-3 rounded border">
                      <span className="text-xs font-medium text-gray-600">Step {index + 1}</span>
                      <pre className="text-xs mt-1 overflow-auto max-h-32">
                        {JSON.stringify(state, null, 2)}
                      </pre>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </TabsContent>

          <TabsContent value="data" className="space-y-4 mt-4">
            <JsonViewer data={node.input} title="Input Data" />
            <JsonViewer data={node.output} title="Output Data" />
          </TabsContent>

          <TabsContent value="config" className="space-y-4 mt-4">
            <JsonViewer data={node.config} title="Node Configuration" />
            {node.metadata && (
              <JsonViewer data={node.metadata} title="Metadata" />
            )}
          </TabsContent>

          <TabsContent value="metrics" className="space-y-4 mt-4">
            {node.metrics ? (
              <div className="space-y-4">
                {/* Performance metrics */}
                <div>
                  <h4 className="font-medium mb-2">Performance Metrics</h4>
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div className="text-center p-3 bg-blue-50 rounded-lg">
                      <div className="text-2xl font-bold text-blue-600">
                        {formatDuration(node.metrics.executionTime)}
                      </div>
                      <div className="text-xs text-gray-600">Execution Time</div>
                    </div>

                    {node.metrics.memoryUsed && (
                      <div className="text-center p-3 bg-green-50 rounded-lg">
                        <div className="text-2xl font-bold text-green-600">
                          {formatBytes(node.metrics.memoryUsed)}
                        </div>
                        <div className="text-xs text-gray-600">Memory Used</div>
                      </div>
                    )}

                    {node.metrics.apiCalls && (
                      <div className="text-center p-3 bg-orange-50 rounded-lg">
                        <div className="text-2xl font-bold text-orange-600">
                          {node.metrics.apiCalls}
                        </div>
                        <div className="text-xs text-gray-600">API Calls</div>
                      </div>
                    )}

                    {node.metrics.cacheHits !== undefined && (
                      <div className="text-center p-3 bg-purple-50 rounded-lg">
                        <div className="text-2xl font-bold text-purple-600">
                          {Math.round((node.metrics.cacheHits / (node.metrics.cacheHits + (node.metrics.cacheMisses || 0))) * 100)}%
                        </div>
                        <div className="text-xs text-gray-600">Cache Hit Rate</div>
                      </div>
                    )}
                  </div>
                </div>

                {/* Raw metrics */}
                <JsonViewer data={node.metrics} title="Raw Metrics Data" />
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500">
                <Cpu className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>No metrics data available</p>
              </div>
            )}
          </TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  )
}