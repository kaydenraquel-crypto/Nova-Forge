import { useState, useCallback, useEffect, useMemo } from 'react'
import { Comment } from '@/components/Approvals/CommentSystem'

export interface CommentActions {
  addComment: (content: string, parentId?: string, attachments?: File[]) => Promise<string>
  editComment: (commentId: string, content: string) => Promise<void>
  deleteComment: (commentId: string) => Promise<void>
  reactToComment: (commentId: string, emoji: string) => Promise<void>
  reportComment: (commentId: string, reason: string) => Promise<void>
  hideComment: (commentId: string) => Promise<void>
  pinComment: (commentId: string) => Promise<void>
  unpinComment: (commentId: string) => Promise<void>
}

export interface CommentFilters {
  showHidden?: boolean
  showSystem?: boolean
  sortBy?: 'oldest' | 'newest' | 'popular'
  authorFilter?: string
  dateRange?: string
}

export interface CommentStats {
  total: number
  visible: number
  hidden: number
  system: number
  userComments: number
  totalReactions: number
  totalAttachments: number
}

export interface UseCommentsOptions {
  approvalId: string
  currentUser?: {
    id: string
    name: string
    role: string
  }
  autoRefresh?: boolean
  refreshInterval?: number
  initialFilters?: CommentFilters
  allowReplies?: boolean
  allowReactions?: boolean
  allowAttachments?: boolean
  maxDepth?: number
}

export interface UseCommentsReturn {
  comments: Comment[]
  filteredComments: Comment[]
  commentThreads: {
    threads: Comment[]
    replies: Map<string, Comment[]>
  }
  loading: boolean
  error: string | null
  stats: CommentStats
  filters: CommentFilters
  actions: CommentActions
  setFilters: (filters: Partial<CommentFilters>) => void
  refresh: () => Promise<void>
}

// Mock API functions
const mockApi = {
  async fetchComments(approvalId: string): Promise<Comment[]> {
    await new Promise(resolve => setTimeout(resolve, 500))

    return [
      {
        id: 'comment-1',
        content: 'I need approval to deploy the new trading algorithm. All tests have passed and the code review is complete.',
        author: {
          id: 'alice.chen',
          name: 'Alice Chen',
          email: 'alice.chen@company.com'
        },
        createdAt: new Date('2024-02-15T10:30:00Z'),
        reactions: [
          { emoji: '👍', count: 2, users: ['bob.smith', 'carol.jones'] },
          { emoji: '❤️', count: 1, users: ['bob.smith'] }
        ]
      },
      {
        id: 'comment-2',
        content: 'System notification: Approval request has been assigned to reviewers Bob Smith and Carol Jones.',
        author: {
          id: 'system',
          name: 'System',
          email: 'system@company.com'
        },
        createdAt: new Date('2024-02-15T10:31:00Z'),
        isInternal: true
      },
      {
        id: 'comment-3',
        content: 'I\'ve reviewed the code changes and they look solid. The new risk management features are well implemented. @alice.chen can you confirm the rollback plan is ready?',
        author: {
          id: 'bob.smith',
          name: 'Bob Smith',
          email: 'bob.smith@company.com'
        },
        createdAt: new Date('2024-02-15T11:15:00Z'),
        mentions: ['alice.chen'],
        attachments: [
          {
            id: 'att-1',
            name: 'code-review-checklist.pdf',
            url: '/attachments/code-review-checklist.pdf',
            type: 'application/pdf',
            size: 245760
          }
        ]
      },
      {
        id: 'comment-4',
        content: 'Yes, the rollback plan is documented and tested. We can revert to v2.3.0 within 5 minutes if needed.',
        author: {
          id: 'alice.chen',
          name: 'Alice Chen',
          email: 'alice.chen@company.com'
        },
        createdAt: new Date('2024-02-15T11:25:00Z'),
        parentId: 'comment-3'
      },
      {
        id: 'comment-5',
        content: 'Can you provide more details about the performance impact? What are the expected latency changes for high-frequency trading operations?',
        author: {
          id: 'carol.jones',
          name: 'Carol Jones',
          email: 'carol.jones@company.com'
        },
        createdAt: new Date('2024-02-15T11:45:00Z'),
        isHighlighted: true
      },
      {
        id: 'comment-6',
        content: 'Based on our benchmarks, the new algorithm shows 15% improvement in execution latency and 8% reduction in slippage.',
        author: {
          id: 'alice.chen',
          name: 'Alice Chen',
          email: 'alice.chen@company.com'
        },
        createdAt: new Date('2024-02-15T12:00:00Z'),
        parentId: 'comment-5',
        attachments: [
          {
            id: 'att-2',
            name: 'performance-benchmarks.xlsx',
            url: '/attachments/performance-benchmarks.xlsx',
            type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            size: 1048576
          }
        ]
      },
      {
        id: 'comment-7',
        content: 'Excellent work! The performance improvements are impressive. I approve this deployment.',
        author: {
          id: 'carol.jones',
          name: 'Carol Jones',
          email: 'carol.jones@company.com'
        },
        createdAt: new Date('2024-02-15T12:15:00Z'),
        parentId: 'comment-6',
        reactions: [
          { emoji: '✅', count: 3, users: ['alice.chen', 'bob.smith', 'david.wong'] }
        ]
      },
      {
        id: 'comment-8',
        content: 'Just to confirm - have we tested this in the staging environment with real market data replay?',
        author: {
          id: 'david.wong',
          name: 'David Wong',
          email: 'david.wong@company.com'
        },
        createdAt: new Date('2024-02-15T12:30:00Z')
      },
      {
        id: 'comment-9',
        content: 'Yes, we ran a full week of market data replay in staging. All metrics look good and no anomalies detected.',
        author: {
          id: 'alice.chen',
          name: 'Alice Chen',
          email: 'alice.chen@company.com'
        },
        createdAt: new Date('2024-02-15T12:45:00Z'),
        parentId: 'comment-8'
      },
      {
        id: 'comment-10',
        content: 'System notification: Approval has been granted by all required reviewers.',
        author: {
          id: 'system',
          name: 'System',
          email: 'system@company.com'
        },
        createdAt: new Date('2024-02-15T13:00:00Z'),
        isInternal: true
      }
    ]
  },

  async addComment(
    approvalId: string,
    content: string,
    authorId: string,
    authorName: string,
    parentId?: string,
    attachments?: File[]
  ): Promise<string> {
    await new Promise(resolve => setTimeout(resolve, 300))
    const commentId = `comment-${Date.now()}`

    console.log(`Added comment to approval ${approvalId}:`, {
      id: commentId,
      content,
      authorId,
      authorName,
      parentId,
      attachments: attachments?.map(f => f.name)
    })

    return commentId
  },

  async editComment(commentId: string, content: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 300))
    console.log(`Edited comment ${commentId}:`, content)
  },

  async deleteComment(commentId: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 300))
    console.log(`Deleted comment ${commentId}`)
  },

  async reactToComment(commentId: string, emoji: string, userId: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 200))
    console.log(`User ${userId} reacted to comment ${commentId} with ${emoji}`)
  },

  async reportComment(commentId: string, reason: string, reporterId: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 300))
    console.log(`User ${reporterId} reported comment ${commentId}:`, reason)
  },

  async hideComment(commentId: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 300))
    console.log(`Hidden comment ${commentId}`)
  },

  async pinComment(commentId: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 300))
    console.log(`Pinned comment ${commentId}`)
  },

  async unpinComment(commentId: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 300))
    console.log(`Unpinned comment ${commentId}`)
  }
}

export function useComments(options: UseCommentsOptions): UseCommentsReturn {
  const {
    approvalId,
    currentUser,
    autoRefresh = false,
    refreshInterval = 30000,
    initialFilters = {},
    maxDepth = 3
  } = options

  const [comments, setComments] = useState<Comment[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filters, setFilters] = useState<CommentFilters>(initialFilters)

  // Filter comments based on current filters
  const filteredComments = useMemo(() => {
    let filtered = comments

    if (!filters.showHidden) {
      filtered = filtered.filter(comment => comment.status !== 'hidden')
    }

    if (!filters.showSystem) {
      filtered = filtered.filter(comment => !comment.isSystem)
    }

    if (filters.authorFilter) {
      filtered = filtered.filter(comment => {
        const authorName = comment.author?.name || comment.authorName || ''
        const authorId = comment.author?.id || comment.authorId || ''
        return authorName.toLowerCase().includes(filters.authorFilter!.toLowerCase()) ||
               authorId.toLowerCase().includes(filters.authorFilter!.toLowerCase())
      })
    }

    if (filters.dateRange) {
      const now = new Date()
      let dateThreshold = new Date()

      switch (filters.dateRange) {
        case '1d':
          dateThreshold.setDate(now.getDate() - 1)
          break
        case '7d':
          dateThreshold.setDate(now.getDate() - 7)
          break
        case '30d':
          dateThreshold.setDate(now.getDate() - 30)
          break
        default:
          dateThreshold = new Date(0)
      }

      filtered = filtered.filter(comment => comment.createdAt >= dateThreshold)
    }

    return filtered
  }, [comments, filters])

  // Organize comments into threads
  const commentThreads = useMemo(() => {
    const threads: Comment[] = []
    const replies = new Map<string, Comment[]>()

    // Separate top-level comments and replies
    filteredComments.forEach(comment => {
      if (comment.status === 'deleted') return

      if (comment.parentId) {
        if (!replies.has(comment.parentId)) {
          replies.set(comment.parentId, [])
        }
        replies.get(comment.parentId)!.push(comment)
      } else {
        threads.push(comment)
      }
    })

    // Sort based on filter preference
    const sortComments = (commentList: Comment[]) => {
      switch (filters.sortBy) {
        case 'newest':
          return commentList.sort((a, b) => b.createdAt.getTime() - a.createdAt.getTime())
        case 'popular':
          return commentList.sort((a, b) => {
            const aReactions = a.reactions?.reduce((sum, r) => sum + r.count, 0) || 0
            const bReactions = b.reactions?.reduce((sum, r) => sum + r.count, 0) || 0
            return bReactions - aReactions
          })
        case 'oldest':
        default:
          return commentList.sort((a, b) => a.createdAt.getTime() - b.createdAt.getTime())
      }
    }

    sortComments(threads)
    replies.forEach(replyList => sortComments(replyList))

    return { threads, replies }
  }, [filteredComments, filters.sortBy])

  // Calculate statistics
  const stats = useMemo((): CommentStats => {
    const total = comments.length
    const visible = comments.filter(c => c.status !== 'hidden' && c.status !== 'deleted').length
    const hidden = comments.filter(c => c.status === 'hidden').length
    const system = comments.filter(c => c.isSystem).length
    const userComments = comments.filter(c => !c.isSystem).length
    const totalReactions = comments.reduce((sum, c) =>
      sum + (c.reactions?.reduce((reactionSum, r) => reactionSum + r.count, 0) || 0), 0
    )
    const totalAttachments = comments.reduce((sum, c) => sum + (c.attachments?.length || 0), 0)

    return {
      total,
      visible,
      hidden,
      system,
      userComments,
      totalReactions,
      totalAttachments
    }
  }, [comments])

  // Fetch comments from API
  const refresh = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)
      const data = await mockApi.fetchComments(approvalId)
      setComments(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch comments')
    } finally {
      setLoading(false)
    }
  }, [approvalId])

  // Actions
  const actions: CommentActions = useMemo(() => ({
    addComment: async (content: string, parentId?: string, attachments?: File[]) => {
      if (!currentUser) throw new Error('User not authenticated')

      const commentId = await mockApi.addComment(
        approvalId,
        content,
        currentUser.id,
        currentUser.name,
        parentId,
        attachments
      )

      // Add optimistic update
      const newComment: Comment = {
        id: commentId,
        content,
        authorId: currentUser.id,
        authorName: currentUser.name,
        authorRole: currentUser.role,
        createdAt: new Date(),
        parentId,
        attachments: attachments?.map(file => ({
          id: `att-${Date.now()}`,
          name: file.name,
          url: URL.createObjectURL(file),
          type: file.type,
          size: file.size
        }))
      }

      setComments(prev => [...prev, newComment])
      return commentId
    },

    editComment: async (commentId: string, content: string) => {
      await mockApi.editComment(commentId, content)

      setComments(prev => prev.map(comment =>
        comment.id === commentId
          ? { ...comment, content, isEdited: true, updatedAt: new Date() }
          : comment
      ))
    },

    deleteComment: async (commentId: string) => {
      await mockApi.deleteComment(commentId)

      setComments(prev => prev.map(comment =>
        comment.id === commentId
          ? { ...comment, status: 'deleted' as const, content: '[Deleted]' }
          : comment
      ))
    },

    reactToComment: async (commentId: string, emoji: string) => {
      if (!currentUser) throw new Error('User not authenticated')

      await mockApi.reactToComment(commentId, emoji, currentUser.id)

      setComments(prev => prev.map(comment => {
        if (comment.id !== commentId) return comment

        const reactions = comment.reactions || []
        const existingReaction = reactions.find(r => r.emoji === emoji)

        if (existingReaction) {
          if (existingReaction.users.includes(currentUser.id)) {
            // Remove reaction
            existingReaction.count--
            existingReaction.users = existingReaction.users.filter(id => id !== currentUser.id)
            if (existingReaction.count === 0) {
              return {
                ...comment,
                reactions: reactions.filter(r => r.emoji !== emoji)
              }
            }
          } else {
            // Add reaction
            existingReaction.count++
            existingReaction.users.push(currentUser.id)
          }
        } else {
          // New reaction
          reactions.push({
            emoji,
            count: 1,
            users: [currentUser.id]
          })
        }

        return { ...comment, reactions: [...reactions] }
      }))
    },

    reportComment: async (commentId: string, reason: string) => {
      if (!currentUser) throw new Error('User not authenticated')
      await mockApi.reportComment(commentId, reason, currentUser.id)
    },

    hideComment: async (commentId: string) => {
      await mockApi.hideComment(commentId)

      setComments(prev => prev.map(comment =>
        comment.id === commentId
          ? { ...comment, status: 'hidden' as const }
          : comment
      ))
    },

    pinComment: async (commentId: string) => {
      await mockApi.pinComment(commentId)

      setComments(prev => prev.map(comment =>
        comment.id === commentId
          ? { ...comment, isHighlighted: true }
          : comment
      ))
    },

    unpinComment: async (commentId: string) => {
      await mockApi.unpinComment(commentId)

      setComments(prev => prev.map(comment =>
        comment.id === commentId
          ? { ...comment, isHighlighted: false }
          : comment
      ))
    }
  }), [approvalId, currentUser])

  // Update filters
  const updateFilters = useCallback((newFilters: Partial<CommentFilters>) => {
    setFilters(prev => ({ ...prev, ...newFilters }))
  }, [])

  // Initial load
  useEffect(() => {
    refresh()
  }, [refresh])

  // Auto refresh
  useEffect(() => {
    if (!autoRefresh) return

    const interval = setInterval(refresh, refreshInterval)
    return () => clearInterval(interval)
  }, [autoRefresh, refreshInterval, refresh])

  return {
    comments,
    filteredComments,
    commentThreads,
    loading,
    error,
    stats,
    filters,
    actions,
    setFilters: updateFilters,
    refresh
  }
}