'use client'

import React, { useState, useEffect, useMemo } from 'react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import {
  Play,
  Pause,
  CheckCircle,
  XCircle,
  Clock,
  AlertTriangle,
  ZoomIn,
  ZoomOut,
  Calendar,
  Filter,
  Download
} from 'lucide-react'
import { format, parseISO, differenceInMilliseconds, addMinutes } from 'date-fns'
import type {
  TestExecution,
  TestSuite,
  TestCase,
  TestStatus,
  TestUpdate
} from '@/types/quality'

interface TestTimelineViewProps {
  executions: TestExecution[]
  updates?: TestUpdate[]
  onTimelineItemClick?: (item: TimelineItem) => void
}

interface TimelineItem {
  id: string
  type: 'execution' | 'suite' | 'test'
  name: string
  status: TestStatus
  startTime: string
  endTime?: string
  duration?: number
  parentId?: string
  data: TestExecution | TestSuite | TestCase
  level: number
}

interface TimelineGroup {
  date: string
  items: TimelineItem[]
}

type TimelineScale = 'hour' | 'day' | 'week' | 'month'
type TimelineView = 'gantt' | 'list' | 'calendar'

export default function TestTimelineView({
  executions,
  updates = [],
  onTimelineItemClick
}: TestTimelineViewProps) {
  const [timelineView, setTimelineView] = useState<TimelineView>('gantt')
  const [timelineScale, setTimelineScale] = useState<TimelineScale>('hour')
  const [selectedExecution, setSelectedExecution] = useState<string | null>(null)
  const [zoomLevel, setZoomLevel] = useState(1)
  const [startDate, setStartDate] = useState<Date>(new Date())
  const [endDate, setEndDate] = useState<Date>(addMinutes(new Date(), 60))

  // Generate timeline items
  const timelineItems = useMemo(() => {
    const items: TimelineItem[] = []

    executions.forEach(execution => {
      // Add execution item
      items.push({
        id: execution.id,
        type: 'execution',
        name: execution.name,
        status: execution.status,
        startTime: execution.startTime,
        endTime: execution.endTime,
        duration: execution.duration,
        data: execution,
        level: 0
      })

      // Add suite items
      execution.testSuites.forEach(suite => {
        items.push({
          id: suite.id,
          type: 'suite',
          name: suite.name,
          status: suite.status,
          startTime: suite.startTime,
          endTime: suite.endTime,
          duration: suite.duration,
          parentId: execution.id,
          data: suite,
          level: 1
        })

        // Add test case items (limited for performance)
        suite.testCases.slice(0, 10).forEach(testCase => {
          items.push({
            id: testCase.id,
            type: 'test',
            name: testCase.name,
            status: testCase.status,
            startTime: testCase.startTime || suite.startTime,
            endTime: testCase.endTime,
            duration: testCase.duration,
            parentId: suite.id,
            data: testCase,
            level: 2
          })
        })
      })
    })

    return items.sort((a, b) => new Date(a.startTime).getTime() - new Date(b.startTime).getTime())
  }, [executions])

  // Group items by date
  const groupedItems = useMemo(() => {
    const groups: TimelineGroup[] = []
    const groupMap = new Map<string, TimelineItem[]>()

    timelineItems.forEach(item => {
      const date = format(parseISO(item.startTime), 'yyyy-MM-dd')
      if (!groupMap.has(date)) {
        groupMap.set(date, [])
      }
      groupMap.get(date)!.push(item)
    })

    groupMap.forEach((items, date) => {
      groups.push({ date, items })
    })

    return groups.sort((a, b) => a.date.localeCompare(b.date))
  }, [timelineItems])

  // Calculate timeline bounds
  useEffect(() => {
    if (timelineItems.length > 0) {
      const start = new Date(Math.min(...timelineItems.map(item => new Date(item.startTime).getTime())))
      const end = new Date(Math.max(...timelineItems.map(item =>
        item.endTime ? new Date(item.endTime).getTime() : new Date(item.startTime).getTime() + (item.duration || 0)
      )))
      setStartDate(start)
      setEndDate(end)
    }
  }, [timelineItems])

  const getStatusIcon = (status: TestStatus) => {
    switch (status) {
      case 'passed': return <CheckCircle className="h-4 w-4 text-green-500" />
      case 'failed': return <XCircle className="h-4 w-4 text-red-500" />
      case 'running': return <Play className="h-4 w-4 text-blue-500 animate-pulse" />
      case 'pending': return <Clock className="h-4 w-4 text-yellow-500" />
      case 'aborted': return <Pause className="h-4 w-4 text-gray-500" />
      case 'skipped': return <AlertTriangle className="h-4 w-4 text-orange-500" />
      default: return <Clock className="h-4 w-4 text-gray-500" />
    }
  }

  const getStatusColor = (status: TestStatus) => {
    switch (status) {
      case 'passed': return 'bg-green-500'
      case 'failed': return 'bg-red-500'
      case 'running': return 'bg-blue-500'
      case 'pending': return 'bg-yellow-500'
      case 'aborted': return 'bg-gray-500'
      case 'skipped': return 'bg-orange-500'
      default: return 'bg-gray-500'
    }
  }

  const formatDuration = (milliseconds: number) => {
    const seconds = Math.floor(milliseconds / 1000)
    const minutes = Math.floor(seconds / 60)
    const hours = Math.floor(minutes / 60)

    if (hours > 0) {
      return `${hours}h ${minutes % 60}m`
    } else if (minutes > 0) {
      return `${minutes}m ${seconds % 60}s`
    } else {
      return `${seconds}s`
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold">Test Timeline</h2>
          <p className="text-muted-foreground">Chronological view of test execution progress</p>
        </div>
        <div className="flex gap-2">
          <Select value={timelineView} onValueChange={(value) => setTimelineView(value as TimelineView)}>
            <SelectTrigger className="w-32">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="gantt">Gantt</SelectItem>
              <SelectItem value="list">List</SelectItem>
              <SelectItem value="calendar">Calendar</SelectItem>
            </SelectContent>
          </Select>
          <Select value={timelineScale} onValueChange={(value) => setTimelineScale(value as TimelineScale)}>
            <SelectTrigger className="w-24">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="hour">Hour</SelectItem>
              <SelectItem value="day">Day</SelectItem>
              <SelectItem value="week">Week</SelectItem>
              <SelectItem value="month">Month</SelectItem>
            </SelectContent>
          </Select>
          <div className="flex gap-1">
            <Button variant="outline" size="sm" onClick={() => setZoomLevel(prev => Math.max(0.5, prev - 0.1))}>
              <ZoomOut className="h-4 w-4" />
            </Button>
            <Button variant="outline" size="sm" onClick={() => setZoomLevel(prev => Math.min(2, prev + 0.1))}>
              <ZoomIn className="h-4 w-4" />
            </Button>
          </div>
          <Button variant="outline" size="sm">
            <Download className="h-4 w-4 mr-2" />
            Export
          </Button>
        </div>
      </div>

      {/* Timeline Content */}
      <Tabs value={timelineView} onValueChange={(value) => setTimelineView(value as TimelineView)}>
        <TabsContent value="gantt" className="space-y-4">
          <GanttTimelineView
            items={timelineItems}
            startDate={startDate}
            endDate={endDate}
            zoomLevel={zoomLevel}
            scale={timelineScale}
            onItemClick={onTimelineItemClick}
          />
        </TabsContent>

        <TabsContent value="list" className="space-y-4">
          <ListTimelineView
            groups={groupedItems}
            onItemClick={onTimelineItemClick}
          />
        </TabsContent>

        <TabsContent value="calendar" className="space-y-4">
          <CalendarTimelineView
            groups={groupedItems}
            onItemClick={onTimelineItemClick}
          />
        </TabsContent>
      </Tabs>
    </div>
  )
}

// Gantt Timeline View
function GanttTimelineView({
  items,
  startDate,
  endDate,
  zoomLevel,
  scale,
  onItemClick
}: {
  items: TimelineItem[]
  startDate: Date
  endDate: Date
  zoomLevel: number
  scale: TimelineScale
  onItemClick?: (item: TimelineItem) => void
}) {
  const totalDuration = differenceInMilliseconds(endDate, startDate)
  const pixelsPerMs = (800 * zoomLevel) / totalDuration

  const getItemPosition = (item: TimelineItem) => {
    const itemStart = parseISO(item.startTime)
    const left = differenceInMilliseconds(itemStart, startDate) * pixelsPerMs
    const width = (item.duration || 1000) * pixelsPerMs
    return { left, width: Math.max(width, 20) }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Gantt Chart View</CardTitle>
        <CardDescription>Timeline visualization of test execution</CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-96 w-full">
          <div className="relative" style={{ width: 800 * zoomLevel }}>
            {/* Time scale */}
            <div className="h-8 border-b mb-4">
              {/* Time markers would be rendered here based on scale */}
            </div>

            {/* Timeline items */}
            <div className="space-y-2">
              {items.map((item, index) => {
                const position = getItemPosition(item)
                return (
                  <TooltipProvider key={item.id}>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <div
                          className="relative h-8 flex items-center cursor-pointer hover:bg-muted/50 rounded"
                          style={{ paddingLeft: item.level * 20 }}
                          onClick={() => onItemClick?.(item)}
                        >
                          {/* Item label */}
                          <div className="w-48 truncate text-sm font-medium">
                            {item.name}
                          </div>

                          {/* Timeline bar */}
                          <div
                            className={`absolute h-6 rounded ${getStatusColor(item.status)} opacity-80`}
                            style={{
                              left: 200 + position.left,
                              width: position.width
                            }}
                          />
                        </div>
                      </TooltipTrigger>
                      <TooltipContent>
                        <div className="space-y-1">
                          <p className="font-medium">{item.name}</p>
                          <p className="text-xs">Status: {item.status}</p>
                          <p className="text-xs">Start: {format(parseISO(item.startTime), 'PPpp')}</p>
                          {item.endTime && (
                            <p className="text-xs">End: {format(parseISO(item.endTime), 'PPpp')}</p>
                          )}
                          {item.duration && (
                            <p className="text-xs">Duration: {formatDuration(item.duration)}</p>
                          )}
                        </div>
                      </TooltipContent>
                    </Tooltip>
                  </TooltipProvider>
                )
              })}
            </div>
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}

// List Timeline View
function ListTimelineView({
  groups,
  onItemClick
}: {
  groups: TimelineGroup[]
  onItemClick?: (item: TimelineItem) => void
}) {
  return (
    <div className="space-y-4">
      {groups.map((group) => (
        <Card key={group.date}>
          <CardHeader className="pb-3">
            <CardTitle className="text-lg">
              {format(parseISO(group.date), 'EEEE, MMMM d, yyyy')}
            </CardTitle>
            <CardDescription>
              {group.items.length} test items executed
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-64">
              <div className="space-y-2">
                {group.items.map((item) => (
                  <div
                    key={item.id}
                    className={`flex items-center justify-between p-3 border rounded cursor-pointer hover:bg-muted/50 transition-colors ${
                      item.level > 0 ? 'ml-' + (item.level * 4) : ''
                    }`}
                    onClick={() => onItemClick?.(item)}
                  >
                    <div className="flex items-center gap-3">
                      {getStatusIcon(item.status)}
                      <div>
                        <p className="font-medium">{item.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {format(parseISO(item.startTime), 'HH:mm:ss')}
                          {item.endTime && ` - ${format(parseISO(item.endTime), 'HH:mm:ss')}`}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={item.status === 'passed' ? 'default' : 'destructive'}>
                        {item.type}
                      </Badge>
                      {item.duration && (
                        <span className="text-xs text-muted-foreground">
                          {formatDuration(item.duration)}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

// Calendar Timeline View
function CalendarTimelineView({
  groups,
  onItemClick
}: {
  groups: TimelineGroup[]
  onItemClick?: (item: TimelineItem) => void
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Calendar View</CardTitle>
        <CardDescription>Test executions organized by date</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-7 gap-2">
          {/* Calendar headers */}
          {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((day) => (
            <div key={day} className="text-center font-medium text-sm p-2">
              {day}
            </div>
          ))}

          {/* Calendar grid would be rendered here */}
          {groups.map((group) => (
            <div key={group.date} className="border rounded p-2 min-h-24">
              <div className="text-xs font-medium mb-1">
                {format(parseISO(group.date), 'd')}
              </div>
              <div className="space-y-1">
                {group.items.slice(0, 3).map((item) => (
                  <div
                    key={item.id}
                    className={`text-xs p-1 rounded cursor-pointer ${getStatusColor(item.status)} text-white`}
                    onClick={() => onItemClick?.(item)}
                  >
                    {item.name}
                  </div>
                ))}
                {group.items.length > 3 && (
                  <div className="text-xs text-muted-foreground">
                    +{group.items.length - 3} more
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

// Utility functions
function getStatusIcon(status: TestStatus) {
  switch (status) {
    case 'passed': return <CheckCircle className="h-4 w-4 text-green-500" />
    case 'failed': return <XCircle className="h-4 w-4 text-red-500" />
    case 'running': return <Play className="h-4 w-4 text-blue-500 animate-pulse" />
    case 'pending': return <Clock className="h-4 w-4 text-yellow-500" />
    case 'aborted': return <Pause className="h-4 w-4 text-gray-500" />
    case 'skipped': return <AlertTriangle className="h-4 w-4 text-orange-500" />
    default: return <Clock className="h-4 w-4 text-gray-500" />
  }
}

function getStatusColor(status: TestStatus) {
  switch (status) {
    case 'passed': return 'bg-green-500'
    case 'failed': return 'bg-red-500'
    case 'running': return 'bg-blue-500'
    case 'pending': return 'bg-yellow-500'
    case 'aborted': return 'bg-gray-500'
    case 'skipped': return 'bg-orange-500'
    default: return 'bg-gray-500'
  }
}

function formatDuration(milliseconds: number): string {
  const seconds = Math.floor(milliseconds / 1000)
  const minutes = Math.floor(seconds / 60)
  const hours = Math.floor(minutes / 60)

  if (hours > 0) {
    return `${hours}h ${minutes % 60}m`
  } else if (minutes > 0) {
    return `${minutes}m ${seconds % 60}s`
  } else {
    return `${seconds}s`
  }
}