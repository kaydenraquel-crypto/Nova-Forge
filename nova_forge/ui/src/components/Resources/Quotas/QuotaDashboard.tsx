'use client'

import React, { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Separator } from '@/components/ui/separator'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import {
  Database,
  Cpu,
  HardDrive,
  Network,
  Memory,
  AlertTriangle,
  CheckCircle,
  TrendingUp,
  TrendingDown,
  Plus,
  Settings,
  Edit,
  Trash2,
  Eye,
  Filter,
  Search,
  Download,
  Upload,
  Brain,
  Zap,
  Target,
  Activity,
  Clock,
  Users,
  Building,
  Globe,
  Server,
  Shield,
  DollarSign
} from 'lucide-react'

interface ResourceQuota {
  id: string
  name: string
  description: string
  resourceType: 'cpu' | 'memory' | 'storage' | 'network' | 'gpu' | 'instances' | 'custom'
  limit: number
  used: number
  unit: string
  scope: {
    type: 'global' | 'environment' | 'project' | 'team' | 'user'
    value: string
  }
  policy: {
    enforcement: 'soft' | 'hard'
    warningThreshold: number
    criticalThreshold: number
    autoScaling: boolean
    notifications: string[]
  }
  metadata: {
    createdAt: string
    updatedAt: string
    createdBy: string
    tags: string[]
    cost?: number
    priority: 'low' | 'medium' | 'high' | 'critical'
  }
  status: 'ok' | 'warning' | 'critical' | 'exceeded'
  history: QuotaUsageHistory[]
  predictions: QuotaPrediction[]
}

interface QuotaUsageHistory {
  timestamp: string
  used: number
  limit: number
  utilization: number
}

interface QuotaPrediction {
  timestamp: string
  predictedUsage: number
  confidence: number
  factors: string[]
}

interface QuotaRequest {
  id: string
  quotaId: string
  requestedLimit: number
  currentLimit: number
  requestedBy: string
  reason: string
  status: 'pending' | 'approved' | 'rejected' | 'expired'
  createdAt: string
  reviewedAt?: string
  reviewedBy?: string
  comments?: string
}

interface QuotaDashboardProps {
  quotas: ResourceQuota[]
  requests: QuotaRequest[]
  onUpdateQuota: (quotaId: string, newLimit: number) => void
  onCreateQuota: (quota: Partial<ResourceQuota>) => void
  onDeleteQuota: (quotaId: string) => void
  onRequestQuotaIncrease: (quotaId: string, newLimit: number, reason: string) => void
  onApproveRequest: (requestId: string) => void
  onRejectRequest: (requestId: string, reason: string) => void
  loading?: boolean
}

export default function QuotaDashboard({
  quotas,
  requests,
  onUpdateQuota,
  onCreateQuota,
  onDeleteQuota,
  onRequestQuotaIncrease,
  onApproveRequest,
  onRejectRequest,
  loading = false
}: QuotaDashboardProps) {
  const [selectedScope, setSelectedScope] = useState('all')
  const [selectedResourceType, setSelectedResourceType] = useState('all')
  const [searchTerm, setSearchTerm] = useState('')
  const [activeTab, setActiveTab] = useState('overview')
  const [showCreateDialog, setShowCreateDialog] = useState(false)
  const [showRequestDialog, setShowRequestDialog] = useState(false)
  const [selectedQuota, setSelectedQuota] = useState<ResourceQuota | null>(null)
  const [requestReason, setRequestReason] = useState('')
  const [requestedLimit, setRequestedLimit] = useState(0)

  // Calculate overall metrics
  const metrics = {
    totalQuotas: quotas.length,
    quotasExceeded: quotas.filter(q => q.status === 'exceeded').length,
    quotasCritical: quotas.filter(q => q.status === 'critical').length,
    quotasWarning: quotas.filter(q => q.status === 'warning').length,
    averageUtilization: quotas.length > 0
      ? quotas.reduce((sum, q) => sum + (q.used / q.limit * 100), 0) / quotas.length
      : 0,
    totalCost: quotas.reduce((sum, q) => sum + (q.metadata.cost || 0), 0),
    pendingRequests: requests.filter(r => r.status === 'pending').length,
    highPriorityQuotas: quotas.filter(q => q.metadata.priority === 'critical' || q.metadata.priority === 'high').length
  }

  // Filter quotas
  const filteredQuotas = quotas.filter(quota => {
    if (selectedScope !== 'all' && quota.scope.type !== selectedScope) return false
    if (selectedResourceType !== 'all' && quota.resourceType !== selectedResourceType) return false
    if (searchTerm && !quota.name.toLowerCase().includes(searchTerm.toLowerCase())) return false
    return true
  })

  const getUtilization = (quota: ResourceQuota): number => {
    return (quota.used / quota.limit) * 100
  }

  const getStatusColor = (status: string): string => {
    switch (status) {
      case 'ok': return 'text-green-500'
      case 'warning': return 'text-yellow-500'
      case 'critical': return 'text-orange-500'
      case 'exceeded': return 'text-red-500'
      default: return 'text-gray-500'
    }
  }

  const getStatusBg = (status: string): string => {
    switch (status) {
      case 'ok': return 'bg-green-500'
      case 'warning': return 'bg-yellow-500'
      case 'critical': return 'bg-orange-500'
      case 'exceeded': return 'bg-red-500'
      default: return 'bg-gray-500'
    }
  }

  const getResourceIcon = (type: string) => {
    switch (type) {
      case 'cpu': return <Cpu className="h-4 w-4" />
      case 'memory': return <Memory className="h-4 w-4" />
      case 'storage': return <HardDrive className="h-4 w-4" />
      case 'network': return <Network className="h-4 w-4" />
      case 'gpu': return <Zap className="h-4 w-4" />
      case 'instances': return <Server className="h-4 w-4" />
      default: return <Database className="h-4 w-4" />
    }
  }

  const getScopeIcon = (type: string) => {
    switch (type) {
      case 'global': return <Globe className="h-4 w-4" />
      case 'environment': return <Building className="h-4 w-4" />
      case 'project': return <Target className="h-4 w-4" />
      case 'team': return <Users className="h-4 w-4" />
      case 'user': return <Shield className="h-4 w-4" />
      default: return <Database className="h-4 w-4" />
    }
  }

  const formatBytes = (bytes: number, unit: string): string => {
    if (unit === 'bytes' || unit === 'B') {
      const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
      if (bytes === 0) return '0 B'
      const i = Math.floor(Math.log(bytes) / Math.log(1024))
      return Math.round(bytes / Math.pow(1024, i) * 100) / 100 + ' ' + sizes[i]
    }
    return `${bytes} ${unit}`
  }

  const handleCreateQuota = () => {
    // This would be implemented to show a create quota dialog
    setShowCreateDialog(true)
  }

  const handleRequestIncrease = (quota: ResourceQuota) => {
    setSelectedQuota(quota)
    setRequestedLimit(quota.limit)
    setShowRequestDialog(true)
  }

  const submitQuotaRequest = () => {
    if (selectedQuota && requestedLimit > selectedQuota.limit) {
      onRequestQuotaIncrease(selectedQuota.id, requestedLimit, requestReason)
      setShowRequestDialog(false)
      setRequestReason('')
      setRequestedLimit(0)
      setSelectedQuota(null)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Database className="h-8 w-8" />
            Resource Quota Dashboard
          </h1>
          <p className="text-muted-foreground">Monitor and manage resource quotas with AI-powered insights</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline">
            <Download className="h-4 w-4 mr-2" />
            Export Report
          </Button>
          <Button onClick={handleCreateQuota}>
            <Plus className="h-4 w-4 mr-2" />
            Create Quota
          </Button>
        </div>
      </div>

      {/* AI Insights Panel */}
      <Card className="border-blue-200 bg-gradient-to-r from-blue-50 to-purple-50">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Brain className="h-5 w-5 text-blue-600" />
            AI Resource Intelligence
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-full bg-red-100">
                <AlertTriangle className="h-4 w-4 text-red-600" />
              </div>
              <div>
                <p className="text-sm font-medium">Resource Pressure</p>
                <p className="text-xs text-muted-foreground">Storage quotas reaching limits</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-full bg-green-100">
                <TrendingUp className="h-4 w-4 text-green-600" />
              </div>
              <div>
                <p className="text-sm font-medium">Optimization Opportunity</p>
                <p className="text-xs text-muted-foreground">CPU quotas can be reduced by 15%</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-full bg-blue-100">
                <DollarSign className="h-4 w-4 text-blue-600" />
              </div>
              <div>
                <p className="text-sm font-medium">Cost Savings</p>
                <p className="text-xs text-muted-foreground">$2,340 saved this month</p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Quotas</CardTitle>
            <Database className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics.totalQuotas}</div>
            <p className="text-xs text-muted-foreground">
              {metrics.highPriorityQuotas} high priority
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Average Utilization</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics.averageUtilization.toFixed(1)}%</div>
            <Progress value={metrics.averageUtilization} className="mt-2" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Critical Alerts</CardTitle>
            <AlertTriangle className="h-4 w-4 text-red-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-red-600">
              {metrics.quotasExceeded + metrics.quotasCritical}
            </div>
            <p className="text-xs text-muted-foreground">
              {metrics.quotasExceeded} exceeded, {metrics.quotasCritical} critical
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Estimated Cost</CardTitle>
            <DollarSign className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">${metrics.totalCost.toLocaleString()}</div>
            <p className="text-xs text-muted-foreground">
              Monthly estimate
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-wrap gap-4 items-center">
            <div className="flex-1 min-w-64">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search quotas..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="pl-10"
                />
              </div>
            </div>

            <Select value={selectedScope} onValueChange={setSelectedScope}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="Scope" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Scopes</SelectItem>
                <SelectItem value="global">Global</SelectItem>
                <SelectItem value="environment">Environment</SelectItem>
                <SelectItem value="project">Project</SelectItem>
                <SelectItem value="team">Team</SelectItem>
                <SelectItem value="user">User</SelectItem>
              </SelectContent>
            </Select>

            <Select value={selectedResourceType} onValueChange={setSelectedResourceType}>
              <SelectTrigger className="w-40">
                <SelectValue placeholder="Resource Type" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Types</SelectItem>
                <SelectItem value="cpu">CPU</SelectItem>
                <SelectItem value="memory">Memory</SelectItem>
                <SelectItem value="storage">Storage</SelectItem>
                <SelectItem value="network">Network</SelectItem>
                <SelectItem value="gpu">GPU</SelectItem>
                <SelectItem value="instances">Instances</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      {/* Main Content */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="quotas">Quotas</TabsTrigger>
          <TabsTrigger value="requests">Requests</TabsTrigger>
          <TabsTrigger value="analytics">Analytics</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          {/* Critical Quotas */}
          <Card>
            <CardHeader>
              <CardTitle>Quotas Requiring Attention</CardTitle>
              <CardDescription>Quotas that are exceeded or approaching limits</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {filteredQuotas
                  .filter(q => q.status === 'exceeded' || q.status === 'critical')
                  .slice(0, 5)
                  .map((quota) => (
                    <div key={quota.id} className="flex items-center justify-between p-3 border rounded-lg">
                      <div className="flex items-center gap-3">
                        <div className={`p-2 rounded-lg ${
                          quota.status === 'exceeded' ? 'bg-red-100' : 'bg-orange-100'
                        }`}>
                          {getResourceIcon(quota.resourceType)}
                        </div>
                        <div>
                          <h3 className="font-medium">{quota.name}</h3>
                          <div className="flex items-center gap-2 text-sm text-muted-foreground">
                            {getScopeIcon(quota.scope.type)}
                            <span className="capitalize">{quota.scope.type}: {quota.scope.value}</span>
                          </div>
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="flex items-center gap-2">
                          <Badge className={getStatusBg(quota.status)}>
                            {quota.status}
                          </Badge>
                        </div>
                        <p className="text-sm text-muted-foreground mt-1">
                          {formatBytes(quota.used, quota.unit)} / {formatBytes(quota.limit, quota.unit)}
                        </p>
                        <p className="text-xs font-medium">
                          {getUtilization(quota).toFixed(1)}% used
                        </p>
                      </div>
                    </div>
                  ))}
              </div>
            </CardContent>
          </Card>

          {/* Resource Distribution */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Resource Distribution</CardTitle>
                <CardDescription>Quota distribution by resource type</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  {['cpu', 'memory', 'storage', 'network'].map((type) => {
                    const typeQuotas = quotas.filter(q => q.resourceType === type)
                    const totalUsed = typeQuotas.reduce((sum, q) => sum + q.used, 0)
                    const totalLimit = typeQuotas.reduce((sum, q) => sum + q.limit, 0)
                    const utilization = totalLimit > 0 ? (totalUsed / totalLimit) * 100 : 0

                    return (
                      <div key={type} className="space-y-2">
                        <div className="flex justify-between items-center">
                          <div className="flex items-center gap-2">
                            {getResourceIcon(type)}
                            <span className="font-medium capitalize">{type}</span>
                          </div>
                          <span className="text-sm font-medium">{utilization.toFixed(1)}%</span>
                        </div>
                        <Progress value={utilization} className="h-2" />
                        <p className="text-xs text-muted-foreground">
                          {typeQuotas.length} quotas • {formatBytes(totalUsed, 'units')} used
                        </p>
                      </div>
                    )
                  })}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Usage Trends</CardTitle>
                <CardDescription>Resource usage over time</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <Activity className="h-12 w-12 mx-auto mb-2 opacity-50" />
                    <p>Usage trends chart would be rendered here</p>
                    <p className="text-sm">Integration with charting library needed</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="quotas" className="space-y-4">
          {/* Quota List */}
          <Card>
            <CardHeader>
              <CardTitle>Resource Quotas</CardTitle>
              <CardDescription>
                {filteredQuotas.length} of {quotas.length} quotas
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[600px]">
                <div className="space-y-4">
                  {filteredQuotas.map((quota) => (
                    <div key={quota.id} className="p-4 border rounded-lg">
                      <div className="flex justify-between items-start mb-3">
                        <div className="flex items-center gap-3">
                          <div className={`p-2 rounded-lg ${
                            quota.status === 'exceeded' ? 'bg-red-100' :
                            quota.status === 'critical' ? 'bg-orange-100' :
                            quota.status === 'warning' ? 'bg-yellow-100' :
                            'bg-green-100'
                          }`}>
                            {getResourceIcon(quota.resourceType)}
                          </div>
                          <div>
                            <h3 className="font-semibold">{quota.name}</h3>
                            <p className="text-sm text-muted-foreground">{quota.description}</p>
                            <div className="flex items-center gap-4 mt-1">
                              <div className="flex items-center gap-1">
                                {getScopeIcon(quota.scope.type)}
                                <span className="text-xs text-muted-foreground capitalize">
                                  {quota.scope.type}: {quota.scope.value}
                                </span>
                              </div>
                              <Badge variant="outline" className="capitalize">
                                {quota.resourceType}
                              </Badge>
                              <Badge className={`${quota.metadata.priority === 'critical' ? 'bg-red-500' :
                                quota.metadata.priority === 'high' ? 'bg-orange-500' :
                                quota.metadata.priority === 'medium' ? 'bg-yellow-500' :
                                'bg-green-500'} text-white`}>
                                {quota.metadata.priority}
                              </Badge>
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge className={getStatusBg(quota.status)}>
                            {quota.status}
                          </Badge>
                        </div>
                      </div>

                      <div className="space-y-3">
                        <div>
                          <div className="flex justify-between items-center mb-1">
                            <span className="text-sm font-medium">Current Usage</span>
                            <span className="text-sm font-medium">
                              {formatBytes(quota.used, quota.unit)} / {formatBytes(quota.limit, quota.unit)}
                            </span>
                          </div>
                          <Progress value={getUtilization(quota)} className="h-2" />
                          <div className="flex justify-between items-center mt-1">
                            <span className="text-xs text-muted-foreground">
                              {getUtilization(quota).toFixed(1)}% utilized
                            </span>
                            <span className="text-xs text-muted-foreground">
                              {quota.policy.enforcement} enforcement
                            </span>
                          </div>
                        </div>

                        {quota.metadata.cost && (
                          <div className="flex justify-between items-center text-sm">
                            <span className="text-muted-foreground">Estimated Monthly Cost:</span>
                            <span className="font-medium">${quota.metadata.cost.toLocaleString()}</span>
                          </div>
                        )}

                        <div className="flex items-center gap-2">
                          <span className="text-xs text-muted-foreground">
                            Warning: {quota.policy.warningThreshold}% • Critical: {quota.policy.criticalThreshold}%
                          </span>
                          {quota.policy.autoScaling && (
                            <Badge variant="outline" className="text-xs">
                              Auto-scaling enabled
                            </Badge>
                          )}
                        </div>

                        <Separator />

                        <div className="flex justify-between items-center">
                          <div className="text-xs text-muted-foreground">
                            Created: {new Date(quota.metadata.createdAt).toLocaleDateString()} by {quota.metadata.createdBy}
                          </div>
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => handleRequestIncrease(quota)}
                            >
                              <Plus className="h-3 w-3 mr-1" />
                              Request Increase
                            </Button>
                            <Button size="sm" variant="outline">
                              <Edit className="h-3 w-3 mr-1" />
                              Edit
                            </Button>
                            <Button size="sm" variant="outline">
                              <Eye className="h-3 w-3 mr-1" />
                              Details
                            </Button>
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="requests" className="space-y-4">
          {/* Request Statistics */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-yellow-600">{requests.filter(r => r.status === 'pending').length}</div>
                <p className="text-sm text-muted-foreground">Pending</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-green-600">{requests.filter(r => r.status === 'approved').length}</div>
                <p className="text-sm text-muted-foreground">Approved</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-red-600">{requests.filter(r => r.status === 'rejected').length}</div>
                <p className="text-sm text-muted-foreground">Rejected</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-gray-600">{requests.filter(r => r.status === 'expired').length}</div>
                <p className="text-sm text-muted-foreground">Expired</p>
              </CardContent>
            </Card>
          </div>

          {/* Request List */}
          <Card>
            <CardHeader>
              <CardTitle>Quota Requests</CardTitle>
              <CardDescription>All quota increase requests</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[500px]">
                <div className="space-y-3">
                  {requests.map((request) => {
                    const quota = quotas.find(q => q.id === request.quotaId)
                    return (
                      <div key={request.id} className="p-4 border rounded-lg">
                        <div className="flex justify-between items-start mb-3">
                          <div>
                            <h3 className="font-medium">{quota?.name || 'Unknown Quota'}</h3>
                            <p className="text-sm text-muted-foreground">
                              Requested by {request.requestedBy} on {new Date(request.createdAt).toLocaleDateString()}
                            </p>
                          </div>
                          <Badge
                            variant={
                              request.status === 'approved' ? 'default' :
                              request.status === 'rejected' ? 'destructive' :
                              request.status === 'pending' ? 'secondary' :
                              'outline'
                            }
                            className="capitalize"
                          >
                            {request.status}
                          </Badge>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-3">
                          <div>
                            <span className="text-sm font-medium">Current Limit:</span>
                            <p className="text-sm text-muted-foreground">
                              {formatBytes(request.currentLimit, quota?.unit || 'units')}
                            </p>
                          </div>
                          <div>
                            <span className="text-sm font-medium">Requested Limit:</span>
                            <p className="text-sm text-muted-foreground">
                              {formatBytes(request.requestedLimit, quota?.unit || 'units')}
                            </p>
                          </div>
                          <div>
                            <span className="text-sm font-medium">Increase:</span>
                            <p className="text-sm font-medium text-blue-600">
                              +{formatBytes(request.requestedLimit - request.currentLimit, quota?.unit || 'units')}
                            </p>
                          </div>
                        </div>

                        <div className="mb-3">
                          <span className="text-sm font-medium">Reason:</span>
                          <p className="text-sm text-muted-foreground mt-1">{request.reason}</p>
                        </div>

                        {request.status === 'pending' && (
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              onClick={() => onApproveRequest(request.id)}
                            >
                              <CheckCircle className="h-3 w-3 mr-1" />
                              Approve
                            </Button>
                            <Button
                              size="sm"
                              variant="destructive"
                              onClick={() => onRejectRequest(request.id, 'Rejected from dashboard')}
                            >
                              <Trash2 className="h-3 w-3 mr-1" />
                              Reject
                            </Button>
                          </div>
                        )}

                        {request.reviewedAt && (
                          <div className="text-xs text-muted-foreground mt-2">
                            Reviewed by {request.reviewedBy} on {new Date(request.reviewedAt).toLocaleDateString()}
                            {request.comments && (
                              <p className="mt-1">{request.comments}</p>
                            )}
                          </div>
                        )}
                      </div>
                    )
                  })}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="analytics" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Utilization Trends</CardTitle>
                <CardDescription>Resource utilization over time</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                  <div className="text-center">
                    <TrendingUp className="h-12 w-12 mx-auto mb-2 opacity-50" />
                    <p>Utilization trends chart would be rendered here</p>
                    <p className="text-sm">Integration with charting library needed</p>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Predictive Analysis</CardTitle>
                <CardDescription>AI-powered resource usage predictions</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-3">
                  <div className="p-3 border rounded-lg bg-blue-50">
                    <div className="flex items-center gap-2 mb-2">
                      <Brain className="h-4 w-4 text-blue-500" />
                      <span className="font-medium">Storage Growth Prediction</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Storage usage expected to increase 35% in next 30 days
                    </p>
                  </div>

                  <div className="p-3 border rounded-lg bg-green-50">
                    <div className="flex items-center gap-2 mb-2">
                      <Target className="h-4 w-4 text-green-500" />
                      <span className="font-medium">Optimization Opportunity</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      CPU quotas can be reduced by 20% based on usage patterns
                    </p>
                  </div>

                  <div className="p-3 border rounded-lg bg-yellow-50">
                    <div className="flex items-center gap-2 mb-2">
                      <Clock className="h-4 w-4 text-yellow-500" />
                      <span className="font-medium">Peak Usage Alert</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Memory usage peaks expected during business hours
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>

      {/* Request Increase Dialog */}
      <Dialog open={showRequestDialog} onOpenChange={setShowRequestDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Request Quota Increase</DialogTitle>
            <DialogDescription>
              Request an increase for {selectedQuota?.name}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div>
              <Label>Current Limit</Label>
              <p className="text-sm text-muted-foreground">
                {selectedQuota && formatBytes(selectedQuota.limit, selectedQuota.unit)}
              </p>
            </div>
            <div>
              <Label htmlFor="requestedLimit">Requested Limit</Label>
              <Input
                id="requestedLimit"
                type="number"
                value={requestedLimit}
                onChange={(e) => setRequestedLimit(Number(e.target.value))}
                min={selectedQuota?.limit || 0}
              />
            </div>
            <div>
              <Label htmlFor="reason">Reason for Increase</Label>
              <Textarea
                id="reason"
                value={requestReason}
                onChange={(e) => setRequestReason(e.target.value)}
                placeholder="Explain why you need this quota increase..."
                rows={3}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setShowRequestDialog(false)}>
                Cancel
              </Button>
              <Button onClick={submitQuotaRequest}>
                Submit Request
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}