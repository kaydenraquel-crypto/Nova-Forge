"use client"

import React, { useState, useRef } from 'react'
import {
  CheckCircle,
  XCircle,
  Edit3,
  AlertTriangle,
  MessageSquare,
  Upload,
  FileText,
  X,
  Send,
  Paperclip,
  Clock,
  User,
  Shield,
  Eye
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import { Label } from '@/components/ui/label'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { Checkbox } from '@/components/ui/checkbox'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { cn } from '@/lib/utils'
import { ApprovalItem } from './ApprovalQueue'

interface ReviewInterfaceProps {
  approval: ApprovalItem
  onSubmitReview?: (decision: ReviewDecision) => void
  onSaveDraft?: (decision: Partial<ReviewDecision>) => void
  onCancel?: () => void
  currentUser?: {
    id: string
    name: string
    email: string
    avatar?: string
    role: string
  }
  className?: string
}

interface ReviewDecision {
  decision: 'approve' | 'reject' | 'request_changes' | 'escalate'
  comment: string
  attachments: File[]
  escalationReason?: string
  escalateTo?: string
  conditions?: string[]
  followUpRequired?: boolean
  followUpDate?: string
  priority?: 'low' | 'medium' | 'high' | 'critical'
  tags?: string[]
}

interface ChecklistItem {
  id: string
  label: string
  checked: boolean
  required: boolean
  category: string
}

const mockChecklistItems: ChecklistItem[] = [
  { id: 'security-1', label: 'Security review completed', checked: false, required: true, category: 'Security' },
  { id: 'security-2', label: 'Vulnerability scan passed', checked: false, required: true, category: 'Security' },
  { id: 'security-3', label: 'Access controls validated', checked: false, required: false, category: 'Security' },
  { id: 'compliance-1', label: 'Compliance requirements met', checked: false, required: true, category: 'Compliance' },
  { id: 'compliance-2', label: 'Data privacy assessed', checked: false, required: false, category: 'Compliance' },
  { id: 'technical-1', label: 'Code review completed', checked: false, required: true, category: 'Technical' },
  { id: 'technical-2', label: 'Tests passing', checked: false, required: true, category: 'Technical' },
  { id: 'technical-3', label: 'Performance validated', checked: false, required: false, category: 'Technical' },
  { id: 'business-1', label: 'Business impact assessed', checked: false, required: true, category: 'Business' },
  { id: 'business-2', label: 'Stakeholder approval obtained', checked: false, required: false, category: 'Business' }
]

const escalationUsers = [
  { id: 'manager-1', name: 'Sarah Johnson', role: 'Engineering Manager' },
  { id: 'lead-1', name: 'Mike Chen', role: 'Tech Lead' },
  { id: 'security-1', name: 'Alex Rivera', role: 'Security Lead' },
  { id: 'architect-1', name: 'Emily Brown', role: 'Solution Architect' }
]

export function ReviewInterface({
  approval,
  onSubmitReview,
  onSaveDraft,
  onCancel,
  currentUser,
  className
}: ReviewInterfaceProps) {
  const [decision, setDecision] = useState<ReviewDecision['decision']>()
  const [comment, setComment] = useState('')
  const [attachments, setAttachments] = useState<File[]>([])
  const [escalationReason, setEscalationReason] = useState('')
  const [escalateTo, setEscalateTo] = useState('')
  const [conditions, setConditions] = useState<string[]>([])
  const [followUpRequired, setFollowUpRequired] = useState(false)
  const [followUpDate, setFollowUpDate] = useState('')
  const [priority, setPriority] = useState<ReviewDecision['priority']>()
  const [tags, setTags] = useState<string[]>([])
  const [checklist, setChecklist] = useState<ChecklistItem[]>(mockChecklistItems)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleChecklistChange = (itemId: string, checked: boolean) => {
    setChecklist(prev => prev.map(item =>
      item.id === itemId ? { ...item, checked } : item
    ))
  }

  const handleFileUpload = (files: FileList | null) => {
    if (files) {
      const newFiles = Array.from(files)
      setAttachments(prev => [...prev, ...newFiles])
    }
  }

  const removeAttachment = (index: number) => {
    setAttachments(prev => prev.filter((_, i) => i !== index))
  }

  const addCondition = () => {
    setConditions(prev => [...prev, ''])
  }

  const updateCondition = (index: number, value: string) => {
    setConditions(prev => prev.map((condition, i) => i === index ? value : condition))
  }

  const removeCondition = (index: number) => {
    setConditions(prev => prev.filter((_, i) => i !== index))
  }

  const getDecisionColor = (decision: ReviewDecision['decision']) => {
    switch (decision) {
      case 'approve': return 'bg-green-100 text-green-800 border-green-200'
      case 'reject': return 'bg-red-100 text-red-800 border-red-200'
      case 'request_changes': return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      case 'escalate': return 'bg-purple-100 text-purple-800 border-purple-200'
      default: return 'bg-gray-100 text-gray-800 border-gray-200'
    }
  }

  const getDecisionIcon = (decision: ReviewDecision['decision']) => {
    switch (decision) {
      case 'approve': return <CheckCircle className="h-4 w-4" />
      case 'reject': return <XCircle className="h-4 w-4" />
      case 'request_changes': return <Edit3 className="h-4 w-4" />
      case 'escalate': return <AlertTriangle className="h-4 w-4" />
      default: return <Eye className="h-4 w-4" />
    }
  }

  const requiredChecklistItems = checklist.filter(item => item.required)
  const completedRequiredItems = requiredChecklistItems.filter(item => item.checked)
  const canApprove = decision === 'approve' ? completedRequiredItems.length === requiredChecklistItems.length : true
  const canSubmit = decision && comment.trim() && canApprove

  const handleSubmit = async () => {
    if (!canSubmit || !decision) return

    setIsSubmitting(true)

    const reviewDecision: ReviewDecision = {
      decision,
      comment: comment.trim(),
      attachments,
      escalationReason: decision === 'escalate' ? escalationReason : undefined,
      escalateTo: decision === 'escalate' ? escalateTo : undefined,
      conditions: conditions.filter(c => c.trim()),
      followUpRequired,
      followUpDate: followUpDate || undefined,
      priority,
      tags
    }

    try {
      await onSubmitReview?.(reviewDecision)
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleSaveDraft = () => {
    const draft: Partial<ReviewDecision> = {
      decision,
      comment: comment.trim(),
      escalationReason: escalationReason || undefined,
      escalateTo: escalateTo || undefined,
      conditions: conditions.filter(c => c.trim()),
      followUpRequired,
      followUpDate: followUpDate || undefined,
      priority,
      tags
    }
    onSaveDraft?.(draft)
  }

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }

  return (
    <div className={cn("w-full max-w-4xl mx-auto space-y-6", className)}>
      {/* Header */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle className="flex items-center space-x-2">
              <Eye className="h-5 w-5" />
              <span>Review: {approval.title}</span>
            </CardTitle>
            {currentUser && (
              <div className="flex items-center space-x-2">
                <Avatar className="h-6 w-6">
                  <AvatarImage src={currentUser.avatar} />
                  <AvatarFallback>
                    {currentUser.name.split(' ').map(n => n[0]).join('')}
                  </AvatarFallback>
                </Avatar>
                <div className="text-sm">
                  <p className="font-medium">{currentUser.name}</p>
                  <p className="text-gray-500">{currentUser.role}</p>
                </div>
              </div>
            )}
          </div>
        </CardHeader>
        <CardContent>
          <div className="text-sm text-gray-600 space-y-1">
            <p><strong>Request ID:</strong> {approval.id}</p>
            <p><strong>Type:</strong> {approval.type.replace('_', ' ')}</p>
            <p><strong>Priority:</strong> {approval.priority}</p>
            <p><strong>Requested by:</strong> {approval.requestedBy.name}</p>
          </div>
        </CardContent>
      </Card>

      {/* Decision Selection */}
      <Card>
        <CardHeader>
          <CardTitle>Review Decision</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <RadioGroup value={decision} onValueChange={(value) => setDecision(value as ReviewDecision['decision'])}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[
                { value: 'approve', label: 'Approve', description: 'Grant approval for this request' },
                { value: 'reject', label: 'Reject', description: 'Deny this request' },
                { value: 'request_changes', label: 'Request Changes', description: 'Ask for modifications' },
                { value: 'escalate', label: 'Escalate', description: 'Forward to higher authority' }
              ].map(option => (
                <div key={option.value} className="flex items-start space-x-3">
                  <RadioGroupItem value={option.value} id={option.value} className="mt-1" />
                  <Label htmlFor={option.value} className="flex-1 cursor-pointer">
                    <div className={cn(
                      "p-3 rounded-lg border-2 transition-colors",
                      decision === option.value
                        ? getDecisionColor(option.value as ReviewDecision['decision'])
                        : "border-gray-200 hover:border-gray-300"
                    )}>
                      <div className="flex items-center space-x-2 mb-1">
                        {getDecisionIcon(option.value as ReviewDecision['decision'])}
                        <span className="font-medium">{option.label}</span>
                      </div>
                      <p className="text-sm text-gray-600">{option.description}</p>
                    </div>
                  </Label>
                </div>
              ))}
            </div>
          </RadioGroup>
        </CardContent>
      </Card>

      {/* Checklist */}
      {decision === 'approve' && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center justify-between">
              <span>Review Checklist</span>
              <Badge variant="outline">
                {completedRequiredItems.length}/{requiredChecklistItems.length} required
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {Object.entries(
                checklist.reduce((acc, item) => {
                  if (!acc[item.category]) acc[item.category] = []
                  acc[item.category].push(item)
                  return acc
                }, {} as Record<string, ChecklistItem[]>)
              ).map(([category, items]) => (
                <div key={category}>
                  <h4 className="font-medium text-gray-900 mb-2">{category}</h4>
                  <div className="space-y-2">
                    {items.map(item => (
                      <div key={item.id} className="flex items-center space-x-2">
                        <Checkbox
                          id={item.id}
                          checked={item.checked}
                          onCheckedChange={(checked) => handleChecklistChange(item.id, !!checked)}
                        />
                        <Label htmlFor={item.id} className="flex-1 cursor-pointer">
                          {item.label}
                          {item.required && <span className="text-red-500 ml-1">*</span>}
                        </Label>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>

            {!canApprove && (
              <Alert className="mt-4">
                <AlertTriangle className="h-4 w-4" />
                <AlertDescription>
                  Please complete all required checklist items before approving.
                </AlertDescription>
              </Alert>
            )}
          </CardContent>
        </Card>
      )}

      {/* Escalation Details */}
      {decision === 'escalate' && (
        <Card>
          <CardHeader>
            <CardTitle>Escalation Details</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <Label htmlFor="escalation-reason">Reason for Escalation</Label>
              <Textarea
                id="escalation-reason"
                placeholder="Explain why this requires escalation..."
                value={escalationReason}
                onChange={(e) => setEscalationReason(e.target.value)}
                className="mt-1"
              />
            </div>

            <div>
              <Label htmlFor="escalate-to">Escalate To</Label>
              <Select value={escalateTo} onValueChange={setEscalateTo}>
                <SelectTrigger className="mt-1">
                  <SelectValue placeholder="Select person to escalate to" />
                </SelectTrigger>
                <SelectContent>
                  {escalationUsers.map(user => (
                    <SelectItem key={user.id} value={user.id}>
                      <div>
                        <div className="font-medium">{user.name}</div>
                        <div className="text-sm text-gray-500">{user.role}</div>
                      </div>
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Comment */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center space-x-2">
            <MessageSquare className="h-5 w-5" />
            <span>Review Comment</span>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <Label htmlFor="comment">Comment *</Label>
            <Textarea
              id="comment"
              placeholder="Provide detailed feedback and reasoning for your decision..."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              className="mt-1 min-h-[120px]"
              required
            />
          </div>

          {/* Conditions */}
          {(decision === 'approve' || decision === 'request_changes') && (
            <div>
              <div className="flex items-center justify-between mb-2">
                <Label>Conditions / Requirements</Label>
                <Button size="sm" variant="outline" onClick={addCondition}>
                  Add Condition
                </Button>
              </div>
              {conditions.map((condition, index) => (
                <div key={index} className="flex items-center space-x-2 mb-2">
                  <Textarea
                    placeholder="Enter condition or requirement..."
                    value={condition}
                    onChange={(e) => updateCondition(index, e.target.value)}
                    className="flex-1"
                    rows={2}
                  />
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => removeCondition(index)}
                  >
                    <X className="h-4 w-4" />
                  </Button>
                </div>
              ))}
            </div>
          )}

          {/* Follow-up */}
          <div className="flex items-center space-x-2">
            <Checkbox
              id="follow-up"
              checked={followUpRequired}
              onCheckedChange={(checked) => setFollowUpRequired(!!checked)}
            />
            <Label htmlFor="follow-up">Requires follow-up review</Label>
          </div>

          {followUpRequired && (
            <div>
              <Label htmlFor="follow-up-date">Follow-up Date</Label>
              <input
                id="follow-up-date"
                type="date"
                value={followUpDate}
                onChange={(e) => setFollowUpDate(e.target.value)}
                className="mt-1 block w-full rounded-md border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Attachments */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center space-x-2">
            <Paperclip className="h-5 w-5" />
            <span>Attachments</span>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              onChange={(e) => handleFileUpload(e.target.files)}
              className="hidden"
            />
            <Button
              variant="outline"
              onClick={() => fileInputRef.current?.click()}
              className="w-full"
            >
              <Upload className="h-4 w-4 mr-2" />
              Upload Files
            </Button>
          </div>

          {attachments.length > 0 && (
            <div className="space-y-2">
              {attachments.map((file, index) => (
                <div key={index} className="flex items-center justify-between p-2 border rounded">
                  <div className="flex items-center space-x-2">
                    <FileText className="h-4 w-4" />
                    <span className="text-sm">{file.name}</span>
                    <span className="text-xs text-gray-500">({formatFileSize(file.size)})</span>
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => removeAttachment(index)}
                  >
                    <X className="h-4 w-4" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Actions */}
      <Card>
        <CardContent className="pt-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <Button variant="outline" onClick={handleSaveDraft}>
                Save Draft
              </Button>
              <Button variant="ghost" onClick={onCancel}>
                Cancel
              </Button>
            </div>

            <div className="flex items-center space-x-2">
              {!canSubmit && (
                <span className="text-sm text-gray-500">
                  {!decision && "Select a decision"}
                  {decision && !comment.trim() && "Add a comment"}
                  {decision === 'approve' && !canApprove && "Complete required checklist"}
                </span>
              )}
              <Button
                onClick={handleSubmit}
                disabled={!canSubmit || isSubmitting}
                className={cn(
                  decision === 'approve' && "bg-green-600 hover:bg-green-700",
                  decision === 'reject' && "bg-red-600 hover:bg-red-700",
                  decision === 'request_changes' && "bg-yellow-600 hover:bg-yellow-700",
                  decision === 'escalate' && "bg-purple-600 hover:bg-purple-700"
                )}
              >
                {isSubmitting ? (
                  <Clock className="h-4 w-4 mr-2 animate-spin" />
                ) : (
                  <Send className="h-4 w-4 mr-2" />
                )}
                Submit Review
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}