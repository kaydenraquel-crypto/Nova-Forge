'use client'

import React, { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  Activity,
  CheckCircle,
  XCircle,
  Clock,
  Play,
  Pause,
  AlertTriangle,
  BarChart3,
  PieChart,
  TrendingUp
} from 'lucide-react'
import type {
  TestExecution,
  TestSuite,
  TestCase,
  TestStatus,
  TestType
} from '@/types/quality'

interface TestProgressVisualizerProps {
  execution: TestExecution
  realTimeUpdates?: boolean
}

interface ProgressMetrics {
  overall: number
  byType: Record<TestType, number>
  byStatus: Record<TestStatus, number>
  trend: { timestamp: string; completed: number; total: number }[]
}

export default function TestProgressVisualizer({
  execution,
  realTimeUpdates = true
}: TestProgressVisualizerProps) {
  const [metrics, setMetrics] = useState<ProgressMetrics>(() => calculateMetrics(execution))
  const [activeView, setActiveView] = useState<'circular' | 'linear' | 'tree'>('circular')

  useEffect(() => {
    setMetrics(calculateMetrics(execution))
  }, [execution])

  // Real-time updates simulation
  useEffect(() => {
    if (!realTimeUpdates) return

    const interval = setInterval(() => {
      setMetrics(prev => ({
        ...prev,
        trend: [
          ...prev.trend.slice(-9),
          {
            timestamp: new Date().toISOString(),
            completed: execution.passedTests + execution.failedTests,
            total: execution.totalTests
          }
        ]
      }))
    }, 5000)

    return () => clearInterval(interval)
  }, [execution, realTimeUpdates])

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Test Progress</h2>
          <p className="text-muted-foreground">Real-time execution progress and metrics</p>
        </div>
        <div className="flex gap-2">
          <Badge variant={execution.status === 'running' ? 'default' : 'secondary'}>
            {execution.status}
          </Badge>
        </div>
      </div>

      <Tabs value={activeView} onValueChange={(value) => setActiveView(value as any)} className="space-y-4">
        <TabsList>
          <TabsTrigger value="circular">Circular View</TabsTrigger>
          <TabsTrigger value="linear">Linear View</TabsTrigger>
          <TabsTrigger value="tree">Tree View</TabsTrigger>
        </TabsList>

        <TabsContent value="circular" className="space-y-4">
          <CircularProgressView execution={execution} metrics={metrics} />
        </TabsContent>

        <TabsContent value="linear" className="space-y-4">
          <LinearProgressView execution={execution} metrics={metrics} />
        </TabsContent>

        <TabsContent value="tree" className="space-y-4">
          <TreeProgressView execution={execution} />
        </TabsContent>
      </Tabs>
    </div>
  )
}

// Circular Progress View Component
function CircularProgressView({ execution, metrics }: { execution: TestExecution; metrics: ProgressMetrics }) {
  const getStatusColor = (status: TestStatus) => {
    switch (status) {
      case 'passed': return 'text-green-500'
      case 'failed': return 'text-red-500'
      case 'running': return 'text-blue-500'
      case 'pending': return 'text-yellow-500'
      case 'skipped': return 'text-orange-500'
      default: return 'text-gray-500'
    }
  }

  const completedPercentage = execution.totalTests > 0
    ? ((execution.passedTests + execution.failedTests + execution.skippedTests) / execution.totalTests) * 100
    : 0

  const passPercentage = execution.totalTests > 0
    ? (execution.passedTests / execution.totalTests) * 100
    : 0

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Overall Progress Circle */}
      <Card>
        <CardHeader>
          <CardTitle>Overall Progress</CardTitle>
          <CardDescription>Test execution completion status</CardDescription>
        </CardHeader>
        <CardContent className="flex items-center justify-center">
          <div className="relative w-48 h-48">
            {/* Background circle */}
            <svg className="w-48 h-48 transform -rotate-90" viewBox="0 0 100 100">
              <circle
                cx="50"
                cy="50"
                r="40"
                stroke="currentColor"
                strokeWidth="8"
                fill="transparent"
                className="text-muted stroke-current opacity-20"
              />
              {/* Progress circle */}
              <circle
                cx="50"
                cy="50"
                r="40"
                stroke="currentColor"
                strokeWidth="8"
                fill="transparent"
                strokeDasharray={`${completedPercentage * 2.51} 251`}
                className="text-primary stroke-current transition-all duration-300"
              />
            </svg>
            <div className="absolute inset-0 flex items-center justify-center flex-col">
              <span className="text-3xl font-bold">{Math.round(completedPercentage)}%</span>
              <span className="text-sm text-muted-foreground">Complete</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Status Breakdown */}
      <Card>
        <CardHeader>
          <CardTitle>Status Breakdown</CardTitle>
          <CardDescription>Distribution of test results</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <CheckCircle className="h-4 w-4 text-green-500" />
                <span>Passed</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-medium">{execution.passedTests}</span>
                <div className="w-24">
                  <Progress
                    value={passPercentage}
                    className="h-2"
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-red-500" />
                <span>Failed</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-medium">{execution.failedTests}</span>
                <div className="w-24">
                  <Progress
                    value={execution.totalTests > 0 ? (execution.failedTests / execution.totalTests) * 100 : 0}
                    className="h-2"
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-orange-500" />
                <span>Skipped</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-medium">{execution.skippedTests}</span>
                <div className="w-24">
                  <Progress
                    value={execution.totalTests > 0 ? (execution.skippedTests / execution.totalTests) * 100 : 0}
                    className="h-2"
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-yellow-500" />
                <span>Pending</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-medium">
                  {execution.totalTests - execution.passedTests - execution.failedTests - execution.skippedTests}
                </span>
                <div className="w-24">
                  <Progress
                    value={execution.totalTests > 0
                      ? ((execution.totalTests - execution.passedTests - execution.failedTests - execution.skippedTests) / execution.totalTests) * 100
                      : 0}
                    className="h-2"
                  />
                </div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Suite Progress */}
      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle>Suite Progress</CardTitle>
          <CardDescription>Individual test suite completion status</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {execution.testSuites.map((suite) => {
              const suiteProgress = suite.totalTests > 0
                ? ((suite.passedTests + suite.failedTests) / suite.totalTests) * 100
                : 0

              return (
                <div key={suite.id} className="p-4 border rounded-lg">
                  <div className="flex items-center justify-between mb-2">
                    <h4 className="font-medium truncate">{suite.name}</h4>
                    <Badge variant={suite.status === 'passed' ? 'default' : 'destructive'} className="text-xs">
                      {suite.status}
                    </Badge>
                  </div>
                  <Progress value={suiteProgress} className="mb-2 h-2" />
                  <div className="flex justify-between text-sm text-muted-foreground">
                    <span>{suite.passedTests + suite.failedTests}/{suite.totalTests}</span>
                    <span>{suite.duration ? formatDuration(suite.duration) : '...'}</span>
                  </div>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

// Linear Progress View Component
function LinearProgressView({ execution, metrics }: { execution: TestExecution; metrics: ProgressMetrics }) {
  return (
    <div className="space-y-6">
      {/* Overall Progress Bar */}
      <Card>
        <CardHeader>
          <CardTitle>Execution Timeline</CardTitle>
          <CardDescription>Linear progress of test execution</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="flex justify-between text-sm">
              <span>Progress: {execution.passedTests + execution.failedTests}/{execution.totalTests}</span>
              <span>{execution.duration ? formatDuration(execution.duration) : 'Running...'}</span>
            </div>
            <div className="relative">
              <Progress
                value={execution.totalTests > 0 ? ((execution.passedTests + execution.failedTests) / execution.totalTests) * 100 : 0}
                className="h-6"
              />
              <div className="absolute inset-0 flex items-center justify-center text-xs font-medium">
                {Math.round(execution.totalTests > 0 ? ((execution.passedTests + execution.failedTests) / execution.totalTests) * 100 : 0)}%
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Detailed Suite Progress */}
      <Card>
        <CardHeader>
          <CardTitle>Suite Details</CardTitle>
          <CardDescription>Detailed progress for each test suite</CardDescription>
        </CardHeader>
        <CardContent>
          <ScrollArea className="h-96">
            <div className="space-y-4">
              {execution.testSuites.map((suite, index) => (
                <div key={suite.id} className="space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium">Suite {index + 1}: {suite.name}</span>
                      <Badge variant={suite.status === 'passed' ? 'default' : 'destructive'} className="text-xs">
                        {suite.status}
                      </Badge>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {suite.passedTests}/{suite.totalTests} passed
                    </span>
                  </div>
                  <Progress
                    value={suite.totalTests > 0 ? (suite.passedTests / suite.totalTests) * 100 : 0}
                    className="h-3"
                  />

                  {/* Individual test cases */}
                  <div className="ml-4 space-y-1">
                    {suite.testCases.slice(0, 5).map((testCase) => (
                      <div key={testCase.id} className="flex items-center gap-2 text-xs">
                        {getStatusIcon(testCase.status)}
                        <span className="truncate">{testCase.name}</span>
                        <span className="text-muted-foreground ml-auto">
                          {testCase.duration ? `${testCase.duration}ms` : ''}
                        </span>
                      </div>
                    ))}
                    {suite.testCases.length > 5 && (
                      <div className="text-xs text-muted-foreground ml-6">
                        +{suite.testCases.length - 5} more tests...
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </ScrollArea>
        </CardContent>
      </Card>
    </div>
  )
}

// Tree Progress View Component
function TreeProgressView({ execution }: { execution: TestExecution }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Hierarchical View</CardTitle>
        <CardDescription>Tree structure of test execution</CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-96">
          <div className="space-y-2">
            <div className="flex items-center gap-2 font-medium">
              {getStatusIcon(execution.status)}
              <span>{execution.name}</span>
              <Badge variant="outline" className="ml-auto">
                {execution.passedTests + execution.failedTests}/{execution.totalTests}
              </Badge>
            </div>

            <div className="ml-4 space-y-1">
              {execution.testSuites.map((suite) => (
                <div key={suite.id} className="space-y-1">
                  <div className="flex items-center gap-2">
                    {getStatusIcon(suite.status)}
                    <span className="text-sm">{suite.name}</span>
                    <Badge variant="outline" className="ml-auto text-xs">
                      {suite.passedTests}/{suite.totalTests}
                    </Badge>
                  </div>

                  <div className="ml-6 space-y-1">
                    {suite.testCases.map((testCase) => (
                      <div key={testCase.id} className="flex items-center gap-2 text-xs">
                        {getStatusIcon(testCase.status)}
                        <span className="truncate">{testCase.name}</span>
                        {testCase.duration && (
                          <span className="text-muted-foreground ml-auto">
                            {testCase.duration}ms
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}

// Utility functions
function calculateMetrics(execution: TestExecution): ProgressMetrics {
  const byStatus = execution.testSuites.reduce((acc, suite) => {
    suite.testCases.forEach(test => {
      acc[test.status] = (acc[test.status] || 0) + 1
    })
    return acc
  }, {} as Record<TestStatus, number>)

  const byType = execution.testSuites.reduce((acc, suite) => {
    acc[suite.type] = (acc[suite.type] || 0) + suite.totalTests
    return acc
  }, {} as Record<TestType, number>)

  return {
    overall: execution.totalTests > 0 ? ((execution.passedTests + execution.failedTests) / execution.totalTests) * 100 : 0,
    byType,
    byStatus,
    trend: [
      {
        timestamp: execution.startTime,
        completed: execution.passedTests + execution.failedTests,
        total: execution.totalTests
      }
    ]
  }
}

function getStatusIcon(status: TestStatus) {
  switch (status) {
    case 'passed': return <CheckCircle className="h-3 w-3 text-green-500" />
    case 'failed': return <XCircle className="h-3 w-3 text-red-500" />
    case 'running': return <Play className="h-3 w-3 text-blue-500 animate-pulse" />
    case 'pending': return <Clock className="h-3 w-3 text-yellow-500" />
    case 'aborted': return <Pause className="h-3 w-3 text-gray-500" />
    case 'skipped': return <AlertTriangle className="h-3 w-3 text-orange-500" />
    default: return <Clock className="h-3 w-3 text-gray-500" />
  }
}

function formatDuration(milliseconds: number): string {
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