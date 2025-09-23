"use client"

import { useState } from 'react'
import {
  Play,
  Pause,
  Square,
  SkipForward,
  SkipBack,
  RotateCcw,
  Settings,
  Download,
  Upload,
  Save,
  Zap,
  Clock,
  Target,
  Filter
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Slider } from '@/components/ui/slider'
import { Switch } from '@/components/ui/switch'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

export interface FlowControlsProps {
  executionState: 'idle' | 'running' | 'paused' | 'completed' | 'failed'
  playbackSpeed: number
  currentStep: number
  totalSteps: number
  breakpoints: string[]
  autoSave: boolean
  debugMode: boolean

  // Control actions
  onPlay?: () => void
  onPause?: () => void
  onStop?: () => void
  onStepForward?: () => void
  onStepBack?: () => void
  onReset?: () => void
  onGoToStep?: (step: number) => void

  // Configuration
  onSpeedChange?: (speed: number) => void
  onBreakpointToggle?: (nodeId: string) => void
  onAutoSaveToggle?: (enabled: boolean) => void
  onDebugModeToggle?: (enabled: boolean) => void

  // File operations
  onSaveWorkflow?: () => void
  onLoadWorkflow?: (file: File) => void
  onExportExecution?: (format: 'json' | 'csv' | 'png') => void

  className?: string
}

export function FlowControls({
  executionState,
  playbackSpeed,
  currentStep,
  totalSteps,
  breakpoints,
  autoSave,
  debugMode,
  onPlay,
  onPause,
  onStop,
  onStepForward,
  onStepBack,
  onReset,
  onGoToStep,
  onSpeedChange,
  onBreakpointToggle,
  onAutoSaveToggle,
  onDebugModeToggle,
  onSaveWorkflow,
  onLoadWorkflow,
  onExportExecution,
  className
}: FlowControlsProps) {
  const [showSettings, setShowSettings] = useState(false)
  const [goToStepValue, setGoToStepValue] = useState('')
  const [exportFormat, setExportFormat] = useState<'json' | 'csv' | 'png'>('json')

  const handleFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (file && onLoadWorkflow) {
      onLoadWorkflow(file)
    }
    // Reset the input
    event.target.value = ''
  }

  const handleGoToStep = () => {
    const step = parseInt(goToStepValue)
    if (!isNaN(step) && step >= 0 && step < totalSteps && onGoToStep) {
      onGoToStep(step)
      setGoToStepValue('')
    }
  }

  const canPlay = executionState === 'idle' || executionState === 'paused'
  const canPause = executionState === 'running'
  const canStop = executionState === 'running' || executionState === 'paused'
  const canStep = executionState === 'idle' || executionState === 'paused'

  const speedOptions = [
    { value: 0.25, label: '0.25x' },
    { value: 0.5, label: '0.5x' },
    { value: 1, label: '1x' },
    { value: 2, label: '2x' },
    { value: 4, label: '4x' },
    { value: 8, label: '8x' }
  ]

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <Target className="h-5 w-5" />
            <span>Flow Controls</span>
            <Badge variant="outline" className="capitalize">
              {executionState}
            </Badge>
          </CardTitle>

          <Button
            size="sm"
            variant="outline"
            onClick={() => setShowSettings(!showSettings)}
          >
            <Settings className="h-4 w-4" />
          </Button>
        </div>

        {/* Progress indicator */}
        <div className="flex items-center space-x-3">
          <span className="text-sm text-gray-600">Progress:</span>
          <div className="flex-1">
            <div className="w-full bg-gray-200 rounded-full h-2">
              <div
                className="bg-blue-500 h-2 rounded-full transition-all duration-300"
                style={{ width: `${totalSteps > 0 ? (currentStep / totalSteps) * 100 : 0}%` }}
              />
            </div>
          </div>
          <span className="text-sm font-mono">
            {currentStep} / {totalSteps}
          </span>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Primary Controls */}
        <div className="flex items-center justify-center space-x-2">
          <Button
            size="sm"
            variant="outline"
            onClick={onReset}
            disabled={executionState === 'running'}
          >
            <RotateCcw className="h-4 w-4" />
          </Button>

          <Button
            size="sm"
            variant="outline"
            onClick={onStepBack}
            disabled={!canStep || currentStep === 0}
          >
            <SkipBack className="h-4 w-4" />
          </Button>

          <Button
            size="sm"
            onClick={canPlay ? onPlay : onPause}
            disabled={!canPlay && !canPause}
            className="px-6"
          >
            {canPlay ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
            <span className="ml-2">
              {canPlay ? 'Play' : 'Pause'}
            </span>
          </Button>

          <Button
            size="sm"
            variant="outline"
            onClick={onStepForward}
            disabled={!canStep || currentStep >= totalSteps - 1}
          >
            <SkipForward className="h-4 w-4" />
          </Button>

          <Button
            size="sm"
            variant="outline"
            onClick={onStop}
            disabled={!canStop}
          >
            <Square className="h-4 w-4" />
          </Button>
        </div>

        {/* Quick Actions */}
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-2">
            <Label className="text-sm">Playback Speed</Label>
            <Select
              value={playbackSpeed.toString()}
              onValueChange={(value) => onSpeedChange?.(parseFloat(value))}
            >
              <SelectTrigger className="h-8">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {speedOptions.map((option) => (
                  <SelectItem key={option.value} value={option.value.toString()}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label className="text-sm">Go to Step</Label>
            <div className="flex space-x-1">
              <Input
                type="number"
                placeholder="Step #"
                value={goToStepValue}
                onChange={(e) => setGoToStepValue(e.target.value)}
                className="h-8"
                min={0}
                max={totalSteps - 1}
              />
              <Button size="sm" onClick={handleGoToStep} className="px-2">
                Go
              </Button>
            </div>
          </div>
        </div>

        {/* Settings Panel */}
        {showSettings && (
          <div className="border-t pt-4 space-y-4">
            <h4 className="font-medium flex items-center space-x-2">
              <Settings className="h-4 w-4" />
              <span>Settings</span>
            </h4>

            <div className="grid grid-cols-2 gap-4">
              <div className="flex items-center justify-between">
                <Label className="text-sm">Auto Save</Label>
                <Switch
                  checked={autoSave}
                  onCheckedChange={onAutoSaveToggle}
                />
              </div>

              <div className="flex items-center justify-between">
                <Label className="text-sm">Debug Mode</Label>
                <Switch
                  checked={debugMode}
                  onCheckedChange={onDebugModeToggle}
                />
              </div>
            </div>

            {/* Breakpoints */}
            <div>
              <Label className="text-sm">Breakpoints ({breakpoints.length})</Label>
              <div className="mt-2 max-h-20 overflow-y-auto">
                {breakpoints.length > 0 ? (
                  <div className="flex flex-wrap gap-1">
                    {breakpoints.map((nodeId) => (
                      <Badge
                        key={nodeId}
                        variant="secondary"
                        className="text-xs cursor-pointer hover:bg-red-100"
                        onClick={() => onBreakpointToggle?.(nodeId)}
                      >
                        {nodeId}
                        <span className="ml-1">×</span>
                      </Badge>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-gray-500 italic">
                    Click on nodes in the graph to set breakpoints
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        {/* File Operations */}
        <div className="border-t pt-4">
          <h4 className="font-medium mb-3 flex items-center space-x-2">
            <Save className="h-4 w-4" />
            <span>File Operations</span>
          </h4>

          <div className="grid grid-cols-2 gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={onSaveWorkflow}
              className="justify-start"
            >
              <Save className="h-3 w-3 mr-2" />
              Save Workflow
            </Button>

            <div>
              <input
                type="file"
                accept=".json"
                onChange={handleFileUpload}
                className="hidden"
                id="workflow-upload"
              />
              <Button
                size="sm"
                variant="outline"
                onClick={() => document.getElementById('workflow-upload')?.click()}
                className="w-full justify-start"
              >
                <Upload className="h-3 w-3 mr-2" />
                Load Workflow
              </Button>
            </div>

            <div className="col-span-2">
              <div className="flex space-x-2">
                <Select value={exportFormat} onValueChange={(value) => setExportFormat(value as 'json' | 'csv' | 'png')}>
                  <SelectTrigger className="h-8 flex-1">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="json">JSON</SelectItem>
                    <SelectItem value="csv">CSV</SelectItem>
                    <SelectItem value="png">PNG</SelectItem>
                  </SelectContent>
                </Select>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => onExportExecution?.(exportFormat)}
                  className="px-3"
                >
                  <Download className="h-3 w-3 mr-1" />
                  Export
                </Button>
              </div>
            </div>
          </div>
        </div>

        {/* Status Information */}
        <div className="border-t pt-4">
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div className="flex items-center space-x-2">
              <Clock className="h-4 w-4 text-gray-500" />
              <span className="text-gray-600">State:</span>
              <Badge
                variant="outline"
                className={cn(
                  "capitalize",
                  executionState === 'running' && "bg-blue-50 text-blue-700 border-blue-200",
                  executionState === 'completed' && "bg-green-50 text-green-700 border-green-200",
                  executionState === 'failed' && "bg-red-50 text-red-700 border-red-200",
                  executionState === 'paused' && "bg-yellow-50 text-yellow-700 border-yellow-200"
                )}
              >
                {executionState}
              </Badge>
            </div>

            <div className="flex items-center space-x-2">
              <Zap className="h-4 w-4 text-gray-500" />
              <span className="text-gray-600">Speed:</span>
              <span className="font-mono">{playbackSpeed}x</span>
            </div>

            {debugMode && (
              <div className="col-span-2 flex items-center space-x-2">
                <Filter className="h-4 w-4 text-blue-500" />
                <span className="text-blue-600 text-xs">Debug mode enabled</span>
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  )
}