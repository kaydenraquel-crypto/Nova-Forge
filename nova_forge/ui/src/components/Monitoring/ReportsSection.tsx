"use client"

import { useState } from 'react'
import { FileText, Download, Calendar, TrendingUp, Plus, Eye } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { useMonitoring } from '@/hooks/useMonitoring'

export function ReportsSection() {
  const { dailyReports, generateDailyReport, loading } = useMonitoring()
  const [generating, setGenerating] = useState(false)

  const handleGenerateReport = async () => {
    setGenerating(true)
    try {
      await generateDailyReport()
    } catch (err) {
      console.error('Failed to generate daily report:', err)
    } finally {
      setGenerating(false)
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'green': return 'text-green-500 bg-green-100'
      case 'yellow': return 'text-yellow-600 bg-yellow-100'
      case 'red': return 'text-red-500 bg-red-100'
      default: return 'text-gray-500 bg-gray-100'
    }
  }

  return (
    <div className="space-y-6">
      {/* Reports Header */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center">
                <FileText className="h-5 w-5 mr-2 text-blue-500" />
                Monitoring Reports
              </CardTitle>
              <CardDescription>
                Generate and manage comprehensive monitoring reports
              </CardDescription>
            </div>
            <Button
              onClick={handleGenerateReport}
              disabled={generating || loading}
              className="flex items-center space-x-2"
            >
              <Plus className={`h-4 w-4 ${generating ? 'animate-spin' : ''}`} />
              <span>Generate Daily Report</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-4">
            <div className="text-center">
              <p className="text-2xl font-bold">{dailyReports.length}</p>
              <p className="text-sm text-muted-foreground">Total Reports</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold">1</p>
              <p className="text-sm text-muted-foreground">Reports Today</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold">7</p>
              <p className="text-sm text-muted-foreground">Weekly Average</p>
            </div>
            <div className="text-center">
              <p className="text-2xl font-bold">100%</p>
              <p className="text-sm text-muted-foreground">Automation Rate</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Daily Reports */}
      <Card>
        <CardHeader>
          <CardTitle>Daily Reports</CardTitle>
          <CardDescription>
            Automated daily monitoring summaries and recommendations
          </CardDescription>
        </CardHeader>
        <CardContent>
          {dailyReports.length === 0 ? (
            <div className="text-center py-8">
              <FileText className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
              <h3 className="text-lg font-semibold mb-2">No Reports Generated</h3>
              <p className="text-muted-foreground">Generate your first daily report to see comprehensive monitoring data.</p>
            </div>
          ) : (
            <div className="space-y-4">
              {dailyReports.map((report, index) => (
                <Card key={index} className="border-2">
                  <CardHeader className="pb-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-3">
                        <Calendar className="h-5 w-5 text-blue-500" />
                        <div>
                          <CardTitle className="text-lg">
                            Daily Report - {new Date(report.report_date).toLocaleDateString()}
                          </CardTitle>
                          <CardDescription>
                            Generated {new Date(report.created_at).toLocaleString()}
                          </CardDescription>
                        </div>
                      </div>
                      <div className="flex items-center space-x-2">
                        <Badge className={getStatusColor(report.overall_status)}>
                          {report.overall_status.toUpperCase()}
                        </Badge>
                        <Button variant="outline" size="sm">
                          <Eye className="h-4 w-4 mr-1" />
                          View
                        </Button>
                        <Button variant="outline" size="sm">
                          <Download className="h-4 w-4 mr-1" />
                          Export
                        </Button>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4 mb-4">
                      <div className="text-center p-3 border rounded">
                        <p className="text-lg font-bold text-green-500">{(report.compliance_score * 100).toFixed(0)}%</p>
                        <p className="text-xs text-muted-foreground">Compliance</p>
                      </div>
                      <div className="text-center p-3 border rounded">
                        <p className="text-lg font-bold text-blue-500">{report.progress_score.toFixed(1)}</p>
                        <p className="text-xs text-muted-foreground">Velocity</p>
                      </div>
                      <div className="text-center p-3 border rounded">
                        <p className="text-lg font-bold text-purple-500">{report.quality_score.toFixed(0)}%</p>
                        <p className="text-xs text-muted-foreground">Quality</p>
                      </div>
                      <div className="text-center p-3 border rounded">
                        <p className="text-lg font-bold text-orange-500">{(report.integration_score * 100).toFixed(0)}%</p>
                        <p className="text-xs text-muted-foreground">Integration</p>
                      </div>
                    </div>

                    {/* Critical Issues */}
                    {report.critical_issues.length > 0 && (
                      <div className="mb-4">
                        <h4 className="font-medium mb-2 text-red-600">Critical Issues</h4>
                        <ul className="list-disc list-inside space-y-1">
                          {report.critical_issues.map((issue, issueIndex) => (
                            <li key={issueIndex} className="text-sm text-red-600">{issue}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Recommendations */}
                    {report.recommendations.length > 0 && (
                      <div>
                        <h4 className="font-medium mb-2 text-green-600">Recommendations</h4>
                        <ul className="list-disc list-inside space-y-1">
                          {report.recommendations.map((rec, recIndex) => (
                            <li key={recIndex} className="text-sm text-green-600">{rec}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="flex items-center justify-between mt-4 pt-3 border-t">
                      <span className="text-sm text-muted-foreground">
                        {report.active_alerts} active alerts
                      </span>
                      <span className="text-sm text-muted-foreground">
                        Status: {report.overall_status}
                      </span>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Report Templates */}
      <Card>
        <CardHeader>
          <CardTitle>Report Templates</CardTitle>
          <CardDescription>
            Customize and schedule different types of monitoring reports
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            <Card className="border-2 border-dashed">
              <CardContent className="p-6 text-center">
                <FileText className="h-8 w-8 mx-auto mb-3 text-blue-500" />
                <h3 className="font-semibold mb-2">Daily Summary</h3>
                <p className="text-sm text-muted-foreground mb-4">
                  Comprehensive daily monitoring overview
                </p>
                <Button variant="outline" size="sm">
                  Configure
                </Button>
              </CardContent>
            </Card>

            <Card className="border-2 border-dashed">
              <CardContent className="p-6 text-center">
                <TrendingUp className="h-8 w-8 mx-auto mb-3 text-green-500" />
                <h3 className="font-semibold mb-2">Weekly Trends</h3>
                <p className="text-sm text-muted-foreground mb-4">
                  Progress and performance trend analysis
                </p>
                <Button variant="outline" size="sm">
                  Configure
                </Button>
              </CardContent>
            </Card>

            <Card className="border-2 border-dashed">
              <CardContent className="p-6 text-center">
                <Calendar className="h-8 w-8 mx-auto mb-3 text-purple-500" />
                <h3 className="font-semibold mb-2">Monthly Review</h3>
                <p className="text-sm text-muted-foreground mb-4">
                  Comprehensive monthly performance review
                </p>
                <Button variant="outline" size="sm">
                  Configure
                </Button>
              </CardContent>
            </Card>
          </div>
        </CardContent>
      </Card>

      {/* Report Analytics */}
      <Card>
        <CardHeader>
          <CardTitle>Report Analytics</CardTitle>
          <CardDescription>
            Insights and trends from historical monitoring data
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-6 md:grid-cols-2">
            <div>
              <h4 className="font-medium mb-3">System Health Trends</h4>
              <div className="h-32 bg-muted rounded flex items-center justify-center">
                <span className="text-muted-foreground">Chart visualization would be here</span>
              </div>
            </div>
            <div>
              <h4 className="font-medium mb-3">Alert Frequency</h4>
              <div className="h-32 bg-muted rounded flex items-center justify-center">
                <span className="text-muted-foreground">Chart visualization would be here</span>
              </div>
            </div>
          </div>

          <div className="mt-6">
            <h4 className="font-medium mb-3">Key Insights</h4>
            <div className="space-y-2">
              <div className="flex items-center justify-between p-2 bg-green-50 rounded">
                <span className="text-sm">Average system uptime improved by 15% this month</span>
                <TrendingUp className="h-4 w-4 text-green-500" />
              </div>
              <div className="flex items-center justify-between p-2 bg-blue-50 rounded">
                <span className="text-sm">Development velocity increased to 3.2 tasks/day</span>
                <TrendingUp className="h-4 w-4 text-blue-500" />
              </div>
              <div className="flex items-center justify-between p-2 bg-purple-50 rounded">
                <span className="text-sm">Code quality metrics consistently above 85%</span>
                <TrendingUp className="h-4 w-4 text-purple-500" />
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}