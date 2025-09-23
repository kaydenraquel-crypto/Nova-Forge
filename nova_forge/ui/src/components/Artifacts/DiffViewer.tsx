"use client"

import React, { useState, useMemo, useCallback } from 'react'
import {
  GitCompare,
  GitMerge,
  ArrowLeft,
  ArrowRight,
  RotateCcw,
  Download,
  Copy,
  Search,
  Filter,
  Maximize2,
  Minimize2
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { cn } from '@/lib/utils'
import { ArtifactFile, ArtifactVersion } from './ArtifactBrowser'

interface DiffLine {
  lineNumber?: number
  type: 'added' | 'removed' | 'unchanged' | 'modified'
  oldContent?: string
  newContent?: string
  content: string
}

interface DiffChunk {
  oldStart: number
  oldLines: number
  newStart: number
  newLines: number
  lines: DiffLine[]
}

interface ProcessedDiff {
  chunks: DiffChunk[]
  stats: {
    additions: number
    deletions: number
    modifications: number
  }
}

interface DiffViewerProps {
  file: ArtifactFile
  onVersionSelect?: (file: ArtifactFile, version: ArtifactVersion) => void
  className?: string
}

// Mock function to generate diff data - in real app this would come from API
function generateDiff(oldContent: string, newContent: string): ProcessedDiff {
  const oldLines = oldContent.split('\n')
  const newLines = newContent.split('\n')

  const lines: DiffLine[] = []
  let additions = 0
  let deletions = 0
  let modifications = 0

  // Simple diff algorithm for demo purposes
  const maxLines = Math.max(oldLines.length, newLines.length)

  for (let i = 0; i < maxLines; i++) {
    const oldLine = oldLines[i]
    const newLine = newLines[i]

    if (oldLine === undefined) {
      // Line added
      lines.push({
        lineNumber: i + 1,
        type: 'added',
        content: newLine,
        newContent: newLine
      })
      additions++
    } else if (newLine === undefined) {
      // Line removed
      lines.push({
        lineNumber: i + 1,
        type: 'removed',
        content: oldLine,
        oldContent: oldLine
      })
      deletions++
    } else if (oldLine !== newLine) {
      // Line modified
      lines.push({
        lineNumber: i + 1,
        type: 'modified',
        content: newLine,
        oldContent: oldLine,
        newContent: newLine
      })
      modifications++
    } else {
      // Line unchanged
      lines.push({
        lineNumber: i + 1,
        type: 'unchanged',
        content: oldLine,
        oldContent: oldLine,
        newContent: newLine
      })
    }
  }

  return {
    chunks: [{
      oldStart: 1,
      oldLines: oldLines.length,
      newStart: 1,
      newLines: newLines.length,
      lines
    }],
    stats: {
      additions,
      deletions,
      modifications
    }
  }
}

export function DiffViewer({ file, onVersionSelect, className }: DiffViewerProps) {
  const [viewMode, setViewMode] = useState<'side-by-side' | 'unified' | 'split'>('side-by-side')
  const [selectedVersions, setSelectedVersions] = useState<{
    left: ArtifactVersion | null
    right: ArtifactVersion | null
  }>({ left: null, right: null })
  const [searchTerm, setSearchTerm] = useState('')
  const [showOnlyChanges, setShowOnlyChanges] = useState(false)
  const [isFullscreen, setIsFullscreen] = useState(false)

  // Mock versions data - in real app this would come from API
  const versions: ArtifactVersion[] = [
    {
      id: 'v3',
      version: '3.0.0',
      timestamp: '2024-02-15T10:30:00Z',
      author: 'Alice Johnson',
      message: 'Added new feature X with comprehensive error handling',
      changes: { added: 45, modified: 12, deleted: 3 },
      size: 15678
    },
    {
      id: 'v2',
      version: '2.1.0',
      timestamp: '2024-02-14T15:20:00Z',
      author: 'Bob Smith',
      message: 'Fixed critical bug in authentication module',
      changes: { added: 8, modified: 15, deleted: 5 },
      size: 15123
    },
    {
      id: 'v1',
      version: '2.0.0',
      timestamp: '2024-02-13T09:15:00Z',
      author: 'Carol Davis',
      message: 'Initial implementation of the feature',
      changes: { added: 120, modified: 0, deleted: 0 },
      size: 14890
    }
  ]

  // Mock content data
  const mockOldContent = `function authenticate(user, password) {
  if (!user || !password) {
    return false;
  }

  const hashedPassword = hash(password);
  const storedHash = getUserHash(user);

  return hashedPassword === storedHash;
}`

  const mockNewContent = `function authenticate(user, password) {
  if (!user || !password) {
    throw new Error('Username and password are required');
  }

  try {
    const hashedPassword = hash(password);
    const storedHash = getUserHash(user);

    if (hashedPassword === storedHash) {
      logSuccessfulLogin(user);
      return { success: true, user };
    } else {
      logFailedLogin(user);
      return { success: false, error: 'Invalid credentials' };
    }
  } catch (error) {
    logError('Authentication error', error);
    throw new Error('Authentication service unavailable');
  }
}`

  const diff = useMemo(() => {
    return generateDiff(mockOldContent, mockNewContent)
  }, [])

  const filteredDiff = useMemo(() => {
    if (!searchTerm && !showOnlyChanges) return diff

    const filteredChunks = diff.chunks.map(chunk => ({
      ...chunk,
      lines: chunk.lines.filter(line => {
        // Filter by search term
        if (searchTerm && !line.content.toLowerCase().includes(searchTerm.toLowerCase())) {
          return false
        }

        // Filter to show only changes
        if (showOnlyChanges && line.type === 'unchanged') {
          return false
        }

        return true
      })
    })).filter(chunk => chunk.lines.length > 0)

    return {
      ...diff,
      chunks: filteredChunks
    }
  }, [diff, searchTerm, showOnlyChanges])

  const handleVersionSelect = useCallback((side: 'left' | 'right', version: ArtifactVersion) => {
    setSelectedVersions(prev => ({
      ...prev,
      [side]: version
    }))
  }, [])

  const handleCopyContent = useCallback((content: string) => {
    navigator.clipboard.writeText(content)
  }, [])

  const getLineTypeColor = (type: DiffLine['type']) => {
    switch (type) {
      case 'added': return 'bg-green-50 border-green-200 text-green-800'
      case 'removed': return 'bg-red-50 border-red-200 text-red-800'
      case 'modified': return 'bg-yellow-50 border-yellow-200 text-yellow-800'
      default: return 'bg-white border-gray-200 text-gray-900'
    }
  }

  const getLineIcon = (type: DiffLine['type']) => {
    switch (type) {
      case 'added': return '+'
      case 'removed': return '-'
      case 'modified': return '~'
      default: return ' '
    }
  }

  const renderSideBySideView = () => (
    <div className="grid grid-cols-2 gap-1 font-mono text-sm">
      {/* Left side - Old version */}
      <div className="border rounded-l-lg">
        <div className="bg-red-50 border-b px-4 py-2 text-sm font-medium text-red-800">
          Old Version {selectedVersions.left ? `(${selectedVersions.left.version})` : ''}
        </div>
        <div className="overflow-auto max-h-96">
          {filteredDiff.chunks.map((chunk, chunkIndex) => (
            <div key={chunkIndex}>
              {chunk.lines.map((line, lineIndex) => (
                <div
                  key={lineIndex}
                  className={cn(
                    "flex border-b",
                    line.type === 'removed' || line.type === 'modified'
                      ? getLineTypeColor(line.type === 'modified' ? 'removed' : line.type)
                      : 'bg-gray-50'
                  )}
                >
                  <span className="w-8 bg-gray-100 border-r px-2 py-1 text-xs text-gray-500 text-center">
                    {line.lineNumber}
                  </span>
                  <span className="w-4 bg-gray-100 border-r px-1 py-1 text-xs text-center">
                    {line.type === 'removed' || line.type === 'modified' ? '-' : ' '}
                  </span>
                  <span className="flex-1 px-2 py-1 whitespace-pre-wrap">
                    {line.oldContent || (line.type === 'added' ? '' : line.content)}
                  </span>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* Right side - New version */}
      <div className="border rounded-r-lg">
        <div className="bg-green-50 border-b px-4 py-2 text-sm font-medium text-green-800">
          New Version {selectedVersions.right ? `(${selectedVersions.right.version})` : ''}
        </div>
        <div className="overflow-auto max-h-96">
          {filteredDiff.chunks.map((chunk, chunkIndex) => (
            <div key={chunkIndex}>
              {chunk.lines.map((line, lineIndex) => (
                <div
                  key={lineIndex}
                  className={cn(
                    "flex border-b",
                    line.type === 'added' || line.type === 'modified'
                      ? getLineTypeColor(line.type === 'modified' ? 'added' : line.type)
                      : 'bg-gray-50'
                  )}
                >
                  <span className="w-8 bg-gray-100 border-r px-2 py-1 text-xs text-gray-500 text-center">
                    {line.lineNumber}
                  </span>
                  <span className="w-4 bg-gray-100 border-r px-1 py-1 text-xs text-center">
                    {line.type === 'added' || line.type === 'modified' ? '+' : ' '}
                  </span>
                  <span className="flex-1 px-2 py-1 whitespace-pre-wrap">
                    {line.newContent || (line.type === 'removed' ? '' : line.content)}
                  </span>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  )

  const renderUnifiedView = () => (
    <div className="border rounded-lg font-mono text-sm">
      <div className="bg-gray-50 border-b px-4 py-2 text-sm font-medium">
        Unified Diff View
      </div>
      <div className="overflow-auto max-h-96">
        {filteredDiff.chunks.map((chunk, chunkIndex) => (
          <div key={chunkIndex}>
            {chunk.lines.map((line, lineIndex) => (
              <div
                key={lineIndex}
                className={cn("flex border-b", getLineTypeColor(line.type))}
              >
                <span className="w-8 bg-gray-100 border-r px-2 py-1 text-xs text-gray-500 text-center">
                  {line.lineNumber}
                </span>
                <span className="w-4 bg-gray-100 border-r px-1 py-1 text-xs text-center">
                  {getLineIcon(line.type)}
                </span>
                <span className="flex-1 px-2 py-1 whitespace-pre-wrap">
                  {line.content}
                </span>
                <Button
                  size="sm"
                  variant="ghost"
                  className="h-6 w-6 p-0 opacity-0 group-hover:opacity-100"
                  onClick={() => handleCopyContent(line.content)}
                >
                  <Copy className="h-3 w-3" />
                </Button>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  )

  return (
    <Card className={cn("w-full", isFullscreen && "fixed inset-4 z-50", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <GitCompare className="h-5 w-5" />
            <span>Diff Viewer - {file.name}</span>
          </CardTitle>

          <div className="flex items-center space-x-2">
            <Button
              size="sm"
              variant="outline"
              onClick={() => setIsFullscreen(!isFullscreen)}
            >
              {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
            </Button>

            <Button size="sm" variant="outline">
              <Download className="h-4 w-4 mr-2" />
              Export
            </Button>
          </div>
        </div>

        {/* Controls */}
        <div className="space-y-4">
          {/* Version selectors */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-2">Compare from:</label>
              <select
                className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm"
                value={selectedVersions.left?.id || ''}
                onChange={(e) => {
                  const version = versions.find(v => v.id === e.target.value)
                  if (version) handleVersionSelect('left', version)
                }}
              >
                <option value="">Select version...</option>
                {versions.map(version => (
                  <option key={version.id} value={version.id}>
                    {version.version} - {version.message}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Compare to:</label>
              <select
                className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm"
                value={selectedVersions.right?.id || ''}
                onChange={(e) => {
                  const version = versions.find(v => v.id === e.target.value)
                  if (version) handleVersionSelect('right', version)
                }}
              >
                <option value="">Select version...</option>
                {versions.map(version => (
                  <option key={version.id} value={version.id}>
                    {version.version} - {version.message}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Search and filters */}
          <div className="flex items-center space-x-4">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
              <Input
                placeholder="Search in diff..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-10"
              />
            </div>

            <label className="flex items-center space-x-2 text-sm">
              <input
                type="checkbox"
                checked={showOnlyChanges}
                onChange={(e) => setShowOnlyChanges(e.target.checked)}
                className="rounded"
              />
              <span>Show only changes</span>
            </label>

            <div className="flex border rounded-md">
              <Button
                size="sm"
                variant={viewMode === 'side-by-side' ? 'default' : 'ghost'}
                className="rounded-r-none text-xs"
                onClick={() => setViewMode('side-by-side')}
              >
                Side by Side
              </Button>
              <Button
                size="sm"
                variant={viewMode === 'unified' ? 'default' : 'ghost'}
                className="rounded-none text-xs"
                onClick={() => setViewMode('unified')}
              >
                Unified
              </Button>
              <Button
                size="sm"
                variant={viewMode === 'split' ? 'default' : 'ghost'}
                className="rounded-l-none text-xs"
                onClick={() => setViewMode('split')}
              >
                Split
              </Button>
            </div>
          </div>

          {/* Stats */}
          <div className="flex items-center space-x-4 text-sm">
            <Badge variant="outline" className="text-green-600">
              +{diff.stats.additions} additions
            </Badge>
            <Badge variant="outline" className="text-red-600">
              -{diff.stats.deletions} deletions
            </Badge>
            <Badge variant="outline" className="text-yellow-600">
              ~{diff.stats.modifications} modifications
            </Badge>
          </div>
        </div>
      </CardHeader>

      <CardContent>
        {viewMode === 'side-by-side' ? renderSideBySideView() : renderUnifiedView()}
      </CardContent>
    </Card>
  )
}