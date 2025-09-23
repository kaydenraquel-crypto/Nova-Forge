"use client"

import { useState } from 'react'
import {
  Calendar,
  Clock,
  User,
  MessageSquare,
  Paperclip,
  Flag,
  MoreHorizontal,
  CheckSquare,
  AlertTriangle,
  Target,
  GitBranch
} from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { cn } from '@/lib/utils'
import { Task } from './KanbanBoard'

interface TaskCardProps {
  task: Task
  onTaskClick?: (task: Task) => void
  onTaskEdit?: (task: Task) => void
  onTaskDelete?: (taskId: string) => void
  onTaskDuplicate?: (task: Task) => void
  onAssigneeChange?: (taskId: string, assignee: string) => void
  onPriorityChange?: (taskId: string, priority: Task['priority']) => void
  onStatusChange?: (taskId: string, status: Task['status']) => void
  compact?: boolean
  showActions?: boolean
  className?: string
}

const priorityConfig = {
  low: { color: 'bg-green-100 text-green-800 border-green-200', icon: '↓', label: 'Low' },
  medium: { color: 'bg-yellow-100 text-yellow-800 border-yellow-200', icon: '→', label: 'Medium' },
  high: { color: 'bg-orange-100 text-orange-800 border-orange-200', icon: '↑', label: 'High' },
  urgent: { color: 'bg-red-100 text-red-800 border-red-200', icon: '⚠', label: 'Urgent' }
}

const statusConfig = {
  backlog: { color: 'bg-gray-100 text-gray-800', label: 'Backlog' },
  todo: { color: 'bg-blue-100 text-blue-800', label: 'To Do' },
  in_progress: { color: 'bg-yellow-100 text-yellow-800', label: 'In Progress' },
  review: { color: 'bg-purple-100 text-purple-800', label: 'Review' },
  done: { color: 'bg-green-100 text-green-800', label: 'Done' }
}

export function TaskCard({
  task,
  onTaskClick,
  onTaskEdit,
  onTaskDelete,
  onTaskDuplicate,
  onAssigneeChange,
  onPriorityChange,
  onStatusChange,
  compact = false,
  showActions = true,
  className
}: TaskCardProps) {
  const [isHovered, setIsHovered] = useState(false)
  const [isMenuOpen, setIsMenuOpen] = useState(false)

  const handleCardClick = (e: React.MouseEvent) => {
    e.stopPropagation()
    onTaskClick?.(task)
  }

  const formatDueDate = (dateString: string) => {
    const date = new Date(dateString)
    const now = new Date()
    const diffTime = date.getTime() - now.getTime()
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24))

    if (diffDays < 0) return { text: `${Math.abs(diffDays)}d overdue`, color: 'text-red-600', urgent: true }
    if (diffDays === 0) return { text: 'Due today', color: 'text-orange-600', urgent: true }
    if (diffDays === 1) return { text: 'Due tomorrow', color: 'text-yellow-600', urgent: false }
    if (diffDays <= 7) return { text: `${diffDays}d left`, color: 'text-blue-600', urgent: false }
    return { text: date.toLocaleDateString(), color: 'text-gray-600', urgent: false }
  }

  const formatTimeLogged = () => {
    if (!task.actualHours && !task.estimatedHours) return null

    const estimated = task.estimatedHours || 0
    const actual = task.actualHours || 0

    if (estimated === 0) return `${actual}h logged`
    if (actual === 0) return `${estimated}h estimated`

    const percentage = (actual / estimated) * 100
    const status = percentage > 110 ? 'over' : percentage < 50 ? 'under' : 'on-track'

    return {
      text: `${actual}h / ${estimated}h`,
      percentage,
      status
    }
  }

  const getInitials = (name: string) => {
    return name
      .split(' ')
      .map(n => n[0])
      .join('')
      .toUpperCase()
      .slice(0, 2)
  }

  const dueDateInfo = task.dueDate ? formatDueDate(task.dueDate) : null
  const timeInfo = formatTimeLogged()
  const priorityInfo = priorityConfig[task.priority]
  const statusInfo = statusConfig[task.status]

  const completionPercentage = task.subtasks?.total
    ? (task.subtasks.completed / task.subtasks.total) * 100
    : 0

  return (
    <Card
      className={cn(
        "cursor-pointer transition-all hover:shadow-md group border-l-4",
        task.priority === 'urgent' && "border-l-red-500",
        task.priority === 'high' && "border-l-orange-500",
        task.priority === 'medium' && "border-l-yellow-500",
        task.priority === 'low' && "border-l-green-500",
        dueDateInfo?.urgent && "ring-1 ring-red-200",
        className
      )}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onClick={handleCardClick}
    >
      <CardContent className={cn("p-4", compact && "p-3")}>
        {/* Header */}
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center space-x-2 flex-1 min-w-0">
            <Badge
              variant="outline"
              className={cn("text-xs px-2 py-0.5 border", priorityInfo.color)}
            >
              <Flag className="h-3 w-3 mr-1" />
              {priorityInfo.icon} {priorityInfo.label}
            </Badge>

            <Badge variant="outline" className={cn("text-xs", statusInfo.color)}>
              {statusInfo.label}
            </Badge>

            <span className="text-xs text-gray-500 font-mono">#{task.id.slice(-6)}</span>
          </div>

          {showActions && (
            <div className={cn(
              "opacity-0 group-hover:opacity-100 transition-opacity",
              (isHovered || isMenuOpen) && "opacity-100"
            )}>
              <DropdownMenu open={isMenuOpen} onOpenChange={setIsMenuOpen}>
                <DropdownMenuTrigger asChild>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-6 w-6 p-0"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <MoreHorizontal className="h-3 w-3" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-48">
                  <DropdownMenuItem onClick={() => onTaskEdit?.(task)}>
                    Edit Task
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => onTaskDuplicate?.(task)}>
                    Duplicate Task
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={() => onPriorityChange?.(task.id, 'urgent')}>
                    Set Urgent Priority
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={() => onStatusChange?.(task.id, 'in_progress')}>
                    Move to In Progress
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    onClick={() => onTaskDelete?.(task.id)}
                    className="text-red-600"
                  >
                    Delete Task
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          )}
        </div>

        {/* Title and Description */}
        <div className="mb-3">
          <h3 className={cn(
            "font-medium mb-1 line-clamp-2",
            compact ? "text-sm" : "text-base"
          )}>
            {task.title}
          </h3>

          {!compact && task.description && (
            <p className="text-sm text-gray-600 line-clamp-2 mb-2">
              {task.description}
            </p>
          )}
        </div>

        {/* Labels */}
        {task.labels.length > 0 && (
          <div className="flex flex-wrap gap-1 mb-3">
            {task.labels.slice(0, compact ? 2 : 4).map((label) => (
              <Badge key={label} variant="secondary" className="text-xs px-2 py-0.5">
                {label}
              </Badge>
            ))}
            {task.labels.length > (compact ? 2 : 4) && (
              <Badge variant="secondary" className="text-xs px-2 py-0.5">
                +{task.labels.length - (compact ? 2 : 4)}
              </Badge>
            )}
          </div>
        )}

        {/* Progress indicators */}
        {!compact && (
          <div className="space-y-2 mb-3">
            {/* Subtasks progress */}
            {task.subtasks && task.subtasks.total > 0 && (
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center space-x-1">
                    <CheckSquare className="h-3 w-3 text-gray-500" />
                    <span className="text-gray-600">Subtasks</span>
                  </div>
                  <span className="font-medium">
                    {task.subtasks.completed}/{task.subtasks.total}
                  </span>
                </div>
                <Progress value={completionPercentage} className="h-1" />
              </div>
            )}

            {/* Time tracking */}
            {timeInfo && typeof timeInfo === 'object' && (
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center space-x-1">
                    <Clock className="h-3 w-3 text-gray-500" />
                    <span className="text-gray-600">Time</span>
                  </div>
                  <span className={cn(
                    "font-medium",
                    timeInfo.status === 'over' ? "text-red-600" :
                    timeInfo.status === 'under' ? "text-yellow-600" : "text-green-600"
                  )}>
                    {timeInfo.text}
                  </span>
                </div>
                <Progress
                  value={Math.min(timeInfo.percentage, 100)}
                  className={cn(
                    "h-1",
                    timeInfo.status === 'over' && "[&>div]:bg-red-500"
                  )}
                />
              </div>
            )}
          </div>
        )}

        {/* Dependencies indicator */}
        {task.dependencies.length > 0 && (
          <div className="flex items-center space-x-1 mb-3 text-xs text-amber-600">
            <GitBranch className="h-3 w-3" />
            <span>Blocked by {task.dependencies.length} task{task.dependencies.length > 1 ? 's' : ''}</span>
          </div>
        )}

        {/* Footer */}
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            {/* Assignee */}
            {task.assignee && (
              <div className="flex items-center space-x-1">
                <Avatar className="h-5 w-5">
                  <AvatarImage src={`/avatars/${task.assignee}.jpg`} />
                  <AvatarFallback className="text-xs">
                    {getInitials(task.assignee)}
                  </AvatarFallback>
                </Avatar>
                {!compact && (
                  <span className="text-xs text-gray-600">{task.assignee}</span>
                )}
              </div>
            )}

            {/* Due date */}
            {dueDateInfo && (
              <div className="flex items-center space-x-1">
                <Calendar className="h-3 w-3 text-gray-500" />
                <span className={cn("text-xs font-medium", dueDateInfo.color)}>
                  {dueDateInfo.text}
                </span>
                {dueDateInfo.urgent && (
                  <AlertTriangle className="h-3 w-3 text-red-500" />
                )}
              </div>
            )}
          </div>

          {/* Metadata counts */}
          <div className="flex items-center space-x-2 text-xs text-gray-500">
            {task.comments > 0 && (
              <div className="flex items-center space-x-1">
                <MessageSquare className="h-3 w-3" />
                <span>{task.comments}</span>
              </div>
            )}

            {task.attachments > 0 && (
              <div className="flex items-center space-x-1">
                <Paperclip className="h-3 w-3" />
                <span>{task.attachments}</span>
              </div>
            )}

            {task.dependencies.length > 0 && (
              <div className="flex items-center space-x-1">
                <Target className="h-3 w-3" />
                <span>{task.dependencies.length}</span>
              </div>
            )}
          </div>
        </div>

        {/* Time logged (compact view) */}
        {compact && timeInfo && typeof timeInfo === 'string' && (
          <div className="mt-2 pt-2 border-t text-xs text-gray-600">
            <Clock className="h-3 w-3 inline mr-1" />
            {timeInfo}
          </div>
        )}
      </CardContent>
    </Card>
  )
}