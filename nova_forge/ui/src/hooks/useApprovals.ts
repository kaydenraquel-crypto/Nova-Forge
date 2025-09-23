import { useState, useCallback, useEffect, useMemo } from 'react'
import { ApprovalItem } from '@/components/Approvals/ApprovalQueue'

export interface ApprovalFilters {
  status?: string
  priority?: string
  type?: string
  assignedToMe?: boolean
  search?: string
  dateRange?: string
}

export interface ApprovalStats {
  total: number
  pending: number
  inReview: number
  approved: number
  rejected: number
  escalated: number
  assignedToMe: number
  overdue: number
  averageResolutionTime: number
  approvalRate: number
}

export interface ApprovalActions {
  approve: (approvalId: string, comment?: string) => Promise<void>
  reject: (approvalId: string, comment: string) => Promise<void>
  escalate: (approvalId: string, escalateTo: string, comment?: string) => Promise<void>
  assign: (approvalId: string, assigneeId: string) => Promise<void>
  bulkApprove: (approvalIds: string[], comment?: string) => Promise<void>
  bulkReject: (approvalIds: string[], comment: string) => Promise<void>
  bulkEscalate: (approvalIds: string[], escalateTo: string, comment?: string) => Promise<void>
  addComment: (approvalId: string, comment: string) => Promise<void>
  updateApproval: (approvalId: string, updates: Partial<ApprovalItem>) => Promise<void>
}

export interface UseApprovalsOptions {
  currentUser?: {
    id: string
    name: string
    role: string
  }
  autoRefresh?: boolean
  refreshInterval?: number
  initialFilters?: ApprovalFilters
}

export interface UseApprovalsReturn {
  approvals: ApprovalItem[]
  filteredApprovals: ApprovalItem[]
  loading: boolean
  error: string | null
  stats: ApprovalStats
  filters: ApprovalFilters
  actions: ApprovalActions
  setFilters: (filters: Partial<ApprovalFilters>) => void
  refresh: () => Promise<void>
  createApproval: (approval: Omit<ApprovalItem, 'id' | 'createdAt' | 'updatedAt'>) => Promise<string>
}

// Mock API functions
const mockApi = {
  async fetchApprovals(): Promise<ApprovalItem[]> {
    // Simulate API delay
    await new Promise(resolve => setTimeout(resolve, 1000))

    return [
      {
        id: 'app-001',
        title: 'Deploy Trading Algorithm v2.3.1 to Production',
        description: 'Deploy the updated trading algorithm with enhanced risk management features to the production environment. This includes new position sizing logic and improved volatility calculations.',
        type: 'deployment',
        priority: 'high',
        status: 'pending',
        requestedBy: {
          id: 'alice.chen',
          name: 'Alice Chen',
          email: 'alice.chen@company.com'
        },
        assignedTo: {
          id: 'bob.smith',
          name: 'Bob Smith',
          email: 'bob.smith@company.com'
        },
        createdAt: '2024-02-15T10:30:00Z',
        updatedAt: '2024-02-15T11:15:00Z',
        dueDate: '2024-02-15T18:00:00Z',
        estimatedReviewTime: 120,
        tags: ['production', 'trading', 'algorithm', 'risk-management'],
        metadata: {
          environment: 'production',
          service: 'trading-engine',
          impact: 'high',
          riskLevel: 'medium',
          changeSize: 'medium'
        },
        comments: 3,
        attachments: 2,
        escalationPath: ['senior-manager', 'director', 'cto'],
        timeInQueue: 165
      },
      {
        id: 'app-002',
        title: 'Grant Premium Market Data Access',
        description: 'Request access to premium market data feeds for enhanced trading analysis and real-time pricing information.',
        type: 'user_access',
        priority: 'medium',
        status: 'in_review',
        requestedBy: {
          id: 'david.wong',
          name: 'David Wong',
          email: 'david.wong@company.com'
        },
        assignedTo: {
          id: 'eva.brown',
          name: 'Eva Brown',
          email: 'eva.brown@company.com'
        },
        createdAt: '2024-02-15T09:45:00Z',
        updatedAt: '2024-02-15T12:30:00Z',
        dueDate: '2024-02-16T17:00:00Z',
        estimatedReviewTime: 60,
        tags: ['api', 'market-data', 'premium', 'access'],
        metadata: {
          service: 'market-data-api',
          impact: 'medium',
          riskLevel: 'low',
          changeSize: 'small'
        },
        comments: 1,
        attachments: 0,
        escalationPath: ['manager', 'senior-manager'],
        timeInQueue: 285
      },
      {
        id: 'app-003',
        title: 'Emergency Risk Limit Configuration Change',
        description: 'Urgent update to risk management parameters due to increased market volatility. Need to adjust position limits and stop-loss thresholds.',
        type: 'configuration',
        priority: 'critical',
        status: 'escalated',
        requestedBy: {
          id: 'frank.miller',
          name: 'Frank Miller',
          email: 'frank.miller@company.com'
        },
        assignedTo: {
          id: 'helen.taylor',
          name: 'Helen Taylor',
          email: 'helen.taylor@company.com'
        },
        createdAt: '2024-02-15T12:00:00Z',
        updatedAt: '2024-02-15T13:00:00Z',
        dueDate: '2024-02-15T15:00:00Z',
        estimatedReviewTime: 30,
        tags: ['urgent', 'risk-management', 'configuration', 'limits'],
        metadata: {
          environment: 'production',
          service: 'risk-engine',
          impact: 'high',
          riskLevel: 'high',
          changeSize: 'small'
        },
        comments: 5,
        attachments: 1,
        escalationPath: ['director', 'cto'],
        timeInQueue: 90
      },
      {
        id: 'app-004',
        title: 'Budget Approval for New Trading Infrastructure',
        description: 'Request approval for $150,000 budget allocation for upgrading trading infrastructure hardware and software licenses.',
        type: 'budget',
        priority: 'medium',
        status: 'pending',
        requestedBy: {
          id: 'grace.lee',
          name: 'Grace Lee',
          email: 'grace.lee@company.com'
        },
        createdAt: '2024-02-14T16:20:00Z',
        updatedAt: '2024-02-14T16:20:00Z',
        dueDate: '2024-02-20T17:00:00Z',
        estimatedReviewTime: 240,
        tags: ['budget', 'infrastructure', 'hardware', 'licenses'],
        metadata: {
          impact: 'medium',
          riskLevel: 'low',
          changeSize: 'large'
        },
        comments: 0,
        attachments: 3,
        escalationPath: ['manager', 'director', 'cfo'],
        timeInQueue: 1200
      },
      {
        id: 'app-005',
        title: 'Security Review for New API Endpoints',
        description: 'Security team review required for new REST API endpoints that will expose trading data to external clients.',
        type: 'security',
        priority: 'high',
        status: 'approved',
        requestedBy: {
          id: 'ivan.petrov',
          name: 'Ivan Petrov',
          email: 'ivan.petrov@company.com'
        },
        assignedTo: {
          id: 'jack.wilson',
          name: 'Jack Wilson',
          email: 'jack.wilson@company.com'
        },
        createdAt: '2024-02-13T14:30:00Z',
        updatedAt: '2024-02-14T10:45:00Z',
        dueDate: '2024-02-16T12:00:00Z',
        estimatedReviewTime: 180,
        tags: ['security', 'api', 'endpoints', 'external'],
        metadata: {
          service: 'trading-api',
          impact: 'high',
          riskLevel: 'medium',
          changeSize: 'medium'
        },
        comments: 8,
        attachments: 4,
        escalationPath: ['security-manager', 'ciso'],
        timeInQueue: 1260
      }
    ]
  },

  async approveApproval(approvalId: string, comment?: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 500))
    console.log(`Approved approval ${approvalId}${comment ? ` with comment: ${comment}` : ''}`)
  },

  async rejectApproval(approvalId: string, comment: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 500))
    console.log(`Rejected approval ${approvalId} with comment: ${comment}`)
  },

  async escalateApproval(approvalId: string, escalateTo: string, comment?: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 500))
    console.log(`Escalated approval ${approvalId} to ${escalateTo}${comment ? ` with comment: ${comment}` : ''}`)
  },

  async assignApproval(approvalId: string, assigneeId: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 500))
    console.log(`Assigned approval ${approvalId} to ${assigneeId}`)
  },

  async addComment(approvalId: string, comment: string): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 300))
    console.log(`Added comment to approval ${approvalId}: ${comment}`)
  },

  async updateApproval(approvalId: string, updates: Partial<ApprovalItem>): Promise<void> {
    await new Promise(resolve => setTimeout(resolve, 500))
    console.log(`Updated approval ${approvalId}:`, updates)
  },

  async createApproval(approval: Omit<ApprovalItem, 'id' | 'createdAt' | 'updatedAt'>): Promise<string> {
    await new Promise(resolve => setTimeout(resolve, 500))
    const id = `app-${Date.now()}`
    console.log(`Created approval ${id}:`, approval)
    return id
  }
}

export function useApprovals(options: UseApprovalsOptions = {}): UseApprovalsReturn {
  const {
    currentUser,
    autoRefresh = false,
    refreshInterval = 30000,
    initialFilters = {}
  } = options

  const [approvals, setApprovals] = useState<ApprovalItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [filters, setFilters] = useState<ApprovalFilters>(initialFilters)

  // Filter approvals based on current filters
  const filteredApprovals = useMemo(() => {
    let filtered = approvals

    if (filters.status && filters.status !== 'all') {
      filtered = filtered.filter(approval => approval.status === filters.status)
    }

    if (filters.priority && filters.priority !== 'all') {
      filtered = filtered.filter(approval => approval.priority === filters.priority)
    }

    if (filters.type && filters.type !== 'all') {
      filtered = filtered.filter(approval => approval.type === filters.type)
    }

    if (filters.assignedToMe && currentUser) {
      filtered = filtered.filter(approval => approval.assignedTo?.id === currentUser.id)
    }

    if (filters.search) {
      const searchLower = filters.search.toLowerCase()
      filtered = filtered.filter(approval =>
        approval.title.toLowerCase().includes(searchLower) ||
        approval.description.toLowerCase().includes(searchLower) ||
        approval.requestedBy.name.toLowerCase().includes(searchLower) ||
        approval.tags.some(tag => tag.toLowerCase().includes(searchLower))
      )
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
        case '90d':
          dateThreshold.setDate(now.getDate() - 90)
          break
        default:
          dateThreshold = new Date(0)
      }

      filtered = filtered.filter(approval =>
        new Date(approval.createdAt) >= dateThreshold
      )
    }

    return filtered
  }, [approvals, filters, currentUser])

  // Calculate statistics
  const stats = useMemo((): ApprovalStats => {
    const total = approvals.length
    const pending = approvals.filter(a => a.status === 'pending').length
    const inReview = approvals.filter(a => a.status === 'in_review').length
    const approved = approvals.filter(a => a.status === 'approved').length
    const rejected = approvals.filter(a => a.status === 'rejected').length
    const escalated = approvals.filter(a => a.status === 'escalated').length
    const assignedToMe = currentUser ? approvals.filter(a => a.assignedTo?.id === currentUser.id).length : 0
    const overdue = approvals.filter(a => a.dueDate && new Date(a.dueDate) < new Date()).length

    const completedApprovals = approvals.filter(a => a.status === 'approved' || a.status === 'rejected')
    const averageResolutionTime = completedApprovals.length > 0
      ? completedApprovals.reduce((sum, approval) => {
          const created = new Date(approval.createdAt).getTime()
          const updated = new Date(approval.updatedAt).getTime()
          return sum + (updated - created) / (1000 * 60 * 60) // hours
        }, 0) / completedApprovals.length
      : 0

    const approvalRate = total > 0 ? (approved / total) * 100 : 0

    return {
      total,
      pending,
      inReview,
      approved,
      rejected,
      escalated,
      assignedToMe,
      overdue,
      averageResolutionTime,
      approvalRate
    }
  }, [approvals, currentUser])

  // Fetch approvals from API
  const refresh = useCallback(async () => {
    try {
      setLoading(true)
      setError(null)
      const data = await mockApi.fetchApprovals()
      setApprovals(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch approvals')
    } finally {
      setLoading(false)
    }
  }, [])

  // Actions
  const actions: ApprovalActions = useMemo(() => ({
    approve: async (approvalId: string, comment?: string) => {
      await mockApi.approveApproval(approvalId, comment)
      await refresh()
    },

    reject: async (approvalId: string, comment: string) => {
      await mockApi.rejectApproval(approvalId, comment)
      await refresh()
    },

    escalate: async (approvalId: string, escalateTo: string, comment?: string) => {
      await mockApi.escalateApproval(approvalId, escalateTo, comment)
      await refresh()
    },

    assign: async (approvalId: string, assigneeId: string) => {
      await mockApi.assignApproval(approvalId, assigneeId)
      await refresh()
    },

    bulkApprove: async (approvalIds: string[], comment?: string) => {
      await Promise.all(approvalIds.map(id => mockApi.approveApproval(id, comment)))
      await refresh()
    },

    bulkReject: async (approvalIds: string[], comment: string) => {
      await Promise.all(approvalIds.map(id => mockApi.rejectApproval(id, comment)))
      await refresh()
    },

    bulkEscalate: async (approvalIds: string[], escalateTo: string, comment?: string) => {
      await Promise.all(approvalIds.map(id => mockApi.escalateApproval(id, escalateTo, comment)))
      await refresh()
    },

    addComment: async (approvalId: string, comment: string) => {
      await mockApi.addComment(approvalId, comment)
      // Note: In a real app, you might want to refresh only the specific approval
      await refresh()
    },

    updateApproval: async (approvalId: string, updates: Partial<ApprovalItem>) => {
      await mockApi.updateApproval(approvalId, updates)
      await refresh()
    }
  }), [refresh])

  // Create approval
  const createApproval = useCallback(async (approval: Omit<ApprovalItem, 'id' | 'createdAt' | 'updatedAt'>): Promise<string> => {
    const id = await mockApi.createApproval(approval)
    await refresh()
    return id
  }, [refresh])

  // Update filters
  const updateFilters = useCallback((newFilters: Partial<ApprovalFilters>) => {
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
    approvals,
    filteredApprovals,
    loading,
    error,
    stats,
    filters,
    actions,
    setFilters: updateFilters,
    refresh,
    createApproval
  }
}