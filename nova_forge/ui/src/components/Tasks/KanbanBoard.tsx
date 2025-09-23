"use client"

import { useState, useCallback, useRef } from 'react'
import { Plus, Filter, Search, MoreVertical, Calendar, User, Flag } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

export interface Task {
  id: string
  title: string
  description: string
  status: 'backlog' | 'todo' | 'in_progress' | 'review' | 'done'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  assignee?: string
  reporter?: string
  labels: string[]
  dueDate?: string
  createdAt: string
  updatedAt: string
  estimatedHours?: number
  actualHours?: number
  dependencies: string[]
  attachments: number
  comments: number
  subtasks?: {
    total: number
    completed: number
  }
  metadata?: Record<string, any>
}

export interface Column {
  id: string
  title: string
  status: Task['status']
  limit?: number
  color: string
}

interface KanbanBoardProps {
  tasks: Task[]
  columns: Column[]
  onTaskMove?: (taskId: string, newStatus: Task['status'], newIndex: number) => void
  onTaskClick?: (task: Task) => void
  onTaskCreate?: (status: Task['status']) => void
  onTaskEdit?: (task: Task) => void
  onTaskDelete?: (taskId: string) => void
  onColumnEdit?: (column: Column) => void
  searchQuery?: string
  onSearchChange?: (query: string) => void
  selectedFilters?: string[]
  onFiltersChange?: (filters: string[]) => void
  className?: string
}

const priorityColors = {
  low: 'bg-green-100 text-green-800 border-green-200',
  medium: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  high: 'bg-orange-100 text-orange-800 border-orange-200',
  urgent: 'bg-red-100 text-red-800 border-red-200'
}

const priorityIcons = {
  low: '↓',
  medium: '→',
  high: '↑',
  urgent: '⚠'
}

interface TaskCardProps {
  task: Task
  onTaskClick: (task: Task) => void
  onTaskEdit: (task: Task) => void
  isDragging?: boolean
}

function TaskCard({ task, onTaskClick, onTaskEdit, isDragging }: TaskCardProps) {
  const [showActions, setShowActions] = useState(false)

  const handleClick = (e: React.MouseEvent) => {
    e.stopPropagation()
    onTaskClick(task)
  }

  const handleEdit = (e: React.MouseEvent) => {
    e.stopPropagation()
    onTaskEdit(task)
  }

  const formatDueDate = (dateString: string) => {
    const date = new Date(dateString)
    const now = new Date()
    const diffTime = date.getTime() - now.getTime()
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24))

    if (diffDays < 0) return { text: `${Math.abs(diffDays)}d overdue`, color: 'text-red-600' }
    if (diffDays === 0) return { text: 'Due today', color: 'text-orange-600' }
    if (diffDays === 1) return { text: 'Due tomorrow', color: 'text-yellow-600' }
    if (diffDays <= 7) return { text: `${diffDays}d left`, color: 'text-blue-600' }
    return { text: date.toLocaleDateString(), color: 'text-gray-600' }
  }

  const dueDateInfo = task.dueDate ? formatDueDate(task.dueDate) : null

  return (
    <Card
      className={cn(
        "mb-3 cursor-pointer transition-all hover:shadow-md group",
        isDragging && "opacity-50 shadow-lg rotate-3",
        task.priority === 'urgent' && "border-l-4 border-l-red-500"
      )}
      onClick={handleClick}
      onMouseEnter={() => setShowActions(true)}
      onMouseLeave={() => setShowActions(false)}
    >
      <CardContent className="p-4">
        {/* Header */}
        <div className="flex items-start justify-between mb-2">
          <div className="flex items-center space-x-2 flex-1 min-w-0">
            <span className={cn(
              "text-xs font-medium px-1.5 py-0.5 rounded border",
              priorityColors[task.priority]
            )}>
              {priorityIcons[task.priority]} {task.priority}
            </span>
            <span className="text-xs text-gray-500">#{task.id.slice(-6)}</span>
          </div>

          <div className={cn(
            "opacity-0 group-hover:opacity-100 transition-opacity",
            showActions && "opacity-100"
          )}>
            <Button
              size="sm"
              variant="ghost"
              onClick={handleEdit}
              className="h-6 w-6 p-0"
            >
              <MoreVertical className="h-3 w-3" />
            </Button>
          </div>
        </div>

        {/* Title */}
        <h3 className="font-medium text-sm mb-2 line-clamp-2">{task.title}</h3>

        {/* Description */}
        {task.description && (
          <p className="text-xs text-gray-600 mb-3 line-clamp-2">{task.description}</p>
        )}

        {/* Labels */}
        {task.labels.length > 0 && (
          <div className="flex flex-wrap gap-1 mb-3">
            {task.labels.slice(0, 3).map((label) => (
              <Badge key={label} variant="secondary" className="text-xs px-1.5 py-0.5">
                {label}
              </Badge>
            ))}
            {task.labels.length > 3 && (
              <Badge variant="secondary" className="text-xs px-1.5 py-0.5">
                +{task.labels.length - 3}
              </Badge>
            )}
          </div>
        )}

        {/* Progress indicators */}
        <div className="space-y-2 mb-3">
          {task.subtasks && task.subtasks.total > 0 && (
            <div className="flex items-center justify-between text-xs">
              <span className="text-gray-600">Subtasks</span>
              <span className="font-medium">
                {task.subtasks.completed}/{task.subtasks.total}
              </span>
              <div className="flex-1 mx-2">
                <div className="w-full bg-gray-200 rounded-full h-1">
                  <div
                    className="bg-blue-500 h-1 rounded-full transition-all"
                    style={{ width: `${(task.subtasks.completed / task.subtasks.total) * 100}%` }}
                  />
                </div>
              </div>
            </div>
          )}

          {task.estimatedHours && (
            <div className="flex items-center justify-between text-xs text-gray-600">
              <span>Estimated</span>
              <span>{task.estimatedHours}h</span>
              {task.actualHours && (
                <span className={cn(
                  "font-medium",
                  task.actualHours > task.estimatedHours ? "text-red-600" : "text-green-600"
                )}>
                  ({task.actualHours}h actual)
                </span>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            {task.assignee && (
              <div className="flex items-center space-x-1">
                <User className="h-3 w-3 text-gray-500" />
                <span className="text-xs text-gray-600">{task.assignee}</span>
              </div>
            )}

            {dueDateInfo && (
              <div className="flex items-center space-x-1">
                <Calendar className="h-3 w-3 text-gray-500" />
                <span className={cn("text-xs", dueDateInfo.color)}>
                  {dueDateInfo.text}
                </span>
              </div>
            )}
          </div>

          <div className="flex items-center space-x-2 text-xs text-gray-500">
            {task.attachments > 0 && (
              <span>📎 {task.attachments}</span>
            )}
            {task.comments > 0 && (
              <span>💬 {task.comments}</span>
            )}
            {task.dependencies.length > 0 && (
              <span>🔗 {task.dependencies.length}</span>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

interface ColumnHeaderProps {
  column: Column
  taskCount: number
  onAddTask: () => void
  onEditColumn: () => void
}

function ColumnHeader({ column, taskCount, onAddTask, onEditColumn }: ColumnHeaderProps) {
  const isOverLimit = column.limit && taskCount > column.limit

  return (
    <div className="flex items-center justify-between p-4 border-b">
      <div className="flex items-center space-x-2">
        <div
          className="w-3 h-3 rounded-full"
          style={{ backgroundColor: column.color }}
        />
        <h3 className="font-medium">{column.title}</h3>
        <Badge
          variant={isOverLimit ? "destructive" : "secondary"}
          className="text-xs"
        >
          {taskCount}
          {column.limit && ` / ${column.limit}`}
        </Badge>
      </div>

      <div className="flex items-center space-x-1">
        <Button size="sm" variant="ghost" onClick={onAddTask} className="h-6 w-6 p-0">
          <Plus className="h-3 w-3" />
        </Button>
        <Button size="sm" variant="ghost" onClick={onEditColumn} className="h-6 w-6 p-0">
          <MoreVertical className="h-3 w-3" />
        </Button>
      </div>
    </div>
  )
}

export function KanbanBoard({
  tasks,
  columns,
  onTaskMove,
  onTaskClick,
  onTaskCreate,
  onTaskEdit,
  onTaskDelete,
  onColumnEdit,
  searchQuery = '',
  onSearchChange,
  selectedFilters = [],
  onFiltersChange,
  className
}: KanbanBoardProps) {
  const [draggedTask, setDraggedTask] = useState<Task | null>(null)
  const [dragOverColumn, setDragOverColumn] = useState<string | null>(null)
  const dragCounterRef = useRef(0)

  // Filter tasks based on search and filters
  const filteredTasks = tasks.filter(task => {
    const matchesSearch = !searchQuery ||
      task.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      task.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
      task.labels.some(label => label.toLowerCase().includes(searchQuery.toLowerCase()))

    const matchesFilters = selectedFilters.length === 0 ||
      selectedFilters.some(filter =>
        task.labels.includes(filter) ||
        task.priority === filter ||
        task.assignee === filter
      )

    return matchesSearch && matchesFilters
  })

  // Group tasks by column
  const tasksByColumn = columns.reduce((acc, column) => {
    acc[column.id] = filteredTasks.filter(task => task.status === column.status)
    return acc
  }, {} as Record<string, Task[]>)

  // Drag and drop handlers
  const handleDragStart = useCallback((e: React.DragEvent, task: Task) => {
    setDraggedTask(task)
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/html', task.id)
  }, [])

  const handleDragEnd = useCallback(() => {
    setDraggedTask(null)
    setDragOverColumn(null)
    dragCounterRef.current = 0
  }, [])

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
  }, [])

  const handleDragEnter = useCallback((e: React.DragEvent, columnId: string) => {
    e.preventDefault()
    dragCounterRef.current++
    setDragOverColumn(columnId)
  }, [])

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    dragCounterRef.current--
    if (dragCounterRef.current === 0) {
      setDragOverColumn(null)
    }
  }, [])

  const handleDrop = useCallback((e: React.DragEvent, columnId: string) => {
    e.preventDefault()
    dragCounterRef.current = 0
    setDragOverColumn(null)

    if (!draggedTask) return

    const column = columns.find(col => col.id === columnId)
    if (!column || draggedTask.status === column.status) return

    const newIndex = tasksByColumn[columnId].length
    onTaskMove?.(draggedTask.id, column.status, newIndex)
  }, [draggedTask, columns, tasksByColumn, onTaskMove])

  return (
    <div className={cn("w-full h-full flex flex-col", className)}>
      {/* Header with search and filters */}
      <div className="flex items-center justify-between p-4 border-b bg-white">
        <div className="flex items-center space-x-4">
          <h2 className="text-lg font-semibold">Task Board</h2>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
            <Input
              placeholder="Search tasks..."
              value={searchQuery}
              onChange={(e) => onSearchChange?.(e.target.value)}
              className="pl-10 w-64"
            />
          </div>
        </div>

        <div className="flex items-center space-x-2">
          <Button size="sm" variant="outline">
            <Filter className="h-4 w-4 mr-2" />
            Filters
            {selectedFilters.length > 0 && (
              <Badge variant="secondary" className="ml-2">
                {selectedFilters.length}
              </Badge>
            )}
          </Button>
          <Button size="sm" onClick={() => onTaskCreate?.('todo')}>
            <Plus className="h-4 w-4 mr-2" />
            New Task
          </Button>
        </div>
      </div>

      {/* Kanban columns */}
      <div className="flex-1 flex gap-4 p-4 overflow-x-auto">
        {columns.map((column) => {
          const columnTasks = tasksByColumn[column.id] || []
          const isDragOver = dragOverColumn === column.id

          return (
            <div
              key={column.id}
              className={cn(
                "flex-shrink-0 w-80 bg-gray-50 rounded-lg border transition-all",
                isDragOver && "ring-2 ring-blue-500 bg-blue-50"
              )}
              onDragOver={handleDragOver}
              onDragEnter={(e) => handleDragEnter(e, column.id)}
              onDragLeave={handleDragLeave}
              onDrop={(e) => handleDrop(e, column.id)}
            >
              <ColumnHeader
                column={column}
                taskCount={columnTasks.length}
                onAddTask={() => onTaskCreate?.(column.status)}
                onEditColumn={() => onColumnEdit?.(column)}
              />

              <div className="p-4 space-y-3 min-h-96 max-h-[calc(100vh-200px)] overflow-y-auto">
                {columnTasks.length === 0 ? (
                  <div className="text-center py-8 text-gray-500">
                    <div className="w-12 h-12 bg-gray-200 rounded-full mx-auto mb-2 flex items-center justify-center">
                      <Plus className="h-6 w-6" />
                    </div>
                    <p className="text-sm">No tasks</p>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => onTaskCreate?.(column.status)}
                      className="mt-2"
                    >
                      Add first task
                    </Button>
                  </div>
                ) : (
                  columnTasks.map((task) => (
                    <div
                      key={task.id}
                      draggable
                      onDragStart={(e) => handleDragStart(e, task)}
                      onDragEnd={handleDragEnd}
                    >
                      <TaskCard
                        task={task}
                        onTaskClick={onTaskClick || (() => {})}
                        onTaskEdit={onTaskEdit || (() => {})}
                        isDragging={draggedTask?.id === task.id}
                      />
                    </div>
                  ))
                )}
              </div>
            </div>
          )
        })}
      </div>

      {/* Stats footer */}
      <div className="border-t bg-white p-4">
        <div className="flex items-center justify-between text-sm text-gray-600">
          <div className="flex items-center space-x-6">
            <span>Total: {filteredTasks.length} tasks</span>
            <span>In Progress: {filteredTasks.filter(t => t.status === 'in_progress').length}</span>
            <span>Completed: {filteredTasks.filter(t => t.status === 'done').length}</span>
          </div>
          <div className="flex items-center space-x-6">
            <span>High Priority: {filteredTasks.filter(t => t.priority === 'high' || t.priority === 'urgent').length}</span>
            <span>Overdue: {filteredTasks.filter(t =>
              t.dueDate && new Date(t.dueDate) < new Date()
            ).length}</span>
          </div>
        </div>
      </div>
    </div>
  )
}