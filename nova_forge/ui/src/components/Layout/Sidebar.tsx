"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Activity,
  BarChart3,
  Bot,
  FileText,
  Folder,
  Home,
  Settings,
  Users,
  Workflow,
  GitBranch,
  CheckSquare,
  Zap,
  Monitor,
  Shield,
  TestTube,
  Eye,
  FileCheck,
  Gavel,
  Gauge
} from "lucide-react"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"

const mainNavigation = [
  {
    name: "Dashboard",
    href: "/dashboard",
    icon: Home,
    description: "Overview and system status"
  },
  {
    name: "Tasks",
    href: "/tasks",
    icon: FileText,
    description: "Task management and tracking",
    badge: "12"
  },
  {
    name: "Agents",
    href: "/agents",
    icon: Bot,
    description: "AI agent orchestration",
    badge: "5"
  },
]

const workflowNavigation = [
  {
    name: "LangGraph",
    href: "/langgraph",
    icon: GitBranch,
    description: "Workflow visualization",
  },
  {
    name: "Approvals",
    href: "/approvals",
    icon: CheckSquare,
    description: "Review and approve tasks",
    badge: "3"
  },
  {
    name: "Artifacts",
    href: "/artifacts",
    icon: Folder,
    description: "Generated code and files",
  },
]

const qualityNavigation = [
  {
    name: "Quality Gates",
    href: "/quality-gates/dashboard",
    icon: Shield,
    description: "Quality enforcement dashboard",
    badge: "NEW"
  },
  {
    name: "Quality Config",
    href: "/quality-gates/configuration",
    icon: Settings,
    description: "Configure quality thresholds",
  },
  {
    name: "Testing",
    href: "/testing/dashboard",
    icon: TestTube,
    description: "Test execution monitoring",
  },
  {
    name: "AI Test Gen",
    href: "/testing/ai-generation",
    icon: Bot,
    description: "AI-powered test generation",
  },
]

const policyNavigation = [
  {
    name: "Policy Editor",
    href: "/policies/editor",
    icon: FileCheck,
    description: "Create and edit policies",
  },
  {
    name: "Policy Approval",
    href: "/policies/approval",
    icon: Gavel,
    description: "Review policy changes",
    badge: "2"
  },
  {
    name: "Governance",
    href: "/policies/governance",
    icon: Eye,
    description: "Resource tracking dashboard",
  },
]

const systemNavigation = [
  {
    name: "Monitoring",
    href: "/monitoring",
    icon: Monitor,
    description: "System monitoring dashboard",
  },
  {
    name: "Performance",
    href: "/monitoring/performance",
    icon: Gauge,
    description: "Performance metrics & alerts",
  },
  {
    name: "Chaos Engineering",
    href: "/monitoring/chaos",
    icon: Zap,
    description: "Chaos experiments control",
  },
  {
    name: "Analytics",
    href: "/analytics",
    icon: BarChart3,
    description: "Performance metrics",
  },
  {
    name: "Activity",
    href: "/activity",
    icon: Activity,
    description: "System activity logs",
  },
  {
    name: "Team",
    href: "/team",
    icon: Users,
    description: "User management",
  },
  {
    name: "Settings",
    href: "/settings",
    icon: Settings,
    description: "System configuration",
  },
]

interface SidebarProps {
  className?: string
}

export function Sidebar({ className }: SidebarProps) {
  const pathname = usePathname()

  const isActiveRoute = (href: string) => {
    return pathname === href || pathname?.startsWith(`${href}/`)
  }

  const renderNavSection = (items: typeof mainNavigation, title: string) => (
    <div className="px-3 py-2">
      <h2 className="mb-2 px-4 text-sm font-semibold tracking-tight text-muted-foreground uppercase">
        {title}
      </h2>
      <div className="space-y-1">
        {items.map((item) => {
          const isActive = isActiveRoute(item.href)
          return (
            <Button
              key={item.name}
              variant={isActive ? "secondary" : "ghost"}
              className={cn(
                "w-full justify-start h-auto p-3",
                isActive && "bg-accent/50 font-medium"
              )}
              asChild
            >
              <Link href={item.href}>
                <div className="flex items-center gap-3 w-full">
                  <item.icon className="h-4 w-4 shrink-0" />
                  <div className="flex-1 text-left">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium">{item.name}</span>
                      {item.badge && (
                        <Badge variant="secondary" className="ml-auto text-xs">
                          {item.badge}
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      {item.description}
                    </p>
                  </div>
                </div>
              </Link>
            </Button>
          )
        })}
      </div>
    </div>
  )

  return (
    <div className={cn("pb-12 w-64 h-full", className)}>
      <div className="space-y-4 py-4">
        {/* Quick Actions */}
        <div className="px-3 py-2">
          <Button className="w-full" size="sm">
            <Zap className="mr-2 h-4 w-4" />
            Create Task
          </Button>
        </div>

        <Separator />

        {/* Main Navigation */}
        {renderNavSection(mainNavigation, "Main")}

        <Separator />

        {/* Workflow Navigation */}
        {renderNavSection(workflowNavigation, "Workflow")}

        <Separator />

        {/* Quality & Testing Navigation */}
        {renderNavSection(qualityNavigation, "Quality & Testing")}

        <Separator />

        {/* Policy & Governance Navigation */}
        {renderNavSection(policyNavigation, "Policy & Governance")}

        <Separator />

        {/* System Navigation */}
        {renderNavSection(systemNavigation, "System")}

        {/* Status Indicator */}
        <div className="px-7 py-2">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <div className="h-2 w-2 bg-green-500 rounded-full animate-pulse" />
            <span>System Online</span>
          </div>
        </div>
      </div>
    </div>
  )
}