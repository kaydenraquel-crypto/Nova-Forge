// Chart configuration types
export interface ChartConfig {
  [key: string]: {
    label: string
    color: string
    theme?: {
      light?: string
      dark?: string
    }
  }
}

// Chart color palettes
export const chartColors = {
  primary: {
    main: 'hsl(var(--primary))',
    light: 'hsl(var(--primary) / 0.8)',
    dark: 'hsl(var(--primary) / 1.2)'
  },
  secondary: {
    main: 'hsl(var(--secondary))',
    light: 'hsl(var(--secondary) / 0.8)',
    dark: 'hsl(var(--secondary) / 1.2)'
  },
  status: {
    online: '#10b981',
    offline: '#6b7280',
    busy: '#3b82f6',
    error: '#ef4444',
    warning: '#f59e0b'
  },
  performance: {
    excellent: '#10b981',
    good: '#84cc16',
    fair: '#f59e0b',
    poor: '#ef4444'
  },
  gradient: [
    '#8b5cf6',
    '#06b6d4',
    '#10b981',
    '#f59e0b',
    '#ef4444'
  ]
}

// Agent Status Chart Configuration
export const agentStatusChartConfig: ChartConfig = {
  online: {
    label: "Online",
    color: chartColors.status.online,
  },
  offline: {
    label: "Offline",
    color: chartColors.status.offline,
  },
  busy: {
    label: "Busy",
    color: chartColors.status.busy,
  },
  error: {
    label: "Error",
    color: chartColors.status.error,
  }
}

// System Performance Chart Configuration
export const systemPerformanceChartConfig: ChartConfig = {
  cpu: {
    label: "CPU Usage",
    color: chartColors.primary.main,
  },
  memory: {
    label: "Memory Usage",
    color: chartColors.secondary.main,
  },
  disk: {
    label: "Disk Usage",
    color: '#06b6d4',
  },
  network: {
    label: "Network I/O",
    color: '#f59e0b',
  }
}

// Task Execution Chart Configuration
export const taskExecutionChartConfig: ChartConfig = {
  completed: {
    label: "Completed",
    color: chartColors.status.online,
  },
  running: {
    label: "Running",
    color: chartColors.status.busy,
  },
  pending: {
    label: "Pending",
    color: chartColors.status.warning,
  },
  failed: {
    label: "Failed",
    color: chartColors.status.error,
  }
}

// Response Time Chart Configuration
export const responseTimeChartConfig: ChartConfig = {
  p50: {
    label: "50th Percentile",
    color: chartColors.performance.excellent,
  },
  p90: {
    label: "90th Percentile",
    color: chartColors.performance.good,
  },
  p95: {
    label: "95th Percentile",
    color: chartColors.performance.fair,
  },
  p99: {
    label: "99th Percentile",
    color: chartColors.performance.poor,
  }
}

// Throughput Chart Configuration
export const throughputChartConfig: ChartConfig = {
  requests: {
    label: "Requests/sec",
    color: chartColors.primary.main,
  },
  tasks: {
    label: "Tasks/min",
    color: chartColors.secondary.main,
  },
  workflows: {
    label: "Workflows/hour",
    color: '#06b6d4',
  }
}

// Resource Utilization Chart Configuration
export const resourceUtilizationChartConfig: ChartConfig = {
  agents: {
    label: "Agent Utilization",
    color: chartColors.primary.main,
  },
  connectors: {
    label: "Connector Utilization",
    color: chartColors.secondary.main,
  },
  workflows: {
    label: "Workflow Utilization",
    color: '#06b6d4',
  }
}

// Error Rate Chart Configuration
export const errorRateChartConfig: ChartConfig = {
  total: {
    label: "Total Errors",
    color: chartColors.status.error,
  },
  agent: {
    label: "Agent Errors",
    color: '#dc2626',
  },
  system: {
    label: "System Errors",
    color: '#991b1b',
  },
  network: {
    label: "Network Errors",
    color: '#7f1d1d',
  }
}

// Chart default options
export const defaultChartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      position: 'bottom' as const,
      labels: {
        padding: 20,
        usePointStyle: true,
        font: {
          size: 12,
          family: 'Inter, system-ui, sans-serif'
        }
      }
    },
    tooltip: {
      backgroundColor: 'rgba(0, 0, 0, 0.8)',
      titleColor: '#ffffff',
      bodyColor: '#ffffff',
      borderColor: 'rgba(255, 255, 255, 0.2)',
      borderWidth: 1,
      cornerRadius: 8,
      displayColors: true,
      intersect: false,
      mode: 'index' as const
    }
  },
  scales: {
    x: {
      grid: {
        display: false
      },
      ticks: {
        font: {
          size: 11,
          family: 'Inter, system-ui, sans-serif'
        }
      }
    },
    y: {
      grid: {
        color: 'rgba(0, 0, 0, 0.05)'
      },
      ticks: {
        font: {
          size: 11,
          family: 'Inter, system-ui, sans-serif'
        }
      }
    }
  },
  elements: {
    point: {
      radius: 4,
      hoverRadius: 6
    },
    line: {
      tension: 0.3,
      borderWidth: 2
    }
  },
  interaction: {
    intersect: false,
    mode: 'index' as const
  }
}

// Real-time chart configuration
export const realtimeChartOptions = {
  ...defaultChartOptions,
  animation: {
    duration: 0 // Disable animations for real-time updates
  },
  scales: {
    ...defaultChartOptions.scales,
    x: {
      ...defaultChartOptions.scales.x,
      type: 'time' as const,
      time: {
        unit: 'minute' as const,
        displayFormats: {
          minute: 'HH:mm'
        }
      },
      ticks: {
        ...defaultChartOptions.scales.x.ticks,
        maxTicksLimit: 10
      }
    }
  }
}

// Dashboard grid chart configuration (smaller charts)
export const dashboardChartOptions = {
  ...defaultChartOptions,
  plugins: {
    ...defaultChartOptions.plugins,
    legend: {
      display: false
    }
  },
  elements: {
    point: {
      radius: 2,
      hoverRadius: 4
    },
    line: {
      tension: 0.3,
      borderWidth: 1.5
    }
  }
}

// Chart data formatters
export const formatters = {
  percentage: (value: number) => `${Math.round(value)}%`,
  memory: (bytes: number) => {
    const units = ['B', 'KB', 'MB', 'GB', 'TB']
    let size = bytes
    let unitIndex = 0

    while (size >= 1024 && unitIndex < units.length - 1) {
      size /= 1024
      unitIndex++
    }

    return `${size.toFixed(1)} ${units[unitIndex]}`
  },
  duration: (ms: number) => {
    if (ms < 1000) return `${ms}ms`
    if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`
    if (ms < 3600000) return `${(ms / 60000).toFixed(1)}m`
    return `${(ms / 3600000).toFixed(1)}h`
  },
  number: (value: number) => {
    if (value >= 1000000) return `${(value / 1000000).toFixed(1)}M`
    if (value >= 1000) return `${(value / 1000).toFixed(1)}K`
    return value.toString()
  },
  timestamp: (timestamp: number) => new Date(timestamp).toLocaleTimeString()
}

// Chart theme configurations
export const chartThemes = {
  light: {
    backgroundColor: '#ffffff',
    textColor: '#1f2937',
    gridColor: 'rgba(0, 0, 0, 0.05)',
    borderColor: 'rgba(0, 0, 0, 0.1)'
  },
  dark: {
    backgroundColor: '#1f2937',
    textColor: '#f9fafb',
    gridColor: 'rgba(255, 255, 255, 0.05)',
    borderColor: 'rgba(255, 255, 255, 0.1)'
  }
}