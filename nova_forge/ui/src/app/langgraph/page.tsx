"use client"

import { useState, useEffect } from 'react'
import { AuthGuard } from "@/components/Auth/AuthGuard"
import { ExecutionFlow, GraphNode, GraphEdge, ExecutionState } from '@/components/LangGraph/ExecutionFlow'
import { CheckpointTimeline, Checkpoint } from '@/components/LangGraph/CheckpointTimeline'
import { NodeDetails, NodeDetails as NodeDetailsType } from '@/components/LangGraph/NodeDetails'
import { StateVisualization } from '@/components/LangGraph/StateVisualization'
import { FlowControls } from '@/components/LangGraph/FlowControls'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import {
  PlayCircle,
  PauseCircle,
  RotateCcw,
  Download,
  Settings,
  Activity,
  Clock,
  BarChart3
} from 'lucide-react'
import { cn } from '@/lib/utils'

// Mock data for demonstration
const mockNodes: GraphNode[] = [
  {
    id: 'start',
    type: 'start',
    label: 'Start',
    status: 'completed',
    position: { x: 100, y: 300 },
    executionTime: 5
  },
  {
    id: 'analyze-input',
    type: 'agent',
    label: 'Analyze Input',
    status: 'completed',
    position: { x: 250, y: 200 },
    executionTime: 250,
    metadata: { agentId: 'input-analyzer-v2' }
  },
  {
    id: 'decision-point',
    type: 'condition',
    label: 'Route Decision',
    status: 'completed',
    position: { x: 400, y: 300 },
    executionTime: 15
  },
  {
    id: 'process-data',
    type: 'action',
    label: 'Process Data',
    status: 'running',
    position: { x: 550, y: 200 },
    executionTime: 0
  },
  {
    id: 'fallback-handler',
    type: 'action',
    label: 'Fallback Handler',
    status: 'pending',
    position: { x: 550, y: 400 },
    executionTime: 0
  },
  {
    id: 'generate-response',
    type: 'tool',
    label: 'Generate Response',
    status: 'pending',
    position: { x: 700, y: 200 },
    executionTime: 0
  },
  {
    id: 'end',
    type: 'end',
    label: 'End',
    status: 'pending',
    position: { x: 850, y: 300 },
    executionTime: 0
  }
]

const mockEdges: GraphEdge[] = [
  { id: 'e1', source: 'start', target: 'analyze-input', status: 'completed' },
  { id: 'e2', source: 'analyze-input', target: 'decision-point', status: 'completed' },
  { id: 'e3', source: 'decision-point', target: 'process-data', condition: 'valid input', status: 'active' },
  { id: 'e4', source: 'decision-point', target: 'fallback-handler', condition: 'invalid input', status: 'inactive' },
  { id: 'e5', source: 'process-data', target: 'generate-response', status: 'inactive' },
  { id: 'e6', source: 'fallback-handler', target: 'end', status: 'inactive' },
  { id: 'e7', source: 'generate-response', target: 'end', status: 'inactive' }
]

const mockCheckpoints: Checkpoint[] = [
  {
    id: 'cp1',
    timestamp: '2025-01-15T10:00:00Z',
    nodeId: 'start',
    nodeName: 'Start',
    stepNumber: 1,
    status: 'success',
    executionTime: 5,
    stateSnapshot: { phase: 'initialization' }
  },
  {
    id: 'cp2',
    timestamp: '2025-01-15T10:00:01Z',
    nodeId: 'analyze-input',
    nodeName: 'Analyze Input',
    stepNumber: 2,
    status: 'success',
    executionTime: 250,
    stateSnapshot: {
      phase: 'analysis',
      inputType: 'text',
      confidence: 0.95,
      extractedEntities: ['user_query', 'intent']
    },
    metadata: { agentId: 'input-analyzer-v2', memoryUsage: 1024000 }
  },
  {
    id: 'cp3',
    timestamp: '2025-01-15T10:00:02Z',
    nodeId: 'decision-point',
    nodeName: 'Route Decision',
    stepNumber: 3,
    status: 'success',
    executionTime: 15,
    stateSnapshot: {
      phase: 'routing',
      decision: 'process-data',
      confidence: 0.87
    }
  },
  {
    id: 'cp4',
    timestamp: '2025-01-15T10:00:03Z',
    nodeId: 'process-data',
    nodeName: 'Process Data',
    stepNumber: 4,
    status: 'pending',
    executionTime: 0,
    stateSnapshot: { phase: 'processing' }
  }
]

const mockExecutionState: ExecutionState = {
  currentNode: 'process-data',
  completedNodes: ['start', 'analyze-input', 'decision-point'],
  activeEdges: ['e3'],
  executionPhase: 'running',
  startTime: '2025-01-15T10:00:00Z'
}

export default function LangGraphPage() {
  const [selectedNode, setSelectedNode] = useState<NodeDetailsType | null>(null)
  const [currentCheckpoint, setCurrentCheckpoint] = useState<string>('cp3')
  const [executionState, setExecutionState] = useState<ExecutionState>(mockExecutionState)
  const [nodes, setNodes] = useState<GraphNode[]>(mockNodes)
  const [edges, setEdges] = useState<GraphEdge[]>(mockEdges)
  const [isPlaying, setIsPlaying] = useState(false)

  // Convert GraphNode to NodeDetailsType for the details panel
  const getNodeDetails = (node: GraphNode): NodeDetailsType => ({
    id: node.id,
    type: node.type,
    name: node.label,
    description: `LangGraph node of type ${node.type}`,
    status: node.status,
    input: node.input,
    output: node.output,
    agentId: node.metadata?.agentId,
    metrics: node.executionTime ? {
      startTime: new Date(Date.now() - node.executionTime).toISOString(),
      endTime: node.status === 'completed' ? new Date().toISOString() : undefined,
      executionTime: node.executionTime,
      memoryUsed: node.metadata?.memoryUsage
    } : undefined,
    metadata: node.metadata
  })

  const handleNodeClick = (node: GraphNode) => {
    setSelectedNode(getNodeDetails(node))
  }

  const handleExecutionControl = (action: 'play' | 'pause' | 'reset' | 'step') => {
    switch (action) {
      case 'play':
        setIsPlaying(true)
        setExecutionState(prev => ({ ...prev, executionPhase: 'running' }))
        break
      case 'pause':
        setIsPlaying(false)
        setExecutionState(prev => ({ ...prev, executionPhase: 'paused' }))
        break
      case 'reset':
        setIsPlaying(false)
        setExecutionState({
          currentNode: undefined,
          completedNodes: [],
          activeEdges: [],
          executionPhase: 'idle'
        })
        setNodes(nodes.map(n => ({ ...n, status: 'pending', executionTime: 0 })))
        break
      case 'step':
        // Simulate step execution
        const currentNodeId = executionState.currentNode
        if (currentNodeId) {
          const nodeIndex = nodes.findIndex(n => n.id === currentNodeId)
          if (nodeIndex >= 0) {
            setNodes(prev => prev.map((n, i) =>
              i === nodeIndex ? { ...n, status: 'completed', executionTime: Math.random() * 500 + 50 } : n
            ))
          }
        }
        break
    }
  }

  const handleCheckpointSelect = (checkpoint: Checkpoint) => {
    setCurrentCheckpoint(checkpoint.id)

    // Update visualization to reflect checkpoint state
    const checkpointIndex = mockCheckpoints.findIndex(cp => cp.id === checkpoint.id)
    const completedNodes = mockCheckpoints.slice(0, checkpointIndex + 1).map(cp => cp.nodeId)

    setExecutionState(prev => ({
      ...prev,
      currentNode: checkpoint.nodeId,
      completedNodes
    }))
  }

  const handleReplayFrom = (checkpoint: Checkpoint) => {
    console.log('Replaying from checkpoint:', checkpoint.id)
    handleCheckpointSelect(checkpoint)
  }

  const handleExport = (format: 'png' | 'svg' | 'json' | 'csv') => {
    console.log('Exporting as:', format)
    // Export functionality would be implemented here
  }

  return (
    <AuthGuard>
      <div className="flex-1 space-y-6 p-8 pt-6">
        {/* Page Header */}
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-3xl font-bold tracking-tight">LangGraph Execution Visualizer</h2>
            <p className="text-muted-foreground">
              Interactive visualization and debugging for LangGraph workflow executions
            </p>
          </div>

          <div className="flex items-center space-x-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => handleExecutionControl(isPlaying ? 'pause' : 'play')}
              className="flex items-center space-x-2"
            >
              {isPlaying ? <PauseCircle className="h-4 w-4" /> : <PlayCircle className="h-4 w-4" />}
              <span>{isPlaying ? 'Pause' : 'Play'}</span>
            </Button>

            <Button
              variant="outline"
              size="sm"
              onClick={() => handleExecutionControl('reset')}
              className="flex items-center space-x-2"
            >
              <RotateCcw className="h-4 w-4" />
              <span>Reset</span>
            </Button>

            <Separator orientation="vertical" className="h-6" />

            <Button
              variant="outline"
              size="sm"
              onClick={() => handleExport('png')}
              className="flex items-center space-x-2"
            >
              <Download className="h-4 w-4" />
              <span>Export</span>
            </Button>
          </div>
        </div>

        {/* Status Overview */}
        <div className="grid gap-4 md:grid-cols-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Execution Status</CardTitle>
              <Activity className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="flex items-center space-x-2">
                <Badge
                  variant={
                    executionState.executionPhase === 'running' ? 'default' :
                    executionState.executionPhase === 'completed' ? 'secondary' :
                    executionState.executionPhase === 'failed' ? 'destructive' : 'outline'
                  }
                  className="capitalize"
                >
                  {executionState.executionPhase}
                </Badge>
                {executionState.currentNode && (
                  <span className="text-sm text-muted-foreground">
                    @ {nodes.find(n => n.id === executionState.currentNode)?.label}
                  </span>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Progress</CardTitle>
              <BarChart3 className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {executionState.completedNodes.length}/{nodes.length}
              </div>
              <p className="text-xs text-muted-foreground">
                nodes completed
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Checkpoints</CardTitle>
              <Clock className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{mockCheckpoints.length}</div>
              <p className="text-xs text-muted-foreground">
                execution snapshots
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Total Runtime</CardTitle>
              <Clock className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {Math.round(mockCheckpoints.reduce((sum, cp) => sum + cp.executionTime, 0))}ms
              </div>
              <p className="text-xs text-muted-foreground">
                execution time
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Main Visualization */}
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Flow Diagram */}
          <div className="lg:col-span-2">
            <ExecutionFlow
              nodes={nodes}
              edges={edges}
              executionState={executionState}
              onNodeClick={handleNodeClick}
              onExecutionControl={handleExecutionControl}
              className="h-[600px]"
            />
          </div>

          {/* Node Details Panel */}
          <div>
            <NodeDetails
              node={selectedNode}
              onClose={() => setSelectedNode(null)}
              onRetry={(nodeId) => console.log('Retry node:', nodeId)}
              onEdit={(nodeId, config) => console.log('Edit node:', nodeId, config)}
              className="h-[600px] overflow-auto"
            />
          </div>
        </div>

        {/* Secondary Panels */}
        <Tabs defaultValue="timeline" className="w-full">
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="timeline">Execution Timeline</TabsTrigger>
            <TabsTrigger value="state">State Visualization</TabsTrigger>
            <TabsTrigger value="controls">Flow Controls</TabsTrigger>
          </TabsList>

          <TabsContent value="timeline" className="space-y-4">
            <CheckpointTimeline
              checkpoints={mockCheckpoints}
              currentCheckpoint={currentCheckpoint}
              onCheckpointSelect={handleCheckpointSelect}
              onReplayFrom={handleReplayFrom}
              autoplay={false}
              playbackSpeed={1}
            />
          </TabsContent>

          <TabsContent value="state" className="space-y-4">
            <StateVisualization
              currentState={{
                id: currentCheckpoint,
                nodeId: mockCheckpoints.find(cp => cp.id === currentCheckpoint)?.nodeId || '',
                timestamp: mockCheckpoints.find(cp => cp.id === currentCheckpoint)?.timestamp || '',
                values: Object.entries(mockCheckpoints.find(cp => cp.id === currentCheckpoint)?.stateSnapshot || {}).map(([key, value]) => ({
                  key,
                  value,
                  type: typeof value as 'string' | 'number' | 'boolean' | 'object' | 'array' | 'null' | 'undefined'
                }))
              }}
              onStateUpdate={(key: string, value: any) => console.log('State update:', key, value)}
            />
          </TabsContent>

          <TabsContent value="controls" className="space-y-4">
            <FlowControls
              executionState={executionState.executionPhase}
              playbackSpeed={1}
              currentStep={executionState.completedNodes.length}
              totalSteps={nodes.length}
              breakpoints={[]}
              autoSave={true}
              debugMode={false}
              onPlay={() => handleExecutionControl('play')}
              onPause={() => handleExecutionControl('pause')}
              onReset={() => handleExecutionControl('reset')}
              onStepForward={() => handleExecutionControl('step')}
              onExportExecution={handleExport}
            />
          </TabsContent>
        </Tabs>
      </div>
    </AuthGuard>
  )
}