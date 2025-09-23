"use client"

import { useState, useCallback, useMemo } from 'react'
import { Task, TaskStatus, TaskPriority, TaskFilters, PartialTaskFilters } from '@/types/task'

export interface UseTaskFiltersReturn {
  filters: TaskFilters
  filteredTasks: Task[]
  taskCount: number
  filteredCount: number
  updateFilters: (updates: Partial<TaskFilters>) => void
  resetFilters: () => void
  setSearch: (search: string) => void
  setStatus: (status: TaskStatus[]) => void
  setPriority: (priority: TaskPriority[]) => void
  setAssignees: (assignees: string[]) => void
  setLabels: (labels: string[]) => void
  setDateRange: (dateRange: { start?: string; end?: string }) => void
  setBooleanFilters: (booleanFilters: Partial<TaskFilters['booleanFilters']>) => void
  addQuickFilter: (filter: Partial<TaskFilters>) => void
  saveCurrentFilters: (name: string) => void
  loadSavedFilters: (name: string) => void
  savedFilters: Record<string, TaskFilters>
  clearSavedFilters: () => void
}

const DEFAULT_FILTERS: TaskFilters = {
  search: '',
  status: [],
  priority: [],
  assignees: [],
  labels: [],
  dateRange: {},
  booleanFilters: {
    overdue: false,
    unassigned: false,
    hasDependencies: false,
    hasSubtasks: false,
    hasAttachments: false,
    hasComments: false
  }
}

const QUICK_FILTERS: Record<string, PartialTaskFilters> = {
  'my-tasks': { assignees: ['current-user'] },
  'high-priority': { priority: ['high' as TaskPriority] },
  'overdue': { booleanFilters: { overdue: true } },
  'in-progress': { status: ['in_progress' as TaskStatus] },
  'review-needed': { status: ['in_review' as TaskStatus] },
  'unassigned': { booleanFilters: { unassigned: true } },
  'has-dependencies': { booleanFilters: { hasDependencies: true } },
  'due-this-week': {
    dateRange: {
      start: new Date().toISOString().split('T')[0],
      end: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString().split('T')[0]
    }
  }
}

export function useTaskFilters(tasks: Task[]): UseTaskFiltersReturn {
  const [filters, setFilters] = useState<TaskFilters>(DEFAULT_FILTERS)
  const [savedFilters, setSavedFilters] = useState<Record<string, TaskFilters>>({})

  // Memoized filtered tasks
  const filteredTasks = useMemo(() => {
    return tasks.filter(task => {
      // Search filter
      if (filters.search) {
        const searchLower = filters.search.toLowerCase()
        const matchesSearch = (
          task.title.toLowerCase().includes(searchLower) ||
          task.description?.toLowerCase().includes(searchLower) ||
          task.assigneeName?.toLowerCase().includes(searchLower) ||
          task.labels.some(label => label.toLowerCase().includes(searchLower))
        )
        if (!matchesSearch) return false
      }

      // Status filter
      if (filters.status.length > 0 && !filters.status.includes(task.status)) {
        return false
      }

      // Priority filter
      if (filters.priority.length > 0 && !filters.priority.includes(task.priority)) {
        return false
      }

      // Assignee filter
      if (filters.assignees.length > 0) {
        const hasAssignee = task.assigneeId && filters.assignees.includes(task.assigneeId)
        if (!hasAssignee) return false
      }

      // Labels filter
      if (filters.labels.length > 0) {
        const hasMatchingLabel = filters.labels.some(filterLabel =>
          task.labels.includes(filterLabel)
        )
        if (!hasMatchingLabel) return false
      }

      // Date range filter
      if (filters.dateRange.start || filters.dateRange.end) {
        const taskDate = task.dueDate
        if (!taskDate) return false

        const taskTime = new Date(taskDate).getTime()

        if (filters.dateRange.start) {
          const startTime = new Date(filters.dateRange.start).getTime()
          if (taskTime < startTime) return false
        }

        if (filters.dateRange.end) {
          const endTime = new Date(filters.dateRange.end).getTime()
          if (taskTime > endTime) return false
        }
      }

      // Boolean filters
      const { booleanFilters } = filters

      if (booleanFilters.overdue) {
        const isOverdue = task.dueDate && new Date(task.dueDate) < new Date() && task.status !== 'done'
        if (!isOverdue) return false
      }

      if (booleanFilters.unassigned) {
        if (task.assigneeId) return false
      }

      if (booleanFilters.hasDependencies) {
        if (!task.dependencies || task.dependencies.length === 0) return false
      }

      if (booleanFilters.hasSubtasks) {
        if (!task.subtasks || task.subtasks.length === 0) return false
      }

      if (booleanFilters.hasAttachments) {
        if (!task.attachments || task.attachments.length === 0) return false
      }

      if (booleanFilters.hasComments) {
        if (!task.comments || task.comments.length === 0) return false
      }

      return true
    })
  }, [tasks, filters])

  const updateFilters = useCallback((updates: Partial<TaskFilters>) => {
    setFilters(prev => ({
      ...prev,
      ...updates,
      booleanFilters: updates.booleanFilters
        ? { ...prev.booleanFilters, ...updates.booleanFilters }
        : prev.booleanFilters
    }))
  }, [])

  const resetFilters = useCallback(() => {
    setFilters(DEFAULT_FILTERS)
  }, [])

  const setSearch = useCallback((search: string) => {
    setFilters(prev => ({ ...prev, search }))
  }, [])

  const setStatus = useCallback((status: TaskStatus[]) => {
    setFilters(prev => ({ ...prev, status }))
  }, [])

  const setPriority = useCallback((priority: TaskPriority[]) => {
    setFilters(prev => ({ ...prev, priority }))
  }, [])

  const setAssignees = useCallback((assignees: string[]) => {
    setFilters(prev => ({ ...prev, assignees }))
  }, [])

  const setLabels = useCallback((labels: string[]) => {
    setFilters(prev => ({ ...prev, labels }))
  }, [])

  const setDateRange = useCallback((dateRange: { start?: string; end?: string }) => {
    setFilters(prev => ({ ...prev, dateRange }))
  }, [])

  const setBooleanFilters = useCallback((booleanFilters: Partial<TaskFilters['booleanFilters']>) => {
    setFilters(prev => ({
      ...prev,
      booleanFilters: { ...prev.booleanFilters, ...booleanFilters }
    }))
  }, [])

  const addQuickFilter = useCallback((filter: Partial<TaskFilters>) => {
    setFilters(prev => ({
      ...prev,
      ...filter,
      booleanFilters: filter.booleanFilters
        ? { ...prev.booleanFilters, ...filter.booleanFilters }
        : prev.booleanFilters
    }))
  }, [])

  const saveCurrentFilters = useCallback((name: string) => {
    setSavedFilters(prev => ({
      ...prev,
      [name]: { ...filters }
    }))
  }, [filters])

  const loadSavedFilters = useCallback((name: string) => {
    const saved = savedFilters[name]
    if (saved) {
      setFilters(saved)
    }
  }, [savedFilters])

  const clearSavedFilters = useCallback(() => {
    setSavedFilters({})
  }, [])

  return {
    filters,
    filteredTasks,
    taskCount: tasks.length,
    filteredCount: filteredTasks.length,
    updateFilters,
    resetFilters,
    setSearch,
    setStatus,
    setPriority,
    setAssignees,
    setLabels,
    setDateRange,
    setBooleanFilters,
    addQuickFilter,
    saveCurrentFilters,
    loadSavedFilters,
    savedFilters,
    clearSavedFilters
  }
}

// Quick filter presets
export const useQuickFilters = () => {
  return {
    filters: QUICK_FILTERS,
    applyQuickFilter: (filterName: keyof typeof QUICK_FILTERS, updateFilters: (updates: PartialTaskFilters) => void) => {
      const quickFilter = QUICK_FILTERS[filterName]
      if (quickFilter) {
        updateFilters(quickFilter)
      }
    }
  }
}

// Hook for extracting unique values from tasks for filter options
export function useTaskFilterOptions(tasks: Task[]) {
  return useMemo(() => {
    const assignees = new Set<{ id: string; name: string }>()
    const labels = new Set<string>()
    const statuses = new Set<TaskStatus>()
    const priorities = new Set<TaskPriority>()

    tasks.forEach(task => {
      if (task.assigneeId && task.assigneeName) {
        assignees.add({ id: task.assigneeId, name: task.assigneeName })
      }

      task.labels.forEach(label => labels.add(label))
      statuses.add(task.status)
      priorities.add(task.priority)
    })

    return {
      assignees: Array.from(assignees),
      labels: Array.from(labels).sort(),
      statuses: Array.from(statuses),
      priorities: Array.from(priorities)
    }
  }, [tasks])
}

// Hook for task statistics
export function useTaskStats(tasks: Task[]) {
  return useMemo(() => {
    const total = tasks.length
    const byStatus = tasks.reduce((acc, task) => {
      acc[task.status] = (acc[task.status] || 0) + 1
      return acc
    }, {} as Record<TaskStatus, number>)

    const byPriority = tasks.reduce((acc, task) => {
      acc[task.priority] = (acc[task.priority] || 0) + 1
      return acc
    }, {} as Record<TaskPriority, number>)

    const overdue = tasks.filter(task =>
      task.dueDate &&
      new Date(task.dueDate) < new Date() &&
      task.status !== 'done'
    ).length

    const unassigned = tasks.filter(task => !task.assigneeId).length

    const averageProgress = tasks.reduce((acc, task) => {
      if (task.estimatedHours && task.estimatedHours > 0) {
        return acc + (task.actualHours || 0) / task.estimatedHours
      }
      return acc
    }, 0) / tasks.filter(task => task.estimatedHours && task.estimatedHours > 0).length

    return {
      total,
      byStatus,
      byPriority,
      overdue,
      unassigned,
      averageProgress: isNaN(averageProgress) ? 0 : averageProgress
    }
  }, [tasks])
}