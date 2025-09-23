"use client"

import React, { useState, useMemo, useCallback } from 'react'
import {
  History,
  CheckCircle,
  XCircle,
  Clock,
  AlertTriangle,
  ArrowUp,
  ArrowDown,
  User,
  Calendar,
  Tag,
  Filter,
  Search,
  Download,
  Eye,
  MessageSquare,
  FileText,
  Activity,
  TrendingUp,
  BarChart3,
  X
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ScrollArea } from '@/components/ui/scroll-area'
import { cn } from '@/lib/utils'
import { ApprovalItem } from './ApprovalQueue'

interface ApprovalHistoryEntry {
  id: string
  approvalId: string
  action: 'submitted' | 'approved' | 'rejected' | 'escalated' | 'cancelled' | 'commented' | 'assigned' | 'updated'
  performedBy: string
  performedByName: string
  timestamp: Date
  details?: string
  comment?: string
  previousStatus?: ApprovalItem['status']
  newStatus?: ApprovalItem['status']
  escalatedTo?: string
  assignedTo?: string[]
  metadata?: Record<string, any>
}

interface ApprovalAuditTrail {
  approvalId: string
  approvalTitle: string
  requestedBy: string
  requestedAt: Date
  finalStatus: ApprovalItem['status']
  completedAt?: Date
  totalDuration?: number // in hours
  history: ApprovalHistoryEntry[]
}

interface ApprovalHistoryProps {
  approvals?: ApprovalItem[]
  auditTrails?: ApprovalAuditTrail[]
  onViewApproval?: (approvalId: string) => void
  onExportHistory?: (filters: any) => void
  currentUser?: {
    id: string
    name: string
    role: string
  }
  showAnalytics?: boolean
  className?: string
}

// Mock audit trail data
const mockAuditTrails: ApprovalAuditTrail[] = [
  {
    approvalId: 'app-1',
    approvalTitle: 'Deploy Trading Algorithm v2.3.1 to Production',
    requestedBy: 'alice.chen',
    requestedAt: new Date('2024-02-15T10:30:00Z'),
    finalStatus: 'approved',
    completedAt: new Date('2024-02-15T14:45:00Z'),
    totalDuration: 4.25,
    history: [
      {
        id: 'hist-1',
        approvalId: 'app-1',
        action: 'submitted',
        performedBy: 'alice.chen',
        performedByName: 'Alice Chen',
        timestamp: new Date('2024-02-15T10:30:00Z'),
        details: 'Approval request submitted for trading algorithm deployment',
        newStatus: 'pending'
      },
      {
        id: 'hist-2',
        approvalId: 'app-1',
        action: 'assigned',
        performedBy: 'system',
        performedByName: 'System',
        timestamp: new Date('2024-02-15T10:31:00Z'),
        details: 'Request assigned to reviewers',
        assignedTo: ['bob.smith', 'carol.jones']
      },
      {
        id: 'hist-3',
        approvalId: 'app-1',
        action: 'commented',
        performedBy: 'bob.smith',
        performedByName: 'Bob Smith',
        timestamp: new Date('2024-02-15T11:15:00Z'),
        comment: 'Code review completed, looks good to deploy.'
      },
      {
        id: 'hist-4',
        approvalId: 'app-1',
        action: 'approved',
        performedBy: 'bob.smith',
        performedByName: 'Bob Smith',
        timestamp: new Date('2024-02-15T11:15:00Z'),
        comment: 'Approved after thorough code review'
      },
      {
        id: 'hist-5',
        approvalId: 'app-1',
        action: 'commented',
        performedBy: 'carol.jones',
        performedByName: 'Carol Jones',
        timestamp: new Date('2024-02-15T12:30:00Z'),
        comment: 'Performance benchmarks look good. Approving deployment.'
      },
      {
        id: 'hist-6',
        approvalId: 'app-1',
        action: 'approved',
        performedBy: 'carol.jones',
        performedByName: 'Carol Jones',
        timestamp: new Date('2024-02-15T14:45:00Z'),
        comment: 'Final approval granted',
        previousStatus: 'pending',
        newStatus: 'approved'
      }
    ]
  },
  {
    approvalId: 'app-2',
    approvalTitle: 'Access Request: Market Data API Premium Tier',
    requestedBy: 'david.wong',
    requestedAt: new Date('2024-02-14T09:45:00Z'),
    finalStatus: 'rejected',
    completedAt: new Date('2024-02-14T16:20:00Z'),
    totalDuration: 6.58,
    history: [
      {
        id: 'hist-7',
        approvalId: 'app-2',
        action: 'submitted',
        performedBy: 'david.wong',
        performedByName: 'David Wong',
        timestamp: new Date('2024-02-14T09:45:00Z'),
        details: 'Request for premium market data API access',
        newStatus: 'pending'
      },
      {
        id: 'hist-8',
        approvalId: 'app-2',
        action: 'assigned',
        performedBy: 'system',
        performedByName: 'System',
        timestamp: new Date('2024-02-14T09:46:00Z'),
        assignedTo: ['eva.brown']
      },
      {
        id: 'hist-9',
        approvalId: 'app-2',
        action: 'commented',
        performedBy: 'eva.brown',
        performedByName: 'Eva Brown',
        timestamp: new Date('2024-02-14T14:30:00Z'),
        comment: 'Need business justification for premium tier access'
      },
      {
        id: 'hist-10',
        approvalId: 'app-2',
        action: 'rejected',
        performedBy: 'eva.brown',
        performedByName: 'Eva Brown',
        timestamp: new Date('2024-02-14T16:20:00Z'),
        comment: 'Insufficient business justification provided',
        previousStatus: 'pending',
        newStatus: 'rejected'
      }
    ]
  },
  {
    approvalId: 'app-3',
    approvalTitle: 'Emergency Configuration Change: Risk Limits',
    requestedBy: 'frank.miller',
    requestedAt: new Date('2024-02-15T12:00:00Z'),
    finalStatus: 'escalated',
    totalDuration: 1.5,
    history: [
      {
        id: 'hist-11',
        approvalId: 'app-3',
        action: 'submitted',
        performedBy: 'frank.miller',
        performedByName: 'Frank Miller',
        timestamp: new Date('2024-02-15T12:00:00Z'),
        details: 'Urgent risk management parameter update',
        newStatus: 'pending'
      },
      {
        id: 'hist-12',
        approvalId: 'app-3',
        action: 'rejected',
        performedBy: 'grace.lee',
        performedByName: 'Grace Lee',
        timestamp: new Date('2024-02-15T12:30:00Z'),
        comment: 'Need more details on the specific changes'
      },
      {
        id: 'hist-13',
        approvalId: 'app-3',
        action: 'escalated',
        performedBy: 'frank.miller',
        performedByName: 'Frank Miller',
        timestamp: new Date('2024-02-15T13:00:00Z'),
        details: 'Escalated due to urgency',
        escalatedTo: 'helen.taylor',
        previousStatus: 'pending',
        newStatus: 'escalated'
      }
    ]
  }
]

export function ApprovalHistory({
  approvals = [],
  auditTrails = mockAuditTrails,
  onViewApproval,
  onExportHistory,
  currentUser = { id: 'current-user', name: 'Current User', role: 'reviewer' },
  showAnalytics = true,
  className
}: ApprovalHistoryProps) {
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [actionFilter, setActionFilter] = useState<string>('all')
  const [dateRange, setDateRange] = useState<string>('7d')
  const [sortBy, setSortBy] = useState<'timestamp' | 'duration' | 'title'>('timestamp')
  const [selectedTrail, setSelectedTrail] = useState<ApprovalAuditTrail | null>(null)

  const filteredTrails = useMemo(() => {
    const filtered = auditTrails.filter(trail => {
      const matchesSearch = !searchQuery ||
        trail.approvalTitle.toLowerCase().includes(searchQuery.toLowerCase()) ||
        trail.requestedBy.toLowerCase().includes(searchQuery.toLowerCase())

      const matchesStatus = statusFilter === 'all' || trail.finalStatus === statusFilter

      const now = new Date()
      let dateThreshold = new Date()
      switch (dateRange) {
        case '1d':
          dateThreshold.setDate(now.getDate() - 1)
          break
        case '7d':
          dateThreshold.setDate(now.getDate() - 7)
          break
        case '30d':
          dateThreshold.setDate(now.getDate() - 30)
          break
        case '90d':
          dateThreshold.setDate(now.getDate() - 90)
          break
        default:
          dateThreshold = new Date(0) // All time
      }

      const matchesDate = trail.requestedAt >= dateThreshold

      return matchesSearch && matchesStatus && matchesDate
    })

    // Sort trails
    filtered.sort((a, b) => {
      switch (sortBy) {
        case 'timestamp':
          return b.requestedAt.getTime() - a.requestedAt.getTime()
        case 'duration':
          return (b.totalDuration || 0) - (a.totalDuration || 0)
        case 'title':
          return a.approvalTitle.localeCompare(b.approvalTitle)
        default:
          return 0
      }
    })

    return filtered
  }, [auditTrails, searchQuery, statusFilter, dateRange, sortBy])

  const analytics = useMemo(() => {
    const total = filteredTrails.length
    const approved = filteredTrails.filter(t => t.finalStatus === 'approved').length
    const rejected = filteredTrails.filter(t => t.finalStatus === 'rejected').length
    const pending = filteredTrails.filter(t => t.finalStatus === 'pending').length
    const escalated = filteredTrails.filter(t => t.finalStatus === 'escalated').length

    const completedTrails = filteredTrails.filter(t => t.completedAt && t.totalDuration)
    const avgDuration = completedTrails.length > 0
      ? completedTrails.reduce((sum, t) => sum + (t.totalDuration || 0), 0) / completedTrails.length
      : 0

    const approvalRate = total > 0 ? (approved / total) * 100 : 0

    return {
      total,
      approved,
      rejected,
      pending,
      escalated,
      avgDuration,
      approvalRate
    }
  }, [filteredTrails])

  const getActionIcon = (action: ApprovalHistoryEntry['action']) => {
    switch (action) {
      case 'submitted': return <FileText className="h-4 w-4 text-blue-600" />
      case 'approved': return <CheckCircle className="h-4 w-4 text-green-600" />
      case 'rejected': return <XCircle className="h-4 w-4 text-red-600" />
      case 'escalated': return <ArrowUp className="h-4 w-4 text-purple-600" />
      case 'cancelled': return <X className="h-4 w-4 text-gray-600" />
      case 'commented': return <MessageSquare className="h-4 w-4 text-blue-600" />
      case 'assigned': return <User className="h-4 w-4 text-orange-600" />
      case 'updated': return <Activity className="h-4 w-4 text-yellow-600" />
      default: return <Clock className="h-4 w-4 text-gray-600" />
    }
  }

  const getStatusColor = (status: ApprovalItem['status']) => {
    switch (status) {
      case 'pending': return 'bg-gray-100 text-gray-800'
      case 'in_review': return 'bg-blue-100 text-blue-800'
      case 'approved': return 'bg-green-100 text-green-800'
      case 'rejected': return 'bg-red-100 text-red-800'
      case 'escalated': return 'bg-purple-100 text-purple-800'
      default: return 'bg-gray-100 text-gray-600'
    }
  }

  const formatDate = (date: Date) => {
    return new Intl.DateTimeFormat('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    }).format(date)
  }

  const formatDuration = (hours: number) => {
    if (hours < 1) return `${Math.round(hours * 60)}m`
    if (hours < 24) return `${hours.toFixed(1)}h`
    const days = Math.floor(hours / 24)
    const remainingHours = Math.round(hours % 24)
    return `${days}d ${remainingHours}h`
  }

  return (
    <div className={cn("space-y-6", className)}>
      {/* Header */}
      <Card>
        <CardHeader className="pb-4">
          <div className="flex items-center justify-between">
            <CardTitle className="flex items-center space-x-2">
              <History className="h-5 w-5" />
              <span>Approval History</span>
            </CardTitle>

            <div className="flex items-center space-x-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => onExportHistory?.({ searchQuery, statusFilter, dateRange })}
              >
                <Download className="h-4 w-4 mr-1" />
                Export
              </Button>
            </div>
          </div>

          {/* Filters */}
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            <div className="relative">
              <Search className="h-4 w-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
              <Input
                placeholder="Search history..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-10"
              />
            </div>

            <Select value={statusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger>
                <SelectValue placeholder="Status" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Status</SelectItem>
                <SelectItem value="pending">Pending</SelectItem>
                <SelectItem value="approved">Approved</SelectItem>
                <SelectItem value="rejected">Rejected</SelectItem>
                <SelectItem value="escalated">Escalated</SelectItem>
                <SelectItem value="cancelled">Cancelled</SelectItem>
              </SelectContent>
            </Select>

            <Select value={dateRange} onValueChange={setDateRange}>
              <SelectTrigger>
                <SelectValue placeholder="Date Range" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="1d">Last 24 hours</SelectItem>
                <SelectItem value="7d">Last 7 days</SelectItem>
                <SelectItem value="30d">Last 30 days</SelectItem>
                <SelectItem value="90d">Last 90 days</SelectItem>
                <SelectItem value="all">All time</SelectItem>
              </SelectContent>
            </Select>

            <Select value={sortBy} onValueChange={(value) => setSortBy(value as typeof sortBy)}>
              <SelectTrigger>
                <SelectValue placeholder="Sort by" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="timestamp">Date</SelectItem>
                <SelectItem value="duration">Duration</SelectItem>
                <SelectItem value="title">Title</SelectItem>
              </SelectContent>
            </Select>

            <div className="flex items-center">
              <Badge variant="outline" className="text-blue-600">
                {filteredTrails.length} records
              </Badge>
            </div>
          </div>
        </CardHeader>
      </Card>

      <Tabs defaultValue="list" className="space-y-4">
        <TabsList>
          <TabsTrigger value="list">History List</TabsTrigger>
          {showAnalytics && <TabsTrigger value="analytics">Analytics</TabsTrigger>}
        </TabsList>

        <TabsContent value="list" className="space-y-4">
          {/* Approval History List */}
          <Card>
            <CardContent className="pt-6">
              {filteredTrails.length === 0 ? (
                <div className="text-center py-8 text-gray-500">
                  <History className="h-12 w-12 mx-auto mb-4" />
                  <p className="text-lg font-medium">No history found</p>
                  <p className="text-sm">Try adjusting your filters</p>
                </div>
              ) : (
                <ScrollArea className="h-96">
                  <div className="space-y-4">
                    {filteredTrails.map(trail => (
                      <div
                        key={trail.approvalId}
                        className="border rounded-lg p-4 hover:shadow-sm transition-shadow cursor-pointer"
                        onClick={() => setSelectedTrail(trail)}
                      >
                        <div className="flex items-start justify-between mb-3">
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center space-x-2 mb-1">
                              <h3 className="font-medium text-gray-900 truncate">
                                {trail.approvalTitle}
                              </h3>
                              <Badge
                                variant="secondary"
                                className={cn("text-xs", getStatusColor(trail.finalStatus))}
                              >
                                {trail.finalStatus}
                              </Badge>
                            </div>

                            <div className="flex items-center space-x-4 text-xs text-gray-500 mb-2">
                              <div className="flex items-center space-x-1">
                                <User className="h-3 w-3" />
                                <span>Requested by {trail.requestedBy}</span>
                              </div>
                              <div className="flex items-center space-x-1">
                                <Calendar className="h-3 w-3" />
                                <span>{formatDate(trail.requestedAt)}</span>
                              </div>
                              {trail.totalDuration && (
                                <div className="flex items-center space-x-1">
                                  <Clock className="h-3 w-3" />
                                  <span>Duration: {formatDuration(trail.totalDuration)}</span>
                                </div>
                              )}
                            </div>

                            <div className="flex items-center space-x-2">
                              <Badge variant="outline" className="text-xs">
                                {trail.history.length} events
                              </Badge>
                              {trail.completedAt && (
                                <Badge variant="outline" className="text-xs">
                                  Completed {formatDate(trail.completedAt)}
                                </Badge>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center space-x-2 ml-4">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={(e) => {
                                e.stopPropagation()
                                onViewApproval?.(trail.approvalId)
                              }}
                            >
                              <Eye className="h-4 w-4 mr-1" />
                              View
                            </Button>
                          </div>
                        </div>

                        {/* Recent history preview */}
                        <div className="border-t pt-2">
                          <div className="text-xs text-gray-500 mb-1">Recent activity:</div>
                          <div className="space-y-1">
                            {trail.history.slice(-2).map(entry => (
                              <div key={entry.id} className="flex items-center space-x-2 text-xs">
                                {getActionIcon(entry.action)}
                                <span className="font-medium">{entry.performedByName}</span>
                                <span className="capitalize">{entry.action}</span>
                                <span className="text-gray-500">{formatDate(entry.timestamp)}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {showAnalytics && (
          <TabsContent value="analytics" className="space-y-4">
            {/* Analytics Dashboard */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <Card>
                <CardContent className="pt-6">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium text-gray-600">Total Approvals</p>
                      <p className="text-2xl font-bold">{analytics.total}</p>
                    </div>
                    <BarChart3 className="h-8 w-8 text-blue-600" />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="pt-6">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium text-gray-600">Approval Rate</p>
                      <p className="text-2xl font-bold">{analytics.approvalRate.toFixed(1)}%</p>
                    </div>
                    <TrendingUp className="h-8 w-8 text-green-600" />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="pt-6">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium text-gray-600">Avg Duration</p>
                      <p className="text-2xl font-bold">{formatDuration(analytics.avgDuration)}</p>
                    </div>
                    <Clock className="h-8 w-8 text-orange-600" />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="pt-6">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-medium text-gray-600">Pending</p>
                      <p className="text-2xl font-bold">{analytics.pending}</p>
                    </div>
                    <AlertTriangle className="h-8 w-8 text-yellow-600" />
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Status breakdown */}
            <Card>
              <CardHeader>
                <CardTitle>Status Breakdown</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <CheckCircle className="h-4 w-4 text-green-600" />
                      <span>Approved</span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <div className="w-32 bg-gray-200 rounded-full h-2">
                        <div
                          className="bg-green-600 h-2 rounded-full"
                          style={{ width: `${analytics.total > 0 ? (analytics.approved / analytics.total) * 100 : 0}%` }}
                        />
                      </div>
                      <span className="text-sm font-medium w-8">{analytics.approved}</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <XCircle className="h-4 w-4 text-red-600" />
                      <span>Rejected</span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <div className="w-32 bg-gray-200 rounded-full h-2">
                        <div
                          className="bg-red-600 h-2 rounded-full"
                          style={{ width: `${analytics.total > 0 ? (analytics.rejected / analytics.total) * 100 : 0}%` }}
                        />
                      </div>
                      <span className="text-sm font-medium w-8">{analytics.rejected}</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <Clock className="h-4 w-4 text-gray-600" />
                      <span>Pending</span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <div className="w-32 bg-gray-200 rounded-full h-2">
                        <div
                          className="bg-gray-600 h-2 rounded-full"
                          style={{ width: `${analytics.total > 0 ? (analytics.pending / analytics.total) * 100 : 0}%` }}
                        />
                      </div>
                      <span className="text-sm font-medium w-8">{analytics.pending}</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-2">
                      <ArrowUp className="h-4 w-4 text-purple-600" />
                      <span>Escalated</span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <div className="w-32 bg-gray-200 rounded-full h-2">
                        <div
                          className="bg-purple-600 h-2 rounded-full"
                          style={{ width: `${analytics.total > 0 ? (analytics.escalated / analytics.total) * 100 : 0}%` }}
                        />
                      </div>
                      <span className="text-sm font-medium w-8">{analytics.escalated}</span>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>

      {/* Detailed History Modal */}
      {selectedTrail && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full m-4 max-h-[90vh] overflow-hidden">
            <div className="flex items-center justify-between p-6 border-b">
              <h2 className="text-xl font-semibold">{selectedTrail.approvalTitle}</h2>
              <Button variant="ghost" size="sm" onClick={() => setSelectedTrail(null)}>
                <X className="h-4 w-4" />
              </Button>
            </div>

            <ScrollArea className="p-6 max-h-[60vh]">
              <div className="space-y-4">
                {selectedTrail.history.map((entry, index) => (
                  <div key={entry.id} className="flex space-x-4">
                    <div className="flex flex-col items-center">
                      <div className="flex items-center justify-center w-8 h-8 rounded-full border-2 border-gray-200 bg-white">
                        {getActionIcon(entry.action)}
                      </div>
                      {index < selectedTrail.history.length - 1 && (
                        <div className="w-0.5 h-8 bg-gray-200 mt-2" />
                      )}
                    </div>

                    <div className="flex-1 min-w-0 pb-4">
                      <div className="flex items-center space-x-2 mb-1">
                        <span className="font-medium text-sm">{entry.performedByName}</span>
                        <span className="text-sm text-gray-500 capitalize">{entry.action}</span>
                        <span className="text-xs text-gray-400">{formatDate(entry.timestamp)}</span>
                      </div>

                      {entry.comment && (
                        <p className="text-sm text-gray-700 mb-2">{entry.comment}</p>
                      )}

                      {entry.details && (
                        <p className="text-xs text-gray-500">{entry.details}</p>
                      )}

                      {entry.assignedTo && (
                        <div className="flex items-center space-x-1 mt-1">
                          <span className="text-xs text-gray-500">Assigned to:</span>
                          {entry.assignedTo.map(assignee => (
                            <Badge key={assignee} variant="outline" className="text-xs">
                              {assignee}
                            </Badge>
                          ))}
                        </div>
                      )}

                      {entry.escalatedTo && (
                        <div className="flex items-center space-x-1 mt-1">
                          <span className="text-xs text-gray-500">Escalated to:</span>
                          <Badge variant="outline" className="text-xs">
                            {entry.escalatedTo}
                          </Badge>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </div>
        </div>
      )}
    </div>
  )
}