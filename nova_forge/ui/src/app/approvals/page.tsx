"use client"

import { useState } from 'react'
import { ApprovalQueue, ApprovalItem } from '@/components/Approvals/ApprovalQueue'
import { ApprovalDetails } from '@/components/Approvals/ApprovalDetails'
import { ReviewInterface } from '@/components/Approvals/ReviewInterface'

const mockApprovals: ApprovalItem[] = [
  {
    id: 'APR-001',
    title: 'Production Deployment - API Gateway v2.1.0',
    description: 'Deploy new API Gateway version with enhanced security features and rate limiting improvements. This deployment includes breaking changes that require coordination with client teams.',
    type: 'deployment',
    priority: 'high',
    status: 'pending',
    requestedBy: {
      id: 'user-1',
      name: 'Sarah Johnson',
      email: 'sarah.johnson@company.com',
      avatar: '/avatars/sarah.jpg'
    },
    assignedTo: {
      id: 'user-2',
      name: 'Mike Chen',
      email: 'mike.chen@company.com',
      avatar: '/avatars/mike.jpg'
    },
    createdAt: '2024-02-15T09:00:00Z',
    updatedAt: '2024-02-15T09:00:00Z',
    dueDate: '2024-02-20T17:00:00Z',
    estimatedCost: 15000,
    businessJustification: 'Critical security updates required to address recent vulnerability findings. Enhanced rate limiting will improve API stability and reduce operational costs.',
    riskAssessment: 'Medium risk deployment with potential for service disruption. Rollback plan available. Client notification completed.',
    implementationPlan: '1. Deploy to staging environment\n2. Run automated test suite\n3. Coordinate with client teams\n4. Deploy during maintenance window\n5. Monitor for 24 hours',
    tags: ['security', 'api', 'production', 'breaking-changes'],
    metadata: {
      environment: 'production',
      service: 'api-gateway',
      impact: 'high',
      riskLevel: 'medium',
      changeSize: 'large'
    },
    comments: 3,
    attachments: 2
  },
  {
    id: 'APR-002',
    title: 'Database Schema Migration - User Analytics',
    description: 'Migrate user analytics tables to new schema design for improved query performance and data integrity.',
    type: 'configuration',
    priority: 'medium',
    status: 'in_review',
    requestedBy: {
      id: 'user-3',
      name: 'Alex Rivera',
      email: 'alex.rivera@company.com',
      avatar: '/avatars/alex.jpg'
    },
    assignedTo: {
      id: 'user-4',
      name: 'Emily Brown',
      email: 'emily.brown@company.com',
      avatar: '/avatars/emily.jpg'
    },
    createdAt: '2024-02-14T14:30:00Z',
    updatedAt: '2024-02-15T10:15:00Z',
    dueDate: '2024-02-25T12:00:00Z',
    estimatedCost: 8000,
    businessJustification: 'Optimize analytics queries to reduce database load and improve dashboard response times by 40%.',
    riskAssessment: 'Low risk with comprehensive testing completed. Backup and rollback procedures verified.',
    implementationPlan: '1. Create new schema in staging\n2. Test data migration scripts\n3. Update application code\n4. Coordinate maintenance window\n5. Execute migration with monitoring',
    tags: ['database', 'analytics', 'performance', 'migration'],
    metadata: {
      environment: 'staging',
      service: 'analytics-db',
      impact: 'medium',
      riskLevel: 'low',
      changeSize: 'medium'
    },
    comments: 1,
    attachments: 1
  },
  {
    id: 'APR-003',
    title: 'New Developer Access - John Smith',
    description: 'Provision development environment access for new team member John Smith. Includes repository access, development tools, and staging environment permissions.',
    type: 'user_access',
    priority: 'low',
    status: 'pending',
    requestedBy: {
      id: 'user-5',
      name: 'Lisa Wong',
      email: 'lisa.wong@company.com',
      avatar: '/avatars/lisa.jpg'
    },
    assignedTo: {
      id: 'user-2',
      name: 'Mike Chen',
      email: 'mike.chen@company.com',
      avatar: '/avatars/mike.jpg'
    },
    createdAt: '2024-02-15T11:00:00Z',
    updatedAt: '2024-02-15T11:00:00Z',
    dueDate: '2024-02-16T09:00:00Z',
    businessJustification: 'New developer starting Monday, requires access to begin onboarding and contribute to sprint work.',
    implementationPlan: '1. Create development accounts\n2. Grant repository access\n3. Provision development tools\n4. Setup staging environment access\n5. Send onboarding documentation',
    tags: ['access', 'onboarding', 'development'],
    metadata: {
      environment: 'development',
      service: 'user-management',
      impact: 'low',
      riskLevel: 'low',
      changeSize: 'small'
    },
    comments: 0,
    attachments: 0
  },
  {
    id: 'APR-004',
    title: 'Security Audit Remediation Budget',
    description: 'Approve additional budget for security audit remediation activities identified in Q1 security review. Covers external security consultation and additional tooling.',
    type: 'budget',
    priority: 'critical',
    status: 'escalated',
    requestedBy: {
      id: 'user-6',
      name: 'David Wilson',
      email: 'david.wilson@company.com',
      avatar: '/avatars/david.jpg'
    },
    assignedTo: {
      id: 'user-7',
      name: 'Jennifer Garcia',
      email: 'jennifer.garcia@company.com',
      avatar: '/avatars/jennifer.jpg'
    },
    createdAt: '2024-02-13T16:45:00Z',
    updatedAt: '2024-02-15T08:30:00Z',
    dueDate: '2024-02-18T17:00:00Z',
    estimatedCost: 75000,
    businessJustification: 'Critical security vulnerabilities identified that require immediate remediation to maintain compliance and protect customer data.',
    riskAssessment: 'High business risk if not addressed. Regulatory compliance implications. Customer trust impact.',
    implementationPlan: '1. Engage security consultants\n2. Procure additional security tools\n3. Implement remediation plan\n4. Conduct follow-up audit\n5. Update security documentation',
    tags: ['security', 'budget', 'compliance', 'critical'],
    metadata: {
      environment: 'production',
      service: 'security',
      impact: 'high',
      riskLevel: 'high',
      changeSize: 'large'
    },
    comments: 5,
    attachments: 3
  },
  {
    id: 'APR-005',
    title: 'Code Review - Payment Processing Module',
    description: 'Review implementation of new payment processing module with PCI compliance enhancements and fraud detection improvements.',
    type: 'code_review',
    priority: 'high',
    status: 'approved',
    requestedBy: {
      id: 'user-8',
      name: 'Robert Martinez',
      email: 'robert.martinez@company.com',
      avatar: '/avatars/robert.jpg'
    },
    assignedTo: {
      id: 'user-3',
      name: 'Alex Rivera',
      email: 'alex.rivera@company.com',
      avatar: '/avatars/alex.jpg'
    },
    createdAt: '2024-02-12T13:20:00Z',
    updatedAt: '2024-02-14T16:45:00Z',
    dueDate: '2024-02-16T15:00:00Z',
    businessJustification: 'Enhanced payment security and fraud detection to reduce chargeback rates and improve customer trust.',
    riskAssessment: 'Low risk with extensive testing. PCI compliance verified by security team.',
    implementationPlan: '1. Security code review\n2. PCI compliance verification\n3. Fraud detection testing\n4. Performance validation\n5. Documentation update',
    tags: ['code-review', 'payments', 'security', 'pci-compliance'],
    metadata: {
      environment: 'production',
      service: 'payments',
      impact: 'high',
      riskLevel: 'medium',
      changeSize: 'medium'
    },
    comments: 2,
    attachments: 1
  }
]

const currentUser = {
  id: 'user-current',
  name: 'Mike Chen',
  email: 'mike.chen@company.com',
  avatar: '/avatars/mike.jpg',
  role: 'Senior Engineering Manager'
}

export default function ApprovalsPage() {
  const [selectedApproval, setSelectedApproval] = useState<ApprovalItem | undefined>()
  const [showReviewInterface, setShowReviewInterface] = useState(false)
  const [approvals, setApprovals] = useState<ApprovalItem[]>(mockApprovals)

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  }

  const handleApprovalSelect = (approval: ApprovalItem) => {
    setSelectedApproval(approval)
    setShowReviewInterface(false)
  }

  const handleStartReview = (approval: ApprovalItem) => {
    setSelectedApproval(approval)
    setShowReviewInterface(true)
  }

  const handleApprove = (id: string, comment?: string) => {
    setApprovals(prev => prev.map(approval =>
      approval.id === id
        ? { ...approval, status: 'approved' as const, updatedAt: new Date().toISOString() }
        : approval
    ))
    console.log('Approved:', id, comment)
  }

  const handleReject = (id: string, comment?: string) => {
    setApprovals(prev => prev.map(approval =>
      approval.id === id
        ? { ...approval, status: 'rejected' as const, updatedAt: new Date().toISOString() }
        : approval
    ))
    console.log('Rejected:', id, comment)
  }

  const handleRequestChanges = (id: string, comment?: string) => {
    setApprovals(prev => prev.map(approval =>
      approval.id === id
        ? { ...approval, status: 'pending' as const, updatedAt: new Date().toISOString() }
        : approval
    ))
    console.log('Requested changes:', id, comment)
  }

  const handleEscalate = (id: string, reason?: string) => {
    setApprovals(prev => prev.map(approval =>
      approval.id === id
        ? { ...approval, status: 'escalated' as const, updatedAt: new Date().toISOString() }
        : approval
    ))
    console.log('Escalated:', id, reason)
  }

  const handleSubmitReview = async (decision: any) => {
    if (!selectedApproval) return

    console.log('Review submitted:', decision)

    // Update approval status based on decision
    setApprovals(prev => prev.map(approval =>
      approval.id === selectedApproval.id
        ? {
            ...approval,
            status: decision.decision === 'approve' ? 'approved' :
                   decision.decision === 'reject' ? 'rejected' :
                   decision.decision === 'request_changes' ? 'pending' :
                   'escalated',
            updatedAt: new Date().toISOString()
          }
        : approval
    ))

    // Return to details view
    setShowReviewInterface(false)
  }

  const handleSaveDraft = (decision: any) => {
    console.log('Draft saved:', decision)
  }

  const handleBackToQueue = () => {
    setSelectedApproval(undefined)
    setShowReviewInterface(false)
  }

  const handleBackToDetails = () => {
    setShowReviewInterface(false)
  }

  if (showReviewInterface && selectedApproval) {
    return (
      <div className="container mx-auto px-4 py-8">
        <ReviewInterface
          approval={selectedApproval}
          currentUser={currentUser}
          onSubmitReview={handleSubmitReview}
          onSaveDraft={handleSaveDraft}
          onCancel={handleBackToDetails}
        />
      </div>
    )
  }

  if (selectedApproval) {
    return (
      <div className="container mx-auto px-4 py-8">
        <ApprovalDetails
          approval={selectedApproval}
          onBack={handleBackToQueue}
          onApprove={handleApprove}
          onReject={handleReject}
          onRequestChanges={handleRequestChanges}
          onEscalate={handleEscalate}
          formatDate={formatDate}
        />

        {/* Review Action Bar */}
        <div className="mt-6 flex justify-center">
          <button
            onClick={() => setShowReviewInterface(true)}
            className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
          >
            Start Review Process
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Approval Queue</h1>
        <p className="text-gray-600">
          Review and manage approval requests across your organization.
        </p>
      </div>

      <ApprovalQueue
        approvals={approvals}
        onApprovalSelect={handleApprovalSelect}
        onStartReview={handleStartReview}
        onApprove={handleApprove}
        onReject={handleReject}
        onRequestChanges={handleRequestChanges}
        onEscalate={handleEscalate}
        formatDate={formatDate}
        currentUser={currentUser}
        className="w-full"
      />
    </div>
  )
}