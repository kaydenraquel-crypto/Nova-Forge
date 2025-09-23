"use client"

import { AuthGuard } from "@/components/Auth/AuthGuard"
import { AgentStatusGrid } from "@/components/Dashboard/AgentStatusGrid"
import { SystemHealthCard } from "@/components/Dashboard/SystemHealthCard"
import { ActiveTasksList } from "@/components/Dashboard/ActiveTasksList"
import { AlertsPanel } from "@/components/Dashboard/AlertsPanel"
import { MetricsChart } from "@/components/Dashboard/MetricsChart"

export default function DashboardPage() {
  return (
    <AuthGuard>
      <div className="flex-1 space-y-6 p-8 pt-6">
        {/* Page Header */}
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-3xl font-bold tracking-tight">Dashboard</h2>
            <p className="text-muted-foreground">
              Real-time monitoring and control of Nova Forge orchestration platform
            </p>
          </div>
        </div>

        {/* Agent Status Section */}
        <section>
          <AgentStatusGrid />
        </section>

        {/* Main Dashboard Grid */}
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {/* System Health */}
          <div className="lg:col-span-2">
            <SystemHealthCard />
          </div>

          {/* Alerts Panel */}
          <div>
            <AlertsPanel />
          </div>
        </div>

        {/* Secondary Grid */}
        <div className="grid gap-6 md:grid-cols-2">
          {/* Active Tasks */}
          <div>
            <ActiveTasksList />
          </div>

          {/* Metrics Chart */}
          <div>
            <MetricsChart />
          </div>
        </div>
      </div>
    </AuthGuard>
  )
}