"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Badge } from "@/components/ui/badge"
import { TrendingUp, TrendingDown, Minus } from "lucide-react"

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

interface QualityMetricsChartProps {
  data: QualityGate[]
  showTrends?: boolean
}

// Mock historical data for trends
const generateTrendData = (current: number) => {
  const trend = Math.random() > 0.5 ? 1 : -1
  const change = Math.random() * 10 * trend
  return {
    previous: Math.max(0, Math.min(100, current - change)),
    change: change,
    trend: change > 0 ? "up" : change < 0 ? "down" : "stable"
  }
}

const metricColors = {
  testCoverage: "bg-blue-500",
  codeQuality: "bg-green-500",
  securityScore: "bg-orange-500",
  performanceScore: "bg-purple-500"
}

const metricLabels = {
  testCoverage: "Test Coverage",
  codeQuality: "Code Quality",
  securityScore: "Security Score",
  performanceScore: "Performance"
}

export function QualityMetricsChart({ data, showTrends = false }: QualityMetricsChartProps) {
  const [selectedMetric, setSelectedMetric] = useState<keyof QualityGate["metrics"]>("testCoverage")
  const [timeRange, setTimeRange] = useState("7d")

  // Calculate average metrics across all gates
  const averageMetrics = data.reduce((acc, gate) => {
    Object.keys(gate.metrics).forEach(key => {
      const metricKey = key as keyof QualityGate["metrics"]
      acc[metricKey] = (acc[metricKey] || 0) + gate.metrics[metricKey]
    })
    return acc
  }, {} as QualityGate["metrics"])

  Object.keys(averageMetrics).forEach(key => {
    const metricKey = key as keyof QualityGate["metrics"]
    averageMetrics[metricKey] = averageMetrics[metricKey] / data.length
  })

  const getTrendIcon = (trend: string) => {
    switch (trend) {
      case "up":
        return <TrendingUp className="h-4 w-4 text-green-500" />
      case "down":
        return <TrendingDown className="h-4 w-4 text-red-500" />
      default:
        return <Minus className="h-4 w-4 text-gray-500" />
    }
  }

  if (showTrends) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-4">
          <Select value={timeRange} onValueChange={setTimeRange}>
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="1d">1 Day</SelectItem>
              <SelectItem value="7d">7 Days</SelectItem>
              <SelectItem value="30d">30 Days</SelectItem>
              <SelectItem value="90d">90 Days</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {Object.entries(metricLabels).map(([key, label]) => {
            const metricKey = key as keyof QualityGate["metrics"]
            const value = averageMetrics[metricKey]
            const trendData = generateTrendData(value)

            return (
              <Card key={key}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium">{label}</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="flex items-center justify-between">
                    <span className="text-2xl font-bold">{value.toFixed(1)}%</span>
                    <div className="flex items-center gap-1">
                      {getTrendIcon(trendData.trend)}
                      <span className={`text-sm ${
                        trendData.trend === "up" ? "text-green-500" :
                        trendData.trend === "down" ? "text-red-500" : "text-gray-500"
                      }`}>
                        {Math.abs(trendData.change).toFixed(1)}%
                      </span>
                    </div>
                  </div>

                  {/* Simple bar chart representation */}
                  <div className="mt-3 space-y-1">
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>Previous</span>
                      <span>Current</span>
                    </div>
                    <div className="h-2 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
                      <div
                        className={`h-full ${metricColors[metricKey]} transition-all duration-300`}
                        style={{ width: `${value}%` }}
                      />
                    </div>
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>

        {/* Detailed trend chart area */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Quality Metrics Trend</CardTitle>
                <CardDescription>
                  Showing {metricLabels[selectedMetric]} over the last {timeRange}
                </CardDescription>
              </div>
              <Select value={selectedMetric} onValueChange={(value) => setSelectedMetric(value as keyof QualityGate["metrics"])}>
                <SelectTrigger className="w-48">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {Object.entries(metricLabels).map(([key, label]) => (
                    <SelectItem key={key} value={key}>{label}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </CardHeader>
          <CardContent>
            {/* Placeholder for actual chart library integration */}
            <div className="h-64 flex items-center justify-center border border-dashed border-gray-300 dark:border-gray-600 rounded-lg">
              <div className="text-center text-muted-foreground">
                <div className="text-lg font-medium">Trend Chart</div>
                <div className="text-sm">
                  {metricLabels[selectedMetric]} visualization would appear here
                </div>
                <div className="text-xs mt-2">
                  Integration with Chart.js or Recharts recommended
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {/* Metrics Overview */}
      <div className="grid gap-3">
        {Object.entries(metricLabels).map(([key, label]) => {
          const metricKey = key as keyof QualityGate["metrics"]
          const value = averageMetrics[metricKey]
          const isGood = value >= 80

          return (
            <div key={key} className="flex items-center justify-between p-3 border rounded-lg">
              <div className="flex items-center gap-3">
                <div className={`w-3 h-3 rounded-full ${metricColors[metricKey]}`} />
                <span className="text-sm font-medium">{label}</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold">{value.toFixed(1)}%</span>
                <Badge variant={isGood ? "default" : "destructive"} className="text-xs">
                  {isGood ? "Good" : "Needs Improvement"}
                </Badge>
              </div>
            </div>
          )
        })}
      </div>

      {/* Individual Gate Metrics */}
      <div className="space-y-3">
        <h4 className="text-sm font-medium text-muted-foreground">Quality Gates Performance</h4>
        {data.map((gate) => (
          <Card key={gate.id} className="p-4">
            <div className="flex items-center justify-between mb-3">
              <h5 className="font-medium">{gate.name}</h5>
              <Badge variant={gate.status === "passing" ? "default" : "destructive"}>
                {gate.score}%
              </Badge>
            </div>

            <div className="grid grid-cols-2 gap-3">
              {Object.entries(gate.metrics).map(([key, value]) => {
                const metricKey = key as keyof QualityGate["metrics"]
                return (
                  <div key={key} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span>{metricLabels[metricKey]}</span>
                      <span>{value}%</span>
                    </div>
                    <div className="h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
                      <div
                        className={`h-full ${metricColors[metricKey]} transition-all duration-300`}
                        style={{ width: `${value}%` }}
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}