/**
 * Version comparison utilities for artifact versioning
 */

export interface SemanticVersion {
  major: number
  minor: number
  patch: number
  prerelease?: string
  build?: string
}

export interface VersionComparisonResult {
  result: -1 | 0 | 1 // -1: v1 < v2, 0: v1 === v2, 1: v1 > v2
  difference: {
    major: number
    minor: number
    patch: number
  }
  isBreaking: boolean
  isFeature: boolean
  isBugfix: boolean
  isPrerelease: boolean
}

export interface VersionRange {
  min: string
  max: string
  includeMin: boolean
  includeMax: boolean
}

/**
 * Parse semantic version string
 */
export function parseSemanticVersion(version: string): SemanticVersion | null {
  // Remove 'v' prefix if present
  const cleanVersion = version.replace(/^v/, '')

  // Semantic version regex pattern
  const pattern = /^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$/

  const match = cleanVersion.match(pattern)
  if (!match) return null

  return {
    major: parseInt(match[1], 10),
    minor: parseInt(match[2], 10),
    patch: parseInt(match[3], 10),
    prerelease: match[4],
    build: match[5]
  }
}

/**
 * Compare two semantic versions
 */
export function compareSemanticVersions(v1: string, v2: string): VersionComparisonResult {
  const version1 = parseSemanticVersion(v1)
  const version2 = parseSemanticVersion(v2)

  if (!version1 || !version2) {
    // Fall back to string comparison for non-semantic versions
    return {
      result: v1.localeCompare(v2, undefined, { numeric: true }) as -1 | 0 | 1,
      difference: { major: 0, minor: 0, patch: 0 },
      isBreaking: false,
      isFeature: false,
      isBugfix: false,
      isPrerelease: false
    }
  }

  // Compare major, minor, patch
  let result: -1 | 0 | 1 = 0

  if (version1.major !== version2.major) {
    result = version1.major > version2.major ? 1 : -1
  } else if (version1.minor !== version2.minor) {
    result = version1.minor > version2.minor ? 1 : -1
  } else if (version1.patch !== version2.patch) {
    result = version1.patch > version2.patch ? 1 : -1
  } else {
    // Same version numbers, compare prerelease
    if (version1.prerelease && !version2.prerelease) {
      result = -1 // Prerelease is less than release
    } else if (!version1.prerelease && version2.prerelease) {
      result = 1 // Release is greater than prerelease
    } else if (version1.prerelease && version2.prerelease) {
      result = version1.prerelease.localeCompare(version2.prerelease) as -1 | 0 | 1
    }
  }

  const difference = {
    major: Math.abs(version1.major - version2.major),
    minor: Math.abs(version1.minor - version2.minor),
    patch: Math.abs(version1.patch - version2.patch)
  }

  const isBreaking = difference.major > 0
  const isFeature = !isBreaking && difference.minor > 0
  const isBugfix = !isBreaking && !isFeature && difference.patch > 0
  const isPrerelease = !!(version1.prerelease || version2.prerelease)

  return {
    result,
    difference,
    isBreaking,
    isFeature,
    isBugfix,
    isPrerelease
  }
}

/**
 * Sort versions in ascending or descending order
 */
export function sortVersions(versions: string[], descending = false): string[] {
  return versions.sort((a, b) => {
    const comparison = compareSemanticVersions(a, b)
    return descending ? -comparison.result : comparison.result
  })
}

/**
 * Get the latest version from a list
 */
export function getLatestVersion(versions: string[]): string | null {
  if (versions.length === 0) return null
  const sorted = sortVersions(versions, true)
  return sorted[0]
}

/**
 * Check if version satisfies a range
 */
export function satisfiesRange(version: string, range: VersionRange): boolean {
  const comparison1 = compareSemanticVersions(version, range.min)
  const comparison2 = compareSemanticVersions(version, range.max)

  const minCheck = range.includeMin
    ? comparison1.result >= 0
    : comparison1.result > 0

  const maxCheck = range.includeMax
    ? comparison2.result <= 0
    : comparison2.result < 0

  return minCheck && maxCheck
}

/**
 * Parse version range string (e.g., ">=1.0.0 <2.0.0")
 */
export function parseVersionRange(rangeStr: string): VersionRange | null {
  // Simple range parsing - supports >=, <=, >, <, =
  const operators = ['>=', '<=', '>', '<', '=']
  const constraints: Array<{ operator: string; version: string }> = []

  let remaining = rangeStr.trim()

  while (remaining) {
    let found = false
    for (const op of operators) {
      if (remaining.startsWith(op)) {
        const rest = remaining.slice(op.length).trim()
        const spaceIndex = rest.indexOf(' ')
        const version = spaceIndex === -1 ? rest : rest.slice(0, spaceIndex)

        constraints.push({ operator: op, version })
        remaining = spaceIndex === -1 ? '' : rest.slice(spaceIndex).trim()
        found = true
        break
      }
    }

    if (!found) break
  }

  if (constraints.length === 0) return null

  // Convert constraints to min/max range
  let min = '0.0.0'
  let max = '999.999.999'
  let includeMin = true
  let includeMax = true

  for (const constraint of constraints) {
    switch (constraint.operator) {
      case '>=':
        min = constraint.version
        includeMin = true
        break
      case '>':
        min = constraint.version
        includeMin = false
        break
      case '<=':
        max = constraint.version
        includeMax = true
        break
      case '<':
        max = constraint.version
        includeMax = false
        break
      case '=':
        min = max = constraint.version
        includeMin = includeMax = true
        break
    }
  }

  return { min, max, includeMin, includeMax }
}

/**
 * Generate version suggestions for next release
 */
export function getNextVersionSuggestions(currentVersion: string): {
  patch: string
  minor: string
  major: string
  prerelease: string
} {
  const version = parseSemanticVersion(currentVersion)

  if (!version) {
    return {
      patch: currentVersion,
      minor: currentVersion,
      major: currentVersion,
      prerelease: currentVersion
    }
  }

  const patch = `${version.major}.${version.minor}.${version.patch + 1}`
  const minor = `${version.major}.${version.minor + 1}.0`
  const major = `${version.major + 1}.0.0`
  const prerelease = version.prerelease
    ? `${version.major}.${version.minor}.${version.patch}` // Remove prerelease
    : `${version.major}.${version.minor}.${version.patch + 1}-alpha.1`

  return { patch, minor, major, prerelease }
}

/**
 * Check if version is valid semantic version
 */
export function isValidSemanticVersion(version: string): boolean {
  return parseSemanticVersion(version) !== null
}

/**
 * Normalize version string (add missing parts)
 */
export function normalizeVersion(version: string): string {
  const cleaned = version.replace(/^v/, '')
  const parts = cleaned.split('.')

  // Ensure we have at least major.minor.patch
  while (parts.length < 3) {
    parts.push('0')
  }

  // Take only first 3 parts for basic version
  const basicVersion = parts.slice(0, 3).join('.')

  // Add prerelease and build if they exist in original
  const prereleaseMatch = cleaned.match(/-([^+]+)/)
  const buildMatch = cleaned.match(/\+(.+)$/)

  let result = basicVersion
  if (prereleaseMatch) result += `-${prereleaseMatch[1]}`
  if (buildMatch) result += `+${buildMatch[1]}`

  return result
}

/**
 * Get version changelog type
 */
export function getChangelogType(oldVersion: string, newVersion: string): {
  type: 'major' | 'minor' | 'patch' | 'prerelease' | 'unknown'
  description: string
} {
  const comparison = compareSemanticVersions(oldVersion, newVersion)

  if (comparison.isBreaking) {
    return {
      type: 'major',
      description: 'Breaking changes - may require code updates'
    }
  }

  if (comparison.isFeature) {
    return {
      type: 'minor',
      description: 'New features - backward compatible'
    }
  }

  if (comparison.isBugfix) {
    return {
      type: 'patch',
      description: 'Bug fixes - backward compatible'
    }
  }

  if (comparison.isPrerelease) {
    return {
      type: 'prerelease',
      description: 'Pre-release version - may be unstable'
    }
  }

  return {
    type: 'unknown',
    description: 'Unknown change type'
  }
}

/**
 * Filter versions by type
 */
export function filterVersionsByType(
  versions: string[],
  type: 'stable' | 'prerelease' | 'all' = 'all'
): string[] {
  if (type === 'all') return versions

  return versions.filter(version => {
    const parsed = parseSemanticVersion(version)
    if (!parsed) return type === 'stable' // Treat unparseable as stable

    const isPrerelease = !!parsed.prerelease
    return type === 'prerelease' ? isPrerelease : !isPrerelease
  })
}

/**
 * Get version statistics
 */
export function getVersionStatistics(versions: string[]): {
  total: number
  stable: number
  prerelease: number
  latest: string | null
  latestStable: string | null
  averageTimespan?: number // In days, if timestamps provided
} {
  const stable = filterVersionsByType(versions, 'stable')
  const prerelease = filterVersionsByType(versions, 'prerelease')

  return {
    total: versions.length,
    stable: stable.length,
    prerelease: prerelease.length,
    latest: getLatestVersion(versions),
    latestStable: getLatestVersion(stable)
  }
}

/**
 * Create version tree for visualization
 */
export interface VersionNode {
  version: string
  children: VersionNode[]
  type: 'major' | 'minor' | 'patch' | 'prerelease'
  isStable: boolean
  level: number
}

export function createVersionTree(versions: string[]): VersionNode[] {
  const sortedVersions = sortVersions(versions, false)
  const tree: VersionNode[] = []
  const nodeMap = new Map<string, VersionNode>()

  for (const version of sortedVersions) {
    const parsed = parseSemanticVersion(version)
    if (!parsed) continue

    const majorKey = `${parsed.major}`
    const minorKey = `${parsed.major}.${parsed.minor}`

    // Create major node if it doesn't exist
    if (!nodeMap.has(majorKey)) {
      const majorNode: VersionNode = {
        version: majorKey,
        children: [],
        type: 'major',
        isStable: true,
        level: 0
      }
      nodeMap.set(majorKey, majorNode)
      tree.push(majorNode)
    }

    // Create minor node if it doesn't exist
    if (!nodeMap.has(minorKey)) {
      const minorNode: VersionNode = {
        version: minorKey,
        children: [],
        type: 'minor',
        isStable: true,
        level: 1
      }
      nodeMap.set(minorKey, minorNode)
      nodeMap.get(majorKey)!.children.push(minorNode)
    }

    // Create patch node
    const patchNode: VersionNode = {
      version,
      children: [],
      type: parsed.prerelease ? 'prerelease' : 'patch',
      isStable: !parsed.prerelease,
      level: 2
    }
    nodeMap.get(minorKey)!.children.push(patchNode)
  }

  return tree
}