'use client'

import React, { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Switch } from '@/components/ui/switch'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'
import {
  Shield,
  Save,
  Play,
  Copy,
  Download,
  Upload,
  Trash2,
  Plus,
  Brain,
  Wand2,
  Eye,
  Code,
  AlertTriangle,
  CheckCircle,
  Settings,
  Users,
  Clock,
  Target,
  GitBranch,
  FileText,
  Lightbulb,
  Zap,
  Database,
  Network,
  Lock
} from 'lucide-react'

interface PolicyRule {
  id: string
  type: 'condition' | 'action' | 'validation'
  operator: 'equals' | 'contains' | 'greater_than' | 'less_than' | 'in' | 'not_in'
  field: string
  value: any
  description?: string
  enabled: boolean
}

interface PolicyConstraint {
  id: string
  name: string
  type: 'resource' | 'time' | 'approval' | 'compliance'
  rules: PolicyRule[]
  severity: 'low' | 'medium' | 'high' | 'critical'
  actions: string[]
}

interface Policy {
  id?: string
  name: string
  description: string
  version: string
  status: 'draft' | 'active' | 'deprecated' | 'archived'
  category: 'security' | 'compliance' | 'resource' | 'workflow' | 'quality'
  priority: 'low' | 'medium' | 'high' | 'critical'
  scope: string[]
  constraints: PolicyConstraint[]
  approvalRequired: boolean
  autoEnforcement: boolean
  schedule?: {
    enabled: boolean
    startDate?: string
    endDate?: string
    recurrence?: string
  }
  metadata: {
    createdBy: string
    createdAt: string
    updatedBy?: string
    updatedAt?: string
    tags: string[]
  }
}

interface PolicyEditorProps {
  policy?: Policy
  onSave: (policy: Policy) => void
  onValidate: (policy: Policy) => Promise<string[]>
  onPreview: (policy: Policy) => void
  onGenerateAI: (requirements: string) => Promise<Partial<Policy>>
  loading?: boolean
}

export default function PolicyEditor({
  policy,
  onSave,
  onValidate,
  onPreview,
  onGenerateAI,
  loading = false
}: PolicyEditorProps) {
  const [policyData, setPolicyData] = useState<Policy>({
    name: '',
    description: '',
    version: '1.0.0',
    status: 'draft',
    category: 'workflow',
    priority: 'medium',
    scope: [],
    constraints: [],
    approvalRequired: false,
    autoEnforcement: true,
    metadata: {
      createdBy: 'current_user',
      createdAt: new Date().toISOString(),
      tags: []
    }
  })

  const [activeTab, setActiveTab] = useState('basic')
  const [validationErrors, setValidationErrors] = useState<string[]>([])
  const [isValidating, setIsValidating] = useState(false)
  const [showAIGenerator, setShowAIGenerator] = useState(false)
  const [aiRequirements, setAiRequirements] = useState('')
  const [showPreview, setShowPreview] = useState(false)
  const [selectedConstraint, setSelectedConstraint] = useState<PolicyConstraint | null>(null)

  useEffect(() => {
    if (policy) {
      setPolicyData(policy)
    }
  }, [policy])

  const handleSave = async () => {
    setIsValidating(true)
    try {
      const errors = await onValidate(policyData)
      setValidationErrors(errors)

      if (errors.length === 0) {
        await onSave({
          ...policyData,
          metadata: {
            ...policyData.metadata,
            updatedBy: 'current_user',
            updatedAt: new Date().toISOString()
          }
        })
      }
    } catch (error) {
      console.error('Validation failed:', error)
      setValidationErrors(['Validation failed. Please check your policy configuration.'])
    } finally {
      setIsValidating(false)
    }
  }

  const handleAIGenerate = async () => {
    if (!aiRequirements.trim()) return

    try {
      const aiPolicy = await onGenerateAI(aiRequirements)
      setPolicyData(prev => ({
        ...prev,
        ...aiPolicy,
        name: aiPolicy.name || prev.name,
        description: aiPolicy.description || prev.description
      }))
      setShowAIGenerator(false)
      setAiRequirements('')
    } catch (error) {
      console.error('AI generation failed:', error)
    }
  }

  const addConstraint = () => {
    const newConstraint: PolicyConstraint = {
      id: `constraint_${Date.now()}`,
      name: 'New Constraint',
      type: 'resource',
      rules: [],
      severity: 'medium',
      actions: []
    }

    setPolicyData(prev => ({
      ...prev,
      constraints: [...prev.constraints, newConstraint]
    }))
  }

  const updateConstraint = (constraintId: string, updates: Partial<PolicyConstraint>) => {
    setPolicyData(prev => ({
      ...prev,
      constraints: prev.constraints.map(constraint =>
        constraint.id === constraintId ? { ...constraint, ...updates } : constraint
      )
    }))
  }

  const deleteConstraint = (constraintId: string) => {
    setPolicyData(prev => ({
      ...prev,
      constraints: prev.constraints.filter(constraint => constraint.id !== constraintId)
    }))
  }

  const addRule = (constraintId: string) => {
    const newRule: PolicyRule = {
      id: `rule_${Date.now()}`,
      type: 'condition',
      operator: 'equals',
      field: '',
      value: '',
      enabled: true
    }

    updateConstraint(constraintId, {
      rules: [...(policyData.constraints.find(c => c.id === constraintId)?.rules || []), newRule]
    })
  }

  const updateRule = (constraintId: string, ruleId: string, updates: Partial<PolicyRule>) => {
    const constraint = policyData.constraints.find(c => c.id === constraintId)
    if (!constraint) return

    const updatedRules = constraint.rules.map(rule =>
      rule.id === ruleId ? { ...rule, ...updates } : rule
    )

    updateConstraint(constraintId, { rules: updatedRules })
  }

  const deleteRule = (constraintId: string, ruleId: string) => {
    const constraint = policyData.constraints.find(c => c.id === constraintId)
    if (!constraint) return

    const updatedRules = constraint.rules.filter(rule => rule.id !== ruleId)
    updateConstraint(constraintId, { rules: updatedRules })
  }

  const addTag = (tag: string) => {
    if (tag && !policyData.metadata.tags.includes(tag)) {
      setPolicyData(prev => ({
        ...prev,
        metadata: {
          ...prev.metadata,
          tags: [...prev.metadata.tags, tag]
        }
      }))
    }
  }

  const removeTag = (tag: string) => {
    setPolicyData(prev => ({
      ...prev,
      metadata: {
        ...prev.metadata,
        tags: prev.metadata.tags.filter(t => t !== tag)
      }
    }))
  }

  const addScope = (scope: string) => {
    if (scope && !policyData.scope.includes(scope)) {
      setPolicyData(prev => ({
        ...prev,
        scope: [...prev.scope, scope]
      }))
    }
  }

  const removeScope = (scope: string) => {
    setPolicyData(prev => ({
      ...prev,
      scope: prev.scope.filter(s => s !== scope)
    }))
  }

  const generateDSL = () => {
    let dsl = `policy "${policyData.name}" {\n`
    dsl += `  version = "${policyData.version}"\n`
    dsl += `  description = "${policyData.description}"\n`
    dsl += `  category = "${policyData.category}"\n`
    dsl += `  priority = "${policyData.priority}"\n`
    dsl += `  auto_enforcement = ${policyData.autoEnforcement}\n`
    dsl += `  approval_required = ${policyData.approvalRequired}\n\n`

    if (policyData.scope.length > 0) {
      dsl += `  scope = [${policyData.scope.map(s => `"${s}"`).join(', ')}]\n\n`
    }

    policyData.constraints.forEach(constraint => {
      dsl += `  constraint "${constraint.name}" {\n`
      dsl += `    type = "${constraint.type}"\n`
      dsl += `    severity = "${constraint.severity}"\n\n`

      constraint.rules.forEach(rule => {
        if (rule.enabled) {
          dsl += `    rule {\n`
          dsl += `      type = "${rule.type}"\n`
          dsl += `      field = "${rule.field}"\n`
          dsl += `      operator = "${rule.operator}"\n`
          dsl += `      value = "${rule.value}"\n`
          dsl += `    }\n\n`
        }
      })

      if (constraint.actions.length > 0) {
        dsl += `    actions = [${constraint.actions.map(a => `"${a}"`).join(', ')}]\n`
      }

      dsl += `  }\n\n`
    })

    dsl += `}`

    return dsl
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'active': return 'bg-green-500'
      case 'draft': return 'bg-blue-500'
      case 'deprecated': return 'bg-yellow-500'
      case 'archived': return 'bg-gray-500'
      default: return 'bg-gray-500'
    }
  }

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'critical': return 'bg-red-500'
      case 'high': return 'bg-orange-500'
      case 'medium': return 'bg-yellow-500'
      case 'low': return 'bg-green-500'
      default: return 'bg-gray-500'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Shield className="h-8 w-8" />
            Policy Editor
          </h1>
          <p className="text-muted-foreground">Create and manage governance policies with AI assistance</p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            onClick={() => setShowAIGenerator(!showAIGenerator)}
          >
            <Brain className="h-4 w-4 mr-2" />
            AI Generator
          </Button>
          <Button
            variant="outline"
            onClick={() => setShowPreview(true)}
          >
            <Eye className="h-4 w-4 mr-2" />
            Preview
          </Button>
          <Button onClick={handleSave} disabled={isValidating || loading}>
            <Save className="h-4 w-4 mr-2" />
            {isValidating ? 'Validating...' : 'Save Policy'}
          </Button>
        </div>
      </div>

      {/* Policy Status */}
      <Card className="border-l-4 border-l-blue-500">
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div>
                <CardTitle className="text-lg">{policyData.name || 'Untitled Policy'}</CardTitle>
                <CardDescription>Version {policyData.version}</CardDescription>
              </div>
              <div className="flex gap-2">
                <Badge className={getStatusColor(policyData.status)}>
                  {policyData.status}
                </Badge>
                <Badge className={getPriorityColor(policyData.priority)}>
                  {policyData.priority}
                </Badge>
                <Badge variant="outline" className="capitalize">
                  {policyData.category}
                </Badge>
              </div>
            </div>
            <div className="flex items-center gap-4 text-sm text-muted-foreground">
              <span>{policyData.constraints.length} constraints</span>
              <span>{policyData.scope.length} scopes</span>
            </div>
          </div>
        </CardHeader>
      </Card>

      {/* AI Generator Panel */}
      {showAIGenerator && (
        <Card className="border-blue-200 bg-blue-50/50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Wand2 className="h-5 w-5 text-blue-600" />
              AI Policy Generator
            </CardTitle>
            <CardDescription>
              Describe your governance requirements and let AI generate the policy
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Textarea
              placeholder="Describe your policy requirements (e.g., 'Create a security policy that requires approval for production deployments and enforces resource quotas for development environments')"
              value={aiRequirements}
              onChange={(e) => setAiRequirements(e.target.value)}
              rows={3}
            />
            <div className="flex gap-2">
              <Button onClick={handleAIGenerate} disabled={!aiRequirements.trim()}>
                <Zap className="h-4 w-4 mr-2" />
                Generate Policy
              </Button>
              <Button variant="outline" onClick={() => setShowAIGenerator(false)}>
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Validation Errors */}
      {validationErrors.length > 0 && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertDescription>
            <div className="space-y-1">
              <p className="font-medium">Policy Validation Errors:</p>
              <ul className="list-disc list-inside space-y-1">
                {validationErrors.map((error, index) => (
                  <li key={index} className="text-sm">{error}</li>
                ))}
              </ul>
            </div>
          </AlertDescription>
        </Alert>
      )}

      {/* Policy Configuration */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="basic">Basic</TabsTrigger>
          <TabsTrigger value="constraints">Constraints</TabsTrigger>
          <TabsTrigger value="rules">Rules Designer</TabsTrigger>
          <TabsTrigger value="enforcement">Enforcement</TabsTrigger>
          <TabsTrigger value="dsl">DSL Code</TabsTrigger>
        </TabsList>

        <TabsContent value="basic" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Basic Information</CardTitle>
                <CardDescription>Essential policy settings</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="name">Policy Name</Label>
                  <Input
                    id="name"
                    value={policyData.name}
                    onChange={(e) => setPolicyData(prev => ({ ...prev, name: e.target.value }))}
                    placeholder="Enter policy name"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="description">Description</Label>
                  <Textarea
                    id="description"
                    value={policyData.description}
                    onChange={(e) => setPolicyData(prev => ({ ...prev, description: e.target.value }))}
                    placeholder="Describe the purpose of this policy"
                    rows={3}
                  />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="category">Category</Label>
                    <Select
                      value={policyData.category}
                      onValueChange={(value: any) => setPolicyData(prev => ({ ...prev, category: value }))}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="security">Security</SelectItem>
                        <SelectItem value="compliance">Compliance</SelectItem>
                        <SelectItem value="resource">Resource Management</SelectItem>
                        <SelectItem value="workflow">Workflow</SelectItem>
                        <SelectItem value="quality">Quality Assurance</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="priority">Priority</Label>
                    <Select
                      value={policyData.priority}
                      onValueChange={(value: any) => setPolicyData(prev => ({ ...prev, priority: value }))}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="low">Low</SelectItem>
                        <SelectItem value="medium">Medium</SelectItem>
                        <SelectItem value="high">High</SelectItem>
                        <SelectItem value="critical">Critical</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="version">Version</Label>
                    <Input
                      id="version"
                      value={policyData.version}
                      onChange={(e) => setPolicyData(prev => ({ ...prev, version: e.target.value }))}
                      placeholder="1.0.0"
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="status">Status</Label>
                    <Select
                      value={policyData.status}
                      onValueChange={(value: any) => setPolicyData(prev => ({ ...prev, status: value }))}
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="draft">Draft</SelectItem>
                        <SelectItem value="active">Active</SelectItem>
                        <SelectItem value="deprecated">Deprecated</SelectItem>
                        <SelectItem value="archived">Archived</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Scope & Tags</CardTitle>
                <CardDescription>Define policy scope and metadata</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <Label>Policy Scope</Label>
                  <div className="flex flex-wrap gap-2 mb-2">
                    {policyData.scope.map((scope) => (
                      <Badge key={scope} variant="secondary" className="cursor-pointer">
                        {scope}
                        <button
                          onClick={() => removeScope(scope)}
                          className="ml-1 text-muted-foreground hover:text-foreground"
                        >
                          ×
                        </button>
                      </Badge>
                    ))}
                  </div>
                  <Input
                    placeholder="Add scope (e.g., production, development) and press Enter"
                    onKeyPress={(e) => {
                      if (e.key === 'Enter') {
                        addScope(e.currentTarget.value)
                        e.currentTarget.value = ''
                      }
                    }}
                  />
                </div>

                <div className="space-y-2">
                  <Label>Tags</Label>
                  <div className="flex flex-wrap gap-2 mb-2">
                    {policyData.metadata.tags.map((tag) => (
                      <Badge key={tag} variant="outline" className="cursor-pointer">
                        {tag}
                        <button
                          onClick={() => removeTag(tag)}
                          className="ml-1 text-muted-foreground hover:text-foreground"
                        >
                          ×
                        </button>
                      </Badge>
                    ))}
                  </div>
                  <Input
                    placeholder="Add tag and press Enter"
                    onKeyPress={(e) => {
                      if (e.key === 'Enter') {
                        addTag(e.currentTarget.value)
                        e.currentTarget.value = ''
                      }
                    }}
                  />
                </div>

                <Separator />

                <div className="space-y-3">
                  <h4 className="font-medium">Metadata</h4>
                  <div className="text-sm space-y-1">
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Created By:</span>
                      <span>{policyData.metadata.createdBy}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Created At:</span>
                      <span>{new Date(policyData.metadata.createdAt).toLocaleDateString()}</span>
                    </div>
                    {policyData.metadata.updatedAt && (
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Last Updated:</span>
                        <span>{new Date(policyData.metadata.updatedAt).toLocaleDateString()}</span>
                      </div>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="constraints" className="space-y-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Policy Constraints</CardTitle>
                <CardDescription>Define constraints and conditions for policy enforcement</CardDescription>
              </div>
              <Button onClick={addConstraint} size="sm">
                <Plus className="h-4 w-4 mr-2" />
                Add Constraint
              </Button>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[600px]">
                <div className="space-y-4">
                  {policyData.constraints.map((constraint) => (
                    <div key={constraint.id} className="p-4 border rounded-lg space-y-3">
                      <div className="flex justify-between items-start">
                        <div className="flex items-center gap-3">
                          <div className="p-2 rounded-lg bg-blue-100">
                            {constraint.type === 'resource' && <Database className="h-4 w-4 text-blue-600" />}
                            {constraint.type === 'time' && <Clock className="h-4 w-4 text-blue-600" />}
                            {constraint.type === 'approval' && <Users className="h-4 w-4 text-blue-600" />}
                            {constraint.type === 'compliance' && <Shield className="h-4 w-4 text-blue-600" />}
                          </div>
                          <div>
                            <h3 className="font-medium">{constraint.name}</h3>
                            <div className="flex gap-2 mt-1">
                              <Badge variant="outline" className="capitalize">
                                {constraint.type}
                              </Badge>
                              <Badge
                                className={constraint.severity === 'critical' ? 'bg-red-500' :
                                         constraint.severity === 'high' ? 'bg-orange-500' :
                                         constraint.severity === 'medium' ? 'bg-yellow-500' :
                                         'bg-green-500'}
                              >
                                {constraint.severity}
                              </Badge>
                            </div>
                          </div>
                        </div>
                        <div className="flex gap-2">
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setSelectedConstraint(constraint)}
                          >
                            <Settings className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => deleteConstraint(constraint.id)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div>
                          <Label>Constraint Name</Label>
                          <Input
                            value={constraint.name}
                            onChange={(e) => updateConstraint(constraint.id, { name: e.target.value })}
                          />
                        </div>

                        <div>
                          <Label>Type</Label>
                          <Select
                            value={constraint.type}
                            onValueChange={(value: any) => updateConstraint(constraint.id, { type: value })}
                          >
                            <SelectTrigger>
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="resource">Resource</SelectItem>
                              <SelectItem value="time">Time</SelectItem>
                              <SelectItem value="approval">Approval</SelectItem>
                              <SelectItem value="compliance">Compliance</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                      </div>

                      <div>
                        <Label>Severity</Label>
                        <Select
                          value={constraint.severity}
                          onValueChange={(value: any) => updateConstraint(constraint.id, { severity: value })}
                        >
                          <SelectTrigger>
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="low">Low</SelectItem>
                            <SelectItem value="medium">Medium</SelectItem>
                            <SelectItem value="high">High</SelectItem>
                            <SelectItem value="critical">Critical</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>

                      <div>
                        <div className="flex justify-between items-center mb-2">
                          <Label>Rules ({constraint.rules.length})</Label>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => addRule(constraint.id)}
                          >
                            <Plus className="h-4 w-4 mr-1" />
                            Add Rule
                          </Button>
                        </div>
                        <div className="space-y-2 max-h-40 overflow-y-auto">
                          {constraint.rules.map((rule) => (
                            <div key={rule.id} className="flex items-center gap-2 p-2 bg-gray-50 rounded">
                              <Switch
                                checked={rule.enabled}
                                onCheckedChange={(checked) => updateRule(constraint.id, rule.id, { enabled: checked })}
                              />
                              <span className="text-sm flex-1">
                                {rule.field} {rule.operator} {rule.value}
                              </span>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => deleteRule(constraint.id, rule.id)}
                              >
                                <Trash2 className="h-3 w-3" />
                              </Button>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  ))}

                  {policyData.constraints.length === 0 && (
                    <div className="text-center py-8 text-muted-foreground">
                      No constraints defined. Click "Add Constraint" to get started.
                    </div>
                  )}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="rules" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <GitBranch className="h-5 w-5" />
                Visual Rules Designer
              </CardTitle>
              <CardDescription>
                Design policy rules using a visual interface
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="h-[500px] border-2 border-dashed border-gray-300 rounded-lg flex items-center justify-center">
                <div className="text-center text-muted-foreground">
                  <GitBranch className="h-12 w-12 mx-auto mb-4 opacity-50" />
                  <h3 className="text-lg font-medium mb-2">Visual Rules Designer</h3>
                  <p className="text-sm">
                    Drag and drop interface for creating complex policy rules
                  </p>
                  <p className="text-xs mt-2">
                    Integration with visual workflow builder needed
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="enforcement" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>Enforcement Settings</CardTitle>
                <CardDescription>Configure how policies are enforced</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <Label className="text-base">Auto Enforcement</Label>
                    <p className="text-sm text-muted-foreground">
                      Automatically enforce policy violations
                    </p>
                  </div>
                  <Switch
                    checked={policyData.autoEnforcement}
                    onCheckedChange={(checked) => setPolicyData(prev => ({ ...prev, autoEnforcement: checked }))}
                  />
                </div>

                <div className="flex items-center justify-between">
                  <div>
                    <Label className="text-base">Approval Required</Label>
                    <p className="text-sm text-muted-foreground">
                      Require approval for policy changes
                    </p>
                  </div>
                  <Switch
                    checked={policyData.approvalRequired}
                    onCheckedChange={(checked) => setPolicyData(prev => ({ ...prev, approvalRequired: checked }))}
                  />
                </div>

                <Separator />

                <div className="space-y-3">
                  <h4 className="font-medium">Schedule Settings</h4>
                  <div className="flex items-center justify-between">
                    <Label>Enable Scheduling</Label>
                    <Switch
                      checked={policyData.schedule?.enabled || false}
                      onCheckedChange={(checked) => setPolicyData(prev => ({
                        ...prev,
                        schedule: {
                          ...prev.schedule,
                          enabled: checked
                        }
                      }))}
                    />
                  </div>

                  {policyData.schedule?.enabled && (
                    <div className="space-y-3 ml-6">
                      <div>
                        <Label>Start Date</Label>
                        <Input
                          type="datetime-local"
                          value={policyData.schedule.startDate || ''}
                          onChange={(e) => setPolicyData(prev => ({
                            ...prev,
                            schedule: { ...prev.schedule!, startDate: e.target.value }
                          }))}
                        />
                      </div>

                      <div>
                        <Label>End Date (Optional)</Label>
                        <Input
                          type="datetime-local"
                          value={policyData.schedule.endDate || ''}
                          onChange={(e) => setPolicyData(prev => ({
                            ...prev,
                            schedule: { ...prev.schedule!, endDate: e.target.value }
                          }))}
                        />
                      </div>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>AI Enforcement Insights</CardTitle>
                <CardDescription>AI-powered enforcement recommendations</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-3">
                  <div className="p-3 border rounded-lg bg-green-50">
                    <div className="flex items-center gap-2 mb-2">
                      <CheckCircle className="h-4 w-4 text-green-500" />
                      <span className="font-medium">Enforcement Health</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Policy configuration is well-structured for enforcement
                    </p>
                  </div>

                  <div className="p-3 border rounded-lg bg-blue-50">
                    <div className="flex items-center gap-2 mb-2">
                      <Lightbulb className="h-4 w-4 text-blue-500" />
                      <span className="font-medium">Optimization Suggestion</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      Consider enabling auto-enforcement for resource constraints to reduce manual overhead
                    </p>
                  </div>

                  <div className="p-3 border rounded-lg bg-yellow-50">
                    <div className="flex items-center gap-2 mb-2">
                      <AlertTriangle className="h-4 w-4 text-yellow-500" />
                      <span className="font-medium">Potential Conflict</span>
                    </div>
                    <p className="text-sm text-muted-foreground">
                      High-priority policy may conflict with existing resource policies
                    </p>
                  </div>
                </div>

                <Separator />

                <div className="space-y-2">
                  <h4 className="font-medium">Enforcement Metrics</h4>
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-muted-foreground">Expected Violations</span>
                      <p className="font-medium">2-5 per day</p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Auto-Resolution</span>
                      <p className="font-medium">85%</p>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="dsl" className="space-y-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Code className="h-5 w-5" />
                  Policy DSL Code
                </CardTitle>
                <CardDescription>
                  Generated policy configuration in Domain Specific Language
                </CardDescription>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" size="sm">
                  <Copy className="h-4 w-4 mr-2" />
                  Copy
                </Button>
                <Button variant="outline" size="sm">
                  <Download className="h-4 w-4 mr-2" />
                  Export
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <div className="relative">
                <pre className="bg-gray-50 p-4 rounded-lg overflow-x-auto text-sm font-mono max-h-[500px] overflow-y-auto">
                  <code>{generateDSL()}</code>
                </pre>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Preview Dialog */}
      <Dialog open={showPreview} onOpenChange={setShowPreview}>
        <DialogContent className="max-w-4xl max-h-[80vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Policy Preview</DialogTitle>
            <DialogDescription>
              Preview how this policy will appear and function
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Shield className="h-5 w-5" />
                  {policyData.name}
                </CardTitle>
                <div className="flex gap-2">
                  <Badge className={getStatusColor(policyData.status)}>
                    {policyData.status}
                  </Badge>
                  <Badge className={getPriorityColor(policyData.priority)}>
                    {policyData.priority}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent>
                <p className="text-muted-foreground mb-4">{policyData.description}</p>

                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span className="font-medium">Category:</span> {policyData.category}
                  </div>
                  <div>
                    <span className="font-medium">Version:</span> {policyData.version}
                  </div>
                  <div>
                    <span className="font-medium">Auto Enforcement:</span> {policyData.autoEnforcement ? 'Yes' : 'No'}
                  </div>
                  <div>
                    <span className="font-medium">Approval Required:</span> {policyData.approvalRequired ? 'Yes' : 'No'}
                  </div>
                </div>

                {policyData.constraints.length > 0 && (
                  <div className="mt-4">
                    <h4 className="font-medium mb-2">Constraints ({policyData.constraints.length})</h4>
                    <div className="space-y-2">
                      {policyData.constraints.map((constraint) => (
                        <div key={constraint.id} className="p-2 border rounded text-sm">
                          <div className="font-medium">{constraint.name}</div>
                          <div className="text-muted-foreground">
                            {constraint.type} • {constraint.severity} • {constraint.rules.length} rules
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}