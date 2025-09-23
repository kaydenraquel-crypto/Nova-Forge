"use client"

import React, { useState, useMemo, useCallback } from 'react'
import {
  Clock,
  User,
  GitBranch,
  GitCommit,
  Download,
  Eye,
  GitCompare,
  Tag,
  Calendar,
  Filter,
  Search,
  ArrowUpDown,
  ChevronDown,
  ChevronRight,
  Plus,
  Minus,
  RotateCcw
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { cn } from '@/lib/utils'
import { ArtifactFile, ArtifactVersion } from './ArtifactBrowser'

interface VersionHistoryProps {
  file: ArtifactFile
  onVersionSelect?: (file: ArtifactFile, version: ArtifactVersion) => void
  formatDate: (dateString: string) => string
  formatFileSize: (bytes?: number) => string
  className?: string
}

interface ExtendedArtifactVersion extends ArtifactVersion {
  isReleaseVersion?: boolean
  releaseNotes?: string
  checksum?: string
  buildNumber?: string
  branch?: string
  tags?: string[]
}

// Mock version history data
const mockVersionHistory: ExtendedArtifactVersion[] = [
  {
    id: 'v5',
    version: '3.2.1',
    timestamp: '2024-02-16T14:45:00Z',
    author: 'Alice Johnson',
    message: 'Hotfix: Critical security vulnerability in authentication',
    changes: { added: 2, modified: 8, deleted: 1 },
    size: 16234,
    isReleaseVersion: true,
    releaseNotes: 'Emergency security patch addressing CVE-2024-1234',
    checksum: 'sha256:a1b2c3d4e5f6...',
    buildNumber: '1234',
    branch: 'hotfix/security-patch',
    tags: ['security', 'hotfix', 'critical']
  },
  {
    id: 'v4',
    version: '3.2.0',
    timestamp: '2024-02-15T10:30:00Z',
    author: 'Alice Johnson',
    message: 'Added new feature X with comprehensive error handling and logging',
    changes: { added: 45, modified: 12, deleted: 3 },
    size: 15678,
    isReleaseVersion: true,
    releaseNotes: 'Major feature release with enhanced error handling',
    checksum: 'sha256:b2c3d4e5f6a7...',
    buildNumber: '1233',
    branch: 'feature/feature-x',
    tags: ['feature', 'stable']
  },
  {
    id: 'v3',
    version: '3.1.5',
    timestamp: '2024-02-14T16:20:00Z',
    author: 'Bob Smith',
    message: 'Improved performance and reduced memory usage',
    changes: { added: 15, modified: 25, deleted: 8 },
    size: 15456,
    checksum: 'sha256:c3d4e5f6a7b8...',
    buildNumber: '1232',
    branch: 'develop',
    tags: ['performance', 'optimization']
  },
  {
    id: 'v2',
    version: '3.1.4',
    timestamp: '2024-02-14T15:20:00Z',
    author: 'Bob Smith',
    message: 'Fixed critical bug in authentication module',
    changes: { added: 8, modified: 15, deleted: 5 },
    size: 15123,
    checksum: 'sha256:d4e5f6a7b8c9...',
    buildNumber: '1231',
    branch: 'bugfix/auth-issue',
    tags: ['bugfix', 'authentication']
  },
  {
    id: 'v1',
    version: '3.1.3',
    timestamp: '2024-02-13T09:15:00Z',
    author: 'Carol Davis',
    message: 'Updated dependencies and improved code documentation',
    changes: { added: 120, modified: 45, deleted: 12 },
    size: 14890,
    isReleaseVersion: true,
    releaseNotes: 'Maintenance release with dependency updates',
    checksum: 'sha256:e5f6a7b8c9d0...',
    buildNumber: '1230',
    branch: 'develop',
    tags: ['maintenance', 'dependencies']
  }
]

export function VersionHistory({
  file,
  onVersionSelect,
  formatDate,
  formatFileSize,
  className
}: VersionHistoryProps) {
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedAuthor, setSelectedAuthor] = useState<string>('')
  const [selectedTag, setSelectedTag] = useState<string>('')
  const [sortBy, setSortBy] = useState<'date' | 'version' | 'size' | 'author'>('date')
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc')
  const [showReleaseOnly, setShowReleaseOnly] = useState(false)
  const [expandedVersions, setExpandedVersions] = useState<Set<string>>(new Set())
  const [compareMode, setCompareMode] = useState(false)
  const [selectedVersions, setSelectedVersions] = useState<Set<string>>(new Set())

  // Filter and sort versions
  const filteredVersions = useMemo(() => {
    const filtered = mockVersionHistory.filter(version => {
      // Search filter
      if (searchTerm) {
        const searchLower = searchTerm.toLowerCase()
        if (!version.message.toLowerCase().includes(searchLower) &&
            !version.author.toLowerCase().includes(searchLower) &&
            !version.version.toLowerCase().includes(searchLower)) {
          return false
        }
      }

      // Author filter
      if (selectedAuthor && version.author !== selectedAuthor) {
        return false
      }

      // Tag filter
      if (selectedTag && (!version.tags || !version.tags.includes(selectedTag))) {
        return false
      }

      // Release only filter
      if (showReleaseOnly && !version.isReleaseVersion) {
        return false
      }

      return true
    })

    // Sort versions
    filtered.sort((a, b) => {
      let comparison = 0

      switch (sortBy) {
        case 'date':
          comparison = new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
          break
        case 'version':
          comparison = a.version.localeCompare(b.version, undefined, { numeric: true })
          break
        case 'size':
          comparison = a.size - b.size
          break
        case 'author':
          comparison = a.author.localeCompare(b.author)
          break
      }

      return sortOrder === 'desc' ? -comparison : comparison
    })

    return filtered
  }, [searchTerm, selectedAuthor, selectedTag, showReleaseOnly, sortBy, sortOrder])

  // Get unique authors and tags
  const { authors, tags } = useMemo(() => {
    const authorSet = new Set<string>()
    const tagSet = new Set<string>()

    mockVersionHistory.forEach(version => {
      authorSet.add(version.author)
      version.tags?.forEach(tag => tagSet.add(tag))
    })

    return {
      authors: Array.from(authorSet).sort(),
      tags: Array.from(tagSet).sort()
    }
  }, [])

  const handleVersionToggle = useCallback((versionId: string) => {
    setExpandedVersions(prev => {
      const newSet = new Set(prev)
      if (newSet.has(versionId)) {
        newSet.delete(versionId)
      } else {
        newSet.add(versionId)
      }
      return newSet
    })
  }, [])

  const handleVersionSelect = useCallback((version: ExtendedArtifactVersion) => {
    if (compareMode) {
      setSelectedVersions(prev => {
        const newSet = new Set(prev)
        if (newSet.has(version.id)) {
          newSet.delete(version.id)
        } else if (newSet.size < 2) {
          newSet.add(version.id)
        }
        return newSet
      })
    } else {
      onVersionSelect?.(file, version)
    }
  }, [compareMode, file, onVersionSelect])

  const handleCompare = useCallback(() => {
    if (selectedVersions.size === 2) {
      const versions = Array.from(selectedVersions).map(id =>
        mockVersionHistory.find(v => v.id === id)!
      )
      // Trigger comparison between selected versions
      console.log('Compare versions:', versions)
    }
  }, [selectedVersions])

  const getAuthorInitials = (name: string) => {
    return name.split(' ').map(n => n[0]).join('').toUpperCase()
  }

  const getChangeTypeColor = (type: 'added' | 'modified' | 'deleted') => {
    switch (type) {
      case 'added': return 'text-green-600'
      case 'deleted': return 'text-red-600'
      case 'modified': return 'text-yellow-600'
    }
  }

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <Clock className="h-5 w-5" />
            <span>Version History - {file.name}</span>
            <Badge variant="secondary">{filteredVersions.length}</Badge>
          </CardTitle>

          <div className="flex items-center space-x-2">
            <Button
              size="sm"
              variant={compareMode ? 'default' : 'outline'}
              onClick={() => {
                setCompareMode(!compareMode)
                setSelectedVersions(new Set())
              }}
            >
              <GitCompare className="h-4 w-4 mr-2" />
              Compare
            </Button>

            {compareMode && selectedVersions.size === 2 && (
              <Button size="sm" onClick={handleCompare}>
                Compare Selected
              </Button>
            )}
          </div>
        </div>

        {/* Search and filters */}
        <div className="space-y-4">
          <div className="flex items-center space-x-4">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
              <Input
                placeholder="Search versions, messages, authors..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-10"
              />
            </div>

            <select
              value={selectedAuthor}
              onChange={(e) => setSelectedAuthor(e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-md text-sm"
            >
              <option value="">All Authors</option>
              {authors.map(author => (
                <option key={author} value={author}>{author}</option>
              ))}
            </select>

            <select
              value={selectedTag}
              onChange={(e) => setSelectedTag(e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-md text-sm"
            >
              <option value="">All Tags</option>
              {tags.map(tag => (
                <option key={tag} value={tag}>{tag}</option>
              ))}
            </select>

            <select
              value={`${sortBy}-${sortOrder}`}
              onChange={(e) => {
                const [sort, order] = e.target.value.split('-')
                setSortBy(sort as typeof sortBy)
                setSortOrder(order as typeof sortOrder)
              }}
              className="px-3 py-2 border border-gray-300 rounded-md text-sm"
            >
              <option value="date-desc">Newest First</option>
              <option value="date-asc">Oldest First</option>
              <option value="version-desc">Version (High to Low)</option>
              <option value="version-asc">Version (Low to High)</option>
              <option value="size-desc">Largest First</option>
              <option value="size-asc">Smallest First</option>
              <option value="author-asc">Author (A-Z)</option>
            </select>
          </div>

          <div className="flex items-center space-x-4">
            <label className="flex items-center space-x-2 text-sm">
              <input
                type="checkbox"
                checked={showReleaseOnly}
                onChange={(e) => setShowReleaseOnly(e.target.checked)}
                className="rounded"
              />
              <span>Show releases only</span>
            </label>
          </div>
        </div>
      </CardHeader>

      <CardContent>
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {filteredVersions.map((version, index) => {
            const isExpanded = expandedVersions.has(version.id)
            const isSelected = selectedVersions.has(version.id)
            const isFirstInCompare = selectedVersions.size === 1 && isSelected

            return (
              <div
                key={version.id}
                className={cn(
                  "border rounded-lg p-4 transition-all",
                  compareMode && isSelected && "ring-2 ring-blue-500 bg-blue-50",
                  compareMode && !isSelected && selectedVersions.size === 2 && "opacity-50",
                  version.isReleaseVersion && "border-green-200 bg-green-50"
                )}
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-start space-x-3 flex-1">
                    {/* Timeline connector */}
                    <div className="flex flex-col items-center">
                      <div className={cn(
                        "w-3 h-3 rounded-full border-2",
                        version.isReleaseVersion
                          ? "bg-green-500 border-green-500"
                          : "bg-blue-500 border-blue-500"
                      )} />
                      {index < filteredVersions.length - 1 && (
                        <div className="w-0.5 h-8 bg-gray-200 mt-2" />
                      )}
                    </div>

                    {/* Version info */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center space-x-3 mb-2">
                        <div className="flex items-center space-x-2">
                          <GitCommit className="h-4 w-4 text-gray-500" />
                          <span className="font-bold text-lg">{version.version}</span>
                          {version.isReleaseVersion && (
                            <Badge variant="default" className="bg-green-500">
                              <Tag className="h-3 w-3 mr-1" />
                              Release
                            </Badge>
                          )}
                        </div>

                        <div className="flex items-center space-x-2 text-sm text-gray-500">
                          <Calendar className="h-4 w-4" />
                          <span>{formatDate(version.timestamp)}</span>
                        </div>
                      </div>

                      <div className="flex items-center space-x-3 mb-2">
                        <Avatar className="h-6 w-6">
                          <AvatarFallback className="text-xs">
                            {getAuthorInitials(version.author)}
                          </AvatarFallback>
                        </Avatar>
                        <span className="text-sm font-medium">{version.author}</span>
                        {version.branch && (
                          <div className="flex items-center space-x-1 text-xs text-gray-500">
                            <GitBranch className="h-3 w-3" />
                            <span>{version.branch}</span>
                          </div>
                        )}
                      </div>

                      <p className="text-gray-700 mb-3">{version.message}</p>

                      {/* Tags */}
                      {version.tags && version.tags.length > 0 && (
                        <div className="flex flex-wrap gap-1 mb-3">
                          {version.tags.map(tag => (
                            <Badge key={tag} variant="secondary" className="text-xs">
                              {tag}
                            </Badge>
                          ))}
                        </div>
                      )}

                      {/* Change stats */}
                      <div className="flex items-center space-x-4 text-sm mb-3">
                        <div className="flex items-center space-x-1">
                          <Plus className={cn("h-3 w-3", getChangeTypeColor('added'))} />
                          <span className={getChangeTypeColor('added')}>
                            {version.changes.added}
                          </span>
                        </div>
                        <div className="flex items-center space-x-1">
                          <Minus className={cn("h-3 w-3", getChangeTypeColor('deleted'))} />
                          <span className={getChangeTypeColor('deleted')}>
                            {version.changes.deleted}
                          </span>
                        </div>
                        <div className="flex items-center space-x-1">
                          <RotateCcw className={cn("h-3 w-3", getChangeTypeColor('modified'))} />
                          <span className={getChangeTypeColor('modified')}>
                            {version.changes.modified}
                          </span>
                        </div>
                        <span className="text-gray-500">{formatFileSize(version.size)}</span>
                      </div>

                      {/* Expanded details */}
                      {isExpanded && (
                        <div className="bg-gray-50 rounded-lg p-3 mt-3 space-y-2 text-sm">
                          {version.releaseNotes && (
                            <div>
                              <span className="font-medium">Release Notes:</span>
                              <p className="text-gray-700 mt-1">{version.releaseNotes}</p>
                            </div>
                          )}
                          {version.buildNumber && (
                            <div>
                              <span className="font-medium">Build:</span> {version.buildNumber}
                            </div>
                          )}
                          {version.checksum && (
                            <div>
                              <span className="font-medium">Checksum:</span>
                              <code className="ml-2 text-xs bg-gray-200 px-1 rounded">
                                {version.checksum}
                              </code>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Action buttons */}
                  <div className="flex items-center space-x-2">
                    {compareMode ? (
                      <Button
                        size="sm"
                        variant={isSelected ? "default" : "outline"}
                        onClick={() => handleVersionSelect(version)}
                        disabled={!isSelected && selectedVersions.size >= 2}
                      >
                        {isSelected ? 'Selected' : 'Select'}
                      </Button>
                    ) : (
                      <>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleVersionToggle(version.id)}
                        >
                          {isExpanded ? (
                            <ChevronDown className="h-4 w-4" />
                          ) : (
                            <ChevronRight className="h-4 w-4" />
                          )}
                        </Button>

                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleVersionSelect(version)}
                        >
                          <Eye className="h-4 w-4 mr-2" />
                          View
                        </Button>

                        <Button size="sm" variant="outline">
                          <Download className="h-4 w-4 mr-2" />
                          Download
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            )
          })}

          {filteredVersions.length === 0 && (
            <div className="text-center py-8 text-gray-500">
              <Clock className="h-12 w-12 mx-auto mb-4" />
              <p className="text-lg font-medium">No version history found</p>
              <p className="text-sm">
                {searchTerm || selectedAuthor || selectedTag
                  ? 'Try adjusting your search or filters'
                  : 'No versions available for this file'
                }
              </p>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  )
}