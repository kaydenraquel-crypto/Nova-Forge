"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Separator } from "@/components/ui/separator"
import {
  Save,
  Plus,
  Trash2,
  FileText,
  Edit,
  Eye,
  Download,
  Upload,
  AlertTriangle,
  CheckCircle,
  Clock
} from "lucide-react"
import { PolicyDSLEditor } from "../components/PolicyDSLEditor"

interface Policy {
  id: string
  name: string
  description: string
  category: string
  status: "draft" | "active" | "deprecated" | "pending_approval"
  version: string
  author: string
  createdAt: string
  updatedAt: string
  content: string
  tags: string[]
  enforcement: "strict" | "permissive" | "monitoring"
  approvals?: {
    required: number
    received: number
    reviewers: string[]
  }
}

const mockPolicies: Policy[] = [
  {
    id: "policy-1",
    name: "Resource Management Policy",
    description: "Defines resource allocation limits and optimization guidelines",
    category: "infrastructure",
    status: "active",
    version: "2.1.0",
    author: "admin@company.com",
    createdAt: "2025-01-10T10:00:00Z",
    updatedAt: "2025-01-15T14:30:00Z",
    content: `policy "resource_management" {
  description = "Enforce resource allocation policies"

  rule "cpu_limit" {
    condition = "sum(containers[].resources.limits.cpu) > 8"
    action = "deny"
    message = "Total CPU allocation cannot exceed 8 cores"
  }

  rule "memory_efficiency" {
    condition = "container.resources.requests.memory / container.resources.limits.memory < 0.5"
    action = "warn"
    message = "Memory request is less than 50% of limit - consider optimization"
  }
}`,
    tags: ["resources", "limits", "optimization"],
    enforcement: "strict"
  },
  {
    id: "policy-2",
    name: "Security Baseline",
    description: "Core security requirements for all deployments",
    category: "security",
    status: "pending_approval",
    version: "1.0.0",
    author: "security@company.com",
    createdAt: "2025-01-14T09:00:00Z",
    updatedAt: "2025-01-15T16:45:00Z",
    content: `policy "security_baseline" {
  description = "Essential security controls"

  rule "no_privileged" {
    condition = "container.securityContext.privileged == true"
    action = "deny"
    message = "Privileged containers are not allowed"
  }

  rule "readonly_root" {
    condition = "!container.securityContext.readOnlyRootFilesystem"
    action = "warn"
    message = "Consider making root filesystem read-only"
  }
}`,
    tags: ["security", "containers", "compliance"],
    enforcement: "strict",
    approvals: {
      required: 2,
      received: 1,
      reviewers: ["lead@company.com", "security-lead@company.com"]
    }
  }
]

const POLICY_CATEGORIES = [
  "infrastructure",
  "security",
  "compliance",
  "quality",
  "deployment",
  "monitoring",
  "custom"
]

const getStatusBadge = (status: Policy["status"]) => {
  const variants = {
    draft: "secondary",
    active: "default",
    deprecated: "outline",
    pending_approval: "destructive"
  } as const

  const labels = {
    draft: "Draft",
    active: "Active",
    deprecated: "Deprecated",
    pending_approval: "Pending Approval"
  }

  return (
    <Badge variant={variants[status]}>
      {labels[status]}
    </Badge>
  )
}

const getStatusIcon = (status: Policy["status"]) => {
  switch (status) {
    case "active":
      return <CheckCircle className="h-4 w-4 text-green-500" />
    case "pending_approval":
      return <Clock className="h-4 w-4 text-yellow-500" />
    case "deprecated":
      return <AlertTriangle className="h-4 w-4 text-red-500" />
    default:
      return <Edit className="h-4 w-4 text-gray-500" />
  }
}

export default function PolicyEditor() {
  const [policies, setPolicies] = useState<Policy[]>(mockPolicies)
  const [selectedPolicy, setSelectedPolicy] = useState<Policy | null>(policies[0])
  const [isEditing, setIsEditing] = useState(false)
  const [currentContent, setCurrentContent] = useState(selectedPolicy?.content || "")

  const createNewPolicy = () => {
    const newPolicy: Policy = {
      id: `policy-${Date.now()}`,
      name: "New Policy",
      description: "Description for new policy",
      category: "custom",
      status: "draft",
      version: "1.0.0",
      author: "user@company.com",
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      content: `# New Policy Template
policy "new_policy" {
  description = "Add your policy description here"

  rule "example_rule" {
    condition = "true"
    action = "allow"
    message = "Example rule"
  }
}`,
      tags: [],
      enforcement: "permissive"
    }

    setPolicies([...policies, newPolicy])
    setSelectedPolicy(newPolicy)
    setCurrentContent(newPolicy.content)
    setIsEditing(true)
  }

  const savePolicy = () => {
    if (!selectedPolicy) return

    const updatedPolicy = {
      ...selectedPolicy,
      content: currentContent,
      updatedAt: new Date().toISOString()
    }

    setPolicies(policies.map(p => p.id === selectedPolicy.id ? updatedPolicy : p))
    setSelectedPolicy(updatedPolicy)
    setIsEditing(false)
  }

  const deletePolicy = (policyId: string) => {
    setPolicies(policies.filter(p => p.id !== policyId))
    if (selectedPolicy?.id === policyId) {
      setSelectedPolicy(policies.find(p => p.id !== policyId) || null)
    }
  }

  const updatePolicyField = (field: keyof Policy, value: any) => {
    if (!selectedPolicy) return

    const updatedPolicy = { ...selectedPolicy, [field]: value }
    setSelectedPolicy(updatedPolicy)
    setPolicies(policies.map(p => p.id === selectedPolicy.id ? updatedPolicy : p))
  }

  const exportPolicy = () => {
    if (!selectedPolicy) return

    const dataStr = JSON.stringify(selectedPolicy, null, 2)
    const dataUri = 'data:application/json;charset=utf-8,'+ encodeURIComponent(dataStr)

    const exportFileDefaultName = `policy-${selectedPolicy.name.toLowerCase().replace(/\s+/g, '-')}.json`

    const linkElement = document.createElement('a')
    linkElement.setAttribute('href', dataUri)
    linkElement.setAttribute('download', exportFileDefaultName)
    linkElement.click()
  }

  if (!selectedPolicy) {
    return (
      <div className="space-y-6 p-6">
        <div className="text-center">
          <h1 className="text-3xl font-bold tracking-tight">Policy Editor</h1>
          <p className="text-muted-foreground mt-2">No policies found</p>
          <Button onClick={createNewPolicy} className="mt-4">
            <Plus className="h-4 w-4 mr-2" />
            Create First Policy
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6 p-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Policy Editor</h1>
          <p className="text-muted-foreground">
            Create and manage governance policies using DSL
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" onClick={() => document.getElementById('file-upload')?.click()}>
            <Upload className="h-4 w-4 mr-2" />
            Import
          </Button>
          <input
            id="file-upload"
            type="file"
            accept=".json"
            className="hidden"
            onChange={(e) => {
              // Handle file import
              const file = e.target.files?.[0]
              if (file) {
                const reader = new FileReader()
                reader.onload = (event) => {
                  try {
                    const policy = JSON.parse(event.target?.result as string)
                    setPolicies([...policies, { ...policy, id: `policy-${Date.now()}` }])
                  } catch (error) {
                    console.error('Error importing policy:', error)
                  }
                }
                reader.readAsText(file)
              }
            }}
          />
          <Button variant="outline" onClick={exportPolicy}>
            <Download className="h-4 w-4 mr-2" />
            Export
          </Button>
          <Button onClick={createNewPolicy}>
            <Plus className="h-4 w-4 mr-2" />
            New Policy
          </Button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Sidebar - Policy List */}
        <div className="lg:col-span-3">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Policies</CardTitle>
              <CardDescription>
                Select a policy to edit
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {policies.map((policy) => (
                <div
                  key={policy.id}
                  className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                    selectedPolicy?.id === policy.id
                      ? "border-primary bg-primary/5"
                      : "border-border hover:bg-accent"
                  }`}
                  onClick={() => {
                    setSelectedPolicy(policy)
                    setCurrentContent(policy.content)
                    setIsEditing(false)
                  }}
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <p className="font-medium text-sm truncate">{policy.name}</p>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation()
                          deletePolicy(policy.id)
                        }}
                        className="h-6 w-6 p-0"
                      >
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                    <div className="flex items-center gap-2">
                      {getStatusIcon(policy.status)}
                      {getStatusBadge(policy.status)}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      v{policy.version} • {policy.category}
                    </p>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        {/* Main Editor Area */}
        <div className="lg:col-span-9">
          <Tabs defaultValue="metadata" className="space-y-4">
            <TabsList>
              <TabsTrigger value="metadata">Metadata</TabsTrigger>
              <TabsTrigger value="editor">Policy Editor</TabsTrigger>
              <TabsTrigger value="preview">Preview</TabsTrigger>
              <TabsTrigger value="history">History</TabsTrigger>
            </TabsList>

            <TabsContent value="metadata" className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Policy Metadata</CardTitle>
                  <CardDescription>
                    Basic information about the policy
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="space-y-2">
                      <Label htmlFor="policy-name">Policy Name</Label>
                      <Input
                        id="policy-name"
                        value={selectedPolicy.name}
                        onChange={(e) => updatePolicyField('name', e.target.value)}
                        placeholder="Enter policy name"
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="policy-version">Version</Label>
                      <Input
                        id="policy-version"
                        value={selectedPolicy.version}
                        onChange={(e) => updatePolicyField('version', e.target.value)}
                        placeholder="1.0.0"
                      />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="policy-description">Description</Label>
                    <Input
                      id="policy-description"
                      value={selectedPolicy.description}
                      onChange={(e) => updatePolicyField('description', e.target.value)}
                      placeholder="Describe the purpose of this policy"
                    />
                  </div>

                  <div className="grid gap-4 md:grid-cols-3">
                    <div className="space-y-2">
                      <Label htmlFor="policy-category">Category</Label>
                      <Select
                        value={selectedPolicy.category}
                        onValueChange={(value) => updatePolicyField('category', value)}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {POLICY_CATEGORIES.map((category) => (
                            <SelectItem key={category} value={category}>
                              {category.charAt(0).toUpperCase() + category.slice(1)}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="policy-status">Status</Label>
                      <Select
                        value={selectedPolicy.status}
                        onValueChange={(value) => updatePolicyField('status', value)}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="draft">Draft</SelectItem>
                          <SelectItem value="pending_approval">Pending Approval</SelectItem>
                          <SelectItem value="active">Active</SelectItem>
                          <SelectItem value="deprecated">Deprecated</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="policy-enforcement">Enforcement</Label>
                      <Select
                        value={selectedPolicy.enforcement}
                        onValueChange={(value) => updatePolicyField('enforcement', value)}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="strict">Strict</SelectItem>
                          <SelectItem value="permissive">Permissive</SelectItem>
                          <SelectItem value="monitoring">Monitoring Only</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label>Tags</Label>
                    <div className="flex flex-wrap gap-2">
                      {selectedPolicy.tags.map((tag, index) => (
                        <Badge key={index} variant="outline">
                          {tag}
                          <Button
                            variant="ghost"
                            size="sm"
                            className="ml-2 h-4 w-4 p-0"
                            onClick={() => {
                              const newTags = selectedPolicy.tags.filter((_, i) => i !== index)
                              updatePolicyField('tags', newTags)
                            }}
                          >
                            ×
                          </Button>
                        </Badge>
                      ))}
                    </div>
                    <div className="flex gap-2">
                      <Input placeholder="Add tag" id="new-tag" />
                      <Button
                        onClick={() => {
                          const input = document.getElementById("new-tag") as HTMLInputElement
                          if (input.value.trim()) {
                            updatePolicyField('tags', [...selectedPolicy.tags, input.value.trim()])
                            input.value = ""
                          }
                        }}
                      >
                        Add
                      </Button>
                    </div>
                  </div>

                  {selectedPolicy.approvals && (
                    <Alert>
                      <Clock className="h-4 w-4" />
                      <AlertTitle>Approval Required</AlertTitle>
                      <AlertDescription>
                        This policy requires {selectedPolicy.approvals.required} approvals.
                        Currently {selectedPolicy.approvals.received} of {selectedPolicy.approvals.required} received.
                      </AlertDescription>
                    </Alert>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="editor" className="space-y-4">
              <PolicyDSLEditor
                initialValue={selectedPolicy.content}
                onChange={setCurrentContent}
                readOnly={false}
              />

              <div className="flex items-center justify-end gap-3">
                <Button variant="outline" onClick={() => setIsEditing(false)}>
                  Cancel
                </Button>
                <Button onClick={savePolicy}>
                  <Save className="h-4 w-4 mr-2" />
                  Save Policy
                </Button>
              </div>
            </TabsContent>

            <TabsContent value="preview" className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Policy Preview</CardTitle>
                  <CardDescription>
                    Read-only view of the current policy
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <PolicyDSLEditor
                    initialValue={currentContent}
                    readOnly={true}
                  />
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="history" className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Policy History</CardTitle>
                  <CardDescription>
                    Version history and change log
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    <div className="flex items-center gap-4 p-4 border rounded-lg">
                      <div className="w-2 h-2 bg-green-500 rounded-full" />
                      <div className="flex-1">
                        <p className="font-medium">Version {selectedPolicy.version}</p>
                        <p className="text-sm text-muted-foreground">
                          Updated by {selectedPolicy.author} on {new Date(selectedPolicy.updatedAt).toLocaleDateString()}
                        </p>
                        <p className="text-sm text-muted-foreground mt-1">
                          Current version • {selectedPolicy.status}
                        </p>
                      </div>
                      <Button variant="outline" size="sm">
                        <Eye className="h-4 w-4 mr-2" />
                        View
                      </Button>
                    </div>

                    <div className="flex items-center gap-4 p-4 border rounded-lg opacity-75">
                      <div className="w-2 h-2 bg-gray-400 rounded-full" />
                      <div className="flex-1">
                        <p className="font-medium">Version 2.0.0</p>
                        <p className="text-sm text-muted-foreground">
                          Updated by admin@company.com on {new Date(selectedPolicy.createdAt).toLocaleDateString()}
                        </p>
                        <p className="text-sm text-muted-foreground mt-1">
                          Initial version
                        </p>
                      </div>
                      <Button variant="outline" size="sm">
                        <Eye className="h-4 w-4 mr-2" />
                        View
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </div>
  )
}