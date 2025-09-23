/**
 * Diff rendering utilities for comparing file versions
 */

export interface DiffLine {
  lineNumber?: number
  oldLineNumber?: number
  newLineNumber?: number
  type: 'added' | 'removed' | 'unchanged' | 'modified' | 'context'
  oldContent?: string
  newContent?: string
  content: string
  isWordDiff?: boolean
}

export interface DiffChunk {
  oldStart: number
  oldLines: number
  newStart: number
  newLines: number
  header: string
  lines: DiffLine[]
}

export interface DiffStats {
  additions: number
  deletions: number
  modifications: number
  totalLines: number
  changedLines: number
}

export interface ProcessedDiff {
  chunks: DiffChunk[]
  stats: DiffStats
  isBinary?: boolean
  isRenamed?: boolean
  oldPath?: string
  newPath?: string
}

export interface DiffOptions {
  context?: number
  ignoreWhitespace?: boolean
  ignoreCase?: boolean
  wordDiff?: boolean
  algorithm?: 'myers' | 'patience' | 'histogram'
}

/**
 * Simple Myers diff algorithm implementation
 */
function calculateDiff(oldLines: string[], newLines: string[], options: DiffOptions = {}): DiffLine[] {
  const { ignoreWhitespace = false, ignoreCase = false } = options

  const normalize = (line: string) => {
    let normalized = line
    if (ignoreCase) normalized = normalized.toLowerCase()
    if (ignoreWhitespace) normalized = normalized.replace(/\s+/g, ' ').trim()
    return normalized
  }

  const lines: DiffLine[] = []
  let oldIndex = 0
  let newIndex = 0

  // Simple diff algorithm for demonstration
  while (oldIndex < oldLines.length || newIndex < newLines.length) {
    const oldLine = oldLines[oldIndex]
    const newLine = newLines[newIndex]

    if (oldIndex >= oldLines.length) {
      // Only new lines remaining
      lines.push({
        lineNumber: newIndex + 1,
        newLineNumber: newIndex + 1,
        type: 'added',
        content: newLine,
        newContent: newLine
      })
      newIndex++
    } else if (newIndex >= newLines.length) {
      // Only old lines remaining
      lines.push({
        lineNumber: oldIndex + 1,
        oldLineNumber: oldIndex + 1,
        type: 'removed',
        content: oldLine,
        oldContent: oldLine
      })
      oldIndex++
    } else if (normalize(oldLine) === normalize(newLine)) {
      // Lines are the same
      lines.push({
        lineNumber: Math.max(oldIndex, newIndex) + 1,
        oldLineNumber: oldIndex + 1,
        newLineNumber: newIndex + 1,
        type: 'unchanged',
        content: newLine,
        oldContent: oldLine,
        newContent: newLine
      })
      oldIndex++
      newIndex++
    } else {
      // Lines are different - check if we can find a match ahead
      let foundMatch = false
      const lookAhead = 5

      for (let i = 1; i <= lookAhead && !foundMatch; i++) {
        // Check if current old line matches a future new line
        if (newIndex + i < newLines.length && normalize(oldLine) === normalize(newLines[newIndex + i])) {
          // Insert added lines
          for (let j = 0; j < i; j++) {
            lines.push({
              lineNumber: newIndex + j + 1,
              newLineNumber: newIndex + j + 1,
              type: 'added',
              content: newLines[newIndex + j],
              newContent: newLines[newIndex + j]
            })
          }
          newIndex += i
          foundMatch = true
        }
        // Check if current new line matches a future old line
        else if (oldIndex + i < oldLines.length && normalize(newLine) === normalize(oldLines[oldIndex + i])) {
          // Insert removed lines
          for (let j = 0; j < i; j++) {
            lines.push({
              lineNumber: oldIndex + j + 1,
              oldLineNumber: oldIndex + j + 1,
              type: 'removed',
              content: oldLines[oldIndex + j],
              oldContent: oldLines[oldIndex + j]
            })
          }
          oldIndex += i
          foundMatch = true
        }
      }

      if (!foundMatch) {
        // No match found, treat as modification
        lines.push({
          lineNumber: Math.max(oldIndex, newIndex) + 1,
          oldLineNumber: oldIndex + 1,
          newLineNumber: newIndex + 1,
          type: 'modified',
          content: newLine,
          oldContent: oldLine,
          newContent: newLine
        })
        oldIndex++
        newIndex++
      }
    }
  }

  return lines
}

/**
 * Create diff chunks with context lines
 */
function createChunks(lines: DiffLine[], context: number = 3): DiffChunk[] {
  if (lines.length === 0) return []

  const chunks: DiffChunk[] = []
  let currentChunk: DiffLine[] = []
  let chunkStart = 0
  let lastChangeIndex = -1

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const isChanged = line.type !== 'unchanged'

    if (isChanged) {
      // Include context before change if this is a new chunk
      if (currentChunk.length === 0) {
        const contextStart = Math.max(0, i - context)
        chunkStart = contextStart
        for (let j = contextStart; j < i; j++) {
          currentChunk.push({ ...lines[j], type: 'context' as const })
        }
      }

      currentChunk.push(line)
      lastChangeIndex = i
    } else {
      // Unchanged line
      if (currentChunk.length > 0) {
        // Check if we should include this line in current chunk or start new one
        const distanceFromLastChange = i - lastChangeIndex

        if (distanceFromLastChange <= context * 2) {
          // Include in current chunk
          currentChunk.push({ ...line, type: 'context' as const })
        } else {
          // Add context after last change and finalize chunk
          const contextEnd = Math.min(lastChangeIndex + context + 1, i)
          for (let j = lastChangeIndex + 1; j < contextEnd; j++) {
            if (j < lines.length) {
              currentChunk.push({ ...lines[j], type: 'context' as const })
            }
          }

          // Create chunk
          const oldStart = Math.min(...currentChunk.map(l => l.oldLineNumber || 0).filter(n => n > 0))
          const newStart = Math.min(...currentChunk.map(l => l.newLineNumber || 0).filter(n => n > 0))
          const oldLines = currentChunk.filter(l => l.oldLineNumber).length
          const newLines = currentChunk.filter(l => l.newLineNumber).length

          chunks.push({
            oldStart,
            oldLines,
            newStart,
            newLines,
            header: `@@ -${oldStart},${oldLines} +${newStart},${newLines} @@`,
            lines: currentChunk
          })

          currentChunk = []
        }
      }
    }
  }

  // Finalize last chunk if exists
  if (currentChunk.length > 0) {
    const contextEnd = Math.min(lastChangeIndex + context + 1, lines.length)
    for (let j = lastChangeIndex + 1; j < contextEnd; j++) {
      if (j < lines.length) {
        currentChunk.push({ ...lines[j], type: 'context' as const })
      }
    }

    const oldStart = Math.min(...currentChunk.map(l => l.oldLineNumber || 0).filter(n => n > 0))
    const newStart = Math.min(...currentChunk.map(l => l.newLineNumber || 0).filter(n => n > 0))
    const oldLines = currentChunk.filter(l => l.oldLineNumber).length
    const newLines = currentChunk.filter(l => l.newLineNumber).length

    chunks.push({
      oldStart,
      oldLines,
      newStart,
      newLines,
      header: `@@ -${oldStart},${oldLines} +${newStart},${newLines} @@`,
      lines: currentChunk
    })
  }

  return chunks
}

/**
 * Calculate diff statistics
 */
function calculateStats(lines: DiffLine[]): DiffStats {
  let additions = 0
  let deletions = 0
  let modifications = 0

  lines.forEach(line => {
    switch (line.type) {
      case 'added':
        additions++
        break
      case 'removed':
        deletions++
        break
      case 'modified':
        modifications++
        break
    }
  })

  return {
    additions,
    deletions,
    modifications,
    totalLines: lines.length,
    changedLines: additions + deletions + modifications
  }
}

/**
 * Main function to generate diff between two text contents
 */
export function generateDiff(
  oldContent: string,
  newContent: string,
  options: DiffOptions = {}
): ProcessedDiff {
  const oldLines = oldContent.split('\n')
  const newLines = newContent.split('\n')

  // Check if content is binary
  const isBinary = /[\x00-\x08\x0E-\x1F\x7F]/.test(oldContent) || /[\x00-\x08\x0E-\x1F\x7F]/.test(newContent)

  if (isBinary) {
    return {
      chunks: [],
      stats: {
        additions: 0,
        deletions: 0,
        modifications: 0,
        totalLines: 0,
        changedLines: 0
      },
      isBinary: true
    }
  }

  const lines = calculateDiff(oldLines, newLines, options)
  const chunks = createChunks(lines, options.context || 3)
  const stats = calculateStats(lines)

  return {
    chunks,
    stats,
    isBinary: false
  }
}

/**
 * Apply word-level diffing to a line
 */
export function generateWordDiff(oldText: string, newText: string): {
  oldWords: Array<{ text: string; type: 'unchanged' | 'removed' }>
  newWords: Array<{ text: string; type: 'unchanged' | 'added' }>
} {
  const oldWords = oldText.split(/(\s+)/)
  const newWords = newText.split(/(\s+)/)

  // Simple word diff - in a real implementation you'd use a more sophisticated algorithm
  const oldResult: Array<{ text: string; type: 'unchanged' | 'removed' }> = []
  const newResult: Array<{ text: string; type: 'unchanged' | 'added' }> = []

  let oldIndex = 0
  let newIndex = 0

  while (oldIndex < oldWords.length || newIndex < newWords.length) {
    const oldWord = oldWords[oldIndex]
    const newWord = newWords[newIndex]

    if (oldIndex >= oldWords.length) {
      newResult.push({ text: newWord, type: 'added' })
      newIndex++
    } else if (newIndex >= newWords.length) {
      oldResult.push({ text: oldWord, type: 'removed' })
      oldIndex++
    } else if (oldWord === newWord) {
      oldResult.push({ text: oldWord, type: 'unchanged' })
      newResult.push({ text: newWord, type: 'unchanged' })
      oldIndex++
      newIndex++
    } else {
      oldResult.push({ text: oldWord, type: 'removed' })
      newResult.push({ text: newWord, type: 'added' })
      oldIndex++
      newIndex++
    }
  }

  return { oldWords: oldResult, newWords: newResult }
}

/**
 * Parse unified diff format
 */
export function parseUnifiedDiff(diffText: string): ProcessedDiff {
  const lines = diffText.split('\n')
  const chunks: DiffChunk[] = []
  let currentChunk: DiffChunk | null = null

  let additions = 0
  let deletions = 0
  const modifications = 0

  for (const line of lines) {
    if (line.startsWith('@@')) {
      // Chunk header
      const match = line.match(/@@ -(\d+),?(\d*) \+(\d+),?(\d*) @@/)
      if (match) {
        if (currentChunk) chunks.push(currentChunk)

        currentChunk = {
          oldStart: parseInt(match[1]),
          oldLines: parseInt(match[2]) || 1,
          newStart: parseInt(match[3]),
          newLines: parseInt(match[4]) || 1,
          header: line,
          lines: []
        }
      }
    } else if (currentChunk) {
      const firstChar = line[0]
      const content = line.slice(1)

      switch (firstChar) {
        case '+':
          currentChunk.lines.push({
            type: 'added',
            content,
            newContent: content
          })
          additions++
          break
        case '-':
          currentChunk.lines.push({
            type: 'removed',
            content,
            oldContent: content
          })
          deletions++
          break
        case ' ':
        default:
          currentChunk.lines.push({
            type: 'unchanged',
            content,
            oldContent: content,
            newContent: content
          })
          break
      }
    }
  }

  if (currentChunk) chunks.push(currentChunk)

  return {
    chunks,
    stats: {
      additions,
      deletions,
      modifications,
      totalLines: chunks.reduce((sum, chunk) => sum + chunk.lines.length, 0),
      changedLines: additions + deletions + modifications
    }
  }
}

/**
 * Generate unified diff format from processed diff
 */
export function generateUnifiedDiff(diff: ProcessedDiff, oldPath: string, newPath: string): string {
  let result = `--- ${oldPath}\n+++ ${newPath}\n`

  for (const chunk of diff.chunks) {
    result += chunk.header + '\n'

    for (const line of chunk.lines) {
      switch (line.type) {
        case 'added':
          result += `+${line.content}\n`
          break
        case 'removed':
          result += `-${line.content}\n`
          break
        case 'unchanged':
        case 'context':
          result += ` ${line.content}\n`
          break
      }
    }
  }

  return result
}