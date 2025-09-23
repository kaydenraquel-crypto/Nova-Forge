"use client"

import { TrendingUp, Clock, CheckCircle, AlertTriangle, Users } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { useMonitoring } from '@/hooks/useMonitoring'

export function ProgressTracker() {
  const { progressData, loading } = useMonitoring()

  if (loading) {
    return (
      <div className="space-y-6">
        <Card>
          <CardContent className="flex items-center justify-center py-8">
            <Clock className="h-8 w-8 animate-spin" />
          </CardContent>
        </Card>
      </div>
    )
  }

  const velocity = progressData?.velocity || 0
  const utilization = progressData?.agent_utilization || 0
  const tasksStarted = progressData?.tasks_started || 0
  const tasksCompleted = progressData?.tasks_completed || 0
  const tasksBlocked = progressData?.tasks_blocked || 0
  const bottlenecks = progressData?.bottlenecks || []

  const totalTasks = tasksStarted + tasksCompleted + tasksBlocked
  const completionRate = totalTasks > 0 ? (tasksCompleted / totalTasks) * 100 : 0

  return (
    <div className="space-y-6">
      {/* Progress Overview */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium flex items-center">
              <TrendingUp className="h-4 w-4 mr-2 text-green-500" />
              Velocity
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{velocity.toFixed(1)}</div>
            <p className="text-xs text-muted-foreground">tasks per day</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium flex items-center">
              <Users className="h-4 w-4 mr-2 text-blue-500" />
              Agent Utilization
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{utilization.toFixed(0)}%</div>
            <Progress value={utilization} className="mt-2" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium flex items-center">
              <CheckCircle className="h-4 w-4 mr-2 text-green-500" />
              Completion Rate
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{completionRate.toFixed(0)}%</div>
            <Progress value={completionRate} className="mt-2" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium flex items-center">
              <Clock className="h-4 w-4 mr-2 text-yellow-500" />
              Blocked Tasks
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-red-500">{tasksBlocked}</div>
            <p className="text-xs text-muted-foreground">requiring attention</p>
          </CardContent>
        </Card>
      </div>

      {/* Task Breakdown */}
      <Card>
        <CardHeader>
          <CardTitle>Task Status Breakdown</CardTitle>
          <CardDescription>
            Current distribution of task states across the system
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-6 md:grid-cols-3">
            <div className="text-center p-6 border rounded-lg bg-blue-50">
              <div className="text-3xl font-bold text-blue-600">{tasksStarted}</div>
              <div className="text-sm text-blue-600 font-medium">Started Today</div>
              <div className="text-xs text-muted-foreground mt-1">In progress</div>
            </div>
            <div className="text-center p-6 border rounded-lg bg-green-50">
              <div className="text-3xl font-bold text-green-600">{tasksCompleted}</div>
              <div className="text-sm text-green-600 font-medium">Completed Today</div>
              <div className="text-xs text-muted-foreground mt-1">Successfully finished</div>
            </div>
            <div className="text-center p-6 border rounded-lg bg-red-50">
              <div className="text-3xl font-bold text-red-600">{tasksBlocked}</div>
              <div className="text-sm text-red-600 font-medium">Blocked</div>
              <div className="text-xs text-muted-foreground mt-1">Waiting for resolution</div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Bottlenecks */}
      {bottlenecks.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center">
              <AlertTriangle className="h-5 w-5 mr-2 text-yellow-500" />
              Current Bottlenecks
            </CardTitle>
            <CardDescription>
              Issues identified that are slowing down progress
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {bottlenecks.map((bottleneck, index) => (
                <div key={index} className="flex items-center p-3 border rounded-lg bg-yellow-50">
                  <AlertTriangle className="h-4 w-4 text-yellow-500 mr-3" />
                  <span className="text-sm">{bottleneck}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Progress Timeline */}
      <Card>
        <CardHeader>
          <CardTitle>Progress Timeline</CardTitle>
          <CardDescription>
            Daily progress tracking over time
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {progressData && (
              <div className="flex items-center justify-between p-4 border rounded-lg">
                <div className="flex items-center space-x-4">
                  <div className="text-center">
                    <div className="text-sm font-medium">Date</div>
                    <div className="text-xs text-muted-foreground">
                      {new Date(progressData.date).toLocaleDateString()}
                    </div>
                  </div>
                  <div className="text-center">
                    <div className="text-sm font-medium">Velocity</div>
                    <div className="text-lg font-bold text-green-600">{velocity.toFixed(1)}</div>
                  </div>
                  <div className="text-center">
                    <div className="text-sm font-medium">Utilization</div>
                    <div className="text-lg font-bold text-blue-600">{utilization.toFixed(0)}%</div>
                  </div>
                  <div className="text-center">
                    <div className="text-sm font-medium">Completed</div>
                    <div className="text-lg font-bold text-green-600">{tasksCompleted}</div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Recommendations */}
      <Card>
        <CardHeader>
          <CardTitle>Performance Recommendations</CardTitle>
          <CardDescription>
            Suggestions to improve development velocity
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {velocity < 2 && (
              <div className="flex items-start p-3 border rounded-lg bg-yellow-50">
                <AlertTriangle className="h-4 w-4 text-yellow-500 mr-3 mt-0.5" />
                <div>
                  <div className="font-medium">Low Velocity Detected</div>
                  <div className="text-sm text-muted-foreground">
                    Current velocity is {velocity.toFixed(1)} tasks/day. Consider addressing bottlenecks or increasing agent capacity.
                  </div>
                </div>
              </div>
            )}
            {tasksBlocked > 3 && (
              <div className="flex items-start p-3 border rounded-lg bg-red-50">
                <AlertTriangle className="h-4 w-4 text-red-500 mr-3 mt-0.5" />
                <div>
                  <div className="font-medium">High Blocked Task Count</div>
                  <div className="text-sm text-muted-foreground">
                    {tasksBlocked} tasks are currently blocked. Review dependencies and resolve blockers.
                  </div>
                </div>
              </div>
            )}
            {utilization < 60 && (
              <div className="flex items-start p-3 border rounded-lg bg-blue-50">
                <AlertTriangle className="h-4 w-4 text-blue-500 mr-3 mt-0.5" />
                <div>
                  <div className="font-medium">Low Agent Utilization</div>
                  <div className="text-sm text-muted-foreground">
                    Agent utilization is at {utilization.toFixed(0)}%. Consider optimizing task distribution or increasing workload.
                  </div>
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}