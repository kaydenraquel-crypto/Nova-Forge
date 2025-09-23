// Quality Dashboard Components - FRONTEND-001 Implementation
// Nova Forge Phase 3 - Quality & Guardrails

export { default as TestExecutionDashboard } from './TestExecutionDashboard'
export { default as TestProgressVisualizer } from './TestProgressVisualizer'
export { default as TestFilterPanel, TestAdvancedSearch } from './TestFilterPanel'
export { default as TestTimelineView } from './TestTimelineView'
export { default as TestFailureAnalysis } from './TestFailureAnalysis'
export { default as TestReportViewer } from './TestReportViewer'
export { default as TestCoverageVisualization } from './TestCoverageVisualization'
export { default as TestPerformanceDashboard } from './TestPerformanceDashboard'

// Re-export types for convenience
export type {
  TestExecution,
  TestSuite,
  TestCase,
  TestStatus,
  TestType,
  TestSeverity,
  TestFilters,
  TestStatistics,
  TestReport,
  TestCoverage,
  TestMetrics,
  TestConfiguration,
  TestEnvironment,
  TestTemplate,
  PerformanceMetrics
} from '@/types/quality'