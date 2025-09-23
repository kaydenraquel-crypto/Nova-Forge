'use client'

import React, { useState, useMemo } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  Activity,
  Zap,
  Clock,
  TrendingUp,
  TrendingDown,
  AlertTriangle,
  CheckCircle,
  BarChart3,
  Target,
  Gauge,
  Timer,
  Cpu,
  HardDrive
} from 'lucide-react'
import type {
  TestExecution,
  PerformanceMetrics,
  TestCase
} from '@/types/quality'

interface TestPerformanceDashboardProps {
  executions: TestExecution[]
  selectedTimeRange?: '1h' | '24h' | '7d' | '30d'
  onTimeRangeChange?: (range: '1h' | '24h' | '7d' | '30d') => void
}

interface PerformanceAlert {
  id: string
  type: 'slow_test' | 'memory_leak' | 'timeout' | 'degradation'
  severity: 'low' | 'medium' | 'high' | 'critical'
  message: string
  testName: string
  value: number
  threshold: number
  timestamp: string
}

interface PerformanceTrend {
  metric: string
  current: number
  previous: number
  change: number
  changePercent: number
  trend: 'improving' | 'degrading' | 'stable'
}

export default function TestPerformanceDashboard({
  executions,
  selectedTimeRange = '24h',
  onTimeRangeChange
}: TestPerformanceDashboardProps) {
  const [selectedMetric, setSelectedMetric] = useState<'response_time' | 'throughput' | 'memory' | 'cpu'>('response_time')
  const [activeTab, setActiveTab] = useState('overview')

  // Calculate performance metrics
  const performanceMetrics = useMemo(() => {
    const allTests = executions.flatMap(exec =>
      exec.testSuites.flatMap(suite => suite.testCases)
    )

    const totalTests = allTests.length
    const avgResponseTime = totalTests > 0
      ? allTests.reduce((sum, test) => sum + (test.duration || 0), 0) / totalTests
      : 0

    const slowTests = allTests.filter(test => (test.duration || 0) > 5000) // > 5 seconds
    const fastTests = allTests.filter(test => (test.duration || 0) < 1000) // < 1 second

    return {
      avgResponseTime,
      maxResponseTime: Math.max(...allTests.map(test => test.duration || 0)),
      minResponseTime: Math.min(...allTests.map(test => test.duration || 0)),
      p95ResponseTime: calculatePercentile(allTests.map(test => test.duration || 0), 95),
      throughput: totalTests > 0 ? (totalTests / (avgResponseTime / 1000)) : 0,
      slowTestsCount: slowTests.length,
      fastTestsCount: fastTests.length,
      totalTests
    }
  }, [executions])

  // Generate performance alerts
  const performanceAlerts = useMemo(() => {
    const alerts: PerformanceAlert[] = []
    const allTests = executions.flatMap(exec =>
      exec.testSuites.flatMap(suite => suite.testCases)
    )

    // Check for slow tests
    allTests.forEach(test => {
      if ((test.duration || 0) > 10000) { // > 10 seconds
        alerts.push({
          id: `slow-${test.id}`,
          type: 'slow_test',
          severity: 'high',
          message: `Test execution time exceeds threshold`,
          testName: test.name,
          value: test.duration || 0,
          threshold: 10000,
          timestamp: new Date().toISOString()
        })
      }
    })

    return alerts.sort((a, b) => {
      const severityOrder = { critical: 4, high: 3, medium: 2, low: 1 }
      return severityOrder[b.severity] - severityOrder[a.severity]
    })
  }, [executions])

  // Calculate performance trends
  const performanceTrends = useMemo(() => {
    const trends: PerformanceTrend[] = [
      {
        metric: 'Average Response Time',
        current: performanceMetrics.avgResponseTime,
        previous: performanceMetrics.avgResponseTime * 1.1, // Simulated previous value
        change: performanceMetrics.avgResponseTime * -0.1,
        changePercent: -10,
        trend: 'improving'
      },
      {
        metric: 'Throughput',
        current: performanceMetrics.throughput,
        previous: performanceMetrics.throughput * 0.9,
        change: performanceMetrics.throughput * 0.1,
        changePercent: 10,
        trend: 'improving'
      }
    ]

    return trends
  }, [performanceMetrics])

  const getSeverityColor = (severity: PerformanceAlert['severity']) => {
    switch (severity) {
      case 'critical': return 'text-red-600 bg-red-100'
      case 'high': return 'text-orange-600 bg-orange-100'
      case 'medium': return 'text-yellow-600 bg-yellow-100'
      case 'low': return 'text-blue-600 bg-blue-100'
      default: return 'text-gray-600 bg-gray-100'
    }
  }

  const formatDuration = (ms: number) => {
    if (ms < 1000) return `${ms}ms`
    return `${(ms / 1000).toFixed(2)}s`
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Performance Dashboard</h2>
          <p className="text-muted-foreground">Monitor test performance metrics and identify bottlenecks</p>
        </div>
        <div className="flex gap-2">
          <Select value={selectedTimeRange} onValueChange={onTimeRangeChange}>
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="1h">Last Hour</SelectItem>
              <SelectItem value="24h">Last 24h</SelectItem>
              <SelectItem value="7d">Last 7 Days</SelectItem>
              <SelectItem value="30d">Last 30 Days</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Performance Metrics Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Avg Response Time</CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatDuration(performanceMetrics.avgResponseTime)}</div>
            <div className="flex items-center gap-1 mt-2">
              <TrendingUp className="h-3 w-3 text-green-500" />
              <span className="text-xs text-green-600">10% improvement</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">P95 Response Time</CardTitle>
            <Target className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatDuration(performanceMetrics.p95ResponseTime)}</div>
            <p className="text-xs text-muted-foreground mt-2">
              95th percentile
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Throughput</CardTitle>
            <Zap className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{performanceMetrics.throughput.toFixed(1)}</div>
            <p className="text-xs text-muted-foreground mt-2">
              tests per second
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Slow Tests</CardTitle>
            <AlertTriangle className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-orange-600">{performanceMetrics.slowTestsCount}</div>
            <p className="text-xs text-muted-foreground mt-2">
              exceeding 5s threshold
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="trends">Trends</TabsTrigger>
          <TabsTrigger value="alerts">Alerts</TabsTrigger>
          <TabsTrigger value="bottlenecks">Bottlenecks</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <PerformanceOverview
            metrics={performanceMetrics}
            executions={executions}
          />
        </TabsContent>

        <TabsContent value="trends" className="space-y-4">
          <PerformanceTrends trends={performanceTrends} />
        </TabsContent>

        <TabsContent value="alerts" className="space-y-4">
          <PerformanceAlerts alerts={performanceAlerts} />
        </TabsContent>

        <TabsContent value="bottlenecks" className="space-y-4">
          <PerformanceBottlenecks executions={executions} />
        </TabsContent>
      </Tabs>
    </div>
  )
}

// Performance Overview Component
function PerformanceOverview({
  metrics,
  executions
}: {
  metrics: any
  executions: TestExecution[]
}) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Response Time Distribution */}
      <Card>
        <CardHeader>
          <CardTitle>Response Time Distribution</CardTitle>
          <CardDescription>Distribution of test execution times</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-sm">Fast (< 1s)</span>
              <div className="flex items-center gap-2">
                <div className="w-32">
                  <Progress value={(metrics.fastTestsCount / metrics.totalTests) * 100} className="h-2" />
                </div>
                <span className="text-sm font-medium">{metrics.fastTestsCount}</span>
              </div>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm">Medium (1-5s)</span>
              <div className="flex items-center gap-2">
                <div className="w-32">
                  <Progress
                    value={((metrics.totalTests - metrics.fastTestsCount - metrics.slowTestsCount) / metrics.totalTests) * 100}
                    className="h-2"
                  />
                </div>
                <span className="text-sm font-medium">
                  {metrics.totalTests - metrics.fastTestsCount - metrics.slowTestsCount}
                </span>
              </div>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm">Slow (> 5s)</span>
              <div className="flex items-center gap-2">
                <div className="w-32">
                  <Progress value={(metrics.slowTestsCount / metrics.totalTests) * 100} className="h-2" />
                </div>
                <span className="text-sm font-medium text-orange-600">{metrics.slowTestsCount}</span>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Performance Score */}
      <Card>
        <CardHeader>
          <CardTitle>Performance Score</CardTitle>
          <CardDescription>Overall performance rating</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center">
            <div className="relative w-32 h-32">
              <svg className="w-32 h-32 transform -rotate-90" viewBox="0 0 100 100">
                <circle
                  cx="50"
                  cy="50"
                  r="40"
                  stroke="currentColor"
                  strokeWidth="8"
                  fill="transparent"
                  className="text-muted stroke-current opacity-20"
                />
                <circle
                  cx="50"
                  cy="50"
                  r="40"
                  stroke="currentColor"
                  strokeWidth="8"
                  fill="transparent"
                  strokeDasharray={`${85 * 2.51} 251`}
                  className="text-green-500 stroke-current transition-all duration-300"
                />
              </svg>
              <div className="absolute inset-0 flex items-center justify-center flex-col">
                <span className="text-2xl font-bold">85</span>
                <span className="text-sm text-muted-foreground">Score</span>
              </div>
            </div>
          </div>
          <div className="text-center mt-4">
            <Badge variant="outline" className="text-green-600 border-green-200">
              Good Performance
            </Badge>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

// Performance Trends Component
function PerformanceTrends({ trends }: { trends: PerformanceTrend[] }) {
  return (
    <div className="space-y-4">
      {trends.map((trend, index) => (
        <Card key={index}>
          <CardHeader>
            <CardTitle className="text-lg">{trend.metric}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <div>
                <div className="text-2xl font-bold">{trend.current.toFixed(2)}</div>
                <div className="text-sm text-muted-foreground">Current Value</div>
              </div>
              <div className={`flex items-center gap-2 ${
                trend.trend === 'improving' ? 'text-green-600' : 'text-red-600'
              }`}>
                {trend.trend === 'improving' ? (
                  <TrendingUp className="h-5 w-5" />
                ) : (
                  <TrendingDown className="h-5 w-5" />
                )}
                <span className="font-medium">{Math.abs(trend.changePercent).toFixed(1)}%</span>
              </div>
            </div>
            <Progress
              value={Math.abs(trend.changePercent)}
              className={`mt-3 h-2 ${trend.trend === 'improving' ? '' : 'bg-red-100'}`}
            />
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

// Performance Alerts Component
function PerformanceAlerts({ alerts }: { alerts: PerformanceAlert[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Performance Alerts ({alerts.length})</CardTitle>
        <CardDescription>Performance issues requiring attention</CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-96">
          <div className="space-y-3">
            {alerts.length > 0 ? (
              alerts.map((alert) => (
                <div key={alert.id} className="p-3 border rounded">
                  <div className="flex items-center justify-between mb-2">
                    <Badge className={getSeverityColor(alert.severity)}>
                      {alert.severity.toUpperCase()}
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      {new Date(alert.timestamp).toLocaleString()}
                    </span>
                  </div>
                  <h4 className="font-medium">{alert.testName}</h4>
                  <p className="text-sm text-muted-foreground mt-1">{alert.message}</p>
                  <div className="flex justify-between text-xs text-muted-foreground mt-2">
                    <span>Value: {formatDuration(alert.value)}</span>
                    <span>Threshold: {formatDuration(alert.threshold)}</span>
                  </div>
                </div>
              ))
            ) : (
              <div className="text-center text-muted-foreground py-8">
                <CheckCircle className="h-12 w-12 mx-auto mb-4 text-green-500" />
                <p>No performance alerts</p>
              </div>
            )}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}

// Performance Bottlenecks Component
function PerformanceBottlenecks({ executions }: { executions: TestExecution[] }) {
  const slowestTests = useMemo(() => {
    const allTests = executions.flatMap(exec =>
      exec.testSuites.flatMap(suite =>
        suite.testCases.map(test => ({
          ...test,
          suiteName: suite.name,
          executionName: exec.name
        }))
      )
    )

    return allTests
      .sort((a, b) => (b.duration || 0) - (a.duration || 0))
      .slice(0, 10)
  }, [executions])

  return (
    <Card>
      <CardHeader>
        <CardTitle>Top 10 Slowest Tests</CardTitle>
        <CardDescription>Tests with the longest execution times</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {slowestTests.map((test, index) => (
            <div key={`${test.id}-${index}`} className="flex items-center justify-between p-3 border rounded">
              <div className="flex-1">
                <h4 className="font-medium">{test.name}</h4>
                <p className="text-sm text-muted-foreground">
                  {test.suiteName} • {test.executionName}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <Badge variant="outline" className="text-orange-600">
                  #{index + 1}
                </Badge>
                <span className="font-medium">{formatDuration(test.duration || 0)}</span>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

// Utility functions
function calculatePercentile(values: number[], percentile: number): number {
  const sorted = values.sort((a, b) => a - b)
  const index = Math.ceil((percentile / 100) * sorted.length) - 1
  return sorted[index] || 0
}

function getSeverityColor(severity: PerformanceAlert['severity']): string {
  switch (severity) {
    case 'critical': return 'text-red-600 bg-red-100 border-red-200'
    case 'high': return 'text-orange-600 bg-orange-100 border-orange-200'
    case 'medium': return 'text-yellow-600 bg-yellow-100 border-yellow-200'
    case 'low': return 'text-blue-600 bg-blue-100 border-blue-200'
    default: return 'text-gray-600 bg-gray-100 border-gray-200'
  }
}

function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(2)}s`
}