"use client"

import { useState } from 'react'
import { CheckCircle, XCircle, Play, FileText, AlertTriangle } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { useMonitoring } from '@/hooks/useMonitoring'

export function ComplianceMonitor() {
  const { complianceChecks, triggerComplianceScan, loading } = useMonitoring()
  const [scanning, setScanning] = useState(false)

  const handleScan = async () => {
    setScanning(true)
    try {
      await triggerComplianceScan()
    } catch (err) {
      console.error('Failed to trigger compliance scan:', err)
    } finally {
      setScanning(false)
    }
  }

  const complianceScore = complianceChecks.length > 0
    ? (complianceChecks.filter(c => c.is_compliant).length / complianceChecks.length) * 100
    : 0

  const violationCounts = complianceChecks.reduce((acc, check) => {
    check.violations.forEach(violation => {
      acc[violation] = (acc[violation] || 0) + 1
    })
    return acc
  }, {} as Record<string, number>)

  return (
    <div className="space-y-6">
      {/* Header */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center">
                <CheckCircle className="h-5 w-5 mr-2 text-green-500" />
                Foundation Compliance Monitor
              </CardTitle>
              <CardDescription>
                Track adherence to Nova Forge foundation requirements
              </CardDescription>
            </div>
            <Button
              onClick={handleScan}
              disabled={scanning || loading}
              className="flex items-center space-x-2"
            >
              <Play className={`h-4 w-4 ${scanning ? 'animate-spin' : ''}`} />
              <span>Run Scan</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="text-center">
              <p className="text-3xl font-bold text-green-500">{complianceScore.toFixed(1)}%</p>
              <p className="text-sm text-muted-foreground">Overall Compliance</p>
              <Progress value={complianceScore} className="mt-2" />
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold">{complianceChecks.filter(c => c.is_compliant).length}</p>
              <p className="text-sm text-muted-foreground">Compliant Files</p>
            </div>
            <div className="text-center">
              <p className="text-3xl font-bold text-red-500">{complianceChecks.filter(c => !c.is_compliant).length}</p>
              <p className="text-sm text-muted-foreground">Violations Found</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Violation Summary */}
      {Object.keys(violationCounts).length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Common Violations</CardTitle>
            <CardDescription>Most frequent compliance issues</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {Object.entries(violationCounts)
                .sort(([,a], [,b]) => b - a)
                .slice(0, 5)
                .map(([violation, count]) => (
                  <div key={violation} className="flex items-center justify-between p-3 border rounded">
                    <span className="text-sm">{violation}</span>
                    <Badge variant="destructive">{count} files</Badge>
                  </div>
                ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* File Results */}
      <Card>
        <CardHeader>
          <CardTitle>File Compliance Results</CardTitle>
          <CardDescription>
            Detailed compliance status for each checked file
          </CardDescription>
        </CardHeader>
        <CardContent>
          {complianceChecks.length === 0 ? (
            <div className="text-center py-8">
              <FileText className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
              <h3 className="text-lg font-semibold mb-2">No Compliance Data</h3>
              <p className="text-muted-foreground">Run a compliance scan to see results.</p>
            </div>
          ) : (
            <div className="space-y-4">
              {complianceChecks.map((check, index) => (
                <Card key={index} className={`border-2 ${check.is_compliant ? 'border-green-200 bg-green-50/50' : 'border-red-200 bg-red-50/50'}`}>
                  <CardContent className="p-4">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center space-x-2 mb-2">
                          {check.is_compliant ? (
                            <CheckCircle className="h-5 w-5 text-green-500" />
                          ) : (
                            <XCircle className="h-5 w-5 text-red-500" />
                          )}
                          <span className="font-medium">{check.file_path}</span>
                          <Badge variant={check.is_compliant ? 'default' : 'destructive'}>
                            {check.check_type}
                          </Badge>
                        </div>
                        <div className="flex items-center space-x-4 text-sm text-muted-foreground">
                          <span>Score: {(check.score * 100).toFixed(1)}%</span>
                          <span>Checked: {new Date(check.checked_at).toLocaleString()}</span>
                        </div>
                        {check.violations.length > 0 && (
                          <div className="mt-3">
                            <h4 className="font-medium text-red-600 mb-2">Violations:</h4>
                            <ul className="list-disc list-inside space-y-1">
                              {check.violations.map((violation, vIndex) => (
                                <li key={vIndex} className="text-sm text-red-600">{violation}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}