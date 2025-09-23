"use client"

import React, { useState, useCallback, useMemo } from 'react'
import {
  Download,
  Trash2,
  CheckCircle,
  AlertCircle,
  Clock,
  Pause,
  Play,
  X,
  RotateCcw,
  Archive,
  FolderDown,
  FileText,
  Package
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { cn } from '@/lib/utils'
import { ArtifactFile } from './ArtifactBrowser'

export interface DownloadItem {
  id: string
  file: ArtifactFile
  status: 'pending' | 'downloading' | 'completed' | 'failed' | 'paused' | 'cancelled'
  progress: number
  downloadedBytes: number
  totalBytes: number
  downloadUrl?: string
  error?: string
  startTime?: Date
  endTime?: Date
  speed?: number // bytes per second
}

interface DownloadManagerProps {
  onDownload?: (file: ArtifactFile) => void
  formatFileSize: (bytes?: number) => string
  formatDate: (dateString: string) => string
  className?: string
}

// Mock download queue
const mockDownloads: DownloadItem[] = [
  {
    id: 'dl-1',
    file: {
      id: 'file-1',
      name: 'project-documentation.pdf',
      path: '/docs/project-documentation.pdf',
      type: 'file',
      size: 2048576, // 2MB
      lastModified: '2024-02-15T10:30:00Z',
      version: '2.1.0',
      tags: ['documentation', 'pdf'],
      description: 'Complete project documentation',
      mimeType: 'application/pdf'
    },
    status: 'completed',
    progress: 100,
    downloadedBytes: 2048576,
    totalBytes: 2048576,
    downloadUrl: '/downloads/project-documentation.pdf',
    startTime: new Date('2024-02-15T10:25:00Z'),
    endTime: new Date('2024-02-15T10:27:30Z'),
    speed: 13653 // bytes/sec
  },
  {
    id: 'dl-2',
    file: {
      id: 'file-2',
      name: 'source-code-archive.zip',
      path: '/releases/v2.0.0/source-code-archive.zip',
      type: 'file',
      size: 15728640, // 15MB
      lastModified: '2024-02-14T15:20:00Z',
      version: '2.0.0',
      tags: ['source', 'archive', 'release'],
      description: 'Source code archive for version 2.0.0',
      mimeType: 'application/zip'
    },
    status: 'downloading',
    progress: 65,
    downloadedBytes: 10223616,
    totalBytes: 15728640,
    downloadUrl: '/downloads/source-code-archive.zip',
    startTime: new Date('2024-02-15T10:30:00Z'),
    speed: 1048576 // 1MB/sec
  },
  {
    id: 'dl-3',
    file: {
      id: 'file-3',
      name: 'test-results.json',
      path: '/reports/test-results.json',
      type: 'file',
      size: 524288, // 512KB
      lastModified: '2024-02-15T09:45:00Z',
      version: '1.5.2',
      tags: ['testing', 'report'],
      description: 'Automated test results report',
      mimeType: 'application/json'
    },
    status: 'failed',
    progress: 30,
    downloadedBytes: 157286,
    totalBytes: 524288,
    error: 'Network connection timeout',
    startTime: new Date('2024-02-15T10:20:00Z')
  },
  {
    id: 'dl-4',
    file: {
      id: 'file-4',
      name: 'deployment-logs.txt',
      path: '/logs/deployment-logs.txt',
      type: 'file',
      size: 1048576, // 1MB
      lastModified: '2024-02-15T08:30:00Z',
      version: '1.0.0',
      tags: ['logs', 'deployment'],
      description: 'Deployment process logs',
      mimeType: 'text/plain'
    },
    status: 'pending',
    progress: 0,
    downloadedBytes: 0,
    totalBytes: 1048576
  }
]

export function DownloadManager({
  onDownload,
  formatFileSize,
  formatDate,
  className
}: DownloadManagerProps) {
  const [downloads, setDownloads] = useState<DownloadItem[]>(mockDownloads)
  const [filter, setFilter] = useState<'all' | 'active' | 'completed' | 'failed'>('all')

  const filteredDownloads = useMemo(() => {
    switch (filter) {
      case 'active':
        return downloads.filter(d => ['pending', 'downloading', 'paused'].includes(d.status))
      case 'completed':
        return downloads.filter(d => d.status === 'completed')
      case 'failed':
        return downloads.filter(d => d.status === 'failed')
      default:
        return downloads
    }
  }, [downloads, filter])

  const stats = useMemo(() => {
    const total = downloads.length
    const completed = downloads.filter(d => d.status === 'completed').length
    const active = downloads.filter(d => ['pending', 'downloading', 'paused'].includes(d.status)).length
    const failed = downloads.filter(d => d.status === 'failed').length

    return { total, completed, active, failed }
  }, [downloads])

  const handleAction = useCallback((downloadId: string, action: 'pause' | 'resume' | 'cancel' | 'retry' | 'remove') => {
    setDownloads(prev => prev.map(download => {
      if (download.id !== downloadId) return download

      switch (action) {
        case 'pause':
          return { ...download, status: 'paused' as const }
        case 'resume':
          return { ...download, status: 'downloading' as const }
        case 'cancel':
          return { ...download, status: 'cancelled' as const }
        case 'retry':
          return {
            ...download,
            status: 'pending' as const,
            progress: 0,
            downloadedBytes: 0,
            error: undefined
          }
        case 'remove':
          return download // Will be filtered out below
        default:
          return download
      }
    }).filter(download => !(download.id === downloadId && action === 'remove')))
  }, [])

  const handleClearCompleted = useCallback(() => {
    setDownloads(prev => prev.filter(d => d.status !== 'completed'))
  }, [])

  const handleClearFailed = useCallback(() => {
    setDownloads(prev => prev.filter(d => d.status !== 'failed'))
  }, [])

  const getStatusIcon = (status: DownloadItem['status']) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="h-4 w-4 text-green-600" />
      case 'downloading':
        return <Download className="h-4 w-4 text-blue-600 animate-pulse" />
      case 'failed':
        return <AlertCircle className="h-4 w-4 text-red-600" />
      case 'paused':
        return <Pause className="h-4 w-4 text-yellow-600" />
      case 'cancelled':
        return <X className="h-4 w-4 text-gray-600" />
      default:
        return <Clock className="h-4 w-4 text-gray-600" />
    }
  }

  const getStatusColor = (status: DownloadItem['status']) => {
    switch (status) {
      case 'completed': return 'bg-green-100 text-green-800'
      case 'downloading': return 'bg-blue-100 text-blue-800'
      case 'failed': return 'bg-red-100 text-red-800'
      case 'paused': return 'bg-yellow-100 text-yellow-800'
      case 'cancelled': return 'bg-gray-100 text-gray-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  const formatSpeed = (bytesPerSecond?: number) => {
    if (!bytesPerSecond) return ''
    if (bytesPerSecond < 1024) return `${bytesPerSecond} B/s`
    if (bytesPerSecond < 1024 * 1024) return `${(bytesPerSecond / 1024).toFixed(1)} KB/s`
    return `${(bytesPerSecond / (1024 * 1024)).toFixed(1)} MB/s`
  }

  const formatDuration = (start?: Date, end?: Date) => {
    if (!start) return ''
    const endTime = end || new Date()
    const duration = Math.round((endTime.getTime() - start.getTime()) / 1000)
    if (duration < 60) return `${duration}s`
    return `${Math.floor(duration / 60)}m ${duration % 60}s`
  }

  const getFileIcon = (mimeType?: string) => {
    if (!mimeType) return FileText
    if (mimeType.includes('zip') || mimeType.includes('archive')) return Archive
    if (mimeType.includes('application')) return Package
    return FileText
  }

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <FolderDown className="h-5 w-5" />
            <span>Download Manager</span>
          </CardTitle>

          <div className="flex items-center space-x-2">
            <Button
              size="sm"
              variant="outline"
              onClick={handleClearCompleted}
              disabled={stats.completed === 0}
            >
              Clear Completed
            </Button>

            <Button
              size="sm"
              variant="outline"
              onClick={handleClearFailed}
              disabled={stats.failed === 0}
            >
              Clear Failed
            </Button>
          </div>
        </div>

        {/* Statistics */}
        <div className="flex items-center space-x-4 text-sm">
          <Badge variant="secondary">
            Total: {stats.total}
          </Badge>
          <Badge variant="outline" className="text-blue-600">
            Active: {stats.active}
          </Badge>
          <Badge variant="outline" className="text-green-600">
            Completed: {stats.completed}
          </Badge>
          <Badge variant="outline" className="text-red-600">
            Failed: {stats.failed}
          </Badge>
        </div>

        {/* Filter tabs */}
        <div className="flex space-x-1 bg-gray-100 rounded-lg p-1">
          {(['all', 'active', 'completed', 'failed'] as const).map(filterType => (
            <Button
              key={filterType}
              size="sm"
              variant={filter === filterType ? 'default' : 'ghost'}
              onClick={() => setFilter(filterType)}
              className="capitalize"
            >
              {filterType}
            </Button>
          ))}
        </div>
      </CardHeader>

      <CardContent>
        <div className="space-y-3 max-h-96 overflow-y-auto">
          {filteredDownloads.length === 0 ? (
            <div className="text-center py-8 text-gray-500">
              <Download className="h-12 w-12 mx-auto mb-4" />
              <p className="text-lg font-medium">No downloads</p>
              <p className="text-sm">
                {filter === 'all'
                  ? 'No downloads in queue'
                  : `No ${filter} downloads`
                }
              </p>
            </div>
          ) : (
            filteredDownloads.map(download => {
              const FileIcon = getFileIcon(download.file.mimeType)
              const canPause = download.status === 'downloading'
              const canResume = download.status === 'paused'
              const canCancel = ['pending', 'downloading', 'paused'].includes(download.status)
              const canRetry = download.status === 'failed'
              const canRemove = ['completed', 'failed', 'cancelled'].includes(download.status)

              return (
                <div
                  key={download.id}
                  className="border rounded-lg p-4 space-y-3"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex items-start space-x-3 flex-1 min-w-0">
                      <FileIcon className="h-5 w-5 text-gray-500 mt-0.5" />

                      <div className="flex-1 min-w-0">
                        <div className="flex items-center space-x-2 mb-1">
                          <span className="font-medium text-gray-900 truncate">
                            {download.file.name}
                          </span>
                          {getStatusIcon(download.status)}
                          <Badge
                            variant="secondary"
                            className={cn("text-xs", getStatusColor(download.status))}
                          >
                            {download.status}
                          </Badge>
                        </div>

                        <div className="text-sm text-gray-500 mb-2">
                          {download.file.path}
                        </div>

                        {/* Progress bar */}
                        {download.status !== 'pending' && (
                          <div className="space-y-1">
                            <Progress
                              value={download.progress}
                              className="h-2"
                            />
                            <div className="flex items-center justify-between text-xs text-gray-500">
                              <span>
                                {formatFileSize(download.downloadedBytes)} / {formatFileSize(download.totalBytes)}
                                {download.speed && ` (${formatSpeed(download.speed)})`}
                              </span>
                              <span>{download.progress.toFixed(1)}%</span>
                            </div>
                          </div>
                        )}

                        {/* Error message */}
                        {download.error && (
                          <div className="text-sm text-red-600 bg-red-50 rounded px-2 py-1 mt-2">
                            {download.error}
                          </div>
                        )}

                        {/* Duration */}
                        {download.startTime && (
                          <div className="text-xs text-gray-500 mt-1">
                            Duration: {formatDuration(download.startTime, download.endTime)}
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Action buttons */}
                    <div className="flex items-center space-x-1 ml-4">
                      {canPause && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleAction(download.id, 'pause')}
                          className="h-8 w-8 p-0"
                        >
                          <Pause className="h-4 w-4" />
                        </Button>
                      )}

                      {canResume && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleAction(download.id, 'resume')}
                          className="h-8 w-8 p-0"
                        >
                          <Play className="h-4 w-4" />
                        </Button>
                      )}

                      {canCancel && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleAction(download.id, 'cancel')}
                          className="h-8 w-8 p-0 text-red-600 hover:text-red-700"
                        >
                          <X className="h-4 w-4" />
                        </Button>
                      )}

                      {canRetry && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleAction(download.id, 'retry')}
                          className="h-8 w-8 p-0"
                        >
                          <RotateCcw className="h-4 w-4" />
                        </Button>
                      )}

                      {canRemove && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleAction(download.id, 'remove')}
                          className="h-8 w-8 p-0 text-gray-600 hover:text-gray-700"
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      )}

                      {download.status === 'completed' && download.downloadUrl && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            // Open download in new tab
                            window.open(download.downloadUrl, '_blank')
                          }}
                        >
                          Open
                        </Button>
                      )}
                    </div>
                  </div>
                </div>
              )
            })
          )}
        </div>
      </CardContent>
    </Card>
  )
}