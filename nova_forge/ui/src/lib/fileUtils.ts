/**
 * File utilities for artifact browser and file management
 */

export interface FileInfo {
  name: string
  extension: string
  size: number
  mimeType: string
  isText: boolean
  isBinary: boolean
  isImage: boolean
  isVideo: boolean
  isAudio: boolean
  isArchive: boolean
  isCode: boolean
}

export interface FileTreeNode {
  id: string
  name: string
  path: string
  type: 'file' | 'directory'
  size?: number
  lastModified: string
  children?: FileTreeNode[]
  parent?: string
  level: number
}

export interface SearchResult {
  file: FileTreeNode
  matches: Array<{
    line: number
    column: number
    content: string
    preview: string
  }>
  score: number
}

/**
 * Get file information from file name and content
 */
export function getFileInfo(fileName: string, content?: string): FileInfo {
  const extension = getFileExtension(fileName).toLowerCase()
  const mimeType = getMimeType(fileName)
  const size = content ? new Blob([content]).size : 0

  const isText = isTextFile(fileName, mimeType)
  const isBinary = !isText
  const isImage = isImageFile(mimeType, extension)
  const isVideo = isVideoFile(mimeType, extension)
  const isAudio = isAudioFile(mimeType, extension)
  const isArchive = isArchiveFile(mimeType, extension)
  const isCode = isCodeFile(extension)

  return {
    name: fileName,
    extension,
    size,
    mimeType,
    isText,
    isBinary,
    isImage,
    isVideo,
    isAudio,
    isArchive,
    isCode
  }
}

/**
 * Extract file extension from filename
 */
export function getFileExtension(fileName: string): string {
  const parts = fileName.split('.')
  return parts.length > 1 ? parts[parts.length - 1] : ''
}

/**
 * Get MIME type from file name
 */
export function getMimeType(fileName: string): string {
  const extension = getFileExtension(fileName).toLowerCase()

  const mimeTypes: Record<string, string> = {
    // Text files
    'txt': 'text/plain',
    'md': 'text/markdown',
    'json': 'application/json',
    'xml': 'application/xml',
    'yaml': 'application/x-yaml',
    'yml': 'application/x-yaml',
    'csv': 'text/csv',
    'log': 'text/plain',

    // Code files
    'js': 'application/javascript',
    'jsx': 'application/javascript',
    'ts': 'application/typescript',
    'tsx': 'application/typescript',
    'py': 'text/x-python',
    'java': 'text/x-java-source',
    'cpp': 'text/x-c++src',
    'c': 'text/x-csrc',
    'cs': 'text/x-csharp',
    'php': 'application/x-httpd-php',
    'rb': 'text/x-ruby',
    'go': 'text/x-go',
    'rs': 'text/x-rust',
    'swift': 'text/x-swift',
    'kt': 'text/x-kotlin',
    'scala': 'text/x-scala',
    'sh': 'application/x-sh',
    'ps1': 'application/x-powershell',
    'sql': 'application/sql',

    // Web files
    'html': 'text/html',
    'htm': 'text/html',
    'css': 'text/css',
    'scss': 'text/x-scss',
    'sass': 'text/x-sass',
    'less': 'text/x-less',

    // Config files
    'ini': 'text/plain',
    'conf': 'text/plain',
    'cfg': 'text/plain',
    'toml': 'application/toml',
    'dockerfile': 'text/plain',

    // Image files
    'jpg': 'image/jpeg',
    'jpeg': 'image/jpeg',
    'png': 'image/png',
    'gif': 'image/gif',
    'svg': 'image/svg+xml',
    'webp': 'image/webp',
    'bmp': 'image/bmp',
    'ico': 'image/x-icon',
    'tiff': 'image/tiff',
    'tif': 'image/tiff',

    // Video files
    'mp4': 'video/mp4',
    'avi': 'video/x-msvideo',
    'mov': 'video/quicktime',
    'wmv': 'video/x-ms-wmv',
    'flv': 'video/x-flv',
    'webm': 'video/webm',
    'mkv': 'video/x-matroska',

    // Audio files
    'mp3': 'audio/mpeg',
    'wav': 'audio/wav',
    'flac': 'audio/flac',
    'aac': 'audio/aac',
    'ogg': 'audio/ogg',
    'wma': 'audio/x-ms-wma',

    // Archive files
    'zip': 'application/zip',
    'rar': 'application/x-rar-compressed',
    '7z': 'application/x-7z-compressed',
    'tar': 'application/x-tar',
    'gz': 'application/gzip',
    'bz2': 'application/x-bzip2',
    'xz': 'application/x-xz',

    // Document files
    'pdf': 'application/pdf',
    'doc': 'application/msword',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'xls': 'application/vnd.ms-excel',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'ppt': 'application/vnd.ms-powerpoint',
    'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',

    // Other
    'exe': 'application/x-msdownload',
    'dmg': 'application/x-apple-diskimage',
    'deb': 'application/vnd.debian.binary-package',
    'rpm': 'application/x-rpm'
  }

  return mimeTypes[extension] || 'application/octet-stream'
}

/**
 * Check if file is a text file
 */
export function isTextFile(fileName: string, mimeType?: string): boolean {
  if (!mimeType) mimeType = getMimeType(fileName)

  return (
    mimeType.startsWith('text/') ||
    mimeType.includes('json') ||
    mimeType.includes('xml') ||
    mimeType.includes('yaml') ||
    mimeType.includes('javascript') ||
    mimeType.includes('typescript') ||
    mimeType.includes('python') ||
    mimeType.includes('java') ||
    mimeType.includes('sql') ||
    mimeType === 'application/x-sh'
  )
}

/**
 * Check if file is an image
 */
export function isImageFile(mimeType: string, extension?: string): boolean {
  return mimeType.startsWith('image/') ||
    ['jpg', 'jpeg', 'png', 'gif', 'svg', 'webp', 'bmp', 'ico'].includes(extension || '')
}

/**
 * Check if file is a video
 */
export function isVideoFile(mimeType: string, extension?: string): boolean {
  return mimeType.startsWith('video/') ||
    ['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm', 'mkv'].includes(extension || '')
}

/**
 * Check if file is audio
 */
export function isAudioFile(mimeType: string, extension?: string): boolean {
  return mimeType.startsWith('audio/') ||
    ['mp3', 'wav', 'flac', 'aac', 'ogg', 'wma'].includes(extension || '')
}

/**
 * Check if file is an archive
 */
export function isArchiveFile(mimeType: string, extension?: string): boolean {
  return mimeType.includes('zip') ||
    mimeType.includes('rar') ||
    mimeType.includes('tar') ||
    mimeType.includes('gzip') ||
    ['zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'xz'].includes(extension || '')
}

/**
 * Check if file is a code file
 */
export function isCodeFile(extension: string): boolean {
  const codeExtensions = [
    'js', 'jsx', 'ts', 'tsx', 'py', 'java', 'cpp', 'c', 'cs', 'php',
    'rb', 'go', 'rs', 'swift', 'kt', 'scala', 'sh', 'ps1', 'sql',
    'html', 'htm', 'css', 'scss', 'sass', 'less', 'vue', 'svelte'
  ]

  return codeExtensions.includes(extension.toLowerCase())
}

/**
 * Format file size in human readable format
 */
export function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 B'

  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))

  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`
}

/**
 * Convert flat file list to tree structure
 */
export function buildFileTree(files: Array<{
  id: string
  name: string
  path: string
  type: 'file' | 'directory'
  size?: number
  lastModified: string
  parent?: string
}>): FileTreeNode[] {
  const nodeMap = new Map<string, FileTreeNode>()
  const rootNodes: FileTreeNode[] = []

  // Create nodes
  files.forEach(file => {
    const pathParts = file.path.split('/').filter(p => p)
    const level = pathParts.length - 1

    const node: FileTreeNode = {
      id: file.id,
      name: file.name,
      path: file.path,
      type: file.type,
      size: file.size,
      lastModified: file.lastModified,
      level,
      children: file.type === 'directory' ? [] : undefined
    }

    nodeMap.set(file.id, node)
  })

  // Build tree structure
  files.forEach(file => {
    const node = nodeMap.get(file.id)!

    if (file.parent && nodeMap.has(file.parent)) {
      const parent = nodeMap.get(file.parent)!
      node.parent = file.parent
      parent.children = parent.children || []
      parent.children.push(node)
    } else {
      rootNodes.push(node)
    }
  })

  // Sort nodes
  const sortNodes = (nodes: FileTreeNode[]) => {
    nodes.sort((a, b) => {
      // Directories first, then files
      if (a.type !== b.type) {
        return a.type === 'directory' ? -1 : 1
      }
      // Then alphabetically
      return a.name.localeCompare(b.name)
    })

    nodes.forEach(node => {
      if (node.children) {
        sortNodes(node.children)
      }
    })
  }

  sortNodes(rootNodes)
  return rootNodes
}

/**
 * Search files by name, path, or content
 */
export function searchFiles(
  files: FileTreeNode[],
  query: string,
  options: {
    searchContent?: boolean
    caseSensitive?: boolean
    useRegex?: boolean
    includeHidden?: boolean
  } = {}
): SearchResult[] {
  const {
    searchContent = false,
    caseSensitive = false,
    useRegex = false,
    includeHidden = false
  } = options

  const results: SearchResult[] = []
  const searchTerm = caseSensitive ? query : query.toLowerCase()

  const searchFile = (file: FileTreeNode) => {
    // Skip hidden files if not included
    if (!includeHidden && file.name.startsWith('.')) {
      return
    }

    const fileName = caseSensitive ? file.name : file.name.toLowerCase()
    const filePath = caseSensitive ? file.path : file.path.toLowerCase()

    let score = 0
    const matches: SearchResult['matches'] = []

    // Search in file name
    if (useRegex) {
      try {
        const regex = new RegExp(query, caseSensitive ? 'g' : 'gi')
        if (regex.test(fileName)) score += 10
        if (regex.test(filePath)) score += 5
      } catch {
        // Invalid regex, fall back to simple search
        if (fileName.includes(searchTerm)) score += 10
        if (filePath.includes(searchTerm)) score += 5
      }
    } else {
      if (fileName.includes(searchTerm)) score += 10
      if (filePath.includes(searchTerm)) score += 5
    }

    // Search in content (mock implementation)
    if (searchContent && file.type === 'file' && score === 0) {
      // In a real implementation, you would fetch and search file content
      // This is a mock that randomly assigns content matches
      if (Math.random() > 0.7) {
        score += 3
        matches.push({
          line: Math.floor(Math.random() * 100) + 1,
          column: Math.floor(Math.random() * 50) + 1,
          content: `line containing "${query}"`,
          preview: `... some context around the ${query} match ...`
        })
      }
    }

    if (score > 0) {
      results.push({
        file,
        matches,
        score
      })
    }

    // Search in children
    if (file.children) {
      file.children.forEach(searchFile)
    }
  }

  files.forEach(searchFile)

  // Sort by score (highest first)
  return results.sort((a, b) => b.score - a.score)
}

/**
 * Get file content type for syntax highlighting
 */
export function getLanguageFromFile(fileName: string): string {
  const extension = getFileExtension(fileName).toLowerCase()

  const languageMap: Record<string, string> = {
    'js': 'javascript',
    'jsx': 'javascript',
    'ts': 'typescript',
    'tsx': 'typescript',
    'py': 'python',
    'java': 'java',
    'cpp': 'cpp',
    'c': 'c',
    'cs': 'csharp',
    'php': 'php',
    'rb': 'ruby',
    'go': 'go',
    'rs': 'rust',
    'swift': 'swift',
    'kt': 'kotlin',
    'scala': 'scala',
    'sh': 'bash',
    'ps1': 'powershell',
    'sql': 'sql',
    'html': 'html',
    'htm': 'html',
    'css': 'css',
    'scss': 'scss',
    'sass': 'sass',
    'less': 'less',
    'json': 'json',
    'xml': 'xml',
    'yaml': 'yaml',
    'yml': 'yaml',
    'md': 'markdown',
    'dockerfile': 'dockerfile',
    'ini': 'ini',
    'toml': 'toml'
  }

  return languageMap[extension] || 'text'
}

/**
 * Calculate content hash (simple implementation)
 */
export function calculateContentHash(content: string): string {
  let hash = 0
  for (let i = 0; i < content.length; i++) {
    const char = content.charCodeAt(i)
    hash = ((hash << 5) - hash) + char
    hash = hash & hash // Convert to 32-bit integer
  }
  return Math.abs(hash).toString(16)
}

/**
 * Generate file tree path breadcrumbs
 */
export function getPathBreadcrumbs(path: string): Array<{ name: string; path: string }> {
  const parts = path.split('/').filter(p => p)
  const breadcrumbs: Array<{ name: string; path: string }> = []

  let currentPath = ''
  for (const part of parts) {
    currentPath += '/' + part
    breadcrumbs.push({
      name: part,
      path: currentPath
    })
  }

  return breadcrumbs
}

/**
 * Validate file name
 */
export function validateFileName(name: string): { valid: boolean; error?: string } {
  if (!name.trim()) {
    return { valid: false, error: 'File name cannot be empty' }
  }

  if (name.length > 255) {
    return { valid: false, error: 'File name is too long (max 255 characters)' }
  }

  // Check for invalid characters
  const invalidChars = /[<>:"/\\|?*\x00-\x1f]/
  if (invalidChars.test(name)) {
    return { valid: false, error: 'File name contains invalid characters' }
  }

  // Check for reserved names (Windows)
  const reservedNames = ['CON', 'PRN', 'AUX', 'NUL', 'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9', 'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9']
  if (reservedNames.includes(name.toUpperCase())) {
    return { valid: false, error: 'File name is reserved' }
  }

  return { valid: true }
}