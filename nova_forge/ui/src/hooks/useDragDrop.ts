"use client"

import { useState, useCallback, useRef, useEffect } from 'react'

export interface DragState {
  isDragging: boolean
  draggedItem: any | null
  draggedType: string | null
  dropTarget: string | null
  dragOffset: { x: number; y: number }
}

export interface DragDropHandlers {
  onDragStart: (item: any, type: string, event: React.DragEvent) => void
  onDragEnd: (event: React.DragEvent) => void
  onDragOver: (event: React.DragEvent) => void
  onDrop: (targetId: string, event: React.DragEvent) => void
  onDragEnter: (targetId: string, event: React.DragEvent) => void
  onDragLeave: (event: React.DragEvent) => void
}

export interface UseDragDropOptions {
  onItemMove?: (item: any, targetId: string, position?: number) => void
  onItemReorder?: (item: any, newIndex: number, targetId: string) => void
  acceptTypes?: string[]
  enableReordering?: boolean
  dragPreview?: (item: any) => string
}

export interface UseDragDropReturn {
  dragState: DragState
  dragHandlers: DragDropHandlers
  isDragTarget: (targetId: string) => boolean
  canDrop: (targetId: string, item?: any) => boolean
  resetDrag: () => void
}

export function useDragDrop(options: UseDragDropOptions = {}): UseDragDropReturn {
  const {
    onItemMove,
    onItemReorder,
    acceptTypes = [],
    enableReordering = true,
    dragPreview
  } = options

  const [dragState, setDragState] = useState<DragState>({
    isDragging: false,
    draggedItem: null,
    draggedType: null,
    dropTarget: null,
    dragOffset: { x: 0, y: 0 }
  })

  const dragCounter = useRef(0)
  const dragImage = useRef<HTMLElement | null>(null)

  // Create drag preview element
  const createDragPreview = useCallback((item: any) => {
    if (dragPreview) {
      const preview = document.createElement('div')
      preview.innerHTML = dragPreview(item)
      preview.style.position = 'absolute'
      preview.style.top = '-1000px'
      preview.style.left = '-1000px'
      preview.style.padding = '8px 12px'
      preview.style.backgroundColor = 'white'
      preview.style.border = '1px solid #d1d5db'
      preview.style.borderRadius = '6px'
      preview.style.boxShadow = '0 4px 6px -1px rgba(0, 0, 0, 0.1)'
      preview.style.fontSize = '14px'
      preview.style.fontFamily = 'system-ui, sans-serif'
      preview.style.pointerEvents = 'none'
      preview.style.zIndex = '9999'

      document.body.appendChild(preview)
      return preview
    }
    return null
  }, [dragPreview])

  // Clean up drag preview
  const cleanupDragPreview = useCallback(() => {
    if (dragImage.current) {
      document.body.removeChild(dragImage.current)
      dragImage.current = null
    }
  }, [])

  const onDragStart = useCallback((item: any, type: string, event: React.DragEvent) => {
    const rect = event.currentTarget.getBoundingClientRect()
    const offset = {
      x: event.clientX - rect.left,
      y: event.clientY - rect.top
    }

    // Set drag data
    event.dataTransfer.setData('text/plain', JSON.stringify({ item, type }))
    event.dataTransfer.effectAllowed = 'move'

    // Create custom drag preview if provided
    const preview = createDragPreview(item)
    if (preview) {
      dragImage.current = preview
      event.dataTransfer.setDragImage(preview, 0, 0)
    }

    // Update drag state
    setDragState({
      isDragging: true,
      draggedItem: item,
      draggedType: type,
      dropTarget: null,
      dragOffset: offset
    })

    dragCounter.current = 0
  }, [createDragPreview])

  const onDragEnd = useCallback((event: React.DragEvent) => {
    // Clean up drag preview
    cleanupDragPreview()

    // Reset drag state
    setDragState({
      isDragging: false,
      draggedItem: null,
      draggedType: null,
      dropTarget: null,
      dragOffset: { x: 0, y: 0 }
    })

    dragCounter.current = 0
  }, [cleanupDragPreview])

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
  }, [])

  const onDragEnter = useCallback((targetId: string, event: React.DragEvent) => {
    event.preventDefault()
    dragCounter.current++

    // Only update drop target if this is a valid target
    try {
      const dragData = JSON.parse(event.dataTransfer.getData('text/plain'))
      const canAccept = acceptTypes.length === 0 || acceptTypes.includes(dragData.type)

      if (canAccept) {
        setDragState(prev => ({
          ...prev,
          dropTarget: targetId
        }))
      }
    } catch (error) {
      // Invalid drag data
    }
  }, [acceptTypes])

  const onDragLeave = useCallback((event: React.DragEvent) => {
    event.preventDefault()
    dragCounter.current--

    // Only clear drop target if we've left all nested elements
    if (dragCounter.current === 0) {
      setDragState(prev => ({
        ...prev,
        dropTarget: null
      }))
    }
  }, [])

  const onDrop = useCallback((targetId: string, event: React.DragEvent) => {
    event.preventDefault()

    try {
      const dragData = JSON.parse(event.dataTransfer.getData('text/plain'))
      const { item, type } = dragData

      // Check if drop is allowed
      const canAccept = acceptTypes.length === 0 || acceptTypes.includes(type)
      if (!canAccept) return

      // Calculate drop position for reordering
      let position: number | undefined

      if (enableReordering) {
        const dropZone = event.currentTarget as HTMLElement
        const rect = dropZone.getBoundingClientRect()
        const children = Array.from(dropZone.children)

        // Determine position based on mouse position
        const mouseY = event.clientY
        let insertIndex = children.length

        for (let i = 0; i < children.length; i++) {
          const childRect = children[i].getBoundingClientRect()
          const childCenter = childRect.top + childRect.height / 2

          if (mouseY < childCenter) {
            insertIndex = i
            break
          }
        }

        position = insertIndex
      }

      // Handle reordering within the same container
      if (enableReordering && onItemReorder && position !== undefined) {
        onItemReorder(item, position, targetId)
      } else if (onItemMove) {
        // Handle moving between containers
        onItemMove(item, targetId, position)
      }

    } catch (error) {
      console.warn('Failed to parse drag data:', error)
    } finally {
      // Reset drag counter and drop target
      dragCounter.current = 0
      setDragState(prev => ({
        ...prev,
        dropTarget: null
      }))
    }
  }, [acceptTypes, enableReordering, onItemMove, onItemReorder])

  const isDragTarget = useCallback((targetId: string) => {
    return dragState.dropTarget === targetId
  }, [dragState.dropTarget])

  const canDrop = useCallback((targetId: string, item?: any) => {
    if (!dragState.isDragging) return false

    const draggedType = dragState.draggedType
    if (!draggedType) return false

    return acceptTypes.length === 0 || acceptTypes.includes(draggedType)
  }, [dragState.isDragging, dragState.draggedType, acceptTypes])

  const resetDrag = useCallback(() => {
    cleanupDragPreview()
    setDragState({
      isDragging: false,
      draggedItem: null,
      draggedType: null,
      dropTarget: null,
      dragOffset: { x: 0, y: 0 }
    })
    dragCounter.current = 0
  }, [cleanupDragPreview])

  // Clean up on unmount
  useEffect(() => {
    return () => {
      cleanupDragPreview()
    }
  }, [cleanupDragPreview])

  return {
    dragState,
    dragHandlers: {
      onDragStart,
      onDragEnd,
      onDragOver,
      onDrop,
      onDragEnter,
      onDragLeave
    },
    isDragTarget,
    canDrop,
    resetDrag
  }
}

// Utility hook for making elements draggable
export function useDraggable(item: any, type: string, options: { disabled?: boolean } = {}) {
  const { disabled = false } = options

  return {
    draggable: !disabled,
    onDragStart: (event: React.DragEvent) => {
      if (disabled) {
        event.preventDefault()
        return
      }

      event.dataTransfer.setData('text/plain', JSON.stringify({ item, type }))
      event.dataTransfer.effectAllowed = 'move'
    }
  }
}

// Utility hook for making elements drop targets
export function useDropTarget(targetId: string, acceptTypes: string[] = [], options: {
  onDrop?: (item: any, type: string) => void
  disabled?: boolean
} = {}) {
  const { onDrop, disabled = false } = options
  const [isOver, setIsOver] = useState(false)

  const dragCounter = useRef(0)

  const handleDragOver = useCallback((event: React.DragEvent) => {
    if (disabled) return

    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
  }, [disabled])

  const handleDragEnter = useCallback((event: React.DragEvent) => {
    if (disabled) return

    event.preventDefault()
    dragCounter.current++

    try {
      const dragData = JSON.parse(event.dataTransfer.getData('text/plain'))
      const canAccept = acceptTypes.length === 0 || acceptTypes.includes(dragData.type)

      if (canAccept) {
        setIsOver(true)
      }
    } catch (error) {
      // Invalid drag data
    }
  }, [disabled, acceptTypes])

  const handleDragLeave = useCallback((event: React.DragEvent) => {
    if (disabled) return

    event.preventDefault()
    dragCounter.current--

    if (dragCounter.current === 0) {
      setIsOver(false)
    }
  }, [disabled])

  const handleDrop = useCallback((event: React.DragEvent) => {
    if (disabled) return

    event.preventDefault()
    setIsOver(false)
    dragCounter.current = 0

    try {
      const dragData = JSON.parse(event.dataTransfer.getData('text/plain'))
      const { item, type } = dragData

      const canAccept = acceptTypes.length === 0 || acceptTypes.includes(type)
      if (canAccept && onDrop) {
        onDrop(item, type)
      }
    } catch (error) {
      console.warn('Failed to parse drag data:', error)
    }
  }, [disabled, acceptTypes, onDrop])

  return {
    isOver: isOver && !disabled,
    dropTargetProps: {
      onDragOver: handleDragOver,
      onDragEnter: handleDragEnter,
      onDragLeave: handleDragLeave,
      onDrop: handleDrop
    }
  }
}