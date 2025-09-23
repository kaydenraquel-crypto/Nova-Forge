/**
 * Monitoring API Service
 * Handles performance monitoring, chaos engineering, and system observability
 */

import { apiClient } from './client'

// Monitoring Types
export interface MonitoringMetrics {
  timestamp: string
  cpu: {
    usage: number
    cores: number
    loadAverage: number[]
  }
  memory: {
    used: number
    total: number
    percentage: number
    available: number
  }
  disk: {
    used: number
    total: number
    percentage: number
    iops: number
  }
  network: {
    bytesIn: number
    bytesOut: number
    packetsIn: number
    packetsOut: number
    errors: number
  }
  application: {
    requestRate: number
    errorRate: number
    responseTime: {
      p50: number
      p95: number
      p99: number
      avg: number
    }
    activeConnections: number
    threadPool: {
      active: number
      idle: number
      total: number
    }
  }
}

export interface AlertRule {
  id: string
  name: string
  description: string
  metric: string
  condition: 'gt' | 'lt' | 'eq' | 'gte' | 'lte'
  threshold: number
  duration: number
  severity: 'critical' | 'warning' | 'info'
  enabled: boolean
  channels: string[]
  tags: Record<string, string>
}

export interface Alert {
  id: string
  ruleId: string
  ruleName: string
  severity: 'critical' | 'warning' | 'info'
  status: 'firing' | 'resolved' | 'suppressed'
  message: string
  timestamp: string
  resolvedAt?: string
  metadata: Record<string, any>
  affectedServices: string[]
}

export interface ServiceHealth {
  serviceName: string
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown'
  uptime: number
  lastCheck: string
  checks: HealthCheck[]
  dependencies: ServiceDependency[]
}

export interface HealthCheck {
  name: string
  status: 'pass' | 'fail' | 'warn'
  responseTime: number
  message?: string
  details?: Record<string, any>
}

export interface ServiceDependency {
  service: string
  status: 'available' | 'unavailable' | 'degraded'
  responseTime: number
  required: boolean
}

export interface ChaosExperiment {
  id: string
  name: string
  description: string
  type: 'cpu_stress' | 'memory_stress' | 'network_latency' | 'disk_io' | 'service_kill' | 'custom'
  status: 'pending' | 'running' | 'completed' | 'failed' | 'stopped'
  config: ChaosConfig
  targets: ChaosTarget[]
  startTime?: string
  endTime?: string
  duration?: number
  results?: ChaosResults
  safeguards: ChaosSafeguard[]
}

export interface ChaosConfig {
  intensity: number
  duration: number
  rampUp?: number
  rampDown?: number
  parameters: Record<string, any>
  schedule?: {
    enabled: boolean
    cron: string
    timezone: string
  }
}

export interface ChaosTarget {
  type: 'service' | 'container' | 'host' | 'network'
  identifier: string
  selector: Record<string, string>
}

export interface ChaosResults {
  successful: boolean
  impactMetrics: {
    beforeExperiment: MonitoringMetrics
    duringExperiment: MonitoringMetrics[]
    afterExperiment: MonitoringMetrics
  }
  observations: Array<{
    timestamp: string
    metric: string
    value: number
    expected: number
    deviation: number
  }>
  insights: string[]
  recommendations: string[]
}

export interface ChaosSafeguard {
  type: 'metric_threshold' | 'time_limit' | 'manual_stop'
  config: Record<string, any>
  triggered: boolean
  triggeredAt?: string
}

export interface PerformanceBenchmark {
  id: string
  name: string
  description: string
  type: 'load_test' | 'stress_test' | 'spike_test' | 'endurance_test'
  status: 'pending' | 'running' | 'completed' | 'failed'
  config: BenchmarkConfig
  results?: BenchmarkResults
  scheduledAt?: string
  startedAt?: string
  completedAt?: string
}

export interface BenchmarkConfig {
  target: {
    url: string
    method: string
    headers?: Record<string, string>
    body?: string
  }
  load: {
    users: number
    rampUp: number
    duration: number
    thinkTime?: number
  }
  thresholds: {
    responseTime: number
    errorRate: number
    throughput: number
  }
  environment: string
}

export interface BenchmarkResults {
  summary: {
    totalRequests: number
    successfulRequests: number
    failedRequests: number
    errorRate: number
    throughput: number
    averageResponseTime: number
    minResponseTime: number
    maxResponseTime: number
    p50ResponseTime: number
    p95ResponseTime: number
    p99ResponseTime: number
  }
  timeline: Array<{
    timestamp: string
    requests: number
    errors: number
    responseTime: number
    throughput: number
  }>
  errors: Array<{
    type: string
    count: number
    percentage: number
    examples: string[]
  }>
  thresholdResults: {
    responseTime: { passed: boolean; actual: number; threshold: number }
    errorRate: { passed: boolean; actual: number; threshold: number }
    throughput: { passed: boolean; actual: number; threshold: number }
  }
}

// API Service Class
export class MonitoringAPI {
  private baseEndpoint = '/api/monitoring'

  /**
   * Get current system metrics
   */
  async getCurrentMetrics(): Promise<MonitoringMetrics> {
    return apiClient.get(`${this.baseEndpoint}/metrics/current`)
  }

  /**
   * Get historical metrics
   */
  async getHistoricalMetrics(params: {
    startTime: string
    endTime: string
    step?: number
    metrics?: string[]
  }): Promise<Array<MonitoringMetrics>> {
    return apiClient.get(`${this.baseEndpoint}/metrics/historical`, params)
  }

  /**
   * Get aggregated metrics
   */
  async getAggregatedMetrics(params: {
    timeRange: string
    aggregation: 'avg' | 'min' | 'max' | 'sum'
    groupBy?: string
  }): Promise<Record<string, number>> {
    return apiClient.get(`${this.baseEndpoint}/metrics/aggregated`, params)
  }

  /**
   * Subscribe to real-time metrics
   */
  subscribeToMetrics(interval: number = 5000): WebSocket {
    return apiClient.createWebSocket(`${this.baseEndpoint}/metrics/stream?interval=${interval}`)
  }

  /**
   * Get alert rules
   */
  async getAlertRules(): Promise<AlertRule[]> {
    return apiClient.get(`${this.baseEndpoint}/alerts/rules`)
  }

  /**
   * Create alert rule
   */
  async createAlertRule(rule: Omit<AlertRule, 'id'>): Promise<AlertRule> {
    return apiClient.post(`${this.baseEndpoint}/alerts/rules`, rule)
  }

  /**
   * Update alert rule
   */
  async updateAlertRule(id: string, rule: Partial<AlertRule>): Promise<AlertRule> {
    return apiClient.put(`${this.baseEndpoint}/alerts/rules/${id}`, rule)
  }

  /**
   * Delete alert rule
   */
  async deleteAlertRule(id: string): Promise<void> {
    return apiClient.delete(`${this.baseEndpoint}/alerts/rules/${id}`)
  }

  /**
   * Get active alerts
   */
  async getAlerts(params?: {
    severity?: string
    status?: string
    service?: string
    limit?: number
  }): Promise<Alert[]> {
    return apiClient.get(`${this.baseEndpoint}/alerts`, params)
  }

  /**
   * Acknowledge alert
   */
  async acknowledgeAlert(alertId: string, comment?: string): Promise<Alert> {
    return apiClient.post(`${this.baseEndpoint}/alerts/${alertId}/acknowledge`, { comment })
  }

  /**
   * Resolve alert
   */
  async resolveAlert(alertId: string, resolution?: string): Promise<Alert> {
    return apiClient.post(`${this.baseEndpoint}/alerts/${alertId}/resolve`, { resolution })
  }

  /**
   * Suppress alert
   */
  async suppressAlert(alertId: string, duration: number, reason?: string): Promise<Alert> {
    return apiClient.post(`${this.baseEndpoint}/alerts/${alertId}/suppress`, { duration, reason })
  }

  /**
   * Get service health status
   */
  async getServiceHealth(serviceName?: string): Promise<ServiceHealth[]> {
    const params = serviceName ? { service: serviceName } : undefined
    return apiClient.get(`${this.baseEndpoint}/health`, params)
  }

  /**
   * Trigger health check
   */
  async triggerHealthCheck(serviceName: string): Promise<ServiceHealth> {
    return apiClient.post(`${this.baseEndpoint}/health/${serviceName}/check`)
  }

  /**
   * Get system status overview
   */
  async getSystemStatus(): Promise<{
    overall: 'healthy' | 'degraded' | 'unhealthy'
    services: {
      healthy: number
      degraded: number
      unhealthy: number
      total: number
    }
    alerts: {
      critical: number
      warning: number
      info: number
    }
    performance: {
      avgResponseTime: number
      errorRate: number
      throughput: number
    }
  }> {
    return apiClient.get(`${this.baseEndpoint}/status`)
  }

  /**
   * Get chaos experiments
   */
  async getChaosExperiments(params?: {
    status?: string
    type?: string
    limit?: number
  }): Promise<ChaosExperiment[]> {
    return apiClient.get(`${this.baseEndpoint}/chaos/experiments`, params)
  }

  /**
   * Get specific chaos experiment
   */
  async getChaosExperiment(id: string): Promise<ChaosExperiment> {
    return apiClient.get(`${this.baseEndpoint}/chaos/experiments/${id}`)
  }

  /**
   * Create chaos experiment
   */
  async createChaosExperiment(
    experiment: Omit<ChaosExperiment, 'id' | 'status' | 'results'>
  ): Promise<ChaosExperiment> {
    return apiClient.post(`${this.baseEndpoint}/chaos/experiments`, experiment)
  }

  /**
   * Start chaos experiment
   */
  async startChaosExperiment(id: string): Promise<ChaosExperiment> {
    return apiClient.post(`${this.baseEndpoint}/chaos/experiments/${id}/start`)
  }

  /**
   * Stop chaos experiment
   */
  async stopChaosExperiment(id: string): Promise<ChaosExperiment> {
    return apiClient.post(`${this.baseEndpoint}/chaos/experiments/${id}/stop`)
  }

  /**
   * Delete chaos experiment
   */
  async deleteChaosExperiment(id: string): Promise<void> {
    return apiClient.delete(`${this.baseEndpoint}/chaos/experiments/${id}`)
  }

  /**
   * Get chaos experiment templates
   */
  async getChaosTemplates(): Promise<Array<{
    id: string
    name: string
    description: string
    type: string
    defaultConfig: ChaosConfig
  }>> {
    return apiClient.get(`${this.baseEndpoint}/chaos/templates`)
  }

  /**
   * Get performance benchmarks
   */
  async getPerformanceBenchmarks(params?: {
    status?: string
    type?: string
    limit?: number
  }): Promise<PerformanceBenchmark[]> {
    return apiClient.get(`${this.baseEndpoint}/performance/benchmarks`, params)
  }

  /**
   * Create performance benchmark
   */
  async createPerformanceBenchmark(
    benchmark: Omit<PerformanceBenchmark, 'id' | 'status' | 'results'>
  ): Promise<PerformanceBenchmark> {
    return apiClient.post(`${this.baseEndpoint}/performance/benchmarks`, benchmark)
  }

  /**
   * Start performance benchmark
   */
  async startPerformanceBenchmark(id: string): Promise<PerformanceBenchmark> {
    return apiClient.post(`${this.baseEndpoint}/performance/benchmarks/${id}/start`)
  }

  /**
   * Stop performance benchmark
   */
  async stopPerformanceBenchmark(id: string): Promise<PerformanceBenchmark> {
    return apiClient.post(`${this.baseEndpoint}/performance/benchmarks/${id}/stop`)
  }

  /**
   * Get benchmark results
   */
  async getBenchmarkResults(id: string): Promise<BenchmarkResults> {
    return apiClient.get(`${this.baseEndpoint}/performance/benchmarks/${id}/results`)
  }

  /**
   * Export benchmark report
   */
  async exportBenchmarkReport(id: string, format: 'json' | 'csv' | 'pdf'): Promise<Blob> {
    return apiClient.get(`${this.baseEndpoint}/performance/benchmarks/${id}/export`, { format })
  }

  /**
   * Get performance insights
   */
  async getPerformanceInsights(timeRange: string = '24h'): Promise<{
    bottlenecks: Array<{
      type: string
      severity: 'high' | 'medium' | 'low'
      description: string
      recommendation: string
      impact: number
    }>
    trends: Array<{
      metric: string
      trend: 'improving' | 'degrading' | 'stable'
      change: number
      timeframe: string
    }>
    recommendations: Array<{
      category: string
      priority: 'high' | 'medium' | 'low'
      title: string
      description: string
      estimatedImpact: string
    }>
  }> {
    return apiClient.get(`${this.baseEndpoint}/insights`, { timeRange })
  }

  /**
   * Get connector health status
   */
  async getConnectorHealth(): Promise<Array<{
    connectorId: string
    status: string
    lastCheck?: string
    uptimePercentage: number
    errorRate: number
    averageLatency: number
    circuitBreakerState: string
    metadata: Record<string, any>
  }>> {
    return apiClient.get(`${this.baseEndpoint}/connectors/health`)
  }

  /**
   * Test connector health
   */
  async testConnectorHealth(connectorId: string): Promise<{
    connectorId: string
    testCompleted: boolean
    status: string
    lastCheck?: string
  }> {
    return apiClient.post(`${this.baseEndpoint}/connectors/${connectorId}/test`)
  }
}

// Export singleton instance
export const monitoringAPI = new MonitoringAPI()

// React Query hooks for monitoring
export const monitoringQueries = {
  // Query keys
  keys: {
    all: ['monitoring'] as const,
    metrics: () => [...monitoringQueries.keys.all, 'metrics'] as const,
    alerts: () => [...monitoringQueries.keys.all, 'alerts'] as const,
    health: () => [...monitoringQueries.keys.all, 'health'] as const,
    chaos: () => [...monitoringQueries.keys.all, 'chaos'] as const,
    performance: () => [...monitoringQueries.keys.all, 'performance'] as const,
    status: () => [...monitoringQueries.keys.all, 'status'] as const,
  },

  // Query options
  options: {
    currentMetrics: () => ({
      queryKey: [...monitoringQueries.keys.metrics(), 'current'],
      queryFn: () => monitoringAPI.getCurrentMetrics(),
      refetchInterval: 5000, // Refetch every 5 seconds
    }),

    historicalMetrics: (params: any) => ({
      queryKey: [...monitoringQueries.keys.metrics(), 'historical', params],
      queryFn: () => monitoringAPI.getHistoricalMetrics(params),
    }),

    alerts: (params?: any) => ({
      queryKey: [...monitoringQueries.keys.alerts(), params],
      queryFn: () => monitoringAPI.getAlerts(params),
      refetchInterval: 30000, // Refetch every 30 seconds
    }),

    alertRules: () => ({
      queryKey: [...monitoringQueries.keys.alerts(), 'rules'],
      queryFn: () => monitoringAPI.getAlertRules(),
    }),

    serviceHealth: (serviceName?: string) => ({
      queryKey: [...monitoringQueries.keys.health(), serviceName],
      queryFn: () => monitoringAPI.getServiceHealth(serviceName),
      refetchInterval: 30000, // Refetch every 30 seconds
    }),

    systemStatus: () => ({
      queryKey: monitoringQueries.keys.status(),
      queryFn: () => monitoringAPI.getSystemStatus(),
      refetchInterval: 15000, // Refetch every 15 seconds
    }),

    chaosExperiments: (params?: any) => ({
      queryKey: [...monitoringQueries.keys.chaos(), 'experiments', params],
      queryFn: () => monitoringAPI.getChaosExperiments(params),
    }),

    chaosExperiment: (id: string) => ({
      queryKey: [...monitoringQueries.keys.chaos(), 'experiments', id],
      queryFn: () => monitoringAPI.getChaosExperiment(id),
      enabled: !!id,
      refetchInterval: (data: ChaosExperiment | undefined) => {
        // Refetch every 2 seconds if running, otherwise every 30 seconds
        return data?.status === 'running' ? 2000 : 30000
      },
    }),

    performanceBenchmarks: (params?: any) => ({
      queryKey: [...monitoringQueries.keys.performance(), 'benchmarks', params],
      queryFn: () => monitoringAPI.getPerformanceBenchmarks(params),
    }),

    performanceInsights: (timeRange: string = '24h') => ({
      queryKey: [...monitoringQueries.keys.performance(), 'insights', timeRange],
      queryFn: () => monitoringAPI.getPerformanceInsights(timeRange),
      refetchInterval: 300000, // Refetch every 5 minutes
    }),

    connectorHealth: () => ({
      queryKey: [...monitoringQueries.keys.health(), 'connectors'],
      queryFn: () => monitoringAPI.getConnectorHealth(),
      refetchInterval: 30000, // Refetch every 30 seconds
    }),
  },
}

export default monitoringAPI