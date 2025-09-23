"use client"

import { useState, useEffect } from 'react'
import {
  X,
  Edit,
  Copy,
  Trash2,
  Clock,
  Calendar,
  User,
  Flag,
  Tag,
  MessageSquare,
  Paperclip,
  GitBranch,
  Activity,
  CheckSquare,
  Plus,
  Save,
  RotateCcw,
  ExternalLink
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { cn } from '@/lib/utils'
import { Task } from './KanbanBoard'

interface TaskDetailsProps {
  task: Task | null
  onClose: () => void
  onTaskUpdate?: (task: Task) => void
  onTaskDelete?: (taskId: string) => void
  onTaskDuplicate?: (task: Task) => void
  onAddComment?: (taskId: string, comment: string) => void
  onAddAttachment?: (taskId: string, file: File) => void
  onCreateSubtask?: (taskId: string, subtaskTitle: string) => void
  className?: string
}

interface Comment {
  id: string
  author: string
  content: string
  timestamp: string
  edited?: boolean
}

interface Attachment {
  id: string
  name: string
  size: number
  type: string
  uploadedBy: string
  uploadedAt: string
  url: string
}

interface Subtask {
  id: string
  title: string
  completed: boolean
  assignee?: string
  dueDate?: string
}

const priorityOptions = [
  { value: 'low', label: 'Low', color: 'text-green-600' },
  { value: 'medium', label: 'Medium', color: 'text-yellow-600' },
  { value: 'high', label: 'High', color: 'text-orange-600' },
  { value: 'urgent', label: 'Urgent', color: 'text-red-600' }
]

const statusOptions = [
  { value: 'backlog', label: 'Backlog', color: 'text-gray-600' },
  { value: 'todo', label: 'To Do', color: 'text-blue-600' },
  { value: 'in_progress', label: 'In Progress', color: 'text-yellow-600' },
  { value: 'review', label: 'Review', color: 'text-purple-600' },
  { value: 'done', label: 'Done', color: 'text-green-600' }
]

export function TaskDetails({
  task,
  onClose,
  onTaskUpdate,
  onTaskDelete,
  onTaskDuplicate,
  onAddComment,
  onAddAttachment,
  onCreateSubtask,
  className
}: TaskDetailsProps) {
  const [isEditing, setIsEditing] = useState(false)
  const [editedTask, setEditedTask] = useState<Task | null>(null)
  const [newComment, setNewComment] = useState('')
  const [newSubtask, setNewSubtask] = useState('')
  const [activeTab, setActiveTab] = useState('overview')

  // Mock data - in real app, these would come from props or API
  const [comments] = useState<Comment[]>([
    {
      id: '1',
      author: 'John Doe',
      content: 'Started working on this task. Will need to coordinate with the backend team.',
      timestamp: '2024-01-15T10:30:00Z'
    },
    {
      id: '2',
      author: 'Jane Smith',
      content: 'Added the initial wireframes to the attachments.',
      timestamp: '2024-01-15T14:20:00Z'
    }
  ])

  const [attachments] = useState<Attachment[]>([
    {
      id: '1',
      name: 'wireframes.pdf',
      size: 2048000,
      type: 'application/pdf',
      uploadedBy: 'Jane Smith',
      uploadedAt: '2024-01-15T14:20:00Z',
      url: '#'
    },
    {
      id: '2',
      name: 'requirements.docx',
      size: 1024000,
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      uploadedBy: 'John Doe',
      uploadedAt: '2024-01-14T09:15:00Z',
      url: '#'
    }
  ])

  const [subtasks] = useState<Subtask[]>([
    {
      id: '1',
      title: 'Design initial wireframes',
      completed: true,
      assignee: 'Jane Smith',
      dueDate: '2024-01-15T00:00:00Z'
    },
    {
      id: '2',
      title: 'Implement component structure',
      completed: false,
      assignee: 'John Doe',
      dueDate: '2024-01-18T00:00:00Z'
    },
    {
      id: '3',
      title: 'Add drag and drop functionality',
      completed: false,
      assignee: 'John Doe'
    }
  ])

  useEffect(() => {
    setEditedTask(task)
    setIsEditing(false)
  }, [task])

  if (!task) {
    return (
      <Card className={cn("w-full h-full", className)}>
        <CardContent className="flex items-center justify-center h-64">
          <div className="text-center text-gray-500">
            <CheckSquare className="h-12 w-12 mx-auto mb-4 opacity-50" />
            <p>Select a task to view details</p>
          </div>
        </CardContent>
      </Card>
    )
  }

  const handleSave = () => {
    if (editedTask && onTaskUpdate) {
      onTaskUpdate(editedTask)
      setIsEditing(false)
    }
  }

  const handleCancel = () => {
    setEditedTask(task)
    setIsEditing(false)
  }

  const handleAddComment = () => {
    if (newComment.trim() && onAddComment) {
      onAddComment(task.id, newComment.trim())
      setNewComment('')
    }
  }

  const handleAddSubtask = () => {
    if (newSubtask.trim() && onCreateSubtask) {
      onCreateSubtask(task.id, newSubtask.trim())
      setNewSubtask('')
    }
  }

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes'
    const k = 1024
    const sizes = ['Bytes', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
  }

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  }

  const getInitials = (name: string) => {
    return name
      .split(' ')
      .map(n => n[0])
      .join('')
      .toUpperCase()
      .slice(0, 2)
  }

  const completedSubtasks = subtasks.filter(st => st.completed).length
  const totalSubtasks = subtasks.length
  const completionPercentage = totalSubtasks > 0 ? (completedSubtasks / totalSubtasks) * 100 : 0

  return (
    <Card className={cn("w-full h-full flex flex-col", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            {isEditing ? (
              <Input
                value={editedTask?.title || ''}
                onChange={(e) => setEditedTask(prev => prev ? { ...prev, title: e.target.value } : null)}
                className="text-lg font-semibold mb-2"
                placeholder="Task title"
              />
            ) : (
              <CardTitle className="text-lg mb-2">{task.title}</CardTitle>
            )}

            <div className="flex items-center space-x-2 text-sm text-gray-600">
              <span>#{task.id.slice(-8)}</span>
              <span>•</span>
              <span>Created {formatDate(task.createdAt)}</span>
              <span>•</span>
              <span>Updated {formatDate(task.updatedAt)}</span>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            {isEditing ? (
              <>
                <Button size="sm" onClick={handleSave}>
                  <Save className="h-4 w-4 mr-2" />
                  Save
                </Button>
                <Button size="sm" variant="outline" onClick={handleCancel}>
                  <RotateCcw className="h-4 w-4 mr-2" />
                  Cancel
                </Button>
              </>
            ) : (
              <>
                <Button size="sm" variant="outline" onClick={() => setIsEditing(true)}>
                  <Edit className="h-4 w-4 mr-2" />
                  Edit
                </Button>
                <Button size="sm" variant="outline" onClick={() => onTaskDuplicate?.(task)}>
                  <Copy className="h-4 w-4 mr-2" />
                  Duplicate
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onTaskDelete?.(task.id)}
                  className="text-red-600 hover:text-red-700"
                >
                  <Trash2 className="h-4 w-4 mr-2" />
                  Delete
                </Button>
              </>
            )}
            <Button size="sm" variant="ghost" onClick={onClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent className="flex-1 overflow-hidden">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="h-full flex flex-col">
          <TabsList className="grid w-full grid-cols-5">
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="subtasks">
              Subtasks ({completedSubtasks}/{totalSubtasks})
            </TabsTrigger>
            <TabsTrigger value="comments">
              Comments ({comments.length})
            </TabsTrigger>
            <TabsTrigger value="attachments">
              Files ({attachments.length})
            </TabsTrigger>
            <TabsTrigger value="activity">Activity</TabsTrigger>
          </TabsList>

          <div className="flex-1 overflow-hidden mt-4">
            <TabsContent value="overview" className="h-full overflow-y-auto">
              <div className="space-y-6">
                {/* Description */}
                <div>
                  <Label className="text-sm font-medium">Description</Label>
                  {isEditing ? (
                    <Textarea
                      value={editedTask?.description || ''}
                      onChange={(e) => setEditedTask(prev => prev ? { ...prev, description: e.target.value } : null)}
                      placeholder="Add a description..."
                      className="mt-2 min-h-20"
                    />
                  ) : (
                    <p className="mt-2 text-sm text-gray-700 whitespace-pre-wrap">
                      {task.description || 'No description provided.'}
                    </p>
                  )}
                </div>

                {/* Key Details */}
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label className="text-sm font-medium">Status</Label>
                    {isEditing ? (
                      <Select
                        value={editedTask?.status}
                        onValueChange={(value) => setEditedTask(prev => prev ? { ...prev, status: value as Task['status'] } : null)}
                      >
                        <SelectTrigger className="mt-2">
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
                    ) : (
                      <Badge variant="outline" className="mt-2">
                        {statusOptions.find(s => s.value === task.status)?.label}
                      </Badge>
                    )}
                  </div>

                  <div>
                    <Label className="text-sm font-medium">Priority</Label>
                    {isEditing ? (
                      <Select
                        value={editedTask?.priority}
                        onValueChange={(value) => setEditedTask(prev => prev ? { ...prev, priority: value as Task['priority'] } : null)}
                      >
                        <SelectTrigger className="mt-2">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {priorityOptions.map((option) => (
                            <SelectItem key={option.value} value={option.value}>
                              <span className={option.color}>{option.label}</span>
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    ) : (
                      <Badge variant="outline" className="mt-2">
                        <Flag className="h-3 w-3 mr-1" />
                        {priorityOptions.find(p => p.value === task.priority)?.label}
                      </Badge>
                    )}
                  </div>

                  <div>
                    <Label className="text-sm font-medium">Assignee</Label>
                    <div className="flex items-center space-x-2 mt-2">
                      {task.assignee ? (
                        <>
                          <Avatar className="h-6 w-6">
                            <AvatarImage src={`/avatars/${task.assignee}.jpg`} />
                            <AvatarFallback className="text-xs">
                              {getInitials(task.assignee)}
                            </AvatarFallback>
                          </Avatar>
                          <span className="text-sm">{task.assignee}</span>
                        </>
                      ) : (
                        <span className="text-sm text-gray-500">Unassigned</span>
                      )}
                    </div>
                  </div>

                  <div>
                    <Label className="text-sm font-medium">Due Date</Label>
                    {isEditing ? (
                      <Input
                        type="date"
                        value={editedTask?.dueDate?.split('T')[0] || ''}
                        onChange={(e) => setEditedTask(prev => prev ? {
                          ...prev,
                          dueDate: e.target.value ? new Date(e.target.value).toISOString() : undefined
                        } : null)}
                        className="mt-2"
                      />
                    ) : (
                      <div className="flex items-center space-x-2 mt-2">
                        <Calendar className="h-4 w-4 text-gray-500" />
                        <span className="text-sm">
                          {task.dueDate ? formatDate(task.dueDate) : 'No due date'}
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Time Tracking */}
                <div>
                  <Label className="text-sm font-medium">Time Tracking</Label>
                  <div className="grid grid-cols-2 gap-4 mt-2">
                    <div>
                      <Label className="text-xs text-gray-600">Estimated Hours</Label>
                      {isEditing ? (
                        <Input
                          type="number"
                          value={editedTask?.estimatedHours || ''}
                          onChange={(e) => setEditedTask(prev => prev ? {
                            ...prev,
                            estimatedHours: e.target.value ? Number(e.target.value) : undefined
                          } : null)}
                          placeholder="0"
                          className="mt-1"
                        />
                      ) : (
                        <p className="text-sm mt-1">{task.estimatedHours || 0}h</p>
                      )}
                    </div>
                    <div>
                      <Label className="text-xs text-gray-600">Actual Hours</Label>
                      <p className="text-sm mt-1">{task.actualHours || 0}h</p>
                    </div>
                  </div>
                  {task.estimatedHours && task.actualHours && (
                    <div className="mt-2">
                      <Progress
                        value={Math.min((task.actualHours / task.estimatedHours) * 100, 100)}
                        className="h-2"
                      />
                      <p className="text-xs text-gray-600 mt-1">
                        {((task.actualHours / task.estimatedHours) * 100).toFixed(0)}% of estimate
                      </p>
                    </div>
                  )}
                </div>

                {/* Labels */}
                <div>
                  <Label className="text-sm font-medium">Labels</Label>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {task.labels.map((label) => (
                      <Badge key={label} variant="secondary">
                        <Tag className="h-3 w-3 mr-1" />
                        {label}
                      </Badge>
                    ))}
                    {task.labels.length === 0 && (
                      <span className="text-sm text-gray-500">No labels</span>
                    )}
                  </div>
                </div>

                {/* Dependencies */}
                {task.dependencies.length > 0 && (
                  <div>
                    <Label className="text-sm font-medium">Dependencies</Label>
                    <div className="space-y-2 mt-2">
                      {task.dependencies.map((depId) => (
                        <div key={depId} className="flex items-center space-x-2 p-2 bg-gray-50 rounded">
                          <GitBranch className="h-4 w-4 text-gray-500" />
                          <span className="text-sm">#{depId}</span>
                          <Button size="sm" variant="ghost" className="h-6 w-6 p-0">
                            <ExternalLink className="h-3 w-3" />
                          </Button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </TabsContent>

            <TabsContent value="subtasks" className="h-full overflow-y-auto">
              <div className="space-y-4">
                {/* Progress */}
                <div className="p-4 bg-gray-50 rounded-lg">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm font-medium">Progress</span>
                    <span className="text-sm text-gray-600">
                      {completedSubtasks} of {totalSubtasks} completed
                    </span>
                  </div>
                  <Progress value={completionPercentage} className="h-2" />
                </div>

                {/* Add new subtask */}
                <div className="flex space-x-2">
                  <Input
                    placeholder="Add a subtask..."
                    value={newSubtask}
                    onChange={(e) => setNewSubtask(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && handleAddSubtask()}
                  />
                  <Button onClick={handleAddSubtask} disabled={!newSubtask.trim()}>
                    <Plus className="h-4 w-4" />
                  </Button>
                </div>

                {/* Subtask list */}
                <div className="space-y-2">
                  {subtasks.map((subtask) => (
                    <div
                      key={subtask.id}
                      className="flex items-center space-x-3 p-3 border rounded-lg"
                    >
                      <input
                        type="checkbox"
                        checked={subtask.completed}
                        onChange={() => {/* Handle subtask toggle */}}
                        className="rounded"
                      />
                      <span className={cn(
                        "flex-1 text-sm",
                        subtask.completed && "line-through text-gray-500"
                      )}>
                        {subtask.title}
                      </span>
                      {subtask.assignee && (
                        <div className="flex items-center space-x-1">
                          <Avatar className="h-5 w-5">
                            <AvatarFallback className="text-xs">
                              {getInitials(subtask.assignee)}
                            </AvatarFallback>
                          </Avatar>
                        </div>
                      )}
                      {subtask.dueDate && (
                        <span className="text-xs text-gray-500">
                          {formatDate(subtask.dueDate)}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </TabsContent>

            <TabsContent value="comments" className="h-full overflow-y-auto">
              <div className="space-y-4">
                {/* Add comment */}
                <div className="space-y-2">
                  <Textarea
                    placeholder="Add a comment..."
                    value={newComment}
                    onChange={(e) => setNewComment(e.target.value)}
                    className="min-h-20"
                  />
                  <Button onClick={handleAddComment} disabled={!newComment.trim()}>
                    <MessageSquare className="h-4 w-4 mr-2" />
                    Add Comment
                  </Button>
                </div>

                <Separator />

                {/* Comments list */}
                <div className="space-y-4">
                  {comments.map((comment) => (
                    <div key={comment.id} className="flex space-x-3">
                      <Avatar className="h-8 w-8">
                        <AvatarFallback className="text-sm">
                          {getInitials(comment.author)}
                        </AvatarFallback>
                      </Avatar>
                      <div className="flex-1 space-y-1">
                        <div className="flex items-center space-x-2">
                          <span className="text-sm font-medium">{comment.author}</span>
                          <span className="text-xs text-gray-500">
                            {formatDate(comment.timestamp)}
                          </span>
                          {comment.edited && (
                            <span className="text-xs text-gray-400">(edited)</span>
                          )}
                        </div>
                        <p className="text-sm text-gray-700 whitespace-pre-wrap">
                          {comment.content}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </TabsContent>

            <TabsContent value="attachments" className="h-full overflow-y-auto">
              <div className="space-y-4">
                {/* Upload area */}
                <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center">
                  <Paperclip className="h-8 w-8 text-gray-400 mx-auto mb-2" />
                  <p className="text-sm text-gray-600 mb-2">
                    Drag and drop files here, or click to browse
                  </p>
                  <Button size="sm" variant="outline">
                    Choose Files
                  </Button>
                </div>

                {/* Attachments list */}
                <div className="space-y-3">
                  {attachments.map((attachment) => (
                    <div
                      key={attachment.id}
                      className="flex items-center space-x-3 p-3 border rounded-lg hover:bg-gray-50"
                    >
                      <Paperclip className="h-4 w-4 text-gray-500" />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate">{attachment.name}</p>
                        <p className="text-xs text-gray-500">
                          {formatFileSize(attachment.size)} •
                          Uploaded by {attachment.uploadedBy} •
                          {formatDate(attachment.uploadedAt)}
                        </p>
                      </div>
                      <Button size="sm" variant="ghost">
                        <ExternalLink className="h-4 w-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            </TabsContent>

            <TabsContent value="activity" className="h-full overflow-y-auto">
              <div className="space-y-4">
                <div className="flex items-center space-x-2 text-sm text-gray-600">
                  <Activity className="h-4 w-4" />
                  <span>Activity timeline coming soon...</span>
                </div>
              </div>
            </TabsContent>
          </div>
        </Tabs>
      </CardContent>
    </Card>
  )
}