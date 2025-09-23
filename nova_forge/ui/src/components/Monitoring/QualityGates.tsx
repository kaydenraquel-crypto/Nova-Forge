"use client"

import { useState } from 'react'
import { Shield, TestTube, FileText, Play, AlertTriangle, CheckCircle } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { Badge } from '@/components/ui/badge'
import { useMonitoring } from '@/hooks/useMonitoring'

export function QualityGates() {
  const { qualityMetrics, triggerQualityScan, loading } = useMonitoring()
  const [scanning, setScanning] = useState(false)

  const handleScan = async () => {
    setScanning(true)
    try {
      await triggerQualityScan()
    } catch (err) {
      console.error('Failed to trigger quality scan:', err)
    } finally {
      setScanning(false)
    }
  }

  const getMetricIcon = (metricName: string) => {
    switch (metricName) {
      case 'test_coverage': return TestTube
      case 'security_score': return Shield
      case 'documentation_coverage': return FileText
      case 'type_hints_coverage': return FileText
      default: return CheckCircle
    }
  }

  const getMetricColor = (isPassing: boolean) => {
    return isPassing ? 'text-green-500' : 'text-red-500'
  }

  const overallQualityScore = qualityMetrics.length > 0
    ? qualityMetrics.reduce((sum, metric) => sum + metric.value, 0) / qualityMetrics.length
    : 0

  const passingMetrics = qualityMetrics.filter(m => m.is_passing).length

  return (
    <div className="space-y-6">
      {/* Quality Overview */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center">
                <Shield className="h-5 w-5 mr-2 text-blue-500" />
                Quality Gate Enforcement
              </CardTitle>
              <CardDescription>
                Monitor code quality, test coverage, and security metrics
              </CardDescription>
            </div>
            <Button
              onClick={handleScan}
              disabled={scanning || loading}
              className="flex items-center space-x-2"
            >
              <Play className={`h-4 w-4 ${scanning ? 'animate-spin' : ''}`} />
              <span>Run Quality Scan</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="text-center">
              <p className="text-3xl font-bold text-blue-500">{overallQualityScore.toFixed(1)}%</p>
              <p className="text-sm text-muted-foreground">Overall Quality Score</p>
              <Progress value={overallQualityScore} className="mt-2" />
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold text-green-500">{passingMetrics}</p>
              <p className="text-sm text-muted-foreground">Passing Gates</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold text-red-500">{qualityMetrics.length - passingMetrics}</p>
              <p className="text-sm text-muted-foreground">Failing Gates</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Quality Metrics */}
      <div className="grid gap-6 md:grid-cols-2">
        {qualityMetrics.length === 0 ? (
          <Card className="md:col-span-2">
            <CardContent className="flex items-center justify-center py-8">
              <div className="text-center">
                <TestTube className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
                <h3 className="text-lg font-semibold mb-2">No Quality Data</h3>
                <p className="text-muted-foreground">Run a quality scan to see metrics.</p>
              </div>
            </CardContent>
          </Card>
        ) : (
          qualityMetrics.map((metric, index) => {
            const Icon = getMetricIcon(metric.metric_name)
            const colorClass = getMetricColor(metric.is_passing)

            return (
              <Card key={index} className={`border-2 ${metric.is_passing ? 'border-green-200 bg-green-50/50' : 'border-red-200 bg-red-50/50'}`}>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center justify-between">
                    <div className="flex items-center">
                      <Icon className={`h-5 w-5 mr-2 ${colorClass}`} />
                      <span className="capitalize">{metric.metric_name.replace('_', ' ')}</span>
                    </div>
                    <Badge variant={metric.is_passing ? 'default' : 'destructive'}>
                      {metric.is_passing ? 'PASS' : 'FAIL'}
                    </Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-muted-foreground">Current Value</span>
                      <span className={`text-lg font-bold ${colorClass}`}>
                        {metric.value.toFixed(1)}%
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-muted-foreground">Threshold</span>
                      <span className="text-sm font-medium">{metric.threshold.toFixed(1)}%</span>
                    </div>
                    <Progress
                      value={metric.value}
                      className="h-2"
                    />
                    <div className="text-xs text-muted-foreground">
                      Last measured: {new Date(metric.measured_at).toLocaleString()}
                    </div>

                    {/* Metric Details */}
                    {Object.keys(metric.details).length > 0 && (
                      <div className="mt-4 p-3 bg-muted rounded-lg">
                        <h4 className="font-medium mb-2">Details</h4>
                        <div className="grid gap-2 text-sm">
                          {Object.entries(metric.details).map(([key, value]) => (
                            <div key={key} className="flex justify-between">
                              <span className="text-muted-foreground capitalize">{key.replace('_', ' ')}:</span>
                              <span className="font-medium">{String(value)}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            )
          })
        )}
      </div>

      {/* Quality Recommendations */}
      <Card>
        <CardHeader>
          <CardTitle>Quality Recommendations</CardTitle>
          <CardDescription>
            Actions to improve code quality and maintain standards
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {qualityMetrics.filter(m => !m.is_passing).map((metric, index) => (
              <div key={index} className="flex items-start p-3 border rounded-lg bg-yellow-50">
                <AlertTriangle className="h-4 w-4 text-yellow-500 mr-3 mt-0.5" />
                <div>
                  <div className="font-medium">
                    Improve {metric.metric_name.replace('_', ' ')}
                  </div>
                  <div className="text-sm text-muted-foreground">
                    Current: {metric.value.toFixed(1)}% | Target: {metric.threshold.toFixed(1)}% |
                    Gap: {(metric.threshold - metric.value).toFixed(1)}%
                  </div>
                  <div className="text-sm text-green-600 mt-1">
                    {getRecommendation(metric.metric_name, metric.threshold - metric.value)}
                  </div>
                </div>
              </div>
            ))}

            {qualityMetrics.length > 0 && qualityMetrics.every(m => m.is_passing) && (
              <div className="flex items-center p-3 border rounded-lg bg-green-50">
                <CheckCircle className="h-4 w-4 text-green-500 mr-3" />
                <span className="text-sm">All quality gates are passing! Great work maintaining high standards.</span>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Quality Trends */}
      <Card>
        <CardHeader>
          <CardTitle>Quality Trends</CardTitle>
          <CardDescription>
            Historical view of quality metrics over time
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8">
            <div className="text-muted-foreground">
              Quality trends chart would be displayed here with historical data visualization
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function getRecommendation(metricName: string, gap: number): string {
  switch (metricName) {
    case 'test_coverage':
      return `Add ${Math.ceil(gap)}% more test coverage. Focus on untested functions and edge cases.`
    case 'security_score':
      return `Address security vulnerabilities. Run security scans and fix identified issues.`
    case 'documentation_coverage':
      return `Add docstrings to ${Math.ceil(gap)}% more functions. Include usage examples and parameter descriptions.`
    case 'type_hints_coverage':
      return `Add type hints to ${Math.ceil(gap)}% more functions. Use proper typing annotations for better code clarity.`
    default:
      return `Improve metric by ${gap.toFixed(1)}% to meet quality standards.`
  }
}