/**
 * Policy Management API Service
 * Handles policy CRUD operations, approval workflows, and governance tracking
 */

import { apiClient } from './client'

// Policy Types
export interface Policy {
  id: string
  name: string
  description: string
  category: string
  status: 'draft' | 'active' | 'deprecated' | 'pending_approval'
  version: string
  author: string
  createdAt: string
  updatedAt: string
  content: string
  tags: string[]
  enforcement: 'strict' | 'permissive' | 'monitoring'
  approvals?: PolicyApproval
}

export interface PolicyApproval {
  required: number
  received: number
  reviewers: PolicyReviewer[]
  approvedBy: string[]
  rejectedBy: string[]
  pending: string[]
}

export interface PolicyReviewer {
  id: string
  name: string
  email: string
  role: string
  status: 'pending' | 'approved' | 'rejected'
  reviewedAt?: string
  comments?: string
}

export interface PolicyTemplate {
  id: string
  name: string
  description: string
  category: string
  content: string
  variables: PolicyVariable[]
}

export interface PolicyVariable {
  name: string
  description: string
  type: 'string' | 'number' | 'boolean' | 'array'
  defaultValue?: any
  required: boolean
}

export interface PolicyViolation {
  id: string
  policyId: string
  policyName: string
  severity: 'critical' | 'major' | 'minor'
  resource: string
  message: string
  timestamp: string
  resolved: boolean
  exempted: boolean
  exemptionReason?: string
  exemptedBy?: string
  exemptedUntil?: string
}

export interface PolicyEvaluation {
  id: string
  policyId: string
  resource: string
  result: 'allow' | 'deny' | 'warn'
  violations: PolicyViolation[]
  evaluatedAt: string
  context: Record<string, any>
}

export interface GovernanceMetrics {
  totalPolicies: number
  activePolicies: number
  pendingPolicies: number
  violationCount: number
  complianceRate: number
  resourcesCovered: number
  exemptions: number
  trends: {
    compliance: number
    violations: number
    exemptions: number
  }
}

// API Service Class
export class PoliciesAPI {
  private baseEndpoint = '/api/policies'

  /**
   * Get all policies
   */
  async getPolicies(params?: {
    category?: string
    status?: string
    tag?: string
    limit?: number
    offset?: number
  }): Promise<Policy[]> {
    return apiClient.get(`${this.baseEndpoint}`, params)
  }

  /**
   * Get specific policy by ID
   */
  async getPolicy(id: string): Promise<Policy> {
    return apiClient.get(`${this.baseEndpoint}/${id}`)
  }

  /**
   * Create new policy
   */
  async createPolicy(policy: Omit<Policy, 'id' | 'createdAt' | 'updatedAt'>): Promise<Policy> {
    return apiClient.post(`${this.baseEndpoint}`, policy)
  }

  /**
   * Update existing policy
   */
  async updatePolicy(id: string, policy: Partial<Policy>): Promise<Policy> {
    return apiClient.put(`${this.baseEndpoint}/${id}`, policy)
  }

  /**
   * Delete policy
   */
  async deletePolicy(id: string): Promise<void> {
    return apiClient.delete(`${this.baseEndpoint}/${id}`)
  }

  /**
   * Validate policy DSL content
   */
  async validatePolicy(content: string): Promise<{
    valid: boolean
    errors: Array<{
      line: number
      column: number
      message: string
      severity: 'error' | 'warning' | 'info'
    }>
  }> {
    return apiClient.post(`${this.baseEndpoint}/validate`, { content })
  }

  /**
   * Submit policy for approval
   */
  async submitForApproval(
    policyId: string,
    reviewers: string[],
    message?: string
  ): Promise<Policy> {
    return apiClient.post(`${this.baseEndpoint}/${policyId}/submit`, {
      reviewers,
      message
    })
  }

  /**
   * Approve policy
   */
  async approvePolicy(policyId: string, comments?: string): Promise<Policy> {
    return apiClient.post(`${this.baseEndpoint}/${policyId}/approve`, { comments })
  }

  /**
   * Reject policy
   */
  async rejectPolicy(policyId: string, reason: string): Promise<Policy> {
    return apiClient.post(`${this.baseEndpoint}/${policyId}/reject`, { reason })
  }

  /**
   * Get policies pending approval
   */
  async getPendingApprovals(reviewerId?: string): Promise<Policy[]> {
    const params = reviewerId ? { reviewerId } : undefined
    return apiClient.get(`${this.baseEndpoint}/pending-approvals`, params)
  }

  /**
   * Get policy approval history
   */
  async getApprovalHistory(policyId: string): Promise<{
    submissions: Array<{
      id: string
      submittedAt: string
      submittedBy: string
      message?: string
      reviewers: PolicyReviewer[]
      outcome: 'approved' | 'rejected' | 'pending'
    }>
  }> {
    return apiClient.get(`${this.baseEndpoint}/${policyId}/approval-history`)
  }

  /**
   * Get policy templates
   */
  async getTemplates(category?: string): Promise<PolicyTemplate[]> {
    const params = category ? { category } : undefined
    return apiClient.get(`${this.baseEndpoint}/templates`, params)
  }

  /**
   * Create policy from template
   */
  async createFromTemplate(
    templateId: string,
    variables: Record<string, any>,
    customization?: Partial<Policy>
  ): Promise<Policy> {
    return apiClient.post(`${this.baseEndpoint}/templates/${templateId}/create`, {
      variables,
      customization
    })
  }

  /**
   * Evaluate policy against resource
   */
  async evaluatePolicy(
    policyId: string,
    resource: Record<string, any>,
    context?: Record<string, any>
  ): Promise<PolicyEvaluation> {
    return apiClient.post(`${this.baseEndpoint}/${policyId}/evaluate`, {
      resource,
      context
    })
  }

  /**
   * Get policy violations
   */
  async getViolations(params?: {
    policyId?: string
    resource?: string
    severity?: string
    resolved?: boolean
    exempted?: boolean
    limit?: number
    offset?: number
  }): Promise<PolicyViolation[]> {
    return apiClient.get(`${this.baseEndpoint}/violations`, params)
  }

  /**
   * Resolve policy violation
   */
  async resolveViolation(violationId: string, resolution?: string): Promise<PolicyViolation> {
    return apiClient.patch(`${this.baseEndpoint}/violations/${violationId}`, {
      resolved: true,
      resolution
    })
  }

  /**
   * Request violation exemption
   */
  async requestExemption(
    violationId: string,
    reason: string,
    duration?: number
  ): Promise<PolicyViolation> {
    return apiClient.post(`${this.baseEndpoint}/violations/${violationId}/exempt`, {
      reason,
      duration
    })
  }

  /**
   * Approve violation exemption
   */
  async approveExemption(violationId: string, approvedUntil?: string): Promise<PolicyViolation> {
    return apiClient.patch(`${this.baseEndpoint}/violations/${violationId}/exempt`, {
      approved: true,
      approvedUntil
    })
  }

  /**
   * Get governance metrics
   */
  async getGovernanceMetrics(timeRange: string = '30d'): Promise<GovernanceMetrics> {
    return apiClient.get(`${this.baseEndpoint}/governance/metrics`, { timeRange })
  }

  /**
   * Get compliance report
   */
  async getComplianceReport(params?: {
    category?: string
    timeRange?: string
    format?: 'json' | 'csv' | 'pdf'
  }): Promise<any> {
    return apiClient.get(`${this.baseEndpoint}/compliance/report`, params)
  }

  /**
   * Get resource coverage
   */
  async getResourceCoverage(): Promise<{
    total: number
    covered: number
    uncovered: number
    coverageByType: Record<string, { total: number; covered: number }>
  }> {
    return apiClient.get(`${this.baseEndpoint}/governance/coverage`)
  }

  /**
   * Export policy
   */
  async exportPolicy(policyId: string, format: 'json' | 'yaml' = 'json'): Promise<Blob> {
    return apiClient.get(`${this.baseEndpoint}/${policyId}/export`, { format })
  }

  /**
   * Import policy
   */
  async importPolicy(file: File): Promise<Policy> {
    return apiClient.upload(`${this.baseEndpoint}/import`, file)
  }

  /**
   * Get policy categories
   */
  async getCategories(): Promise<string[]> {
    return apiClient.get(`${this.baseEndpoint}/categories`)
  }

  /**
   * Get policy tags
   */
  async getTags(): Promise<string[]> {
    return apiClient.get(`${this.baseEndpoint}/tags`)
  }

  /**
   * Test policy compilation
   */
  async testPolicy(content: string, testCases: Array<{
    name: string
    resource: Record<string, any>
    expectedResult: 'allow' | 'deny' | 'warn'
  }>): Promise<{
    compilationResult: {
      success: boolean
      errors?: string[]
    }
    testResults: Array<{
      name: string
      passed: boolean
      expected: string
      actual: string
      message?: string
    }>
  }> {
    return apiClient.post(`${this.baseEndpoint}/test`, { content, testCases })
  }
}

// Export singleton instance
export const policiesAPI = new PoliciesAPI()

// React Query hooks for policies
export const policyQueries = {
  // Query keys
  keys: {
    all: ['policies'] as const,
    policies: () => [...policyQueries.keys.all, 'policies'] as const,
    policy: (id: string) => [...policyQueries.keys.policies(), id] as const,
    templates: () => [...policyQueries.keys.all, 'templates'] as const,
    violations: () => [...policyQueries.keys.all, 'violations'] as const,
    governance: () => [...policyQueries.keys.all, 'governance'] as const,
    approvals: () => [...policyQueries.keys.all, 'approvals'] as const,
  },

  // Query options
  options: {
    policies: (params?: any) => ({
      queryKey: [...policyQueries.keys.policies(), params],
      queryFn: () => policiesAPI.getPolicies(params),
    }),

    policy: (id: string) => ({
      queryKey: policyQueries.keys.policy(id),
      queryFn: () => policiesAPI.getPolicy(id),
      enabled: !!id,
    }),

    templates: (category?: string) => ({
      queryKey: [...policyQueries.keys.templates(), category],
      queryFn: () => policiesAPI.getTemplates(category),
    }),

    violations: (params?: any) => ({
      queryKey: [...policyQueries.keys.violations(), params],
      queryFn: () => policiesAPI.getViolations(params),
    }),

    governanceMetrics: (timeRange: string = '30d') => ({
      queryKey: [...policyQueries.keys.governance(), 'metrics', timeRange],
      queryFn: () => policiesAPI.getGovernanceMetrics(timeRange),
      refetchInterval: 60000, // Refetch every minute
    }),

    pendingApprovals: (reviewerId?: string) => ({
      queryKey: [...policyQueries.keys.approvals(), reviewerId],
      queryFn: () => policiesAPI.getPendingApprovals(reviewerId),
      refetchInterval: 30000, // Refetch every 30 seconds
    }),

    categories: () => ({
      queryKey: [...policyQueries.keys.all, 'categories'],
      queryFn: () => policiesAPI.getCategories(),
      staleTime: 1000 * 60 * 60, // 1 hour
    }),

    tags: () => ({
      queryKey: [...policyQueries.keys.all, 'tags'],
      queryFn: () => policiesAPI.getTags(),
      staleTime: 1000 * 60 * 60, // 1 hour
    }),
  },
}

export default policiesAPI