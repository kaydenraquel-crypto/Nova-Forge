"use client"

import { useState, useMemo } from 'react'
import { Play, Pause, SkipBack, SkipForward, RotateCcw, Clock, CheckCircle, XCircle, AlertTriangle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Slider } from '@/components/ui/slider'
import { cn } from '@/lib/utils'

export interface Checkpoint {
  id: string
  timestamp: string
  nodeId: string
  nodeName: string
  stepNumber: number
  status: 'success' | 'error' | 'warning' | 'pending'
  executionTime: number
  stateSnapshot?: any
  input?: any
  output?: any
  metadata?: {
    agentId?: string
    retryCount?: number
    errorMessage?: string
    memoryUsage?: number
    cpuTime?: number
  }
}

interface CheckpointTimelineProps {
  checkpoints: Checkpoint[]
  currentCheckpoint?: string
  onCheckpointSelect?: (checkpoint: Checkpoint) => void
  onReplayFrom?: (checkpoint: Checkpoint) => void
  className?: string
  autoplay?: boolean
  playbackSpeed?: number
}

const statusIcons = {
  success: CheckCircle,
  error: XCircle,
  warning: AlertTriangle,
  pending: Clock
}

const statusColors = {
  success: 'text-green-500 bg-green-50 border-green-200',
  error: 'text-red-500 bg-red-50 border-red-200',
  warning: 'text-yellow-500 bg-yellow-50 border-yellow-200',
  pending: 'text-blue-500 bg-blue-50 border-blue-200'
}

export function CheckpointTimeline({
  checkpoints,
  currentCheckpoint,
  onCheckpointSelect,
  onReplayFrom,
  className,
  autoplay = false,
  playbackSpeed = 1
}: CheckpointTimelineProps) {
  const [isPlaying, setIsPlaying] = useState(autoplay)
  const [selectedIndex, setSelectedIndex] = useState(0)
  const [playSpeed, setPlaySpeed] = useState(playbackSpeed)
  const [showDetails, setShowDetails] = useState(true)

  const sortedCheckpoints = useMemo(() => {
    return [...checkpoints].sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime())
  }, [checkpoints])

  const currentIndex = useMemo(() => {
    if (!currentCheckpoint) return selectedIndex
    const index = sortedCheckpoints.findIndex(cp => cp.id === currentCheckpoint)
    return index >= 0 ? index : selectedIndex
  }, [currentCheckpoint, sortedCheckpoints, selectedIndex])

  const totalDuration = useMemo(() => {
    if (sortedCheckpoints.length < 2) return 0
    const start = new Date(sortedCheckpoints[0].timestamp).getTime()
    const end = new Date(sortedCheckpoints[sortedCheckpoints.length - 1].timestamp).getTime()
    return end - start
  }, [sortedCheckpoints])

  // Timeline playback controls
  const handlePlay = () => {
    setIsPlaying(true)
    // Auto-advance through checkpoints
    const interval = setInterval(() => {
      setSelectedIndex(prev => {
        const nextIndex = prev + 1
        if (nextIndex >= sortedCheckpoints.length) {
          setIsPlaying(false)
          clearInterval(interval)
          return prev
        }
        onCheckpointSelect?.(sortedCheckpoints[nextIndex])
        return nextIndex
      })
    }, 1000 / playSpeed)
  }

  const handlePause = () => {
    setIsPlaying(false)
  }

  const handlePrevious = () => {
    const newIndex = Math.max(0, currentIndex - 1)
    setSelectedIndex(newIndex)
    onCheckpointSelect?.(sortedCheckpoints[newIndex])
  }

  const handleNext = () => {
    const newIndex = Math.min(sortedCheckpoints.length - 1, currentIndex + 1)
    setSelectedIndex(newIndex)
    onCheckpointSelect?.(sortedCheckpoints[newIndex])
  }

  const handleReset = () => {
    setSelectedIndex(0)
    setIsPlaying(false)
    onCheckpointSelect?.(sortedCheckpoints[0])
  }

  const handleSliderChange = (value: number[]) => {
    const newIndex = value[0]
    setSelectedIndex(newIndex)
    onCheckpointSelect?.(sortedCheckpoints[newIndex])
  }

  const handleCheckpointClick = (checkpoint: Checkpoint, index: number) => {
    setSelectedIndex(index)
    onCheckpointSelect?.(checkpoint)
  }

  const formatDuration = (ms: number) => {
    if (ms < 1000) return `${ms}ms`
    const seconds = ms / 1000
    if (seconds < 60) return `${seconds.toFixed(1)}s`
    const minutes = Math.floor(seconds / 60)
    const remainingSeconds = Math.floor(seconds % 60)
    return `${minutes}m ${remainingSeconds}s`
  }

  const getTimelinePosition = (checkpoint: Checkpoint) => {
    if (totalDuration === 0) return 0
    const start = new Date(sortedCheckpoints[0].timestamp).getTime()
    const current = new Date(checkpoint.timestamp).getTime()
    return ((current - start) / totalDuration) * 100
  }

  const currentCheckpointData = sortedCheckpoints[currentIndex]

  return (
    <Card className={cn("w-full", className)}>
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center space-x-2">
            <Clock className="h-5 w-5" />
            <span>Execution Timeline</span>
            <span className="text-sm bg-gray-100 text-gray-700 px-2 py-1 rounded">
              {currentIndex + 1} / {sortedCheckpoints.length}
            </span>
          </CardTitle>

          <div className="flex items-center space-x-2">
            <Button
              size="sm"
              variant="outline"
              onClick={handleReset}
              disabled={currentIndex === 0}
            >
              <RotateCcw className="h-4 w-4" />
            </Button>

            <Button
              size="sm"
              variant="outline"
              onClick={handlePrevious}
              disabled={currentIndex === 0}
            >
              <SkipBack className="h-4 w-4" />
            </Button>

            <Button
              size="sm"
              variant="outline"
              onClick={isPlaying ? handlePause : handlePlay}
              disabled={currentIndex === sortedCheckpoints.length - 1}
            >
              {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            </Button>

            <Button
              size="sm"
              variant="outline"
              onClick={handleNext}
              disabled={currentIndex === sortedCheckpoints.length - 1}
            >
              <SkipForward className="h-4 w-4" />
            </Button>

            <div className="flex items-center space-x-2 ml-4">
              <span className="text-sm">Speed:</span>
              <select
                value={playSpeed}
                onChange={(e) => setPlaySpeed(Number(e.target.value))}
                className="text-sm border rounded px-2 py-1"
              >
                <option value={0.5}>0.5x</option>
                <option value={1}>1x</option>
                <option value={2}>2x</option>
                <option value={4}>4x</option>
              </select>
            </div>
          </div>
        </div>

        {/* Timeline Progress */}
        {sortedCheckpoints.length > 1 && (
          <div className="mt-4">
            <Slider
              value={[currentIndex]}
              onValueChange={handleSliderChange}
              max={sortedCheckpoints.length - 1}
              step={1}
              className="w-full"
            />
            <div className="flex justify-between text-xs text-gray-500 mt-1">
              <span>{new Date(sortedCheckpoints[0].timestamp).toLocaleTimeString()}</span>
              <span>Duration: {formatDuration(totalDuration)}</span>
              <span>{new Date(sortedCheckpoints[sortedCheckpoints.length - 1].timestamp).toLocaleTimeString()}</span>
            </div>
          </div>
        )}
      </CardHeader>

      <CardContent>
        <div className="space-y-4">
          {/* Current Checkpoint Details */}
          {currentCheckpointData && showDetails && (
            <div className="bg-gray-50 rounded-lg p-4">
              <div className="flex items-center justify-between mb-3">
                <h4 className="font-medium">Current Checkpoint</h4>
                <div className="flex items-center space-x-2">
                  {onReplayFrom && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => onReplayFrom(currentCheckpointData)}
                    >
                      Replay from here
                    </Button>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                <div>
                  <span className="text-gray-600">Node:</span>
                  <div className="font-medium">{currentCheckpointData.nodeName}</div>
                </div>
                <div>
                  <span className="text-gray-600">Step:</span>
                  <div className="font-medium">{currentCheckpointData.stepNumber}</div>
                </div>
                <div>
                  <span className="text-gray-600">Status:</span>
                  <div className={cn("flex items-center space-x-1")}>
                    {(() => {
                      const StatusIcon = statusIcons[currentCheckpointData.status]
                      return <StatusIcon className="h-4 w-4" />
                    })()}
                    <span className="capitalize">{currentCheckpointData.status}</span>
                  </div>
                </div>
                <div>
                  <span className="text-gray-600">Execution:</span>
                  <div className="font-medium">{currentCheckpointData.executionTime}ms</div>
                </div>
              </div>

              {currentCheckpointData.metadata?.errorMessage && (
                <div className="mt-3 p-2 bg-red-50 border border-red-200 rounded text-sm text-red-700">
                  {currentCheckpointData.metadata.errorMessage}
                </div>
              )}
            </div>
          )}

          {/* Timeline Visualization */}
          <div className="relative">
            <div className="space-y-2">
              {sortedCheckpoints.map((checkpoint, index) => {
                const StatusIcon = statusIcons[checkpoint.status]
                const isActive = index === currentIndex
                const isPast = index < currentIndex
                const isFuture = index > currentIndex

                return (
                  <div
                    key={checkpoint.id}
                    className={cn(
                      "flex items-center space-x-3 p-3 rounded-lg border cursor-pointer transition-all",
                      isActive ? "bg-blue-50 border-blue-200 shadow-md" :
                      isPast ? "bg-gray-50 border-gray-200" :
                      "bg-white border-gray-200 opacity-60"
                    )}
                    onClick={() => handleCheckpointClick(checkpoint, index)}
                  >
                    {/* Timeline dot */}
                    <div className="relative">
                      <div className={cn(
                        "w-8 h-8 rounded-full border-2 flex items-center justify-center",
                        statusColors[checkpoint.status],
                        isActive && "ring-2 ring-blue-300"
                      )}>
                        <StatusIcon className="h-4 w-4" />
                      </div>

                      {index < sortedCheckpoints.length - 1 && (
                        <div className={cn(
                          "absolute top-8 left-1/2 transform -translate-x-1/2 w-0.5 h-6",
                          isPast ? "bg-green-300" : "bg-gray-300"
                        )} />
                      )}
                    </div>

                    {/* Checkpoint info */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between">
                        <h4 className="font-medium truncate">{checkpoint.nodeName}</h4>
                        <span className="text-xs text-gray-500">
                          {new Date(checkpoint.timestamp).toLocaleTimeString()}
                        </span>
                      </div>

                      <div className="flex items-center space-x-4 text-sm text-gray-600 mt-1">
                        <span>Step {checkpoint.stepNumber}</span>
                        <span>{checkpoint.executionTime}ms</span>
                        {checkpoint.metadata?.agentId && (
                          <span>Agent: {checkpoint.metadata.agentId}</span>
                        )}
                        {checkpoint.metadata?.retryCount && checkpoint.metadata.retryCount > 0 && (
                          <span className="text-orange-600">
                            Retry: {checkpoint.metadata.retryCount}
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Performance indicators */}
                    {checkpoint.metadata && (
                      <div className="flex flex-col items-end text-xs text-gray-500">
                        {checkpoint.metadata.memoryUsage && (
                          <span>Mem: {(checkpoint.metadata.memoryUsage / 1024 / 1024).toFixed(1)}MB</span>
                        )}
                        {checkpoint.metadata.cpuTime && (
                          <span>CPU: {checkpoint.metadata.cpuTime}ms</span>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>

          {/* Summary Stats */}
          <div className="border-t pt-4">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
              <div className="text-center">
                <div className="font-bold text-lg text-green-600">
                  {sortedCheckpoints.filter(cp => cp.status === 'success').length}
                </div>
                <div className="text-gray-600">Successful</div>
              </div>
              <div className="text-center">
                <div className="font-bold text-lg text-red-600">
                  {sortedCheckpoints.filter(cp => cp.status === 'error').length}
                </div>
                <div className="text-gray-600">Failed</div>
              </div>
              <div className="text-center">
                <div className="font-bold text-lg text-yellow-600">
                  {sortedCheckpoints.filter(cp => cp.status === 'warning').length}
                </div>
                <div className="text-gray-600">Warnings</div>
              </div>
              <div className="text-center">
                <div className="font-bold text-lg text-blue-600">
                  {formatDuration(sortedCheckpoints.reduce((sum, cp) => sum + cp.executionTime, 0))}
                </div>
                <div className="text-gray-600">Total Time</div>
              </div>
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}