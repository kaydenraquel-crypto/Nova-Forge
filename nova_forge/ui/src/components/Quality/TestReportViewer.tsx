'use client'

import React, { useState, useMemo } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import {
  FileText,
  Download,
  Share2,
  Filter,
  Search,
  Calendar,
  BarChart3,
  PieChart,
  TrendingUp,
  CheckCircle,
  XCircle,
  AlertTriangle,
  Clock,
  Eye,
  Printer,
  Mail
} from 'lucide-react'
import { format } from 'date-fns'
import type {
  TestReport,
  TestExecution,
  TestSuite,
  TestCase,
  TestMetrics,
  TestTrend,
  TestRecommendation
} from '@/types/quality'

interface TestReportViewerProps {
  reports: TestReport[]
  executions: TestExecution[]
  onGenerateReport?: (executionId: string, format: 'html' | 'pdf' | 'json') => void
  onShareReport?: (reportId: string) => void
  onExportReport?: (reportId: string, format: string) => void
}

interface ReportFilters {
  search: string
  type: string
  dateRange: { start?: string; end?: string }
  executionId?: string
}

export default function TestReportViewer({
  reports,
  executions,
  onGenerateReport,
  onShareReport,
  onExportReport
}: TestReportViewerProps) {
  const [selectedReport, setSelectedReport] = useState<TestReport | null>(null)
  const [filters, setFilters] = useState<ReportFilters>({
    search: '',
    type: 'all',
    dateRange: {}
  })
  const [viewMode, setViewMode] = useState<'list' | 'grid' | 'details'>('list')

  // Filter reports
  const filteredReports = useMemo(() => {
    return reports.filter(report => {
      if (filters.search && !report.name.toLowerCase().includes(filters.search.toLowerCase())) {
        return false
      }
      if (filters.type !== 'all' && report.type !== filters.type) {
        return false
      }
      if (filters.executionId && report.execution.id !== filters.executionId) {
        return false
      }
      return true
    })
  }, [reports, filters])

  // Generate new report
  const handleGenerateReport = (executionId: string, format: 'html' | 'pdf' | 'json') => {
    onGenerateReport?.(executionId, format)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Test Reports</h2>
          <p className="text-muted-foreground">View and analyze test execution reports</p>
        </div>
        <div className="flex gap-2">
          <Select
            value={viewMode}
            onValueChange={(value) => setViewMode(value as any)}
          >
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="list">List View</SelectItem>
              <SelectItem value="grid">Grid View</SelectItem>
              <SelectItem value="details">Details View</SelectItem>
            </SelectContent>
          </Select>
          <Button onClick={() => handleGenerateReport('', 'pdf')}>
            <FileText className="h-4 w-4 mr-2" />
            Generate Report
          </Button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex gap-4 items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search reports..."
            value={filters.search}
            onChange={(e) => setFilters(prev => ({ ...prev, search: e.target.value }))}
            className="pl-10"
          />
        </div>
        <Select
          value={filters.type}
          onValueChange={(value) => setFilters(prev => ({ ...prev, type: value }))}
        >
          <SelectTrigger className="w-40">
            <SelectValue placeholder="Report Type" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Types</SelectItem>
            <SelectItem value="execution">Execution</SelectItem>
            <SelectItem value="coverage">Coverage</SelectItem>
            <SelectItem value="performance">Performance</SelectItem>
            <SelectItem value="trend">Trend</SelectItem>
          </SelectContent>
        </Select>
        <Select
          value={filters.executionId || 'all'}
          onValueChange={(value) => setFilters(prev => ({
            ...prev,
            executionId: value === 'all' ? undefined : value
          }))}
        >
          <SelectTrigger className="w-48">
            <SelectValue placeholder="Execution" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Executions</SelectItem>
            {executions.map((execution) => (
              <SelectItem key={execution.id} value={execution.id}>
                {execution.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Main Content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Reports List */}
        <div className="lg:col-span-1">
          <Card>
            <CardHeader>
              <CardTitle>Reports ({filteredReports.length})</CardTitle>
              <CardDescription>Available test reports</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-96">
                <div className="space-y-2">
                  {filteredReports.map((report) => (
                    <div
                      key={report.id}
                      className={`p-3 border rounded cursor-pointer transition-colors hover:bg-muted/50 ${
                        selectedReport?.id === report.id ? 'ring-2 ring-primary' : ''
                      }`}
                      onClick={() => setSelectedReport(report)}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <h4 className="font-medium truncate">{report.name}</h4>
                        <Badge variant="outline" className="text-xs">
                          {report.type}
                        </Badge>
                      </div>
                      <p className="text-sm text-muted-foreground mb-2">
                        {report.execution.name}
                      </p>
                      <div className="flex justify-between items-center text-xs text-muted-foreground">
                        <span>{format(new Date(report.generatedAt), 'MMM d, yyyy')}</span>
                        <span>{report.format.toUpperCase()}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </div>

        {/* Report Details */}
        <div className="lg:col-span-2">
          {selectedReport ? (
            <ReportDetails
              report={selectedReport}
              onShare={onShareReport}
              onExport={onExportReport}
            />
          ) : (
            <Card>
              <CardContent className="flex items-center justify-center h-96">
                <div className="text-center">
                  <FileText className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
                  <p className="text-muted-foreground">Select a report to view details</p>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}

// Report Details Component
function ReportDetails({
  report,
  onShare,
  onExport
}: {
  report: TestReport
  onShare?: (reportId: string) => void
  onExport?: (reportId: string, format: string) => void
}) {
  const [activeTab, setActiveTab] = useState('summary')

  return (
    <Card>
      <CardHeader>
        <div className="flex justify-between items-start">
          <div>
            <CardTitle>{report.name}</CardTitle>
            <CardDescription>
              Generated on {format(new Date(report.generatedAt), 'PPpp')} by {report.generatedBy}
            </CardDescription>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => onShare?.(report.id)}>
              <Share2 className="h-4 w-4 mr-2" />
              Share
            </Button>
            <Button variant="outline" size="sm" onClick={() => onExport?.(report.id, 'pdf')}>
              <Download className="h-4 w-4 mr-2" />
              Export
            </Button>
            <Button variant="outline" size="sm">
              <Eye className="h-4 w-4 mr-2" />
              View Full
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
          <TabsList>
            <TabsTrigger value="summary">Summary</TabsTrigger>
            <TabsTrigger value="metrics">Metrics</TabsTrigger>
            <TabsTrigger value="trends">Trends</TabsTrigger>
            <TabsTrigger value="recommendations">Recommendations</TabsTrigger>
          </TabsList>

          <TabsContent value="summary" className="space-y-4">
            <ReportSummary report={report} />
          </TabsContent>

          <TabsContent value="metrics" className="space-y-4">
            <ReportMetrics report={report} />
          </TabsContent>

          <TabsContent value="trends" className="space-y-4">
            <ReportTrends report={report} />
          </TabsContent>

          <TabsContent value="recommendations" className="space-y-4">
            <ReportRecommendations report={report} />
          </TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  )
}

// Report Summary Component
function ReportSummary({ report }: { report: TestReport }) {
  const summary = report.summary

  return (
    <div className="space-y-6">
      {/* Overall Statistics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <div className="text-2xl font-bold">{summary.totalTests}</div>
              <div className="text-sm text-muted-foreground">Total Tests</div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <div className="text-2xl font-bold text-green-600">{summary.passRate.toFixed(1)}%</div>
              <div className="text-sm text-muted-foreground">Pass Rate</div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <div className="text-2xl font-bold text-red-600">{summary.failRate.toFixed(1)}%</div>
              <div className="text-sm text-muted-foreground">Fail Rate</div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <div className="text-2xl font-bold">{formatDuration(summary.avgDuration)}</div>
              <div className="text-sm text-muted-foreground">Avg Duration</div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Execution Progress */}
      <Card>
        <CardHeader>
          <CardTitle>Execution Progress</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            <div className="flex justify-between text-sm">
              <span>Overall Progress</span>
              <span>{summary.passRate.toFixed(1)}% passed</span>
            </div>
            <Progress value={summary.passRate} className="h-3" />

            <div className="grid grid-cols-3 gap-4 mt-4">
              <div className="text-center">
                <div className="flex items-center justify-center gap-2">
                  <CheckCircle className="h-4 w-4 text-green-500" />
                  <span className="text-sm">Passed</span>
                </div>
                <div className="font-medium">{Math.round(summary.totalTests * summary.passRate / 100)}</div>
              </div>
              <div className="text-center">
                <div className="flex items-center justify-center gap-2">
                  <XCircle className="h-4 w-4 text-red-500" />
                  <span className="text-sm">Failed</span>
                </div>
                <div className="font-medium">{Math.round(summary.totalTests * summary.failRate / 100)}</div>
              </div>
              <div className="text-center">
                <div className="flex items-center justify-center gap-2">
                  <AlertTriangle className="h-4 w-4 text-orange-500" />
                  <span className="text-sm">Other</span>
                </div>
                <div className="font-medium">
                  {summary.totalTests - Math.round(summary.totalTests * (summary.passRate + summary.failRate) / 100)}
                </div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Quality Scores */}
      <Card>
        <CardHeader>
          <CardTitle>Quality Scores</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <Label>Coverage</Label>
              <div className="mt-1">
                <Progress value={summary.coverage} className="h-2" />
                <span className="text-sm text-muted-foreground">{summary.coverage.toFixed(1)}%</span>
              </div>
            </div>
            <div>
              <Label>Reliability</Label>
              <div className="mt-1">
                <Progress value={summary.reliability} className="h-2" />
                <span className="text-sm text-muted-foreground">{summary.reliability.toFixed(1)}%</span>
              </div>
            </div>
            <div>
              <Label>Performance</Label>
              <div className="mt-1">
                <Progress value={summary.performance} className="h-2" />
                <span className="text-sm text-muted-foreground">{summary.performance.toFixed(1)}%</span>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

// Report Metrics Component
function ReportMetrics({ report }: { report: TestReport }) {
  const metrics = report.metrics

  return (
    <div className="space-y-6">
      {/* Execution Metrics */}
      <Card>
        <CardHeader>
          <CardTitle>Execution Metrics</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <Label>Total Runs</Label>
              <div className="text-2xl font-bold">{metrics.execution.totalRuns}</div>
            </div>
            <div>
              <Label>Successful</Label>
              <div className="text-2xl font-bold text-green-600">{metrics.execution.successfulRuns}</div>
            </div>
            <div>
              <Label>Failed</Label>
              <div className="text-2xl font-bold text-red-600">{metrics.execution.failedRuns}</div>
            </div>
            <div>
              <Label>Aborted</Label>
              <div className="text-2xl font-bold text-gray-600">{metrics.execution.abortedRuns}</div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Performance Metrics */}
      <Card>
        <CardHeader>
          <CardTitle>Performance Metrics</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <Label>Avg Response Time</Label>
              <div className="text-2xl font-bold">{metrics.performance.avgResponseTime}ms</div>
            </div>
            <div>
              <Label>Max Response Time</Label>
              <div className="text-2xl font-bold">{metrics.performance.maxResponseTime}ms</div>
            </div>
            <div>
              <Label>Throughput</Label>
              <div className="text-2xl font-bold">{metrics.performance.throughput}/s</div>
            </div>
            <div>
              <Label>Error Rate</Label>
              <div className="text-2xl font-bold">{metrics.performance.errorRate.toFixed(2)}%</div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Coverage Metrics */}
      <Card>
        <CardHeader>
          <CardTitle>Coverage Metrics</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <Label>Lines Covered</Label>
              <div className="text-lg font-bold">
                {metrics.coverage.linesCovered}/{metrics.coverage.linesTotal}
              </div>
              <Progress
                value={(metrics.coverage.linesCovered / metrics.coverage.linesTotal) * 100}
                className="mt-2 h-2"
              />
            </div>
            <div>
              <Label>Branches Covered</Label>
              <div className="text-lg font-bold">
                {metrics.coverage.branchesCovered}/{metrics.coverage.branchesTotal}
              </div>
              <Progress
                value={(metrics.coverage.branchesCovered / metrics.coverage.branchesTotal) * 100}
                className="mt-2 h-2"
              />
            </div>
            <div>
              <Label>Functions Covered</Label>
              <div className="text-lg font-bold">
                {metrics.coverage.functionsCovered}/{metrics.coverage.functionsTotal}
              </div>
              <Progress
                value={(metrics.coverage.functionsCovered / metrics.coverage.functionsTotal) * 100}
                className="mt-2 h-2"
              />
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

// Report Trends Component
function ReportTrends({ report }: { report: TestReport }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Trend Analysis</CardTitle>
        <CardDescription>Performance trends over time</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {report.trends.map((trend, index) => (
            <div key={index} className="flex items-center justify-between p-3 border rounded">
              <div>
                <div className="font-medium">{trend.metric}</div>
                <div className="text-sm text-muted-foreground">
                  {format(new Date(trend.date), 'MMM d, yyyy')}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-medium">{trend.value}</span>
                <div className={`flex items-center gap-1 ${
                  trend.changePercent > 0 ? 'text-green-600' : 'text-red-600'
                }`}>
                  {trend.changePercent > 0 ? (
                    <TrendingUp className="h-4 w-4" />
                  ) : (
                    <TrendingUp className="h-4 w-4 rotate-180" />
                  )}
                  <span className="text-sm">{Math.abs(trend.changePercent).toFixed(1)}%</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

// Report Recommendations Component
function ReportRecommendations({ report }: { report: TestReport }) {
  const getSeverityColor = (severity: string) => {
    switch (severity) {
      case 'critical': return 'bg-red-500'
      case 'high': return 'bg-orange-500'
      case 'medium': return 'bg-yellow-500'
      case 'low': return 'bg-blue-500'
      default: return 'bg-gray-500'
    }
  }

  return (
    <div className="space-y-4">
      {report.recommendations.map((recommendation) => (
        <Card key={recommendation.id}>
          <CardHeader>
            <div className="flex justify-between items-start">
              <div>
                <CardTitle className="text-lg">{recommendation.title}</CardTitle>
                <CardDescription>{recommendation.description}</CardDescription>
              </div>
              <Badge className={`text-white ${getSeverityColor(recommendation.severity)}`}>
                {recommendation.severity}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              <div>
                <Label>Impact</Label>
                <p className="text-sm text-muted-foreground mt-1">{recommendation.impact}</p>
              </div>

              <div>
                <Label>Effort Required</Label>
                <Badge variant="outline" className="ml-2">
                  {recommendation.effort}
                </Badge>
              </div>

              <div>
                <Label>Recommended Actions</Label>
                <ul className="mt-2 space-y-2">
                  {recommendation.actions.map((action, index) => (
                    <li key={index} className="flex items-start gap-2">
                      <div className="w-2 h-2 bg-primary rounded-full mt-2 flex-shrink-0" />
                      <div>
                        <p className="text-sm">{action.description}</p>
                        <div className="flex gap-2 mt-1">
                          <Badge variant="outline" className="text-xs">
                            {action.type}
                          </Badge>
                          <Badge variant="outline" className="text-xs">
                            {action.effort} effort
                          </Badge>
                          <Badge variant="outline" className="text-xs">
                            {action.impact} impact
                          </Badge>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

// Utility function
function formatDuration(milliseconds: number): string {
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