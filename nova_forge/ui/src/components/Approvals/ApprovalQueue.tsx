"use client"

import React, { useState, useMemo, useCallback } from 'react'
import {
  Clock,
  AlertCircle,
  CheckCircle,
  XCircle,
  User,
  Calendar,
  MessageSquare,
  ArrowUp,
  ArrowDown,
  Filter,
  Search,
  Eye,
  MoreHorizontal,
  Zap,
  RefreshCw
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { cn } from '@/lib/utils'

export interface ApprovalItem {
  id: string
  title: string
  description: string
  type: 'deployment' | 'code_review' | 'configuration' | 'user_access' | 'budget' | 'security'
  priority: 'low' | 'medium' | 'high' | 'critical'
  status: 'pending' | 'in_review' | 'approved' | 'rejected' | 'escalated'
  requestedBy: {
    id: string
    name: string
    email: string
    avatar?: string
  }
  assignedTo?: {
    id: string
    name: string
    email: string
    avatar?: string
  }
  createdAt: string
  updatedAt: string
  dueDate?: string
  estimatedReviewTime?: number // minutes
  dependencies?: string[]
  tags: string[]
  metadata: {
    environment?: string
    service?: string
    impact?: 'low' | 'medium' | 'high'
    riskLevel?: 'low' | 'medium' | 'high'
    changeSize?: 'small' | 'medium' | 'large'
  }
  comments: number
  attachments: number
  escalationPath?: string[]
  timeInQueue?: number // minutes
  estimatedCost?: number
  businessJustification?: string
  riskAssessment?: string
  implementationPlan?: string
}

interface ApprovalQueueProps {
  approvals: ApprovalItem[]
  onApprovalSelect?: (approval: ApprovalItem) => void
  onApprovalAction?: (approval: ApprovalItem, action: 'approve' | 'reject' | 'escalate' | 'assign') => void
  onBulkAction?: (approvalIds: string[], action: 'approve' | 'reject' | 'escalate') => void
  onStartReview?: (approval: ApprovalItem) => void
  onApprove?: (id: string, comment?: string) => void
  onReject?: (id: string, comment?: string) => void
  onRequestChanges?: (id: string, comment?: string) => void
  onEscalate?: (id: string, comment?: string) => void
  formatDate?: (date: string) => string
  currentUser?: {
    id: string
    name: string
    role: string
  }
  loading?: boolean
  className?: string
}

export function ApprovalQueue({
  approvals,
  onApprovalSelect,
  onApprovalAction,
  onBulkAction,
  onStartReview,
  onApprove,
  onReject,
  onRequestChanges,
  onEscalate,
  formatDate,
  currentUser,
  loading = false,
  className
}: ApprovalQueueProps) {
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [priorityFilter, setPriorityFilter] = useState<string>('all')
  const [typeFilter, setTypeFilter] = useState<string>('all')
  const [sortBy, setSortBy] = useState<'created' | 'updated' | 'priority' | 'dueDate'>('created')
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc')
  const [selectedApprovals, setSelectedApprovals] = useState<Set<string>>(new Set())
  const [showOnlyAssignedToMe, setShowOnlyAssignedToMe] = useState(false)

  // Filter and sort approvals
  const filteredApprovals = useMemo(() => {
    const filtered = approvals.filter(approval => {
      // Search filter
      if (searchTerm) {
        const searchLower = searchTerm.toLowerCase()
        if (!approval.title.toLowerCase().includes(searchLower) &&
            !approval.description.toLowerCase().includes(searchLower) &&
            !approval.requestedBy.name.toLowerCase().includes(searchLower)) {
          return false
        }
      }

      // Status filter
      if (statusFilter !== 'all' && approval.status !== statusFilter) {
        return false
      }

      // Priority filter
      if (priorityFilter !== 'all' && approval.priority !== priorityFilter) {
        return false
      }

      // Type filter
      if (typeFilter !== 'all' && approval.type !== typeFilter) {
        return false
      }

      // Show only assigned to me filter
      if (showOnlyAssignedToMe && approval.assignedTo?.id !== currentUser?.id) {
        return false
      }

      return true
    })

    // Sort approvals
    filtered.sort((a, b) => {
      let comparison = 0

      switch (sortBy) {
        case 'created':
          comparison = new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime()
          break
        case 'updated':
          comparison = new Date(a.updatedAt).getTime() - new Date(b.updatedAt).getTime()
          break
        case 'priority':
          const priorityOrder = { critical: 4, high: 3, medium: 2, low: 1 }
          comparison = priorityOrder[a.priority] - priorityOrder[b.priority]
          break
        case 'dueDate':
          if (!a.dueDate && !b.dueDate) comparison = 0
          else if (!a.dueDate) comparison = 1
          else if (!b.dueDate) comparison = -1
          else comparison = new Date(a.dueDate).getTime() - new Date(b.dueDate).getTime()
          break
      }

      return sortOrder === 'desc' ? -comparison : comparison
    })

    return filtered
  }, [approvals, searchTerm, statusFilter, priorityFilter, typeFilter, sortBy, sortOrder, showOnlyAssignedToMe, currentUser?.id])

  // Calculate statistics
  const stats = useMemo(() => {
    return {
      total: approvals.length,
      pending: approvals.filter(a => a.status === 'pending').length,
      inReview: approvals.filter(a => a.status === 'in_review').length,
      approved: approvals.filter(a => a.status === 'approved').length,
      rejected: approvals.filter(a => a.status === 'rejected').length,
      escalated: approvals.filter(a => a.status === 'escalated').length,
      assignedToMe: currentUser ? approvals.filter(a => a.assignedTo?.id === currentUser.id).length : 0,
      overdue: approvals.filter(a => a.dueDate && new Date(a.dueDate) < new Date()).length
    }
  }, [approvals, currentUser?.id])

  const handleApprovalSelect = useCallback((approval: ApprovalItem) => {
    onApprovalSelect?.(approval)
  }, [onApprovalSelect])

  const handleApprovalAction = useCallback((approval: ApprovalItem, action: 'approve' | 'reject' | 'escalate' | 'assign') => {
    onApprovalAction?.(approval, action)
  }, [onApprovalAction])

  const handleBulkSelect = useCallback((approvalId: string) => {
    setSelectedApprovals(prev => {
      const newSet = new Set(prev)
      if (newSet.has(approvalId)) {
        newSet.delete(approvalId)
      } else {
        newSet.add(approvalId)
      }
      return newSet
    })
  }, [])

  const handleSelectAll = useCallback(() => {
    if (selectedApprovals.size === filteredApprovals.length) {
      setSelectedApprovals(new Set())
    } else {
      setSelectedApprovals(new Set(filteredApprovals.map(a => a.id)))
    }
  }, [selectedApprovals.size, filteredApprovals])

  const handleBulkAction = useCallback((action: 'approve' | 'reject' | 'escalate') => {
    if (selectedApprovals.size > 0) {
      onBulkAction?.(Array.from(selectedApprovals), action)
      setSelectedApprovals(new Set())
    }
  }, [selectedApprovals, onBulkAction])

  const getPriorityColor = (priority: ApprovalItem['priority']) => {
    switch (priority) {
      case 'critical': return 'bg-red-100 text-red-800 border-red-200'
      case 'high': return 'bg-orange-100 text-orange-800 border-orange-200'
      case 'medium': return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      case 'low': return 'bg-green-100 text-green-800 border-green-200'
    }
  }

  const getStatusIcon = (status: ApprovalItem['status']) => {
    switch (status) {
      case 'pending': return <Clock className="h-4 w-4 text-yellow-500" />
      case 'in_review': return <Eye className="h-4 w-4 text-blue-500" />
      case 'approved': return <CheckCircle className="h-4 w-4 text-green-500" />
      case 'rejected': return <XCircle className="h-4 w-4 text-red-500" />
      case 'escalated': return <ArrowUp className="h-4 w-4 text-purple-500" />
    }
  }

  const getStatusColor = (status: ApprovalItem['status']) => {
    switch (status) {
      case 'pending': return 'bg-yellow-100 text-yellow-800'
      case 'in_review': return 'bg-blue-100 text-blue-800'
      case 'approved': return 'bg-green-100 text-green-800'
      case 'rejected': return 'bg-red-100 text-red-800'
      case 'escalated': return 'bg-purple-100 text-purple-800'
    }
  }

  const formatTimeInQueue = (minutes?: number) => {
    if (!minutes) return 'Unknown'
    if (minutes < 60) return `${minutes}m`
    if (minutes < 1440) return `${Math.floor(minutes / 60)}h ${minutes % 60}m`
    return `${Math.floor(minutes / 1440)}d ${Math.floor((minutes % 1440) / 60)}h`
  }

  const formatDueDate = (dueDate?: string) => {
    if (!dueDate) return null
    const date = new Date(dueDate)
    const now = new Date()
    const diffMs = date.getTime() - now.getTime()
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60))

    if (diffHours < 0) {
      return <span className="text-red-600 font-medium">Overdue by {Math.abs(diffHours)}h</span>
    } else if (diffHours < 24) {
      return <span className="text-orange-600 font-medium">Due in {diffHours}h</span>
    } else {
      return <span className="text-gray-600">Due {date.toLocaleDateString()}</span>
    }
  }

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <MessageSquare className="h-5 w-5" />
            <span>Approval Queue</span>
            <Badge variant="secondary">{filteredApprovals.length}</Badge>
          </CardTitle>

          <div className="flex items-center space-x-2">
            {selectedApprovals.size > 0 && (
              <>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleBulkAction('approve')}
                  className="text-green-600"
                >
                  <CheckCircle className="h-4 w-4 mr-2" />
                  Approve ({selectedApprovals.size})
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleBulkAction('reject')}
                  className="text-red-600"
                >
                  <XCircle className="h-4 w-4 mr-2" />
                  Reject ({selectedApprovals.size})
                </Button>
              </>
            )}

            <Button size="sm" variant="outline">
              <RefreshCw className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Statistics */}
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4 text-sm">
          <div className="space-y-1">
            <div className="text-gray-500">Total</div>
            <div className="font-medium">{stats.total}</div>
          </div>
          <div className="space-y-1">
            <div className="text-gray-500">Pending</div>
            <div className="font-medium text-yellow-600">{stats.pending}</div>
          </div>
          <div className="space-y-1">
            <div className="text-gray-500">In Review</div>
            <div className="font-medium text-blue-600">{stats.inReview}</div>
          </div>
          <div className="space-y-1">
            <div className="text-gray-500">Approved</div>
            <div className="font-medium text-green-600">{stats.approved}</div>
          </div>
          <div className="space-y-1">
            <div className="text-gray-500">Assigned to Me</div>
            <div className="font-medium text-purple-600">{stats.assignedToMe}</div>
          </div>
          <div className="space-y-1">
            <div className="text-gray-500">Overdue</div>
            <div className="font-medium text-orange-600">{stats.overdue}</div>
          </div>
        </div>

        {/* Search and filters */}
        <div className="space-y-4">
          <div className="flex items-center space-x-4">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
              <Input
                placeholder="Search approvals, requesters, descriptions..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-10"
              />
            </div>

            <Select value={sortBy} onValueChange={(value: any) => setSortBy(value)}>
              <SelectTrigger className="w-48">
                <SelectValue placeholder="Sort by" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="created">Date Created</SelectItem>
                <SelectItem value="updated">Last Updated</SelectItem>
                <SelectItem value="priority">Priority</SelectItem>
                <SelectItem value="dueDate">Due Date</SelectItem>
              </SelectContent>
            </Select>

            <Button
              size="sm"
              variant="outline"
              onClick={() => setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')}
            >
              {sortOrder === 'asc' ? <ArrowUp className="h-4 w-4" /> : <ArrowDown className="h-4 w-4" />}
            </Button>
          </div>

          <div className="flex items-center space-x-4">
            <Select value={statusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="Status" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Status</SelectItem>
                <SelectItem value="pending">Pending</SelectItem>
                <SelectItem value="in_review">In Review</SelectItem>
                <SelectItem value="approved">Approved</SelectItem>
                <SelectItem value="rejected">Rejected</SelectItem>
                <SelectItem value="escalated">Escalated</SelectItem>
              </SelectContent>
            </Select>

            <Select value={priorityFilter} onValueChange={setPriorityFilter}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="Priority" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Priority</SelectItem>
                <SelectItem value="critical">Critical</SelectItem>
                <SelectItem value="high">High</SelectItem>
                <SelectItem value="medium">Medium</SelectItem>
                <SelectItem value="low">Low</SelectItem>
              </SelectContent>
            </Select>

            <Select value={typeFilter} onValueChange={setTypeFilter}>
              <SelectTrigger className="w-48">
                <SelectValue placeholder="Type" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Types</SelectItem>
                <SelectItem value="deployment">Deployment</SelectItem>
                <SelectItem value="code_review">Code Review</SelectItem>
                <SelectItem value="configuration">Configuration</SelectItem>
                <SelectItem value="user_access">User Access</SelectItem>
                <SelectItem value="budget">Budget</SelectItem>
                <SelectItem value="security">Security</SelectItem>
              </SelectContent>
            </Select>

            <label className="flex items-center space-x-2 text-sm">
              <input
                type="checkbox"
                checked={showOnlyAssignedToMe}
                onChange={(e) => setShowOnlyAssignedToMe(e.target.checked)}
                className="rounded"
              />
              <span>Assigned to me</span>
            </label>
          </div>
        </div>
      </CardHeader>

      <CardContent>
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {loading ? (
            <div className="flex items-center justify-center h-64">
              <RefreshCw className="h-8 w-8 animate-spin text-gray-400" />
              <span className="ml-2 text-gray-500">Loading approvals...</span>
            </div>
          ) : filteredApprovals.length === 0 ? (
            <div className="text-center py-8 text-gray-500">
              <MessageSquare className="h-12 w-12 mx-auto mb-4" />
              <p className="text-lg font-medium">No approvals found</p>
              <p className="text-sm">
                {searchTerm || statusFilter !== 'all' || priorityFilter !== 'all'
                  ? 'Try adjusting your search or filters'
                  : 'No approvals in queue'
                }
              </p>
            </div>
          ) : (
            <>
              {/* Select all header */}
              <div className="flex items-center space-x-3 p-2 bg-gray-50 rounded-lg">
                <input
                  type="checkbox"
                  checked={selectedApprovals.size === filteredApprovals.length && filteredApprovals.length > 0}
                  onChange={handleSelectAll}
                  className="rounded"
                />
                <span className="text-sm text-gray-600">
                  {selectedApprovals.size > 0
                    ? `${selectedApprovals.size} of ${filteredApprovals.length} selected`
                    : `Select all ${filteredApprovals.length} approvals`
                  }
                </span>
              </div>

              {filteredApprovals.map((approval) => (
                <div
                  key={approval.id}
                  className={cn(
                    "border rounded-lg p-4 space-y-3 transition-all cursor-pointer hover:bg-gray-50",
                    selectedApprovals.has(approval.id) && "ring-2 ring-blue-500 bg-blue-50"
                  )}
                  onClick={() => handleApprovalSelect(approval)}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-start space-x-3 flex-1">
                      <input
                        type="checkbox"
                        checked={selectedApprovals.has(approval.id)}
                        onChange={(e) => {
                          e.stopPropagation()
                          handleBulkSelect(approval.id)
                        }}
                        className="mt-1 rounded"
                      />

                      <div className="flex-1 min-w-0">
                        <div className="flex items-center space-x-2 mb-2">
                          {getStatusIcon(approval.status)}
                          <h4 className="font-medium text-gray-900 truncate">{approval.title}</h4>
                          <Badge className={cn("text-xs", getPriorityColor(approval.priority))}>
                            {approval.priority}
                          </Badge>
                          <Badge className={cn("text-xs", getStatusColor(approval.status))}>
                            {approval.status.replace('_', ' ')}
                          </Badge>
                          <Badge variant="outline" className="text-xs capitalize">
                            {approval.type.replace('_', ' ')}
                          </Badge>
                        </div>

                        <p className="text-sm text-gray-600 mb-3">
                          {approval.description}
                        </p>

                        <div className="flex items-center space-x-4 text-xs text-gray-500">
                          <div className="flex items-center space-x-1">
                            <User className="h-3 w-3" />
                            <span>{approval.requestedBy.name}</span>
                          </div>
                          {approval.assignedTo && (
                            <div className="flex items-center space-x-1">
                              <Avatar className="h-4 w-4">
                                <AvatarFallback className="text-xs">
                                  {approval.assignedTo.name.split(' ').map(n => n[0]).join('')}
                                </AvatarFallback>
                              </Avatar>
                              <span>Assigned to {approval.assignedTo.name}</span>
                            </div>
                          )}
                          <div className="flex items-center space-x-1">
                            <Calendar className="h-3 w-3" />
                            <span>{new Date(approval.createdAt).toLocaleDateString()}</span>
                          </div>
                          {approval.timeInQueue && (
                            <div className="flex items-center space-x-1">
                              <Clock className="h-3 w-3" />
                              <span>In queue: {formatTimeInQueue(approval.timeInQueue)}</span>
                            </div>
                          )}
                          {approval.comments > 0 && (
                            <div className="flex items-center space-x-1">
                              <MessageSquare className="h-3 w-3" />
                              <span>{approval.comments} comments</span>
                            </div>
                          )}
                        </div>

                        {approval.dueDate && (
                          <div className="mt-2">
                            {formatDueDate(approval.dueDate)}
                          </div>
                        )}

                        {approval.tags.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-2">
                            {approval.tags.map(tag => (
                              <Badge key={tag} variant="secondary" className="text-xs">
                                {tag}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center space-x-2">
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button size="sm" variant="ghost" className="h-8 w-8 p-0">
                            <MoreHorizontal className="h-4 w-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation()
                              handleApprovalAction(approval, 'approve')
                            }}
                            className="text-green-600"
                          >
                            <CheckCircle className="h-4 w-4 mr-2" />
                            Approve
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation()
                              handleApprovalAction(approval, 'reject')
                            }}
                            className="text-red-600"
                          >
                            <XCircle className="h-4 w-4 mr-2" />
                            Reject
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation()
                              handleApprovalAction(approval, 'escalate')
                            }}
                            className="text-purple-600"
                          >
                            <ArrowUp className="h-4 w-4 mr-2" />
                            Escalate
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={(e) => {
                              e.stopPropagation()
                              handleApprovalAction(approval, 'assign')
                            }}
                          >
                            <User className="h-4 w-4 mr-2" />
                            Assign
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </div>
                </div>
              ))}
            </>
          )}
        </div>
      </CardContent>
    </Card>
  )
}