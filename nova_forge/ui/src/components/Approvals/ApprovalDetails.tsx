"use client"

import React, { useState, useMemo } from 'react'
import {
  CheckCircle,
  XCircle,
  Clock,
  AlertTriangle,
  User,
  Calendar,
  Tag,
  MessageSquare,
  History,
  ChevronLeft,
  Edit3,
  Eye,
  Download,
  Upload,
  FileText,
  Shield,
  DollarSign,
  Code,
  Settings,
  Users,
  Zap
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Separator } from '@/components/ui/separator'
import { cn } from '@/lib/utils'
import { ApprovalItem } from './ApprovalQueue'

interface ApprovalDetailsProps {
  approval: ApprovalItem
  onBack?: () => void
  onApprove?: (id: string, comment?: string) => void
  onReject?: (id: string, comment: string) => void
  onRequestChanges?: (id: string, comment: string) => void
  onEscalate?: (id: string, reason: string) => void
  formatDate: (dateString: string) => string
  className?: string
}

interface ApprovalComment {
  id: string
  author: {
    id: string
    name: string
    email: string
    avatar?: string
  }
  content: string
  timestamp: string
  type: 'comment' | 'system' | 'decision'
  attachments?: Array<{
    id: string
    name: string
    url: string
    type: string
  }>
}

interface ApprovalAttachment {
  id: string
  name: string
  url: string
  type: string
  size: number
  uploadedBy: string
  uploadedAt: string
}

const mockComments: ApprovalComment[] = [
  {
    id: 'c1',
    author: {
      id: 'u1',
      name: 'Sarah Johnson',
      email: 'sarah.johnson@company.com',
      avatar: '/avatars/sarah.jpg'
    },
    content: 'Initial review request submitted. Please evaluate the deployment configuration for production readiness.',
    timestamp: '2024-02-15T09:00:00Z',
    type: 'system'
  },
  {
    id: 'c2',
    author: {
      id: 'u2',
      name: 'Mike Chen',
      email: 'mike.chen@company.com',
      avatar: '/avatars/mike.jpg'
    },
    content: 'I\'ve reviewed the configuration files. The database connection settings look good, but I have concerns about the memory allocation for the application pods. Should we increase the limits?',
    timestamp: '2024-02-15T10:30:00Z',
    type: 'comment'
  },
  {
    id: 'c3',
    author: {
      id: 'u3',
      name: 'Alex Rivera',
      email: 'alex.rivera@company.com',
      avatar: '/avatars/alex.jpg'
    },
    content: 'Good point about memory allocation. I\'ve updated the deployment spec to increase memory limits from 2Gi to 4Gi. Please review the updated configuration.',
    timestamp: '2024-02-15T11:15:00Z',
    type: 'comment',
    attachments: [
      {
        id: 'att1',
        name: 'updated-deployment.yaml',
        url: '/attachments/updated-deployment.yaml',
        type: 'application/yaml'
      }
    ]
  }
]

const mockAttachments: ApprovalAttachment[] = [
  {
    id: 'att1',
    name: 'deployment-config.yaml',
    url: '/files/deployment-config.yaml',
    type: 'application/yaml',
    size: 2048,
    uploadedBy: 'Sarah Johnson',
    uploadedAt: '2024-02-15T09:00:00Z'
  },
  {
    id: 'att2',
    name: 'security-checklist.pdf',
    url: '/files/security-checklist.pdf',
    type: 'application/pdf',
    size: 1024000,
    uploadedBy: 'Mike Chen',
    uploadedAt: '2024-02-15T09:30:00Z'
  },
  {
    id: 'att3',
    name: 'performance-metrics.json',
    url: '/files/performance-metrics.json',
    type: 'application/json',
    size: 15360,
    uploadedBy: 'Alex Rivera',
    uploadedAt: '2024-02-15T10:00:00Z'
  }
]

export function ApprovalDetails({
  approval,
  onBack,
  onApprove,
  onReject,
  onRequestChanges,
  onEscalate,
  formatDate,
  className
}: ApprovalDetailsProps) {
  const [comments] = useState<ApprovalComment[]>(mockComments)
  const [attachments] = useState<ApprovalAttachment[]>(mockAttachments)
  const [activeTab, setActiveTab] = useState('overview')

  const isPending = approval.status === 'pending'
  const isInReview = approval.status === 'in_review'
  const canApprove = isPending || isInReview
  const canReject = isPending || isInReview

  const getTypeIcon = (type: ApprovalItem['type']) => {
    switch (type) {
      case 'deployment': return <Zap className="h-4 w-4" />
      case 'code_review': return <Code className="h-4 w-4" />
      case 'configuration': return <Settings className="h-4 w-4" />
      case 'user_access': return <Users className="h-4 w-4" />
      case 'budget': return <DollarSign className="h-4 w-4" />
      case 'security': return <Shield className="h-4 w-4" />
      default: return <FileText className="h-4 w-4" />
    }
  }

  const getStatusIcon = (status: ApprovalItem['status']) => {
    switch (status) {
      case 'approved': return <CheckCircle className="h-4 w-4 text-green-600" />
      case 'rejected': return <XCircle className="h-4 w-4 text-red-600" />
      case 'escalated': return <AlertTriangle className="h-4 w-4 text-yellow-600" />
      case 'in_review': return <Eye className="h-4 w-4 text-blue-600" />
      default: return <Clock className="h-4 w-4 text-gray-600" />
    }
  }

  const getPriorityColor = (priority: ApprovalItem['priority']) => {
    switch (priority) {
      case 'critical': return 'bg-red-100 text-red-800'
      case 'high': return 'bg-orange-100 text-orange-800'
      case 'medium': return 'bg-yellow-100 text-yellow-800'
      case 'low': return 'bg-green-100 text-green-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }

  const getFileIcon = (mimeType: string) => {
    if (mimeType.includes('yaml') || mimeType.includes('yml')) return <Settings className="h-4 w-4" />
    if (mimeType.includes('json')) return <Code className="h-4 w-4" />
    if (mimeType.includes('pdf')) return <FileText className="h-4 w-4" />
    return <FileText className="h-4 w-4" />
  }

  const sortedComments = useMemo(() => {
    return [...comments].sort((a, b) =>
      new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
    )
  }, [comments])

  return (
    <div className={cn("w-full space-y-6", className)}>
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          {onBack && (
            <Button variant="ghost" size="sm" onClick={onBack}>
              <ChevronLeft className="h-4 w-4 mr-1" />
              Back
            </Button>
          )}
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{approval.title}</h1>
            <p className="text-gray-600">#{approval.id}</p>
          </div>
        </div>

        <div className="flex items-center space-x-2">
          {getStatusIcon(approval.status)}
          <Badge
            variant="secondary"
            className={cn(
              "text-sm font-medium",
              approval.status === 'approved' && "bg-green-100 text-green-800",
              approval.status === 'rejected' && "bg-red-100 text-red-800",
              approval.status === 'escalated' && "bg-yellow-100 text-yellow-800",
              approval.status === 'in_review' && "bg-blue-100 text-blue-800",
              approval.status === 'pending' && "bg-gray-100 text-gray-800"
            )}
          >
            {approval.status.replace('_', ' ')}
          </Badge>
        </div>
      </div>

      {/* Action buttons */}
      {canApprove && (
        <div className="flex items-center space-x-2 p-4 bg-blue-50 rounded-lg border border-blue-200">
          <div className="flex-1">
            <p className="text-sm font-medium text-blue-900">
              This approval is awaiting your review
            </p>
            <p className="text-sm text-blue-700">
              You can approve, reject, request changes, or escalate this request.
            </p>
          </div>
          <div className="flex items-center space-x-2">
            <Button
              size="sm"
              onClick={() => onApprove?.(approval.id)}
              className="bg-green-600 hover:bg-green-700"
            >
              <CheckCircle className="h-4 w-4 mr-1" />
              Approve
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => onRequestChanges?.(approval.id, '')}
            >
              <Edit3 className="h-4 w-4 mr-1" />
              Request Changes
            </Button>
            <Button
              size="sm"
              variant="destructive"
              onClick={() => onReject?.(approval.id, '')}
            >
              <XCircle className="h-4 w-4 mr-1" />
              Reject
            </Button>
          </div>
        </div>
      )}

      <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="discussion">
            Discussion
            <Badge variant="secondary" className="ml-2">
              {comments.filter(c => c.type === 'comment').length}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="attachments">
            Attachments
            <Badge variant="secondary" className="ml-2">
              {attachments.length}
            </Badge>
          </TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Main details */}
            <div className="lg:col-span-2 space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle>Request Details</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <h4 className="font-medium text-gray-900 mb-2">Description</h4>
                    <p className="text-gray-700">{approval.description}</p>
                  </div>

                  {approval.businessJustification && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Business Justification</h4>
                      <p className="text-gray-700">{approval.businessJustification}</p>
                    </div>
                  )}

                  {approval.riskAssessment && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Risk Assessment</h4>
                      <p className="text-gray-700">{approval.riskAssessment}</p>
                    </div>
                  )}

                  {approval.implementationPlan && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Implementation Plan</h4>
                      <p className="text-gray-700">{approval.implementationPlan}</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>

            {/* Sidebar */}
            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">Information</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex items-center space-x-2">
                    {getTypeIcon(approval.type)}
                    <div>
                      <p className="text-sm font-medium">Type</p>
                      <p className="text-sm text-gray-600 capitalize">
                        {approval.type.replace('_', ' ')}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2">
                    <Tag className="h-4 w-4" />
                    <div>
                      <p className="text-sm font-medium">Priority</p>
                      <Badge
                        variant="secondary"
                        className={cn("text-xs", getPriorityColor(approval.priority))}
                      >
                        {approval.priority}
                      </Badge>
                    </div>
                  </div>

                  <div className="flex items-center space-x-2">
                    <Calendar className="h-4 w-4" />
                    <div>
                      <p className="text-sm font-medium">Created</p>
                      <p className="text-sm text-gray-600">{formatDate(approval.createdAt)}</p>
                    </div>
                  </div>

                  {approval.dueDate && (
                    <div className="flex items-center space-x-2">
                      <Clock className="h-4 w-4" />
                      <div>
                        <p className="text-sm font-medium">Due Date</p>
                        <p className="text-sm text-gray-600">{formatDate(approval.dueDate)}</p>
                      </div>
                    </div>
                  )}

                  {approval.estimatedCost && (
                    <div className="flex items-center space-x-2">
                      <DollarSign className="h-4 w-4" />
                      <div>
                        <p className="text-sm font-medium">Estimated Cost</p>
                        <p className="text-sm text-gray-600">${approval.estimatedCost.toLocaleString()}</p>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">People</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <p className="text-sm font-medium mb-2">Requested by</p>
                    <div className="flex items-center space-x-2">
                      <Avatar className="h-6 w-6">
                        <AvatarImage src={approval.requestedBy.avatar} />
                        <AvatarFallback>
                          {approval.requestedBy.name.split(' ').map(n => n[0]).join('')}
                        </AvatarFallback>
                      </Avatar>
                      <div>
                        <p className="text-sm font-medium">{approval.requestedBy.name}</p>
                        <p className="text-xs text-gray-600">{approval.requestedBy.email}</p>
                      </div>
                    </div>
                  </div>

                  {approval.assignedTo && (
                    <div>
                      <p className="text-sm font-medium mb-2">Assigned to</p>
                      <div className="flex items-center space-x-2">
                        <Avatar className="h-6 w-6">
                          <AvatarImage src={approval.assignedTo.avatar} />
                          <AvatarFallback>
                            {approval.assignedTo.name.split(' ').map(n => n[0]).join('')}
                          </AvatarFallback>
                        </Avatar>
                        <div>
                          <p className="text-sm font-medium">{approval.assignedTo.name}</p>
                          <p className="text-xs text-gray-600">{approval.assignedTo.email}</p>
                        </div>
                      </div>
                    </div>
                  )}
                </CardContent>
              </Card>

              {approval.tags && approval.tags.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-lg">Tags</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="flex flex-wrap gap-2">
                      {approval.tags.map(tag => (
                        <Badge key={tag} variant="outline" className="text-xs">
                          {tag}
                        </Badge>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="discussion" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center space-x-2">
                <MessageSquare className="h-5 w-5" />
                <span>Discussion</span>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {sortedComments.map(comment => (
                  <div key={comment.id} className="flex space-x-3">
                    <Avatar className="h-8 w-8">
                      <AvatarImage src={comment.author.avatar} />
                      <AvatarFallback>
                        {comment.author.name.split(' ').map(n => n[0]).join('')}
                      </AvatarFallback>
                    </Avatar>
                    <div className="flex-1 space-y-1">
                      <div className="flex items-center space-x-2">
                        <span className="text-sm font-medium">{comment.author.name}</span>
                        <span className="text-xs text-gray-500">{formatDate(comment.timestamp)}</span>
                        {comment.type === 'system' && (
                          <Badge variant="outline" className="text-xs">System</Badge>
                        )}
                        {comment.type === 'decision' && (
                          <Badge variant="outline" className="text-xs">Decision</Badge>
                        )}
                      </div>
                      <div className="text-sm text-gray-700 bg-gray-50 rounded-lg p-3">
                        {comment.content}
                      </div>
                      {comment.attachments && comment.attachments.length > 0 && (
                        <div className="flex flex-wrap gap-2 mt-2">
                          {comment.attachments.map(attachment => (
                            <Button
                              key={attachment.id}
                              variant="outline"
                              size="sm"
                              className="h-8"
                              onClick={() => window.open(attachment.url, '_blank')}
                            >
                              <FileText className="h-3 w-3 mr-1" />
                              {attachment.name}
                            </Button>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="attachments" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center space-x-2">
                <Upload className="h-5 w-5" />
                <span>Attachments</span>
              </CardTitle>
            </CardHeader>
            <CardContent>
              {attachments.length === 0 ? (
                <div className="text-center py-8 text-gray-500">
                  <FileText className="h-12 w-12 mx-auto mb-4" />
                  <p className="text-lg font-medium">No attachments</p>
                  <p className="text-sm">No files have been attached to this approval.</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {attachments.map(attachment => (
                    <div
                      key={attachment.id}
                      className="flex items-center justify-between p-3 border rounded-lg"
                    >
                      <div className="flex items-center space-x-3">
                        {getFileIcon(attachment.type)}
                        <div>
                          <p className="text-sm font-medium">{attachment.name}</p>
                          <p className="text-xs text-gray-500">
                            {formatFileSize(attachment.size)} •
                            Uploaded by {attachment.uploadedBy} •
                            {formatDate(attachment.uploadedAt)}
                          </p>
                        </div>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => window.open(attachment.url, '_blank')}
                      >
                        <Download className="h-4 w-4 mr-1" />
                        Download
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="history" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center space-x-2">
                <History className="h-5 w-5" />
                <span>Activity History</span>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {[
                  {
                    action: 'Created approval request',
                    user: approval.requestedBy.name,
                    timestamp: approval.createdAt,
                    type: 'created'
                  },
                  {
                    action: 'Assigned to reviewer',
                    user: 'System',
                    timestamp: approval.createdAt,
                    type: 'assigned'
                  },
                  ...(approval.status === 'in_review' ? [{
                    action: 'Started review',
                    user: approval.assignedTo?.name || 'Unknown',
                    timestamp: approval.updatedAt,
                    type: 'review_started'
                  }] : [])
                ].map((activity, index) => (
                  <div key={index} className="flex items-start space-x-3">
                    <div className="flex-shrink-0 w-2 h-2 bg-blue-500 rounded-full mt-2"></div>
                    <div className="flex-1">
                      <p className="text-sm font-medium">{activity.action}</p>
                      <p className="text-xs text-gray-500">
                        by {activity.user} • {formatDate(activity.timestamp)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}