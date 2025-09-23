"use client"

import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { SystemOverview } from './SystemOverview'
import { ComplianceMonitor } from './ComplianceMonitor'
import { ProgressTracker } from './ProgressTracker'
import { QualityGates } from './QualityGates'
import { IntegrationHealth } from './IntegrationHealth'
import { AlertsCenter } from './AlertsCenter'
import { ReportsSection } from './ReportsSection'

export function MonitoringDashboard() {
  return (
    <Tabs defaultValue="overview" className="space-y-6">
      <TabsList className="grid w-full grid-cols-7">
        <TabsTrigger value="overview">Overview</TabsTrigger>
        <TabsTrigger value="compliance">Compliance</TabsTrigger>
        <TabsTrigger value="progress">Progress</TabsTrigger>
        <TabsTrigger value="quality">Quality</TabsTrigger>
        <TabsTrigger value="integration">Integration</TabsTrigger>
        <TabsTrigger value="alerts">Alerts</TabsTrigger>
        <TabsTrigger value="reports">Reports</TabsTrigger>
      </TabsList>

      <TabsContent value="overview" className="space-y-6">
        <SystemOverview />
      </TabsContent>

      <TabsContent value="compliance" className="space-y-6">
        <ComplianceMonitor />
      </TabsContent>

      <TabsContent value="progress" className="space-y-6">
        <ProgressTracker />
      </TabsContent>

      <TabsContent value="quality" className="space-y-6">
        <QualityGates />
      </TabsContent>

      <TabsContent value="integration" className="space-y-6">
        <IntegrationHealth />
      </TabsContent>

      <TabsContent value="alerts" className="space-y-6">
        <AlertsCenter />
      </TabsContent>

      <TabsContent value="reports" className="space-y-6">
        <ReportsSection />
      </TabsContent>
    </Tabs>
  )
}