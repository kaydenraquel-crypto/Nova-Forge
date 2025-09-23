"use client"

import { useEffect, useState } from 'react'
import { Clock, Play, Pause, CheckCircle, XCircle, AlertTriangle, User, Bot } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useWebSocket } from '@/hooks/useWebSocket'
import { cn } from '@/lib/utils'

export interface Task {
  id: string
  title: string
  description: string
  status: 'pending' | 'running' | 'completed' | 'failed' | 'paused'
  priority: 'low' | 'medium' | 'high' | 'urgent'
  assignedAgent?: string
  assignedTo?: string
  startTime?: string
  estimatedDuration?: number
  progress: number
  tags: string[]
  lastUpdate: string
}

const statusIcons = {
  pending: Clock,
  running: Play,
  completed: CheckCircle,
  failed: XCircle,
  paused: Pause
}

const statusColors = {
  pending: 'text-yellow-500',
  running: 'text-blue-500',
  completed: 'text-green-500',
  failed: 'text-red-500',
  paused: 'text-gray-500'
}

const priorityColors = {
  low: 'bg-green-100 text-green-800 border-green-200',
  medium: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  high: 'bg-orange-100 text-orange-800 border-orange-200',
  urgent: 'bg-red-100 text-red-800 border-red-200'
}

interface TaskItemProps {
  task: Task
}

function TaskItem({ task }: TaskItemProps) {
  const StatusIcon = statusIcons[task.status]

  const formatDuration = (minutes: number) => {
    if (minutes < 60) return `${minutes}m`
    const hours = Math.floor(minutes / 60)
    const mins = minutes % 60
    return `${hours}h ${mins}m`
  }

  const formatLastUpdate = (timestamp: string) => {
    const now = new Date()
    const lastUpdate = new Date(timestamp)
    const diffMs = now.getTime() - lastUpdate.getTime()
    const diffMinutes = Math.floor(diffMs / 60000)

    if (diffMinutes < 1) return 'Just now'
    if (diffMinutes < 60) return `${diffMinutes}m ago`
    const diffHours = Math.floor(diffMinutes / 60)
    if (diffHours < 24) return `${diffHours}h ago`
    return new Date(timestamp).toLocaleDateString()
  }

  return (
    <div className="flex items-start space-x-3 p-4 border rounded-lg hover:bg-muted/50 transition-colors">
      <StatusIcon className={cn("h-5 w-5 mt-0.5 flex-shrink-0", statusColors[task.status])} />

      <div className="flex-1 min-w-0 space-y-2">
        {/* Header */}
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <h3 className="font-medium text-sm truncate">{task.title}</h3>
            <p className="text-xs text-muted-foreground line-clamp-2">{task.description}</p>
          </div>
          <span className={cn(
            "px-2 py-1 text-xs font-medium rounded-full border flex-shrink-0 ml-2",
            priorityColors[task.priority]
          )}>
            {task.priority}
          </span>
        </div>

        {/* Progress Bar */}
        {task.status === 'running' && task.progress > 0 && (
          <div className="space-y-1">
            <div className="flex justify-between text-xs">
              <span>Progress</span>
              <span>{task.progress}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-1.5">
              <div
                className="bg-blue-500 h-1.5 rounded-full transition-all duration-300"
                style={{ width: `${task.progress}%` }}
              />
            </div>
          </div>
        )}

        {/* Assignment and Timing */}
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <div className="flex items-center space-x-3">
            {task.assignedAgent && (
              <div className="flex items-center space-x-1">
                <Bot className="h-3 w-3" />
                <span>{task.assignedAgent}</span>
              </div>
            )}
            {task.assignedTo && (
              <div className="flex items-center space-x-1">
                <User className="h-3 w-3" />
                <span>{task.assignedTo}</span>
              </div>
            )}
          </div>

          <div className="flex items-center space-x-3">
            {task.estimatedDuration && (
              <span>Est: {formatDuration(task.estimatedDuration)}</span>
            )}
            <span>Updated {formatLastUpdate(task.lastUpdate)}</span>
          </div>
        </div>

        {/* Tags */}
        {task.tags.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {task.tags.slice(0, 3).map((tag) => (
              <span
                key={tag}
                className="px-1.5 py-0.5 text-xs bg-secondary text-secondary-foreground rounded"
              >
                {tag}
              </span>
            ))}
            {task.tags.length > 3 && (
              <span className="px-1.5 py-0.5 text-xs bg-secondary text-secondary-foreground rounded">
                +{task.tags.length - 3}
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8100/ws'

export function ActiveTasksList() {
  const [tasks, setTasks] = useState<Task[]>([])
  const [filter, setFilter] = useState<'all' | 'running' | 'pending'>('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const { sendMessage, lastMessage, readyState } = useWebSocket(
    `${WS_URL}/tasks`,
    {
      onMessage: (message) => {
        handleWebSocketMessage(message)
      },
      onError: () => {
        setError('Failed to connect to task updates')
      },
      onOpen: () => {
        setError(null)
        sendMessage({ type: 'get_active_tasks' })
      }
    }
  )

  const handleWebSocketMessage = (message: any) => {
    switch (message.type) {
      case 'tasks_list':
        setTasks(message.data)
        setLoading(false)
        break

      case 'task_update':
        const updatedTask: Task = message.data
        setTasks(prev => prev.map(task =>
          task.id === updatedTask.id ? updatedTask : task
        ))
        break

      case 'task_created':
        const newTask: Task = message.data
        setTasks(prev => [newTask, ...prev])
        break

      case 'task_completed':
        const completedTaskId = message.data.taskId
        setTasks(prev => prev.filter(task => task.id !== completedTaskId))
        break

      default:
        console.log('Unknown task message type:', message.type)
    }
  }

  // Fallback API fetch
  useEffect(() => {
    if (readyState === WebSocket.CLOSED && tasks.length === 0) {
      fetch('/api/tasks/active')
        .then(res => res.json())
        .then(data => {
          setTasks(data)
          setLoading(false)
        })
        .catch(err => {
          setError('Failed to fetch tasks')
          setLoading(false)
        })
    }
  }, [readyState, tasks.length])

  const filteredTasks = tasks.filter(task => {
    if (filter === 'all') return true
    if (filter === 'running') return task.status === 'running'
    if (filter === 'pending') return task.status === 'pending'
    return true
  })

  const getTaskCounts = () => {
    return {
      all: tasks.length,
      running: tasks.filter(t => t.status === 'running').length,
      pending: tasks.filter(t => t.status === 'pending').length,
      completed: tasks.filter(t => t.status === 'completed').length
    }
  }

  const counts = getTaskCounts()

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Active Tasks</CardTitle>
          <CardDescription>Loading active tasks...</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-8">
            <div className="animate-pulse space-y-3 w-full">
              {[...Array(3)].map((_, i) => (
                <div key={i} className="h-16 bg-muted rounded" />
              ))}
            </div>
          </div>
        </CardContent>
      </Card>
    )
  }

  if (error) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Active Tasks</CardTitle>
          <CardDescription>Failed to load tasks</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="text-center py-8">
            <AlertTriangle className="h-8 w-8 text-red-500 mx-auto mb-2" />
            <p className="text-sm text-muted-foreground">{error}</p>
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>Active Tasks</CardTitle>
            <CardDescription>
              {readyState === WebSocket.OPEN ? 'Live updates' : 'Static view'}
            </CardDescription>
          </div>

          {/* Filter Tabs */}
          <div className="flex space-x-1 bg-muted p-1 rounded-lg">
            {(['all', 'running', 'pending'] as const).map((filterType) => (
              <button
                key={filterType}
                onClick={() => setFilter(filterType)}
                className={cn(
                  "px-3 py-1 text-xs font-medium rounded transition-colors",
                  filter === filterType
                    ? "bg-background text-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                {filterType === 'all' ? `All (${counts.all})` :
                 filterType === 'running' ? `Running (${counts.running})` :
                 `Pending (${counts.pending})`}
              </button>
            ))}
          </div>
        </div>
      </CardHeader>

      <CardContent>
        {filteredTasks.length === 0 ? (
          <div className="text-center py-8">
            <Clock className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
            <p className="text-sm text-muted-foreground">
              No {filter === 'all' ? 'active' : filter} tasks
            </p>
          </div>
        ) : (
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {filteredTasks.map((task) => (
              <TaskItem key={task.id} task={task} />
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}