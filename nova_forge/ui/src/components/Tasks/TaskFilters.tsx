"use client"

import { useState } from 'react'
import {
  Filter,
  X,
  Search,
  Calendar,
  User,
  Flag,
  Tag,
  Clock,
  CheckSquare,
  SlidersHorizontal,
  RotateCcw
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Badge } from '@/components/ui/badge'
import { Checkbox } from '@/components/ui/checkbox'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Calendar as CalendarComponent } from '@/components/ui/calendar'
import { Slider } from '@/components/ui/slider'
import { Separator } from '@/components/ui/separator'
import { cn } from '@/lib/utils'
import { Task } from './KanbanBoard'

export interface TaskFilters {
  search: string
  status: Task['status'][]
  priority: Task['priority'][]
  assignees: string[]
  labels: string[]
  dueDateRange: {
    from?: Date
    to?: Date
  }
  estimatedHours: {
    min: number
    max: number
  }
  hasSubtasks: boolean | null
  hasAttachments: boolean | null
  hasDependencies: boolean | null
  isOverdue: boolean | null
  createdDateRange: {
    from?: Date
    to?: Date
  }
}

interface TaskFiltersProps {
  filters: TaskFilters
  onFiltersChange: (filters: TaskFilters) => void
  availableAssignees: string[]
  availableLabels: string[]
  taskCount: number
  filteredCount: number
  onReset: () => void
  className?: string
}

const statusOptions = [
  { value: 'backlog', label: 'Backlog', color: 'bg-gray-100 text-gray-800' },
  { value: 'todo', label: 'To Do', color: 'bg-blue-100 text-blue-800' },
  { value: 'in_progress', label: 'In Progress', color: 'bg-yellow-100 text-yellow-800' },
  { value: 'review', label: 'Review', color: 'bg-purple-100 text-purple-800' },
  { value: 'done', label: 'Done', color: 'bg-green-100 text-green-800' }
] as const

const priorityOptions = [
  { value: 'low', label: 'Low', color: 'text-green-600', icon: '↓' },
  { value: 'medium', label: 'Medium', color: 'text-yellow-600', icon: '→' },
  { value: 'high', label: 'High', color: 'text-orange-600', icon: '↑' },
  { value: 'urgent', label: 'Urgent', color: 'text-red-600', icon: '⚠' }
] as const

const quickFilters = [
  { key: 'my-tasks', label: 'My Tasks', filter: { assignees: ['Current User'] } },
  { key: 'overdue', label: 'Overdue', filter: { isOverdue: true } },
  { key: 'high-priority', label: 'High Priority', filter: { priority: ['high', 'urgent'] } },
  { key: 'in-progress', label: 'In Progress', filter: { status: ['in_progress'] } },
  { key: 'blocked', label: 'Blocked', filter: { hasDependencies: true } },
  { key: 'no-assignee', label: 'Unassigned', filter: { assignees: [] } }
]

export function TaskFilters({
  filters,
  onFiltersChange,
  availableAssignees,
  availableLabels,
  taskCount,
  filteredCount,
  onReset,
  className
}: TaskFiltersProps) {
  const [isExpanded, setIsExpanded] = useState(false)
  const [dueDateCalendarOpen, setDueDateCalendarOpen] = useState(false)
  const [createdDateCalendarOpen, setCreatedDateCalendarOpen] = useState(false)

  const updateFilters = (updates: Partial<TaskFilters>) => {
    onFiltersChange({ ...filters, ...updates })
  }

  const toggleStatus = (status: Task['status']) => {
    const newStatuses = filters.status.includes(status)
      ? filters.status.filter(s => s !== status)
      : [...filters.status, status]
    updateFilters({ status: newStatuses })
  }

  const togglePriority = (priority: Task['priority']) => {
    const newPriorities = filters.priority.includes(priority)
      ? filters.priority.filter(p => p !== priority)
      : [...filters.priority, priority]
    updateFilters({ priority: newPriorities })
  }

  const toggleAssignee = (assignee: string) => {
    const newAssignees = filters.assignees.includes(assignee)
      ? filters.assignees.filter(a => a !== assignee)
      : [...filters.assignees, assignee]
    updateFilters({ assignees: newAssignees })
  }

  const toggleLabel = (label: string) => {
    const newLabels = filters.labels.includes(label)
      ? filters.labels.filter(l => l !== label)
      : [...filters.labels, label]
    updateFilters({ labels: newLabels })
  }

  const applyQuickFilter = (quickFilter: typeof quickFilters[0]) => {
    const updates: Partial<TaskFilters> = {}

    if ('assignees' in quickFilter.filter) {
      updates.assignees = quickFilter.filter.assignees as string[]
    }
    if ('isOverdue' in quickFilter.filter) {
      updates.isOverdue = quickFilter.filter.isOverdue as boolean
    }
    if ('priority' in quickFilter.filter) {
      updates.priority = quickFilter.filter.priority as Task['priority'][]
    }
    if ('status' in quickFilter.filter) {
      updates.status = quickFilter.filter.status as Task['status'][]
    }
    if ('hasDependencies' in quickFilter.filter) {
      updates.hasDependencies = quickFilter.filter.hasDependencies as boolean
    }

    updateFilters(updates)
  }

  const getActiveFiltersCount = () => {
    let count = 0
    if (filters.search.trim()) count++
    if (filters.status.length > 0) count++
    if (filters.priority.length > 0) count++
    if (filters.assignees.length > 0) count++
    if (filters.labels.length > 0) count++
    if (filters.dueDateRange.from || filters.dueDateRange.to) count++
    if (filters.estimatedHours.min > 0 || filters.estimatedHours.max < 100) count++
    if (filters.hasSubtasks !== null) count++
    if (filters.hasAttachments !== null) count++
    if (filters.hasDependencies !== null) count++
    if (filters.isOverdue !== null) count++
    if (filters.createdDateRange.from || filters.createdDateRange.to) count++
    return count
  }

  const activeFiltersCount = getActiveFiltersCount()

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Filter className="h-5 w-5" />
            <CardTitle>Filters</CardTitle>
            {activeFiltersCount > 0 && (
              <Badge variant="secondary">
                {activeFiltersCount} active
              </Badge>
            )}
          </div>

          <div className="flex items-center space-x-2">
            <span className="text-sm text-gray-600">
              {filteredCount} of {taskCount} tasks
            </span>
            <Button
              size="sm"
              variant="outline"
              onClick={() => setIsExpanded(!isExpanded)}
            >
              <SlidersHorizontal className="h-4 w-4" />
            </Button>
            {activeFiltersCount > 0 && (
              <Button size="sm" variant="outline" onClick={onReset}>
                <RotateCcw className="h-4 w-4" />
              </Button>
            )}
          </div>
        </div>

        {/* Search */}
        <div className="relative">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
          <Input
            placeholder="Search tasks..."
            value={filters.search}
            onChange={(e) => updateFilters({ search: e.target.value })}
            className="pl-10"
          />
        </div>

        {/* Quick Filters */}
        <div className="flex flex-wrap gap-2">
          {quickFilters.map((quickFilter) => (
            <Button
              key={quickFilter.key}
              size="sm"
              variant="outline"
              onClick={() => applyQuickFilter(quickFilter)}
              className="h-7 text-xs"
            >
              {quickFilter.label}
            </Button>
          ))}
        </div>
      </CardHeader>

      {isExpanded && (
        <CardContent className="space-y-6">
          {/* Status Filter */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">Status</Label>
            <div className="flex flex-wrap gap-2">
              {statusOptions.map((option) => (
                <Badge
                  key={option.value}
                  variant={filters.status.includes(option.value as Task['status']) ? "default" : "outline"}
                  className={cn(
                    "cursor-pointer transition-all",
                    filters.status.includes(option.value as Task['status']) && option.color
                  )}
                  onClick={() => toggleStatus(option.value as Task['status'])}
                >
                  <CheckSquare className="h-3 w-3 mr-1" />
                  {option.label}
                </Badge>
              ))}
            </div>
          </div>

          {/* Priority Filter */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">Priority</Label>
            <div className="flex flex-wrap gap-2">
              {priorityOptions.map((option) => (
                <Badge
                  key={option.value}
                  variant={filters.priority.includes(option.value as Task['priority']) ? "default" : "outline"}
                  className={cn(
                    "cursor-pointer transition-all",
                    filters.priority.includes(option.value as Task['priority']) && option.color
                  )}
                  onClick={() => togglePriority(option.value as Task['priority'])}
                >
                  <Flag className="h-3 w-3 mr-1" />
                  {option.icon} {option.label}
                </Badge>
              ))}
            </div>
          </div>

          {/* Assignee Filter */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">Assignees</Label>
            <div className="grid grid-cols-2 gap-2 max-h-32 overflow-y-auto">
              {availableAssignees.map((assignee) => (
                <div key={assignee} className="flex items-center space-x-2">
                  <Checkbox
                    id={`assignee-${assignee}`}
                    checked={filters.assignees.includes(assignee)}
                    onCheckedChange={() => toggleAssignee(assignee)}
                  />
                  <Label
                    htmlFor={`assignee-${assignee}`}
                    className="text-sm cursor-pointer flex items-center space-x-2"
                  >
                    <User className="h-3 w-3" />
                    <span>{assignee}</span>
                  </Label>
                </div>
              ))}
            </div>
          </div>

          {/* Labels Filter */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">Labels</Label>
            <div className="flex flex-wrap gap-2 max-h-24 overflow-y-auto">
              {availableLabels.map((label) => (
                <Badge
                  key={label}
                  variant={filters.labels.includes(label) ? "default" : "outline"}
                  className="cursor-pointer transition-all"
                  onClick={() => toggleLabel(label)}
                >
                  <Tag className="h-3 w-3 mr-1" />
                  {label}
                </Badge>
              ))}
            </div>
          </div>

          <Separator />

          {/* Due Date Range */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">Due Date Range</Label>
            <div className="flex space-x-2">
              <Popover open={dueDateCalendarOpen} onOpenChange={setDueDateCalendarOpen}>
                <PopoverTrigger asChild>
                  <Button
                    variant="outline"
                    className={cn(
                      "flex-1 justify-start text-left font-normal",
                      !filters.dueDateRange.from && "text-muted-foreground"
                    )}
                  >
                    <Calendar className="mr-2 h-4 w-4" />
                    {filters.dueDateRange.from ? (
                      filters.dueDateRange.to ? (
                        <>
                          {filters.dueDateRange.from.toLocaleDateString()} -{" "}
                          {filters.dueDateRange.to.toLocaleDateString()}
                        </>
                      ) : (
                        filters.dueDateRange.from.toLocaleDateString()
                      )
                    ) : (
                      <span>Pick a date range</span>
                    )}
                  </Button>
                </PopoverTrigger>
                <PopoverContent className="w-auto p-0" align="start">
                  <CalendarComponent
                    initialFocus
                    mode="range"
                    defaultMonth={filters.dueDateRange.from}
                    selected={{
                      from: filters.dueDateRange.from,
                      to: filters.dueDateRange.to
                    }}
                    onSelect={(range) => {
                      updateFilters({
                        dueDateRange: {
                          from: range?.from,
                          to: range?.to
                        }
                      })
                    }}
                    numberOfMonths={2}
                  />
                </PopoverContent>
              </Popover>
              {(filters.dueDateRange.from || filters.dueDateRange.to) && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => updateFilters({ dueDateRange: {} })}
                >
                  <X className="h-3 w-3" />
                </Button>
              )}
            </div>
          </div>

          {/* Estimated Hours Range */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">
              Estimated Hours: {filters.estimatedHours.min}h - {filters.estimatedHours.max}h
            </Label>
            <Slider
              min={0}
              max={100}
              step={1}
              value={[filters.estimatedHours.min, filters.estimatedHours.max]}
              onValueChange={([min, max]) => updateFilters({ estimatedHours: { min, max } })}
              className="w-full"
            />
          </div>

          <Separator />

          {/* Boolean Filters */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-3">
              <Label className="text-sm font-medium">Has Subtasks</Label>
              <Select
                value={filters.hasSubtasks === null ? "any" : filters.hasSubtasks ? "yes" : "no"}
                onValueChange={(value) =>
                  updateFilters({
                    hasSubtasks: value === "any" ? null : value === "yes"
                  })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="any">Any</SelectItem>
                  <SelectItem value="yes">Yes</SelectItem>
                  <SelectItem value="no">No</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Has Attachments</Label>
              <Select
                value={filters.hasAttachments === null ? "any" : filters.hasAttachments ? "yes" : "no"}
                onValueChange={(value) =>
                  updateFilters({
                    hasAttachments: value === "any" ? null : value === "yes"
                  })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="any">Any</SelectItem>
                  <SelectItem value="yes">Yes</SelectItem>
                  <SelectItem value="no">No</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Has Dependencies</Label>
              <Select
                value={filters.hasDependencies === null ? "any" : filters.hasDependencies ? "yes" : "no"}
                onValueChange={(value) =>
                  updateFilters({
                    hasDependencies: value === "any" ? null : value === "yes"
                  })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="any">Any</SelectItem>
                  <SelectItem value="yes">Yes</SelectItem>
                  <SelectItem value="no">No</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-3">
              <Label className="text-sm font-medium">Is Overdue</Label>
              <Select
                value={filters.isOverdue === null ? "any" : filters.isOverdue ? "yes" : "no"}
                onValueChange={(value) =>
                  updateFilters({
                    isOverdue: value === "any" ? null : value === "yes"
                  })
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="any">Any</SelectItem>
                  <SelectItem value="yes">Yes</SelectItem>
                  <SelectItem value="no">No</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          {/* Created Date Range */}
          <div className="space-y-3">
            <Label className="text-sm font-medium">Created Date Range</Label>
            <div className="flex space-x-2">
              <Popover open={createdDateCalendarOpen} onOpenChange={setCreatedDateCalendarOpen}>
                <PopoverTrigger asChild>
                  <Button
                    variant="outline"
                    className={cn(
                      "flex-1 justify-start text-left font-normal",
                      !filters.createdDateRange.from && "text-muted-foreground"
                    )}
                  >
                    <Calendar className="mr-2 h-4 w-4" />
                    {filters.createdDateRange.from ? (
                      filters.createdDateRange.to ? (
                        <>
                          {filters.createdDateRange.from.toLocaleDateString()} -{" "}
                          {filters.createdDateRange.to.toLocaleDateString()}
                        </>
                      ) : (
                        filters.createdDateRange.from.toLocaleDateString()
                      )
                    ) : (
                      <span>Pick a date range</span>
                    )}
                  </Button>
                </PopoverTrigger>
                <PopoverContent className="w-auto p-0" align="start">
                  <CalendarComponent
                    initialFocus
                    mode="range"
                    defaultMonth={filters.createdDateRange.from}
                    selected={{
                      from: filters.createdDateRange.from,
                      to: filters.createdDateRange.to
                    }}
                    onSelect={(range) => {
                      updateFilters({
                        createdDateRange: {
                          from: range?.from,
                          to: range?.to
                        }
                      })
                    }}
                    numberOfMonths={2}
                  />
                </PopoverContent>
              </Popover>
              {(filters.createdDateRange.from || filters.createdDateRange.to) && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => updateFilters({ createdDateRange: {} })}
                >
                  <X className="h-3 w-3" />
                </Button>
              )}
            </div>
          </div>

          {/* Actions */}
          <div className="flex justify-between pt-4 border-t">
            <div className="text-sm text-gray-600">
              Showing {filteredCount} of {taskCount} tasks
            </div>
            <Button onClick={onReset} variant="outline" size="sm">
              Reset All Filters
            </Button>
          </div>
        </CardContent>
      )}
    </Card>
  )
}