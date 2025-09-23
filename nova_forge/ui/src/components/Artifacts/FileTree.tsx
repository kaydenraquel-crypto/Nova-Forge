"use client"

import React, { useState, useCallback, useMemo } from 'react'
import {
  ChevronRight,
  ChevronDown,
  File,
  Folder,
  FolderOpen,
  Image,
  FileText,
  Code,
  Database,
  Archive,
  Video,
  Music,
  Download,
  Eye,
  Trash2,
  MoreHorizontal
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { cn } from '@/lib/utils'
import { ArtifactFile } from './ArtifactBrowser'

interface FileTreeProps {
  files: ArtifactFile[]
  viewMode: 'tree' | 'list'
  onFileSelect?: (file: ArtifactFile) => void
  onFileAction?: (file: ArtifactFile, action: string) => void
  selectedFile?: ArtifactFile
  allowDelete?: boolean
  formatFileSize: (bytes?: number) => string
  formatDate: (dateString: string) => string
  className?: string
}

interface FileTreeNodeProps {
  file: ArtifactFile
  level: number
  isExpanded: boolean
  onToggle: (fileId: string) => void
  onFileSelect?: (file: ArtifactFile) => void
  onFileAction?: (file: ArtifactFile, action: string) => void
  selectedFile?: ArtifactFile
  allowDelete?: boolean
  formatFileSize: (bytes?: number) => string
  formatDate: (dateString: string) => string
}

function getFileIcon(file: ArtifactFile) {
  if (file.type === 'directory') {
    return file.children?.length ? FolderOpen : Folder
  }

  const extension = file.name.split('.').pop()?.toLowerCase()
  const mimeType = file.mimeType?.toLowerCase()

  // Image files
  if (mimeType?.startsWith('image/') || ['jpg', 'jpeg', 'png', 'gif', 'svg', 'webp', 'bmp'].includes(extension || '')) {
    return Image
  }

  // Video files
  if (mimeType?.startsWith('video/') || ['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm'].includes(extension || '')) {
    return Video
  }

  // Audio files
  if (mimeType?.startsWith('audio/') || ['mp3', 'wav', 'flac', 'aac', 'ogg'].includes(extension || '')) {
    return Music
  }

  // Code files
  if (['js', 'ts', 'jsx', 'tsx', 'py', 'java', 'cpp', 'c', 'cs', 'php', 'rb', 'go', 'rs', 'swift'].includes(extension || '')) {
    return Code
  }

  // Archive files
  if (['zip', 'rar', '7z', 'tar', 'gz', 'bz2'].includes(extension || '')) {
    return Archive
  }

  // Database files
  if (['sql', 'db', 'sqlite', 'mdb'].includes(extension || '')) {
    return Database
  }

  // Text files
  if (mimeType?.startsWith('text/') || ['txt', 'md', 'json', 'xml', 'yaml', 'yml', 'csv'].includes(extension || '')) {
    return FileText
  }

  return File
}

function getFileTypeColor(file: ArtifactFile): string {
  if (file.type === 'directory') return 'text-blue-600'

  const extension = file.name.split('.').pop()?.toLowerCase()
  const mimeType = file.mimeType?.toLowerCase()

  if (mimeType?.startsWith('image/') || ['jpg', 'jpeg', 'png', 'gif', 'svg'].includes(extension || '')) {
    return 'text-green-600'
  }
  if (mimeType?.startsWith('video/')) return 'text-purple-600'
  if (mimeType?.startsWith('audio/')) return 'text-pink-600'
  if (['js', 'ts', 'jsx', 'tsx', 'py', 'java'].includes(extension || '')) return 'text-yellow-600'
  if (['zip', 'rar', '7z', 'tar'].includes(extension || '')) return 'text-orange-600'

  return 'text-gray-600'
}

function FileTreeNode({
  file,
  level,
  isExpanded,
  onToggle,
  onFileSelect,
  onFileAction,
  selectedFile,
  allowDelete,
  formatFileSize,
  formatDate
}: FileTreeNodeProps) {
  const FileIcon = getFileIcon(file)
  const isSelected = selectedFile?.id === file.id
  const hasChildren = file.children && file.children.length > 0
  const iconColor = getFileTypeColor(file)

  const handleClick = useCallback(() => {
    if (file.type === 'directory') {
      onToggle(file.id)
    } else {
      onFileSelect?.(file)
    }
  }, [file, onToggle, onFileSelect])

  const handleAction = useCallback((action: string) => {
    onFileAction?.(file, action)
  }, [file, onFileAction])

  return (
    <>
      <div
        className={cn(
          "flex items-center py-1 px-2 hover:bg-gray-50 cursor-pointer rounded-md group",
          isSelected && "bg-blue-50 border border-blue-200",
          level > 0 && "ml-4"
        )}
        style={{ paddingLeft: `${level * 20 + 8}px` }}
        onClick={handleClick}
      >
        {/* Expand/collapse icon for directories */}
        {file.type === 'directory' ? (
          <button
            className="mr-1 p-0.5 hover:bg-gray-200 rounded"
            onClick={(e) => {
              e.stopPropagation()
              onToggle(file.id)
            }}
          >
            {isExpanded ? (
              <ChevronDown className="h-4 w-4" />
            ) : (
              <ChevronRight className="h-4 w-4" />
            )}
          </button>
        ) : (
          <span className="w-5 mr-1" />
        )}

        {/* File/folder icon */}
        <FileIcon className={cn("h-4 w-4 mr-2", iconColor)} />

        {/* File name */}
        <span className="flex-1 text-sm font-medium text-gray-900 truncate">
          {file.name}
        </span>

        {/* File metadata */}
        <div className="flex items-center space-x-2 text-xs text-gray-500">
          {file.tags.length > 0 && (
            <div className="flex space-x-1">
              {file.tags.slice(0, 2).map(tag => (
                <Badge key={tag} variant="secondary" className="text-xs px-1 py-0">
                  {tag}
                </Badge>
              ))}
              {file.tags.length > 2 && (
                <Badge variant="secondary" className="text-xs px-1 py-0">
                  +{file.tags.length - 2}
                </Badge>
              )}
            </div>
          )}

          {file.type === 'file' && file.size && (
            <span className="hidden sm:inline">{formatFileSize(file.size)}</span>
          )}

          <span className="hidden md:inline">{formatDate(file.lastModified)}</span>

          {/* Action menu */}
          <div className="opacity-0 group-hover:opacity-100 transition-opacity">
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button size="sm" variant="ghost" className="h-6 w-6 p-0">
                  <MoreHorizontal className="h-3 w-3" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem onClick={() => handleAction('select')}>
                  <Eye className="h-4 w-4 mr-2" />
                  View
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => handleAction('download')}>
                  <Download className="h-4 w-4 mr-2" />
                  Download
                </DropdownMenuItem>
                {allowDelete && (
                  <DropdownMenuItem
                    onClick={() => handleAction('delete')}
                    className="text-red-600"
                  >
                    <Trash2 className="h-4 w-4 mr-2" />
                    Delete
                  </DropdownMenuItem>
                )}
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </div>

      {/* Render children if expanded */}
      {file.type === 'directory' && isExpanded && hasChildren && (
        <div>
          {file.children!.map(child => (
            <FileTreeNode
              key={child.id}
              file={child}
              level={level + 1}
              isExpanded={isExpanded}
              onToggle={onToggle}
              onFileSelect={onFileSelect}
              onFileAction={onFileAction}
              selectedFile={selectedFile}
              allowDelete={allowDelete}
              formatFileSize={formatFileSize}
              formatDate={formatDate}
            />
          ))}
        </div>
      )}
    </>
  )
}

function FileListView({
  files,
  onFileSelect,
  onFileAction,
  selectedFile,
  allowDelete,
  formatFileSize,
  formatDate
}: Omit<FileTreeProps, 'viewMode'>) {
  return (
    <div className="space-y-1">
      {files.map(file => {
        const FileIcon = getFileIcon(file)
        const iconColor = getFileTypeColor(file)
        const isSelected = selectedFile?.id === file.id

        return (
          <div
            key={file.id}
            className={cn(
              "flex items-center py-3 px-4 hover:bg-gray-50 cursor-pointer rounded-md group border-b border-gray-100",
              isSelected && "bg-blue-50 border-blue-200"
            )}
            onClick={() => file.type === 'file' && onFileSelect?.(file)}
          >
            <FileIcon className={cn("h-5 w-5 mr-3", iconColor)} />

            <div className="flex-1 min-w-0">
              <div className="flex items-center space-x-2">
                <span className="font-medium text-gray-900 truncate">{file.name}</span>
                {file.tags.length > 0 && (
                  <div className="flex space-x-1">
                    {file.tags.slice(0, 3).map(tag => (
                      <Badge key={tag} variant="secondary" className="text-xs">
                        {tag}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>

              <div className="flex items-center space-x-4 text-sm text-gray-500 mt-1">
                <span>{file.path}</span>
                {file.description && (
                  <span className="truncate">{file.description}</span>
                )}
              </div>
            </div>

            <div className="flex items-center space-x-4 text-sm text-gray-500">
              {file.author && (
                <span className="hidden lg:inline">{file.author}</span>
              )}

              {file.type === 'file' && file.size && (
                <span className="hidden md:inline">{formatFileSize(file.size)}</span>
              )}

              <span className="hidden sm:inline">{formatDate(file.lastModified)}</span>

              <Badge variant="outline" className="text-xs">
                v{file.version}
              </Badge>

              {/* Action buttons */}
              <div className="flex items-center space-x-1 opacity-0 group-hover:opacity-100 transition-opacity">
                <Button
                  size="sm"
                  variant="ghost"
                  className="h-8 w-8 p-0"
                  onClick={(e) => {
                    e.stopPropagation()
                    onFileAction?.(file, 'select')
                  }}
                >
                  <Eye className="h-4 w-4" />
                </Button>

                <Button
                  size="sm"
                  variant="ghost"
                  className="h-8 w-8 p-0"
                  onClick={(e) => {
                    e.stopPropagation()
                    onFileAction?.(file, 'download')
                  }}
                >
                  <Download className="h-4 w-4" />
                </Button>

                {allowDelete && (
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-8 w-8 p-0 text-red-600 hover:text-red-700"
                    onClick={(e) => {
                      e.stopPropagation()
                      onFileAction?.(file, 'delete')
                    }}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                )}
              </div>
            </div>
          </div>
        )
      })}
    </div>
  )
}

export function FileTree(props: FileTreeProps) {
  const [expandedNodes, setExpandedNodes] = useState<Set<string>>(new Set())

  const handleToggle = useCallback((fileId: string) => {
    setExpandedNodes(prev => {
      const newSet = new Set(prev)
      if (newSet.has(fileId)) {
        newSet.delete(fileId)
      } else {
        newSet.add(fileId)
      }
      return newSet
    })
  }, [])

  // Convert flat file list to tree structure
  const fileTree = useMemo(() => {
    const fileMap = new Map<string, ArtifactFile>()
    const rootFiles: ArtifactFile[] = []

    // First pass: create map of all files
    props.files.forEach(file => {
      fileMap.set(file.id, { ...file, children: [] })
    })

    // Second pass: build tree structure
    props.files.forEach(file => {
      const fileNode = fileMap.get(file.id)!

      if (file.parent && fileMap.has(file.parent)) {
        const parent = fileMap.get(file.parent)!
        parent.children = parent.children || []
        parent.children.push(fileNode)
      } else {
        rootFiles.push(fileNode)
      }
    })

    return rootFiles
  }, [props.files])

  if (props.viewMode === 'list') {
    return <FileListView {...props} />
  }

  return (
    <div className="space-y-1">
      {fileTree.map(file => (
        <FileTreeNode
          key={file.id}
          file={file}
          level={0}
          isExpanded={expandedNodes.has(file.id)}
          onToggle={handleToggle}
          onFileSelect={props.onFileSelect}
          onFileAction={props.onFileAction}
          selectedFile={props.selectedFile}
          allowDelete={props.allowDelete}
          formatFileSize={props.formatFileSize}
          formatDate={props.formatDate}
        />
      ))}
    </div>
  )
}