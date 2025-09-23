"use client"

import { useState, useMemo, useRef, useCallback } from 'react'
import { ZoomIn, ZoomOut, Move, RotateCcw, Download, AlertTriangle, Clock, CheckCircle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { Task } from './KanbanBoard'

export interface DependencyNode {
  id: string
  taskId: string
  title: string
  status: Task['status']
  priority: Task['priority']
  position: { x: number; y: number }
  dependencies: string[]
  dependents: string[]
  isBlocked: boolean
  isCriticalPath: boolean
}

export interface DependencyEdge {
  id: string
  source: string
  target: string
  type: 'blocks' | 'subtask' | 'related'
  isActive: boolean
  isCriticalPath: boolean
}

interface DependencyGraphProps {
  tasks: Task[]
  selectedTaskId?: string
  onTaskSelect?: (taskId: string) => void
  onDependencyAdd?: (sourceId: string, targetId: string) => void
  onDependencyRemove?: (sourceId: string, targetId: string) => void
  showCriticalPath?: boolean
  layout?: 'hierarchical' | 'circular' | 'force'
  className?: string
}

const statusColors = {
  backlog: '#6b7280',
  todo: '#3b82f6',
  in_progress: '#f59e0b',
  review: '#8b5cf6',
  done: '#10b981'
}

const priorityColors = {
  low: '#10b981',
  medium: '#f59e0b',
  high: '#f97316',
  urgent: '#ef4444'
}

export function DependencyGraph({
  tasks,
  selectedTaskId,
  onTaskSelect,
  onDependencyAdd,
  onDependencyRemove,
  showCriticalPath = false,
  layout = 'hierarchical',
  className
}: DependencyGraphProps) {
  const svgRef = useRef<SVGSVGElement>(null)
  const [transform, setTransform] = useState({ x: 0, y: 0, scale: 1 })
  const [isPanning, setIsPanning] = useState(false)
  const [panStart, setPanStart] = useState({ x: 0, y: 0 })
  const [hoveredNode, setHoveredNode] = useState<string | null>(null)

  // Convert tasks to dependency nodes and edges
  const { nodes, edges } = useMemo(() => {
    const nodes: DependencyNode[] = []
    const edges: DependencyEdge[] = []

    // Create nodes
    tasks.forEach((task, index) => {
      const dependents = tasks
        .filter(t => t.dependencies.includes(task.id))
        .map(t => t.id)

      const isBlocked = task.dependencies.some(depId =>
        tasks.find(t => t.id === depId)?.status !== 'done'
      )

      nodes.push({
        id: task.id,
        taskId: task.id,
        title: task.title,
        status: task.status,
        priority: task.priority,
        position: { x: 0, y: 0 }, // Will be calculated by layout
        dependencies: task.dependencies,
        dependents,
        isBlocked,
        isCriticalPath: false // Will be calculated
      })
    })

    // Create edges
    tasks.forEach(task => {
      task.dependencies.forEach(depId => {
        if (tasks.find(t => t.id === depId)) {
          edges.push({
            id: `${depId}-${task.id}`,
            source: depId,
            target: task.id,
            type: 'blocks',
            isActive: true,
            isCriticalPath: false
          })
        }
      })
    })

    // Apply layout
    const layoutResult = applyLayout(nodes, edges, layout)

    // Calculate critical path if requested
    if (showCriticalPath) {
      calculateCriticalPath(layoutResult.nodes, layoutResult.edges)
    }

    return layoutResult
  }, [tasks, layout, showCriticalPath])

  // Layout algorithms
  const applyLayout = (
    nodes: DependencyNode[],
    edges: DependencyEdge[],
    layoutType: string
  ) => {
    switch (layoutType) {
      case 'hierarchical':
        return applyHierarchicalLayout(nodes, edges)
      case 'circular':
        return applyCircularLayout(nodes, edges)
      case 'force':
        return applyForceLayout(nodes, edges)
      default:
        return { nodes, edges }
    }
  }

  const applyHierarchicalLayout = (
    nodes: DependencyNode[],
    edges: DependencyEdge[]
  ) => {
    // Build adjacency list and calculate levels
    const adjacencyList = new Map<string, string[]>()
    const inDegree = new Map<string, number>()

    nodes.forEach(node => {
      adjacencyList.set(node.id, [])
      inDegree.set(node.id, 0)
    })

    edges.forEach(edge => {
      const targets = adjacencyList.get(edge.source) || []
      targets.push(edge.target)
      adjacencyList.set(edge.source, targets)
      inDegree.set(edge.target, (inDegree.get(edge.target) || 0) + 1)
    })

    // Topological sort to determine levels
    const levels: string[][] = []
    const queue: string[] = []
    const nodeToLevel = new Map<string, number>()

    // Start with nodes that have no dependencies
    nodes.forEach(node => {
      if (inDegree.get(node.id) === 0) {
        queue.push(node.id)
        nodeToLevel.set(node.id, 0)
      }
    })

    while (queue.length > 0) {
      const levelQueue = [...queue]
      queue.length = 0

      if (levelQueue.length > 0) {
        levels.push(levelQueue)

        levelQueue.forEach(nodeId => {
          const targets = adjacencyList.get(nodeId) || []
          targets.forEach(targetId => {
            const newInDegree = (inDegree.get(targetId) || 0) - 1
            inDegree.set(targetId, newInDegree)

            if (newInDegree === 0) {
              queue.push(targetId)
              nodeToLevel.set(targetId, levels.length)
            }
          })
        })
      }
    }

    // Position nodes
    const positionedNodes = nodes.map(node => {
      const level = nodeToLevel.get(node.id) || 0
      const levelNodes = levels[level] || []
      const indexInLevel = levelNodes.indexOf(node.id)

      const spacing = { x: 200, y: 150 }
      const levelWidth = levelNodes.length * spacing.x
      const startX = (800 - levelWidth) / 2

      return {
        ...node,
        position: {
          x: startX + indexInLevel * spacing.x,
          y: level * spacing.y + 100
        }
      }
    })

    return { nodes: positionedNodes, edges }
  }

  const applyCircularLayout = (
    nodes: DependencyNode[],
    edges: DependencyEdge[]
  ) => {
    const centerX = 400
    const centerY = 300
    const radius = Math.min(200, 300 - 50)

    const positionedNodes = nodes.map((node, index) => {
      const angle = (2 * Math.PI * index) / nodes.length
      const x = centerX + radius * Math.cos(angle)
      const y = centerY + radius * Math.sin(angle)

      return {
        ...node,
        position: { x, y }
      }
    })

    return { nodes: positionedNodes, edges }
  }

  const applyForceLayout = (
    nodes: DependencyNode[],
    edges: DependencyEdge[]
  ) => {
    // Simple force-directed layout (simplified version)
    const positionedNodes = nodes.map((node, index) => ({
      ...node,
      position: {
        x: 100 + (index % 4) * 150,
        y: 100 + Math.floor(index / 4) * 120
      }
    }))

    return { nodes: positionedNodes, edges }
  }

  const calculateCriticalPath = (
    nodes: DependencyNode[],
    edges: DependencyEdge[]
  ) => {
    // Simplified critical path calculation
    // In a real implementation, this would use proper CPM algorithm
    const criticalNodes = new Set<string>()
    const criticalEdges = new Set<string>()

    // Find nodes with longest dependency chains
    nodes.forEach(node => {
      if (node.dependencies.length === 0 && node.dependents.length > 0) {
        const pathLength = calculatePathLength(node.id, nodes, edges)
        if (pathLength > 2) {
          criticalNodes.add(node.id)
        }
      }
    })

    // Mark critical path nodes and edges
    nodes.forEach(node => {
      node.isCriticalPath = criticalNodes.has(node.id)
    })

    edges.forEach(edge => {
      edge.isCriticalPath = criticalNodes.has(edge.source) && criticalNodes.has(edge.target)
    })
  }

  const calculatePathLength = (
    nodeId: string,
    nodes: DependencyNode[],
    edges: DependencyEdge[],
    visited = new Set<string>()
  ): number => {
    if (visited.has(nodeId)) return 0

    visited.add(nodeId)
    const node = nodes.find(n => n.id === nodeId)
    if (!node) return 0

    let maxLength = 0
    node.dependents.forEach(dependentId => {
      const length = calculatePathLength(dependentId, nodes, edges, visited)
      maxLength = Math.max(maxLength, length)
    })

    return maxLength + 1
  }

  // Event handlers
  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button === 0) {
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

  const zoomIn = () => setTransform(prev => ({ ...prev, scale: Math.min(3, prev.scale * 1.2) }))
  const zoomOut = () => setTransform(prev => ({ ...prev, scale: Math.max(0.1, prev.scale * 0.8) }))
  const resetZoom = () => setTransform({ x: 0, y: 0, scale: 1 })

  const handleNodeClick = (nodeId: string) => {
    onTaskSelect?.(nodeId)
  }

  const getNodeColor = (node: DependencyNode) => {
    if (node.isCriticalPath) return '#dc2626'
    if (node.isBlocked) return '#f97316'
    return statusColors[node.status]
  }

  const getEdgeColor = (edge: DependencyEdge) => {
    if (edge.isCriticalPath) return '#dc2626'
    return '#6b7280'
  }

  return (
    <Card className={cn("w-full h-full", className)}>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <span>Task Dependencies</span>
            {showCriticalPath && (
              <Badge variant="secondary" className="text-red-600">
                Critical Path
              </Badge>
            )}
          </CardTitle>

          <div className="flex items-center space-x-2">
            <Button size="sm" variant="outline" onClick={zoomIn}>
              <ZoomIn className="h-4 w-4" />
            </Button>
            <Button size="sm" variant="outline" onClick={zoomOut}>
              <ZoomOut className="h-4 w-4" />
            </Button>
            <Button size="sm" variant="outline" onClick={resetZoom}>
              <Move className="h-4 w-4" />
            </Button>
            <Button size="sm" variant="outline">
              <Download className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Legend */}
        <div className="flex items-center space-x-4 text-xs text-gray-600">
          <div className="flex items-center space-x-1">
            <div className="w-3 h-3 rounded bg-blue-500" />
            <span>In Progress</span>
          </div>
          <div className="flex items-center space-x-1">
            <div className="w-3 h-3 rounded bg-green-500" />
            <span>Completed</span>
          </div>
          <div className="flex items-center space-x-1">
            <div className="w-3 h-3 rounded bg-orange-500" />
            <span>Blocked</span>
          </div>
          {showCriticalPath && (
            <div className="flex items-center space-x-1">
              <div className="w-3 h-3 rounded bg-red-500" />
              <span>Critical Path</span>
            </div>
          )}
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
            viewBox="0 0 800 600"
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
              <pattern id="dependency-grid" width="20" height="20" patternUnits="userSpaceOnUse">
                <path d="M 20 0 L 0 0 0 20" fill="none" stroke="#e5e7eb" strokeWidth="1"/>
              </pattern>
              <marker
                id="arrowhead"
                markerWidth="10"
                markerHeight="7"
                refX="9"
                refY="3.5"
                orient="auto"
              >
                <polygon points="0 0, 10 3.5, 0 7" fill="#6b7280" />
              </marker>
            </defs>
            <rect width="100%" height="100%" fill="url(#dependency-grid)" />

            {/* Render edges */}
            {edges.map(edge => {
              const sourceNode = nodes.find(n => n.id === edge.source)
              const targetNode = nodes.find(n => n.id === edge.target)

              if (!sourceNode || !targetNode) return null

              return (
                <line
                  key={edge.id}
                  x1={sourceNode.position.x}
                  y1={sourceNode.position.y}
                  x2={targetNode.position.x}
                  y2={targetNode.position.y}
                  stroke={getEdgeColor(edge)}
                  strokeWidth={edge.isCriticalPath ? 3 : 2}
                  markerEnd="url(#arrowhead)"
                  className={cn(
                    "transition-all",
                    edge.isCriticalPath && "drop-shadow-sm"
                  )}
                />
              )
            })}

            {/* Render nodes */}
            {nodes.map(node => {
              const isSelected = selectedTaskId === node.id
              const isHovered = hoveredNode === node.id

              return (
                <g
                  key={node.id}
                  transform={`translate(${node.position.x}, ${node.position.y})`}
                  onClick={() => handleNodeClick(node.id)}
                  onMouseEnter={() => setHoveredNode(node.id)}
                  onMouseLeave={() => setHoveredNode(null)}
                  className="cursor-pointer"
                >
                  {/* Node background */}
                  <rect
                    x="-60"
                    y="-25"
                    width="120"
                    height="50"
                    rx="8"
                    fill={getNodeColor(node)}
                    stroke={isSelected ? '#3b82f6' : 'transparent'}
                    strokeWidth={isSelected ? 3 : 0}
                    className={cn(
                      "transition-all",
                      isHovered && "brightness-110 drop-shadow-md",
                      node.isCriticalPath && "drop-shadow-lg"
                    )}
                  />

                  {/* Node content */}
                  <text
                    y="-5"
                    textAnchor="middle"
                    className="text-xs fill-white font-medium"
                  >
                    {node.title.length > 12 ? `${node.title.slice(0, 12)}...` : node.title}
                  </text>

                  <text
                    y="10"
                    textAnchor="middle"
                    className="text-xs fill-white opacity-80"
                  >
                    {node.status.replace('_', ' ')}
                  </text>

                  {/* Status indicators */}
                  {node.isBlocked && (
                    <circle
                      cx="45"
                      cy="-20"
                      r="8"
                      fill="#f97316"
                      stroke="white"
                      strokeWidth="2"
                    >
                      <title>Blocked</title>
                    </circle>
                  )}

                  {node.status === 'done' && (
                    <circle
                      cx="45"
                      cy="20"
                      r="8"
                      fill="#10b981"
                      stroke="white"
                      strokeWidth="2"
                    >
                      <title>Completed</title>
                    </circle>
                  )}

                  {/* Priority indicator */}
                  <rect
                    x="-65"
                    y="-25"
                    width="5"
                    height="50"
                    fill={priorityColors[node.priority]}
                    rx="2"
                  />
                </g>
              )
            })}
          </svg>

          {/* Info overlay */}
          <div className="absolute top-4 left-4 bg-white/90 rounded-lg p-3 shadow-lg">
            <div className="text-sm space-y-1">
              <div>Nodes: {nodes.length}</div>
              <div>Dependencies: {edges.length}</div>
              <div>Blocked: {nodes.filter(n => n.isBlocked).length}</div>
              {showCriticalPath && (
                <div className="text-red-600 font-medium">
                  Critical: {nodes.filter(n => n.isCriticalPath).length}
                </div>
              )}
            </div>
          </div>

          {/* Selected node info */}
          {selectedTaskId && (
            <div className="absolute bottom-4 right-4 bg-white/90 rounded-lg p-3 shadow-lg">
              {(() => {
                const selectedNode = nodes.find(n => n.id === selectedTaskId)
                if (!selectedNode) return null

                return (
                  <div className="text-sm space-y-1">
                    <div className="font-medium">{selectedNode.title}</div>
                    <div className="text-gray-600">Status: {selectedNode.status}</div>
                    <div className="text-gray-600">Dependencies: {selectedNode.dependencies.length}</div>
                    <div className="text-gray-600">Dependents: {selectedNode.dependents.length}</div>
                    {selectedNode.isBlocked && (
                      <div className="text-orange-600 text-xs">⚠ Blocked</div>
                    )}
                    {selectedNode.isCriticalPath && (
                      <div className="text-red-600 text-xs">🔥 Critical Path</div>
                    )}
                  </div>
                )
              })()}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  )
}