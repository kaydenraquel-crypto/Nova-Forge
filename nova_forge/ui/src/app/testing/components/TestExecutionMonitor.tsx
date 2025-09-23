"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  Play,
  Pause,
  Square,
  CheckCircle,
  XCircle,
  Clock,
  AlertTriangle,
  RefreshCw,
  Download,
  Filter,
  Search
} from "lucide-react"

interface TestExecution {
  id: string
  name: string
  suite: string
  status: "running" | "passed" | "failed" | "pending" | "cancelled"
  startTime: string
  endTime?: string
  duration?: number
  progress: number
  tests: TestCase[]
  logs: LogEntry[]
  metrics: TestMetrics
}

interface TestCase {
  id: string
  name: string
  status: "running" | "passed" | "failed" | "skipped" | "pending"
  duration?: number
  error?: string
  assertions: {
    total: number
    passed: number
    failed: number
  }
}

interface LogEntry {
  id: string
  timestamp: string
  level: "info" | "warn" | "error" | "debug"
  message: string
  source?: string
}

interface TestMetrics {
  totalTests: number
  passedTests: number
  failedTests: number
  skippedTests: number
  coverage: number
  assertionsPassed: number
  assertionsFailed: number
}

const mockTestExecutions: TestExecution[] = [
  {
    id: "exec-1",
    name: "Unit Tests - Core Services",
    suite: "core-unit-tests",
    status: "running",
    startTime: "2025-01-15T10:30:00Z",
    progress: 65,
    tests: [
      {
        id: "test-1",
        name: "should authenticate user correctly",
        status: "passed",
        duration: 120,
        assertions: { total: 5, passed: 5, failed: 0 }
      },
      {
        id: "test-2",
        name: "should handle invalid credentials",
        status: "passed",
        duration: 95,
        assertions: { total: 3, passed: 3, failed: 0 }
      },
      {
        id: "test-3",
        name: "should validate input parameters",
        status: "running",
        assertions: { total: 4, passed: 2, failed: 0 }
      },
      {
        id: "test-4",
        name: "should process data transformation",
        status: "pending",
        assertions: { total: 8, passed: 0, failed: 0 }
      }
    ],
    logs: [
      {
        id: "log-1",
        timestamp: "2025-01-15T10:30:15Z",
        level: "info",
        message: "Starting test execution for core-unit-tests",
        source: "test-runner"
      },
      {
        id: "log-2",
        timestamp: "2025-01-15T10:31:20Z",
        level: "info",
        message: "Test 'should authenticate user correctly' passed in 120ms",
        source: "auth-service"
      },
      {
        id: "log-3",
        timestamp: "2025-01-15T10:32:05Z",
        level: "warn",
        message: "Slow query detected in database test",
        source: "db-service"
      }
    ],
    metrics: {
      totalTests: 15,
      passedTests: 8,
      failedTests: 0,
      skippedTests: 1,
      coverage: 78.5,
      assertionsPassed: 45,
      assertionsFailed: 2
    }
  },
  {
    id: "exec-2",
    name: "Integration Tests - API Endpoints",
    suite: "api-integration-tests",
    status: "failed",
    startTime: "2025-01-15T09:45:00Z",
    endTime: "2025-01-15T09:52:30Z",
    duration: 450000,
    progress: 100,
    tests: [
      {
        id: "test-5",
        name: "should create user via API",
        status: "passed",
        duration: 340,
        assertions: { total: 6, passed: 6, failed: 0 }
      },
      {
        id: "test-6",
        name: "should handle rate limiting",
        status: "failed",
        duration: 1200,
        error: "Expected status 429, got 500",
        assertions: { total: 4, passed: 2, failed: 2 }
      }
    ],
    logs: [
      {
        id: "log-4",
        timestamp: "2025-01-15T09:51:45Z",
        level: "error",
        message: "Test 'should handle rate limiting' failed: Expected status 429, got 500",
        source: "api-test"
      }
    ],
    metrics: {
      totalTests: 12,
      passedTests: 10,
      failedTests: 2,
      skippedTests: 0,
      coverage: 85.2,
      assertionsPassed: 58,
      assertionsFailed: 4
    }
  }
]

const getStatusIcon = (status: TestExecution["status"] | TestCase["status"]) => {
  switch (status) {
    case "running":
      return <RefreshCw className="h-4 w-4 text-blue-500 animate-spin" />
    case "passed":
      return <CheckCircle className="h-4 w-4 text-green-500" />
    case "failed":
      return <XCircle className="h-4 w-4 text-red-500" />
    case "pending":
      return <Clock className="h-4 w-4 text-yellow-500" />
    case "cancelled":
      return <Square className="h-4 w-4 text-gray-500" />
    case "skipped":
      return <AlertTriangle className="h-4 w-4 text-orange-500" />
    default:
      return <Clock className="h-4 w-4 text-gray-500" />
  }
}

const getStatusBadge = (status: TestExecution["status"] | TestCase["status"]) => {
  const variants = {
    running: "default",
    passed: "default",
    failed: "destructive",
    pending: "secondary",
    cancelled: "outline",
    skipped: "secondary"
  } as const

  return (
    <Badge variant={variants[status]} className="capitalize">
      {status}
    </Badge>
  )
}

const formatDuration = (ms?: number) => {
  if (!ms) return "N/A"
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(2)}s`
}

const getLevelColor = (level: LogEntry["level"]) => {
  switch (level) {
    case "error":
      return "text-red-500"
    case "warn":
      return "text-yellow-500"
    case "info":
      return "text-blue-500"
    case "debug":
      return "text-gray-500"
    default:
      return "text-gray-500"
  }
}

interface TestExecutionMonitorProps {
  executionId?: string
  autoRefresh?: boolean
}

export function TestExecutionMonitor({ executionId, autoRefresh = true }: TestExecutionMonitorProps) {
  const [executions, setExecutions] = useState<TestExecution[]>(mockTestExecutions)
  const [selectedExecution, setSelectedExecution] = useState<TestExecution | null>(
    executionId ? executions.find(e => e.id === executionId) || executions[0] : executions[0]
  )
  const [selectedTab, setSelectedTab] = useState("overview")
  const [filterStatus, setFilterStatus] = useState<string>("all")

  useEffect(() => {
    if (!autoRefresh) return

    const interval = setInterval(() => {
      // Simulate real-time updates
      setExecutions(prev => prev.map(exec => {
        if (exec.status === "running") {
          const newProgress = Math.min(exec.progress + Math.random() * 5, 100)
          return {
            ...exec,
            progress: newProgress,
            metrics: {
              ...exec.metrics,
              passedTests: exec.metrics.passedTests + (Math.random() > 0.8 ? 1 : 0)
            }
          }
        }
        return exec
      }))
    }, 2000)

    return () => clearInterval(interval)
  }, [autoRefresh])

  const filteredTests = selectedExecution?.tests.filter(test =>
    filterStatus === "all" || test.status === filterStatus
  ) || []

  const runningExecutions = executions.filter(e => e.status === "running").length
  const totalProgress = executions.reduce((acc, exec) => acc + exec.progress, 0) / executions.length

  return (
    <div className="space-y-6">
      {/* Overview Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Active Executions</CardTitle>
            <RefreshCw className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-blue-600">{runningExecutions}</div>
            <p className="text-xs text-muted-foreground">
              Currently running test suites
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Overall Progress</CardTitle>
            <Progress value={totalProgress} className="w-8" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{totalProgress.toFixed(1)}%</div>
            <p className="text-xs text-muted-foreground">
              Average completion across all suites
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Success Rate</CardTitle>
            <CheckCircle className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-600">
              {selectedExecution ?
                Math.round((selectedExecution.metrics.passedTests / selectedExecution.metrics.totalTests) * 100) : 0}%
            </div>
            <p className="text-xs text-muted-foreground">
              Tests passing in selected suite
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Coverage</CardTitle>
            <Badge variant="outline">{selectedExecution?.metrics.coverage.toFixed(1)}%</Badge>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{selectedExecution?.metrics.coverage.toFixed(1)}%</div>
            <p className="text-xs text-muted-foreground">
              Code coverage achieved
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Execution Selection */}
      <Card>
        <CardHeader>
          <CardTitle>Test Executions</CardTitle>
          <CardDescription>
            Select a test execution to monitor in detail
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3">
            {executions.map((execution) => (
              <div
                key={execution.id}
                className={`p-4 rounded-lg border cursor-pointer transition-colors ${
                  selectedExecution?.id === execution.id
                    ? "border-primary bg-primary/5"
                    : "border-border hover:bg-accent"
                }`}
                onClick={() => setSelectedExecution(execution)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    {getStatusIcon(execution.status)}
                    <div>
                      <p className="font-medium">{execution.name}</p>
                      <p className="text-sm text-muted-foreground">{execution.suite}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    {getStatusBadge(execution.status)}
                    <div className="text-right">
                      <p className="text-sm font-medium">{execution.progress.toFixed(1)}%</p>
                      <p className="text-xs text-muted-foreground">
                        {execution.metrics.passedTests}/{execution.metrics.totalTests} passed
                      </p>
                    </div>
                  </div>
                </div>
                {execution.status === "running" && (
                  <Progress value={execution.progress} className="mt-3" />
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Detailed Monitoring */}
      {selectedExecution && (
        <Tabs value={selectedTab} onValueChange={setSelectedTab} className="space-y-4">
          <TabsList>
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="tests">Test Cases</TabsTrigger>
            <TabsTrigger value="logs">Logs</TabsTrigger>
            <TabsTrigger value="metrics">Metrics</TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="space-y-4">
            <div className="grid gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Execution Summary</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-3">
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Status</span>
                      {getStatusBadge(selectedExecution.status)}
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Progress</span>
                      <span className="text-sm font-medium">{selectedExecution.progress.toFixed(1)}%</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Started</span>
                      <span className="text-sm font-medium">
                        {new Date(selectedExecution.startTime).toLocaleString()}
                      </span>
                    </div>
                    {selectedExecution.duration && (
                      <div className="flex justify-between">
                        <span className="text-sm text-muted-foreground">Duration</span>
                        <span className="text-sm font-medium">
                          {formatDuration(selectedExecution.duration)}
                        </span>
                      </div>
                    )}
                  </div>
                  <Progress value={selectedExecution.progress} />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Test Results</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-muted-foreground">Total Tests</span>
                      <span className="text-sm font-bold">{selectedExecution.metrics.totalTests}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-green-600">Passed</span>
                      <span className="text-sm font-bold text-green-600">{selectedExecution.metrics.passedTests}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-red-600">Failed</span>
                      <span className="text-sm font-bold text-red-600">{selectedExecution.metrics.failedTests}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-yellow-600">Skipped</span>
                      <span className="text-sm font-bold text-yellow-600">{selectedExecution.metrics.skippedTests}</span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>

            {selectedExecution.metrics.failedTests > 0 && (
              <Alert variant="destructive">
                <XCircle className="h-4 w-4" />
                <AlertTitle>Test Failures Detected</AlertTitle>
                <AlertDescription>
                  {selectedExecution.metrics.failedTests} test(s) have failed.
                  Check the "Test Cases" tab for detailed information.
                </AlertDescription>
              </Alert>
            )}
          </TabsContent>

          <TabsContent value="tests" className="space-y-4">
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <Filter className="h-4 w-4" />
                <select
                  value={filterStatus}
                  onChange={(e) => setFilterStatus(e.target.value)}
                  className="text-sm border border-border rounded px-2 py-1"
                >
                  <option value="all">All Tests</option>
                  <option value="running">Running</option>
                  <option value="passed">Passed</option>
                  <option value="failed">Failed</option>
                  <option value="pending">Pending</option>
                  <option value="skipped">Skipped</option>
                </select>
              </div>
            </div>

            <div className="space-y-2">
              {filteredTests.map((test) => (
                <Card key={test.id}>
                  <CardContent className="p-4">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        {getStatusIcon(test.status)}
                        <div>
                          <p className="font-medium">{test.name}</p>
                          <p className="text-sm text-muted-foreground">
                            {test.assertions.passed}/{test.assertions.total} assertions passed
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        {getStatusBadge(test.status)}
                        {test.duration && (
                          <span className="text-sm text-muted-foreground">
                            {formatDuration(test.duration)}
                          </span>
                        )}
                      </div>
                    </div>
                    {test.error && (
                      <Alert variant="destructive" className="mt-3">
                        <XCircle className="h-4 w-4" />
                        <AlertTitle>Test Failed</AlertTitle>
                        <AlertDescription className="font-mono text-xs">
                          {test.error}
                        </AlertDescription>
                      </Alert>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          </TabsContent>

          <TabsContent value="logs" className="space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Execution Logs</CardTitle>
                  <Button variant="outline" size="sm">
                    <Download className="h-4 w-4 mr-2" />
                    Export Logs
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <ScrollArea className="h-96">
                  <div className="space-y-2">
                    {selectedExecution.logs.map((log) => (
                      <div key={log.id} className="flex items-start gap-3 p-2 rounded-md hover:bg-accent">
                        <span className="text-xs text-muted-foreground font-mono whitespace-nowrap">
                          {new Date(log.timestamp).toLocaleTimeString()}
                        </span>
                        <Badge variant="outline" className={`text-xs ${getLevelColor(log.level)}`}>
                          {log.level.toUpperCase()}
                        </Badge>
                        <span className="text-sm flex-1">{log.message}</span>
                        {log.source && (
                          <span className="text-xs text-muted-foreground">{log.source}</span>
                        )}
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="metrics" className="space-y-4">
            <div className="grid gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Test Metrics</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-3">
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Total Tests</span>
                      <span className="text-sm font-bold">{selectedExecution.metrics.totalTests}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Passed Tests</span>
                      <span className="text-sm font-bold text-green-600">{selectedExecution.metrics.passedTests}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Failed Tests</span>
                      <span className="text-sm font-bold text-red-600">{selectedExecution.metrics.failedTests}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Skipped Tests</span>
                      <span className="text-sm font-bold text-yellow-600">{selectedExecution.metrics.skippedTests}</span>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Coverage & Assertions</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-3">
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Code Coverage</span>
                      <span className="text-sm font-bold">{selectedExecution.metrics.coverage.toFixed(1)}%</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Assertions Passed</span>
                      <span className="text-sm font-bold text-green-600">{selectedExecution.metrics.assertionsPassed}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-sm text-muted-foreground">Assertions Failed</span>
                      <span className="text-sm font-bold text-red-600">{selectedExecution.metrics.assertionsFailed}</span>
                    </div>
                  </div>
                  <Progress value={selectedExecution.metrics.coverage} />
                </CardContent>
              </Card>
            </div>
          </TabsContent>
        </Tabs>
      )}
    </div>
  )
}