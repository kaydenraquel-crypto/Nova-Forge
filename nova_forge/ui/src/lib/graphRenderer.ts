import { GraphNode, GraphEdge } from '@/components/LangGraph/ExecutionFlow'

export interface LayoutOptions {
  algorithm: 'hierarchical' | 'force' | 'circular' | 'grid'
  direction: 'TB' | 'BT' | 'LR' | 'RL' // Top-Bottom, Bottom-Top, Left-Right, Right-Left
  spacing: {
    node: number
    level: number
  }
  dimensions: {
    width: number
    height: number
  }
}

export interface ForceLayoutOptions {
  iterations: number
  attraction: number
  repulsion: number
  damping: number
}

export interface LayoutResult {
  nodes: GraphNode[]
  edges: GraphEdge[]
  bounds: {
    minX: number
    maxX: number
    minY: number
    maxY: number
  }
}

// Utility functions for graph layout algorithms
export class GraphRenderer {
  private static readonly DEFAULT_NODE_SIZE = 80
  private static readonly DEFAULT_SPACING = 100

  /**
   * Apply hierarchical layout (for workflow/dependency graphs)
   */
  static hierarchicalLayout(
    nodes: GraphNode[],
    edges: GraphEdge[],
    options: LayoutOptions
  ): LayoutResult {
    const { direction, spacing, dimensions } = options
    const isVertical = direction === 'TB' || direction === 'BT'

    // Build adjacency list
    const adjacencyList = new Map<string, string[]>()
    const inDegree = new Map<string, number>()

    nodes.forEach(node => {
      adjacencyList.set(node.id, [])
      inDegree.set(node.id, 0)
    })

    edges.forEach(edge => {
      const sourceTargets = adjacencyList.get(edge.source) || []
      sourceTargets.push(edge.target)
      adjacencyList.set(edge.source, sourceTargets)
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

    // Handle any remaining nodes (circular dependencies)
    nodes.forEach(node => {
      if (!nodeToLevel.has(node.id)) {
        nodeToLevel.set(node.id, levels.length)
        if (!levels[levels.length]) {
          levels.push([])
        }
        levels[levels.length - 1].push(node.id)
      }
    })

    // Position nodes
    const positionedNodes = nodes.map(node => {
      const level = nodeToLevel.get(node.id) || 0
      const levelNodes = levels[level] || []
      const indexInLevel = levelNodes.indexOf(node.id)

      let x: number, y: number

      if (isVertical) {
        const levelWidth = levelNodes.length * spacing.node
        const startX = (dimensions.width - levelWidth) / 2
        x = startX + indexInLevel * spacing.node
        y = direction === 'TB'
          ? level * spacing.level
          : dimensions.height - level * spacing.level
      } else {
        const levelHeight = levelNodes.length * spacing.node
        const startY = (dimensions.height - levelHeight) / 2
        y = startY + indexInLevel * spacing.node
        x = direction === 'LR'
          ? level * spacing.level
          : dimensions.width - level * spacing.level
      }

      return {
        ...node,
        position: { x, y }
      }
    })

    return this.calculateBounds(positionedNodes, edges)
  }

  /**
   * Apply force-directed layout (for complex networks)
   */
  static forceLayout(
    nodes: GraphNode[],
    edges: GraphEdge[],
    options: LayoutOptions,
    forceOptions: ForceLayoutOptions = {
      iterations: 100,
      attraction: 0.01,
      repulsion: 1000,
      damping: 0.9
    }
  ): LayoutResult {
    const { dimensions } = options
    const { iterations, attraction, repulsion, damping } = forceOptions

    // Initialize random positions if not set
    const positionedNodes = nodes.map(node => ({
      ...node,
      position: node.position.x === 0 && node.position.y === 0
        ? {
            x: Math.random() * dimensions.width,
            y: Math.random() * dimensions.height
          }
        : node.position,
      velocity: { x: 0, y: 0 }
    }))

    // Build adjacency map for connected nodes
    const connections = new Map<string, string[]>()
    nodes.forEach(node => connections.set(node.id, []))

    edges.forEach(edge => {
      const sourceConnections = connections.get(edge.source) || []
      sourceConnections.push(edge.target)
      connections.set(edge.source, sourceConnections)

      const targetConnections = connections.get(edge.target) || []
      targetConnections.push(edge.source)
      connections.set(edge.target, targetConnections)
    })

    // Force simulation
    for (let iter = 0; iter < iterations; iter++) {
      const forces = new Map<string, { x: number; y: number }>()

      // Initialize forces
      positionedNodes.forEach(node => {
        forces.set(node.id, { x: 0, y: 0 })
      })

      // Repulsive forces (all pairs)
      for (let i = 0; i < positionedNodes.length; i++) {
        for (let j = i + 1; j < positionedNodes.length; j++) {
          const nodeA = positionedNodes[i]
          const nodeB = positionedNodes[j]

          const dx = nodeB.position.x - nodeA.position.x
          const dy = nodeB.position.y - nodeA.position.y
          const distance = Math.sqrt(dx * dx + dy * dy) || 1

          const force = repulsion / (distance * distance)
          const fx = (dx / distance) * force
          const fy = (dy / distance) * force

          const forceA = forces.get(nodeA.id)!
          const forceB = forces.get(nodeB.id)!

          forceA.x -= fx
          forceA.y -= fy
          forceB.x += fx
          forceB.y += fy
        }
      }

      // Attractive forces (connected nodes)
      edges.forEach(edge => {
        const sourceNode = positionedNodes.find(n => n.id === edge.source)
        const targetNode = positionedNodes.find(n => n.id === edge.target)

        if (sourceNode && targetNode) {
          const dx = targetNode.position.x - sourceNode.position.x
          const dy = targetNode.position.y - sourceNode.position.y
          const distance = Math.sqrt(dx * dx + dy * dy) || 1

          const force = distance * distance * attraction
          const fx = (dx / distance) * force
          const fy = (dy / distance) * force

          const sourceForce = forces.get(sourceNode.id)!
          const targetForce = forces.get(targetNode.id)!

          sourceForce.x += fx
          sourceForce.y += fy
          targetForce.x -= fx
          targetForce.y -= fy
        }
      })

      // Apply forces and update positions
      positionedNodes.forEach(node => {
        const force = forces.get(node.id)!
        const nodeWithVelocity = node as any

        nodeWithVelocity.velocity.x = (nodeWithVelocity.velocity.x + force.x) * damping
        nodeWithVelocity.velocity.y = (nodeWithVelocity.velocity.y + force.y) * damping

        node.position.x += nodeWithVelocity.velocity.x
        node.position.y += nodeWithVelocity.velocity.y

        // Boundary constraints
        node.position.x = Math.max(50, Math.min(dimensions.width - 50, node.position.x))
        node.position.y = Math.max(50, Math.min(dimensions.height - 50, node.position.y))
      })
    }

    return this.calculateBounds(positionedNodes, edges)
  }

  /**
   * Apply circular layout (for small graphs)
   */
  static circularLayout(
    nodes: GraphNode[],
    edges: GraphEdge[],
    options: LayoutOptions
  ): LayoutResult {
    const { dimensions } = options
    const centerX = dimensions.width / 2
    const centerY = dimensions.height / 2
    const radius = Math.min(dimensions.width, dimensions.height) / 3

    const positionedNodes = nodes.map((node, index) => {
      const angle = (2 * Math.PI * index) / nodes.length
      const x = centerX + radius * Math.cos(angle)
      const y = centerY + radius * Math.sin(angle)

      return {
        ...node,
        position: { x, y }
      }
    })

    return this.calculateBounds(positionedNodes, edges)
  }

  /**
   * Apply grid layout (for simple visualization)
   */
  static gridLayout(
    nodes: GraphNode[],
    edges: GraphEdge[],
    options: LayoutOptions
  ): LayoutResult {
    const { spacing, dimensions } = options
    const cols = Math.ceil(Math.sqrt(nodes.length))
    const rows = Math.ceil(nodes.length / cols)

    const cellWidth = dimensions.width / cols
    const cellHeight = dimensions.height / rows

    const positionedNodes = nodes.map((node, index) => {
      const row = Math.floor(index / cols)
      const col = index % cols

      const x = col * cellWidth + cellWidth / 2
      const y = row * cellHeight + cellHeight / 2

      return {
        ...node,
        position: { x, y }
      }
    })

    return this.calculateBounds(positionedNodes, edges)
  }

  /**
   * Main layout function that delegates to specific algorithms
   */
  static layoutGraph(
    nodes: GraphNode[],
    edges: GraphEdge[],
    options: LayoutOptions
  ): LayoutResult {
    switch (options.algorithm) {
      case 'hierarchical':
        return this.hierarchicalLayout(nodes, edges, options)
      case 'force':
        return this.forceLayout(nodes, edges, options)
      case 'circular':
        return this.circularLayout(nodes, edges, options)
      case 'grid':
        return this.gridLayout(nodes, edges, options)
      default:
        return this.hierarchicalLayout(nodes, edges, options)
    }
  }

  /**
   * Calculate bounding box for the graph
   */
  private static calculateBounds(
    nodes: GraphNode[],
    edges: GraphEdge[]
  ): LayoutResult {
    if (nodes.length === 0) {
      return {
        nodes,
        edges,
        bounds: { minX: 0, maxX: 800, minY: 0, maxY: 600 }
      }
    }

    const positions = nodes.map(n => n.position)
    const minX = Math.min(...positions.map(p => p.x)) - this.DEFAULT_NODE_SIZE
    const maxX = Math.max(...positions.map(p => p.x)) + this.DEFAULT_NODE_SIZE
    const minY = Math.min(...positions.map(p => p.y)) - this.DEFAULT_NODE_SIZE
    const maxY = Math.max(...positions.map(p => p.y)) + this.DEFAULT_NODE_SIZE

    return {
      nodes,
      edges,
      bounds: { minX, maxX, minY, maxY }
    }
  }

  /**
   * Optimize edge routing to avoid node overlaps
   */
  static optimizeEdgeRouting(
    result: LayoutResult,
    nodeSize = this.DEFAULT_NODE_SIZE
  ): LayoutResult {
    // Simple edge routing - can be enhanced with more sophisticated algorithms
    const optimizedEdges = result.edges.map(edge => {
      const sourceNode = result.nodes.find(n => n.id === edge.source)
      const targetNode = result.nodes.find(n => n.id === edge.target)

      if (!sourceNode || !targetNode) return edge

      // Add control points for curved edges if nodes are close
      const dx = targetNode.position.x - sourceNode.position.x
      const dy = targetNode.position.y - sourceNode.position.y
      const distance = Math.sqrt(dx * dx + dy * dy)

      if (distance < nodeSize * 3) {
        // Add curve for close nodes
        return {
          ...edge,
          controlPoints: [
            {
              x: sourceNode.position.x + dx * 0.5 + dy * 0.3,
              y: sourceNode.position.y + dy * 0.5 - dx * 0.3
            }
          ]
        }
      }

      return edge
    })

    return {
      ...result,
      edges: optimizedEdges
    }
  }

  /**
   * Auto-layout with smart algorithm selection
   */
  static autoLayout(
    nodes: GraphNode[],
    edges: GraphEdge[],
    dimensions: { width: number; height: number }
  ): LayoutResult {
    const nodeCount = nodes.length
    const edgeCount = edges.length
    const connectivity = edgeCount / (nodeCount * (nodeCount - 1) / 2)

    let algorithm: LayoutOptions['algorithm']

    if (nodeCount <= 10) {
      algorithm = 'circular'
    } else if (connectivity < 0.3) {
      algorithm = 'hierarchical'
    } else if (nodeCount <= 50) {
      algorithm = 'force'
    } else {
      algorithm = 'grid'
    }

    const options: LayoutOptions = {
      algorithm,
      direction: 'TB',
      spacing: {
        node: Math.max(100, dimensions.width / Math.max(10, Math.sqrt(nodeCount))),
        level: Math.max(150, dimensions.height / Math.max(5, Math.ceil(nodeCount / 5)))
      },
      dimensions
    }

    const result = this.layoutGraph(nodes, edges, options)
    return this.optimizeEdgeRouting(result)
  }
}