"use client"

import { useState, useEffect, useCallback } from 'react'

export interface MonitoringAlert {
  id?: number
  alert_type: 'compliance' | 'progress' | 'quality' | 'integration'
  severity: 'low' | 'medium' | 'high' | 'critical'
  title: string
  description: string
  recommendation: string
  assigned_to?: string
  is_resolved: boolean
  resolved_at?: string
  metadata: Record<string, any>
  created_at: string
}

export interface ComplianceCheck {
  id?: number
  file_path: string
  check_type: string
  is_compliant: boolean
  violations: string[]
  score: number
  metadata: Record<string, any>
  checked_at: string
}

export interface ProgressTracking {
  id?: number
  date: string
  tasks_started: number
  tasks_completed: number
  tasks_blocked: number
  velocity: number
  agent_utilization: number
  bottlenecks: string[]
  metadata: Record<string, any>
}

export interface QualityMetric {
  id?: number
  metric_name: string
  value: number
  threshold: number
  is_passing: boolean
  file_path?: string
  details: Record<string, any>
  measured_at: string
}

export interface IntegrationHealth {
  id?: number
  integration_point: string
  is_healthy: boolean
  response_time?: number
  error_rate: number
  last_error?: string
  dependencies: string[]
  metadata: Record<string, any>
  checked_at: string
}

export interface SystemHealth {
  status: 'green' | 'yellow' | 'red'
  uptime: number
  agent_count: number
  active_tasks: number
  completed_tasks_today: number
  critical_alerts: number
  last_check: string
}

export interface MonitoringDashboard {
  overall_status: 'green' | 'yellow' | 'red'
  timestamp: string
  compliance_status: 'green' | 'yellow' | 'red'
  progress_status: 'green' | 'yellow' | 'red'
  quality_status: 'green' | 'yellow' | 'red'
  integration_status: 'green' | 'yellow' | 'red'
  compliance_score: number
  progress_velocity: number
  quality_score: number
  integration_health_score: number
  active_alerts: MonitoringAlert[]
  critical_alerts_count: number
  recent_metrics: any[]
  recent_progress?: ProgressTracking
  daily_summary?: any
}

export interface DailyReport {
  id?: number
  report_date: string
  overall_status: 'green' | 'yellow' | 'red'
  compliance_score: number
  progress_score: number
  quality_score: number
  integration_score: number
  active_alerts: number
  critical_issues: string[]
  recommendations: string[]
  metadata: Record<string, any>
  created_at: string
}

const API_BASE = '/api/monitoring'

export function useMonitoring() {
  const [dashboardData, setDashboardData] = useState<MonitoringDashboard | null>(null)
  const [systemHealth, setSystemHealth] = useState<SystemHealth | null>(null)
  const [activeAlerts, setActiveAlerts] = useState<MonitoringAlert[]>([])
  const [complianceChecks, setComplianceChecks] = useState<ComplianceCheck[]>([])
  const [progressData, setProgressData] = useState<ProgressTracking | null>(null)
  const [qualityMetrics, setQualityMetrics] = useState<QualityMetric[]>([])
  const [integrationHealth, setIntegrationHealth] = useState<IntegrationHealth[]>([])
  const [dailyReports, setDailyReports] = useState<DailyReport[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Calculate active alerts count from dashboard data
  const activeAlertsCount = dashboardData?.active_alerts?.length || 0

  const fetchWithRetry = useCallback(async (url: string, retries = 3): Promise<Response> => {
    for (let i = 0; i < retries; i++) {
      try {
        const response = await fetch(url)
        if (response.ok) return response
        throw new Error(`HTTP ${response.status}: ${response.statusText}`)
      } catch (err) {
        if (i === retries - 1) throw err
        await new Promise(resolve => setTimeout(resolve, 1000 * (i + 1)))
      }
    }
    throw new Error('Max retries reached')
  }, [])

  const refreshDashboard = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)

      const response = await fetchWithRetry(`${API_BASE}/dashboard`)
      const data = await response.json()
      setDashboardData(data)

      // Also fetch system health
      const healthResponse = await fetchWithRetry(`${API_BASE}/health`)
      const healthData = await healthResponse.json()
      setSystemHealth(healthData)

    } catch (err) {
      console.error('Failed to fetch monitoring dashboard:', err)
      setError(err instanceof Error ? err.message : 'Failed to load monitoring data')
    } finally {
      setLoading(false)
    }
  }, [fetchWithRetry])

  const fetchAlerts = useCallback(async () => {
    try {
      const response = await fetchWithRetry(`${API_BASE}/alerts`)
      const data = await response.json()
      setActiveAlerts(data)
    } catch (err) {
      console.error('Failed to fetch alerts:', err)
    }
  }, [fetchWithRetry])

  const fetchComplianceChecks = useCallback(async () => {
    try {
      const response = await fetchWithRetry(`${API_BASE}/compliance`)
      const data = await response.json()
      setComplianceChecks(data)
    } catch (err) {
      console.error('Failed to fetch compliance checks:', err)
    }
  }, [fetchWithRetry])

  const fetchProgressData = useCallback(async () => {
    try {
      const response = await fetchWithRetry(`${API_BASE}/progress`)
      const data = await response.json()
      setProgressData(data)
    } catch (err) {
      console.error('Failed to fetch progress data:', err)
    }
  }, [fetchWithRetry])

  const fetchQualityMetrics = useCallback(async () => {
    try {
      const response = await fetchWithRetry(`${API_BASE}/quality`)
      const data = await response.json()
      setQualityMetrics(data)
    } catch (err) {
      console.error('Failed to fetch quality metrics:', err)
    }
  }, [fetchWithRetry])

  const fetchIntegrationHealth = useCallback(async () => {
    try {
      const response = await fetchWithRetry(`${API_BASE}/integration`)
      const data = await response.json()
      setIntegrationHealth(data)
    } catch (err) {
      console.error('Failed to fetch integration health:', err)
    }
  }, [fetchWithRetry])

  const fetchDailyReports = useCallback(async () => {
    try {
      const response = await fetchWithRetry(`${API_BASE}/reports/daily`)
      const data = await response.json()
      if (data) {
        setDailyReports([data])
      }
    } catch (err) {
      console.error('Failed to fetch daily reports:', err)
    }
  }, [fetchWithRetry])

  const createAlert = useCallback(async (alertData: Omit<MonitoringAlert, 'id' | 'created_at' | 'is_resolved'>) => {
    try {
      const response = await fetch(`${API_BASE}/alerts`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(alertData),
      })

      if (!response.ok) {
        throw new Error(`Failed to create alert: ${response.statusText}`)
      }

      const newAlert = await response.json()
      setActiveAlerts(prev => [...prev, newAlert])
      return newAlert
    } catch (err) {
      console.error('Failed to create alert:', err)
      throw err
    }
  }, [])

  const resolveAlert = useCallback(async (alertId: number) => {
    try {
      const response = await fetch(`${API_BASE}/alerts/${alertId}/resolve`, {
        method: 'PUT',
      })

      if (!response.ok) {
        throw new Error(`Failed to resolve alert: ${response.statusText}`)
      }

      setActiveAlerts(prev => prev.filter(alert => alert.id !== alertId))

      // Refresh dashboard to update counts
      await refreshDashboard()
    } catch (err) {
      console.error('Failed to resolve alert:', err)
      throw err
    }
  }, [refreshDashboard])

  const triggerComplianceScan = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/scan/compliance`, {
        method: 'POST',
      })

      if (!response.ok) {
        throw new Error(`Failed to trigger compliance scan: ${response.statusText}`)
      }

      const data = await response.json()
      setComplianceChecks(data)
      return data
    } catch (err) {
      console.error('Failed to trigger compliance scan:', err)
      throw err
    }
  }, [])

  const triggerQualityScan = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/scan/quality`, {
        method: 'POST',
      })

      if (!response.ok) {
        throw new Error(`Failed to trigger quality scan: ${response.statusText}`)
      }

      const data = await response.json()
      setQualityMetrics(data)
      return data
    } catch (err) {
      console.error('Failed to trigger quality scan:', err)
      throw err
    }
  }, [])

  const triggerIntegrationScan = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/scan/integration`, {
        method: 'POST',
      })

      if (!response.ok) {
        throw new Error(`Failed to trigger integration scan: ${response.statusText}`)
      }

      const data = await response.json()
      setIntegrationHealth(data)
      return data
    } catch (err) {
      console.error('Failed to trigger integration scan:', err)
      throw err
    }
  }, [])

  const generateDailyReport = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/reports/daily`, {
        method: 'POST',
      })

      if (!response.ok) {
        throw new Error(`Failed to generate daily report: ${response.statusText}`)
      }

      const report = await response.json()
      setDailyReports(prev => [report, ...prev])
      return report
    } catch (err) {
      console.error('Failed to generate daily report:', err)
      throw err
    }
  }, [])

  // Initial load
  useEffect(() => {
    refreshDashboard()
  }, [refreshDashboard])

  // Auto-refresh every 30 seconds
  useEffect(() => {
    const interval = setInterval(refreshDashboard, 30000)
    return () => clearInterval(interval)
  }, [refreshDashboard])

  return {
    // Data
    dashboardData,
    systemHealth,
    activeAlerts,
    complianceChecks,
    progressData,
    qualityMetrics,
    integrationHealth,
    dailyReports,

    // State
    loading,
    error,
    activeAlertsCount,

    // Actions
    refreshDashboard,
    fetchAlerts,
    fetchComplianceChecks,
    fetchProgressData,
    fetchQualityMetrics,
    fetchIntegrationHealth,
    fetchDailyReports,
    createAlert,
    resolveAlert,
    triggerComplianceScan,
    triggerQualityScan,
    triggerIntegrationScan,
    generateDailyReport,
  }
}