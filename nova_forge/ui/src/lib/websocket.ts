"use client"

import { useRef, useEffect, useCallback, useState } from 'react'

export interface WebSocketMessage {
  type: string
  payload: any
  timestamp: number
  id?: string
}

export interface WebSocketConfig {
  url: string
  protocols?: string[]
  reconnectInterval?: number
  maxReconnectAttempts?: number
  heartbeatInterval?: number
  onOpen?: (event: Event) => void
  onClose?: (event: CloseEvent) => void
  onError?: (event: Event) => void
  onMessage?: (message: WebSocketMessage) => void
}

export interface WebSocketState {
  isConnected: boolean
  isConnecting: boolean
  error: string | null
  lastMessage: WebSocketMessage | null
  reconnectAttempt: number
}

export class NovaWebSocket {
  private ws: WebSocket | null = null
  private config: WebSocketConfig
  private reconnectTimeoutId: NodeJS.Timeout | null = null
  private heartbeatIntervalId: NodeJS.Timeout | null = null
  private messageQueue: WebSocketMessage[] = []
  private listeners: Map<string, Set<(message: WebSocketMessage) => void>> = new Map()
  private stateListeners: Set<(state: WebSocketState) => void> = new Set()

  private state: WebSocketState = {
    isConnected: false,
    isConnecting: false,
    error: null,
    lastMessage: null,
    reconnectAttempt: 0
  }

  constructor(config: WebSocketConfig) {
    this.config = {
      reconnectInterval: 3000,
      maxReconnectAttempts: 5,
      heartbeatInterval: 30000,
      ...config
    }
  }

  connect(): void {
    if (this.ws?.readyState === WebSocket.OPEN || this.state.isConnecting) {
      return
    }

    this.updateState({ isConnecting: true, error: null })

    try {
      this.ws = new WebSocket(this.config.url, this.config.protocols)
      this.setupEventListeners()
    } catch (error) {
      this.updateState({
        isConnecting: false,
        error: `Failed to create WebSocket: ${error}`
      })
    }
  }

  disconnect(): void {
    this.clearTimeouts()

    if (this.ws) {
      this.ws.close(1000, 'Normal closure')
      this.ws = null
    }

    this.updateState({
      isConnected: false,
      isConnecting: false,
      reconnectAttempt: 0
    })
  }

  send(message: Omit<WebSocketMessage, 'timestamp' | 'id'>): boolean {
    const fullMessage: WebSocketMessage = {
      ...message,
      timestamp: Date.now(),
      id: this.generateMessageId()
    }

    if (this.state.isConnected && this.ws?.readyState === WebSocket.OPEN) {
      try {
        this.ws.send(JSON.stringify(fullMessage))
        return true
      } catch (error) {
        console.error('Failed to send WebSocket message:', error)
        return false
      }
    } else {
      // Queue message for when connection is restored
      this.messageQueue.push(fullMessage)
      return false
    }
  }

  subscribe(messageType: string, callback: (message: WebSocketMessage) => void): () => void {
    if (!this.listeners.has(messageType)) {
      this.listeners.set(messageType, new Set())
    }
    this.listeners.get(messageType)!.add(callback)

    // Return unsubscribe function
    return () => {
      const typeListeners = this.listeners.get(messageType)
      if (typeListeners) {
        typeListeners.delete(callback)
        if (typeListeners.size === 0) {
          this.listeners.delete(messageType)
        }
      }
    }
  }

  onStateChange(callback: (state: WebSocketState) => void): () => void {
    this.stateListeners.add(callback)

    // Call immediately with current state
    callback(this.state)

    // Return unsubscribe function
    return () => {
      this.stateListeners.delete(callback)
    }
  }

  getState(): WebSocketState {
    return { ...this.state }
  }

  private setupEventListeners(): void {
    if (!this.ws) return

    this.ws.onopen = (event) => {
      this.updateState({
        isConnected: true,
        isConnecting: false,
        error: null,
        reconnectAttempt: 0
      })

      this.config.onOpen?.(event)
      this.startHeartbeat()
      this.processMessageQueue()
    }

    this.ws.onclose = (event) => {
      this.updateState({
        isConnected: false,
        isConnecting: false
      })

      this.clearTimeouts()
      this.config.onClose?.(event)

      // Attempt reconnection unless it was a normal closure
      if (event.code !== 1000 && this.shouldReconnect()) {
        this.scheduleReconnect()
      }
    }

    this.ws.onerror = (event) => {
      this.updateState({
        error: 'WebSocket connection error',
        isConnecting: false
      })

      this.config.onError?.(event)
    }

    this.ws.onmessage = (event) => {
      try {
        const message: WebSocketMessage = JSON.parse(event.data)
        message.timestamp = message.timestamp || Date.now()

        this.updateState({ lastMessage: message })
        this.config.onMessage?.(message)

        // Notify type-specific listeners
        const typeListeners = this.listeners.get(message.type)
        if (typeListeners) {
          typeListeners.forEach(callback => callback(message))
        }
      } catch (error) {
        console.error('Failed to parse WebSocket message:', error)
      }
    }
  }

  private updateState(update: Partial<WebSocketState>): void {
    this.state = { ...this.state, ...update }
    this.stateListeners.forEach(listener => listener(this.state))
  }

  private shouldReconnect(): boolean {
    return this.state.reconnectAttempt < (this.config.maxReconnectAttempts || 5)
  }

  private scheduleReconnect(): void {
    this.reconnectTimeoutId = setTimeout(() => {
      this.updateState({ reconnectAttempt: this.state.reconnectAttempt + 1 })
      this.connect()
    }, this.config.reconnectInterval)
  }

  private startHeartbeat(): void {
    if (!this.config.heartbeatInterval) return

    this.heartbeatIntervalId = setInterval(() => {
      this.send({ type: 'ping', payload: {} })
    }, this.config.heartbeatInterval)
  }

  private clearTimeouts(): void {
    if (this.reconnectTimeoutId) {
      clearTimeout(this.reconnectTimeoutId)
      this.reconnectTimeoutId = null
    }

    if (this.heartbeatIntervalId) {
      clearInterval(this.heartbeatIntervalId)
      this.heartbeatIntervalId = null
    }
  }

  private processMessageQueue(): void {
    while (this.messageQueue.length > 0) {
      const message = this.messageQueue.shift()!
      if (this.ws?.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify(message))
      }
    }
  }

  private generateMessageId(): string {
    return `msg_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  }
}

// Create singleton instances for common connection types
export const createAgentWebSocket = () => new NovaWebSocket({
  url: process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8001/ws/agents',
  protocols: ['nova-forge'],
  reconnectInterval: 3000,
  maxReconnectAttempts: 10,
  heartbeatInterval: 30000
})

export const createSystemWebSocket = () => new NovaWebSocket({
  url: process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8001/ws/system',
  protocols: ['nova-forge'],
  reconnectInterval: 5000,
  maxReconnectAttempts: 5,
  heartbeatInterval: 60000
})

export const createTaskWebSocket = () => new NovaWebSocket({
  url: process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8001/ws/tasks',
  protocols: ['nova-forge'],
  reconnectInterval: 2000,
  maxReconnectAttempts: 15,
  heartbeatInterval: 20000
})