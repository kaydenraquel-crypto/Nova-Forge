"use client"

import { useState, useMemo } from 'react'
import { ChevronDown, ChevronRight, Copy, Search, Filter, RefreshCw } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'

export interface StateValue {
  key: string
  value: any
  type: 'string' | 'number' | 'boolean' | 'object' | 'array' | 'null' | 'undefined'
  isModified?: boolean
  timestamp?: string
}

export interface GraphState {
  id: string
  nodeId: string
  timestamp: string
  values: StateValue[]
  metadata?: {
    stepNumber?: number
    executionTime?: number
    agentId?: string
    checkpoint?: string
  }
}

interface StateVisualizationProps {
  currentState: GraphState
  previousState?: GraphState
  onStateUpdate?: (key: string, value: any) => void
  onRefresh?: () => void
  className?: string
  readOnly?: boolean
}

function StateValueRenderer({
  stateValue,
  previousValue,
  onUpdate,
  readOnly = false,
  depth = 0
}: {
  stateValue: StateValue
  previousValue?: StateValue
  onUpdate?: (key: string, value: any) => void
  readOnly?: boolean
  depth?: number
}) {
  const [isExpanded, setIsExpanded] = useState(depth < 2)
  const [isEditing, setIsEditing] = useState(false)
  const [editValue, setEditValue] = useState(JSON.stringify(stateValue.value, null, 2))

  const hasChanged = previousValue && JSON.stringify(previousValue.value) !== JSON.stringify(stateValue.value)

  const handleSave = () => {
    try {
      const newValue = JSON.parse(editValue)
      onUpdate?.(stateValue.key, newValue)
      setIsEditing(false)
    } catch (error) {
      // Invalid JSON, revert
      setEditValue(JSON.stringify(stateValue.value, null, 2))
    }
  }

  const handleCancel = () => {
    setEditValue(JSON.stringify(stateValue.value, null, 2))
    setIsEditing(false)
  }

  const copyToClipboard = () => {
    navigator.clipboard.writeText(JSON.stringify(stateValue.value, null, 2))
  }

  const renderValue = (value: any, key?: string): React.ReactNode => {
    if (value === null) return <span className="text-gray-500 italic">null</span>
    if (value === undefined) return <span className="text-gray-500 italic">undefined</span>

    if (typeof value === 'string') {
      return <span className="text-green-600">&quot;{value}&quot;</span>
    }

    if (typeof value === 'number') {
      return <span className="text-blue-600">{value}</span>
    }

    if (typeof value === 'boolean') {
      return <span className="text-purple-600">{value.toString()}</span>
    }

    if (Array.isArray(value)) {
      if (!isExpanded) {
        return (
          <span className="text-gray-600">
            Array({value.length}) [...]
          </span>
        )
      }

      return (
        <div className="ml-4">
          <span className="text-gray-600">[</span>
          {value.map((item, index) => (
            <div key={index} className="ml-4">
              <span className="text-gray-500">{index}:</span> {renderValue(item)}
              {index < value.length - 1 && <span className="text-gray-600">,</span>}
            </div>
          ))}
          <span className="text-gray-600">]</span>
        </div>
      )
    }

    if (typeof value === 'object' && value !== null) {
      const keys = Object.keys(value)
      if (!isExpanded) {
        return (
          <span className="text-gray-600">
            Object({keys.length}) {"{...}"}
          </span>
        )
      }

      return (
        <div className="ml-4">
          <span className="text-gray-600">{"{"}</span>
          {keys.map((objKey, index) => (
            <div key={objKey} className="ml-4">
              <span className="text-orange-600">&quot;{objKey}&quot;</span>
              <span className="text-gray-600">: </span>
              {renderValue(value[objKey], objKey)}
              {index < keys.length - 1 && <span className="text-gray-600">,</span>}
            </div>
          ))}
          <span className="text-gray-600">{"}"}</span>
        </div>
      )
    }

    return <span>{String(value)}</span>
  }

  const isExpandable = stateValue.type === 'object' || stateValue.type === 'array'

  return (
    <div className={cn(
      "py-2 px-3 rounded-lg border",
      hasChanged ? "bg-yellow-50 border-yellow-200" : "bg-white border-gray-200"
    )}>
      <div className="flex items-center justify-between group">
        <div className="flex items-center space-x-2 flex-1">
          {isExpandable && (
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="p-1 hover:bg-gray-100 rounded"
            >
              {isExpanded ? (
                <ChevronDown className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </button>
          )}

          <span className="font-medium text-gray-900">{stateValue.key}:</span>

          {hasChanged && (
            <span className="text-xs bg-yellow-200 text-yellow-800 px-1 rounded">
              modified
            </span>
          )}
        </div>

        <div className="flex items-center space-x-1 opacity-0 group-hover:opacity-100 transition-opacity">
          <Button
            size="sm"
            variant="ghost"
            onClick={copyToClipboard}
            className="h-6 w-6 p-0"
          >
            <Copy className="h-3 w-3" />
          </Button>

          {!readOnly && (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setIsEditing(true)}
              className="h-6 w-6 p-0"
            >
              <Search className="h-3 w-3" />
            </Button>
          )}
        </div>
      </div>

      <div className="mt-2">
        {isEditing ? (
          <div className="space-y-2">
            <textarea
              value={editValue}
              onChange={(e) => setEditValue(e.target.value)}
              className="w-full h-32 text-sm font-mono border rounded px-2 py-1"
              placeholder="Enter valid JSON..."
            />
            <div className="flex space-x-2">
              <Button size="sm" onClick={handleSave}>Save</Button>
              <Button size="sm" variant="outline" onClick={handleCancel}>Cancel</Button>
            </div>
          </div>
        ) : (
          <div className="font-mono text-sm">
            {renderValue(stateValue.value)}
          </div>
        )}
      </div>

      {stateValue.timestamp && (
        <div className="text-xs text-gray-500 mt-2">
          Updated: {new Date(stateValue.timestamp).toLocaleString()}
        </div>
      )}
    </div>
  )
}

export function StateVisualization({
  currentState,
  previousState,
  onStateUpdate,
  onRefresh,
  className,
  readOnly = false
}: StateVisualizationProps) {
  const [searchTerm, setSearchTerm] = useState('')
  const [filterType, setFilterType] = useState<string>('all')
  const [showModifiedOnly, setShowModifiedOnly] = useState(false)

  const filteredValues = useMemo(() => {
    let filtered = currentState.values

    // Apply search filter
    if (searchTerm) {
      filtered = filtered.filter(value =>
        value.key.toLowerCase().includes(searchTerm.toLowerCase()) ||
        String(value.value).toLowerCase().includes(searchTerm.toLowerCase())
      )
    }

    // Apply type filter
    if (filterType !== 'all') {
      filtered = filtered.filter(value => value.type === filterType)
    }

    // Apply modified filter
    if (showModifiedOnly && previousState) {
      filtered = filtered.filter(value => {
        const prevValue = previousState.values.find(pv => pv.key === value.key)
        return prevValue && JSON.stringify(prevValue.value) !== JSON.stringify(value.value)
      })
    }

    return filtered.sort((a, b) => a.key.localeCompare(b.key))
  }, [currentState.values, previousState, searchTerm, filterType, showModifiedOnly])

  const typeOptions = useMemo(() => {
    const types = [...new Set(currentState.values.map(v => v.type))]
    return [{ value: 'all', label: 'All Types' }, ...types.map(type => ({ value: type, label: type }))]
  }, [currentState.values])

  const modifiedCount = useMemo(() => {
    if (!previousState) return 0
    return currentState.values.filter(value => {
      const prevValue = previousState.values.find(pv => pv.key === value.key)
      return prevValue && JSON.stringify(prevValue.value) !== JSON.stringify(value.value)
    }).length
  }, [currentState.values, previousState])

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="flex items-center space-x-2">
              <span>Graph State</span>
              {currentState.metadata?.stepNumber && (
                <span className="text-sm bg-blue-100 text-blue-800 px-2 py-1 rounded">
                  Step {currentState.metadata.stepNumber}
                </span>
              )}
            </CardTitle>

            <div className="flex items-center space-x-4 text-sm text-gray-600 mt-1">
              <span>Node: {currentState.nodeId}</span>
              <span>Values: {currentState.values.length}</span>
              {modifiedCount > 0 && (
                <span className="text-yellow-600">Modified: {modifiedCount}</span>
              )}
              {currentState.metadata?.executionTime && (
                <span>Execution: {currentState.metadata.executionTime}ms</span>
              )}
            </div>
          </div>

          <div className="flex items-center space-x-2">
            {onRefresh && (
              <Button size="sm" variant="outline" onClick={onRefresh}>
                <RefreshCw className="h-4 w-4" />
              </Button>
            )}
          </div>
        </div>

        {/* Search and Filter Controls */}
        <div className="flex items-center space-x-4 pt-4">
          <div className="flex-1">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
              <Input
                placeholder="Search keys and values..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-10"
              />
            </div>
          </div>

          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-md text-sm"
          >
            {typeOptions.map(option => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          {previousState && (
            <label className="flex items-center space-x-2 text-sm">
              <input
                type="checkbox"
                checked={showModifiedOnly}
                onChange={(e) => setShowModifiedOnly(e.target.checked)}
                className="rounded"
              />
              <span>Modified only</span>
            </label>
          )}
        </div>
      </CardHeader>

      <CardContent>
        {filteredValues.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            {searchTerm || filterType !== 'all' || showModifiedOnly
              ? 'No values match the current filters'
              : 'No state values available'
            }
          </div>
        ) : (
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {filteredValues.map((value) => {
              const previousValue = previousState?.values.find(pv => pv.key === value.key)
              return (
                <StateValueRenderer
                  key={value.key}
                  stateValue={value}
                  previousValue={previousValue}
                  onUpdate={onStateUpdate}
                  readOnly={readOnly}
                />
              )
            })}
          </div>
        )}

        {/* State metadata */}
        {currentState.metadata && (
          <div className="mt-6 pt-4 border-t">
            <h4 className="text-sm font-medium mb-2">Metadata</h4>
            <div className="grid grid-cols-2 gap-4 text-sm">
              {currentState.metadata.agentId && (
                <div>
                  <span className="text-gray-600">Agent:</span>
                  <span className="ml-2 font-mono">{currentState.metadata.agentId}</span>
                </div>
              )}
              {currentState.metadata.checkpoint && (
                <div>
                  <span className="text-gray-600">Checkpoint:</span>
                  <span className="ml-2 font-mono">{currentState.metadata.checkpoint}</span>
                </div>
              )}
              <div>
                <span className="text-gray-600">Timestamp:</span>
                <span className="ml-2">{new Date(currentState.timestamp).toLocaleString()}</span>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}