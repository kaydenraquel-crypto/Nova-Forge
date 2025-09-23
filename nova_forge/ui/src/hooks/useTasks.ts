"use client"

import { useState, useCallback, useMemo } from 'react'
import { Task, TaskStatus, TaskPriority, TaskFilters } from '@/types/task'

export interface UseTasksReturn {
  tasks: Task[]
  loading: boolean
  error: string | null
  createTask: (task: Omit<Task, 'id' | 'createdAt' | 'updatedAt'>) => Promise<void>
  updateTask: (id: string, updates: Partial<Task>) => Promise<void>
  deleteTask: (id: string) => Promise<void>
  moveTask: (taskId: string, newStatus: TaskStatus, newPosition?: number) => Promise<void>
  addDependency: (taskId: string, dependsOnId: string) => Promise<void>
  removeDependency: (taskId: string, dependsOnId: string) => Promise<void>
  duplicateTask: (id: string) => Promise<void>
  bulkUpdateTasks: (updates: { id: string; updates: Partial<Task> }[]) => Promise<void>
  refreshTasks: () => Promise<void>
}

const MOCK_TASKS: Task[] = [
  {
    id: 'task-1',
    title: 'Implement user authentication',
    description: 'Set up JWT-based authentication system with login/logout functionality',
    status: 'in_progress',
    priority: 'high',
    assigneeId: 'user-1',
    assigneeName: 'Alice Johnson',
    labels: ['auth', 'security', 'backend'],
    estimatedHours: 16,
    actualHours: 8,
    dueDate: '2024-02-15',
    createdAt: '2024-02-01T10:00:00Z',
    updatedAt: '2024-02-08T14:30:00Z',
    dependencies: [],
    subtasks: [
      { id: 'subtask-1', title: 'Setup JWT library', completed: true },
      { id: 'subtask-2', title: 'Create login endpoint', completed: true },
      { id: 'subtask-3', title: 'Create logout endpoint', completed: false },
      { id: 'subtask-4', title: 'Add middleware protection', completed: false }
    ],
    attachments: [
      { id: 'att-1', name: 'auth-spec.pdf', url: '/files/auth-spec.pdf', type: 'application/pdf' }
    ],
    comments: [
      {
        id: 'comment-1',
        authorId: 'user-1',
        authorName: 'Alice Johnson',
        content: 'Working on the JWT implementation. Should be ready by tomorrow.',
        createdAt: '2024-02-08T14:30:00Z'
      }
    ]
  },
  {
    id: 'task-2',
    title: 'Design user dashboard UI',
    description: 'Create responsive dashboard layout with charts and data visualization',
    status: 'todo',
    priority: 'medium',
    assigneeId: 'user-2',
    assigneeName: 'Bob Smith',
    labels: ['ui', 'design', 'frontend'],
    estimatedHours: 24,
    actualHours: 0,
    dueDate: '2024-02-20',
    createdAt: '2024-02-01T11:00:00Z',
    updatedAt: '2024-02-01T11:00:00Z',
    dependencies: ['task-1'],
    subtasks: [
      { id: 'subtask-5', title: 'Create wireframes', completed: false },
      { id: 'subtask-6', title: 'Design components', completed: false },
      { id: 'subtask-7', title: 'Implement responsive layout', completed: false }
    ],
    attachments: [],
    comments: []
  },
  {
    id: 'task-3',
    title: 'Setup CI/CD pipeline',
    description: 'Configure automated testing and deployment pipeline',
    status: 'done',
    priority: 'high',
    assigneeId: 'user-3',
    assigneeName: 'Carol Davis',
    labels: ['devops', 'ci/cd', 'automation'],
    estimatedHours: 12,
    actualHours: 14,
    dueDate: '2024-02-10',
    createdAt: '2024-01-28T09:00:00Z',
    updatedAt: '2024-02-09T16:45:00Z',
    dependencies: [],
    subtasks: [
      { id: 'subtask-8', title: 'Setup GitHub Actions', completed: true },
      { id: 'subtask-9', title: 'Configure test automation', completed: true },
      { id: 'subtask-10', title: 'Setup deployment to staging', completed: true },
      { id: 'subtask-11', title: 'Setup production deployment', completed: true }
    ],
    attachments: [
      { id: 'att-2', name: 'pipeline-config.yml', url: '/files/pipeline-config.yml', type: 'text/yaml' }
    ],
    comments: [
      {
        id: 'comment-2',
        authorId: 'user-3',
        authorName: 'Carol Davis',
        content: 'Pipeline is working great! All tests passing and deployments are smooth.',
        createdAt: '2024-02-09T16:45:00Z'
      }
    ]
  },
  {
    id: 'task-4',
    title: 'Write API documentation',
    description: 'Document all REST API endpoints with examples and response schemas',
    status: 'in_review',
    priority: 'low',
    assigneeId: 'user-1',
    assigneeName: 'Alice Johnson',
    labels: ['documentation', 'api'],
    estimatedHours: 8,
    actualHours: 6,
    dueDate: '2024-02-18',
    createdAt: '2024-02-05T13:00:00Z',
    updatedAt: '2024-02-10T10:15:00Z',
    dependencies: ['task-1'],
    subtasks: [
      { id: 'subtask-12', title: 'Document auth endpoints', completed: true },
      { id: 'subtask-13', title: 'Document user endpoints', completed: true },
      { id: 'subtask-14', title: 'Add code examples', completed: false }
    ],
    attachments: [],
    comments: []
  }
]

export function useTasks(): UseTasksReturn {
  const [tasks, setTasks] = useState<Task[]>(MOCK_TASKS)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const createTask = useCallback(async (taskData: Omit<Task, 'id' | 'createdAt' | 'updatedAt'>) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 500))

      const newTask: Task = {
        ...taskData,
        id: `task-${Date.now()}`,
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
        subtasks: taskData.subtasks || [],
        attachments: taskData.attachments || [],
        comments: taskData.comments || []
      }

      setTasks(prev => [...prev, newTask])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create task')
    } finally {
      setLoading(false)
    }
  }, [])

  const updateTask = useCallback(async (id: string, updates: Partial<Task>) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 300))

      setTasks(prev => prev.map(task =>
        task.id === id
          ? { ...task, ...updates, updatedAt: new Date().toISOString() }
          : task
      ))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update task')
    } finally {
      setLoading(false)
    }
  }, [])

  const deleteTask = useCallback(async (id: string) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 300))

      setTasks(prev => prev.filter(task => task.id !== id))

      // Remove dependencies
      setTasks(prev => prev.map(task => ({
        ...task,
        dependencies: task.dependencies.filter(depId => depId !== id)
      })))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete task')
    } finally {
      setLoading(false)
    }
  }, [])

  const moveTask = useCallback(async (taskId: string, newStatus: TaskStatus, newPosition?: number) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 200))

      setTasks(prev => {
        const updatedTasks = prev.map(task =>
          task.id === taskId
            ? { ...task, status: newStatus, updatedAt: new Date().toISOString() }
            : task
        )

        // If position is specified, reorder tasks within the status column
        if (newPosition !== undefined) {
          const statusTasks = updatedTasks.filter(t => t.status === newStatus)
          const otherTasks = updatedTasks.filter(t => t.status !== newStatus)
          const movedTask = statusTasks.find(t => t.id === taskId)

          if (movedTask) {
            const filteredStatusTasks = statusTasks.filter(t => t.id !== taskId)
            filteredStatusTasks.splice(newPosition, 0, movedTask)
            return [...otherTasks, ...filteredStatusTasks]
          }
        }

        return updatedTasks
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to move task')
    } finally {
      setLoading(false)
    }
  }, [])

  const addDependency = useCallback(async (taskId: string, dependsOnId: string) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 200))

      setTasks(prev => prev.map(task =>
        task.id === taskId
          ? {
              ...task,
              dependencies: [...task.dependencies, dependsOnId],
              updatedAt: new Date().toISOString()
            }
          : task
      ))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add dependency')
    } finally {
      setLoading(false)
    }
  }, [])

  const removeDependency = useCallback(async (taskId: string, dependsOnId: string) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 200))

      setTasks(prev => prev.map(task =>
        task.id === taskId
          ? {
              ...task,
              dependencies: task.dependencies.filter(id => id !== dependsOnId),
              updatedAt: new Date().toISOString()
            }
          : task
      ))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to remove dependency')
    } finally {
      setLoading(false)
    }
  }, [])

  const duplicateTask = useCallback(async (id: string) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 400))

      const taskToDuplicate = tasks.find(task => task.id === id)
      if (!taskToDuplicate) {
        throw new Error('Task not found')
      }

      const duplicatedTask: Task = {
        ...taskToDuplicate,
        id: `task-${Date.now()}`,
        title: `${taskToDuplicate.title} (Copy)`,
        status: 'todo',
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString(),
        dependencies: [], // Reset dependencies for duplicated task
        comments: [], // Reset comments for duplicated task
        actualHours: 0 // Reset progress for duplicated task
      }

      setTasks(prev => [...prev, duplicatedTask])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to duplicate task')
    } finally {
      setLoading(false)
    }
  }, [tasks])

  const bulkUpdateTasks = useCallback(async (updates: { id: string; updates: Partial<Task> }[]) => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 600))

      setTasks(prev => {
        const updatesMap = new Map(updates.map(u => [u.id, u.updates]))

        return prev.map(task => {
          const taskUpdates = updatesMap.get(task.id)
          return taskUpdates
            ? { ...task, ...taskUpdates, updatedAt: new Date().toISOString() }
            : task
        })
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to bulk update tasks')
    } finally {
      setLoading(false)
    }
  }, [])

  const refreshTasks = useCallback(async () => {
    setLoading(true)
    setError(null)

    try {
      // Simulate API call to refresh data
      await new Promise(resolve => setTimeout(resolve, 800))

      // In a real app, this would fetch fresh data from the API
      // For now, we'll just reset any error state
      setError(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh tasks')
    } finally {
      setLoading(false)
    }
  }, [])

  return {
    tasks,
    loading,
    error,
    createTask,
    updateTask,
    deleteTask,
    moveTask,
    addDependency,
    removeDependency,
    duplicateTask,
    bulkUpdateTasks,
    refreshTasks
  }
}