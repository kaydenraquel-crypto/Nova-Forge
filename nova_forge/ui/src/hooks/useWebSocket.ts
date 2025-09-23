"use client"

import { useEffect, useRef, useState, useCallback } from 'react'

export interface WebSocketMessage {
  type: string
  data: any
  timestamp: string
}

export interface UseWebSocketOptions {
  onMessage?: (message: WebSocketMessage) => void
  onError?: (error: Event) => void
  onOpen?: (event: Event) => void
  onClose?: (event: CloseEvent) => void
  reconnectInterval?: number
  maxReconnectAttempts?: number
  protocols?: string | string[]
}

export interface UseWebSocketReturn {
  sendMessage: (message: any) => void
  lastMessage: WebSocketMessage | null
  readyState: number
  reconnect: () => void
  disconnect: () => void
}

const READY_STATE_CONNECTING = 0
const READY_STATE_OPEN = 1
const READY_STATE_CLOSING = 2
const READY_STATE_CLOSED = 3

export function useWebSocket(
  url: string | null,
  options: UseWebSocketOptions = {}
): UseWebSocketReturn {
  const {
    onMessage,
    onError,
    onOpen,
    onClose,
    reconnectInterval = 3000,
    maxReconnectAttempts = 5,
    protocols
  } = options

  const [lastMessage, setLastMessage] = useState<WebSocketMessage | null>(null)
  const [readyState, setReadyState] = useState<number>(READY_STATE_CLOSED)

  const websocket = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<NodeJS.Timeout | null>(null)
  const reconnectAttempts = useRef(0)
  const shouldReconnect = useRef(true)

  const connect = useCallback(() => {
    if (!url || websocket.current?.readyState === READY_STATE_OPEN) {
      return
    }

    try {
      websocket.current = new WebSocket(url, protocols)
      setReadyState(READY_STATE_CONNECTING)

      websocket.current.onopen = (event) => {
        setReadyState(READY_STATE_OPEN)
        reconnectAttempts.current = 0
        onOpen?.(event)
      }

      websocket.current.onclose = (event) => {
        setReadyState(READY_STATE_CLOSED)
        onClose?.(event)

        // Attempt to reconnect if it wasn't a manual disconnect
        if (shouldReconnect.current && reconnectAttempts.current < maxReconnectAttempts) {
          reconnectAttempts.current++
          reconnectTimer.current = setTimeout(() => {
            connect()
          }, reconnectInterval)
        }
      }

      websocket.current.onerror = (event) => {
        onError?.(event)
      }

      websocket.current.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data)
          setLastMessage(message)
          onMessage?.(message)
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error)
        }
      }
    } catch (error) {
      console.error('Failed to create WebSocket connection:', error)
      setReadyState(READY_STATE_CLOSED)
    }
  }, [url, protocols, onOpen, onClose, onError, onMessage, reconnectInterval, maxReconnectAttempts])

  const sendMessage = useCallback((message: any) => {
    if (websocket.current?.readyState === READY_STATE_OPEN) {
      websocket.current.send(JSON.stringify(message))
    } else {
      console.warn('WebSocket is not connected. Message not sent:', message)
    }
  }, [])

  const reconnect = useCallback(() => {
    shouldReconnect.current = true
    reconnectAttempts.current = 0
    connect()
  }, [connect])

  const disconnect = useCallback(() => {
    shouldReconnect.current = false
    if (reconnectTimer.current) {
      clearTimeout(reconnectTimer.current)
      reconnectTimer.current = null
    }
    if (websocket.current) {
      websocket.current.close()
      websocket.current = null
    }
    setReadyState(READY_STATE_CLOSED)
  }, [])

  useEffect(() => {
    if (url) {
      connect()
    }

    return () => {
      disconnect()
    }
  }, [url, connect, disconnect])

  return {
    sendMessage,
    lastMessage,
    readyState,
    reconnect,
    disconnect
  }
}