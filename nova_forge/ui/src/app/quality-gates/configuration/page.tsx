"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Slider } from "@/components/ui/slider"
import { Badge } from "@/components/ui/badge"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Separator } from "@/components/ui/separator"
import {
  Save,
  Plus,
  Trash2,
  Settings,
  AlertTriangle,
  CheckCircle,
  Info,
  Eye,
  EyeOff
} from "lucide-react"

interface QualityGateConfig {
  id: string
  name: string
  description: string
  enabled: boolean
  thresholds: {
    testCoverage: number
    codeQuality: number
    securityScore: number
    performanceScore: number
  }
  conditions: QualityCondition[]
  actions: QualityAction[]
  bypassRoles: string[]
  notifications: NotificationConfig
}

interface QualityCondition {
  id: string
  type: "metric" | "custom"
  metric?: string
  operator: ">" | ">=" | "<" | "<=" | "==" | "!="
  value: number
  description: string
  enabled: boolean
}

interface QualityAction {
  id: string
  type: "block" | "warn" | "notify" | "custom"
  description: string
  enabled: boolean
  parameters?: Record<string, any>
}

interface NotificationConfig {
  enabled: boolean
  channels: string[]
  template: string
  recipients: string[]
}

const mockQualityGates: QualityGateConfig[] = [
  {
    id: "gate-1",
    name: "Code Quality Gate",
    description: "Ensures code quality standards are met before deployment",
    enabled: true,
    thresholds: {
      testCoverage: 85,
      codeQuality: 90,
      securityScore: 80,
      performanceScore: 85
    },
    conditions: [
      {
        id: "cond-1",
        type: "metric",
        metric: "test_coverage",
        operator: ">=",
        value: 85,
        description: "Test coverage must be at least 85%",
        enabled: true
      },
      {
        id: "cond-2",
        type: "metric",
        metric: "code_quality",
        operator: ">=",
        value: 90,
        description: "Code quality score must be at least 90%",
        enabled: true
      }
    ],
    actions: [
      {
        id: "action-1",
        type: "block",
        description: "Block deployment if conditions are not met",
        enabled: true
      },
      {
        id: "action-2",
        type: "notify",
        description: "Send notification to development team",
        enabled: true
      }
    ],
    bypassRoles: ["admin", "lead_developer"],
    notifications: {
      enabled: true,
      channels: ["email", "slack"],
      template: "default",
      recipients: ["dev-team@company.com"]
    }
  }
]

export default function QualityGatesConfiguration() {
  const [qualityGates, setQualityGates] = useState<QualityGateConfig[]>(mockQualityGates)
  const [selectedGate, setSelectedGate] = useState<QualityGateConfig | null>(qualityGates[0])
  const [isEditing, setIsEditing] = useState(false)
  const [showAdvanced, setShowAdvanced] = useState(false)

  const updateGate = (updatedGate: QualityGateConfig) => {
    setQualityGates(gates =>
      gates.map(gate => gate.id === updatedGate.id ? updatedGate : gate)
    )
    setSelectedGate(updatedGate)
  }

  const addNewGate = () => {
    const newGate: QualityGateConfig = {
      id: `gate-${Date.now()}`,
      name: "New Quality Gate",
      description: "Description for new quality gate",
      enabled: true,
      thresholds: {
        testCoverage: 80,
        codeQuality: 85,
        securityScore: 75,
        performanceScore: 80
      },
      conditions: [],
      actions: [],
      bypassRoles: [],
      notifications: {
        enabled: false,
        channels: [],
        template: "default",
        recipients: []
      }
    }
    setQualityGates([...qualityGates, newGate])
    setSelectedGate(newGate)
    setIsEditing(true)
  }

  const deleteGate = (gateId: string) => {
    setQualityGates(gates => gates.filter(gate => gate.id !== gateId))
    if (selectedGate?.id === gateId) {
      setSelectedGate(qualityGates.find(gate => gate.id !== gateId) || null)
    }
  }

  const addCondition = () => {
    if (!selectedGate) return

    const newCondition: QualityCondition = {
      id: `cond-${Date.now()}`,
      type: "metric",
      metric: "test_coverage",
      operator: ">=",
      value: 80,
      description: "New condition",
      enabled: true
    }

    const updatedGate = {
      ...selectedGate,
      conditions: [...selectedGate.conditions, newCondition]
    }
    updateGate(updatedGate)
  }

  const updateCondition = (conditionId: string, updates: Partial<QualityCondition>) => {
    if (!selectedGate) return

    const updatedGate = {
      ...selectedGate,
      conditions: selectedGate.conditions.map(condition =>
        condition.id === conditionId ? { ...condition, ...updates } : condition
      )
    }
    updateGate(updatedGate)
  }

  const deleteCondition = (conditionId: string) => {
    if (!selectedGate) return

    const updatedGate = {
      ...selectedGate,
      conditions: selectedGate.conditions.filter(condition => condition.id !== conditionId)
    }
    updateGate(updatedGate)
  }

  const addAction = () => {
    if (!selectedGate) return

    const newAction: QualityAction = {
      id: `action-${Date.now()}`,
      type: "warn",
      description: "New action",
      enabled: true
    }

    const updatedGate = {
      ...selectedGate,
      actions: [...selectedGate.actions, newAction]
    }
    updateGate(updatedGate)
  }

  const updateAction = (actionId: string, updates: Partial<QualityAction>) => {
    if (!selectedGate) return

    const updatedGate = {
      ...selectedGate,
      actions: selectedGate.actions.map(action =>
        action.id === actionId ? { ...action, ...updates } : action
      )
    }
    updateGate(updatedGate)
  }

  const deleteAction = (actionId: string) => {
    if (!selectedGate) return

    const updatedGate = {
      ...selectedGate,
      actions: selectedGate.actions.filter(action => action.id !== actionId)
    }
    updateGate(updatedGate)
  }

  if (!selectedGate) {
    return (
      <div className="space-y-6 p-6">
        <div className="text-center">
          <h1 className="text-3xl font-bold tracking-tight">Quality Gates Configuration</h1>
          <p className="text-muted-foreground mt-2">No quality gates found</p>
          <Button onClick={addNewGate} className="mt-4">
            <Plus className="h-4 w-4 mr-2" />
            Create First Quality Gate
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
          <h1 className="text-3xl font-bold tracking-tight">Quality Gates Configuration</h1>
          <p className="text-muted-foreground">
            Configure quality gates, thresholds, and enforcement policies
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" onClick={() => setShowAdvanced(!showAdvanced)}>
            {showAdvanced ? <EyeOff className="h-4 w-4 mr-2" /> : <Eye className="h-4 w-4 mr-2" />}
            {showAdvanced ? "Hide Advanced" : "Show Advanced"}
          </Button>
          <Button onClick={addNewGate}>
            <Plus className="h-4 w-4 mr-2" />
            Add Gate
          </Button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Sidebar - Gate List */}
        <div className="lg:col-span-3">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Quality Gates</CardTitle>
              <CardDescription>
                Select a gate to configure
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {qualityGates.map((gate) => (
                <div
                  key={gate.id}
                  className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                    selectedGate?.id === gate.id
                      ? "border-primary bg-primary/5"
                      : "border-border hover:bg-accent"
                  }`}
                  onClick={() => setSelectedGate(gate)}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-medium text-sm">{gate.name}</p>
                      <p className="text-xs text-muted-foreground truncate">
                        {gate.description}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={gate.enabled ? "default" : "secondary"} className="text-xs">
                        {gate.enabled ? "Enabled" : "Disabled"}
                      </Badge>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation()
                          deleteGate(gate.id)
                        }}
                        className="h-6 w-6 p-0"
                      >
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        {/* Main Configuration Area */}
        <div className="lg:col-span-9">
          <Tabs defaultValue="general" className="space-y-4">
            <TabsList>
              <TabsTrigger value="general">General</TabsTrigger>
              <TabsTrigger value="thresholds">Thresholds</TabsTrigger>
              <TabsTrigger value="conditions">Conditions</TabsTrigger>
              <TabsTrigger value="actions">Actions</TabsTrigger>
              {showAdvanced && <TabsTrigger value="advanced">Advanced</TabsTrigger>}
            </TabsList>

            <TabsContent value="general" className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>General Settings</CardTitle>
                  <CardDescription>
                    Basic configuration for the quality gate
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="space-y-2">
                      <Label htmlFor="gate-name">Gate Name</Label>
                      <Input
                        id="gate-name"
                        value={selectedGate.name}
                        onChange={(e) => updateGate({ ...selectedGate, name: e.target.value })}
                        placeholder="Enter gate name"
                      />
                    </div>
                    <div className="flex items-center space-x-2">
                      <Switch
                        id="gate-enabled"
                        checked={selectedGate.enabled}
                        onCheckedChange={(checked) => updateGate({ ...selectedGate, enabled: checked })}
                      />
                      <Label htmlFor="gate-enabled">Enable this quality gate</Label>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="gate-description">Description</Label>
                    <Textarea
                      id="gate-description"
                      value={selectedGate.description}
                      onChange={(e) => updateGate({ ...selectedGate, description: e.target.value })}
                      placeholder="Describe the purpose of this quality gate"
                      rows={3}
                    />
                  </div>

                  {!selectedGate.enabled && (
                    <Alert>
                      <Info className="h-4 w-4" />
                      <AlertTitle>Gate Disabled</AlertTitle>
                      <AlertDescription>
                        This quality gate is currently disabled and will not enforce any rules.
                      </AlertDescription>
                    </Alert>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="thresholds" className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Quality Thresholds</CardTitle>
                  <CardDescription>
                    Set minimum quality scores required to pass this gate
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-6">
                  {Object.entries(selectedGate.thresholds).map(([key, value]) => {
                    const labels = {
                      testCoverage: "Test Coverage",
                      codeQuality: "Code Quality",
                      securityScore: "Security Score",
                      performanceScore: "Performance Score"
                    }

                    return (
                      <div key={key} className="space-y-3">
                        <div className="flex items-center justify-between">
                          <Label>{labels[key as keyof typeof labels]}</Label>
                          <span className="text-sm font-medium">{value}%</span>
                        </div>
                        <Slider
                          value={[value]}
                          onValueChange={([newValue]) =>
                            updateGate({
                              ...selectedGate,
                              thresholds: { ...selectedGate.thresholds, [key]: newValue }
                            })
                          }
                          max={100}
                          min={0}
                          step={5}
                          className="w-full"
                        />
                        <div className="flex justify-between text-xs text-muted-foreground">
                          <span>0%</span>
                          <span>50%</span>
                          <span>100%</span>
                        </div>
                      </div>
                    )
                  })}

                  <Alert>
                    <CheckCircle className="h-4 w-4" />
                    <AlertTitle>Threshold Guidelines</AlertTitle>
                    <AlertDescription>
                      Industry best practices recommend test coverage ≥ 80%, code quality ≥ 85%,
                      security score ≥ 75%, and performance score ≥ 80%.
                    </AlertDescription>
                  </Alert>
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="conditions" className="space-y-4">
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle>Quality Conditions</CardTitle>
                      <CardDescription>
                        Define specific conditions that must be met
                      </CardDescription>
                    </div>
                    <Button onClick={addCondition} size="sm">
                      <Plus className="h-4 w-4 mr-2" />
                      Add Condition
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {selectedGate.conditions.length === 0 ? (
                    <div className="text-center py-8 text-muted-foreground">
                      <p>No conditions defined</p>
                      <Button onClick={addCondition} variant="outline" className="mt-2">
                        Add First Condition
                      </Button>
                    </div>
                  ) : (
                    selectedGate.conditions.map((condition) => (
                      <Card key={condition.id} className="p-4">
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex-1 grid gap-4 md:grid-cols-4">
                            <div className="space-y-2">
                              <Label>Metric</Label>
                              <Select
                                value={condition.metric}
                                onValueChange={(value) => updateCondition(condition.id, { metric: value })}
                              >
                                <SelectTrigger>
                                  <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                  <SelectItem value="test_coverage">Test Coverage</SelectItem>
                                  <SelectItem value="code_quality">Code Quality</SelectItem>
                                  <SelectItem value="security_score">Security Score</SelectItem>
                                  <SelectItem value="performance_score">Performance Score</SelectItem>
                                </SelectContent>
                              </Select>
                            </div>

                            <div className="space-y-2">
                              <Label>Operator</Label>
                              <Select
                                value={condition.operator}
                                onValueChange={(value) => updateCondition(condition.id, { operator: value as any })}
                              >
                                <SelectTrigger>
                                  <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                  <SelectItem value=">">Greater than</SelectItem>
                                  <SelectItem value=">=">Greater than or equal</SelectItem>
                                  <SelectItem value="<">Less than</SelectItem>
                                  <SelectItem value="<=">Less than or equal</SelectItem>
                                  <SelectItem value="==">Equal to</SelectItem>
                                  <SelectItem value="!=">Not equal to</SelectItem>
                                </SelectContent>
                              </Select>
                            </div>

                            <div className="space-y-2">
                              <Label>Value</Label>
                              <Input
                                type="number"
                                value={condition.value}
                                onChange={(e) => updateCondition(condition.id, { value: Number(e.target.value) })}
                                min={0}
                                max={100}
                              />
                            </div>

                            <div className="flex items-center space-x-2">
                              <Switch
                                checked={condition.enabled}
                                onCheckedChange={(checked) => updateCondition(condition.id, { enabled: checked })}
                              />
                              <Label>Enabled</Label>
                            </div>
                          </div>

                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => deleteCondition(condition.id)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>

                        <div className="mt-4">
                          <Label>Description</Label>
                          <Input
                            value={condition.description}
                            onChange={(e) => updateCondition(condition.id, { description: e.target.value })}
                            placeholder="Describe this condition"
                            className="mt-1"
                          />
                        </div>
                      </Card>
                    ))
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="actions" className="space-y-4">
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle>Actions</CardTitle>
                      <CardDescription>
                        Define what happens when conditions are not met
                      </CardDescription>
                    </div>
                    <Button onClick={addAction} size="sm">
                      <Plus className="h-4 w-4 mr-2" />
                      Add Action
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {selectedGate.actions.length === 0 ? (
                    <div className="text-center py-8 text-muted-foreground">
                      <p>No actions defined</p>
                      <Button onClick={addAction} variant="outline" className="mt-2">
                        Add First Action
                      </Button>
                    </div>
                  ) : (
                    selectedGate.actions.map((action) => (
                      <Card key={action.id} className="p-4">
                        <div className="flex items-start justify-between gap-4">
                          <div className="flex-1 grid gap-4 md:grid-cols-2">
                            <div className="space-y-2">
                              <Label>Action Type</Label>
                              <Select
                                value={action.type}
                                onValueChange={(value) => updateAction(action.id, { type: value as any })}
                              >
                                <SelectTrigger>
                                  <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                  <SelectItem value="block">Block Deployment</SelectItem>
                                  <SelectItem value="warn">Show Warning</SelectItem>
                                  <SelectItem value="notify">Send Notification</SelectItem>
                                  <SelectItem value="custom">Custom Action</SelectItem>
                                </SelectContent>
                              </Select>
                            </div>

                            <div className="flex items-center space-x-2">
                              <Switch
                                checked={action.enabled}
                                onCheckedChange={(checked) => updateAction(action.id, { enabled: checked })}
                              />
                              <Label>Enabled</Label>
                            </div>
                          </div>

                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => deleteAction(action.id)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>

                        <div className="mt-4">
                          <Label>Description</Label>
                          <Input
                            value={action.description}
                            onChange={(e) => updateAction(action.id, { description: e.target.value })}
                            placeholder="Describe this action"
                            className="mt-1"
                          />
                        </div>
                      </Card>
                    ))
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            {showAdvanced && (
              <TabsContent value="advanced" className="space-y-4">
                <div className="grid gap-4 md:grid-cols-2">
                  <Card>
                    <CardHeader>
                      <CardTitle>Bypass Permissions</CardTitle>
                      <CardDescription>
                        Roles that can bypass this quality gate
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="space-y-2">
                        <Label>Allowed Roles</Label>
                        <div className="flex flex-wrap gap-2">
                          {selectedGate.bypassRoles.map((role, index) => (
                            <Badge key={index} variant="outline">
                              {role}
                              <Button
                                variant="ghost"
                                size="sm"
                                className="ml-2 h-4 w-4 p-0"
                                onClick={() => {
                                  const newRoles = selectedGate.bypassRoles.filter((_, i) => i !== index)
                                  updateGate({ ...selectedGate, bypassRoles: newRoles })
                                }}
                              >
                                ×
                              </Button>
                            </Badge>
                          ))}
                        </div>
                        <div className="flex gap-2">
                          <Input placeholder="Enter role name" id="new-role" />
                          <Button
                            onClick={() => {
                              const input = document.getElementById("new-role") as HTMLInputElement
                              if (input.value.trim()) {
                                updateGate({
                                  ...selectedGate,
                                  bypassRoles: [...selectedGate.bypassRoles, input.value.trim()]
                                })
                                input.value = ""
                              }
                            }}
                          >
                            Add
                          </Button>
                        </div>
                      </div>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle>Notifications</CardTitle>
                      <CardDescription>
                        Configure notification settings
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="flex items-center space-x-2">
                        <Switch
                          checked={selectedGate.notifications.enabled}
                          onCheckedChange={(checked) =>
                            updateGate({
                              ...selectedGate,
                              notifications: { ...selectedGate.notifications, enabled: checked }
                            })
                          }
                        />
                        <Label>Enable Notifications</Label>
                      </div>

                      {selectedGate.notifications.enabled && (
                        <>
                          <div className="space-y-2">
                            <Label>Notification Channels</Label>
                            <div className="grid grid-cols-2 gap-2">
                              {["email", "slack", "webhook"].map((channel) => (
                                <div key={channel} className="flex items-center space-x-2">
                                  <Switch
                                    checked={selectedGate.notifications.channels.includes(channel)}
                                    onCheckedChange={(checked) => {
                                      const channels = checked
                                        ? [...selectedGate.notifications.channels, channel]
                                        : selectedGate.notifications.channels.filter(c => c !== channel)
                                      updateGate({
                                        ...selectedGate,
                                        notifications: { ...selectedGate.notifications, channels }
                                      })
                                    }}
                                  />
                                  <Label className="capitalize">{channel}</Label>
                                </div>
                              ))}
                            </div>
                          </div>

                          <div className="space-y-2">
                            <Label>Recipients</Label>
                            <Textarea
                              value={selectedGate.notifications.recipients.join(", ")}
                              onChange={(e) => {
                                const recipients = e.target.value.split(",").map(r => r.trim()).filter(Boolean)
                                updateGate({
                                  ...selectedGate,
                                  notifications: { ...selectedGate.notifications, recipients }
                                })
                              }}
                              placeholder="Enter email addresses, separated by commas"
                              rows={2}
                            />
                          </div>
                        </>
                      )}
                    </CardContent>
                  </Card>
                </div>
              </TabsContent>
            )}
          </Tabs>

          <Separator />

          {/* Save Actions */}
          <div className="flex items-center justify-end gap-3">
            <Button variant="outline" onClick={() => setIsEditing(false)}>
              Cancel
            </Button>
            <Button onClick={() => {
              // Save logic would go here
              setIsEditing(false)
            }}>
              <Save className="h-4 w-4 mr-2" />
              Save Configuration
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}