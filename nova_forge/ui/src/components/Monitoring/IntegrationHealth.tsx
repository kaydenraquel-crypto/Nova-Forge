"use client"

import { useState } from 'react'
import { Activity, Database, Globe, Zap, Play, CheckCircle, XCircle, Clock } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { useMonitoring } from '@/hooks/useMonitoring'

export function IntegrationHealth() {
  const { integrationHealth, triggerIntegrationScan, loading } = useMonitoring()
  const [scanning, setScanning] = useState(false)

  const handleScan = async () => {
    setScanning(true)
    try {
      await triggerIntegrationScan()
    } catch (err) {
      console.error('Failed to trigger integration scan:', err)
    } finally {
      setScanning(false)
    }
  }

  const getIntegrationIcon = (integrationPoint: string) => {
    switch (integrationPoint) {
      case 'database': return Database
      case 'redis': return Zap
      case 'api_endpoints': return Globe
      case 'mcp_connectors': return Activity
      default: return CheckCircle
    }
  }

  const healthyIntegrations = integrationHealth.filter(i => i.is_healthy).length
  const totalIntegrations = integrationHealth.length
  const healthScore = totalIntegrations > 0 ? (healthyIntegrations / totalIntegrations) * 100 : 0

  const averageResponseTime = integrationHealth.length > 0
    ? integrationHealth
        .filter(i => i.response_time !== undefined)
        .reduce((sum, i) => sum + (i.response_time || 0), 0) / integrationHealth.filter(i => i.response_time !== undefined).length
    : 0

  const totalErrorRate = integrationHealth.length > 0
    ? integrationHealth.reduce((sum, i) => sum + i.error_rate, 0) / integrationHealth.length
    : 0

  return (
    <div className="space-y-6">
      {/* Integration Overview */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center">
                <Activity className="h-5 w-5 mr-2 text-purple-500" />
                Integration Health Check
              </CardTitle>
              <CardDescription>
                Monitor health and performance of system integrations
              </CardDescription>
            </div>
            <Button
              onClick={handleScan}
              disabled={scanning || loading}
              className="flex items-center space-x-2"
            >
              <Play className={`h-4 w-4 ${scanning ? 'animate-spin' : ''}`} />
              <span>Run Health Check</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-4">
            <div className="text-center">
              <p className="text-3xl font-bold text-green-500">{healthScore.toFixed(0)}%</p>
              <p className="text-sm text-muted-foreground">Health Score</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold">{healthyIntegrations}/{totalIntegrations}</p>
              <p className="text-sm text-muted-foreground">Healthy Integrations</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold">{averageResponseTime.toFixed(0)}ms</p>
              <p className="text-sm text-muted-foreground">Avg Response Time</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold">{(totalErrorRate * 100).toFixed(1)}%</p>
              <p className="text-sm text-muted-foreground">Error Rate</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Integration Status Cards */}
      <div className="grid gap-6 md:grid-cols-2">
        {integrationHealth.length === 0 ? (
          <Card className="md:col-span-2">
            <CardContent className="flex items-center justify-center py-8">
              <div className="text-center">
                <Activity className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
                <h3 className="text-lg font-semibold mb-2">No Integration Data</h3>
                <p className="text-muted-foreground">Run a health check to see integration status.</p>
              </div>
            </CardContent>
          </Card>
        ) : (
          integrationHealth.map((integration, index) => {
            const Icon = getIntegrationIcon(integration.integration_point)

            return (
              <Card key={index} className={`border-2 ${integration.is_healthy ? 'border-green-200 bg-green-50/50' : 'border-red-200 bg-red-50/50'}`}>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center justify-between">
                    <div className="flex items-center">
                      <Icon className={`h-5 w-5 mr-2 ${integration.is_healthy ? 'text-green-500' : 'text-red-500'}`} />
                      <span className="capitalize">{integration.integration_point.replace('_', ' ')}</span>
                    </div>
                    <Badge variant={integration.is_healthy ? 'default' : 'destructive'}>
                      {integration.is_healthy ? 'HEALTHY' : 'UNHEALTHY'}
                    </Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    <div className="grid gap-2 text-sm">
                      {integration.response_time !== undefined && (
                        <div className="flex justify-between">
                          <span className="text-muted-foreground">Response Time:</span>
                          <span className={`font-medium ${integration.response_time > 1000 ? 'text-red-500' : integration.response_time > 500 ? 'text-yellow-500' : 'text-green-500'}`}>
                            {integration.response_time.toFixed(0)}ms
                          </span>
                        </div>
                      )}
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Error Rate:</span>
                        <span className={`font-medium ${integration.error_rate > 0.05 ? 'text-red-500' : integration.error_rate > 0.01 ? 'text-yellow-500' : 'text-green-500'}`}>
                          {(integration.error_rate * 100).toFixed(2)}%
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Last Check:</span>
                        <span className="font-medium">{new Date(integration.checked_at).toLocaleString()}</span>
                      </div>
                    </div>

                    {/* Dependencies */}
                    {integration.dependencies.length > 0 && (
                      <div>
                        <h4 className="font-medium mb-2">Dependencies</h4>
                        <div className="flex flex-wrap gap-1">
                          {integration.dependencies.map((dep, depIndex) => (
                            <Badge key={depIndex} variant="outline" className="text-xs">
                              {dep}
                            </Badge>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Last Error */}
                    {integration.last_error && (
                      <div>
                        <h4 className="font-medium mb-2 text-red-600">Last Error</h4>
                        <div className="text-xs text-red-600 bg-red-50 p-2 rounded border">
                          {integration.last_error}
                        </div>
                      </div>
                    )}

                    {/* Health Status Indicator */}
                    <div className="flex items-center justify-center pt-2">
                      {integration.is_healthy ? (
                        <div className="flex items-center text-green-600">
                          <CheckCircle className="h-4 w-4 mr-1" />
                          <span className="text-sm font-medium">Operational</span>
                        </div>
                      ) : (
                        <div className="flex items-center text-red-600">
                          <XCircle className="h-4 w-4 mr-1" />
                          <span className="text-sm font-medium">Issues Detected</span>
                        </div>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            )
          })
        )}
      </div>

      {/* Integration Dependencies Map */}
      <Card>
        <CardHeader>
          <CardTitle>Integration Dependencies</CardTitle>
          <CardDescription>
            Visual representation of system integration dependencies
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {integrationHealth.map((integration, index) => (
              <div key={index} className="flex items-center p-3 border rounded-lg">
                <div className="flex-1">
                  <div className="flex items-center space-x-2">
                    {getIntegrationIcon(integration.integration_point)({
                      className: `h-4 w-4 ${integration.is_healthy ? 'text-green-500' : 'text-red-500'}`
                    })}
                    <span className="font-medium capitalize">
                      {integration.integration_point.replace('_', ' ')}
                    </span>
                    {integration.is_healthy ? (
                      <CheckCircle className="h-4 w-4 text-green-500" />
                    ) : (
                      <XCircle className="h-4 w-4 text-red-500" />
                    )}
                  </div>
                  {integration.dependencies.length > 0 && (
                    <div className="mt-2 ml-6">
                      <span className="text-sm text-muted-foreground">Depends on: </span>
                      {integration.dependencies.map((dep, depIndex) => (
                        <Badge key={depIndex} variant="outline" className="ml-1 text-xs">
                          {dep}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>
                <div className="text-right text-sm text-muted-foreground">
                  {integration.response_time && `${integration.response_time.toFixed(0)}ms`}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Integration Recommendations */}
      <Card>
        <CardHeader>
          <CardTitle>Integration Recommendations</CardTitle>
          <CardDescription>
            Actions to improve integration health and performance
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {integrationHealth.filter(i => !i.is_healthy).map((integration, index) => (
              <div key={index} className="flex items-start p-3 border rounded-lg bg-red-50">
                <XCircle className="h-4 w-4 text-red-500 mr-3 mt-0.5" />
                <div>
                  <div className="font-medium">
                    Fix {integration.integration_point.replace('_', ' ')} integration
                  </div>
                  <div className="text-sm text-muted-foreground">
                    {integration.last_error || 'Integration is reporting unhealthy status'}
                  </div>
                  <div className="text-sm text-green-600 mt-1">
                    Check connection, verify credentials, and ensure service availability.
                  </div>
                </div>
              </div>
            ))}

            {integrationHealth.filter(i => i.response_time && i.response_time > 1000).map((integration, index) => (
              <div key={`slow-${index}`} className="flex items-start p-3 border rounded-lg bg-yellow-50">
                <Clock className="h-4 w-4 text-yellow-500 mr-3 mt-0.5" />
                <div>
                  <div className="font-medium">
                    Optimize {integration.integration_point.replace('_', ' ')} performance
                  </div>
                  <div className="text-sm text-muted-foreground">
                    Response time is {integration.response_time?.toFixed(0)}ms (above 1000ms threshold)
                  </div>
                  <div className="text-sm text-green-600 mt-1">
                    Consider connection pooling, caching, or infrastructure upgrades.
                  </div>
                </div>
              </div>
            ))}

            {integrationHealth.length > 0 && integrationHealth.every(i => i.is_healthy) && (
              <div className="flex items-center p-3 border rounded-lg bg-green-50">
                <CheckCircle className="h-4 w-4 text-green-500 mr-3" />
                <span className="text-sm">All integrations are healthy and performing well!</span>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}