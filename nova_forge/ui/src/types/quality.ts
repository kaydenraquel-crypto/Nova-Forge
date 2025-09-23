// Test execution and quality management types

export type TestStatus = 'pending' | 'running' | 'passed' | 'failed' | 'skipped' | 'aborted'
export type TestSeverity = 'low' | 'medium' | 'high' | 'critical'
export type TestType = 'unit' | 'integration' | 'e2e' | 'performance' | 'security' | 'api'
export type CoverageType = 'line' | 'branch' | 'function' | 'statement'

// Core test interfaces
export interface TestCase {
  id: string
  name: string
  description?: string
  type: TestType
  status: TestStatus
  severity: TestSeverity
  duration?: number
  startTime?: string
  endTime?: string
  errorMessage?: string
  stackTrace?: string
  assertions: TestAssertion[]
  tags: string[]
  metadata: Record<string, any>
}

export interface TestAssertion {
  id: string
  description: string
  expected: any
  actual: any
  passed: boolean
  message?: string
}

export interface TestSuite {
  id: string
  name: string
  description?: string
  type: TestType
  status: TestStatus
  totalTests: number
  passedTests: number
  failedTests: number
  skippedTests: number
  duration: number
  startTime: string
  endTime?: string
  testCases: TestCase[]
  environment: TestEnvironment
  configuration: TestConfiguration
  coverage?: TestCoverage
}

export interface TestExecution {
  id: string
  name: string
  status: TestStatus
  trigger: 'manual' | 'scheduled' | 'webhook' | 'ci_cd'
  triggeredBy: string
  startTime: string
  endTime?: string
  duration?: number
  totalSuites: number
  totalTests: number
  passedTests: number
  failedTests: number
  skippedTests: number
  testSuites: TestSuite[]
  environment: TestEnvironment
  logs: TestLog[]
  artifacts: TestArtifact[]
}

// Test configuration
export interface TestConfiguration {
  id: string
  name: string
  description?: string
  type: TestType
  environment: string
  parameters: TestParameter[]
  timeout: number
  retries: number
  parallel: boolean
  tags: string[]
  schedule?: TestSchedule
  notifications: TestNotification[]
  createdAt: string
  updatedAt: string
  createdBy: string
}

export interface TestParameter {
  name: string
  type: 'string' | 'number' | 'boolean' | 'array' | 'object'
  value: any
  required: boolean
  description?: string
  validation?: {
    min?: number
    max?: number
    pattern?: string
    options?: string[]
  }
}

export interface TestSchedule {
  enabled: boolean
  cron: string
  timezone: string
  nextRun?: string
}

export interface TestNotification {
  type: 'email' | 'slack' | 'webhook'
  target: string
  events: ('start' | 'complete' | 'failure' | 'success')[]
  enabled: boolean
}

// Test environment
export interface TestEnvironment {
  id: string
  name: string
  type: 'development' | 'staging' | 'production' | 'sandbox'
  url?: string
  database?: DatabaseConfig
  services: ServiceConfig[]
  variables: Record<string, string>
  resources: ResourceAllocation
  status: 'available' | 'busy' | 'maintenance' | 'error'
}

export interface DatabaseConfig {
  type: string
  host: string
  port: number
  database: string
  schema?: string
}

export interface ServiceConfig {
  name: string
  url: string
  version: string
  healthCheck: string
  status: 'healthy' | 'unhealthy' | 'unknown'
}

export interface ResourceAllocation {
  cpu: number
  memory: number
  storage: number
  network: number
}

// Test coverage
export interface TestCoverage {
  overall: CoverageMetric
  byType: Record<CoverageType, CoverageMetric>
  byFile: FileCoverage[]
  byDirectory: DirectoryCoverage[]
  trends: CoverageTrend[]
}

export interface CoverageMetric {
  percentage: number
  covered: number
  total: number
  uncovered: number
}

export interface FileCoverage {
  path: string
  name: string
  coverage: Record<CoverageType, CoverageMetric>
  lines: LineCoverage[]
}

export interface LineCoverage {
  number: number
  covered: boolean
  executions: number
  branch?: boolean
}

export interface DirectoryCoverage {
  path: string
  name: string
  coverage: Record<CoverageType, CoverageMetric>
  fileCount: number
}

export interface CoverageTrend {
  date: string
  coverage: Record<CoverageType, number>
}

// Test reporting
export interface TestReport {
  id: string
  name: string
  type: 'execution' | 'coverage' | 'performance' | 'trend'
  execution: TestExecution
  generatedAt: string
  generatedBy: string
  format: 'html' | 'pdf' | 'json' | 'xml'
  url?: string
  summary: TestSummary
  metrics: TestMetrics
  trends: TestTrend[]
  recommendations: TestRecommendation[]
}

export interface TestSummary {
  totalExecutions: number
  totalTests: number
  passRate: number
  failRate: number
  avgDuration: number
  coverage: number
  reliability: number
  performance: number
}

export interface TestMetrics {
  execution: ExecutionMetrics
  performance: PerformanceMetrics
  reliability: ReliabilityMetrics
  coverage: CoverageMetrics
}

export interface ExecutionMetrics {
  totalRuns: number
  successfulRuns: number
  failedRuns: number
  abortedRuns: number
  avgDuration: number
  maxDuration: number
  minDuration: number
}

export interface PerformanceMetrics {
  avgResponseTime: number
  maxResponseTime: number
  minResponseTime: number
  throughput: number
  errorRate: number
  memoryUsage: number
  cpuUsage: number
}

export interface ReliabilityMetrics {
  uptime: number
  availability: number
  meanTimeBetweenFailures: number
  meanTimeToRecovery: number
  errorRate: number
}

export interface CoverageMetrics {
  linesCovered: number
  linesTotal: number
  branchesCovered: number
  branchesTotal: number
  functionsCovered: number
  functionsTotal: number
}

// Test trends and analytics
export interface TestTrend {
  date: string
  metric: string
  value: number
  change: number
  changePercent: number
}

export interface TestRecommendation {
  id: string
  type: 'performance' | 'coverage' | 'reliability' | 'maintenance'
  severity: TestSeverity
  title: string
  description: string
  impact: string
  effort: 'low' | 'medium' | 'high'
  actions: RecommendationAction[]
}

export interface RecommendationAction {
  description: string
  type: 'code_change' | 'config_change' | 'infrastructure' | 'process'
  effort: 'low' | 'medium' | 'high'
  impact: 'low' | 'medium' | 'high'
}

// Test logs and artifacts
export interface TestLog {
  id: string
  timestamp: string
  level: 'debug' | 'info' | 'warn' | 'error'
  message: string
  source: string
  metadata?: Record<string, any>
}

export interface TestArtifact {
  id: string
  name: string
  type: 'screenshot' | 'video' | 'log' | 'report' | 'data' | 'other'
  url: string
  size: number
  mimeType: string
  createdAt: string
  metadata?: Record<string, any>
}

// Filters and search
export interface TestFilters {
  search: string
  status: TestStatus[]
  type: TestType[]
  severity: TestSeverity[]
  environment: string[]
  dateRange: {
    start?: string
    end?: string
  }
  duration: {
    min?: number
    max?: number
  }
  tags: string[]
}

export interface TestStatistics {
  total: number
  byStatus: Record<TestStatus, number>
  byType: Record<TestType, number>
  bySeverity: Record<TestSeverity, number>
  passRate: number
  avgDuration: number
  totalDuration: number
}

// Real-time updates
export interface TestUpdate {
  type: 'execution_start' | 'execution_complete' | 'test_start' | 'test_complete' | 'suite_complete'
  executionId: string
  suiteId?: string
  testId?: string
  data: any
  timestamp: string
}

// Template management
export interface TestTemplate {
  id: string
  name: string
  description?: string
  type: TestType
  configuration: Partial<TestConfiguration>
  parameters: TestParameter[]
  tags: string[]
  isPublic: boolean
  createdAt: string
  updatedAt: string
  createdBy: string
  usageCount: number
}