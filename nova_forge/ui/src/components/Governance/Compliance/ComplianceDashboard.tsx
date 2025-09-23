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
import {
  Shield,
  CheckCircle,
  XCircle,
  AlertTriangle,
  Clock,
  FileText,
  TrendingUp,
  TrendingDown,
  Activity,
  Target,
  Brain,
  Zap,
  Eye,
  Download,
  Calendar,
  Users,
  Settings,
  BarChart3,
  PieChart,
  ExternalLink,
  Flag,
  Search,
  Filter,
  RefreshCw,
  BookOpen,
  Scale,
  Lock,
  Globe,
  Building
} from 'lucide-react'

interface ComplianceFramework {
  id: string
  name: string
  version: string
  description: string
  category: 'security' | 'privacy' | 'financial' | 'healthcare' | 'government'
  status: 'active' | 'pending' | 'deprecated'
  lastAssessment: string
  nextAssessment: string
  overallScore: number
  requirements: ComplianceRequirement[]
}

interface ComplianceRequirement {
  id: string
  frameworkId: string
  code: string
  title: string
  description: string
  priority: 'critical' | 'high' | 'medium' | 'low'
  category: string
  status: 'compliant' | 'non_compliant' | 'partially_compliant' | 'not_assessed'
  evidenceRequired: boolean
  evidence: ComplianceEvidence[]
  controls: ComplianceControl[]
  lastAssessed: string
  nextReview: string
  assignedTo: string[]
  riskLevel: number
}

interface ComplianceEvidence {
  id: string
  type: 'document' | 'screenshot' | 'log' | 'certificate' | 'test_result'
  name: string
  url: string
  uploadedAt: string
  uploadedBy: string
  expiresAt?: string
  verified: boolean
}

interface ComplianceControl {
  id: string
  name: string
  type: 'automated' | 'manual' | 'hybrid'
  status: 'active' | 'inactive' | 'pending'
  effectiveness: number
  lastExecuted?: string
  frequency: 'continuous' | 'daily' | 'weekly' | 'monthly' | 'quarterly'
}

interface ComplianceAssessment {
  id: string
  frameworkId: string
  assessorId: string
  assessorName: string
  startDate: string
  endDate?: string
  status: 'in_progress' | 'completed' | 'draft' | 'cancelled'
  scope: string[]
  findings: ComplianceFinding[]
  recommendations: ComplianceRecommendation[]
  overallScore: number
}

interface ComplianceFinding {
  id: string
  requirementId: string
  severity: 'critical' | 'high' | 'medium' | 'low'
  type: 'gap' | 'weakness' | 'non_compliance' | 'improvement'
  title: string
  description: string
  impact: string
  remediation: string
  dueDate: string
  assignedTo: string
  status: 'open' | 'in_progress' | 'resolved' | 'accepted_risk'
}

interface ComplianceRecommendation {
  id: string
  title: string
  description: string
  priority: 'critical' | 'high' | 'medium' | 'low'
  effort: 'low' | 'medium' | 'high'
  impact: 'low' | 'medium' | 'high'
  category: string
  aiGenerated: boolean
}

interface ComplianceDashboardProps {
  frameworks: ComplianceFramework[]
  assessments: ComplianceAssessment[]
  onRunAssessment: (frameworkId: string) => void
  onViewRequirement: (requirementId: string) => void
  onUploadEvidence: (requirementId: string, evidence: File) => void
  loading?: boolean
}

export default function ComplianceDashboard({
  frameworks,
  assessments,
  onRunAssessment,
  onViewRequirement,
  onUploadEvidence,
  loading = false
}: ComplianceDashboardProps) {
  const [selectedFramework, setSelectedFramework] = useState<string>('all')
  const [selectedTimeRange, setSelectedTimeRange] = useState('30d')
  const [activeTab, setActiveTab] = useState('overview')
  const [searchTerm, setSearchTerm] = useState('')
  const [showAIInsights, setShowAIInsights] = useState(true)

  // Calculate overall compliance metrics
  const overallMetrics = {
    totalFrameworks: frameworks.length,
    activeFrameworks: frameworks.filter(f => f.status === 'active').length,
    averageScore: frameworks.length > 0
      ? frameworks.reduce((sum, f) => sum + f.overallScore, 0) / frameworks.length
      : 0,
    requirementsCovered: frameworks.reduce((sum, f) =>
      sum + f.requirements.filter(r => r.status === 'compliant').length, 0),
    totalRequirements: frameworks.reduce((sum, f) => sum + f.requirements.length, 0),
    criticalFindings: assessments.reduce((sum, a) =>
      sum + a.findings.filter(f => f.severity === 'critical' && f.status === 'open').length, 0),
    upcomingAssessments: frameworks.filter(f => {
      const nextDate = new Date(f.nextAssessment)
      const in30Days = new Date()
      in30Days.setDate(in30Days.getDate() + 30)
      return nextDate <= in30Days
    }).length
  }

  const getComplianceScore = (framework: ComplianceFramework): number => {
    const compliantCount = framework.requirements.filter(r => r.status === 'compliant').length
    const totalCount = framework.requirements.length
    return totalCount > 0 ? (compliantCount / totalCount) * 100 : 0
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'compliant': return 'text-green-500'
      case 'non_compliant': return 'text-red-500'
      case 'partially_compliant': return 'text-yellow-500'
      case 'not_assessed': return 'text-gray-500'
      default: return 'text-gray-500'
    }
  }

  const getStatusBg = (status: string) => {
    switch (status) {
      case 'compliant': return 'bg-green-500'
      case 'non_compliant': return 'bg-red-500'
      case 'partially_compliant': return 'bg-yellow-500'
      case 'not_assessed': return 'bg-gray-500'
      default: return 'bg-gray-500'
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

  const getFrameworkIcon = (category: string) => {
    switch (category) {
      case 'security': return <Shield className="h-4 w-4" />
      case 'privacy': return <Lock className="h-4 w-4" />
      case 'financial': return <Building className="h-4 w-4" />
      case 'healthcare': return <Activity className="h-4 w-4" />
      case 'government': return <Scale className="h-4 w-4" />
      default: return <FileText className="h-4 w-4" />
    }
  }

  const filteredFrameworks = frameworks.filter(framework => {
    if (selectedFramework !== 'all' && framework.id !== selectedFramework) return false
    if (searchTerm && !framework.name.toLowerCase().includes(searchTerm.toLowerCase())) return false
    return true
  })

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Shield className="h-8 w-8" />
            Compliance Dashboard
          </h1>
          <p className="text-muted-foreground">Monitor compliance status with AI-powered insights</p>
        </div>
        <div className="flex gap-2">
          <Select value={selectedTimeRange} onValueChange={setSelectedTimeRange}>
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="7d">Last 7 days</SelectItem>
              <SelectItem value="30d">Last 30 days</SelectItem>
              <SelectItem value="90d">Last 90 days</SelectItem>
              <SelectItem value="1y">Last year</SelectItem>
            </SelectContent>
          </Select>
          <Button variant="outline">
            <Download className="h-4 w-4 mr-2" />
            Export Report
          </Button>
        </div>
      </div>

      {/* AI Compliance Intelligence */}
      {showAIInsights && (
        <Card className="border-blue-200 bg-gradient-to-r from-blue-50 to-purple-50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Brain className="h-5 w-5 text-blue-600" />
              AI Compliance Intelligence
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-full bg-red-100">
                  <AlertTriangle className="h-4 w-4 text-red-600" />
                </div>
                <div>
                  <p className="text-sm font-medium">Risk Alert</p>
                  <p className="text-xs text-muted-foreground">3 critical findings require attention</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-full bg-yellow-100">
                  <Calendar className="h-4 w-4 text-yellow-600" />
                </div>
                <div>
                  <p className="text-sm font-medium">Assessment Due</p>
                  <p className="text-xs text-muted-foreground">SOC 2 assessment expires in 15 days</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-full bg-green-100">
                  <TrendingUp className="h-4 w-4 text-green-600" />
                </div>
                <div>
                  <p className="text-sm font-medium">Improvement</p>
                  <p className="text-xs text-muted-foreground">Overall score improved 12%</p>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Overall Compliance</CardTitle>
            <Target className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{overallMetrics.averageScore.toFixed(1)}%</div>
            <Progress value={overallMetrics.averageScore} className="mt-2" />
            <p className="text-xs text-muted-foreground mt-1">
              {overallMetrics.requirementsCovered} of {overallMetrics.totalRequirements} requirements
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Active Frameworks</CardTitle>
            <FileText className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{overallMetrics.activeFrameworks}</div>
            <p className="text-xs text-muted-foreground">
              of {overallMetrics.totalFrameworks} total frameworks
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Critical Findings</CardTitle>
            <AlertTriangle className="h-4 w-4 text-red-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-red-600">{overallMetrics.criticalFindings}</div>
            <p className="text-xs text-muted-foreground">
              Require immediate attention
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Upcoming Assessments</CardTitle>
            <Calendar className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{overallMetrics.upcomingAssessments}</div>
            <p className="text-xs text-muted-foreground">
              Due within 30 days
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="frameworks">Frameworks</TabsTrigger>
          <TabsTrigger value="assessments">Assessments</TabsTrigger>
          <TabsTrigger value="findings">Findings</TabsTrigger>
          <TabsTrigger value="reports">Reports</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Compliance Scores by Framework */}
            <Card>
              <CardHeader>
                <CardTitle>Compliance Scores by Framework</CardTitle>
                <CardDescription>Current compliance status for all active frameworks</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-4">
                  {frameworks.filter(f => f.status === 'active').map((framework) => (
                    <div key={framework.id} className="space-y-2">
                      <div className="flex justify-between items-center">
                        <div className="flex items-center gap-2">
                          {getFrameworkIcon(framework.category)}
                          <span className="font-medium">{framework.name}</span>
                          <Badge variant="outline" className="capitalize">
                            {framework.category}
                          </Badge>
                        </div>
                        <span className="font-bold">{getComplianceScore(framework).toFixed(1)}%</span>
                      </div>
                      <Progress value={getComplianceScore(framework)} className="h-2" />
                      <div className="flex justify-between text-xs text-muted-foreground">
                        <span>
                          {framework.requirements.filter(r => r.status === 'compliant').length} / {framework.requirements.length} requirements
                        </span>
                        <span>Last assessed: {new Date(framework.lastAssessment).toLocaleDateString()}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            {/* Recent Findings */}
            <Card>
              <CardHeader>
                <CardTitle>Recent Findings</CardTitle>
                <CardDescription>Latest compliance findings that need attention</CardDescription>
              </CardHeader>
              <CardContent>
                <ScrollArea className="h-[400px]">
                  <div className="space-y-3">
                    {assessments
                      .flatMap(a => a.findings)
                      .filter(f => f.status === 'open')
                      .sort((a, b) => {
                        const priorityOrder = { critical: 4, high: 3, medium: 2, low: 1 }
                        return priorityOrder[b.severity] - priorityOrder[a.severity]
                      })
                      .slice(0, 10)
                      .map((finding) => (
                        <div key={finding.id} className="p-3 border rounded-lg">
                          <div className="flex items-start justify-between mb-2">
                            <div className="flex items-center gap-2">
                              <Badge className={getPriorityColor(finding.severity)}>
                                {finding.severity}
                              </Badge>
                              <Badge variant="outline" className="capitalize">
                                {finding.type}
                              </Badge>
                            </div>
                            <span className="text-xs text-muted-foreground">
                              Due: {new Date(finding.dueDate).toLocaleDateString()}
                            </span>
                          </div>
                          <h4 className="font-medium text-sm mb-1">{finding.title}</h4>
                          <p className="text-xs text-muted-foreground line-clamp-2">
                            {finding.description}
                          </p>
                          <div className="flex items-center gap-2 mt-2">
                            <span className="text-xs text-muted-foreground">
                              Assigned to: {finding.assignedTo}
                            </span>
                            <Badge
                              variant={
                                finding.status === 'open' ? 'destructive' :
                                finding.status === 'in_progress' ? 'secondary' :
                                'default'
                              }
                              className="text-xs"
                            >
                              {finding.status.replace('_', ' ')}
                            </Badge>
                          </div>
                        </div>
                      ))}
                  </div>
                </ScrollArea>
              </CardContent>
            </Card>
          </div>

          {/* Trending Metrics */}
          <Card>
            <CardHeader>
              <CardTitle>Compliance Trends</CardTitle>
              <CardDescription>Historical compliance metrics and predictions</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                <div className="text-center">
                  <BarChart3 className="h-12 w-12 mx-auto mb-2 opacity-50" />
                  <p>Compliance trends chart would be rendered here</p>
                  <p className="text-sm">Integration with charting library needed</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="frameworks" className="space-y-4">
          {/* Filters */}
          <Card>
            <CardContent className="p-4">
              <div className="flex gap-4 items-center">
                <div className="flex-1">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                    <input
                      type="text"
                      placeholder="Search frameworks..."
                      value={searchTerm}
                      onChange={(e) => setSearchTerm(e.target.value)}
                      className="w-full pl-10 pr-4 py-2 border border-gray-200 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                </div>
                <Select value={selectedFramework} onValueChange={setSelectedFramework}>
                  <SelectTrigger className="w-48">
                    <SelectValue placeholder="Select framework" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All Frameworks</SelectItem>
                    {frameworks.map((framework) => (
                      <SelectItem key={framework.id} value={framework.id}>
                        {framework.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </CardContent>
          </Card>

          {/* Framework List */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {filteredFrameworks.map((framework) => (
              <Card key={framework.id}>
                <CardHeader className="pb-3">
                  <div className="flex justify-between items-start">
                    <div className="flex items-center gap-2">
                      {getFrameworkIcon(framework.category)}
                      <div>
                        <CardTitle className="text-lg">{framework.name}</CardTitle>
                        <CardDescription>Version {framework.version}</CardDescription>
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <Badge
                        variant={framework.status === 'active' ? 'default' : 'secondary'}
                        className="capitalize"
                      >
                        {framework.status}
                      </Badge>
                      <Badge variant="outline" className="capitalize">
                        {framework.category}
                      </Badge>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground mb-4">{framework.description}</p>

                  <div className="space-y-3">
                    <div>
                      <div className="flex justify-between items-center mb-1">
                        <span className="text-sm font-medium">Overall Score</span>
                        <span className="font-bold">{getComplianceScore(framework).toFixed(1)}%</span>
                      </div>
                      <Progress value={getComplianceScore(framework)} className="h-2" />
                    </div>

                    <div className="grid grid-cols-4 gap-4 text-center">
                      <div>
                        <p className="text-xs text-muted-foreground">Total</p>
                        <p className="font-bold">{framework.requirements.length}</p>
                      </div>
                      <div>
                        <p className="text-xs text-muted-foreground">Compliant</p>
                        <p className="font-bold text-green-600">
                          {framework.requirements.filter(r => r.status === 'compliant').length}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-muted-foreground">Partial</p>
                        <p className="font-bold text-yellow-600">
                          {framework.requirements.filter(r => r.status === 'partially_compliant').length}
                        </p>
                      </div>
                      <div>
                        <p className="text-xs text-muted-foreground">Non-compliant</p>
                        <p className="font-bold text-red-600">
                          {framework.requirements.filter(r => r.status === 'non_compliant').length}
                        </p>
                      </div>
                    </div>

                    <Separator />

                    <div className="flex justify-between items-center text-sm">
                      <div>
                        <span className="text-muted-foreground">Last assessed:</span>
                        <span className="ml-2">{new Date(framework.lastAssessment).toLocaleDateString()}</span>
                      </div>
                      <div>
                        <span className="text-muted-foreground">Next:</span>
                        <span className="ml-2">{new Date(framework.nextAssessment).toLocaleDateString()}</span>
                      </div>
                    </div>

                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        onClick={() => onRunAssessment(framework.id)}
                        disabled={loading}
                      >
                        <RefreshCw className="h-3 w-3 mr-1" />
                        Run Assessment
                      </Button>
                      <Button size="sm" variant="outline">
                        <Eye className="h-3 w-3 mr-1" />
                        View Details
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="assessments" className="space-y-4">
          {/* Assessment History */}
          <Card>
            <CardHeader>
              <CardTitle>Assessment History</CardTitle>
              <CardDescription>Recent compliance assessments and their results</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[500px]">
                <div className="space-y-4">
                  {assessments.map((assessment) => (
                    <div key={assessment.id} className="p-4 border rounded-lg">
                      <div className="flex justify-between items-start mb-3">
                        <div>
                          <h3 className="font-semibold">
                            {frameworks.find(f => f.id === assessment.frameworkId)?.name || 'Unknown Framework'}
                          </h3>
                          <p className="text-sm text-muted-foreground">
                            Assessed by {assessment.assessorName}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge
                            variant={
                              assessment.status === 'completed' ? 'default' :
                              assessment.status === 'in_progress' ? 'secondary' :
                              'outline'
                            }
                            className="capitalize"
                          >
                            {assessment.status.replace('_', ' ')}
                          </Badge>
                          <span className="font-bold">{assessment.overallScore.toFixed(1)}%</span>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-3">
                        <div>
                          <span className="text-xs text-muted-foreground">Start Date:</span>
                          <p className="text-sm">{new Date(assessment.startDate).toLocaleDateString()}</p>
                        </div>
                        <div>
                          <span className="text-xs text-muted-foreground">End Date:</span>
                          <p className="text-sm">
                            {assessment.endDate ? new Date(assessment.endDate).toLocaleDateString() : 'In Progress'}
                          </p>
                        </div>
                        <div>
                          <span className="text-xs text-muted-foreground">Findings:</span>
                          <p className="text-sm">{assessment.findings.length} total</p>
                        </div>
                      </div>

                      <div className="flex items-center gap-4">
                        <div className="flex items-center gap-2 text-sm">
                          <div className="w-3 h-3 bg-red-500 rounded-full"></div>
                          <span>{assessment.findings.filter(f => f.severity === 'critical').length} Critical</span>
                        </div>
                        <div className="flex items-center gap-2 text-sm">
                          <div className="w-3 h-3 bg-orange-500 rounded-full"></div>
                          <span>{assessment.findings.filter(f => f.severity === 'high').length} High</span>
                        </div>
                        <div className="flex items-center gap-2 text-sm">
                          <div className="w-3 h-3 bg-yellow-500 rounded-full"></div>
                          <span>{assessment.findings.filter(f => f.severity === 'medium').length} Medium</span>
                        </div>
                        <div className="flex items-center gap-2 text-sm">
                          <div className="w-3 h-3 bg-green-500 rounded-full"></div>
                          <span>{assessment.findings.filter(f => f.severity === 'low').length} Low</span>
                        </div>
                      </div>

                      <div className="flex gap-2 mt-3">
                        <Button size="sm" variant="outline">
                          <Eye className="h-3 w-3 mr-1" />
                          View Report
                        </Button>
                        <Button size="sm" variant="outline">
                          <Download className="h-3 w-3 mr-1" />
                          Export
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="findings" className="space-y-4">
          {/* Findings Summary */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-red-600">
                  {assessments.flatMap(a => a.findings.filter(f => f.severity === 'critical' && f.status === 'open')).length}
                </div>
                <p className="text-sm text-muted-foreground">Critical Open</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-orange-600">
                  {assessments.flatMap(a => a.findings.filter(f => f.severity === 'high' && f.status === 'open')).length}
                </div>
                <p className="text-sm text-muted-foreground">High Open</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-yellow-600">
                  {assessments.flatMap(a => a.findings.filter(f => f.status === 'in_progress')).length}
                </div>
                <p className="text-sm text-muted-foreground">In Progress</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4 text-center">
                <div className="text-2xl font-bold text-green-600">
                  {assessments.flatMap(a => a.findings.filter(f => f.status === 'resolved')).length}
                </div>
                <p className="text-sm text-muted-foreground">Resolved</p>
              </CardContent>
            </Card>
          </div>

          {/* Detailed Findings */}
          <Card>
            <CardHeader>
              <CardTitle>Detailed Findings</CardTitle>
              <CardDescription>All compliance findings requiring attention</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[500px]">
                <div className="space-y-3">
                  {assessments
                    .flatMap(a => a.findings)
                    .sort((a, b) => {
                      const priorityOrder = { critical: 4, high: 3, medium: 2, low: 1 }
                      return priorityOrder[b.severity] - priorityOrder[a.severity]
                    })
                    .map((finding) => (
                      <div key={finding.id} className="p-4 border rounded-lg">
                        <div className="flex justify-between items-start mb-3">
                          <div className="flex items-center gap-2">
                            <Badge className={getPriorityColor(finding.severity)}>
                              {finding.severity}
                            </Badge>
                            <Badge variant="outline" className="capitalize">
                              {finding.type}
                            </Badge>
                            <Badge
                              variant={
                                finding.status === 'open' ? 'destructive' :
                                finding.status === 'in_progress' ? 'secondary' :
                                'default'
                              }
                            >
                              {finding.status.replace('_', ' ')}
                            </Badge>
                          </div>
                          <span className="text-sm text-muted-foreground">
                            Due: {new Date(finding.dueDate).toLocaleDateString()}
                          </span>
                        </div>

                        <h3 className="font-semibold mb-2">{finding.title}</h3>
                        <p className="text-sm text-muted-foreground mb-3">{finding.description}</p>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                          <div>
                            <span className="font-medium">Impact:</span>
                            <p className="text-muted-foreground mt-1">{finding.impact}</p>
                          </div>
                          <div>
                            <span className="font-medium">Remediation:</span>
                            <p className="text-muted-foreground mt-1">{finding.remediation}</p>
                          </div>
                        </div>

                        <div className="flex justify-between items-center mt-3 pt-3 border-t">
                          <span className="text-sm text-muted-foreground">
                            Assigned to: {finding.assignedTo}
                          </span>
                          <div className="flex gap-2">
                            <Button size="sm" variant="outline">
                              <Eye className="h-3 w-3 mr-1" />
                              View Details
                            </Button>
                            <Button size="sm" variant="outline">
                              <ExternalLink className="h-3 w-3 mr-1" />
                              Track Progress
                            </Button>
                          </div>
                        </div>
                      </div>
                    ))}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="reports" className="space-y-4">
          {/* Report Generation */}
          <Card>
            <CardHeader>
              <CardTitle>Compliance Reports</CardTitle>
              <CardDescription>Generate and download compliance reports</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {[
                  {
                    title: 'Executive Summary',
                    description: 'High-level compliance overview for leadership',
                    format: 'PDF',
                    icon: <FileText className="h-6 w-6" />
                  },
                  {
                    title: 'Detailed Assessment Report',
                    description: 'Comprehensive compliance assessment results',
                    format: 'PDF/Excel',
                    icon: <BookOpen className="h-6 w-6" />
                  },
                  {
                    title: 'Findings Report',
                    description: 'All open findings and remediation plans',
                    format: 'Excel',
                    icon: <Flag className="h-6 w-6" />
                  },
                  {
                    title: 'Evidence Inventory',
                    description: 'Complete list of compliance evidence',
                    format: 'Excel',
                    icon: <FileText className="h-6 w-6" />
                  },
                  {
                    title: 'Trend Analysis',
                    description: 'Historical compliance trends and projections',
                    format: 'PDF',
                    icon: <TrendingUp className="h-6 w-6" />
                  },
                  {
                    title: 'Audit Trail',
                    description: 'Complete audit trail for all activities',
                    format: 'PDF/Excel',
                    icon: <Activity className="h-6 w-6" />
                  }
                ].map((report, index) => (
                  <Card key={index} className="cursor-pointer hover:shadow-md transition-shadow">
                    <CardContent className="p-6">
                      <div className="flex items-start gap-3">
                        <div className="p-2 rounded-lg bg-blue-100">
                          {report.icon}
                        </div>
                        <div className="flex-1">
                          <h3 className="font-semibold mb-1">{report.title}</h3>
                          <p className="text-sm text-muted-foreground mb-3">{report.description}</p>
                          <div className="flex justify-between items-center">
                            <Badge variant="outline">{report.format}</Badge>
                            <Button size="sm">
                              <Download className="h-3 w-3 mr-1" />
                              Generate
                            </Button>
                          </div>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}