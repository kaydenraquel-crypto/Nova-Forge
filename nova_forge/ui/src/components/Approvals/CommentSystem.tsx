"use client"

import React, { useState } from 'react'
import { MessageSquare, Reply, ThumbsUp, MoreHorizontal, Upload, X } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'

export interface Comment {
  id: string
  content: string
  author?: {
    id: string
    name: string
    email: string
    avatar?: string
  }
  // Alternative author fields for compatibility
  authorId?: string
  authorName?: string
  authorRole?: string
  createdAt: Date
  updatedAt?: Date
  parentId?: string
  replies?: Comment[]
  attachments?: {
    id: string
    name: string
    url: string
    type: string
    size: number
  }[]
  reactions?: {
    emoji: string
    count: number
    users: string[]
  }[]
  mentions?: string[]
  isInternal?: boolean
  isSystem?: boolean
  isEdited?: boolean
  isHighlighted?: boolean
  status?: 'active' | 'hidden' | 'deleted'
  likes?: number
  hasLiked?: boolean
}

interface CommentSystemProps {
  comments: Comment[]
  onAddComment: (content: string, parentId?: string, attachments?: File[]) => Promise<string>
  onUpdateComment: (id: string, content: string) => Promise<void>
  onDeleteComment: (id: string) => Promise<void>
  onLikeComment?: (id: string) => Promise<void>
  currentUser: {
    id: string
    name: string
    email: string
    avatar?: string
  }
  isLoading?: boolean
  canAddComments?: boolean
  canEditComments?: boolean
  canDeleteComments?: boolean
  maxAttachmentSize?: number
  allowedFileTypes?: string[]
}

export default function CommentSystem({
  comments,
  onAddComment,
  onUpdateComment,
  onDeleteComment,
  onLikeComment,
  currentUser,
  isLoading = false,
  canAddComments = true,
  canEditComments = true,
  canDeleteComments = false,
  maxAttachmentSize = 10 * 1024 * 1024, // 10MB
  allowedFileTypes = ['.pdf', '.doc', '.docx', '.txt', '.jpg', '.png', '.gif']
}: CommentSystemProps) {
  const [newComment, setNewComment] = useState('')
  const [replyingTo, setReplyingTo] = useState<string | null>(null)
  const [editingComment, setEditingComment] = useState<string | null>(null)
  const [editContent, setEditContent] = useState('')
  const [attachments, setAttachments] = useState<File[]>([])
  const [submitting, setSubmitting] = useState(false)

  const handleSubmitComment = async (content: string, parentId?: string) => {
    if (!content.trim()) return

    setSubmitting(true)
    try {
      await onAddComment(content, parentId, attachments)
      setNewComment('')
      setReplyingTo(null)
      setAttachments([])
    } catch (error) {
      console.error('Failed to add comment:', error)
    } finally {
      setSubmitting(false)
    }
  }

  const handleEditComment = async (id: string, content: string) => {
    if (!content.trim()) return

    setSubmitting(true)
    try {
      await onUpdateComment(id, content)
      setEditingComment(null)
      setEditContent('')
    } catch (error) {
      console.error('Failed to update comment:', error)
    } finally {
      setSubmitting(false)
    }
  }

  const handleFileUpload = (files: FileList | null) => {
    if (!files) return

    const validFiles = Array.from(files).filter(file => {
      const extension = '.' + file.name.split('.').pop()?.toLowerCase()
      return allowedFileTypes.includes(extension) && file.size <= maxAttachmentSize
    })

    setAttachments(prev => [...prev, ...validFiles])
  }

  const removeAttachment = (index: number) => {
    setAttachments(prev => prev.filter((_, i) => i !== index))
  }

  const renderComment = (comment: Comment, isReply = false) => {
    const isEditing = editingComment === comment.id
    const authorId = comment.author?.id || comment.authorId || ''
    const canEdit = canEditComments && authorId === currentUser.id
    const canDelete = canDeleteComments && authorId === currentUser.id

    return (
      <div key={comment.id} className={`${isReply ? 'ml-12' : ''} mb-4`}>
        <Card className="bg-white shadow-sm">
          <CardContent className="p-4">
            <div className="flex space-x-3">
              <Avatar className="h-8 w-8">
                <AvatarImage src={comment.author?.avatar} />
                <AvatarFallback>
                  {(comment.author?.name || comment.authorName || 'U').split(' ').map(n => n[0]).join('')}
                </AvatarFallback>
              </Avatar>

              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center space-x-2">
                    <span className="text-sm font-medium text-gray-900">
                      {comment.author?.name || comment.authorName || 'Unknown User'}
                    </span>
                    <span className="text-xs text-gray-500">
                      {comment.createdAt.toLocaleDateString()}
                    </span>
                    {comment.isInternal && (
                      <Badge variant="secondary" className="text-xs">
                        Internal
                      </Badge>
                    )}
                  </div>

                  {(canEdit || canDelete) && (
                    <Button variant="ghost" size="sm" className="h-8 w-8 p-0">
                      <MoreHorizontal className="h-4 w-4" />
                    </Button>
                  )}
                </div>

                {isEditing ? (
                  <div className="space-y-2">
                    <Textarea
                      value={editContent}
                      onChange={(e) => setEditContent(e.target.value)}
                      placeholder="Edit your comment..."
                      className="min-h-[80px]"
                    />
                    <div className="flex space-x-2">
                      <Button
                        size="sm"
                        onClick={() => handleEditComment(comment.id, editContent)}
                        disabled={submitting}
                      >
                        Save
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setEditingComment(null)
                          setEditContent('')
                        }}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="text-sm text-gray-700 whitespace-pre-wrap">
                    {comment.content}
                  </div>
                )}

                {comment.attachments && comment.attachments.length > 0 && (
                  <div className="mt-2 space-y-1">
                    {comment.attachments.map((attachment) => (
                      <div key={attachment.id} className="flex items-center space-x-2 text-xs text-blue-600">
                        <Upload className="h-3 w-3" />
                        <span>{attachment.name}</span>
                      </div>
                    ))}
                  </div>
                )}

                <div className="flex items-center space-x-4 mt-3">
                  {onLikeComment && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-6 text-xs text-gray-500 hover:text-blue-600"
                      onClick={() => onLikeComment(comment.id)}
                    >
                      <ThumbsUp className="h-3 w-3 mr-1" />
                      {comment.likes || 0}
                    </Button>
                  )}

                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-6 text-xs text-gray-500 hover:text-blue-600"
                    onClick={() => setReplyingTo(comment.id)}
                  >
                    <Reply className="h-3 w-3 mr-1" />
                    Reply
                  </Button>

                  {canEdit && (
                    <Button
                      variant="ghost"
                      size="sm"
                      className="h-6 text-xs text-gray-500 hover:text-blue-600"
                      onClick={() => {
                        setEditingComment(comment.id)
                        setEditContent(comment.content)
                      }}
                    >
                      Edit
                    </Button>
                  )}
                </div>

                {replyingTo === comment.id && (
                  <div className="mt-3 space-y-2">
                    <Textarea
                      placeholder="Write a reply..."
                      className="min-h-[80px]"
                      onChange={(e) => setNewComment(e.target.value)}
                    />
                    <div className="flex space-x-2">
                      <Button
                        size="sm"
                        onClick={() => handleSubmitComment(newComment, comment.id)}
                        disabled={submitting || !newComment.trim()}
                      >
                        Reply
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => setReplyingTo(null)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </CardContent>
        </Card>

        {comment.replies && comment.replies.map(reply => renderComment(reply, true))}
      </div>
    )
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="animate-pulse">
          <div className="h-4 bg-gray-200 rounded w-1/4 mb-2"></div>
          <div className="h-20 bg-gray-200 rounded"></div>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center space-x-2 mb-4">
        <MessageSquare className="h-5 w-5 text-gray-600" />
        <span className="text-lg font-medium text-gray-900">
          Comments ({comments.length})
        </span>
      </div>

      {canAddComments && (
        <Card className="bg-gray-50">
          <CardContent className="p-4">
            <div className="space-y-3">
              <Textarea
                placeholder="Add a comment..."
                value={newComment}
                onChange={(e) => setNewComment(e.target.value)}
                className="min-h-[100px] bg-white"
              />

              {attachments.length > 0 && (
                <div className="space-y-2">
                  {attachments.map((file, index) => (
                    <div key={index} className="flex items-center space-x-2 bg-white p-2 rounded border">
                      <Upload className="h-4 w-4 text-gray-500" />
                      <span className="text-sm text-gray-700 flex-1">{file.name}</span>
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-6 w-6 p-0"
                        onClick={() => removeAttachment(index)}
                      >
                        <X className="h-3 w-3" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}

              <div className="flex items-center justify-between">
                <div className="flex space-x-2">
                  <input
                    type="file"
                    multiple
                    accept={allowedFileTypes.join(',')}
                    onChange={(e) => handleFileUpload(e.target.files)}
                    className="hidden"
                    id="comment-file-upload"
                  />
                  <label htmlFor="comment-file-upload">
                    <Button variant="outline" size="sm" asChild>
                      <span className="cursor-pointer">
                        <Upload className="h-4 w-4 mr-1" />
                        Attach Files
                      </span>
                    </Button>
                  </label>
                </div>

                <Button
                  onClick={() => handleSubmitComment(newComment)}
                  disabled={submitting || !newComment.trim()}
                >
                  {submitting ? 'Posting...' : 'Post Comment'}
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="space-y-4">
        {comments.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            No comments yet. Be the first to comment!
          </div>
        ) : (
          comments.map(comment => renderComment(comment))
        )}
      </div>
    </div>
  )
}