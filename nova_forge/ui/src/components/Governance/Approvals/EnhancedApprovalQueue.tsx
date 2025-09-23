'use client'

import React, { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  CheckCircle,
  XCircle,
  Clock,
  AlertTriangle,
  Users,
  Filter,
  Search,
  ArrowUp,
  ArrowDown,
  MessageSquare,
  Eye,
  ThumbsUp,
  ThumbsDown,
  RotateCcw,
  FileText,
  Calendar,
  Timer,
  Brain,
  Zap,
  Target,
  Activity,
  TrendingUp,
  Mail,
  Bell,
  Settings,
  ChevronRight,
  ExternalLink
} from 'lucide-react'

interface ApprovalRequest {
  id: string
  title: string
  description: string
  type: 'policy' | 'deployment' | 'resource' | 'access' | 'configuration'
  priority: 'low' | 'medium' | 'high' | 'critical'
  status: 'pending' | 'approved' | 'rejected' | 'expired' | 'delegated'
  requester: {
    id: string
    name: string
    email: string
    avatar?: string
    role: string
  }
  approvers: ApprovalStep[]
  currentStep: number
  createdAt: string
  expiresAt?: string
  estimatedProcessingTime: number
  actualProcessingTime?: number
  metadata: {
    category: string
    environment?: string
    impact: 'low' | 'medium' | 'high' | 'critical'
    riskScore: number
    complexity: number
    tags: string[]
  }
  attachments: ApprovalAttachment[]
  comments: ApprovalComment[]
  history: ApprovalHistoryEntry[]
}

interface ApprovalStep {
  id: string
  order: number
  type: 'individual' | 'group' | 'automatic'
  approvers: Approver[]
  requiredApprovals: number
  status: 'pending' | 'approved' | 'rejected' | 'skipped'
  completedAt?: string
  timeoutMinutes?: number
}

interface Approver {
  id: string
  name: string
  email: string
  role: string
  avatar?: string
  status: 'pending' | 'approved' | 'rejected' | 'delegated'
  decision?: {
    timestamp: string
    comment?: string
    delegatedTo?: string
  }
}

interface ApprovalAttachment {
  id: string
  name: string
  type: string
  size: number
  url: string
  uploadedAt: string
}

interface ApprovalComment {
  id: string
  author: {
    id: string
    name: string
    avatar?: string
  }
  content: string
  timestamp: string
  type: 'comment' | 'decision' | 'system'
}

interface ApprovalHistoryEntry {
  id: string
  action: string
  actor: string
  timestamp: string
  details?: any
}

interface EnhancedApprovalQueueProps {
  requests: ApprovalRequest[]
  currentUser: {
    id: string
    name: string
    role: string
  }
  onApprove: (requestId: string, comment?: string) => void
  onReject: (requestId: string, comment: string) => void
  onDelegate: (requestId: string, delegateTo: string, comment?: string) => void
  onBulkAction: (requestIds: string[], action: 'approve' | 'reject', comment?: string) => void
  onLoadMore: () => void
  loading?: boolean
}

export default function EnhancedApprovalQueue({
  requests,
  currentUser,
  onApprove,
  onReject,
  onDelegate,
  onBulkAction,
  onLoadMore,
  loading = false
}: EnhancedApprovalQueueProps) {
  const [selectedRequests, setSelectedRequests] = useState<string[]>([])
  const [filters, setFilters] = useState({
    search: '',
    type: 'all',
    priority: 'all',
    status: 'pending',
    assignedToMe: false
  })
  const [selectedRequest, setSelectedRequest] = useState<ApprovalRequest | null>(null)
  const [showBulkActions, setShowBulkActions] = useState(false)
  const [sortBy, setSortBy] = useState<'priority' | 'created' | 'expires'>('priority')
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc')
  const [activeTab, setActiveTab] = useState('queue')

  // Filter and sort requests
  const filteredRequests = requests
    .filter(request => {
      if (filters.search && !request.title.toLowerCase().includes(filters.search.toLowerCase())) {
        return false
      }
      if (filters.type !== 'all' && request.type !== filters.type) {
        return false
      }
      if (filters.priority !== 'all' && request.priority !== filters.priority) {
        return false
      }
      if (filters.status !== 'all' && request.status !== filters.status) {
        return false
      }
      if (filters.assignedToMe) {
        const currentStep = request.approvers[request.currentStep]
        const isAssigned = currentStep?.approvers.some(approver =>
          approver.id === currentUser.id && approver.status === 'pending'
        )
        if (!isAssigned) return false
      }
      return true
    })
    .sort((a, b) => {
      let comparison = 0

      switch (sortBy) {
        case 'priority':
          const priorityOrder = { critical: 4, high: 3, medium: 2, low: 1 }
          comparison = priorityOrder[b.priority] - priorityOrder[a.priority]
          break
        case 'created':
          comparison = new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
          break
        case 'expires':
          if (!a.expiresAt && !b.expiresAt) comparison = 0
          else if (!a.expiresAt) comparison = 1
          else if (!b.expiresAt) comparison = -1
          else comparison = new Date(a.expiresAt).getTime() - new Date(b.expiresAt).getTime()
          break
      }

      return sortOrder === 'asc' ? -comparison : comparison
    })

  // Statistics
  const stats = {
    total: requests.length,
    pending: requests.filter(r => r.status === 'pending').length,
    approved: requests.filter(r => r.status === 'approved').length,
    rejected: requests.filter(r => r.status === 'rejected').length,
    assignedToMe: requests.filter(r => {
      const currentStep = r.approvers[r.currentStep]
      return currentStep?.approvers.some(approver =>
        approver.id === currentUser.id && approver.status === 'pending'
      )
    }).length,
    expiringSoon: requests.filter(r => {
      if (!r.expiresAt) return false
      const expiresIn = new Date(r.expiresAt).getTime() - Date.now()
      return expiresIn > 0 && expiresIn < 24 * 60 * 60 * 1000 // 24 hours
    }).length
  }

  const handleSelectRequest = (requestId: string) => {
    setSelectedRequests(prev =>
      prev.includes(requestId)
        ? prev.filter(id => id !== requestId)
        : [...prev, requestId]
    )
  }

  const handleSelectAll = () => {
    if (selectedRequests.length === filteredRequests.length) {
      setSelectedRequests([])
    } else {
      setSelectedRequests(filteredRequests.map(r => r.id))
    }
  }

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'critical': return 'bg-red-500 text-white'
      case 'high': return 'bg-orange-500 text-white'
      case 'medium': return 'bg-yellow-500 text-white'
      case 'low': return 'bg-green-500 text-white'
      default: return 'bg-gray-500 text-white'
    }
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'pending': return <Clock className="h-4 w-4 text-yellow-500" />
      case 'approved': return <CheckCircle className="h-4 w-4 text-green-500" />
      case 'rejected': return <XCircle className="h-4 w-4 text-red-500" />
      case 'expired': return <AlertTriangle className="h-4 w-4 text-orange-500" />
      case 'delegated': return <Users className="h-4 w-4 text-blue-500" />
      default: return <Clock className="h-4 w-4 text-gray-500" />
    }
  }

  const getTimeRemaining = (expiresAt: string) => {
    const now = Date.now()
    const expires = new Date(expiresAt).getTime()
    const remaining = expires - now

    if (remaining <= 0) return 'Expired'

    const hours = Math.floor(remaining / (1000 * 60 * 60))
    const minutes = Math.floor((remaining % (1000 * 60 * 60)) / (1000 * 60))

    if (hours > 24) {
      const days = Math.floor(hours / 24)
      return `${days}d ${hours % 24}h`
    } else if (hours > 0) {
      return `${hours}h ${minutes}m`
    } else {
      return `${minutes}m`
    }
  }

  const formatDuration = (minutes: number) => {
    if (minutes < 60) return `${minutes}m`
    const hours = Math.floor(minutes / 60)
    const remainingMinutes = minutes % 60
    return `${hours}h ${remainingMinutes}m`
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Users className="h-8 w-8" />
            Enhanced Approval Queue
          </h1>
          <p className="text-muted-foreground">Manage approval workflows with AI-powered insights</p>
        </div>
        <div className="flex gap-2">
          {selectedRequests.length > 0 && (
            <Button
              variant="outline"
              onClick={() => setShowBulkActions(!showBulkActions)}
            >
              <Settings className="h-4 w-4 mr-2" />
              Bulk Actions ({selectedRequests.length})
            </Button>
          )}
          <Button variant="outline">
            <Bell className="h-4 w-4 mr-2" />
            Notifications
          </Button>
        </div>
      </div>

      {/* AI Insights Panel */}
      <Card className="border-blue-200 bg-gradient-to-r from-blue-50 to-purple-50">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Brain className="h-5 w-5 text-blue-600" />
            AI Workflow Intelligence
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-full bg-green-100">
                <TrendingUp className="h-4 w-4 text-green-600" />
              </div>
              <div>
                <p className="text-sm font-medium">Processing Efficiency</p>
                <p className="text-xs text-muted-foreground">15% faster than last week</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-full bg-blue-100">
                <Target className="h-4 w-4 text-blue-600" />
              </div>
              <div>
                <p className="text-sm font-medium">Bottleneck Detected</p>
                <p className="text-xs text-muted-foreground">Security team approvals</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-full bg-purple-100">
                <Zap className="h-4 w-4 text-purple-600" />
              </div>
              <div>
                <p className="text-sm font-medium">Auto-approve Ready</p>
                <p className="text-xs text-muted-foreground">3 low-risk requests</p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Statistics */}
      <div className="grid grid-cols-2 md:grid-cols-6 gap-4">
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold">{stats.total}</p>
              <p className="text-xs text-muted-foreground">Total</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-yellow-600">{stats.pending}</p>
              <p className="text-xs text-muted-foreground">Pending</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-green-600">{stats.approved}</p>
              <p className="text-xs text-muted-foreground">Approved</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-red-600">{stats.rejected}</p>
              <p className="text-xs text-muted-foreground">Rejected</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-blue-600">{stats.assignedToMe}</p>
              <p className="text-xs text-muted-foreground">Assigned to Me</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-center">
              <p className="text-2xl font-bold text-orange-600">{stats.expiringSoon}</p>
              <p className="text-xs text-muted-foreground">Expiring Soon</p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Filters and Search */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-wrap gap-4 items-center">
            <div className="flex-1 min-w-64">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search approvals..."
                  value={filters.search}
                  onChange={(e) => setFilters(prev => ({ ...prev, search: e.target.value }))}
                  className="pl-10"
                />
              </div>
            </div>

            <Select
              value={filters.type}
              onValueChange={(value) => setFilters(prev => ({ ...prev, type: value }))}
            >
              <SelectTrigger className="w-40">
                <SelectValue placeholder="Type" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Types</SelectItem>
                <SelectItem value="policy">Policy</SelectItem>
                <SelectItem value="deployment">Deployment</SelectItem>
                <SelectItem value="resource">Resource</SelectItem>
                <SelectItem value="access">Access</SelectItem>
                <SelectItem value="configuration">Configuration</SelectItem>
              </SelectContent>
            </Select>

            <Select
              value={filters.priority}
              onValueChange={(value) => setFilters(prev => ({ ...prev, priority: value }))}
            >
              <SelectTrigger className="w-32">
                <SelectValue placeholder="Priority" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All</SelectItem>
                <SelectItem value="critical">Critical</SelectItem>
                <SelectItem value="high">High</SelectItem>
                <SelectItem value="medium">Medium</SelectItem>
                <SelectItem value="low">Low</SelectItem>
              </SelectContent>
            </Select>

            <Select
              value={filters.status}
              onValueChange={(value) => setFilters(prev => ({ ...prev, status: value }))}
            >
              <SelectTrigger className="w-32">
                <SelectValue placeholder="Status" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All</SelectItem>
                <SelectItem value="pending">Pending</SelectItem>
                <SelectItem value="approved">Approved</SelectItem>
                <SelectItem value="rejected">Rejected</SelectItem>
                <SelectItem value="expired">Expired</SelectItem>
              </SelectContent>
            </Select>

            <Button
              variant={filters.assignedToMe ? "default" : "outline"}
              onClick={() => setFilters(prev => ({ ...prev, assignedToMe: !prev.assignedToMe }))}
            >
              Assigned to Me
            </Button>

            <div className="flex items-center gap-2">
              <Label>Sort:</Label>
              <Select value={sortBy} onValueChange={(value: any) => setSortBy(value)}>
                <SelectTrigger className="w-32">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="priority">Priority</SelectItem>
                  <SelectItem value="created">Created</SelectItem>
                  <SelectItem value="expires">Expires</SelectItem>
                </SelectContent>
              </Select>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setSortOrder(prev => prev === 'asc' ? 'desc' : 'asc')}
              >
                {sortOrder === 'asc' ? <ArrowUp className="h-4 w-4" /> : <ArrowDown className="h-4 w-4" />}
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Bulk Actions */}
      {showBulkActions && selectedRequests.length > 0 && (
        <Alert>
          <Settings className="h-4 w-4" />
          <AlertDescription>
            <div className="flex items-center gap-4">
              <span>{selectedRequests.length} requests selected</span>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  onClick={() => onBulkAction(selectedRequests, 'approve')}
                >
                  <CheckCircle className="h-3 w-3 mr-1" />
                  Bulk Approve
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() => onBulkAction(selectedRequests, 'reject')}
                >
                  <XCircle className="h-3 w-3 mr-1" />
                  Bulk Reject
                </Button>
              </div>
            </div>
          </AlertDescription>
        </Alert>
      )}

      {/* Main Content */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList>
          <TabsTrigger value="queue">Approval Queue</TabsTrigger>
          <TabsTrigger value="analytics">Analytics</TabsTrigger>
          <TabsTrigger value="templates">Templates</TabsTrigger>
        </TabsList>

        <TabsContent value="queue" className="space-y-4">
          {/* Request List */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Approval Requests</CardTitle>
                <CardDescription>
                  {filteredRequests.length} of {requests.length} requests
                </CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={selectedRequests.length === filteredRequests.length && filteredRequests.length > 0}
                  onChange={handleSelectAll}
                  className="rounded"
                />
                <span className="text-sm text-muted-foreground">Select All</span>
              </div>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[600px]">
                <div className="space-y-3">
                  {filteredRequests.map((request) => {
                    const currentStep = request.approvers[request.currentStep]
                    const isAssignedToMe = currentStep?.approvers.some(approver =>
                      approver.id === currentUser.id && approver.status === 'pending'
                    )

                    return (
                      <div
                        key={request.id}
                        className={`p-4 border rounded-lg transition-colors hover:bg-muted/50 ${
                          selectedRequests.includes(request.id) ? 'ring-2 ring-primary' : ''
                        } ${isAssignedToMe ? 'border-blue-200 bg-blue-50/50' : ''}`}
                      >
                        <div className="flex items-start gap-3">
                          <input
                            type="checkbox"
                            checked={selectedRequests.includes(request.id)}
                            onChange={() => handleSelectRequest(request.id)}
                            className="mt-1 rounded"
                          />

                          <div className="flex-1 space-y-3">
                            {/* Header */}
                            <div className="flex items-start justify-between">
                              <div className="flex items-start gap-3">
                                <Avatar className="h-8 w-8">
                                  <AvatarImage src={request.requester.avatar} />
                                  <AvatarFallback>
                                    {request.requester.name.slice(0, 2).toUpperCase()}
                                  </AvatarFallback>
                                </Avatar>
                                <div>
                                  <h3 className="font-semibold text-sm">{request.title}</h3>
                                  <p className="text-xs text-muted-foreground">
                                    by {request.requester.name} • {new Date(request.createdAt).toLocaleDateString()}
                                  </p>
                                </div>
                              </div>

                              <div className="flex items-center gap-2">
                                {getStatusIcon(request.status)}
                                <Badge className={getPriorityColor(request.priority)}>
                                  {request.priority}
                                </Badge>
                                <Badge variant="outline" className="capitalize">
                                  {request.type}
                                </Badge>
                              </div>
                            </div>

                            {/* Description */}
                            <p className="text-sm text-muted-foreground line-clamp-2">
                              {request.description}
                            </p>

                            {/* Metadata */}
                            <div className="flex items-center gap-4 text-xs text-muted-foreground">
                              <span className="flex items-center gap-1">
                                <Target className="h-3 w-3" />
                                Risk: {request.metadata.riskScore}/10
                              </span>
                              <span className="flex items-center gap-1">
                                <Timer className="h-3 w-3" />
                                Est: {formatDuration(request.estimatedProcessingTime)}
                              </span>
                              {request.expiresAt && (
                                <span className="flex items-center gap-1">
                                  <Calendar className="h-3 w-3" />
                                  Expires: {getTimeRemaining(request.expiresAt)}
                                </span>
                              )}
                              <span className="flex items-center gap-1">
                                <MessageSquare className="h-3 w-3" />
                                {request.comments.length} comments
                              </span>
                            </div>

                            {/* Approval Progress */}
                            <div className="space-y-2">
                              <div className="flex items-center justify-between text-xs">
                                <span className="text-muted-foreground">
                                  Step {request.currentStep + 1} of {request.approvers.length}
                                </span>
                                <span className="text-muted-foreground">
                                  {currentStep?.approvers.filter(a => a.status === 'approved').length || 0} / {currentStep?.requiredApprovals || 0} required
                                </span>
                              </div>
                              <div className="flex gap-1">
                                {request.approvers.map((step, index) => (
                                  <div
                                    key={step.id}
                                    className={`h-2 flex-1 rounded ${
                                      index < request.currentStep ? 'bg-green-500' :
                                      index === request.currentStep ? 'bg-blue-500' :
                                      'bg-gray-200'
                                    }`}
                                  />
                                ))}
                              </div>
                            </div>

                            {/* Current Approvers */}
                            {currentStep && (
                              <div className="flex items-center gap-2">
                                <span className="text-xs text-muted-foreground">Current approvers:</span>
                                <div className="flex -space-x-2">
                                  {currentStep.approvers.slice(0, 3).map((approver) => (
                                    <Avatar key={approver.id} className="h-6 w-6 border-2 border-white">
                                      <AvatarImage src={approver.avatar} />
                                      <AvatarFallback className="text-xs">
                                        {approver.name.slice(0, 2).toUpperCase()}
                                      </AvatarFallback>
                                    </Avatar>
                                  ))}
                                  {currentStep.approvers.length > 3 && (
                                    <div className="h-6 w-6 rounded-full bg-gray-200 border-2 border-white flex items-center justify-center">
                                      <span className="text-xs">+{currentStep.approvers.length - 3}</span>
                                    </div>
                                  )}
                                </div>
                              </div>
                            )}

                            {/* Actions */}
                            {isAssignedToMe && request.status === 'pending' && (
                              <div className="flex items-center gap-2 pt-2 border-t">
                                <Button
                                  size="sm"
                                  onClick={() => onApprove(request.id)}
                                  className="h-8"
                                >
                                  <ThumbsUp className="h-3 w-3 mr-1" />
                                  Approve
                                </Button>
                                <Button
                                  size="sm"
                                  variant="destructive"
                                  onClick={() => onReject(request.id, 'Rejected from queue')}
                                  className="h-8"
                                >
                                  <ThumbsDown className="h-3 w-3 mr-1" />
                                  Reject
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => setSelectedRequest(request)}
                                  className="h-8"
                                >
                                  <Eye className="h-3 w-3 mr-1" />
                                  Details
                                </Button>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  className="h-8"
                                >
                                  <RotateCcw className="h-3 w-3 mr-1" />
                                  Delegate
                                </Button>
                              </div>
                            )}

                            {!isAssignedToMe && (
                              <div className="flex items-center gap-2 pt-2 border-t">
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => setSelectedRequest(request)}
                                  className="h-8"
                                >
                                  <Eye className="h-3 w-3 mr-1" />
                                  View Details
                                </Button>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    )
                  })}

                  {filteredRequests.length === 0 && (
                    <div className="text-center py-8 text-muted-foreground">
                      No approval requests match the current filters.
                    </div>
                  )}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="analytics" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Approval Trends</CardTitle>
                <CardDescription>Request volume and processing times</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <Activity className="h-12 w-12 mx-auto mb-2 opacity-50" />
                    <p>Analytics chart would be rendered here</p>
                    <p className="text-sm">Integration with charting library needed</p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Bottleneck Analysis</CardTitle>
                <CardDescription>AI-identified workflow bottlenecks</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-3">
                  <div className="p-3 border rounded-lg bg-red-50">
                    <div className="flex items-center gap-2 mb-2">
                      <AlertTriangle className="h-4 w-4 text-red-500" />
                      <span className="font-medium">Critical Bottleneck</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Security team approvals averaging 3.2 days
                    </p>
                  </div>

                  <div className="p-3 border rounded-lg bg-yellow-50">
                    <div className="flex items-center gap-2 mb-2">
                      <Clock className="h-4 w-4 text-yellow-500" />
                      <span className="font-medium">Delay Pattern</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Friday submissions often delayed until Monday
                    </p>
                  </div>

                  <div className="p-3 border rounded-lg bg-blue-50">
                    <div className="flex items-center gap-2 mb-2">
                      <TrendingUp className="h-4 w-4 text-blue-500" />
                      <span className="font-medium">Improvement</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Development team response time improved 25%
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="templates" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Approval Templates</CardTitle>
              <CardDescription>Pre-configured approval workflows</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {[
                  {
                    name: 'Production Deployment',
                    description: 'Security review + DevOps approval',
                    steps: 3,
                    avgTime: '2.5 hours'
                  },
                  {
                    name: 'Resource Request',
                    description: 'Manager + Finance approval',
                    steps: 2,
                    avgTime: '1 day'
                  },
                  {
                    name: 'Policy Change',
                    description: 'Legal + Compliance review',
                    steps: 4,
                    avgTime: '3 days'
                  }
                ].map((template, index) => (
                  <Card key={index} className="cursor-pointer hover:shadow-md transition-shadow">
                    <CardContent className="p-4">
                      <h3 className="font-medium mb-2">{template.name}</h3>
                      <p className="text-sm text-muted-foreground mb-3">{template.description}</p>
                      <div className="flex justify-between text-xs text-muted-foreground">
                        <span>{template.steps} steps</span>
                        <span>Avg: {template.avgTime}</span>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Request Details Dialog */}
      {selectedRequest && (
        <Dialog open={!!selectedRequest} onOpenChange={() => setSelectedRequest(null)}>
          <DialogContent className="max-w-4xl max-h-[80vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                {getStatusIcon(selectedRequest.status)}
                {selectedRequest.title}
              </DialogTitle>
              <DialogDescription>
                Requested by {selectedRequest.requester.name} on {new Date(selectedRequest.createdAt).toLocaleDateString()}
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-6">
              {/* Request Details */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <Label>Description</Label>
                  <p className="text-sm text-muted-foreground mt-1">{selectedRequest.description}</p>
                </div>
                <div>
                  <Label>Metadata</Label>
                  <div className="space-y-1 mt-1">
                    <div className="flex justify-between text-sm">
                      <span>Type:</span>
                      <Badge variant="outline">{selectedRequest.type}</Badge>
                    </div>
                    <div className="flex justify-between text-sm">
                      <span>Priority:</span>
                      <Badge className={getPriorityColor(selectedRequest.priority)}>
                        {selectedRequest.priority}
                      </Badge>
                    </div>
                    <div className="flex justify-between text-sm">
                      <span>Risk Score:</span>
                      <span>{selectedRequest.metadata.riskScore}/10</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Approval Steps */}
              <div>
                <Label>Approval Workflow</Label>
                <div className="space-y-3 mt-2">
                  {selectedRequest.approvers.map((step, index) => (
                    <div
                      key={step.id}
                      className={`p-3 border rounded-lg ${
                        index === selectedRequest.currentStep ? 'border-blue-500 bg-blue-50' :
                        index < selectedRequest.currentStep ? 'border-green-500 bg-green-50' :
                        'border-gray-200'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-2">
                        <h4 className="font-medium">Step {index + 1}</h4>
                        <Badge
                          variant={
                            step.status === 'approved' ? 'default' :
                            step.status === 'rejected' ? 'destructive' :
                            step.status === 'pending' ? 'secondary' :
                            'outline'
                          }
                        >
                          {step.status}
                        </Badge>
                      </div>
                      <div className="flex items-center gap-2">
                        {step.approvers.map((approver) => (
                          <div key={approver.id} className="flex items-center gap-2">
                            <Avatar className="h-6 w-6">
                              <AvatarImage src={approver.avatar} />
                              <AvatarFallback className="text-xs">
                                {approver.name.slice(0, 2).toUpperCase()}
                              </AvatarFallback>
                            </Avatar>
                            <span className="text-sm">{approver.name}</span>
                            {approver.status !== 'pending' && (
                              <Badge variant="outline" className="text-xs">
                                {approver.status}
                              </Badge>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Comments */}
              <div>
                <Label>Comments ({selectedRequest.comments.length})</Label>
                <ScrollArea className="h-[200px] mt-2">
                  <div className="space-y-3">
                    {selectedRequest.comments.map((comment) => (
                      <div key={comment.id} className="flex gap-3">
                        <Avatar className="h-6 w-6">
                          <AvatarImage src={comment.author.avatar} />
                          <AvatarFallback className="text-xs">
                            {comment.author.name.slice(0, 2).toUpperCase()}
                          </AvatarFallback>
                        </Avatar>
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-1">
                            <span className="text-sm font-medium">{comment.author.name}</span>
                            <span className="text-xs text-muted-foreground">
                              {new Date(comment.timestamp).toLocaleString()}
                            </span>
                          </div>
                          <p className="text-sm text-muted-foreground">{comment.content}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  )
}