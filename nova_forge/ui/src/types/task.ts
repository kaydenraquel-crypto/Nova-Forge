export type TaskStatus = 'todo' | 'in_progress' | 'in_review' | 'done'

export type TaskPriority = 'low' | 'medium' | 'high' | 'urgent'

export interface Subtask {
  id: string
  title: string
  completed: boolean
}

export interface TaskAttachment {
  id: string
  name: string
  url: string
  type: string
  size?: number
  uploadedAt?: string
}

export interface TaskComment {
  id: string
  authorId: string
  authorName: string
  content: string
  createdAt: string
  updatedAt?: string
}

export interface Task {
  id: string
  title: string
  description?: string
  status: TaskStatus
  priority: TaskPriority
  assigneeId?: string
  assigneeName?: string
  labels: string[]
  estimatedHours?: number
  actualHours?: number
  dueDate?: string
  createdAt: string
  updatedAt: string
  dependencies: string[]
  subtasks: Subtask[]
  attachments: TaskAttachment[]
  comments: TaskComment[]
}

export interface TaskColumn {
  id: TaskStatus
  title: string
  color: string
  limit?: number
}

export interface TaskFilters {
  search: string
  status: TaskStatus[]
  priority: TaskPriority[]
  assignees: string[]
  labels: string[]
  dateRange: {
    start?: string
    end?: string
  }
  booleanFilters: {
    overdue: boolean
    unassigned: boolean
    hasDependencies: boolean
    hasSubtasks: boolean
    hasAttachments: boolean
    hasComments: boolean
  }
}

export interface PartialTaskFilters {
  search?: string
  status?: TaskStatus[]
  priority?: TaskPriority[]
  assignees?: string[]
  labels?: string[]
  dateRange?: {
    start?: string
    end?: string
  }
  booleanFilters?: Partial<TaskFilters['booleanFilters']>
}

export interface TaskStatistics {
  total: number
  byStatus: Record<TaskStatus, number>
  byPriority: Record<TaskPriority, number>
  overdue: number
  unassigned: number
  averageProgress: number
}

export interface TaskFormData {
  title: string
  description: string
  priority: TaskPriority
  assigneeId?: string
  labels: string[]
  estimatedHours?: number
  dueDate?: string
  dependencies: string[]
}

// Kanban Board types
export interface KanbanColumn {
  id: string
  title: string
  status: TaskStatus
  color: string
  limit?: number
  tasks: Task[]
}

export interface DragDropResult {
  draggedId: string
  sourceColumnId: string
  destinationColumnId: string
  sourceIndex: number
  destinationIndex: number
}

// Task management action types
export type TaskAction =
  | { type: 'CREATE_TASK'; task: Task }
  | { type: 'UPDATE_TASK'; id: string; updates: Partial<Task> }
  | { type: 'DELETE_TASK'; id: string }
  | { type: 'MOVE_TASK'; id: string; status: TaskStatus; position?: number }
  | { type: 'ADD_DEPENDENCY'; taskId: string; dependsOnId: string }
  | { type: 'REMOVE_DEPENDENCY'; taskId: string; dependsOnId: string }
  | { type: 'BULK_UPDATE'; updates: { id: string; updates: Partial<Task> }[] }

// Task validation types
export interface TaskValidationError {
  field: string
  message: string
}

export interface TaskValidationResult {
  isValid: boolean
  errors: TaskValidationError[]
}