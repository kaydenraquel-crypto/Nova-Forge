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
import {
  Settings,
  Save,
  Play,
  Copy,
  Download,
  Upload,
  Trash2,
  Plus,
  Brain,
  Wand2,
  Target,
  Clock,
  AlertTriangle,
  CheckCircle,
  Zap
} from 'lucide-react'
import type {
  TestConfiguration,
  TestParameter,
  TestEnvironment,
  TestType,
  TestSeverity,
  TestSchedule,
  TestNotification
} from '@/types/quality'

interface TestSuiteConfigProps {
  configuration?: TestConfiguration
  environments: TestEnvironment[]
  onSave: (config: TestConfiguration) => void
  onValidate: (config: TestConfiguration) => Promise<string[]>
  onGenerateAI: (requirements: string) => Promise<Partial<TestConfiguration>>
  loading?: boolean
}

export default function TestSuiteConfig({
  configuration,
  environments,
  onSave,
  onValidate,
  onGenerateAI,
  loading = false
}: TestSuiteConfigProps) {
  const [config, setConfig] = useState<Partial<TestConfiguration>>(
    configuration || {
      name: '',
      description: '',
      type: 'unit',
      environment: '',
      parameters: [],
      timeout: 30000,
      retries: 3,
      parallel: true,
      tags: [],
      notifications: []
    }
  )

  const [validationErrors, setValidationErrors] = useState<string[]>([])
  const [isValidating, setIsValidating] = useState(false)
  const [aiRequirements, setAiRequirements] = useState('')
  const [showAIGenerator, setShowAIGenerator] = useState(false)
  const [activeTab, setActiveTab] = useState('basic')

  useEffect(() => {
    if (configuration) {
      setConfig(configuration)
    }
  }, [configuration])

  const handleSave = async () => {
    setIsValidating(true)
    try {
      const errors = await onValidate(config as TestConfiguration)
      setValidationErrors(errors)

      if (errors.length === 0) {
        await onSave(config as TestConfiguration)
      }
    } catch (error) {
      console.error('Validation failed:', error)
      setValidationErrors(['Validation failed. Please check your configuration.'])
    } finally {
      setIsValidating(false)
    }
  }

  const handleAIGenerate = async () => {
    if (!aiRequirements.trim()) return

    try {
      const aiConfig = await onGenerateAI(aiRequirements)
      setConfig(prev => ({
        ...prev,
        ...aiConfig,
        // Preserve existing values if AI doesn't provide them
        name: aiConfig.name || prev.name,
        description: aiConfig.description || prev.description
      }))
      setShowAIGenerator(false)
      setAiRequirements('')
    } catch (error) {
      console.error('AI generation failed:', error)
    }
  }

  const addParameter = () => {
    setConfig(prev => ({
      ...prev,
      parameters: [
        ...(prev.parameters || []),
        {
          name: '',
          type: 'string',
          value: '',
          required: false,
          description: ''
        }
      ]
    }))
  }

  const updateParameter = (index: number, field: keyof TestParameter, value: any) => {
    setConfig(prev => ({
      ...prev,
      parameters: prev.parameters?.map((param, i) =>
        i === index ? { ...param, [field]: value } : param
      )
    }))
  }

  const removeParameter = (index: number) => {
    setConfig(prev => ({
      ...prev,
      parameters: prev.parameters?.filter((_, i) => i !== index)
    }))
  }

  const addNotification = () => {
    setConfig(prev => ({
      ...prev,
      notifications: [
        ...(prev.notifications || []),
        {
          type: 'email',
          target: '',
          events: ['failure'],
          enabled: true
        }
      ]
    }))
  }

  const updateNotification = (index: number, field: keyof TestNotification, value: any) => {
    setConfig(prev => ({
      ...prev,
      notifications: prev.notifications?.map((notif, i) =>
        i === index ? { ...notif, [field]: value } : notif
      )
    }))
  }

  const removeNotification = (index: number) => {
    setConfig(prev => ({
      ...prev,
      notifications: prev.notifications?.filter((_, i) => i !== index)
    }))
  }

  const addTag = (tag: string) => {
    if (tag && !config.tags?.includes(tag)) {
      setConfig(prev => ({
        ...prev,
        tags: [...(prev.tags || []), tag]
      }))
    }
  }

  const removeTag = (tag: string) => {
    setConfig(prev => ({
      ...prev,
      tags: prev.tags?.filter(t => t !== tag)
    }))
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-start">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Settings className="h-8 w-8" />
            Test Suite Configuration
          </h1>
          <p className="text-muted-foreground">Configure and manage test suite settings with AI assistance</p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            onClick={() => setShowAIGenerator(!showAIGenerator)}
          >
            <Brain className="h-4 w-4 mr-2" />
            AI Generator
          </Button>
          <Button onClick={handleSave} disabled={isValidating || loading}>
            <Save className="h-4 w-4 mr-2" />
            {isValidating ? 'Validating...' : 'Save Configuration'}
          </Button>
        </div>
      </div>

      {/* AI Generator Panel */}
      {showAIGenerator && (
        <Card className="border-blue-200 bg-blue-50/50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Wand2 className="h-5 w-5 text-blue-600" />
              AI Test Configuration Generator
            </CardTitle>
            <CardDescription>
              Describe your testing requirements and let AI generate the configuration
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Textarea
              placeholder="Describe your testing needs (e.g., 'Create a performance test suite for API endpoints with load testing, retry logic, and email notifications on failures')"
              value={aiRequirements}
              onChange={(e) => setAiRequirements(e.target.value)}
              rows={3}
            />
            <div className="flex gap-2">
              <Button onClick={handleAIGenerate} disabled={!aiRequirements.trim()}>
                <Zap className="h-4 w-4 mr-2" />
                Generate Configuration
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
              <p className="font-medium">Configuration Validation Errors:</p>
              <ul className="list-disc list-inside space-y-1">
                {validationErrors.map((error, index) => (
                  <li key={index} className="text-sm">{error}</li>
                ))}
              </ul>
            </div>
          </AlertDescription>
        </Alert>
      )}

      {/* Configuration Form */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="basic">Basic</TabsTrigger>
          <TabsTrigger value="parameters">Parameters</TabsTrigger>
          <TabsTrigger value="execution">Execution</TabsTrigger>
          <TabsTrigger value="notifications">Notifications</TabsTrigger>
          <TabsTrigger value="advanced">Advanced</TabsTrigger>
        </TabsList>

        <TabsContent value="basic" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Basic Configuration</CardTitle>
              <CardDescription>Essential test suite settings</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="name">Test Suite Name</Label>
                  <Input
                    id="name"
                    value={config.name || ''}
                    onChange={(e) => setConfig(prev => ({ ...prev, name: e.target.value }))}
                    placeholder="Enter test suite name"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="type">Test Type</Label>
                  <Select
                    value={config.type}
                    onValueChange={(value: TestType) => setConfig(prev => ({ ...prev, type: value }))}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Select test type" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="unit">Unit Tests</SelectItem>
                      <SelectItem value="integration">Integration Tests</SelectItem>
                      <SelectItem value="e2e">End-to-End Tests</SelectItem>
                      <SelectItem value="performance">Performance Tests</SelectItem>
                      <SelectItem value="security">Security Tests</SelectItem>
                      <SelectItem value="api">API Tests</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="description">Description</Label>
                <Textarea
                  id="description"
                  value={config.description || ''}
                  onChange={(e) => setConfig(prev => ({ ...prev, description: e.target.value }))}
                  placeholder="Describe the purpose of this test suite"
                  rows={3}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="environment">Environment</Label>
                <Select
                  value={config.environment}
                  onValueChange={(value) => setConfig(prev => ({ ...prev, environment: value }))}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Select environment" />
                  </SelectTrigger>
                  <SelectContent>
                    {environments.map((env) => (
                      <SelectItem key={env.id} value={env.id}>
                        <div className="flex items-center gap-2">
                          <div className={`w-2 h-2 rounded-full ${
                            env.status === 'available' ? 'bg-green-500' :
                            env.status === 'busy' ? 'bg-yellow-500' :
                            env.status === 'maintenance' ? 'bg-blue-500' :
                            'bg-red-500'
                          }`} />
                          {env.name}
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>Tags</Label>
                <div className="flex flex-wrap gap-2 mb-2">
                  {config.tags?.map((tag) => (
                    <Badge key={tag} variant="secondary" className="cursor-pointer">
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
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="parameters" className="space-y-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Test Parameters</CardTitle>
                <CardDescription>Configure dynamic parameters for test execution</CardDescription>
              </div>
              <Button onClick={addParameter} size="sm">
                <Plus className="h-4 w-4 mr-2" />
                Add Parameter
              </Button>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[400px]">
                <div className="space-y-4">
                  {config.parameters?.map((parameter, index) => (
                    <div key={index} className="p-4 border rounded-lg space-y-3">
                      <div className="flex justify-between items-start">
                        <h4 className="font-medium">Parameter {index + 1}</h4>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => removeParameter(index)}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div>
                          <Label>Name</Label>
                          <Input
                            value={parameter.name}
                            onChange={(e) => updateParameter(index, 'name', e.target.value)}
                            placeholder="Parameter name"
                          />
                        </div>

                        <div>
                          <Label>Type</Label>
                          <Select
                            value={parameter.type}
                            onValueChange={(value) => updateParameter(index, 'type', value)}
                          >
                            <SelectTrigger>
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="string">String</SelectItem>
                              <SelectItem value="number">Number</SelectItem>
                              <SelectItem value="boolean">Boolean</SelectItem>
                              <SelectItem value="array">Array</SelectItem>
                              <SelectItem value="object">Object</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                      </div>

                      <div>
                        <Label>Default Value</Label>
                        <Input
                          value={parameter.value?.toString() || ''}
                          onChange={(e) => updateParameter(index, 'value', e.target.value)}
                          placeholder="Default value"
                        />
                      </div>

                      <div>
                        <Label>Description</Label>
                        <Textarea
                          value={parameter.description || ''}
                          onChange={(e) => updateParameter(index, 'description', e.target.value)}
                          placeholder="Parameter description"
                          rows={2}
                        />
                      </div>

                      <div className="flex items-center space-x-2">
                        <Switch
                          checked={parameter.required}
                          onCheckedChange={(checked) => updateParameter(index, 'required', checked)}
                        />
                        <Label>Required parameter</Label>
                      </div>
                    </div>
                  ))}

                  {(!config.parameters || config.parameters.length === 0) && (
                    <div className="text-center py-8 text-muted-foreground">
                      No parameters defined. Click "Add Parameter" to get started.
                    </div>
                  )}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="execution" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Execution Settings</CardTitle>
              <CardDescription>Configure how tests are executed</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="timeout">Timeout (milliseconds)</Label>
                  <Input
                    id="timeout"
                    type="number"
                    value={config.timeout || 30000}
                    onChange={(e) => setConfig(prev => ({ ...prev, timeout: parseInt(e.target.value) }))}
                    min={1000}
                    step={1000}
                  />
                  <p className="text-xs text-muted-foreground">
                    Maximum time to wait for test completion
                  </p>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="retries">Retry Attempts</Label>
                  <Input
                    id="retries"
                    type="number"
                    value={config.retries || 3}
                    onChange={(e) => setConfig(prev => ({ ...prev, retries: parseInt(e.target.value) }))}
                    min={0}
                    max={10}
                  />
                  <p className="text-xs text-muted-foreground">
                    Number of retry attempts on failure
                  </p>
                </div>
              </div>

              <div className="flex items-center space-x-2">
                <Switch
                  checked={config.parallel}
                  onCheckedChange={(checked) => setConfig(prev => ({ ...prev, parallel: checked }))}
                />
                <Label>Enable parallel execution</Label>
                <p className="text-xs text-muted-foreground ml-2">
                  Run tests concurrently when possible
                </p>
              </div>

              <Separator />

              <div className="space-y-4">
                <h4 className="font-medium">Schedule Settings</h4>
                <div className="flex items-center space-x-2">
                  <Switch
                    checked={config.schedule?.enabled || false}
                    onCheckedChange={(checked) => setConfig(prev => ({
                      ...prev,
                      schedule: {
                        ...prev.schedule,
                        enabled: checked,
                        cron: prev.schedule?.cron || '0 0 * * *',
                        timezone: prev.schedule?.timezone || 'UTC'
                      }
                    }))}
                  />
                  <Label>Enable scheduled execution</Label>
                </div>

                {config.schedule?.enabled && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 ml-6">
                    <div className="space-y-2">
                      <Label>Cron Expression</Label>
                      <Input
                        value={config.schedule.cron}
                        onChange={(e) => setConfig(prev => ({
                          ...prev,
                          schedule: { ...prev.schedule!, cron: e.target.value }
                        }))}
                        placeholder="0 0 * * *"
                      />
                      <p className="text-xs text-muted-foreground">
                        Daily at midnight: 0 0 * * *
                      </p>
                    </div>

                    <div className="space-y-2">
                      <Label>Timezone</Label>
                      <Select
                        value={config.schedule.timezone}
                        onValueChange={(value) => setConfig(prev => ({
                          ...prev,
                          schedule: { ...prev.schedule!, timezone: value }
                        }))}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="UTC">UTC</SelectItem>
                          <SelectItem value="America/New_York">Eastern Time</SelectItem>
                          <SelectItem value="America/Chicago">Central Time</SelectItem>
                          <SelectItem value="America/Denver">Mountain Time</SelectItem>
                          <SelectItem value="America/Los_Angeles">Pacific Time</SelectItem>
                          <SelectItem value="Europe/London">London</SelectItem>
                          <SelectItem value="Europe/Paris">Paris</SelectItem>
                          <SelectItem value="Asia/Tokyo">Tokyo</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="notifications" className="space-y-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Notifications</CardTitle>
                <CardDescription>Configure alerts and notifications for test events</CardDescription>
              </div>
              <Button onClick={addNotification} size="sm">
                <Plus className="h-4 w-4 mr-2" />
                Add Notification
              </Button>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[400px]">
                <div className="space-y-4">
                  {config.notifications?.map((notification, index) => (
                    <div key={index} className="p-4 border rounded-lg space-y-3">
                      <div className="flex justify-between items-center">
                        <h4 className="font-medium">Notification {index + 1}</h4>
                        <div className="flex items-center gap-2">
                          <Switch
                            checked={notification.enabled}
                            onCheckedChange={(checked) => updateNotification(index, 'enabled', checked)}
                          />
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => removeNotification(index)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div>
                          <Label>Type</Label>
                          <Select
                            value={notification.type}
                            onValueChange={(value) => updateNotification(index, 'type', value)}
                          >
                            <SelectTrigger>
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="email">Email</SelectItem>
                              <SelectItem value="slack">Slack</SelectItem>
                              <SelectItem value="webhook">Webhook</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>

                        <div>
                          <Label>Target</Label>
                          <Input
                            value={notification.target}
                            onChange={(e) => updateNotification(index, 'target', e.target.value)}
                            placeholder={
                              notification.type === 'email' ? 'email@example.com' :
                              notification.type === 'slack' ? '#channel' :
                              'https://webhook.url'
                            }
                          />
                        </div>
                      </div>

                      <div>
                        <Label>Events to notify</Label>
                        <div className="flex flex-wrap gap-2 mt-2">
                          {['start', 'complete', 'failure', 'success'].map((event) => (
                            <label key={event} className="flex items-center space-x-2 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={notification.events.includes(event as any)}
                                onChange={(e) => {
                                  const events = e.target.checked
                                    ? [...notification.events, event]
                                    : notification.events.filter(e => e !== event)
                                  updateNotification(index, 'events', events)
                                }}
                                className="rounded"
                              />
                              <span className="text-sm capitalize">{event}</span>
                            </label>
                          ))}
                        </div>
                      </div>
                    </div>
                  ))}

                  {(!config.notifications || config.notifications.length === 0) && (
                    <div className="text-center py-8 text-muted-foreground">
                      No notifications configured. Click "Add Notification" to get started.
                    </div>
                  )}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="advanced" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Advanced Settings</CardTitle>
              <CardDescription>Advanced configuration options and AI recommendations</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="space-y-4">
                <h4 className="font-medium">AI-Powered Optimizations</h4>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Target className="h-4 w-4 text-blue-500" />
                      <span className="font-medium">Auto-optimization</span>
                    </div>
                    <p className="text-sm text-muted-foreground mb-3">
                      Let AI optimize test parameters based on historical performance
                    </p>
                    <Switch defaultChecked />
                  </div>

                  <div className="p-4 border rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <Brain className="h-4 w-4 text-purple-500" />
                      <span className="font-medium">Smart Scheduling</span>
                    </div>
                    <p className="text-sm text-muted-foreground mb-3">
                      AI-recommended optimal execution times
                    </p>
                    <Switch defaultChecked />
                  </div>
                </div>

                <div className="p-4 border rounded-lg bg-green-50/50">
                  <div className="flex items-center gap-2 mb-2">
                    <CheckCircle className="h-4 w-4 text-green-500" />
                    <span className="font-medium">Configuration Health Score</span>
                  </div>
                  <p className="text-sm text-muted-foreground mb-2">
                    AI analysis of your configuration quality
                  </p>
                  <div className="flex items-center gap-2">
                    <div className="flex-1 bg-green-200 rounded-full h-2">
                      <div className="bg-green-500 h-2 rounded-full" style={{ width: '85%' }} />
                    </div>
                    <span className="text-sm font-medium">85%</span>
                  </div>
                  <p className="text-xs text-green-600 mt-1">Good configuration with room for optimization</p>
                </div>
              </div>

              <Separator />

              <div className="space-y-4">
                <h4 className="font-medium">Export & Import</h4>
                <div className="flex gap-2">
                  <Button variant="outline">
                    <Download className="h-4 w-4 mr-2" />
                    Export Configuration
                  </Button>
                  <Button variant="outline">
                    <Upload className="h-4 w-4 mr-2" />
                    Import Configuration
                  </Button>
                  <Button variant="outline">
                    <Copy className="h-4 w-4 mr-2" />
                    Clone Configuration
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}