'use client'

import React, { useState, useMemo } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import {
  BarChart3,
  PieChart,
  TrendingUp,
  TrendingDown,
  FileText,
  Folder,
  Code,
  Target,
  Activity,
  Filter,
  Search,
  Download,
  RefreshCw,
  AlertTriangle,
  CheckCircle,
  Eye,
  EyeOff
} from 'lucide-react'
import { format } from 'date-fns'
import type {
  TestCoverage,
  CoverageMetric,
  FileCoverage,
  DirectoryCoverage,
  CoverageTrend,
  CoverageType
} from '@/types/quality'

interface TestCoverageVisualizationProps {
  coverage: TestCoverage
  onRefreshCoverage?: () => void
  onViewFile?: (filePath: string) => void
  onExportCoverage?: (format: 'html' | 'json' | 'xml') => void
}

interface CoverageFilters {
  search: string
  threshold: number
  showUncovered: boolean
  directory: string
  fileType: string
}

interface CoverageHeatmapData {
  path: string
  name: string
  coverage: number
  type: 'file' | 'directory'
  size: number
  children?: CoverageHeatmapData[]
}

export default function TestCoverageVisualization({
  coverage,
  onRefreshCoverage,
  onViewFile,
  onExportCoverage
}: TestCoverageVisualizationProps) {
  const [filters, setFilters] = useState<CoverageFilters>({
    search: '',
    threshold: 80,
    showUncovered: false,
    directory: 'all',
    fileType: 'all'
  })
  const [selectedView, setSelectedView] = useState<'overview' | 'files' | 'directories' | 'trends'>('overview')
  const [selectedCoverageType, setSelectedCoverageType] = useState<CoverageType>('line')

  // Filter files based on current filters
  const filteredFiles = useMemo(() => {
    return coverage.byFile.filter(file => {
      if (filters.search && !file.path.toLowerCase().includes(filters.search.toLowerCase())) {
        return false
      }
      const fileCoverage = file.coverage[selectedCoverageType]?.percentage || 0
      if (filters.showUncovered && fileCoverage >= filters.threshold) {
        return false
      }
      if (!filters.showUncovered && fileCoverage < filters.threshold) {
        return false
      }
      return true
    }).sort((a, b) => {
      const aCoverage = a.coverage[selectedCoverageType]?.percentage || 0
      const bCoverage = b.coverage[selectedCoverageType]?.percentage || 0
      return aCoverage - bCoverage
    })
  }, [coverage.byFile, filters, selectedCoverageType])

  // Generate heatmap data for visualization
  const heatmapData = useMemo(() => {
    const data: CoverageHeatmapData[] = []
    const directoryMap = new Map<string, CoverageHeatmapData>()

    coverage.byFile.forEach(file => {
      const pathParts = file.path.split('/')
      const fileName = pathParts[pathParts.length - 1]
      const dirPath = pathParts.slice(0, -1).join('/')

      if (!directoryMap.has(dirPath)) {
        directoryMap.set(dirPath, {
          path: dirPath,
          name: dirPath || 'root',
          coverage: 0,
          type: 'directory',
          size: 0,
          children: []
        })
      }

      const dir = directoryMap.get(dirPath)!
      const fileCoverage = file.coverage[selectedCoverageType]?.percentage || 0

      dir.children!.push({
        path: file.path,
        name: fileName,
        coverage: fileCoverage,
        type: 'file',
        size: file.coverage[selectedCoverageType]?.total || 0
      })

      // Update directory coverage (average of files)
      dir.coverage = dir.children!.reduce((sum, child) => sum + child.coverage, 0) / dir.children!.length
      dir.size += file.coverage[selectedCoverageType]?.total || 0
    })

    return Array.from(directoryMap.values())
  }, [coverage.byFile, selectedCoverageType])

  const getCoverageColor = (percentage: number) => {
    if (percentage >= 90) return 'text-green-600 bg-green-100'
    if (percentage >= 80) return 'text-green-500 bg-green-50'
    if (percentage >= 70) return 'text-yellow-600 bg-yellow-100'
    if (percentage >= 50) return 'text-orange-600 bg-orange-100'
    return 'text-red-600 bg-red-100'
  }

  const getCoverageIcon = (percentage: number) => {
    if (percentage >= 80) return <CheckCircle className="h-4 w-4 text-green-500" />
    return <AlertTriangle className="h-4 w-4 text-orange-500" />
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Test Coverage</h2>
          <p className="text-muted-foreground">Visualize and analyze code coverage metrics</p>
        </div>
        <div className="flex gap-2">
          <Select value={selectedCoverageType} onValueChange={(value) => setSelectedCoverageType(value as CoverageType)}>
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="line">Line</SelectItem>
              <SelectItem value="branch">Branch</SelectItem>
              <SelectItem value="function">Function</SelectItem>
              <SelectItem value="statement">Statement</SelectItem>
            </SelectContent>
          </Select>
          <Button variant="outline" size="sm" onClick={onRefreshCoverage}>
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
          <Button variant="outline" size="sm" onClick={() => onExportCoverage?.('html')}>
            <Download className="h-4 w-4 mr-2" />
            Export
          </Button>
        </div>
      </div>

      {/* Coverage Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {Object.entries(coverage.byType).map(([type, metric]) => (
          <Card key={type}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium capitalize">{type} Coverage</CardTitle>
              <Target className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{metric.percentage.toFixed(1)}%</div>
              <div className="flex items-center gap-2 mt-2">
                <Progress value={metric.percentage} className="flex-1 h-2" />
                {getCoverageIcon(metric.percentage)}
              </div>
              <p className="text-xs text-muted-foreground mt-2">
                {metric.covered}/{metric.total} covered
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Filters */}
      <div className="flex gap-4 items-center">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search files..."
            value={filters.search}
            onChange={(e) => setFilters(prev => ({ ...prev, search: e.target.value }))}
            className="pl-10"
          />
        </div>
        <div className="flex items-center gap-2">
          <Label htmlFor="threshold" className="text-sm">Threshold:</Label>
          <Select
            value={filters.threshold.toString()}
            onValueChange={(value) => setFilters(prev => ({ ...prev, threshold: parseInt(value) }))}
          >
            <SelectTrigger className="w-20">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="50">50%</SelectItem>
              <SelectItem value="70">70%</SelectItem>
              <SelectItem value="80">80%</SelectItem>
              <SelectItem value="90">90%</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <Button
          variant={filters.showUncovered ? "default" : "outline"}
          size="sm"
          onClick={() => setFilters(prev => ({ ...prev, showUncovered: !prev.showUncovered }))}
        >
          {filters.showUncovered ? <EyeOff className="h-4 w-4 mr-2" /> : <Eye className="h-4 w-4 mr-2" />}
          {filters.showUncovered ? 'Hide Low Coverage' : 'Show Low Coverage'}
        </Button>
      </div>

      {/* Main Content */}
      <Tabs value={selectedView} onValueChange={(value) => setSelectedView(value as any)} className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="files">Files</TabsTrigger>
          <TabsTrigger value="directories">Directories</TabsTrigger>
          <TabsTrigger value="trends">Trends</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <CoverageOverview coverage={coverage} selectedType={selectedCoverageType} />
        </TabsContent>

        <TabsContent value="files" className="space-y-4">
          <FilesCoverageView
            files={filteredFiles}
            selectedType={selectedCoverageType}
            onViewFile={onViewFile}
          />
        </TabsContent>

        <TabsContent value="directories" className="space-y-4">
          <DirectoriesCoverageView
            directories={coverage.byDirectory}
            selectedType={selectedCoverageType}
          />
        </TabsContent>

        <TabsContent value="trends" className="space-y-4">
          <CoverageTrendsView trends={coverage.trends} />
        </TabsContent>
      </Tabs>
    </div>
  )
}

// Coverage Overview Component
function CoverageOverview({
  coverage,
  selectedType
}: {
  coverage: TestCoverage
  selectedType: CoverageType
}) {
  const overallMetric = coverage.byType[selectedType]

  return (
    <div className="space-y-6">
      {/* Overall Coverage Visualization */}
      <Card>
        <CardHeader>
          <CardTitle>Overall {selectedType} Coverage</CardTitle>
          <CardDescription>Project-wide coverage metrics</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center mb-6">
            <div className="relative w-48 h-48">
              <svg className="w-48 h-48 transform -rotate-90" viewBox="0 0 100 100">
                <circle
                  cx="50"
                  cy="50"
                  r="40"
                  stroke="currentColor"
                  strokeWidth="8"
                  fill="transparent"
                  className="text-muted stroke-current opacity-20"
                />
                <circle
                  cx="50"
                  cy="50"
                  r="40"
                  stroke="currentColor"
                  strokeWidth="8"
                  fill="transparent"
                  strokeDasharray={`${overallMetric.percentage * 2.51} 251`}
                  className="text-primary stroke-current transition-all duration-300"
                />
              </svg>
              <div className="absolute inset-0 flex items-center justify-center flex-col">
                <span className="text-4xl font-bold">{overallMetric.percentage.toFixed(1)}%</span>
                <span className="text-sm text-muted-foreground">Coverage</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div className="text-center">
              <div className="text-2xl font-bold text-green-600">{overallMetric.covered}</div>
              <div className="text-sm text-muted-foreground">Covered</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold text-red-600">{overallMetric.uncovered}</div>
              <div className="text-sm text-muted-foreground">Uncovered</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-bold">{overallMetric.total}</div>
              <div className="text-sm text-muted-foreground">Total</div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Coverage Distribution */}
      <Card>
        <CardHeader>
          <CardTitle>Coverage Distribution</CardTitle>
          <CardDescription>Distribution of coverage across different ranges</CardDescription>
        </CardHeader>
        <CardContent>
          <CoverageDistribution coverage={coverage} selectedType={selectedType} />
        </CardContent>
      </Card>
    </div>
  )
}

// Files Coverage View Component
function FilesCoverageView({
  files,
  selectedType,
  onViewFile
}: {
  files: FileCoverage[]
  selectedType: CoverageType
  onViewFile?: (filePath: string) => void
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>File Coverage ({files.length} files)</CardTitle>
        <CardDescription>Coverage details for individual files</CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-96">
          <div className="space-y-2">
            {files.map((file) => {
              const fileCoverage = file.coverage[selectedType]
              return (
                <div
                  key={file.path}
                  className="flex items-center justify-between p-3 border rounded cursor-pointer hover:bg-muted/50"
                  onClick={() => onViewFile?.(file.path)}
                >
                  <div className="flex items-center gap-3 flex-1">
                    <FileText className="h-4 w-4 text-muted-foreground" />
                    <div className="flex-1">
                      <div className="font-medium">{file.name}</div>
                      <div className="text-xs text-muted-foreground truncate">{file.path}</div>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="w-32">
                      <Progress value={fileCoverage?.percentage || 0} className="h-2" />
                    </div>
                    <Badge variant="outline" className={getCoverageColorClass(fileCoverage?.percentage || 0)}>
                      {(fileCoverage?.percentage || 0).toFixed(1)}%
                    </Badge>
                    <span className="text-xs text-muted-foreground w-16 text-right">
                      {fileCoverage?.covered || 0}/{fileCoverage?.total || 0}
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}

// Directories Coverage View Component
function DirectoriesCoverageView({
  directories,
  selectedType
}: {
  directories: DirectoryCoverage[]
  selectedType: CoverageType
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Directory Coverage</CardTitle>
        <CardDescription>Coverage summary by directory</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {directories.map((directory) => {
            const dirCoverage = directory.coverage[selectedType]
            return (
              <div key={directory.path} className="p-3 border rounded">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center gap-2">
                    <Folder className="h-4 w-4 text-muted-foreground" />
                    <span className="font-medium">{directory.name}</span>
                    <Badge variant="outline" className="text-xs">
                      {directory.fileCount} files
                    </Badge>
                  </div>
                  <Badge variant="outline" className={getCoverageColorClass(dirCoverage?.percentage || 0)}>
                    {(dirCoverage?.percentage || 0).toFixed(1)}%
                  </Badge>
                </div>
                <Progress value={dirCoverage?.percentage || 0} className="h-2" />
                <div className="flex justify-between text-xs text-muted-foreground mt-1">
                  <span>{directory.path}</span>
                  <span>{dirCoverage?.covered || 0}/{dirCoverage?.total || 0}</span>
                </div>
              </div>
            )
          })}
        </div>
      </CardContent>
    </Card>
  )
}

// Coverage Trends View Component
function CoverageTrendsView({ trends }: { trends: CoverageTrend[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Coverage Trends</CardTitle>
        <CardDescription>Coverage evolution over time</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {trends.length > 0 ? (
            trends.map((trend, index) => (
              <div key={index} className="flex items-center justify-between p-3 border rounded">
                <div>
                  <div className="font-medium">
                    {format(new Date(trend.date), 'MMM d, yyyy')}
                  </div>
                  <div className="text-sm text-muted-foreground">
                    Daily coverage snapshot
                  </div>
                </div>
                <div className="grid grid-cols-4 gap-4 text-sm">
                  {Object.entries(trend.coverage).map(([type, percentage]) => (
                    <div key={type} className="text-center">
                      <div className="font-medium">{percentage.toFixed(1)}%</div>
                      <div className="text-xs text-muted-foreground capitalize">{type}</div>
                    </div>
                  ))}
                </div>
              </div>
            ))
          ) : (
            <div className="text-center text-muted-foreground py-8">
              No trend data available
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

// Coverage Distribution Component
function CoverageDistribution({
  coverage,
  selectedType
}: {
  coverage: TestCoverage
  selectedType: CoverageType
}) {
  const distribution = useMemo(() => {
    const ranges = [
      { min: 90, max: 100, label: '90-100%', color: 'bg-green-500' },
      { min: 80, max: 89, label: '80-89%', color: 'bg-green-400' },
      { min: 70, max: 79, label: '70-79%', color: 'bg-yellow-500' },
      { min: 50, max: 69, label: '50-69%', color: 'bg-orange-500' },
      { min: 0, max: 49, label: '0-49%', color: 'bg-red-500' }
    ]

    return ranges.map(range => {
      const count = coverage.byFile.filter(file => {
        const percentage = file.coverage[selectedType]?.percentage || 0
        return percentage >= range.min && percentage <= range.max
      }).length

      return {
        ...range,
        count,
        percentage: coverage.byFile.length > 0 ? (count / coverage.byFile.length) * 100 : 0
      }
    })
  }, [coverage.byFile, selectedType])

  return (
    <div className="space-y-3">
      {distribution.map((range) => (
        <div key={range.label} className="flex items-center gap-3">
          <div className="w-20 text-sm font-medium">{range.label}</div>
          <div className="flex-1">
            <Progress value={range.percentage} className="h-3" />
          </div>
          <div className="w-16 text-right text-sm">
            {range.count} files
          </div>
          <div className="w-12 text-right text-xs text-muted-foreground">
            {range.percentage.toFixed(0)}%
          </div>
        </div>
      ))}
    </div>
  )
}

// Utility functions
function getCoverageColorClass(percentage: number): string {
  if (percentage >= 90) return 'text-green-600 border-green-200 bg-green-50'
  if (percentage >= 80) return 'text-green-500 border-green-200 bg-green-50'
  if (percentage >= 70) return 'text-yellow-600 border-yellow-200 bg-yellow-50'
  if (percentage >= 50) return 'text-orange-600 border-orange-200 bg-orange-50'
  return 'text-red-600 border-red-200 bg-red-50'
}