'use client'

import React, { useState, useMemo } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import {
  AlertTriangle,
  Bug,
  Search,
  Filter,
  TrendingUp,
  TrendingDown,
  Clock,
  GitBranch,
  Code,
  ExternalLink,
  Copy,
  Download,
  ChevronDown,
  ChevronRight,
  BarChart3,
  PieChart,
  Target
} from 'lucide-react'
import type {
  TestExecution,
  TestSuite,
  TestCase,
  TestStatus,
  TestSeverity
} from '@/types/quality'

interface TestFailureAnalysisProps {
  executions: TestExecution[]
  onCreateIssue?: (failure: FailureInstance) => void
  onRetryTest?: (testId: string) => void
}

interface FailureInstance {
  id: string
  testId: string
  testName: string
  suiteName: string
  executionId: string
  errorMessage: string
  stackTrace?: string
  severity: TestSeverity
  timestamp: string
  environment: string
  duration: number
  tags: string[]
  metadata: Record<string, any>
}

interface FailurePattern {
  id: string
  pattern: string
  occurrences: number
  tests: string[]
  trend: 'increasing' | 'decreasing' | 'stable'
  category: 'assertion' | 'timeout' | 'network' | 'dependency' | 'environment' | 'other'
  severity: TestSeverity
  firstSeen: string
  lastSeen: string
  suggestions: string[]
}

interface FailureAnalytics {
  totalFailures: number
  uniqueFailures: number
  failureRate: number
  topFailureReasons: { reason: string; count: number }[]
  failuresByEnvironment: Record<string, number>
  failuresByType: Record<string, number>
  failureTrend: { date: string; count: number }[]
}

export default function TestFailureAnalysis({
  executions,
  onCreateIssue,
  onRetryTest
}: TestFailureAnalysisProps) {
  const [selectedFailure, setSelectedFailure] = useState<FailureInstance | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [severityFilter, setSeverityFilter] = useState<TestSeverity | 'all'>('all')
  const [categoryFilter, setCategoryFilter] = useState<string>('all')
  const [activeTab, setActiveTab] = useState('failures')

  // Extract failure instances from executions
  const failureInstances = useMemo(() => {
    const failures: FailureInstance[] = []

    executions.forEach(execution => {
      execution.testSuites.forEach(suite => {
        suite.testCases
          .filter(test => test.status === 'failed')
          .forEach(test => {
            failures.push({
              id: `${execution.id}-${suite.id}-${test.id}`,
              testId: test.id,
              testName: test.name,
              suiteName: suite.name,
              executionId: execution.id,
              errorMessage: test.errorMessage || 'Unknown error',
              stackTrace: test.stackTrace,
              severity: test.severity,
              timestamp: test.endTime || execution.startTime,
              environment: execution.environment.name,
              duration: test.duration || 0,
              tags: test.tags,
              metadata: test.metadata
            })
          })
      })
    })

    return failures.sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
  }, [executions])

  // Analyze failure patterns
  const failurePatterns = useMemo(() => {
    const patternMap = new Map<string, FailurePattern>()

    failureInstances.forEach(failure => {
      // Normalize error message to identify patterns
      const normalizedError = normalizeErrorMessage(failure.errorMessage)
      const category = categorizeFailure(failure.errorMessage)

      if (patternMap.has(normalizedError)) {
        const pattern = patternMap.get(normalizedError)!
        pattern.occurrences++
        pattern.tests.push(failure.testName)
        pattern.lastSeen = failure.timestamp
      } else {
        patternMap.set(normalizedError, {
          id: normalizedError,
          pattern: normalizedError,
          occurrences: 1,
          tests: [failure.testName],
          trend: 'stable',
          category,
          severity: failure.severity,
          firstSeen: failure.timestamp,
          lastSeen: failure.timestamp,
          suggestions: generateSuggestions(category, failure.errorMessage)
        })
      }
    })

    return Array.from(patternMap.values())
      .sort((a, b) => b.occurrences - a.occurrences)
  }, [failureInstances])

  // Calculate analytics
  const analytics = useMemo(() => {
    const totalTests = executions.reduce((sum, exec) => sum + exec.totalTests, 0)
    const totalFailures = failureInstances.length
    const uniqueFailures = new Set(failureInstances.map(f => f.testId)).size

    const topFailureReasons = failurePatterns
      .slice(0, 5)
      .map(pattern => ({ reason: pattern.pattern, count: pattern.occurrences }))

    const failuresByEnvironment = failureInstances.reduce((acc, failure) => {
      acc[failure.environment] = (acc[failure.environment] || 0) + 1
      return acc
    }, {} as Record<string, number>)

    const failuresByType = failurePatterns.reduce((acc, pattern) => {
      acc[pattern.category] = (acc[pattern.category] || 0) + pattern.occurrences
      return acc
    }, {} as Record<string, number>)

    return {
      totalFailures,
      uniqueFailures,
      failureRate: totalTests > 0 ? (totalFailures / totalTests) * 100 : 0,
      topFailureReasons,
      failuresByEnvironment,
      failuresByType,
      failureTrend: [] // This would be calculated from historical data
    }
  }, [failureInstances, failurePatterns, executions])

  // Filter failures
  const filteredFailures = failureInstances.filter(failure => {
    if (searchQuery && !failure.testName.toLowerCase().includes(searchQuery.toLowerCase()) &&
        !failure.errorMessage.toLowerCase().includes(searchQuery.toLowerCase())) {
      return false
    }
    if (severityFilter !== 'all' && failure.severity !== severityFilter) {
      return false
    }
    return true
  })

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Test Failure Analysis</h2>
          <p className="text-muted-foreground">Analyze and categorize test failures for better debugging</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm">
            <Download className="h-4 w-4 mr-2" />
            Export Report
          </Button>
        </div>
      </div>

      {/* Analytics Overview */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Failures</CardTitle>
            <Bug className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{analytics.totalFailures}</div>
            <p className="text-xs text-muted-foreground">
              {analytics.uniqueFailures} unique test failures
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Failure Rate</CardTitle>
            <TrendingUp className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{analytics.failureRate.toFixed(1)}%</div>
            <p className="text-xs text-muted-foreground">
              Of total test executions
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Top Pattern</CardTitle>
            <Target className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {analytics.topFailureReasons[0]?.count || 0}
            </div>
            <p className="text-xs text-muted-foreground truncate">
              {analytics.topFailureReasons[0]?.reason || 'No patterns'}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Patterns Found</CardTitle>
            <BarChart3 className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{failurePatterns.length}</div>
            <p className="text-xs text-muted-foreground">
              Distinct failure patterns
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Filters */}
      <div className="flex gap-4 items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search failures..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10"
          />
        </div>
        <Select value={severityFilter} onValueChange={(value) => setSeverityFilter(value as any)}>
          <SelectTrigger className="w-40">
            <SelectValue placeholder="Severity" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Severities</SelectItem>
            <SelectItem value="critical">Critical</SelectItem>
            <SelectItem value="high">High</SelectItem>
            <SelectItem value="medium">Medium</SelectItem>
            <SelectItem value="low">Low</SelectItem>
          </SelectContent>
        </Select>
        <Select value={categoryFilter} onValueChange={setCategoryFilter}>
          <SelectTrigger className="w-40">
            <SelectValue placeholder="Category" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Categories</SelectItem>
            <SelectItem value="assertion">Assertion</SelectItem>
            <SelectItem value="timeout">Timeout</SelectItem>
            <SelectItem value="network">Network</SelectItem>
            <SelectItem value="dependency">Dependency</SelectItem>
            <SelectItem value="environment">Environment</SelectItem>
            <SelectItem value="other">Other</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Main Content */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList>
          <TabsTrigger value="failures">Failures</TabsTrigger>
          <TabsTrigger value="patterns">Patterns</TabsTrigger>
          <TabsTrigger value="analytics">Analytics</TabsTrigger>
        </TabsList>

        <TabsContent value="failures" className="space-y-4">
          <FailuresList
            failures={filteredFailures}
            selectedFailure={selectedFailure}
            onSelectFailure={setSelectedFailure}
            onCreateIssue={onCreateIssue}
            onRetryTest={onRetryTest}
          />
        </TabsContent>

        <TabsContent value="patterns" className="space-y-4">
          <PatternsAnalysis patterns={failurePatterns} />
        </TabsContent>

        <TabsContent value="analytics" className="space-y-4">
          <AnalyticsDashboard analytics={analytics} />
        </TabsContent>
      </Tabs>
    </div>
  )
}

// Failures List Component
function FailuresList({
  failures,
  selectedFailure,
  onSelectFailure,
  onCreateIssue,
  onRetryTest
}: {
  failures: FailureInstance[]
  selectedFailure: FailureInstance | null
  onSelectFailure: (failure: FailureInstance) => void
  onCreateIssue?: (failure: FailureInstance) => void
  onRetryTest?: (testId: string) => void
}) {
  const getSeverityColor = (severity: TestSeverity) => {
    switch (severity) {
      case 'critical': return 'bg-red-500'
      case 'high': return 'bg-orange-500'
      case 'medium': return 'bg-yellow-500'
      case 'low': return 'bg-blue-500'
      default: return 'bg-gray-500'
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Failures List */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Failures</CardTitle>
          <CardDescription>{failures.length} failed tests found</CardDescription>
        </CardHeader>
        <CardContent>
          <ScrollArea className="h-96">
            <div className="space-y-2">
              {failures.map((failure) => (
                <div
                  key={failure.id}
                  className={`p-3 border rounded cursor-pointer transition-colors hover:bg-muted/50 ${
                    selectedFailure?.id === failure.id ? 'ring-2 ring-primary' : ''
                  }`}
                  onClick={() => onSelectFailure(failure)}
                >
                  <div className="flex items-center justify-between mb-2">
                    <h4 className="font-medium truncate">{failure.testName}</h4>
                    <Badge className={`text-white ${getSeverityColor(failure.severity)}`}>
                      {failure.severity}
                    </Badge>
                  </div>
                  <p className="text-sm text-muted-foreground mb-2">
                    {failure.suiteName} • {failure.environment}
                  </p>
                  <p className="text-xs text-red-600 truncate mb-2">
                    {failure.errorMessage}
                  </p>
                  <div className="flex justify-between items-center text-xs text-muted-foreground">
                    <span>{new Date(failure.timestamp).toLocaleString()}</span>
                    <span>{failure.duration}ms</span>
                  </div>
                </div>
              ))}
            </div>
          </ScrollArea>
        </CardContent>
      </Card>

      {/* Failure Details */}
      <Card>
        <CardHeader>
          <CardTitle>Failure Details</CardTitle>
          <CardDescription>
            {selectedFailure ? 'Detailed analysis and actions' : 'Select a failure to view details'}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {selectedFailure ? (
            <FailureDetails
              failure={selectedFailure}
              onCreateIssue={onCreateIssue}
              onRetryTest={onRetryTest}
            />
          ) : (
            <div className="flex items-center justify-center h-40 text-muted-foreground">
              Select a failure from the list to view details
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

// Failure Details Component
function FailureDetails({
  failure,
  onCreateIssue,
  onRetryTest
}: {
  failure: FailureInstance
  onCreateIssue?: (failure: FailureInstance) => void
  onRetryTest?: (testId: string) => void
}) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="font-medium mb-2">{failure.testName}</h3>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <Label>Suite</Label>
            <p>{failure.suiteName}</p>
          </div>
          <div>
            <Label>Environment</Label>
            <p>{failure.environment}</p>
          </div>
          <div>
            <Label>Timestamp</Label>
            <p>{new Date(failure.timestamp).toLocaleString()}</p>
          </div>
          <div>
            <Label>Duration</Label>
            <p>{failure.duration}ms</p>
          </div>
        </div>
      </div>

      <div>
        <Label>Error Message</Label>
        <Alert className="mt-2">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Test Failure</AlertTitle>
          <AlertDescription className="mt-2">
            {failure.errorMessage}
          </AlertDescription>
        </Alert>
      </div>

      {failure.stackTrace && (
        <div>
          <Label>Stack Trace</Label>
          <ScrollArea className="h-32 mt-2">
            <pre className="text-xs bg-muted p-3 rounded">
              {failure.stackTrace}
            </pre>
          </ScrollArea>
        </div>
      )}

      {failure.tags.length > 0 && (
        <div>
          <Label>Tags</Label>
          <div className="flex gap-1 mt-2">
            {failure.tags.map((tag) => (
              <Badge key={tag} variant="outline" className="text-xs">
                {tag}
              </Badge>
            ))}
          </div>
        </div>
      )}

      <div className="flex gap-2 pt-4">
        {onRetryTest && (
          <Button size="sm" onClick={() => onRetryTest(failure.testId)}>
            Retry Test
          </Button>
        )}
        {onCreateIssue && (
          <Button size="sm" variant="outline" onClick={() => onCreateIssue(failure)}>
            <Bug className="h-4 w-4 mr-2" />
            Create Issue
          </Button>
        )}
        <Button size="sm" variant="outline">
          <Copy className="h-4 w-4 mr-2" />
          Copy Details
        </Button>
      </div>
    </div>
  )
}

// Patterns Analysis Component
function PatternsAnalysis({ patterns }: { patterns: FailurePattern[] }) {
  return (
    <div className="space-y-4">
      {patterns.map((pattern) => (
        <Card key={pattern.id}>
          <CardHeader>
            <div className="flex justify-between items-start">
              <div>
                <CardTitle className="text-lg">{pattern.pattern}</CardTitle>
                <CardDescription>
                  {pattern.occurrences} occurrences • {pattern.category} category
                </CardDescription>
              </div>
              <Badge variant={pattern.severity === 'critical' ? 'destructive' : 'secondary'}>
                {pattern.severity}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <Label>First Seen</Label>
                  <p>{new Date(pattern.firstSeen).toLocaleString()}</p>
                </div>
                <div>
                  <Label>Last Seen</Label>
                  <p>{new Date(pattern.lastSeen).toLocaleString()}</p>
                </div>
              </div>

              <div>
                <Label>Affected Tests ({pattern.tests.length})</Label>
                <div className="mt-2 max-h-20 overflow-y-auto">
                  {pattern.tests.slice(0, 5).map((test, index) => (
                    <div key={index} className="text-sm text-muted-foreground">
                      {test}
                    </div>
                  ))}
                  {pattern.tests.length > 5 && (
                    <div className="text-sm text-muted-foreground">
                      +{pattern.tests.length - 5} more tests
                    </div>
                  )}
                </div>
              </div>

              {pattern.suggestions.length > 0 && (
                <div>
                  <Label>Suggestions</Label>
                  <ul className="mt-2 space-y-1">
                    {pattern.suggestions.map((suggestion, index) => (
                      <li key={index} className="text-sm text-muted-foreground">
                        • {suggestion}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

// Analytics Dashboard Component
function AnalyticsDashboard({ analytics }: { analytics: FailureAnalytics }) {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Top Failure Reasons */}
      <Card>
        <CardHeader>
          <CardTitle>Top Failure Reasons</CardTitle>
          <CardDescription>Most common failure patterns</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {analytics.topFailureReasons.map((reason, index) => (
              <div key={index} className="flex justify-between items-center">
                <span className="text-sm truncate flex-1">{reason.reason}</span>
                <Badge variant="outline">{reason.count}</Badge>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Failures by Environment */}
      <Card>
        <CardHeader>
          <CardTitle>Failures by Environment</CardTitle>
          <CardDescription>Distribution across environments</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {Object.entries(analytics.failuresByEnvironment).map(([env, count]) => (
              <div key={env} className="flex justify-between items-center">
                <span className="text-sm">{env}</span>
                <Badge variant="outline">{count}</Badge>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Failures by Type */}
      <Card>
        <CardHeader>
          <CardTitle>Failures by Type</CardTitle>
          <CardDescription>Categorized failure types</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {Object.entries(analytics.failuresByType).map(([type, count]) => (
              <div key={type} className="flex justify-between items-center">
                <span className="text-sm capitalize">{type}</span>
                <Badge variant="outline">{count}</Badge>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

// Utility functions
function normalizeErrorMessage(errorMessage: string): string {
  // Remove specific values and normalize patterns
  return errorMessage
    .replace(/\d+/g, 'NUMBER')
    .replace(/[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}/gi, 'UUID')
    .replace(/https?:\/\/[^\s]+/g, 'URL')
    .replace(/"[^"]*"/g, 'STRING')
    .toLowerCase()
    .trim()
}

function categorizeFailure(errorMessage: string): FailurePattern['category'] {
  const message = errorMessage.toLowerCase()

  if (message.includes('timeout') || message.includes('timed out')) {
    return 'timeout'
  } else if (message.includes('network') || message.includes('connection') || message.includes('http')) {
    return 'network'
  } else if (message.includes('assert') || message.includes('expect') || message.includes('should')) {
    return 'assertion'
  } else if (message.includes('dependency') || message.includes('module') || message.includes('import')) {
    return 'dependency'
  } else if (message.includes('environment') || message.includes('config') || message.includes('variable')) {
    return 'environment'
  } else {
    return 'other'
  }
}

function generateSuggestions(category: FailurePattern['category'], errorMessage: string): string[] {
  const suggestions: string[] = []

  switch (category) {
    case 'timeout':
      suggestions.push('Increase timeout values', 'Check for performance bottlenecks', 'Verify network connectivity')
      break
    case 'network':
      suggestions.push('Check network configuration', 'Verify service endpoints', 'Review firewall settings')
      break
    case 'assertion':
      suggestions.push('Review test expectations', 'Check test data', 'Verify application logic')
      break
    case 'dependency':
      suggestions.push('Update dependencies', 'Check module availability', 'Verify import paths')
      break
    case 'environment':
      suggestions.push('Check environment variables', 'Verify configuration files', 'Review deployment settings')
      break
    default:
      suggestions.push('Review error details', 'Check application logs', 'Contact development team')
  }

  return suggestions
}