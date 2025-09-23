"use client"

import React, { useState, useCallback, useMemo } from 'react'
import { Search, Filter, Download, Upload, RefreshCw, FolderOpen, FileText, Eye, MoreHorizontal } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { FileTree } from './FileTree'
import { DiffViewer } from './DiffViewer'
import { VersionHistory } from './VersionHistory'
import { DownloadManager } from './DownloadManager'
import { cn } from '@/lib/utils'

export interface ArtifactFile {
  id: string
  name: string
  path: string
  type: 'file' | 'directory'
  size?: number
  lastModified: string
  version: string
  mimeType?: string
  content?: string
  parent?: string
  children?: ArtifactFile[]
  tags: string[]
  description?: string
  author?: string
  checksum?: string
}

export interface ArtifactVersion {
  id: string
  version: string
  timestamp: string
  author: string
  message: string
  changes: {
    added: number
    modified: number
    deleted: number
  }
  size: number
}

export interface ArtifactBrowserProps {
  artifacts: ArtifactFile[]
  onFileSelect?: (file: ArtifactFile) => void
  onFileDownload?: (file: ArtifactFile) => void
  onFileUpload?: (files: File[]) => void
  onFileDelete?: (file: ArtifactFile) => void
  onVersionSelect?: (file: ArtifactFile, version: ArtifactVersion) => void
  currentFile?: ArtifactFile
  loading?: boolean
  className?: string
  allowUpload?: boolean
  allowDelete?: boolean
  showVersionHistory?: boolean
}

export function ArtifactBrowser({
  artifacts,
  onFileSelect,
  onFileDownload,
  onFileUpload,
  onFileDelete,
  onVersionSelect,
  currentFile,
  loading = false,
  className,
  allowUpload = false,
  allowDelete = false,
  showVersionHistory = true
}: ArtifactBrowserProps) {
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedTags, setSelectedTags] = useState<string[]>([])
  const [viewMode, setViewMode] = useState<'tree' | 'list'>('tree')
  const [activeTab, setActiveTab] = useState('browser')
  const [showFilters, setShowFilters] = useState(false)
  const [sortBy, setSortBy] = useState<'name' | 'date' | 'size' | 'type'>('name')
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc')

  // Filter and search artifacts
  const filteredArtifacts = useMemo(() => {
    const filtered = artifacts.filter(artifact => {
      // Search filter
      if (searchTerm && !artifact.name.toLowerCase().includes(searchTerm.toLowerCase()) &&
          !artifact.path.toLowerCase().includes(searchTerm.toLowerCase()) &&
          !artifact.description?.toLowerCase().includes(searchTerm.toLowerCase())) {
        return false
      }

      // Tag filter
      if (selectedTags.length > 0 && !selectedTags.some(tag => artifact.tags.includes(tag))) {
        return false
      }

      return true
    })

    // Sort artifacts
    filtered.sort((a, b) => {
      let comparison = 0

      switch (sortBy) {
        case 'name':
          comparison = a.name.localeCompare(b.name)
          break
        case 'date':
          comparison = new Date(a.lastModified).getTime() - new Date(b.lastModified).getTime()
          break
        case 'size':
          comparison = (a.size || 0) - (b.size || 0)
          break
        case 'type':
          comparison = a.type.localeCompare(b.type)
          break
      }

      return sortOrder === 'desc' ? -comparison : comparison
    })

    return filtered
  }, [artifacts, searchTerm, selectedTags, sortBy, sortOrder])

  // Get all available tags
  const availableTags = useMemo(() => {
    const tagSet = new Set<string>()
    artifacts.forEach(artifact => {
      artifact.tags.forEach(tag => tagSet.add(tag))
    })
    return Array.from(tagSet).sort()
  }, [artifacts])

  const handleTagToggle = useCallback((tag: string) => {
    setSelectedTags(prev =>
      prev.includes(tag)
        ? prev.filter(t => t !== tag)
        : [...prev, tag]
    )
  }, [])

  const handleFileAction = useCallback((file: ArtifactFile, action: string) => {
    switch (action) {
      case 'select':
        onFileSelect?.(file)
        break
      case 'download':
        onFileDownload?.(file)
        break
      case 'delete':
        if (allowDelete) {
          onFileDelete?.(file)
        }
        break
    }
  }, [onFileSelect, onFileDownload, onFileDelete, allowDelete])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    if (allowUpload && onFileUpload) {
      const files = Array.from(e.dataTransfer.files)
      onFileUpload(files)
    }
  }, [allowUpload, onFileUpload])

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
  }, [])

  const formatFileSize = useCallback((bytes?: number) => {
    if (!bytes) return 'Unknown'
    const sizes = ['B', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(1024))
    return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${sizes[i]}`
  }, [])

  const formatDate = useCallback((dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  }, [])

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <FolderOpen className="h-5 w-5" />
            <span>Artifact Browser</span>
            <Badge variant="secondary">{filteredArtifacts.length}</Badge>
          </CardTitle>

          <div className="flex items-center space-x-2">
            {allowUpload && (
              <Button
                size="sm"
                variant="outline"
                onClick={() => document.getElementById('file-upload')?.click()}
              >
                <Upload className="h-4 w-4 mr-2" />
                Upload
              </Button>
            )}

            <Button
              size="sm"
              variant="outline"
              onClick={() => setShowFilters(!showFilters)}
            >
              <Filter className="h-4 w-4" />
            </Button>

            <Button size="sm" variant="outline">
              <RefreshCw className="h-4 w-4" />
            </Button>
          </div>
        </div>

        {/* Search and filters */}
        <div className="space-y-4">
          <div className="flex items-center space-x-4">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
              <Input
                placeholder="Search files, paths, descriptions..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-10"
              />
            </div>

            <div className="flex items-center space-x-2">
              <select
                value={`${sortBy}-${sortOrder}`}
                onChange={(e) => {
                  const [sort, order] = e.target.value.split('-')
                  setSortBy(sort as typeof sortBy)
                  setSortOrder(order as typeof sortOrder)
                }}
                className="px-3 py-2 border border-gray-300 rounded-md text-sm"
              >
                <option value="name-asc">Name (A-Z)</option>
                <option value="name-desc">Name (Z-A)</option>
                <option value="date-desc">Newest First</option>
                <option value="date-asc">Oldest First</option>
                <option value="size-desc">Largest First</option>
                <option value="size-asc">Smallest First</option>
                <option value="type-asc">Type (A-Z)</option>
              </select>

              <div className="flex border rounded-md">
                <Button
                  size="sm"
                  variant={viewMode === 'tree' ? 'default' : 'ghost'}
                  className="rounded-r-none"
                  onClick={() => setViewMode('tree')}
                >
                  Tree
                </Button>
                <Button
                  size="sm"
                  variant={viewMode === 'list' ? 'default' : 'ghost'}
                  className="rounded-l-none"
                  onClick={() => setViewMode('list')}
                >
                  List
                </Button>
              </div>
            </div>
          </div>

          {/* Tag filters */}
          {showFilters && (
            <div className="p-4 bg-gray-50 rounded-lg">
              <div className="mb-2">
                <span className="text-sm font-medium text-gray-700">Filter by tags:</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {availableTags.map(tag => (
                  <Badge
                    key={tag}
                    variant={selectedTags.includes(tag) ? 'default' : 'secondary'}
                    className="cursor-pointer"
                    onClick={() => handleTagToggle(tag)}
                  >
                    {tag}
                  </Badge>
                ))}
                {selectedTags.length > 0 && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setSelectedTags([])}
                  >
                    Clear All
                  </Button>
                )}
              </div>
            </div>
          )}
        </div>
      </CardHeader>

      <CardContent>
        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList className="mb-4">
            <TabsTrigger value="browser">File Browser</TabsTrigger>
            <TabsTrigger value="diff" disabled={!currentFile}>
              Diff Viewer
            </TabsTrigger>
            {showVersionHistory && (
              <TabsTrigger value="history" disabled={!currentFile}>
                Version History
              </TabsTrigger>
            )}
            <TabsTrigger value="downloads">Downloads</TabsTrigger>
          </TabsList>

          <TabsContent value="browser" className="space-y-4">
            <div
              className="min-h-96 border rounded-lg p-4"
              onDrop={handleDrop}
              onDragOver={handleDragOver}
            >
              {loading ? (
                <div className="flex items-center justify-center h-64">
                  <RefreshCw className="h-8 w-8 animate-spin text-gray-400" />
                  <span className="ml-2 text-gray-500">Loading artifacts...</span>
                </div>
              ) : filteredArtifacts.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-64 text-gray-500">
                  <FolderOpen className="h-12 w-12 mb-4" />
                  <p className="text-lg font-medium">No artifacts found</p>
                  <p className="text-sm">
                    {searchTerm || selectedTags.length > 0
                      ? 'Try adjusting your search or filters'
                      : allowUpload
                      ? 'Upload files or drag and drop here'
                      : 'No artifacts available'
                    }
                  </p>
                </div>
              ) : (
                <FileTree
                  files={filteredArtifacts}
                  viewMode={viewMode}
                  onFileSelect={onFileSelect}
                  onFileAction={handleFileAction}
                  selectedFile={currentFile}
                  allowDelete={allowDelete}
                  formatFileSize={formatFileSize}
                  formatDate={formatDate}
                />
              )}
            </div>
          </TabsContent>

          <TabsContent value="diff">
            {currentFile ? (
              <DiffViewer
                file={currentFile}
                onVersionSelect={onVersionSelect}
              />
            ) : (
              <div className="flex items-center justify-center h-64 text-gray-500">
                <FileText className="h-12 w-12 mb-4" />
                <p>Select a file to view differences</p>
              </div>
            )}
          </TabsContent>

          {showVersionHistory && (
            <TabsContent value="history">
              {currentFile ? (
                <VersionHistory
                  file={currentFile}
                  onVersionSelect={onVersionSelect}
                  formatDate={formatDate}
                  formatFileSize={formatFileSize}
                />
              ) : (
                <div className="flex items-center justify-center h-64 text-gray-500">
                  <FileText className="h-12 w-12 mb-4" />
                  <p>Select a file to view version history</p>
                </div>
              )}
            </TabsContent>
          )}

          <TabsContent value="downloads">
            <DownloadManager
              onDownload={onFileDownload}
              formatFileSize={formatFileSize}
              formatDate={formatDate}
            />
          </TabsContent>
        </Tabs>

        {/* Hidden file input for uploads */}
        {allowUpload && (
          <input
            id="file-upload"
            type="file"
            multiple
            className="hidden"
            onChange={(e) => {
              const files = Array.from(e.target.files || [])
              if (files.length > 0) {
                onFileUpload?.(files)
              }
            }}
          />
        )}
      </CardContent>
    </Card>
  )
}