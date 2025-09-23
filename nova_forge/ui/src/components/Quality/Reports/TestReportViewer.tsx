'use client'

import React, { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  FileText,
  Download,
  Share,
  Filter,
  TrendingUp,
  TrendingDown,
  BarChart3,
  PieChart,
  Activity,
  Clock,
  CheckCircle,
  XCircle,
  AlertTriangle,
  Target,
  Brain,
  Lightbulb,
  ArrowRight,
  Calendar,
  Users,
  Zap
} from 'lucide-react'
import type {
  TestReport,
  TestExecution,
  TestSummary,
  TestMetrics,
  TestTrend,
  TestRecommendation,
  CoverageMetric
} from '@/types/quality'

interface TestReportViewerProps {
  report: TestReport
  onExport: (format: 'html' | 'pdf' | 'json') => void
  onShare: (recipients: string[]) => void
  loading?: boolean
}

export default function TestReportViewer({
  report,
  onExport,
  onShare,
  loading = false
}: TestReportViewerProps) {
  const [activeTab, setActiveTab] = useState('summary')
  const [selectedTimeRange, setSelectedTimeRange] = useState('7d')
  const [showAIInsights, setShowAIInsights] = useState(true)

  const formatDuration = (milliseconds: number) => {
    const seconds = Math.floor(milliseconds / 1000)
    const minutes = Math.floor(seconds / 60)
    const hours = Math.floor(minutes / 60)

    if (hours > 0) {
      return `${hours}h ${minutes % 60}m`
    } else if (minutes > 0) {
      return `${minutes}m ${seconds % 60}s`
    } else {
      return `${seconds}s`
    }
  }

  const getHealthScore = (summary: TestSummary): number => {
    const passRate = summary.passRate || 0
    const coverage = summary.coverage || 0
    const reliability = summary.reliability || 0
    const performance = summary.performance || 0

    return Math.round((passRate + coverage + reliability + performance) / 4)
  }

  const getHealthColor = (score: number): string => {
    if (score >= 80) return 'text-green-500'
    if (score >= 60) return 'text-yellow-500'
    return 'text-red-500'
  }

  const getHealthBg = (score: number): string => {
    if (score >= 80) return 'bg-green-500'
    if (score >= 60) return 'bg-yellow-500'
    return 'bg-red-500'
  }

  const getTrendIcon = (change: number) => {
    if (change > 0) return <TrendingUp className="h-4 w-4 text-green-500" />
    if (change < 0) return <TrendingDown className="h-4 w-4 text-red-500" />
    return <Activity className="h-4 w-4 text-gray-500" />
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <FileText className="h-8 w-8" />
            {report.name}
          </h1>
          <div className="flex items-center gap-4 mt-2 text-sm text-muted-foreground">
            <span className="flex items-center gap-1">
              <Calendar className="h-4 w-4" />
              Generated: {new Date(report.generatedAt).toLocaleDateString()}
            </span>
            <span className="flex items-center gap-1">
              <Users className="h-4 w-4" />
              By: {report.generatedBy}
            </span>
            <Badge variant="outline" className="capitalize">
              {report.type}
            </Badge>
          </div>
        </div>
        <div className="flex gap-2">
          <Select value={selectedTimeRange} onValueChange={setSelectedTimeRange}>
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="1d">Last 24h</SelectItem>
              <SelectItem value="7d">Last 7 days</SelectItem>
              <SelectItem value="30d">Last 30 days</SelectItem>
              <SelectItem value="90d">Last 90 days</SelectItem>
            </SelectContent>
          </Select>
          <Button variant="outline" onClick={() => onExport('pdf')}>
            <Download className="h-4 w-4 mr-2" />
            Export
          </Button>
          <Button variant="outline" onClick={() => onShare([])}>
            <Share className="h-4 w-4 mr-2" />
            Share
          </Button>
        </div>
      </div>

      {/* AI Health Score */}
      {showAIInsights && (
        <Card className="border-blue-200 bg-gradient-to-r from-blue-50 to-purple-50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Brain className="h-5 w-5 text-blue-600" />
              AI Quality Health Score
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <div className="relative w-16 h-16">
                  <div className="w-16 h-16 rounded-full border-4 border-gray-200">
                    <div
                      className={`w-16 h-16 rounded-full border-4 border-t-transparent ${getHealthBg(getHealthScore(report.summary))}`}
                      style={{
                        borderWidth: '4px',
                        transform: `rotate(${(getHealthScore(report.summary) / 100) * 360}deg)`
                      }}
                    />
                  </div>
                  <div className="absolute inset-0 flex items-center justify-center">
                    <span className={`text-lg font-bold ${getHealthColor(getHealthScore(report.summary))}`}>
                      {getHealthScore(report.summary)}
                    </span>
                  </div>
                </div>
                <div>
                  <h3 className="font-semibold text-lg">Overall Health Score</h3>
                  <p className="text-sm text-muted-foreground">
                    Based on pass rate, coverage, reliability, and performance
                  </p>
                </div>
              </div>
              <Button variant="outline" size="sm">
                <Lightbulb className="h-4 w-4 mr-2" />
                View AI Insights
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Pass Rate</CardTitle>
            <CheckCircle className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{report.summary.passRate.toFixed(1)}%</div>
            <Progress value={report.summary.passRate} className="mt-2" />
            <p className="text-xs text-muted-foreground mt-1">
              {report.summary.totalTests} total tests
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Test Coverage</CardTitle>
            <Target className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{report.summary.coverage.toFixed(1)}%</div>
            <Progress value={report.summary.coverage} className="mt-2" />
            <p className="text-xs text-muted-foreground mt-1">
              Code coverage percentage
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Avg Duration</CardTitle>
            <Clock className="h-4 w-4 text-orange-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatDuration(report.summary.avgDuration)}</div>
            <div className="flex items-center mt-2">
              {getTrendIcon(-5)}
              <span className="text-xs text-muted-foreground ml-1">
                5% faster than last week
              </span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Reliability</CardTitle>
            <Activity className="h-4 w-4 text-purple-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{report.summary.reliability.toFixed(1)}%</div>
            <Progress value={report.summary.reliability} className="mt-2" />
            <p className="text-xs text-muted-foreground mt-1">
              System reliability score
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="summary">Summary</TabsTrigger>
          <TabsTrigger value="execution">Execution</TabsTrigger>
          <TabsTrigger value="trends">Trends</TabsTrigger>
          <TabsTrigger value="recommendations">AI Insights</TabsTrigger>
          <TabsTrigger value="coverage">Coverage</TabsTrigger>
        </TabsList>

        <TabsContent value="summary" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Execution Summary */}
            <Card>
              <CardHeader>
                <CardTitle>Execution Summary</CardTitle>
                <CardDescription>Overview of test execution results</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-3">
                  <div className="flex justify-between items-center">
                    <span className="text-sm font-medium">Total Executions</span>
                    <span className="font-bold">{report.summary.totalExecutions}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-sm font-medium">Total Tests</span>
                    <span className="font-bold">{report.summary.totalTests}</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-sm font-medium">Pass Rate</span>
                    <span className="font-bold text-green-600">{report.summary.passRate.toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between items-center">
                    <span className="text-sm font-medium">Fail Rate</span>
                    <span className="font-bold text-red-600">{report.summary.failRate.toFixed(1)}%</span>
                  </div>
                </div>

                <Separator />

                <div className="space-y-2">
                  <h4 className="font-medium">Performance Metrics</h4>
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-muted-foreground">Avg Duration</span>
                      <p className="font-medium">{formatDuration(report.summary.avgDuration)}</p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Coverage</span>
                      <p className="font-medium">{report.summary.coverage.toFixed(1)}%</p>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>

            {/* Status Distribution */}
            <Card>
              <CardHeader>
                <CardTitle>Test Status Distribution</CardTitle>
                <CardDescription>Breakdown of test results</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <CheckCircle className="h-4 w-4 text-green-500" />
                      <span className="text-sm">Passed</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-medium">
                        {Math.round((report.summary.passRate / 100) * report.summary.totalTests)}
                      </span>
                      <div className="w-24 bg-gray-200 rounded-full h-2">
                        <div
                          className="bg-green-500 h-2 rounded-full"
                          style={{ width: `${report.summary.passRate}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <XCircle className="h-4 w-4 text-red-500" />
                      <span className="text-sm">Failed</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-medium">
                        {Math.round((report.summary.failRate / 100) * report.summary.totalTests)}
                      </span>
                      <div className="w-24 bg-gray-200 rounded-full h-2">
                        <div
                          className="bg-red-500 h-2 rounded-full"
                          style={{ width: `${report.summary.failRate}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4 text-yellow-500" />
                      <span className="text-sm">Skipped</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-medium">
                        {report.summary.totalTests -
                         Math.round((report.summary.passRate / 100) * report.summary.totalTests) -
                         Math.round((report.summary.failRate / 100) * report.summary.totalTests)}
                      </span>
                      <div className="w-24 bg-gray-200 rounded-full h-2">
                        <div
                          className="bg-yellow-500 h-2 rounded-full"
                          style={{ width: `${100 - report.summary.passRate - report.summary.failRate}%` }}
                        />
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Execution Details */}
          <Card>
            <CardHeader>
              <CardTitle>Latest Execution Details</CardTitle>
              <CardDescription>Detailed view of the most recent test execution</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <span className="text-sm font-medium text-muted-foreground">Execution ID</span>
                    <p className="font-mono text-sm">{report.execution.id}</p>
                  </div>
                  <div>
                    <span className="text-sm font-medium text-muted-foreground">Environment</span>
                    <p className="font-medium">{report.execution.environment.name}</p>
                  </div>
                  <div>
                    <span className="text-sm font-medium text-muted-foreground">Trigger</span>
                    <Badge variant="outline" className="capitalize">
                      {report.execution.trigger}
                    </Badge>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                  <div>
                    <span className="text-sm font-medium text-muted-foreground">Total Suites</span>
                    <p className="text-lg font-bold">{report.execution.totalSuites}</p>
                  </div>
                  <div>
                    <span className="text-sm font-medium text-muted-foreground">Total Tests</span>
                    <p className="text-lg font-bold">{report.execution.totalTests}</p>
                  </div>
                  <div>
                    <span className="text-sm font-medium text-muted-foreground">Passed</span>
                    <p className="text-lg font-bold text-green-600">{report.execution.passedTests}</p>
                  </div>
                  <div>
                    <span className="text-sm font-medium text-muted-foreground">Failed</span>
                    <p className="text-lg font-bold text-red-600">{report.execution.failedTests}</p>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="execution" className="space-y-4">
          {/* Test Suites */}
          <Card>
            <CardHeader>
              <CardTitle>Test Suites</CardTitle>
              <CardDescription>Detailed breakdown of each test suite</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[500px]">
                <div className="space-y-4">
                  {report.execution.testSuites.map((suite) => (
                    <div key={suite.id} className="p-4 border rounded-lg">
                      <div className="flex items-center justify-between mb-3">
                        <div className="flex items-center gap-2">
                          {suite.status === 'passed' ? (
                            <CheckCircle className="h-5 w-5 text-green-500" />
                          ) : suite.status === 'failed' ? (
                            <XCircle className="h-5 w-5 text-red-500" />
                          ) : (
                            <AlertTriangle className="h-5 w-5 text-yellow-500" />
                          )}
                          <h3 className="font-semibold">{suite.name}</h3>
                          <Badge variant="outline" className="capitalize">
                            {suite.type}
                          </Badge>
                        </div>
                        <div className="text-sm text-muted-foreground">
                          {formatDuration(suite.duration)}
                        </div>
                      </div>

                      <div className="grid grid-cols-4 gap-4 mb-3">
                        <div className="text-center">
                          <p className="text-sm text-muted-foreground">Total</p>
                          <p className="font-bold">{suite.totalTests}</p>
                        </div>
                        <div className="text-center">
                          <p className="text-sm text-muted-foreground">Passed</p>
                          <p className="font-bold text-green-600">{suite.passedTests}</p>
                        </div>
                        <div className="text-center">
                          <p className="text-sm text-muted-foreground">Failed</p>
                          <p className="font-bold text-red-600">{suite.failedTests}</p>
                        </div>
                        <div className="text-center">
                          <p className="text-sm text-muted-foreground">Skipped</p>
                          <p className="font-bold text-yellow-600">{suite.skippedTests}</p>
                        </div>
                      </div>

                      <Progress
                        value={(suite.passedTests / suite.totalTests) * 100}
                        className="h-2"
                      />
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="trends" className="space-y-4">
          {/* Trend Analysis */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Pass Rate Trend</CardTitle>
                <CardDescription>Historical pass rate over time</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <BarChart3 className="h-12 w-12 mx-auto mb-2 opacity-50" />
                    <p>Trend chart would be rendered here</p>
                    <p className="text-sm">Integration with charting library needed</p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Performance Trend</CardTitle>
                <CardDescription>Test execution duration over time</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <Activity className="h-12 w-12 mx-auto mb-2 opacity-50" />
                    <p>Performance chart would be rendered here</p>
                    <p className="text-sm">Integration with charting library needed</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Trend Summary */}
          <Card>
            <CardHeader>
              <CardTitle>Trend Summary</CardTitle>
              <CardDescription>Key trends and changes over the selected period</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {report.trends.slice(0, 3).map((trend, index) => (
                  <div key={index} className="p-3 border rounded">
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-medium capitalize">{trend.metric}</span>
                      {getTrendIcon(trend.change)}
                    </div>
                    <p className="text-2xl font-bold">{trend.value.toFixed(1)}</p>
                    <p className={`text-sm ${trend.change > 0 ? 'text-green-600' : trend.change < 0 ? 'text-red-600' : 'text-gray-600'}`}>
                      {trend.change > 0 ? '+' : ''}{trend.changePercent.toFixed(1)}% from last period
                    </p>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="recommendations" className="space-y-4">
          {/* AI Recommendations */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Brain className="h-5 w-5 text-blue-600" />
                AI-Powered Recommendations
              </CardTitle>
              <CardDescription>
                Intelligent insights and suggestions for improving test quality
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {report.recommendations.map((recommendation) => (
                  <div
                    key={recommendation.id}
                    className={`p-4 border-l-4 rounded-lg ${
                      recommendation.severity === 'critical' ? 'border-red-500 bg-red-50' :
                      recommendation.severity === 'high' ? 'border-orange-500 bg-orange-50' :
                      recommendation.severity === 'medium' ? 'border-yellow-500 bg-yellow-50' :
                      'border-blue-500 bg-blue-50'
                    }`}
                  >
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <Lightbulb className="h-5 w-5 text-yellow-600" />
                        <h3 className="font-semibold">{recommendation.title}</h3>
                        <Badge
                          variant={recommendation.severity === 'critical' ? 'destructive' : 'secondary'}
                          className="capitalize"
                        >
                          {recommendation.severity}
                        </Badge>
                      </div>
                      <Badge variant="outline" className="capitalize">
                        {recommendation.type}
                      </Badge>
                    </div>

                    <p className="text-sm text-muted-foreground mb-3">
                      {recommendation.description}
                    </p>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3">
                      <div>
                        <span className="text-xs font-medium text-muted-foreground">Impact:</span>
                        <p className="text-sm">{recommendation.impact}</p>
                      </div>
                      <div>
                        <span className="text-xs font-medium text-muted-foreground">Effort:</span>
                        <Badge variant="outline" className="capitalize">
                          {recommendation.effort}
                        </Badge>
                      </div>
                    </div>

                    <div className="space-y-2">
                      <span className="text-xs font-medium text-muted-foreground">Recommended Actions:</span>
                      <div className="space-y-1">
                        {recommendation.actions.map((action, actionIndex) => (
                          <div key={actionIndex} className="flex items-start gap-2 text-sm">
                            <ArrowRight className="h-3 w-3 mt-1 text-muted-foreground" />
                            <span>{action.description}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="coverage" className="space-y-4">
          {/* Coverage Overview */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Coverage Metrics</CardTitle>
                <CardDescription>Code coverage breakdown by type</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <div className="space-y-2">
                    <div className="flex justify-between items-center">
                      <span className="text-sm font-medium">Line Coverage</span>
                      <span className="font-bold">{report.metrics.coverage.linesCovered}/{report.metrics.coverage.linesTotal}</span>
                    </div>
                    <Progress
                      value={(report.metrics.coverage.linesCovered / report.metrics.coverage.linesTotal) * 100}
                      className="h-2"
                    />
                    <p className="text-xs text-muted-foreground">
                      {((report.metrics.coverage.linesCovered / report.metrics.coverage.linesTotal) * 100).toFixed(1)}% coverage
                    </p>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between items-center">
                      <span className="text-sm font-medium">Branch Coverage</span>
                      <span className="font-bold">{report.metrics.coverage.branchesCovered}/{report.metrics.coverage.branchesTotal}</span>
                    </div>
                    <Progress
                      value={(report.metrics.coverage.branchesCovered / report.metrics.coverage.branchesTotal) * 100}
                      className="h-2"
                    />
                    <p className="text-xs text-muted-foreground">
                      {((report.metrics.coverage.branchesCovered / report.metrics.coverage.branchesTotal) * 100).toFixed(1)}% coverage
                    </p>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between items-center">
                      <span className="text-sm font-medium">Function Coverage</span>
                      <span className="font-bold">{report.metrics.coverage.functionsCovered}/{report.metrics.coverage.functionsTotal}</span>
                    </div>
                    <Progress
                      value={(report.metrics.coverage.functionsCovered / report.metrics.coverage.functionsTotal) * 100}
                      className="h-2"
                    />
                    <p className="text-xs text-muted-foreground">
                      {((report.metrics.coverage.functionsCovered / report.metrics.coverage.functionsTotal) * 100).toFixed(1)}% coverage
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Coverage Goals</CardTitle>
                <CardDescription>Progress towards coverage targets</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  <Alert>
                    <Target className="h-4 w-4" />
                    <AlertDescription>
                      <strong>Coverage Target: 80%</strong>
                      <br />
                      Current coverage is {report.summary.coverage.toFixed(1)}%.
                      {report.summary.coverage >= 80 ? ' ✅ Target achieved!' : ` Need ${(80 - report.summary.coverage).toFixed(1)}% more coverage.`}
                    </AlertDescription>
                  </Alert>

                  <div className="space-y-3">
                    <div className="p-3 border rounded">
                      <div className="flex items-center gap-2 mb-2">
                        <Zap className="h-4 w-4 text-blue-500" />
                        <span className="font-medium">Quick Wins</span>
                      </div>
                      <p className="text-sm text-muted-foreground">
                        Focus on utility functions and error handlers for quick coverage gains
                      </p>
                    </div>

                    <div className="p-3 border rounded">
                      <div className="flex items-center gap-2 mb-2">
                        <Target className="h-4 w-4 text-green-500" />
                        <span className="font-medium">Priority Areas</span>
                      </div>
                      <p className="text-sm text-muted-foreground">
                        Critical business logic modules need additional test coverage
                      </p>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  )
}