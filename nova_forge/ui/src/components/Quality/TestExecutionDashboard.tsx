'use client'

import React, { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  Play,
  Pause,
  Square,
  RotateCcw,
  Search,
  Filter,
  TrendingUp,
  AlertTriangle,
  CheckCircle,
  XCircle,
  Clock,
  BarChart3
} from 'lucide-react'
import type {
  TestExecution,
  TestSuite,
  TestCase,
  TestStatus,
  TestType,
  TestFilters,
  TestStatistics
} from '@/types/quality'

interface TestExecutionDashboardProps {
  executions: TestExecution[]
  onExecutionStart: (configId: string) => void
  onExecutionStop: (executionId: string) => void
  onExecutionRetry: (executionId: string) => void
  loading?: boolean
}

export default function TestExecutionDashboard({
  executions,
  onExecutionStart,
  onExecutionStop,
  onExecutionRetry,
  loading = false
}: TestExecutionDashboardProps) {
  const [filters, setFilters] = useState<TestFilters>({
    search: '',
    status: [],
    type: [],
    severity: [],
    environment: [],
    dateRange: {},
    duration: {},
    tags: []
  })

  const [selectedExecution, setSelectedExecution] = useState<TestExecution | null>(null)
  const [activeTab, setActiveTab] = useState('overview')

  // Real-time updates effect
  useEffect(() => {
    // WebSocket connection for real-time updates would be implemented here
    // This is a placeholder for the real-time functionality
  }, [])

  // Filter executions based on current filters
  const filteredExecutions = executions.filter(execution => {
    if (filters.search && !execution.name.toLowerCase().includes(filters.search.toLowerCase())) {
      return false
    }
    if (filters.status.length > 0 && !filters.status.includes(execution.status)) {
      return false
    }
    // Add more filter logic as needed
    return true
  })

  // Calculate statistics
  const statistics: TestStatistics = {
    total: filteredExecutions.length,
    byStatus: filteredExecutions.reduce((acc, exec) => {
      acc[exec.status] = (acc[exec.status] || 0) + 1
      return acc
    }, {} as Record<TestStatus, number>),
    byType: {},
    bySeverity: {},
    passRate: filteredExecutions.length > 0
      ? (filteredExecutions.reduce((sum, exec) => sum + exec.passedTests, 0) /
         filteredExecutions.reduce((sum, exec) => sum + exec.totalTests, 0)) * 100
      : 0,
    avgDuration: filteredExecutions.length > 0
      ? filteredExecutions.reduce((sum, exec) => sum + (exec.duration || 0), 0) / filteredExecutions.length
      : 0,
    totalDuration: filteredExecutions.reduce((sum, exec) => sum + (exec.duration || 0), 0)
  }

  const getStatusIcon = (status: TestStatus) => {
    switch (status) {
      case 'passed': return <CheckCircle className="h-4 w-4 text-green-500" />
      case 'failed': return <XCircle className="h-4 w-4 text-red-500" />
      case 'running': return <Play className="h-4 w-4 text-blue-500 animate-pulse" />
      case 'pending': return <Clock className="h-4 w-4 text-yellow-500" />
      case 'aborted': return <Square className="h-4 w-4 text-gray-500" />
      case 'skipped': return <AlertTriangle className="h-4 w-4 text-orange-500" />
      default: return <Clock className="h-4 w-4 text-gray-500" />
    }
  }

  const getStatusColor = (status: TestStatus) => {
    switch (status) {
      case 'passed': return 'bg-green-500'
      case 'failed': return 'bg-red-500'
      case 'running': return 'bg-blue-500'
      case 'pending': return 'bg-yellow-500'
      case 'aborted': return 'bg-gray-500'
      case 'skipped': return 'bg-orange-500'
      default: return 'bg-gray-500'
    }
  }

  const formatDuration = (milliseconds: number) => {
    const seconds = Math.floor(milliseconds / 1000)
    const minutes = Math.floor(seconds / 60)
    const hours = Math.floor(minutes / 60)

    if (hours > 0) {
      return `${hours}h ${minutes % 60}m ${seconds % 60}s`
    } else if (minutes > 0) {
      return `${minutes}m ${seconds % 60}s`
    } else {
      return `${seconds}s`
    }
  }

  return (
    <div className="space-y-6">
      {/* Header with Actions */}
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold">Test Execution Dashboard</h1>
          <p className="text-muted-foreground">Monitor and manage test executions in real-time</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm">
            <Filter className="h-4 w-4 mr-2" />
            Filters
          </Button>
          <Button onClick={() => onExecutionStart('')}>
            <Play className="h-4 w-4 mr-2" />
            Run Tests
          </Button>
        </div>
      </div>

      {/* Statistics Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Executions</CardTitle>
            <BarChart3 className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{statistics.total}</div>
            <p className="text-xs text-muted-foreground">
              +12% from last hour
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Pass Rate</CardTitle>
            <TrendingUp className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{statistics.passRate.toFixed(1)}%</div>
            <Progress value={statistics.passRate} className="mt-2" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Avg Duration</CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatDuration(statistics.avgDuration)}</div>
            <p className="text-xs text-muted-foreground">
              -5% improvement
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Running Tests</CardTitle>
            <Play className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{statistics.byStatus.running || 0}</div>
            <p className="text-xs text-muted-foreground">
              Active executions
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Search and Filter Bar */}
      <div className="flex gap-4 items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search executions..."
            value={filters.search}
            onChange={(e) => setFilters(prev => ({ ...prev, search: e.target.value }))}
            className="pl-10"
          />
        </div>
        <Select
          value={filters.status[0] || 'all'}
          onValueChange={(value) => setFilters(prev => ({
            ...prev,
            status: value === 'all' ? [] : [value as TestStatus]
          }))}
        >
          <SelectTrigger className="w-40">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Statuses</SelectItem>
            <SelectItem value="running">Running</SelectItem>
            <SelectItem value="passed">Passed</SelectItem>
            <SelectItem value="failed">Failed</SelectItem>
            <SelectItem value="pending">Pending</SelectItem>
            <SelectItem value="aborted">Aborted</SelectItem>
            <SelectItem value="skipped">Skipped</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Main Content */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="executions">Executions</TabsTrigger>
          <TabsTrigger value="details">Details</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          {/* Execution Status Overview */}
          <Card>
            <CardHeader>
              <CardTitle>Execution Status Overview</CardTitle>
              <CardDescription>Real-time status of all test executions</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {Object.entries(statistics.byStatus).map(([status, count]) => (
                  <div key={status} className="flex items-center gap-3">
                    {getStatusIcon(status as TestStatus)}
                    <span className="capitalize">{status}</span>
                    <Badge variant="secondary">{count}</Badge>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="executions" className="space-y-4">
          {/* Executions List */}
          <Card>
            <CardHeader>
              <CardTitle>Test Executions</CardTitle>
              <CardDescription>All test executions with detailed status</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[600px]">
                <div className="space-y-3">
                  {filteredExecutions.map((execution) => (
                    <div
                      key={execution.id}
                      className={`p-4 border rounded-lg cursor-pointer transition-colors hover:bg-muted/50 ${
                        selectedExecution?.id === execution.id ? 'ring-2 ring-primary' : ''
                      }`}
                      onClick={() => setSelectedExecution(execution)}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          {getStatusIcon(execution.status)}
                          <div>
                            <h3 className="font-medium">{execution.name}</h3>
                            <p className="text-sm text-muted-foreground">
                              {execution.totalTests} tests • {execution.testSuites.length} suites
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-3">
                          <div className="text-right">
                            <p className="text-sm font-medium">
                              {execution.passedTests}/{execution.totalTests} passed
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {execution.duration ? formatDuration(execution.duration) : 'Running...'}
                            </p>
                          </div>
                          <div className="flex gap-1">
                            {execution.status === 'running' && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  onExecutionStop(execution.id)
                                }}
                              >
                                <Square className="h-3 w-3" />
                              </Button>
                            )}
                            {(execution.status === 'failed' || execution.status === 'aborted') && (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={(e) => {
                                  e.stopPropagation()
                                  onExecutionRetry(execution.id)
                                }}
                              >
                                <RotateCcw className="h-3 w-3" />
                              </Button>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* Progress Bar for Running Tests */}
                      {execution.status === 'running' && (
                        <div className="mt-3">
                          <Progress
                            value={(execution.passedTests + execution.failedTests) / execution.totalTests * 100}
                            className="h-2"
                          />
                          <p className="text-xs text-muted-foreground mt-1">
                            {execution.passedTests + execution.failedTests} of {execution.totalTests} completed
                          </p>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="details" className="space-y-4">
          {selectedExecution ? (
            <ExecutionDetails execution={selectedExecution} />
          ) : (
            <Card>
              <CardContent className="flex items-center justify-center h-40">
                <p className="text-muted-foreground">Select an execution to view details</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>
    </div>
  )
}

// Sub-component for execution details
function ExecutionDetails({ execution }: { execution: TestExecution }) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            {execution.name}
            <Badge variant={execution.status === 'passed' ? 'default' : 'destructive'}>
              {execution.status}
            </Badge>
          </CardTitle>
          <CardDescription>
            Execution details and test suite breakdown
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <p className="text-sm font-medium">Total Tests</p>
              <p className="text-2xl font-bold">{execution.totalTests}</p>
            </div>
            <div>
              <p className="text-sm font-medium">Passed</p>
              <p className="text-2xl font-bold text-green-600">{execution.passedTests}</p>
            </div>
            <div>
              <p className="text-sm font-medium">Failed</p>
              <p className="text-2xl font-bold text-red-600">{execution.failedTests}</p>
            </div>
            <div>
              <p className="text-sm font-medium">Duration</p>
              <p className="text-2xl font-bold">
                {execution.duration ? formatDuration(execution.duration) : 'N/A'}
              </p>
            </div>
          </div>

          <div>
            <h4 className="font-medium mb-2">Test Suites</h4>
            <div className="space-y-2">
              {execution.testSuites.map((suite) => (
                <div key={suite.id} className="flex items-center justify-between p-3 border rounded">
                  <div className="flex items-center gap-2">
                    {getStatusIcon(suite.status)}
                    <span>{suite.name}</span>
                  </div>
                  <div className="text-sm text-muted-foreground">
                    {suite.passedTests}/{suite.totalTests} passed
                  </div>
                </div>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function getStatusIcon(status: TestStatus) {
  switch (status) {
    case 'passed': return <CheckCircle className="h-4 w-4 text-green-500" />
    case 'failed': return <XCircle className="h-4 w-4 text-red-500" />
    case 'running': return <Play className="h-4 w-4 text-blue-500 animate-pulse" />
    case 'pending': return <Clock className="h-4 w-4 text-yellow-500" />
    case 'aborted': return <Square className="h-4 w-4 text-gray-500" />
    case 'skipped': return <AlertTriangle className="h-4 w-4 text-orange-500" />
    default: return <Clock className="h-4 w-4 text-gray-500" />
  }
}