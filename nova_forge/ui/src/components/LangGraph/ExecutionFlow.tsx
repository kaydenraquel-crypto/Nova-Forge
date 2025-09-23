"use client"

import { useState, useEffect, useRef, useCallback } from 'react'
import { ZoomIn, ZoomOut, Move, RotateCcw, Download, Play, Pause, SkipForward } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export interface GraphNode {
  id: string
  type: 'start' | 'end' | 'condition' | 'action' | 'agent' | 'tool'
  label: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'skipped'
  position: { x: number; y: number }
  metadata?: Record<string, any>
  executionTime?: number
  input?: any
  output?: any
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  condition?: string
  status: 'inactive' | 'active' | 'completed'
}

export interface ExecutionState {
  currentNode?: string
  completedNodes: string[]
  activeEdges: string[]
  executionPhase: 'idle' | 'running' | 'paused' | 'completed' | 'failed'
  startTime?: string
  endTime?: string
}

interface ExecutionFlowProps {
  nodes: GraphNode[]
  edges: GraphEdge[]
  executionState: ExecutionState
  onNodeClick?: (node: GraphNode) => void
  onExecutionControl?: (action: 'play' | 'pause' | 'reset' | 'step') => void
  className?: string
}

const nodeColors = {
  start: 'fill-green-500 stroke-green-700',
  end: 'fill-red-500 stroke-red-700',
  condition: 'fill-yellow-500 stroke-yellow-700',
  action: 'fill-blue-500 stroke-blue-700',
  agent: 'fill-purple-500 stroke-purple-700',
  tool: 'fill-orange-500 stroke-orange-700'
}

const statusColors = {
  pending: 'opacity-40',
  running: 'animate-pulse shadow-lg',
  completed: 'opacity-100 brightness-110',
  failed: 'fill-red-600 stroke-red-800',
  skipped: 'opacity-30 brightness-75'
}

export function ExecutionFlow({
  nodes,
  edges,
  executionState,
  onNodeClick,
  onExecutionControl,
  className
}: ExecutionFlowProps) {
  const svgRef = useRef<SVGSVGElement>(null)
  const [transform, setTransform] = useState({ x: 0, y: 0, scale: 1 })
  const [isPanning, setIsPanning] = useState(false)
  const [panStart, setPanStart] = useState({ x: 0, y: 0 })
  const [selectedNode, setSelectedNode] = useState<string | null>(null)

  // Calculate SVG viewBox based on node positions
  const viewBox = useCallback(() => {
    if (nodes.length === 0) return "0 0 800 600"

    const positions = nodes.map(n => n.position)
    const minX = Math.min(...positions.map(p => p.x)) - 100
    const maxX = Math.max(...positions.map(p => p.x)) + 100
    const minY = Math.min(...positions.map(p => p.y)) - 100
    const maxY = Math.max(...positions.map(p => p.y)) + 100

    return `${minX} ${minY} ${maxX - minX} ${maxY - minY}`
  }, [nodes])

  // Handle mouse events for panning and zooming
  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button === 0) { // Left click
      setIsPanning(true)
      setPanStart({ x: e.clientX - transform.x, y: e.clientY - transform.y })
    }
  }

  const handleMouseMove = (e: React.MouseEvent) => {
    if (isPanning) {
      setTransform(prev => ({
        ...prev,
        x: e.clientX - panStart.x,
        y: e.clientY - panStart.y
      }))
    }
  }

  const handleMouseUp = () => {
    setIsPanning(false)
  }

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault()
    const delta = e.deltaY > 0 ? 0.9 : 1.1
    setTransform(prev => ({
      ...prev,
      scale: Math.max(0.1, Math.min(3, prev.scale * delta))
    }))
  }

  // Zoom controls
  const zoomIn = () => setTransform(prev => ({ ...prev, scale: Math.min(3, prev.scale * 1.2) }))
  const zoomOut = () => setTransform(prev => ({ ...prev, scale: Math.max(0.1, prev.scale * 0.8) }))
  const resetZoom = () => setTransform({ x: 0, y: 0, scale: 1 })

  // Export functionality
  const exportSVG = () => {
    if (!svgRef.current) return

    const svgData = new XMLSerializer().serializeToString(svgRef.current)
    const blob = new Blob([svgData], { type: 'image/svg+xml' })
    const url = URL.createObjectURL(blob)

    const link = document.createElement('a')
    link.href = url
    link.download = `langgraph-execution-${Date.now()}.svg`
    link.click()

    URL.revokeObjectURL(url)
  }

  // Node click handler
  const handleNodeClick = (node: GraphNode) => {
    setSelectedNode(node.id)
    onNodeClick?.(node)
  }

  // Render edge with animation for active states
  const renderEdge = (edge: GraphEdge) => {
    const sourceNode = nodes.find(n => n.id === edge.source)
    const targetNode = nodes.find(n => n.id === edge.target)

    if (!sourceNode || !targetNode) return null

    const isActive = executionState.activeEdges.includes(edge.id)
    const isCompleted = edge.status === 'completed'

    return (
      <g key={edge.id}>
        <defs>
          <marker
            id={`arrowhead-${edge.id}`}
            markerWidth="10"
            markerHeight="7"
            refX="9"
            refY="3.5"
            orient="auto"
          >
            <polygon
              points="0 0, 10 3.5, 0 7"
              className={cn(
                isActive ? 'fill-blue-500' : isCompleted ? 'fill-gray-700' : 'fill-gray-400'
              )}
            />
          </marker>
        </defs>

        <line
          x1={sourceNode.position.x}
          y1={sourceNode.position.y}
          x2={targetNode.position.x}
          y2={targetNode.position.y}
          className={cn(
            'stroke-2',
            isActive ? 'stroke-blue-500 animate-pulse' :
            isCompleted ? 'stroke-gray-700' : 'stroke-gray-400'
          )}
          markerEnd={`url(#arrowhead-${edge.id})`}
        />

        {edge.condition && (
          <text
            x={(sourceNode.position.x + targetNode.position.x) / 2}
            y={(sourceNode.position.y + targetNode.position.y) / 2 - 10}
            className="text-xs fill-gray-600 text-center"
            textAnchor="middle"
          >
            {edge.condition}
          </text>
        )}
      </g>
    )
  }

  // Render node with status indicators
  const renderNode = (node: GraphNode) => {
    const isSelected = selectedNode === node.id
    const isCurrent = executionState.currentNode === node.id
    const isCompleted = executionState.completedNodes.includes(node.id)

    const nodeShape = node.type === 'condition' ? 'diamond' :
                     node.type === 'start' || node.type === 'end' ? 'circle' : 'rect'

    return (
      <g
        key={node.id}
        transform={`translate(${node.position.x}, ${node.position.y})`}
        onClick={() => handleNodeClick(node)}
        className="cursor-pointer"
      >
        {/* Node shape */}
        {nodeShape === 'circle' && (
          <circle
            r="25"
            className={cn(
              nodeColors[node.type],
              statusColors[node.status],
              isSelected && 'stroke-4 stroke-blue-500',
              isCurrent && 'animate-bounce'
            )}
          />
        )}

        {nodeShape === 'rect' && (
          <rect
            x="-40"
            y="-20"
            width="80"
            height="40"
            rx="8"
            className={cn(
              nodeColors[node.type],
              statusColors[node.status],
              isSelected && 'stroke-4 stroke-blue-500',
              isCurrent && 'animate-pulse'
            )}
          />
        )}

        {nodeShape === 'diamond' && (
          <polygon
            points="-30,0 0,-20 30,0 0,20"
            className={cn(
              nodeColors[node.type],
              statusColors[node.status],
              isSelected && 'stroke-4 stroke-blue-500',
              isCurrent && 'animate-pulse'
            )}
          />
        )}

        {/* Node label */}
        <text
          y="5"
          className="text-xs fill-white font-medium text-center"
          textAnchor="middle"
        >
          {node.label}
        </text>

        {/* Status indicator */}
        {(node.status === 'running' || node.status === 'failed') && (
          <circle
            cx="25"
            cy="-25"
            r="8"
            className={cn(
              node.status === 'running' ? 'fill-blue-500 animate-pulse' : 'fill-red-500',
              'stroke-2 stroke-white'
            )}
          />
        )}

        {/* Execution time */}
        {node.executionTime && isCompleted && (
          <text
            y="35"
            className="text-xs fill-gray-600 text-center"
            textAnchor="middle"
          >
            {node.executionTime}ms
          </text>
        )}
      </g>
    )
  }

  return (
    <Card className={cn("w-full h-full", className)}>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <span>LangGraph Execution Flow</span>
            {executionState.executionPhase !== 'idle' && (
              <span className={cn(
                "px-2 py-1 text-xs rounded",
                executionState.executionPhase === 'running' ? 'bg-blue-100 text-blue-800' :
                executionState.executionPhase === 'paused' ? 'bg-yellow-100 text-yellow-800' :
                executionState.executionPhase === 'completed' ? 'bg-green-100 text-green-800' :
                'bg-red-100 text-red-800'
              )}>
                {executionState.executionPhase}
              </span>
            )}
          </CardTitle>

          {/* Controls */}
          <div className="flex items-center space-x-2">
            {onExecutionControl && (
              <>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onExecutionControl('play')}
                  disabled={executionState.executionPhase === 'running'}
                >
                  <Play className="h-4 w-4" />
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onExecutionControl('pause')}
                  disabled={executionState.executionPhase !== 'running'}
                >
                  <Pause className="h-4 w-4" />
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onExecutionControl('step')}
                  disabled={executionState.executionPhase === 'running'}
                >
                  <SkipForward className="h-4 w-4" />
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onExecutionControl('reset')}
                >
                  <RotateCcw className="h-4 w-4" />
                </Button>
              </>
            )}

            <div className="border-l border-gray-300 pl-2 ml-2 flex items-center space-x-1">
              <Button size="sm" variant="outline" onClick={zoomIn}>
                <ZoomIn className="h-4 w-4" />
              </Button>
              <Button size="sm" variant="outline" onClick={zoomOut}>
                <ZoomOut className="h-4 w-4" />
              </Button>
              <Button size="sm" variant="outline" onClick={resetZoom}>
                <Move className="h-4 w-4" />
              </Button>
              <Button size="sm" variant="outline" onClick={exportSVG}>
                <Download className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      </CardHeader>

      <CardContent className="p-0 h-full">
        <div
          className="w-full h-96 overflow-hidden bg-gray-50 relative"
          onWheel={handleWheel}
        >
          <svg
            ref={svgRef}
            className="w-full h-full cursor-grab active:cursor-grabbing"
            viewBox={viewBox()}
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
            style={{
              transform: `translate(${transform.x}px, ${transform.y}px) scale(${transform.scale})`
            }}
          >
            {/* Background grid */}
            <defs>
              <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
                <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#e5e7eb" strokeWidth="1"/>
              </pattern>
            </defs>
            <rect width="100%" height="100%" fill="url(#grid)" />

            {/* Render edges first (behind nodes) */}
            {edges.map(renderEdge)}

            {/* Render nodes */}
            {nodes.map(renderNode)}
          </svg>

          {/* Overlay info */}
          <div className="absolute top-4 left-4 bg-white/90 rounded-lg p-3 shadow-lg">
            <div className="text-sm space-y-1">
              <div>Nodes: {nodes.length}</div>
              <div>Completed: {executionState.completedNodes.length}</div>
              {executionState.startTime && (
                <div>Started: {new Date(executionState.startTime).toLocaleTimeString()}</div>
              )}
            </div>
          </div>

          {/* Legend */}
          <div className="absolute bottom-4 right-4 bg-white/90 rounded-lg p-3 shadow-lg">
            <div className="text-xs space-y-2">
              <div className="font-medium">Node Types</div>
              {Object.entries(nodeColors).map(([type, color]) => (
                <div key={type} className="flex items-center space-x-2">
                  <div className={cn("w-3 h-3 rounded", color.replace('fill-', 'bg-').replace('stroke-', 'border-'))} />
                  <span className="capitalize">{type}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}