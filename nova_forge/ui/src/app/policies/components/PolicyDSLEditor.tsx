"use client"

import { useState, useRef, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { Badge } from "@/components/ui/badge"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  CheckCircle,
  XCircle,
  AlertTriangle,
  Play,
  Save,
  Copy,
  FileText,
  Lightbulb,
  Code2,
  Plus
} from "lucide-react"

interface PolicyValidationError {
  line: number
  column: number
  message: string
  severity: "error" | "warning" | "info"
}

interface PolicyDSLEditorProps {
  initialValue?: string
  onChange?: (value: string) => void
  onValidationChange?: (errors: PolicyValidationError[]) => void
  readOnly?: boolean
}

const POLICY_DSL_TEMPLATE = `# Nova Forge Policy DSL Example
# Define governance policies using simple, readable syntax

policy "resource_limits" {
  description = "Enforce resource usage limits"

  rule "cpu_limit" {
    condition = "deployment.resources.cpu > 4"
    action = "deny"
    message = "CPU limit exceeded. Maximum 4 cores allowed."
  }

  rule "memory_limit" {
    condition = "deployment.resources.memory > '8Gi'"
    action = "warn"
    message = "High memory usage detected. Consider optimization."
  }
}

policy "security_compliance" {
  description = "Security and compliance requirements"

  rule "no_root_containers" {
    condition = "container.securityContext.runAsUser == 0"
    action = "deny"
    message = "Containers must not run as root user"
  }

  rule "require_resource_limits" {
    condition = "!has(container.resources.limits)"
    action = "deny"
    message = "All containers must specify resource limits"
  }
}

# Quality Gates Integration
policy "quality_gates" {
  description = "Automated quality enforcement"

  rule "test_coverage" {
    condition = "quality.testCoverage < 80"
    action = "block_deployment"
    message = "Test coverage must be at least 80%"
  }

  rule "security_scan" {
    condition = "security.vulnerabilities.critical > 0"
    action = "deny"
    message = "Critical security vulnerabilities must be resolved"
  }
}`

const DSL_SYNTAX_GUIDE = [
  {
    section: "Basic Structure",
    items: [
      { syntax: "policy \"name\" { ... }", description: "Define a policy with a unique name" },
      { syntax: "rule \"name\" { ... }", description: "Define a rule within a policy" },
      { syntax: "description = \"text\"", description: "Add description to policies and rules" }
    ]
  },
  {
    section: "Conditions",
    items: [
      { syntax: "condition = \"expression\"", description: "Define when a rule applies" },
      { syntax: "deployment.resources.cpu > 4", description: "Compare numeric values" },
      { syntax: "container.image contains \"latest\"", description: "String operations" },
      { syntax: "has(object.field)", description: "Check if field exists" }
    ]
  },
  {
    section: "Actions",
    items: [
      { syntax: "action = \"deny\"", description: "Block the operation" },
      { syntax: "action = \"warn\"", description: "Show warning but allow" },
      { syntax: "action = \"block_deployment\"", description: "Prevent deployment" },
      { syntax: "action = \"require_approval\"", description: "Require manual approval" }
    ]
  }
]

const EXAMPLE_POLICIES = [
  {
    name: "Resource Management",
    description: "CPU, memory, and storage limits",
    code: `policy "resource_management" {
  description = "Enforce resource allocation policies"

  rule "cpu_limit" {
    condition = "sum(containers[].resources.limits.cpu) > 8"
    action = "deny"
    message = "Total CPU allocation cannot exceed 8 cores"
  }

  rule "memory_efficiency" {
    condition = "container.resources.requests.memory / container.resources.limits.memory < 0.5"
    action = "warn"
    message = "Memory request is less than 50% of limit - consider optimization"
  }
}`
  },
  {
    name: "Security Baseline",
    description: "Core security requirements",
    code: `policy "security_baseline" {
  description = "Essential security controls"

  rule "no_privileged" {
    condition = "container.securityContext.privileged == true"
    action = "deny"
    message = "Privileged containers are not allowed"
  }

  rule "readonly_root" {
    condition = "!container.securityContext.readOnlyRootFilesystem"
    action = "warn"
    message = "Consider making root filesystem read-only"
  }
}`
  },
  {
    name: "CI/CD Quality Gates",
    description: "Automated quality checks",
    code: `policy "cicd_quality" {
  description = "Quality gates for deployment pipeline"

  rule "code_coverage" {
    condition = "pipeline.tests.coverage < 85"
    action = "block_deployment"
    message = "Code coverage must be at least 85%"
  }

  rule "security_scan_passed" {
    condition = "security.scan.status != 'passed'"
    action = "require_approval"
    message = "Security scan failed - approval required"
  }
}`
  }
]

export function PolicyDSLEditor({
  initialValue = POLICY_DSL_TEMPLATE,
  onChange,
  onValidationChange,
  readOnly = false
}: PolicyDSLEditorProps) {
  const [value, setValue] = useState(initialValue)
  const [errors, setErrors] = useState<PolicyValidationError[]>([])
  const [isValidating, setIsValidating] = useState(false)
  const [activeTab, setActiveTab] = useState("editor")
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  // Simple validation function (in real implementation, this would be more sophisticated)
  const validatePolicy = (policyCode: string): PolicyValidationError[] => {
    const lines = policyCode.split('\n')
    const validationErrors: PolicyValidationError[] = []

    lines.forEach((line, index) => {
      const lineNumber = index + 1
      const trimmedLine = line.trim()

      // Skip comments and empty lines
      if (trimmedLine.startsWith('#') || trimmedLine === '') return

      // Check for missing quotes in strings
      if (trimmedLine.includes('=') && !trimmedLine.includes('"') && !trimmedLine.includes("'")) {
        const hasStringValue = trimmedLine.split('=')[1]?.trim()
        if (hasStringValue && isNaN(Number(hasStringValue)) && hasStringValue !== 'true' && hasStringValue !== 'false') {
          validationErrors.push({
            line: lineNumber,
            column: trimmedLine.indexOf('=') + 2,
            message: "String values should be enclosed in quotes",
            severity: "warning"
          })
        }
      }

      // Check for unclosed braces
      const openBraces = (line.match(/{/g) || []).length
      const closeBraces = (line.match(/}/g) || []).length
      if (openBraces > closeBraces && !line.includes('"')) {
        // This is a simple check - real parser would be more sophisticated
      }

      // Check for unknown actions
      if (trimmedLine.includes('action =')) {
        const actionMatch = trimmedLine.match(/action\s*=\s*"([^"]+)"/)
        if (actionMatch) {
          const action = actionMatch[1]
          const validActions = ['deny', 'warn', 'allow', 'block_deployment', 'require_approval']
          if (!validActions.includes(action)) {
            validationErrors.push({
              line: lineNumber,
              column: trimmedLine.indexOf(action),
              message: `Unknown action "${action}". Valid actions: ${validActions.join(', ')}`,
              severity: "error"
            })
          }
        }
      }

      // Check for required fields in rules
      if (trimmedLine.includes('rule ') && trimmedLine.includes('{')) {
        // This would require more sophisticated parsing in a real implementation
      }
    })

    return validationErrors
  }

  const handleValueChange = (newValue: string) => {
    setValue(newValue)
    onChange?.(newValue)

    // Debounced validation
    setIsValidating(true)
    setTimeout(() => {
      const validationErrors = validatePolicy(newValue)
      setErrors(validationErrors)
      onValidationChange?.(validationErrors)
      setIsValidating(false)
    }, 500)
  }

  const insertExample = (exampleCode: string) => {
    if (textareaRef.current) {
      const textarea = textareaRef.current
      const start = textarea.selectionStart
      const end = textarea.selectionEnd
      const newValue = value.substring(0, start) + '\n\n' + exampleCode + '\n\n' + value.substring(end)
      handleValueChange(newValue)

      // Focus and set cursor position
      setTimeout(() => {
        textarea.focus()
        textarea.setSelectionRange(start + exampleCode.length + 4, start + exampleCode.length + 4)
      }, 10)
    }
  }

  const copyToClipboard = () => {
    navigator.clipboard.writeText(value)
  }

  const getErrorsForLine = (lineNumber: number) => {
    return errors.filter(error => error.line === lineNumber)
  }

  const formatLineNumber = (lineNumber: number) => {
    const lineErrors = getErrorsForLine(lineNumber)
    const hasError = lineErrors.some(e => e.severity === 'error')
    const hasWarning = lineErrors.some(e => e.severity === 'warning')

    return (
      <span className={`inline-flex items-center justify-end w-8 pr-2 text-xs ${
        hasError ? 'text-red-500' : hasWarning ? 'text-yellow-500' : 'text-muted-foreground'
      }`}>
        {lineNumber}
        {hasError && <XCircle className="h-3 w-3 ml-1" />}
        {!hasError && hasWarning && <AlertTriangle className="h-3 w-3 ml-1" />}
      </span>
    )
  }

  return (
    <div className="space-y-4">
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <div className="flex items-center justify-between">
          <TabsList>
            <TabsTrigger value="editor">Editor</TabsTrigger>
            <TabsTrigger value="examples">Examples</TabsTrigger>
            <TabsTrigger value="syntax">Syntax Guide</TabsTrigger>
            <TabsTrigger value="validation">
              Validation
              {errors.length > 0 && (
                <Badge variant="secondary" className="ml-2">
                  {errors.length}
                </Badge>
              )}
            </TabsTrigger>
          </TabsList>

          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={copyToClipboard}>
              <Copy className="h-4 w-4 mr-2" />
              Copy
            </Button>
            {!readOnly && (
              <Button size="sm">
                <Save className="h-4 w-4 mr-2" />
                Save Policy
              </Button>
            )}
          </div>
        </div>

        <TabsContent value="editor" className="space-y-4">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Code2 className="h-5 w-5" />
                    Policy DSL Editor
                  </CardTitle>
                  <CardDescription>
                    Define governance policies using Nova Forge Policy DSL
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  {isValidating && (
                    <Badge variant="secondary">Validating...</Badge>
                  )}
                  {!isValidating && errors.length === 0 && (
                    <Badge variant="default" className="text-green-700 bg-green-50">
                      <CheckCircle className="h-3 w-3 mr-1" />
                      Valid
                    </Badge>
                  )}
                  {!isValidating && errors.length > 0 && (
                    <Badge variant="destructive">
                      <XCircle className="h-3 w-3 mr-1" />
                      {errors.length} Error{errors.length !== 1 ? 's' : ''}
                    </Badge>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <div className="relative">
                <div className="flex">
                  {/* Line numbers */}
                  <div className="flex flex-col bg-muted/50 px-2 py-3 text-xs font-mono border-r">
                    {value.split('\n').map((_, index) => (
                      <div key={index} className="h-5 flex items-center">
                        {formatLineNumber(index + 1)}
                      </div>
                    ))}
                  </div>

                  {/* Editor */}
                  <Textarea
                    ref={textareaRef}
                    value={value}
                    onChange={(e) => handleValueChange(e.target.value)}
                    className="font-mono text-sm border-0 border-l resize-none min-h-[500px] focus:outline-none rounded-l-none"
                    placeholder="Enter your policy definitions here..."
                    readOnly={readOnly}
                  />
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="examples" className="space-y-4">
          <div className="grid gap-4">
            {EXAMPLE_POLICIES.map((example, index) => (
              <Card key={index}>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="text-lg">{example.name}</CardTitle>
                      <CardDescription>{example.description}</CardDescription>
                    </div>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => insertExample(example.code)}
                    >
                      <Plus className="h-4 w-4 mr-2" />
                      Insert
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  <pre className="text-xs bg-muted p-3 rounded-md overflow-x-auto">
                    <code>{example.code}</code>
                  </pre>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="syntax" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-5 w-5" />
                DSL Syntax Reference
              </CardTitle>
              <CardDescription>
                Complete reference for Nova Forge Policy DSL syntax
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-6">
                {DSL_SYNTAX_GUIDE.map((section, index) => (
                  <div key={index}>
                    <h4 className="font-semibold mb-3">{section.section}</h4>
                    <div className="space-y-2">
                      {section.items.map((item, itemIndex) => (
                        <div key={itemIndex} className="grid gap-2 p-3 bg-muted/50 rounded-md">
                          <code className="text-sm font-mono text-blue-600 dark:text-blue-400">
                            {item.syntax}
                          </code>
                          <p className="text-sm text-muted-foreground">
                            {item.description}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="validation" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <CheckCircle className="h-5 w-5" />
                Validation Results
              </CardTitle>
              <CardDescription>
                Policy validation errors and warnings
              </CardDescription>
            </CardHeader>
            <CardContent>
              {errors.length === 0 ? (
                <Alert>
                  <CheckCircle className="h-4 w-4" />
                  <AlertTitle>Policy Valid</AlertTitle>
                  <AlertDescription>
                    No validation errors found. Your policy is ready to be saved.
                  </AlertDescription>
                </Alert>
              ) : (
                <ScrollArea className="h-64">
                  <div className="space-y-2">
                    {errors.map((error, index) => (
                      <Alert key={index} variant={error.severity === 'error' ? 'destructive' : 'default'}>
                        <div className="flex items-start gap-2">
                          {error.severity === 'error' && <XCircle className="h-4 w-4 text-red-500" />}
                          {error.severity === 'warning' && <AlertTriangle className="h-4 w-4 text-yellow-500" />}
                          {error.severity === 'info' && <Lightbulb className="h-4 w-4 text-blue-500" />}
                          <div className="flex-1">
                            <AlertTitle className="text-sm">
                              Line {error.line}, Column {error.column}
                            </AlertTitle>
                            <AlertDescription className="text-sm">
                              {error.message}
                            </AlertDescription>
                          </div>
                        </div>
                      </Alert>
                    ))}
                  </div>
                </ScrollArea>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}