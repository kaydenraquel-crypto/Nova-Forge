"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import {
  Play,
  Pause,
  RotateCcw,
  Settings,
  TrendingUp,
  TrendingDown,
  Clock,
  CheckCircle,
  XCircle,
  AlertTriangle,
  RefreshCw
} from "lucide-react"
import { TestExecutionMonitor } from "../components/TestExecutionMonitor"

interface TestSuite {
  id: string
  name: string
  description: string
  status: "idle" | "running" | "completed" | "failed"
  lastRun?: string
  duration?: number
  testCount: number
  passRate: number
  coverage: number
  trend: "up" | "down" | "stable"
}

interface TestMetrics {
  totalSuites: number
  activeSuites: number
  passRate: number
  coverage: number
  avgDuration: number
  testsRun24h: number
  failureRate: number
  trends: {
    passRate: number
    coverage: number
    duration: number
  }
}

const mockTestSuites: TestSuite[] = [
  {
    id: "suite-1",
    name: "Unit Tests - Core Services",
    description: "Unit tests for authentication, user management, and core business logic",
    status: "running",
    lastRun: "2025-01-15T10:30:00Z",
    duration: 125000,
    testCount: 156,
    passRate: 94.2,
    coverage: 87.5,
    trend: "up"
  },
  {
    id: "suite-2",
    name: "Integration Tests - API",
    description: "API endpoint testing and service integration validation",
    status: "completed",
    lastRun: "2025-01-15T09:45:00Z",
    duration: 340000,
    testCount: 89,
    passRate: 96.6,
    coverage: 78.3,
    trend: "stable"
  },
  {
    id: "suite-3",
    name: "E2E Tests - User Workflows",
    description: "End-to-end testing of complete user journeys",
    status: "failed",
    lastRun: "2025-01-15T08:20:00Z",
    duration: 890000,
    testCount: 34,
    passRate: 79.4,
    coverage: 92.1,
    trend: "down"
  },
  {
    id: "suite-4",
    name: "Performance Tests",
    description: "Load and performance testing for critical endpoints",
    status: "idle",
    lastRun: "2025-01-14T22:00:00Z",
    duration: 1200000,
    testCount: 24,
    passRate: 100,
    coverage: 65.4,
    trend: "up"
  },
  {
    id: "suite-5",
    name: "Security Tests",
    description: "Security vulnerability and penetration testing",
    status: "completed",
    lastRun: "2025-01-15T07:00:00Z",
    duration: 450000,
    testCount: 67,
    passRate: 91.0,
    coverage: 58.9,
    trend: "stable"
  }
]

const mockMetrics: TestMetrics = {
  totalSuites: 5,
  activeSuites: 1,
  passRate: 92.1,
  coverage: 76.4,
  avgDuration: 521000,
  testsRun24h: 1247,
  failureRate: 7.9,
  trends: {
    passRate: 2.3,
    coverage: -1.2,
    duration: -5.7
  }
}

const getStatusIcon = (status: TestSuite["status"]) => {
  switch (status) {
    case "running":
      return <RefreshCw className="h-4 w-4 text-blue-500 animate-spin" />
    case "completed":
      return <CheckCircle className="h-4 w-4 text-green-500" />
    case "failed":
      return <XCircle className="h-4 w-4 text-red-500" />
    case "idle":
      return <Clock className="h-4 w-4 text-gray-500" />
    default:
      return <Clock className="h-4 w-4 text-gray-500" />
  }
}

const getStatusBadge = (status: TestSuite["status"]) => {
  const variants = {
    running: "default",
    completed: "default",
    failed: "destructive",
    idle: "secondary"
  } as const

  const labels = {
    running: "Running",
    completed: "Completed",
    failed: "Failed",
    idle: "Idle"
  }

  return (
    <Badge variant={variants[status]}>
      {labels[status]}
    </Badge>
  )
}

const getTrendIcon = (trend: TestSuite["trend"]) => {
  switch (trend) {
    case "up":
      return <TrendingUp className="h-3 w-3 text-green-500" />
    case "down":
      return <TrendingDown className="h-3 w-3 text-red-500" />
    default:
      return <div className="h-3 w-3" />
  }
}

const formatDuration = (ms: number) => {
  const minutes = Math.floor(ms / 60000)
  const seconds = Math.floor((ms % 60000) / 1000)
  return `${minutes}m ${seconds}s`
}

export default function TestingDashboard() {
  const [testSuites, setTestSuites] = useState<TestSuite[]>(mockTestSuites)
  const [metrics, setMetrics] = useState<TestMetrics>(mockMetrics)
  const [selectedTab, setSelectedTab] = useState("overview")
  const [selectedSuite, setSelectedSuite] = useState<TestSuite | null>(null)

  useEffect(() => {
    // Simulate real-time updates for running tests
    const interval = setInterval(() => {
      setTestSuites(prev => prev.map(suite => {
        if (suite.status === "running") {
          return {
            ...suite,
            passRate: Math.min(suite.passRate + Math.random() * 0.5, 100),
            coverage: Math.min(suite.coverage + Math.random() * 0.3, 100)
          }
        }
        return suite
      }))
    }, 3000)

    return () => clearInterval(interval)
  }, [])

  const runTestSuite = (suiteId: string) => {
    setTestSuites(prev => prev.map(suite =>
      suite.id === suiteId
        ? { ...suite, status: "running", lastRun: new Date().toISOString() }
        : suite
    ))
  }

  const stopTestSuite = (suiteId: string) => {
    setTestSuites(prev => prev.map(suite =>
      suite.id === suiteId ? { ...suite, status: "idle" } : suite
    ))
  }

  const runAllTests = () => {
    setTestSuites(prev => prev.map(suite => ({
      ...suite,
      status: "running",
      lastRun: new Date().toISOString()
    })))
  }

  return (
    <div className="space-y-6 p-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Testing Dashboard</h1>
          <p className="text-muted-foreground">
            Monitor test execution, coverage, and quality metrics across all test suites
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline">
            <Settings className="h-4 w-4 mr-2" />
            Configure
          </Button>
          <Button onClick={runAllTests}>
            <Play className="h-4 w-4 mr-2" />
            Run All Tests
          </Button>
        </div>
      </div>

      {/* Metrics Overview */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Pass Rate</CardTitle>
            <div className="flex items-center gap-1">
              <TrendingUp className="h-3 w-3 text-green-500" />
              <span className="text-xs text-green-500">+{metrics.trends.passRate}%</span>
            </div>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-600">{metrics.passRate}%</div>
            <p className="text-xs text-muted-foreground">
              Overall test success rate
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Code Coverage</CardTitle>
            <div className="flex items-center gap-1">
              <TrendingDown className="h-3 w-3 text-red-500" />
              <span className="text-xs text-red-500">{metrics.trends.coverage}%</span>
            </div>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics.coverage}%</div>
            <p className="text-xs text-muted-foreground">
              Average code coverage
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Active Suites</CardTitle>
            <RefreshCw className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-blue-600">{metrics.activeSuites}</div>
            <p className="text-xs text-muted-foreground">
              Currently running test suites
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Avg Duration</CardTitle>
            <div className="flex items-center gap-1">
              <TrendingDown className="h-3 w-3 text-green-500" />
              <span className="text-xs text-green-500">{metrics.trends.duration}%</span>
            </div>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatDuration(metrics.avgDuration)}</div>
            <p className="text-xs text-muted-foreground">
              Average execution time
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content */}
      <Tabs value={selectedTab} onValueChange={setSelectedTab} className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="suites">Test Suites</TabsTrigger>
          <TabsTrigger value="monitor">Live Monitor</TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          {/* Quick Status */}
          <div className="grid gap-4 md:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Test Health</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  <div className="flex justify-between">
                    <span className="text-sm text-muted-foreground">Total Tests (24h)</span>
                    <span className="font-medium">{metrics.testsRun24h}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-muted-foreground">Failure Rate</span>
                    <span className="font-medium text-red-600">{metrics.failureRate}%</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-sm text-muted-foreground">Success Rate</span>
                    <span className="font-medium text-green-600">{metrics.passRate}%</span>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Suite Status</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {["running", "completed", "failed", "idle"].map((status) => {
                    const count = testSuites.filter(s => s.status === status).length
                    return (
                      <div key={status} className="flex justify-between">
                        <span className="text-sm text-muted-foreground capitalize">{status}</span>
                        <span className="font-medium">{count}</span>
                      </div>
                    )
                  })}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Recent Activity</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {testSuites
                    .filter(s => s.lastRun)
                    .sort((a, b) => new Date(b.lastRun!).getTime() - new Date(a.lastRun!).getTime())
                    .slice(0, 3)
                    .map((suite) => (
                      <div key={suite.id} className="flex items-center gap-2">
                        {getStatusIcon(suite.status)}
                        <div className="flex-1">
                          <p className="text-sm font-medium truncate">{suite.name}</p>
                          <p className="text-xs text-muted-foreground">
                            {new Date(suite.lastRun!).toLocaleTimeString()}
                          </p>
                        </div>
                      </div>
                    ))}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Alerts */}
          {testSuites.some(s => s.status === "failed") && (
            <Alert variant="destructive">
              <XCircle className="h-4 w-4" />
              <AlertTitle>Test Failures Detected</AlertTitle>
              <AlertDescription>
                {testSuites.filter(s => s.status === "failed").length} test suite(s) have failed.
                Check the Test Suites tab for detailed information.
              </AlertDescription>
            </Alert>
          )}

          {metrics.coverage < 70 && (
            <Alert>
              <AlertTriangle className="h-4 w-4" />
              <AlertTitle>Low Code Coverage</AlertTitle>
              <AlertDescription>
                Current code coverage ({metrics.coverage}%) is below the recommended threshold of 70%.
                Consider adding more comprehensive tests.
              </AlertDescription>
            </Alert>
          )}
        </TabsContent>

        <TabsContent value="suites" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Test Suites</CardTitle>
              <CardDescription>
                Manage and monitor individual test suites
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {testSuites.map((suite) => (
                  <Card key={suite.id} className="p-4">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        {getStatusIcon(suite.status)}
                        <div>
                          <p className="font-medium">{suite.name}</p>
                          <p className="text-sm text-muted-foreground">{suite.description}</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        {getStatusBadge(suite.status)}
                        <div className="text-right">
                          <p className="text-sm font-medium">{suite.passRate.toFixed(1)}% pass rate</p>
                          <p className="text-xs text-muted-foreground">
                            {suite.testCount} tests • {suite.coverage.toFixed(1)}% coverage
                          </p>
                        </div>
                      </div>
                    </div>

                    <div className="mt-4 grid gap-4 md:grid-cols-4">
                      <div className="space-y-1">
                        <div className="flex items-center gap-1">
                          <span className="text-xs text-muted-foreground">Pass Rate</span>
                          {getTrendIcon(suite.trend)}
                        </div>
                        <p className="text-sm font-bold">{suite.passRate.toFixed(1)}%</p>
                      </div>

                      <div className="space-y-1">
                        <span className="text-xs text-muted-foreground">Coverage</span>
                        <p className="text-sm font-bold">{suite.coverage.toFixed(1)}%</p>
                      </div>

                      <div className="space-y-1">
                        <span className="text-xs text-muted-foreground">Duration</span>
                        <p className="text-sm font-bold">
                          {suite.duration ? formatDuration(suite.duration) : "N/A"}
                        </p>
                      </div>

                      <div className="space-y-1">
                        <span className="text-xs text-muted-foreground">Last Run</span>
                        <p className="text-sm font-bold">
                          {suite.lastRun ? new Date(suite.lastRun).toLocaleTimeString() : "Never"}
                        </p>
                      </div>
                    </div>

                    <div className="mt-4 flex items-center gap-2">
                      {suite.status === "running" ? (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => stopTestSuite(suite.id)}
                        >
                          <Pause className="h-4 w-4 mr-2" />
                          Stop
                        </Button>
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => runTestSuite(suite.id)}
                        >
                          <Play className="h-4 w-4 mr-2" />
                          Run
                        </Button>
                      )}
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          setSelectedSuite(suite)
                          setSelectedTab("monitor")
                        }}
                      >
                        Monitor
                      </Button>
                    </div>
                  </Card>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="monitor" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Live Test Execution Monitor</CardTitle>
              <CardDescription>
                Real-time monitoring of test execution progress and results
              </CardDescription>
            </CardHeader>
            <CardContent>
              <TestExecutionMonitor
                executionId={selectedSuite?.id}
                autoRefresh={true}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="history" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Test Execution History</CardTitle>
              <CardDescription>
                Historical test results and trends over time
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="h-64 flex items-center justify-center border border-dashed border-gray-300 dark:border-gray-600 rounded-lg">
                <div className="text-center text-muted-foreground">
                  <div className="text-lg font-medium">Test History Chart</div>
                  <div className="text-sm">
                    Historical trends and metrics visualization would appear here
                  </div>
                  <div className="text-xs mt-2">
                    Integration with Chart.js or Recharts recommended
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}