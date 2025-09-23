/**
 * Quality Gates API Service
 * Handles quality gate management, metrics, and enforcement
 */

import { apiClient } from './client'

// Quality Gate Types
export interface QualityGate {
  id: string
  name: string
  description: string
  status: 'passing' | 'failing' | 'pending' | 'bypassed'
  score: number
  threshold: number
  metrics: QualityMetrics
  lastEvaluation: string
  violations?: string[]
  conditions: QualityCondition[]
  actions: QualityAction[]
}

export interface QualityMetrics {
  testCoverage: number
  codeQuality: number
  securityScore: number
  performanceScore: number
}

export interface QualityCondition {
  id: string
  type: 'metric' | 'custom'
  metric?: string
  operator: '>' | '>=' | '<' | '<=' | '==' | '!='
  value: number
  description: string
  enabled: boolean
}

export interface QualityAction {
  id: string
  type: 'block' | 'warn' | 'notify' | 'custom'
  description: string
  enabled: boolean
  parameters?: Record<string, any>
}

export interface QualityGateConfig {
  id: string
  name: string
  description: string
  enabled: boolean
  thresholds: QualityMetrics
  conditions: QualityCondition[]
  actions: QualityAction[]
  bypassRoles: string[]
  notifications: {
    enabled: boolean
    channels: string[]
    template: string
    recipients: string[]
  }
}

export interface QualityTrend {
  timestamp: string
  metrics: QualityMetrics
  score: number
  gateId: string
}

export interface QualityViolation {
  id: string
  gateId: string
  gateName: string
  severity: 'critical' | 'major' | 'minor'
  message: string
  timestamp: string
  resolved: boolean
  resolvedBy?: string
  resolvedAt?: string
}

// API Service Class
export class QualityGatesAPI {
  private baseEndpoint = '/api/quality-gates'

  /**
   * Get all quality gates
   */
  async getQualityGates(): Promise<QualityGate[]> {
    return apiClient.get(`${this.baseEndpoint}`)
  }

  /**
   * Get specific quality gate by ID
   */
  async getQualityGate(id: string): Promise<QualityGate> {
    return apiClient.get(`${this.baseEndpoint}/${id}`)
  }

  /**
   * Create new quality gate
   */
  async createQualityGate(gate: Omit<QualityGateConfig, 'id'>): Promise<QualityGate> {
    return apiClient.post(`${this.baseEndpoint}`, gate)
  }

  /**
   * Update existing quality gate
   */
  async updateQualityGate(id: string, gate: Partial<QualityGateConfig>): Promise<QualityGate> {
    return apiClient.put(`${this.baseEndpoint}/${id}`, gate)
  }

  /**
   * Delete quality gate
   */
  async deleteQualityGate(id: string): Promise<void> {
    return apiClient.delete(`${this.baseEndpoint}/${id}`)
  }

  /**
   * Get quality gate configurations
   */
  async getQualityGateConfigs(): Promise<QualityGateConfig[]> {
    return apiClient.get(`${this.baseEndpoint}/configs`)
  }

  /**
   * Update quality gate configuration
   */
  async updateQualityGateConfig(id: string, config: Partial<QualityGateConfig>): Promise<QualityGateConfig> {
    return apiClient.put(`${this.baseEndpoint}/configs/${id}`, config)
  }

  /**
   * Get quality metrics for a specific gate
   */
  async getQualityMetrics(gateId: string, timeRange?: string): Promise<QualityMetrics> {
    return apiClient.get(`${this.baseEndpoint}/${gateId}/metrics`, { timeRange })
  }

  /**
   * Get quality trends over time
   */
  async getQualityTrends(gateId?: string, timeRange: string = '7d'): Promise<QualityTrend[]> {
    const params = { timeRange }
    if (gateId) {
      params['gateId'] = gateId
    }
    return apiClient.get(`${this.baseEndpoint}/trends`, params)
  }

  /**
   * Get quality violations
   */
  async getQualityViolations(
    gateId?: string,
    resolved?: boolean,
    limit: number = 50
  ): Promise<QualityViolation[]> {
    const params: any = { limit }
    if (gateId) params.gateId = gateId
    if (resolved !== undefined) params.resolved = resolved

    return apiClient.get(`${this.baseEndpoint}/violations`, params)
  }

  /**
   * Resolve quality violation
   */
  async resolveViolation(violationId: string, resolution?: string): Promise<QualityViolation> {
    return apiClient.patch(`${this.baseEndpoint}/violations/${violationId}`, {
      resolved: true,
      resolution
    })
  }

  /**
   * Trigger quality gate evaluation
   */
  async triggerEvaluation(gateId: string, context?: Record<string, any>): Promise<QualityGate> {
    return apiClient.post(`${this.baseEndpoint}/${gateId}/evaluate`, context)
  }

  /**
   * Bypass quality gate
   */
  async bypassQualityGate(
    gateId: string,
    reason: string,
    duration?: number
  ): Promise<{ success: boolean; bypassId: string }> {
    return apiClient.post(`${this.baseEndpoint}/${gateId}/bypass`, {
      reason,
      duration
    })
  }

  /**
   * Remove quality gate bypass
   */
  async removeBypass(gateId: string, bypassId: string): Promise<void> {
    return apiClient.delete(`${this.baseEndpoint}/${gateId}/bypass/${bypassId}`)
  }

  /**
   * Get quality gate status overview
   */
  async getOverview(): Promise<{
    totalGates: number
    passingGates: number
    failingGates: number
    pendingGates: number
    overallScore: number
    trends: {
      score: number
      passRate: number
    }
  }> {
    return apiClient.get(`${this.baseEndpoint}/overview`)
  }

  /**
   * Export quality gate configuration
   */
  async exportConfig(gateId: string): Promise<Blob> {
    return apiClient.get(`${this.baseEndpoint}/${gateId}/export`)
  }

  /**
   * Import quality gate configuration
   */
  async importConfig(file: File): Promise<QualityGate> {
    return apiClient.upload(`${this.baseEndpoint}/import`, file)
  }

  /**
   * Get quality gate templates
   */
  async getTemplates(): Promise<QualityGateConfig[]> {
    return apiClient.get(`${this.baseEndpoint}/templates`)
  }

  /**
   * Create quality gate from template
   */
  async createFromTemplate(templateId: string, customization?: Partial<QualityGateConfig>): Promise<QualityGate> {
    return apiClient.post(`${this.baseEndpoint}/templates/${templateId}/create`, customization)
  }
}

// Export singleton instance
export const qualityGatesAPI = new QualityGatesAPI()

// React Query hooks for quality gates
export const qualityGateQueries = {
  // Query keys
  keys: {
    all: ['quality-gates'] as const,
    gates: () => [...qualityGateQueries.keys.all, 'gates'] as const,
    gate: (id: string) => [...qualityGateQueries.keys.gates(), id] as const,
    configs: () => [...qualityGateQueries.keys.all, 'configs'] as const,
    config: (id: string) => [...qualityGateQueries.keys.configs(), id] as const,
    metrics: (gateId: string) => [...qualityGateQueries.keys.gate(gateId), 'metrics'] as const,
    trends: (gateId?: string) => [...qualityGateQueries.keys.all, 'trends', gateId] as const,
    violations: (gateId?: string) => [...qualityGateQueries.keys.all, 'violations', gateId] as const,
    overview: () => [...qualityGateQueries.keys.all, 'overview'] as const,
  },

  // Query options
  options: {
    gates: () => ({
      queryKey: qualityGateQueries.keys.gates(),
      queryFn: () => qualityGatesAPI.getQualityGates(),
      staleTime: 1000 * 60 * 2, // 2 minutes
    }),

    gate: (id: string) => ({
      queryKey: qualityGateQueries.keys.gate(id),
      queryFn: () => qualityGatesAPI.getQualityGate(id),
      enabled: !!id,
    }),

    configs: () => ({
      queryKey: qualityGateQueries.keys.configs(),
      queryFn: () => qualityGatesAPI.getQualityGateConfigs(),
    }),

    metrics: (gateId: string, timeRange?: string) => ({
      queryKey: [...qualityGateQueries.keys.metrics(gateId), timeRange],
      queryFn: () => qualityGatesAPI.getQualityMetrics(gateId, timeRange),
      enabled: !!gateId,
    }),

    trends: (gateId?: string, timeRange: string = '7d') => ({
      queryKey: [...qualityGateQueries.keys.trends(gateId), timeRange],
      queryFn: () => qualityGatesAPI.getQualityTrends(gateId, timeRange),
    }),

    violations: (gateId?: string, resolved?: boolean) => ({
      queryKey: [...qualityGateQueries.keys.violations(gateId), resolved],
      queryFn: () => qualityGatesAPI.getQualityViolations(gateId, resolved),
    }),

    overview: () => ({
      queryKey: qualityGateQueries.keys.overview(),
      queryFn: () => qualityGatesAPI.getOverview(),
      refetchInterval: 30000, // Refetch every 30 seconds
    }),
  },
}

export default qualityGatesAPI