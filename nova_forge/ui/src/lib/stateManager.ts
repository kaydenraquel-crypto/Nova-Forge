import { GraphNode, GraphEdge, ExecutionState } from '@/components/LangGraph/ExecutionFlow'
import { GraphState, StateValue } from '@/components/LangGraph/StateVisualization'
import { Checkpoint } from '@/components/LangGraph/CheckpointTimeline'
import { FlowParser, ExecutionTrace, ExecutionStep } from './flowParser'

export interface StateManagerOptions {
  enableHistoryTracking: boolean
  maxHistorySize: number
  enableStateValidation: boolean
  autosaveInterval: number
}

export interface FlowSession {
  id: string
  graphId: string
  name: string
  startTime: string
  lastActivity: string
  currentState: ExecutionState
  stateHistory: GraphState[]
  checkpoints: Checkpoint[]
  breakpoints: string[]
  settings: {
    playbackSpeed: number
    autoSave: boolean
    debugMode: boolean
  }
}

export interface StateSnapshot {
  timestamp: string
  executionState: ExecutionState
  graphState?: GraphState
  checkpoint?: Checkpoint
}

/**
 * Manages the state of LangGraph execution visualization
 */
export class StateManager {
  private sessions = new Map<string, FlowSession>()
  private currentSession: string | null = null
  private options: StateManagerOptions
  private listeners = new Map<string, Set<(session: FlowSession) => void>>()
  private historyBuffer = new Map<string, StateSnapshot[]>()

  constructor(options: Partial<StateManagerOptions> = {}) {
    this.options = {
      enableHistoryTracking: true,
      maxHistorySize: 100,
      enableStateValidation: true,
      autosaveInterval: 30000, // 30 seconds
      ...options
    }

    // Setup autosave interval
    if (this.options.autosaveInterval > 0) {
      setInterval(() => this.autosave(), this.options.autosaveInterval)
    }
  }

  /**
   * Create a new flow session
   */
  createSession(
    graphId: string,
    name: string,
    initialNodes: GraphNode[],
    initialEdges: GraphEdge[]
  ): string {
    const sessionId = `session-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
    const now = new Date().toISOString()

    const session: FlowSession = {
      id: sessionId,
      graphId,
      name,
      startTime: now,
      lastActivity: now,
      currentState: {
        executionPhase: 'idle',
        completedNodes: [],
        activeEdges: []
      },
      stateHistory: [],
      checkpoints: [],
      breakpoints: [],
      settings: {
        playbackSpeed: 1,
        autoSave: true,
        debugMode: false
      }
    }

    this.sessions.set(sessionId, session)
    this.currentSession = sessionId
    this.historyBuffer.set(sessionId, [])

    this.notifyListeners(sessionId, session)
    return sessionId
  }

  /**
   * Get current session
   */
  getCurrentSession(): FlowSession | null {
    if (!this.currentSession) return null
    return this.sessions.get(this.currentSession) || null
  }

  /**
   * Switch to a different session
   */
  switchSession(sessionId: string): boolean {
    if (this.sessions.has(sessionId)) {
      this.currentSession = sessionId
      return true
    }
    return false
  }

  /**
   * Update execution state
   */
  updateExecutionState(
    sessionId: string,
    newState: Partial<ExecutionState>
  ): void {
    const session = this.sessions.get(sessionId)
    if (!session) return

    const oldState = session.currentState
    session.currentState = { ...oldState, ...newState }
    session.lastActivity = new Date().toISOString()

    // Track history if enabled
    if (this.options.enableHistoryTracking) {
      this.addToHistory(sessionId, {
        timestamp: session.lastActivity,
        executionState: session.currentState
      })
    }

    this.notifyListeners(sessionId, session)
  }

  /**
   * Add new checkpoint
   */
  addCheckpoint(sessionId: string, checkpoint: Checkpoint): void {
    const session = this.sessions.get(sessionId)
    if (!session) return

    session.checkpoints.push(checkpoint)
    session.lastActivity = new Date().toISOString()

    // Track in history
    if (this.options.enableHistoryTracking) {
      this.addToHistory(sessionId, {
        timestamp: checkpoint.timestamp,
        executionState: session.currentState,
        checkpoint
      })
    }

    this.notifyListeners(sessionId, session)
  }

  /**
   * Update graph state
   */
  updateGraphState(sessionId: string, newState: GraphState): void {
    const session = this.sessions.get(sessionId)
    if (!session) return

    // Replace or add to state history
    const existingIndex = session.stateHistory.findIndex(s => s.id === newState.id)
    if (existingIndex >= 0) {
      session.stateHistory[existingIndex] = newState
    } else {
      session.stateHistory.push(newState)
    }

    session.lastActivity = new Date().toISOString()

    // Track in history
    if (this.options.enableHistoryTracking) {
      this.addToHistory(sessionId, {
        timestamp: newState.timestamp,
        executionState: session.currentState,
        graphState: newState
      })
    }

    this.notifyListeners(sessionId, session)
  }

  /**
   * Update state value
   */
  updateStateValue(
    sessionId: string,
    stateId: string,
    key: string,
    value: any
  ): void {
    const session = this.sessions.get(sessionId)
    if (!session) return

    const stateIndex = session.stateHistory.findIndex(s => s.id === stateId)
    if (stateIndex < 0) return

    const state = session.stateHistory[stateIndex]
    const valueIndex = state.values.findIndex(v => v.key === key)

    if (valueIndex >= 0) {
      state.values[valueIndex] = {
        ...state.values[valueIndex],
        value,
        timestamp: new Date().toISOString(),
        isModified: true
      }
    } else {
      state.values.push({
        key,
        value,
        type: this.getValueType(value),
        timestamp: new Date().toISOString(),
        isModified: true
      })
    }

    session.lastActivity = new Date().toISOString()
    this.notifyListeners(sessionId, session)
  }

  /**
   * Toggle breakpoint
   */
  toggleBreakpoint(sessionId: string, nodeId: string): void {
    const session = this.sessions.get(sessionId)
    if (!session) return

    const index = session.breakpoints.indexOf(nodeId)
    if (index >= 0) {
      session.breakpoints.splice(index, 1)
    } else {
      session.breakpoints.push(nodeId)
    }

    session.lastActivity = new Date().toISOString()
    this.notifyListeners(sessionId, session)
  }

  /**
   * Update session settings
   */
  updateSettings(
    sessionId: string,
    settings: Partial<FlowSession['settings']>
  ): void {
    const session = this.sessions.get(sessionId)
    if (!session) return

    session.settings = { ...session.settings, ...settings }
    session.lastActivity = new Date().toISOString()

    this.notifyListeners(sessionId, session)
  }

  /**
   * Process execution trace and update session
   */
  processExecutionTrace(sessionId: string, trace: ExecutionTrace): void {
    const session = this.sessions.get(sessionId)
    if (!session) return

    const { executionState, checkpoints, stateHistory } =
      FlowParser.parseExecutionTrace(trace)

    session.currentState = executionState
    session.checkpoints = checkpoints
    session.stateHistory = stateHistory
    session.lastActivity = new Date().toISOString()

    this.notifyListeners(sessionId, session)
  }

  /**
   * Get session history
   */
  getSessionHistory(sessionId: string): StateSnapshot[] {
    return this.historyBuffer.get(sessionId) || []
  }

  /**
   * Replay session to a specific point
   */
  replayToSnapshot(sessionId: string, snapshotIndex: number): void {
    const history = this.historyBuffer.get(sessionId)
    if (!history || snapshotIndex >= history.length) return

    const snapshot = history[snapshotIndex]
    const session = this.sessions.get(sessionId)
    if (!session) return

    session.currentState = snapshot.executionState
    if (snapshot.graphState) {
      const stateIndex = session.stateHistory.findIndex(s => s.id === snapshot.graphState!.id)
      if (stateIndex >= 0) {
        session.stateHistory[stateIndex] = snapshot.graphState
      }
    }

    session.lastActivity = new Date().toISOString()
    this.notifyListeners(sessionId, session)
  }

  /**
   * Export session data
   */
  exportSession(sessionId: string, format: 'json' | 'csv'): string {
    const session = this.sessions.get(sessionId)
    if (!session) return ''

    if (format === 'json') {
      return JSON.stringify({
        session,
        history: this.historyBuffer.get(sessionId) || []
      }, null, 2)
    }

    // CSV format for checkpoints
    const headers = ['timestamp', 'nodeId', 'status', 'executionTime', 'stepNumber']
    const rows = session.checkpoints.map(cp => [
      cp.timestamp,
      cp.nodeId,
      cp.status,
      cp.executionTime,
      cp.stepNumber
    ])

    return [headers, ...rows].map(row => row.join(',')).join('\n')
  }

  /**
   * Import session data
   */
  importSession(data: string): string | null {
    try {
      const parsed = JSON.parse(data)
      const session: FlowSession = parsed.session
      const history: StateSnapshot[] = parsed.history || []

      // Generate new session ID to avoid conflicts
      const newSessionId = `session-${Date.now()}-imported`
      session.id = newSessionId

      this.sessions.set(newSessionId, session)
      this.historyBuffer.set(newSessionId, history)

      this.notifyListeners(newSessionId, session)
      return newSessionId
    } catch (error) {
      console.error('Failed to import session:', error)
      return null
    }
  }

  /**
   * Delete session
   */
  deleteSession(sessionId: string): void {
    this.sessions.delete(sessionId)
    this.historyBuffer.delete(sessionId)
    this.listeners.delete(sessionId)

    if (this.currentSession === sessionId) {
      this.currentSession = null
    }
  }

  /**
   * Subscribe to session changes
   */
  subscribe(
    sessionId: string,
    callback: (session: FlowSession) => void
  ): () => void {
    if (!this.listeners.has(sessionId)) {
      this.listeners.set(sessionId, new Set())
    }

    const sessionListeners = this.listeners.get(sessionId)!
    sessionListeners.add(callback)

    // Return unsubscribe function
    return () => {
      sessionListeners.delete(callback)
      if (sessionListeners.size === 0) {
        this.listeners.delete(sessionId)
      }
    }
  }

  /**
   * Get all sessions
   */
  getAllSessions(): FlowSession[] {
    return Array.from(this.sessions.values())
  }

  /**
   * Clear old sessions (keep only recent ones)
   */
  cleanupOldSessions(keepCount = 10): void {
    const sessions = this.getAllSessions()
      .sort((a, b) => new Date(b.lastActivity).getTime() - new Date(a.lastActivity).getTime())

    if (sessions.length > keepCount) {
      const toDelete = sessions.slice(keepCount)
      toDelete.forEach(session => this.deleteSession(session.id))
    }
  }

  /**
   * Private helper methods
   */
  private addToHistory(sessionId: string, snapshot: StateSnapshot): void {
    const history = this.historyBuffer.get(sessionId) || []
    history.push(snapshot)

    // Trim history if it exceeds max size
    if (history.length > this.options.maxHistorySize) {
      history.splice(0, history.length - this.options.maxHistorySize)
    }

    this.historyBuffer.set(sessionId, history)
  }

  private notifyListeners(sessionId: string, session: FlowSession): void {
    const sessionListeners = this.listeners.get(sessionId)
    if (sessionListeners) {
      sessionListeners.forEach(callback => {
        try {
          callback(session)
        } catch (error) {
          console.error('Error in session listener:', error)
        }
      })
    }
  }

  private getValueType(value: any): StateValue['type'] {
    if (value === null) return 'null'
    if (value === undefined) return 'undefined'
    if (Array.isArray(value)) return 'array'
    return typeof value as StateValue['type']
  }

  private autosave(): void {
    // Save current sessions to localStorage
    try {
      const sessionsData = {
        sessions: Array.from(this.sessions.entries()),
        currentSession: this.currentSession,
        timestamp: new Date().toISOString()
      }

      localStorage.setItem('langgraph-sessions', JSON.stringify(sessionsData))
    } catch (error) {
      console.warn('Failed to autosave sessions:', error)
    }
  }

  /**
   * Load sessions from localStorage
   */
  loadSavedSessions(): void {
    try {
      const saved = localStorage.getItem('langgraph-sessions')
      if (!saved) return

      const data = JSON.parse(saved)
      const sessions = new Map(data.sessions)

      // Restore sessions
      sessions.forEach((session, id) => {
        this.sessions.set(String(id), session as FlowSession)
        this.historyBuffer.set(String(id), []) // History not persisted in localStorage
      })

      if (data.currentSession && this.sessions.has(data.currentSession)) {
        this.currentSession = data.currentSession
      }
    } catch (error) {
      console.warn('Failed to load saved sessions:', error)
    }
  }
}

// Global state manager instance
export const stateManager = new StateManager()