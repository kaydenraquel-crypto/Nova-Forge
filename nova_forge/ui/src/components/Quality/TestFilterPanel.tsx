'use client'

import React, { useState, useEffect } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Checkbox } from '@/components/ui/checkbox'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Calendar } from '@/components/ui/calendar'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Slider } from '@/components/ui/slider'
import {
  Search,
  Filter,
  X,
  Calendar as CalendarIcon,
  Clock,
  Tag,
  User,
  Settings,
  RotateCcw
} from 'lucide-react'
import { format } from 'date-fns'
import type {
  TestFilters,
  TestStatus,
  TestType,
  TestSeverity,
  TestExecution,
  TestCase
} from '@/types/quality'

interface TestFilterPanelProps {
  filters: TestFilters
  onFiltersChange: (filters: TestFilters) => void
  executions: TestExecution[]
  availableEnvironments: string[]
  availableTags: string[]
  isOpen: boolean
  onOpenChange: (open: boolean) => void
}

interface SavedFilter {
  id: string
  name: string
  filters: TestFilters
  isPublic: boolean
  createdAt: string
}

export default function TestFilterPanel({
  filters,
  onFiltersChange,
  executions,
  availableEnvironments,
  availableTags,
  isOpen,
  onOpenChange
}: TestFilterPanelProps) {
  const [localFilters, setLocalFilters] = useState<TestFilters>(filters)
  const [savedFilters, setSavedFilters] = useState<SavedFilter[]>([])
  const [saveFilterName, setSaveFilterName] = useState('')
  const [showAdvanced, setShowAdvanced] = useState(false)

  // Sync local filters with props
  useEffect(() => {
    setLocalFilters(filters)
  }, [filters])

  // Apply filters
  const applyFilters = () => {
    onFiltersChange(localFilters)
    onOpenChange(false)
  }

  // Reset filters
  const resetFilters = () => {
    const defaultFilters: TestFilters = {
      search: '',
      status: [],
      type: [],
      severity: [],
      environment: [],
      dateRange: {},
      duration: {},
      tags: []
    }
    setLocalFilters(defaultFilters)
    onFiltersChange(defaultFilters)
  }

  // Save current filter
  const saveFilter = () => {
    if (!saveFilterName.trim()) return

    const newFilter: SavedFilter = {
      id: Date.now().toString(),
      name: saveFilterName,
      filters: { ...localFilters },
      isPublic: false,
      createdAt: new Date().toISOString()
    }

    setSavedFilters(prev => [...prev, newFilter])
    setSaveFilterName('')
  }

  // Load saved filter
  const loadSavedFilter = (savedFilter: SavedFilter) => {
    setLocalFilters(savedFilter.filters)
    onFiltersChange(savedFilter.filters)
  }

  // Remove tag from filters
  const removeTag = (tag: string) => {
    setLocalFilters(prev => ({
      ...prev,
      tags: prev.tags.filter(t => t !== tag)
    }))
  }

  // Get active filter count
  const getActiveFilterCount = () => {
    let count = 0
    if (localFilters.search) count++
    if (localFilters.status.length > 0) count++
    if (localFilters.type.length > 0) count++
    if (localFilters.severity.length > 0) count++
    if (localFilters.environment.length > 0) count++
    if (localFilters.dateRange.start || localFilters.dateRange.end) count++
    if (localFilters.duration.min || localFilters.duration.max) count++
    if (localFilters.tags.length > 0) count++
    return count
  }

  return (
    <div className="space-y-6">
      {/* Filter Header */}
      <div className="flex justify-between items-center">
        <div className="flex items-center gap-2">
          <Filter className="h-5 w-5" />
          <h3 className="text-lg font-semibold">Filters</h3>
          {getActiveFilterCount() > 0 && (
            <Badge variant="secondary">
              {getActiveFilterCount()} active
            </Badge>
          )}
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={resetFilters}>
            <RotateCcw className="h-4 w-4 mr-2" />
            Reset
          </Button>
          <Button variant="outline" size="sm" onClick={() => setShowAdvanced(!showAdvanced)}>
            <Settings className="h-4 w-4 mr-2" />
            Advanced
          </Button>
        </div>
      </div>

      <div className="space-y-4">
        {/* Search */}
        <div className="space-y-2">
          <Label htmlFor="search">Search</Label>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              id="search"
              placeholder="Search tests, suites, or executions..."
              value={localFilters.search}
              onChange={(e) => setLocalFilters(prev => ({ ...prev, search: e.target.value }))}
              className="pl-10"
            />
          </div>
        </div>

        {/* Status Filter */}
        <div className="space-y-2">
          <Label>Status</Label>
          <div className="grid grid-cols-2 gap-2">
            {(['pending', 'running', 'passed', 'failed', 'skipped', 'aborted'] as TestStatus[]).map((status) => (
              <div key={status} className="flex items-center space-x-2">
                <Checkbox
                  id={`status-${status}`}
                  checked={localFilters.status.includes(status)}
                  onCheckedChange={(checked) => {
                    if (checked) {
                      setLocalFilters(prev => ({
                        ...prev,
                        status: [...prev.status, status]
                      }))
                    } else {
                      setLocalFilters(prev => ({
                        ...prev,
                        status: prev.status.filter(s => s !== status)
                      }))
                    }
                  }}
                />
                <Label htmlFor={`status-${status}`} className="text-sm capitalize">
                  {status}
                </Label>
              </div>
            ))}
          </div>
        </div>

        {/* Test Type Filter */}
        <div className="space-y-2">
          <Label>Test Type</Label>
          <div className="grid grid-cols-2 gap-2">
            {(['unit', 'integration', 'e2e', 'performance', 'security', 'api'] as TestType[]).map((type) => (
              <div key={type} className="flex items-center space-x-2">
                <Checkbox
                  id={`type-${type}`}
                  checked={localFilters.type.includes(type)}
                  onCheckedChange={(checked) => {
                    if (checked) {
                      setLocalFilters(prev => ({
                        ...prev,
                        type: [...prev.type, type]
                      }))
                    } else {
                      setLocalFilters(prev => ({
                        ...prev,
                        type: prev.type.filter(t => t !== type)
                      }))
                    }
                  }}
                />
                <Label htmlFor={`type-${type}`} className="text-sm capitalize">
                  {type}
                </Label>
              </div>
            ))}
          </div>
        </div>

        {/* Environment Filter */}
        <div className="space-y-2">
          <Label>Environment</Label>
          <Select
            value={localFilters.environment[0] || ''}
            onValueChange={(value) => {
              setLocalFilters(prev => ({
                ...prev,
                environment: value ? [value] : []
              }))
            }}
          >
            <SelectTrigger>
              <SelectValue placeholder="Select environment" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="">All Environments</SelectItem>
              {availableEnvironments.map((env) => (
                <SelectItem key={env} value={env}>
                  {env}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Date Range Filter */}
        <div className="space-y-2">
          <Label>Date Range</Label>
          <div className="grid grid-cols-2 gap-2">
            <Popover>
              <PopoverTrigger asChild>
                <Button variant="outline" size="sm" className="justify-start text-left font-normal">
                  <CalendarIcon className="mr-2 h-4 w-4" />
                  {localFilters.dateRange.start
                    ? format(new Date(localFilters.dateRange.start), 'PPP')
                    : 'Start date'}
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-auto p-0">
                <Calendar
                  mode="single"
                  selected={localFilters.dateRange.start ? new Date(localFilters.dateRange.start) : undefined}
                  onSelect={(date) => {
                    setLocalFilters(prev => ({
                      ...prev,
                      dateRange: {
                        ...prev.dateRange,
                        start: date?.toISOString()
                      }
                    }))
                  }}
                  initialFocus
                />
              </PopoverContent>
            </Popover>

            <Popover>
              <PopoverTrigger asChild>
                <Button variant="outline" size="sm" className="justify-start text-left font-normal">
                  <CalendarIcon className="mr-2 h-4 w-4" />
                  {localFilters.dateRange.end
                    ? format(new Date(localFilters.dateRange.end), 'PPP')
                    : 'End date'}
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-auto p-0">
                <Calendar
                  mode="single"
                  selected={localFilters.dateRange.end ? new Date(localFilters.dateRange.end) : undefined}
                  onSelect={(date) => {
                    setLocalFilters(prev => ({
                      ...prev,
                      dateRange: {
                        ...prev.dateRange,
                        end: date?.toISOString()
                      }
                    }))
                  }}
                  initialFocus
                />
              </PopoverContent>
            </Popover>
          </div>
        </div>

        {/* Advanced Filters */}
        {showAdvanced && (
          <>
            <Separator />

            {/* Duration Filter */}
            <div className="space-y-2">
              <Label>Duration Range (seconds)</Label>
              <div className="space-y-3">
                <Slider
                  value={[localFilters.duration.min || 0, localFilters.duration.max || 300]}
                  onValueChange={([min, max]) => {
                    setLocalFilters(prev => ({
                      ...prev,
                      duration: { min, max }
                    }))
                  }}
                  max={300}
                  step={1}
                  className="w-full"
                />
                <div className="flex justify-between text-sm text-muted-foreground">
                  <span>{localFilters.duration.min || 0}s</span>
                  <span>{localFilters.duration.max || 300}s</span>
                </div>
              </div>
            </div>

            {/* Severity Filter */}
            <div className="space-y-2">
              <Label>Severity</Label>
              <div className="grid grid-cols-2 gap-2">
                {(['low', 'medium', 'high', 'critical'] as TestSeverity[]).map((severity) => (
                  <div key={severity} className="flex items-center space-x-2">
                    <Checkbox
                      id={`severity-${severity}`}
                      checked={localFilters.severity.includes(severity)}
                      onCheckedChange={(checked) => {
                        if (checked) {
                          setLocalFilters(prev => ({
                            ...prev,
                            severity: [...prev.severity, severity]
                          }))
                        } else {
                          setLocalFilters(prev => ({
                            ...prev,
                            severity: prev.severity.filter(s => s !== severity)
                          }))
                        }
                      }}
                    />
                    <Label htmlFor={`severity-${severity}`} className="text-sm capitalize">
                      {severity}
                    </Label>
                  </div>
                ))}
              </div>
            </div>

            {/* Tags Filter */}
            <div className="space-y-2">
              <Label>Tags</Label>
              <div className="space-y-2">
                <Select
                  onValueChange={(value) => {
                    if (value && !localFilters.tags.includes(value)) {
                      setLocalFilters(prev => ({
                        ...prev,
                        tags: [...prev.tags, value]
                      }))
                    }
                  }}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Add tag" />
                  </SelectTrigger>
                  <SelectContent>
                    {availableTags
                      .filter(tag => !localFilters.tags.includes(tag))
                      .map((tag) => (
                        <SelectItem key={tag} value={tag}>
                          {tag}
                        </SelectItem>
                      ))}
                  </SelectContent>
                </Select>

                {localFilters.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {localFilters.tags.map((tag) => (
                      <Badge key={tag} variant="secondary" className="text-xs">
                        {tag}
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-auto w-auto p-0 ml-1"
                          onClick={() => removeTag(tag)}
                        >
                          <X className="h-3 w-3" />
                        </Button>
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </>
        )}

        <Separator />

        {/* Saved Filters */}
        <div className="space-y-2">
          <Label>Saved Filters</Label>

          {/* Save Current Filter */}
          <div className="flex gap-2">
            <Input
              placeholder="Filter name"
              value={saveFilterName}
              onChange={(e) => setSaveFilterName(e.target.value)}
            />
            <Button size="sm" onClick={saveFilter} disabled={!saveFilterName.trim()}>
              Save
            </Button>
          </div>

          {/* Load Saved Filters */}
          {savedFilters.length > 0 && (
            <ScrollArea className="h-32">
              <div className="space-y-1">
                {savedFilters.map((savedFilter) => (
                  <div key={savedFilter.id} className="flex items-center justify-between p-2 border rounded">
                    <span className="text-sm">{savedFilter.name}</span>
                    <div className="flex gap-1">
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => loadSavedFilter(savedFilter)}
                      >
                        Load
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          setSavedFilters(prev => prev.filter(f => f.id !== savedFilter.id))
                        }}
                      >
                        <X className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </div>
      </div>

      {/* Apply/Cancel Actions */}
      <div className="flex justify-end gap-2 pt-4 border-t">
        <Button variant="outline" onClick={() => onOpenChange(false)}>
          Cancel
        </Button>
        <Button onClick={applyFilters}>
          Apply Filters
        </Button>
      </div>
    </div>
  )
}

// Advanced Search Component
export function TestAdvancedSearch({
  executions,
  onResultsChange
}: {
  executions: TestExecution[]
  onResultsChange: (results: TestCase[]) => void
}) {
  const [searchQuery, setSearchQuery] = useState('')
  const [searchType, setSearchType] = useState<'fuzzy' | 'exact' | 'regex'>('fuzzy')
  const [searchFields, setSearchFields] = useState<string[]>(['name', 'description'])

  useEffect(() => {
    if (!searchQuery.trim()) {
      onResultsChange([])
      return
    }

    const results = searchTests(executions, searchQuery, searchType, searchFields)
    onResultsChange(results)
  }, [searchQuery, searchType, searchFields, executions, onResultsChange])

  return (
    <Card>
      <CardHeader>
        <CardTitle>Advanced Search</CardTitle>
        <CardDescription>Search across all test cases with advanced options</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label>Search Query</Label>
          <Input
            placeholder="Enter search terms..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div className="space-y-2">
            <Label>Search Type</Label>
            <Select value={searchType} onValueChange={(value) => setSearchType(value as any)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="fuzzy">Fuzzy Match</SelectItem>
                <SelectItem value="exact">Exact Match</SelectItem>
                <SelectItem value="regex">Regular Expression</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label>Search Fields</Label>
            <div className="space-y-1">
              {['name', 'description', 'tags', 'errorMessage'].map((field) => (
                <div key={field} className="flex items-center space-x-2">
                  <Checkbox
                    id={`field-${field}`}
                    checked={searchFields.includes(field)}
                    onCheckedChange={(checked) => {
                      if (checked) {
                        setSearchFields(prev => [...prev, field])
                      } else {
                        setSearchFields(prev => prev.filter(f => f !== field))
                      }
                    }}
                  />
                  <Label htmlFor={`field-${field}`} className="text-sm capitalize">
                    {field}
                  </Label>
                </div>
              ))}
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

// Search function
function searchTests(
  executions: TestExecution[],
  query: string,
  type: 'fuzzy' | 'exact' | 'regex',
  fields: string[]
): TestCase[] {
  const allTests: TestCase[] = []

  executions.forEach(execution => {
    execution.testSuites.forEach(suite => {
      allTests.push(...suite.testCases)
    })
  })

  return allTests.filter(test => {
    return fields.some(field => {
      const value = getFieldValue(test, field)
      if (!value) return false

      switch (type) {
        case 'exact':
          return value.toLowerCase().includes(query.toLowerCase())
        case 'fuzzy':
          return fuzzyMatch(value.toLowerCase(), query.toLowerCase())
        case 'regex':
          try {
            const regex = new RegExp(query, 'i')
            return regex.test(value)
          } catch {
            return false
          }
        default:
          return false
      }
    })
  })
}

function getFieldValue(test: TestCase, field: string): string {
  switch (field) {
    case 'name': return test.name
    case 'description': return test.description || ''
    case 'tags': return test.tags.join(' ')
    case 'errorMessage': return test.errorMessage || ''
    default: return ''
  }
}

function fuzzyMatch(text: string, pattern: string): boolean {
  const words = pattern.split(' ').filter(w => w.length > 0)
  return words.every(word => text.includes(word))
}