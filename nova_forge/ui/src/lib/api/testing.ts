/**
 * Testing API Service
 * Handles test execution monitoring, AI test generation, and testing metrics
 */

import { apiClient } from './client'

// Testing Types
export interface TestExecution {
  id: string
  name: string
  suite: string
  status: 'running' | 'passed' | 'failed' | 'pending' | 'cancelled'
  startTime: string
  endTime?: string
  duration?: number
  progress: number
  tests: TestCase[]
  logs: LogEntry[]
  metrics: TestMetrics
  config?: TestConfig
}

export interface TestCase {
  id: string
  name: string
  status: 'running' | 'passed' | 'failed' | 'skipped' | 'pending'
  duration?: number
  error?: string
  stackTrace?: string
  assertions: {
    total: number
    passed: number
    failed: number
  }
  tags?: string[]
  retries?: number
}

export interface TestSuite {
  id: string
  name: string
  description: string
  status: 'idle' | 'running' | 'completed' | 'failed'
  lastRun?: string
  duration?: number
  testCount: number
  passRate: number
  coverage: number
  trend: 'up' | 'down' | 'stable'
  config: TestConfig
}

export interface TestConfig {
  timeout: number
  retries: number
  parallel: boolean
  concurrency?: number
  environment: string
  tags?: string[]
  filters?: TestFilter[]
}

export interface TestFilter {
  type: 'include' | 'exclude'
  pattern: string
}

export interface TestMetrics {
  totalTests: number
  passedTests: number
  failedTests: number
  skippedTests: number
  coverage: number
  assertionsPassed: number
  assertionsFailed: number
  avgDuration: number
  slowestTests: TestCase[]
}

export interface LogEntry {
  id: string
  timestamp: string
  level: 'info' | 'warn' | 'error' | 'debug'
  message: string
  source?: string
  metadata?: Record<string, any>
}

export interface AITestGeneration {
  id: string
  name: string
  description: string
  status: 'pending' | 'generating' | 'completed' | 'failed'
  progress: number
  config: AITestConfig
  results?: GeneratedTests
  error?: string
}

export interface AITestConfig {
  target: {
    type: 'function' | 'class' | 'module' | 'api'
    source: string
    language: string
  }
  options: {
    testFramework: string
    testTypes: ('unit' | 'integration' | 'e2e')[]
    coverage: 'basic' | 'comprehensive' | 'exhaustive'
    mockStrategy: 'auto' | 'minimal' | 'comprehensive'
    assertionStyle: 'basic' | 'behavioral' | 'property'
  }
  constraints: {
    maxTests: number
    timeout: number
    includeEdgeCases: boolean
    includeErrorCases: boolean
  }
}

export interface GeneratedTests {
  testCases: GeneratedTestCase[]
  fixtures: TestFixture[]
  mocks: TestMock[]
  summary: {
    totalGenerated: number
    coverageEstimate: number
    complexityScore: number
    estimatedExecutionTime: number
  }
}

export interface GeneratedTestCase {
  id: string
  name: string
  description: string
  code: string
  type: 'unit' | 'integration' | 'e2e'
  fixtures: string[]
  mocks: string[]
  expectedOutcome: 'pass' | 'fail'
  reasoning: string
}

export interface TestFixture {
  id: string
  name: string
  description: string
  data: any
  type: 'input' | 'expected' | 'mock'
}

export interface TestMock {
  id: string
  name: string
  description: string
  target: string
  behavior: Record<string, any>
}

export interface CoverageReport {
  overall: number
  byFile: Record<string, FileCoverage>
  byFunction: Record<string, FunctionCoverage>
  trends: CoverageTrend[]
}

export interface FileCoverage {
  path: string
  lines: {
    total: number
    covered: number
    percentage: number
  }
  branches: {
    total: number
    covered: number
    percentage: number
  }
  functions: {
    total: number
    covered: number
    percentage: number
  }
}

export interface FunctionCoverage {
  name: string
  file: string
  line: number
  covered: boolean
  callCount: number
}

export interface CoverageTrend {
  timestamp: string
  overall: number
  lines: number
  branches: number
  functions: number
}

// API Service Class
export class TestingAPI {
  private baseEndpoint = '/api/testing'

  /**
   * Get all test suites
   */
  async getTestSuites(): Promise<TestSuite[]> {
    return apiClient.get(`${this.baseEndpoint}/suites`)
  }

  /**
   * Get specific test suite
   */
  async getTestSuite(id: string): Promise<TestSuite> {
    return apiClient.get(`${this.baseEndpoint}/suites/${id}`)
  }

  /**
   * Create test suite
   */
  async createTestSuite(suite: Omit<TestSuite, 'id' | 'status' | 'trend'>): Promise<TestSuite> {
    return apiClient.post(`${this.baseEndpoint}/suites`, suite)
  }

  /**
   * Update test suite
   */
  async updateTestSuite(id: string, suite: Partial<TestSuite>): Promise<TestSuite> {
    return apiClient.put(`${this.baseEndpoint}/suites/${id}`, suite)
  }

  /**
   * Delete test suite
   */
  async deleteTestSuite(id: string): Promise<void> {
    return apiClient.delete(`${this.baseEndpoint}/suites/${id}`)
  }

  /**
   * Run test suite
   */
  async runTestSuite(id: string, config?: Partial<TestConfig>): Promise<TestExecution> {
    return apiClient.post(`${this.baseEndpoint}/suites/${id}/run`, config)
  }

  /**
   * Stop test execution
   */
  async stopTestExecution(executionId: string): Promise<TestExecution> {
    return apiClient.post(`${this.baseEndpoint}/executions/${executionId}/stop`)
  }

  /**
   * Get test executions
   */
  async getTestExecutions(params?: {
    suiteId?: string
    status?: string
    limit?: number
    offset?: number
  }): Promise<TestExecution[]> {
    return apiClient.get(`${this.baseEndpoint}/executions`, params)
  }

  /**
   * Get specific test execution
   */
  async getTestExecution(id: string): Promise<TestExecution> {
    return apiClient.get(`${this.baseEndpoint}/executions/${id}`)
  }

  /**
   * Get test execution logs
   */
  async getTestExecutionLogs(
    executionId: string,
    params?: {
      level?: string
      source?: string
      limit?: number
      offset?: number
    }
  ): Promise<LogEntry[]> {
    return apiClient.get(`${this.baseEndpoint}/executions/${executionId}/logs`, params)
  }

  /**
   * Get test execution real-time updates via WebSocket
   */
  subscribeToExecution(executionId: string): WebSocket {
    return apiClient.createWebSocket(`${this.baseEndpoint}/executions/${executionId}/subscribe`)
  }

  /**
   * Get test metrics
   */
  async getTestMetrics(params?: {
    suiteId?: string
    timeRange?: string
  }): Promise<TestMetrics> {
    return apiClient.get(`${this.baseEndpoint}/metrics`, params)
  }

  /**
   * Get test coverage report
   */
  async getCoverageReport(suiteId?: string, timeRange?: string): Promise<CoverageReport> {
    const params: any = {}
    if (suiteId) params.suiteId = suiteId
    if (timeRange) params.timeRange = timeRange
    return apiClient.get(`${this.baseEndpoint}/coverage`, params)
  }

  /**
   * Generate AI tests
   */
  async generateAITests(config: AITestConfig): Promise<AITestGeneration> {
    return apiClient.post(`${this.baseEndpoint}/ai-generation`, config)
  }

  /**
   * Get AI test generation status
   */
  async getAITestGeneration(id: string): Promise<AITestGeneration> {
    return apiClient.get(`${this.baseEndpoint}/ai-generation/${id}`)
  }

  /**
   * Get AI test generations
   */
  async getAITestGenerations(params?: {
    status?: string
    limit?: number
    offset?: number
  }): Promise<AITestGeneration[]> {
    return apiClient.get(`${this.baseEndpoint}/ai-generation`, params)
  }

  /**
   * Cancel AI test generation
   */
  async cancelAITestGeneration(id: string): Promise<AITestGeneration> {
    return apiClient.delete(`${this.baseEndpoint}/ai-generation/${id}`)
  }

  /**
   * Apply generated tests
   */
  async applyGeneratedTests(
    generationId: string,
    testCaseIds: string[],
    targetSuite: string
  ): Promise<{ applied: number; skipped: number; errors: string[] }> {
    return apiClient.post(`${this.baseEndpoint}/ai-generation/${generationId}/apply`, {
      testCaseIds,
      targetSuite
    })
  }

  /**
   * Get test templates
   */
  async getTestTemplates(framework?: string): Promise<any[]> {
    const params = framework ? { framework } : undefined
    return apiClient.get(`${this.baseEndpoint}/templates`, params)
  }

  /**
   * Create test from template
   */
  async createFromTemplate(
    templateId: string,
    config: {
      name: string
      target: string
      variables: Record<string, any>
    }
  ): Promise<GeneratedTestCase> {
    return apiClient.post(`${this.baseEndpoint}/templates/${templateId}/create`, config)
  }

  /**
   * Validate test configuration
   */
  async validateTestConfig(config: TestConfig): Promise<{
    valid: boolean
    errors: string[]
    warnings: string[]
  }> {
    return apiClient.post(`${this.baseEndpoint}/validate-config`, config)
  }

  /**
   * Get test environments
   */
  async getTestEnvironments(): Promise<string[]> {
    return apiClient.get(`${this.baseEndpoint}/environments`)
  }

  /**
   * Get test frameworks
   */
  async getTestFrameworks(): Promise<Array<{
    name: string
    language: string
    description: string
    features: string[]
  }>> {
    return apiClient.get(`${this.baseEndpoint}/frameworks`)
  }

  /**
   * Export test results
   */
  async exportTestResults(
    executionId: string,
    format: 'json' | 'xml' | 'csv' | 'html'
  ): Promise<Blob> {
    return apiClient.get(`${this.baseEndpoint}/executions/${executionId}/export`, { format })
  }

  /**
   * Import test data
   */
  async importTestData(file: File, type: 'fixtures' | 'tests' | 'config'): Promise<any> {
    return apiClient.upload(`${this.baseEndpoint}/import`, file, { type })
  }
}

// Export singleton instance
export const testingAPI = new TestingAPI()

// React Query hooks for testing
export const testingQueries = {
  // Query keys
  keys: {
    all: ['testing'] as const,
    suites: () => [...testingQueries.keys.all, 'suites'] as const,
    suite: (id: string) => [...testingQueries.keys.suites(), id] as const,
    executions: () => [...testingQueries.keys.all, 'executions'] as const,
    execution: (id: string) => [...testingQueries.keys.executions(), id] as const,
    metrics: () => [...testingQueries.keys.all, 'metrics'] as const,
    coverage: () => [...testingQueries.keys.all, 'coverage'] as const,
    aiGeneration: () => [...testingQueries.keys.all, 'ai-generation'] as const,
  },

  // Query options
  options: {
    suites: () => ({
      queryKey: testingQueries.keys.suites(),
      queryFn: () => testingAPI.getTestSuites(),
      refetchInterval: 30000, // Refetch every 30 seconds
    }),

    suite: (id: string) => ({
      queryKey: testingQueries.keys.suite(id),
      queryFn: () => testingAPI.getTestSuite(id),
      enabled: !!id,
    }),

    executions: (params?: any) => ({
      queryKey: [...testingQueries.keys.executions(), params],
      queryFn: () => testingAPI.getTestExecutions(params),
    }),

    execution: (id: string) => ({
      queryKey: testingQueries.keys.execution(id),
      queryFn: () => testingAPI.getTestExecution(id),
      enabled: !!id,
      refetchInterval: (data: TestExecution | undefined) => {
        // Refetch every 2 seconds if running, otherwise every 30 seconds
        return data?.status === 'running' ? 2000 : 30000
      },
    }),

    metrics: (params?: any) => ({
      queryKey: [...testingQueries.keys.metrics(), params],
      queryFn: () => testingAPI.getTestMetrics(params),
      refetchInterval: 60000, // Refetch every minute
    }),

    coverage: (suiteId?: string, timeRange?: string) => ({
      queryKey: [...testingQueries.keys.coverage(), suiteId, timeRange],
      queryFn: () => testingAPI.getCoverageReport(suiteId, timeRange),
    }),

    aiGenerations: (params?: any) => ({
      queryKey: [...testingQueries.keys.aiGeneration(), params],
      queryFn: () => testingAPI.getAITestGenerations(params),
    }),

    aiGeneration: (id: string) => ({
      queryKey: [...testingQueries.keys.aiGeneration(), id],
      queryFn: () => testingAPI.getAITestGeneration(id),
      enabled: !!id,
      refetchInterval: (data: AITestGeneration | undefined) => {
        // Refetch every 2 seconds if generating, otherwise every 30 seconds
        return data?.status === 'generating' ? 2000 : 30000
      },
    }),

    frameworks: () => ({
      queryKey: [...testingQueries.keys.all, 'frameworks'],
      queryFn: () => testingAPI.getTestFrameworks(),
      staleTime: 1000 * 60 * 60, // 1 hour
    }),

    environments: () => ({
      queryKey: [...testingQueries.keys.all, 'environments'],
      queryFn: () => testingAPI.getTestEnvironments(),
      staleTime: 1000 * 60 * 60, // 1 hour
    }),
  },
}

export default testingAPI