"use client"

import { useState, useEffect } from 'react'
import { CalendarIcon, Plus, X, User, Flag, Tag, Clock, Target } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Calendar } from '@/components/ui/calendar'
import { cn } from '@/lib/utils'
import { Task } from './KanbanBoard'

interface TaskFormProps {
  task?: Task | null
  isOpen: boolean
  onClose: () => void
  onSubmit: (task: Omit<Task, 'id' | 'createdAt' | 'updatedAt'>) => void
  onUpdate?: (task: Task) => void
  defaultStatus?: Task['status']
  availableAssignees?: string[]
  availableLabels?: string[]
  className?: string
}

interface TaskFormData {
  title: string
  description: string
  status: Task['status']
  priority: Task['priority']
  assignee?: string
  reporter?: string
  labels: string[]
  dueDate?: Date
  estimatedHours?: number
  dependencies: string[]
}

const priorityOptions = [
  { value: 'low', label: 'Low', color: 'text-green-600', icon: '↓' },
  { value: 'medium', label: 'Medium', color: 'text-yellow-600', icon: '→' },
  { value: 'high', label: 'High', color: 'text-orange-600', icon: '↑' },
  { value: 'urgent', label: 'Urgent', color: 'text-red-600', icon: '⚠' }
] as const

const statusOptions = [
  { value: 'backlog', label: 'Backlog', color: 'text-gray-600' },
  { value: 'todo', label: 'To Do', color: 'text-blue-600' },
  { value: 'in_progress', label: 'In Progress', color: 'text-yellow-600' },
  { value: 'review', label: 'Review', color: 'text-purple-600' },
  { value: 'done', label: 'Done', color: 'text-green-600' }
] as const

const defaultAssignees = [
  'John Doe',
  'Jane Smith',
  'Alice Johnson',
  'Bob Wilson',
  'Charlie Brown'
]

const defaultLabels = [
  'Frontend',
  'Backend',
  'UI/UX',
  'Bug',
  'Feature',
  'Enhancement',
  'Documentation',
  'Testing',
  'Performance',
  'Security'
]

export function TaskForm({
  task,
  isOpen,
  onClose,
  onSubmit,
  onUpdate,
  defaultStatus = 'todo',
  availableAssignees = defaultAssignees,
  availableLabels = defaultLabels,
  className
}: TaskFormProps) {
  const [formData, setFormData] = useState<TaskFormData>({
    title: '',
    description: '',
    status: defaultStatus,
    priority: 'medium',
    assignee: undefined,
    reporter: 'Current User',
    labels: [],
    dueDate: undefined,
    estimatedHours: undefined,
    dependencies: []
  })

  const [errors, setErrors] = useState<Partial<Record<keyof TaskFormData, string>>>({})
  const [newLabel, setNewLabel] = useState('')
  const [newDependency, setNewDependency] = useState('')
  const [calendarOpen, setCalendarOpen] = useState(false)

  const isEditing = !!task

  // Initialize form data when task changes
  useEffect(() => {
    if (task) {
      setFormData({
        title: task.title,
        description: task.description,
        status: task.status,
        priority: task.priority,
        assignee: task.assignee,
        reporter: task.reporter,
        labels: task.labels,
        dueDate: task.dueDate ? new Date(task.dueDate) : undefined,
        estimatedHours: task.estimatedHours,
        dependencies: task.dependencies
      })
    } else {
      setFormData({
        title: '',
        description: '',
        status: defaultStatus,
        priority: 'medium',
        assignee: undefined,
        reporter: 'Current User',
        labels: [],
        dueDate: undefined,
        estimatedHours: undefined,
        dependencies: []
      })
    }
    setErrors({})
  }, [task, defaultStatus])

  const validateForm = (): boolean => {
    const newErrors: Partial<Record<keyof TaskFormData, string>> = {}

    if (!formData.title.trim()) {
      newErrors.title = 'Title is required'
    }

    if (formData.title.length > 100) {
      newErrors.title = 'Title must be less than 100 characters'
    }

    if (formData.description.length > 1000) {
      newErrors.description = 'Description must be less than 1000 characters'
    }

    if (formData.estimatedHours && (formData.estimatedHours < 0 || formData.estimatedHours > 1000)) {
      newErrors.estimatedHours = 'Estimated hours must be between 0 and 1000'
    }

    setErrors(newErrors)
    return Object.keys(newErrors).length === 0
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()

    if (!validateForm()) {
      return
    }

    const taskData = {
      ...formData,
      dueDate: formData.dueDate?.toISOString(),
      attachments: 0,
      comments: 0,
      subtasks: { total: 0, completed: 0 },
      actualHours: task?.actualHours || 0,
      metadata: task?.metadata || {}
    }

    if (isEditing && task && onUpdate) {
      onUpdate({
        ...task,
        ...taskData,
        updatedAt: new Date().toISOString()
      })
    } else {
      onSubmit(taskData)
    }

    onClose()
  }

  const handleAddLabel = () => {
    if (newLabel.trim() && !formData.labels.includes(newLabel.trim())) {
      setFormData(prev => ({
        ...prev,
        labels: [...prev.labels, newLabel.trim()]
      }))
      setNewLabel('')
    }
  }

  const handleRemoveLabel = (labelToRemove: string) => {
    setFormData(prev => ({
      ...prev,
      labels: prev.labels.filter(label => label !== labelToRemove)
    }))
  }

  const handleAddDependency = () => {
    if (newDependency.trim() && !formData.dependencies.includes(newDependency.trim())) {
      setFormData(prev => ({
        ...prev,
        dependencies: [...prev.dependencies, newDependency.trim()]
      }))
      setNewDependency('')
    }
  }

  const handleRemoveDependency = (depToRemove: string) => {
    setFormData(prev => ({
      ...prev,
      dependencies: prev.dependencies.filter(dep => dep !== depToRemove)
    }))
  }

  const getInitials = (name: string) => {
    return name
      .split(' ')
      .map(n => n[0])
      .join('')
      .toUpperCase()
      .slice(0, 2)
  }

  if (!isOpen) {
    return null
  }

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <Card className={cn("w-full max-w-2xl max-h-[90vh] overflow-hidden", className)}>
        <CardHeader className="pb-4">
          <div className="flex items-center justify-between">
            <CardTitle>
              {isEditing ? 'Edit Task' : 'Create New Task'}
            </CardTitle>
            <Button variant="ghost" size="sm" onClick={onClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
        </CardHeader>

        <CardContent className="overflow-y-auto">
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Title */}
            <div className="space-y-2">
              <Label htmlFor="title">Title *</Label>
              <Input
                id="title"
                placeholder="Enter task title..."
                value={formData.title}
                onChange={(e) => setFormData(prev => ({ ...prev, title: e.target.value }))}
                className={cn(errors.title && "border-red-500")}
              />
              {errors.title && (
                <p className="text-sm text-red-600">{errors.title}</p>
              )}
            </div>

            {/* Description */}
            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Textarea
                id="description"
                placeholder="Describe the task..."
                value={formData.description}
                onChange={(e) => setFormData(prev => ({ ...prev, description: e.target.value }))}
                className={cn("min-h-20", errors.description && "border-red-500")}
              />
              {errors.description && (
                <p className="text-sm text-red-600">{errors.description}</p>
              )}
            </div>

            {/* Status and Priority */}
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Status</Label>
                <Select
                  value={formData.status}
                  onValueChange={(value) => setFormData(prev => ({ ...prev, status: value as Task['status'] }))}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {statusOptions.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        <span className={option.color}>{option.label}</span>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>Priority</Label>
                <Select
                  value={formData.priority}
                  onValueChange={(value) => setFormData(prev => ({ ...prev, priority: value as Task['priority'] }))}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {priorityOptions.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        <div className="flex items-center space-x-2">
                          <Flag className="h-3 w-3" />
                          <span className={option.color}>
                            {option.icon} {option.label}
                          </span>
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            {/* Assignee and Due Date */}
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label>Assignee</Label>
                <Select
                  value={formData.assignee || ''}
                  onValueChange={(value) => setFormData(prev => ({ ...prev, assignee: value || undefined }))}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Select assignee">
                      {formData.assignee && (
                        <div className="flex items-center space-x-2">
                          <Avatar className="h-5 w-5">
                            <AvatarImage src={`/avatars/${formData.assignee}.jpg`} />
                            <AvatarFallback className="text-xs">
                              {getInitials(formData.assignee)}
                            </AvatarFallback>
                          </Avatar>
                          <span>{formData.assignee}</span>
                        </div>
                      )}
                    </SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">
                      <span className="text-gray-500">Unassigned</span>
                    </SelectItem>
                    {availableAssignees.map((assignee) => (
                      <SelectItem key={assignee} value={assignee}>
                        <div className="flex items-center space-x-2">
                          <Avatar className="h-5 w-5">
                            <AvatarImage src={`/avatars/${assignee}.jpg`} />
                            <AvatarFallback className="text-xs">
                              {getInitials(assignee)}
                            </AvatarFallback>
                          </Avatar>
                          <span>{assignee}</span>
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>Due Date</Label>
                <Popover open={calendarOpen} onOpenChange={setCalendarOpen}>
                  <PopoverTrigger asChild>
                    <Button
                      variant="outline"
                      className={cn(
                        "w-full justify-start text-left font-normal",
                        !formData.dueDate && "text-muted-foreground"
                      )}
                    >
                      <CalendarIcon className="mr-2 h-4 w-4" />
                      {formData.dueDate ? (
                        formData.dueDate.toLocaleDateString()
                      ) : (
                        <span>Pick a date</span>
                      )}
                    </Button>
                  </PopoverTrigger>
                  <PopoverContent className="w-auto p-0" align="start">
                    <Calendar
                      mode="single"
                      selected={formData.dueDate}
                      onSelect={(date) => {
                        setFormData(prev => ({ ...prev, dueDate: date }))
                        setCalendarOpen(false)
                      }}
                      initialFocus
                    />
                  </PopoverContent>
                </Popover>
              </div>
            </div>

            {/* Estimated Hours */}
            <div className="space-y-2">
              <Label htmlFor="estimatedHours">Estimated Hours</Label>
              <div className="relative">
                <Clock className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
                <Input
                  id="estimatedHours"
                  type="number"
                  placeholder="0"
                  min="0"
                  max="1000"
                  step="0.5"
                  value={formData.estimatedHours || ''}
                  onChange={(e) => setFormData(prev => ({
                    ...prev,
                    estimatedHours: e.target.value ? Number(e.target.value) : undefined
                  }))}
                  className={cn("pl-10", errors.estimatedHours && "border-red-500")}
                />
              </div>
              {errors.estimatedHours && (
                <p className="text-sm text-red-600">{errors.estimatedHours}</p>
              )}
            </div>

            {/* Labels */}
            <div className="space-y-2">
              <Label>Labels</Label>
              <div className="space-y-3">
                {/* Add new label */}
                <div className="flex space-x-2">
                  <Input
                    placeholder="Add label..."
                    value={newLabel}
                    onChange={(e) => setNewLabel(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && (e.preventDefault(), handleAddLabel())}
                  />
                  <Button
                    type="button"
                    size="sm"
                    onClick={handleAddLabel}
                    disabled={!newLabel.trim()}
                  >
                    <Plus className="h-4 w-4" />
                  </Button>
                </div>

                {/* Existing labels */}
                <div className="flex flex-wrap gap-2">
                  {formData.labels.map((label) => (
                    <Badge key={label} variant="secondary" className="flex items-center space-x-1">
                      <Tag className="h-3 w-3" />
                      <span>{label}</span>
                      <button
                        type="button"
                        onClick={() => handleRemoveLabel(label)}
                        className="ml-1 hover:text-red-600"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </Badge>
                  ))}
                </div>

                {/* Quick label suggestions */}
                <div className="flex flex-wrap gap-1">
                  {availableLabels
                    .filter(label => !formData.labels.includes(label))
                    .slice(0, 5)
                    .map((label) => (
                      <Button
                        key={label}
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setFormData(prev => ({ ...prev, labels: [...prev.labels, label] }))}
                        className="h-6 text-xs"
                      >
                        + {label}
                      </Button>
                    ))
                  }
                </div>
              </div>
            </div>

            {/* Dependencies */}
            <div className="space-y-2">
              <Label>Dependencies</Label>
              <div className="space-y-3">
                {/* Add new dependency */}
                <div className="flex space-x-2">
                  <Input
                    placeholder="Task ID or title..."
                    value={newDependency}
                    onChange={(e) => setNewDependency(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && (e.preventDefault(), handleAddDependency())}
                  />
                  <Button
                    type="button"
                    size="sm"
                    onClick={handleAddDependency}
                    disabled={!newDependency.trim()}
                  >
                    <Plus className="h-4 w-4" />
                  </Button>
                </div>

                {/* Existing dependencies */}
                {formData.dependencies.length > 0 && (
                  <div className="space-y-2">
                    {formData.dependencies.map((dep) => (
                      <div key={dep} className="flex items-center justify-between p-2 bg-gray-50 rounded">
                        <div className="flex items-center space-x-2">
                          <Target className="h-4 w-4 text-gray-500" />
                          <span className="text-sm">#{dep}</span>
                        </div>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => handleRemoveDependency(dep)}
                          className="h-6 w-6 p-0 text-red-600 hover:text-red-700"
                        >
                          <X className="h-3 w-3" />
                        </Button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Actions */}
            <div className="flex justify-end space-x-2 pt-4 border-t">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit">
                {isEditing ? 'Update Task' : 'Create Task'}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}