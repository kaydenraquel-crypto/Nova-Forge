"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Progress } from "@/components/ui/progress"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import {
  CheckCircle,
  XCircle,
  Clock,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  Zap,
  Settings,
  RefreshCw
} from "lucide-react"
import { QualityMetricsChart } from "../components/QualityMetricsChart"

interface QualityGate {
  id: string
  name: string
  description: string
  status: "passing" | "failing" | "pending" | "bypassed"
  score: number
  threshold: number
  metrics: {
    testCoverage: number
    codeQuality: number
    securityScore: number
    performanceScore: number
  }
  lastEvaluation: string
  violations?: string[]
}

const mockQualityGates: QualityGate[] = [
  {
    id: "gate-1",
    name: "Code Quality Gate",
    description: "Ensures code quality standards are met",
    status: "passing",
    score: 92,
    threshold: 85,
    metrics: {
      testCoverage: 89,
      codeQuality: 95,
      securityScore: 88,
      performanceScore: 91
    },
    lastEvaluation: "2025-01-15T10:30:00Z"
  },
  {
    id: "gate-2",
    name: "Security Gate",
    description: "Validates security compliance requirements",
    status: "failing",
    score: 72,
    threshold: 80,
    metrics: {
      testCoverage: 85,
      codeQuality: 78,
      securityScore: 65,
      performanceScore: 82
    },
    lastEvaluation: "2025-01-15T10:25:00Z",
    violations: [
      "Potential SQL injection vulnerability detected",
      "Hardcoded credentials found in config file",
      "Missing input validation in user endpoints"
    ]
  },
  {
    id: "gate-3",
    name: "Performance Gate",
    description: "Monitors application performance benchmarks",
    status: "pending",
    score: 0,
    threshold: 90,
    metrics: {
      testCoverage: 0,
      codeQuality: 0,
      securityScore: 0,
      performanceScore: 0
    },
    lastEvaluation: "2025-01-15T10:20:00Z"
  }
]

const getStatusIcon = (status: QualityGate["status"]) => {
  switch (status) {
    case "passing":
      return <CheckCircle className="h-5 w-5 text-green-500" />
    case "failing":
      return <XCircle className="h-5 w-5 text-red-500" />
    case "pending":
      return <Clock className="h-5 w-5 text-yellow-500" />
    case "bypassed":
      return <Zap className="h-5 w-5 text-blue-500" />
    default:
      return <AlertTriangle className="h-5 w-5 text-gray-500" />
  }
}

const getStatusBadge = (status: QualityGate["status"]) => {
  const variants = {
    passing: "default",
    failing: "destructive",
    pending: "secondary",
    bypassed: "outline"
  } as const

  return (
    <Badge variant={variants[status]} className="capitalize">
      {status}
    </Badge>
  )
}

export default function QualityGatesDashboard() {
  const [qualityGates, setQualityGates] = useState<QualityGate[]>(mockQualityGates)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [selectedTab, setSelectedTab] = useState("overview")

  const refreshData = async () => {
    setIsRefreshing(true)
    // Simulate API call
    await new Promise(resolve => setTimeout(resolve, 1000))
    setIsRefreshing(false)
  }

  const passingGates = qualityGates.filter(gate => gate.status === "passing").length
  const failingGates = qualityGates.filter(gate => gate.status === "failing").length
  const pendingGates = qualityGates.filter(gate => gate.status === "pending").length
  const overallScore = qualityGates.reduce((acc, gate) => acc + gate.score, 0) / qualityGates.length

  return (
    <div className="space-y-6 p-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Quality Gates Dashboard</h1>
          <p className="text-muted-foreground">
            Monitor and manage quality gate enforcement across all services
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" size="sm" onClick={refreshData} disabled={isRefreshing}>
            <RefreshCw className={`h-4 w-4 mr-2 ${isRefreshing ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Button variant="outline" size="sm">
            <Settings className="h-4 w-4 mr-2" />
            Configure
          </Button>
        </div>
      </div>

      {/* Overview Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Overall Score</CardTitle>
            <TrendingUp className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{overallScore.toFixed(1)}%</div>
            <p className="text-xs text-muted-foreground">
              +2.5% from last week
            </p>
            <Progress value={overallScore} className="mt-3" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Passing Gates</CardTitle>
            <CheckCircle className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-600">{passingGates}</div>
            <p className="text-xs text-muted-foreground">
              {Math.round((passingGates / qualityGates.length) * 100)}% of total gates
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Failing Gates</CardTitle>
            <XCircle className="h-4 w-4 text-red-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-red-600">{failingGates}</div>
            <p className="text-xs text-muted-foreground">
              Requires immediate attention
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Pending Gates</CardTitle>
            <Clock className="h-4 w-4 text-yellow-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-yellow-600">{pendingGates}</div>
            <p className="text-xs text-muted-foreground">
              Currently evaluating
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content Tabs */}
      <Tabs value={selectedTab} onValueChange={setSelectedTab} className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="gates">Quality Gates</TabsTrigger>
          <TabsTrigger value="trends">Trends</TabsTrigger>
          <TabsTrigger value="violations">Violations</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Quality Metrics Overview</CardTitle>
                <CardDescription>
                  Average scores across all quality gates
                </CardDescription>
              </CardHeader>
              <CardContent>
                <QualityMetricsChart data={qualityGates} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Recent Activity</CardTitle>
                <CardDescription>
                  Latest quality gate evaluations
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {qualityGates.slice(0, 3).map((gate) => (
                  <div key={gate.id} className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      {getStatusIcon(gate.status)}
                      <div>
                        <p className="text-sm font-medium">{gate.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {new Date(gate.lastEvaluation).toLocaleString()}
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-medium">{gate.score}%</p>
                      <p className="text-xs text-muted-foreground">
                        Threshold: {gate.threshold}%
                      </p>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="gates" className="space-y-4">
          <div className="grid gap-4">
            {qualityGates.map((gate) => (
              <Card key={gate.id}>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      {getStatusIcon(gate.status)}
                      <div>
                        <CardTitle className="text-lg">{gate.name}</CardTitle>
                        <CardDescription>{gate.description}</CardDescription>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      {getStatusBadge(gate.status)}
                      <span className="text-2xl font-bold">{gate.score}%</span>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="grid gap-4 md:grid-cols-4">
                    <div>
                      <p className="text-sm font-medium">Test Coverage</p>
                      <Progress value={gate.metrics.testCoverage} className="mt-2" />
                      <p className="text-xs text-muted-foreground mt-1">
                        {gate.metrics.testCoverage}%
                      </p>
                    </div>
                    <div>
                      <p className="text-sm font-medium">Code Quality</p>
                      <Progress value={gate.metrics.codeQuality} className="mt-2" />
                      <p className="text-xs text-muted-foreground mt-1">
                        {gate.metrics.codeQuality}%
                      </p>
                    </div>
                    <div>
                      <p className="text-sm font-medium">Security Score</p>
                      <Progress value={gate.metrics.securityScore} className="mt-2" />
                      <p className="text-xs text-muted-foreground mt-1">
                        {gate.metrics.securityScore}%
                      </p>
                    </div>
                    <div>
                      <p className="text-sm font-medium">Performance</p>
                      <Progress value={gate.metrics.performanceScore} className="mt-2" />
                      <p className="text-xs text-muted-foreground mt-1">
                        {gate.metrics.performanceScore}%
                      </p>
                    </div>
                  </div>

                  {gate.violations && gate.violations.length > 0 && (
                    <Alert className="mt-4">
                      <AlertTriangle className="h-4 w-4" />
                      <AlertTitle>Quality Violations</AlertTitle>
                      <AlertDescription>
                        <ul className="list-disc list-inside space-y-1 mt-2">
                          {gate.violations.map((violation, index) => (
                            <li key={index} className="text-sm">{violation}</li>
                          ))}
                        </ul>
                      </AlertDescription>
                    </Alert>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="trends" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Quality Trends</CardTitle>
              <CardDescription>
                Historical quality metrics over time
              </CardDescription>
            </CardHeader>
            <CardContent>
              <QualityMetricsChart data={qualityGates} showTrends={true} />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="violations" className="space-y-4">
          <div className="space-y-4">
            {qualityGates
              .filter(gate => gate.violations && gate.violations.length > 0)
              .map((gate) => (
                <Card key={gate.id}>
                  <CardHeader>
                    <div className="flex items-center gap-3">
                      <XCircle className="h-5 w-5 text-red-500" />
                      <div>
                        <CardTitle className="text-lg">{gate.name}</CardTitle>
                        <CardDescription>
                          {gate.violations!.length} violation(s) detected
                        </CardDescription>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <ul className="space-y-2">
                      {gate.violations!.map((violation, index) => (
                        <li key={index} className="flex items-start gap-3 p-3 bg-red-50 dark:bg-red-950/20 rounded-md">
                          <AlertTriangle className="h-4 w-4 text-red-500 mt-0.5 flex-shrink-0" />
                          <span className="text-sm">{violation}</span>
                        </li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              ))}
          </div>
        </TabsContent>
      </Tabs>
    </div>
  )
}