"use client"

import { AuthGuard } from "@/components/Auth/AuthGuard"
import { MonitoringDashboard } from "@/components/Monitoring/MonitoringDashboard"
import { MonitoringHeader } from "@/components/Monitoring/MonitoringHeader"

export default function MonitoringPage() {
  return (
    <AuthGuard>
      <div className="flex-1 space-y-6 p-8 pt-6">
        <MonitoringHeader />
        <MonitoringDashboard />
      </div>
    </AuthGuard>
  )
}