import { GraphNode, GraphEdge, ExecutionState } from '@/components/LangGraph/ExecutionFlow'
import { GraphState } from '@/components/LangGraph/StateVisualization'
import { Checkpoint } from '@/components/LangGraph/CheckpointTimeline'

export interface LangGraphDefinition {
  nodes: LangGraphNodeDef[]
  edges: LangGraphEdgeDef[]
  metadata?: {
    name?: string
    description?: string
    version?: string
    author?: string
    created?: string
  }
}

export interface LangGraphNodeDef {
  id: string
  type: 'start' | 'end' | 'condition' | 'action' | 'agent' | 'tool'
  label: string
  implementation?: {
    module?: string
    function?: string
    class?: string
    config?: Record<string, any>
  }
  metadata?: Record<string, any>
}

export interface LangGraphEdgeDef {
  id: string
  source: string
  target: string
  condition?: string
  weight?: number
  metadata?: Record<string, any>
}

export interface ExecutionTrace {
  executionId: string
  graphId: string
  startTime: string
  endTime?: string
  status: 'running' | 'completed' | 'failed' | 'cancelled'
  steps: ExecutionStep[]
  finalState?: any
  error?: {
    message: string
    type: string
    stackTrace?: string
  }
}

export interface ExecutionStep {
  stepId: string
  nodeId: string
  timestamp: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped'
  input?: any
  output?: any
  state?: any
  executionTime?: number
  error?: string
  metadata?: Record<string, any>
}

/**
 * Parser for LangGraph execution data
 */
export class FlowParser {
  /**
   * Parse graph definition into UI components
   */
  static parseGraphDefinition(definition: LangGraphDefinition): {
    nodes: GraphNode[]
    edges: GraphEdge[]
  } {
    const nodes: GraphNode[] = definition.nodes.map(nodeDef => ({
      id: nodeDef.id,
      type: nodeDef.type,
      label: nodeDef.label,
      status: 'pending',
      position: { x: 0, y: 0 }, // Will be set by layout algorithm
      metadata: {
        ...nodeDef.metadata,
        implementation: nodeDef.implementation
      }
    }))

    const edges: GraphEdge[] = definition.edges.map(edgeDef => ({
      id: edgeDef.id,
      source: edgeDef.source,
      target: edgeDef.target,
      condition: edgeDef.condition,
      status: 'inactive'
    }))

    return { nodes, edges }
  }

  /**
   * Parse execution trace into execution state and checkpoints
   */
  static parseExecutionTrace(trace: ExecutionTrace): {
    executionState: ExecutionState
    checkpoints: Checkpoint[]
    stateHistory: GraphState[]
  } {
    const executionState: ExecutionState = {
      executionPhase: trace.status === 'running' ? 'running' :
                     trace.status === 'completed' ? 'completed' :
                     trace.status === 'failed' ? 'failed' : 'idle',
      completedNodes: trace.steps
        .filter(step => step.status === 'completed')
        .map(step => step.nodeId),
      activeEdges: [], // Will be computed based on current execution
      startTime: trace.startTime,
      endTime: trace.endTime
    }

    // Find current node (last running or first pending)
    const runningStep = trace.steps.find(step => step.status === 'running')
    const lastCompletedStep = trace.steps
      .filter(step => step.status === 'completed')
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())[0]

    if (runningStep) {
      executionState.currentNode = runningStep.nodeId
    } else if (lastCompletedStep) {
      executionState.currentNode = lastCompletedStep.nodeId
    }

    // Convert steps to checkpoints
    const checkpoints: Checkpoint[] = trace.steps.map((step, index) => ({
      id: step.stepId,
      timestamp: step.timestamp,
      nodeId: step.nodeId,
      nodeName: step.nodeId, // Could be enhanced with node labels
      stepNumber: index + 1,
      status: step.status === 'completed' ? 'success' :
              step.status === 'failed' ? 'error' :
              step.status === 'running' ? 'pending' : 'pending',
      executionTime: step.executionTime || 0,
      stateSnapshot: step.state,
      input: step.input,
      output: step.output,
      metadata: {
        ...step.metadata,
        errorMessage: step.error
      }
    }))

    // Convert state snapshots to state history
    const stateHistory: GraphState[] = trace.steps
      .filter(step => step.state)
      .map((step, index) => ({
        id: `state-${step.stepId}`,
        nodeId: step.nodeId,
        timestamp: step.timestamp,
        values: this.parseStateValues(step.state),
        metadata: {
          stepNumber: index + 1,
          executionTime: step.executionTime
        }
      }))

    return { executionState, checkpoints, stateHistory }
  }

  /**
   * Parse state object into state values
   */
  private static parseStateValues(state: any): any[] {
    if (!state || typeof state !== 'object') {
      return []
    }

    return Object.entries(state).map(([key, value]) => ({
      key,
      value,
      type: this.getValueType(value),
      timestamp: new Date().toISOString()
    }))
  }

  /**
   * Determine the type of a value
   */
  private static getValueType(value: any): string {
    if (value === null) return 'null'
    if (value === undefined) return 'undefined'
    if (Array.isArray(value)) return 'array'
    return typeof value
  }

  /**
   * Update execution state with new step data
   */
  static updateExecutionState(
    currentState: ExecutionState,
    newStep: ExecutionStep
  ): ExecutionState {
    const updatedState = { ...currentState }

    // Update current node
    if (newStep.status === 'running') {
      updatedState.currentNode = newStep.nodeId
    }

    // Add to completed nodes if completed
    if (newStep.status === 'completed' && !updatedState.completedNodes.includes(newStep.nodeId)) {
      updatedState.completedNodes = [...updatedState.completedNodes, newStep.nodeId]
    }

    // Update execution phase
    if (newStep.status === 'failed') {
      updatedState.executionPhase = 'failed'
    } else if (newStep.status === 'running') {
      updatedState.executionPhase = 'running'
    }

    return updatedState
  }

  /**
   * Calculate active edges based on current execution state
   */
  static calculateActiveEdges(
    edges: GraphEdge[],
    executionState: ExecutionState
  ): string[] {
    if (!executionState.currentNode) return []

    return edges
      .filter(edge =>
        edge.source === executionState.currentNode ||
        executionState.completedNodes.includes(edge.source)
      )
      .map(edge => edge.id)
  }

  /**
   * Generate sample graph for testing/demo
   */
  static generateSampleGraph(): LangGraphDefinition {
    return {
      metadata: {
        name: 'Sample Workflow',
        description: 'A sample LangGraph workflow for demonstration',
        version: '1.0.0'
      },
      nodes: [
        {
          id: 'start',
          type: 'start',
          label: 'Start',
          implementation: { function: 'workflow_start' }
        },
        {
          id: 'data_fetch',
          type: 'action',
          label: 'Fetch Data',
          implementation: { function: 'fetch_data', config: { timeout: 30 } }
        },
        {
          id: 'validate',
          type: 'condition',
          label: 'Validate',
          implementation: { function: 'validate_data' }
        },
        {
          id: 'process_agent',
          type: 'agent',
          label: 'Process with Agent',
          implementation: { module: 'agents.processor', class: 'ProcessorAgent' }
        },
        {
          id: 'format_tool',
          type: 'tool',
          label: 'Format Output',
          implementation: { module: 'tools.formatter', function: 'format_result' }
        },
        {
          id: 'error_handler',
          type: 'action',
          label: 'Handle Error',
          implementation: { function: 'handle_error' }
        },
        {
          id: 'end',
          type: 'end',
          label: 'End',
          implementation: { function: 'workflow_end' }
        }
      ],
      edges: [
        { id: 'e1', source: 'start', target: 'data_fetch' },
        { id: 'e2', source: 'data_fetch', target: 'validate' },
        { id: 'e3', source: 'validate', target: 'process_agent', condition: 'data_valid' },
        { id: 'e4', source: 'validate', target: 'error_handler', condition: 'data_invalid' },
        { id: 'e5', source: 'process_agent', target: 'format_tool' },
        { id: 'e6', source: 'format_tool', target: 'end' },
        { id: 'e7', source: 'error_handler', target: 'end' }
      ]
    }
  }

  /**
   * Generate sample execution trace
   */
  static generateSampleExecution(): ExecutionTrace {
    const now = new Date()
    const startTime = new Date(now.getTime() - 5000).toISOString()

    return {
      executionId: 'exec-' + Date.now(),
      graphId: 'sample-graph',
      startTime,
      status: 'running',
      steps: [
        {
          stepId: 'step-1',
          nodeId: 'start',
          timestamp: startTime,
          status: 'completed',
          executionTime: 10,
          state: { initialized: true, input: 'sample data' }
        },
        {
          stepId: 'step-2',
          nodeId: 'data_fetch',
          timestamp: new Date(now.getTime() - 4000).toISOString(),
          status: 'completed',
          executionTime: 850,
          input: { query: 'SELECT * FROM data' },
          output: { rows: 150, data: '[...]' },
          state: { data_loaded: true, row_count: 150 }
        },
        {
          stepId: 'step-3',
          nodeId: 'validate',
          timestamp: new Date(now.getTime() - 3000).toISOString(),
          status: 'completed',
          executionTime: 45,
          input: { data: '[...]', rules: ['not_empty', 'valid_format'] },
          output: { valid: true, warnings: [] },
          state: { validation_passed: true, data_quality: 0.95 }
        },
        {
          stepId: 'step-4',
          nodeId: 'process_agent',
          timestamp: new Date(now.getTime() - 2000).toISOString(),
          status: 'running',
          input: { data: '[...]', task: 'analyze_sentiment' },
          state: { processing: true, progress: 0.6 }
        }
      ]
    }
  }

  /**
   * Export execution data for debugging or analysis
   */
  static exportExecutionData(
    trace: ExecutionTrace,
    format: 'json' | 'csv'
  ): string {
    if (format === 'json') {
      return JSON.stringify(trace, null, 2)
    }

    // CSV format
    const headers = ['stepId', 'nodeId', 'timestamp', 'status', 'executionTime', 'error']
    const rows = trace.steps.map(step => [
      step.stepId,
      step.nodeId,
      step.timestamp,
      step.status,
      step.executionTime || 0,
      step.error || ''
    ])

    return [headers, ...rows].map(row => row.join(',')).join('\n')
  }

  /**
   * Validate graph definition
   */
  static validateGraph(definition: LangGraphDefinition): {
    valid: boolean
    errors: string[]
    warnings: string[]
  } {
    const errors: string[] = []
    const warnings: string[] = []

    // Check for required fields
    if (!definition.nodes || definition.nodes.length === 0) {
      errors.push('Graph must have at least one node')
    }

    // Check for start and end nodes
    const startNodes = definition.nodes.filter(n => n.type === 'start')
    const endNodes = definition.nodes.filter(n => n.type === 'end')

    if (startNodes.length === 0) {
      warnings.push('Graph should have a start node')
    } else if (startNodes.length > 1) {
      warnings.push('Graph has multiple start nodes')
    }

    if (endNodes.length === 0) {
      warnings.push('Graph should have an end node')
    }

    // Check for orphaned nodes
    const nodeIds = new Set(definition.nodes.map(n => n.id))
    const connectedNodes = new Set<string>()

    definition.edges?.forEach(edge => {
      connectedNodes.add(edge.source)
      connectedNodes.add(edge.target)
    })

    const orphanedNodes = definition.nodes.filter(n =>
      n.type !== 'start' && n.type !== 'end' && !connectedNodes.has(n.id)
    )

    if (orphanedNodes.length > 0) {
      warnings.push(`Found ${orphanedNodes.length} orphaned nodes: ${orphanedNodes.map(n => n.id).join(', ')}`)
    }

    // Check for invalid edge references
    definition.edges?.forEach(edge => {
      if (!nodeIds.has(edge.source)) {
        errors.push(`Edge ${edge.id} references unknown source node: ${edge.source}`)
      }
      if (!nodeIds.has(edge.target)) {
        errors.push(`Edge ${edge.id} references unknown target node: ${edge.target}`)
      }
    })

    return {
      valid: errors.length === 0,
      errors,
      warnings
    }
  }
}