# AWS Cost Management Module
# Comprehensive cost optimization and monitoring for AWS resources

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

# =============================================================================
# COST BUDGETS AND ALERTS
# =============================================================================

# Monthly budget for the entire project
resource "aws_budgets_budget" "monthly_budget" {
  name         = "nova-forge-monthly-budget"
  budget_type  = "COST"
  limit_amount = var.budget_limit
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  time_period_start = "2023-01-01_00:00"

  cost_filters = {
    Tag = [
      "Project:Nova Forge"
    ]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                 = var.budget_alert_threshold
    threshold_type            = "PERCENTAGE"
    notification_type         = "ACTUAL"
    subscriber_email_addresses = [var.notification_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                 = 100
    threshold_type            = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.notification_email]
  }

  tags = var.tags
}

# Service-specific budgets
resource "aws_budgets_budget" "eks_budget" {
  name         = "nova-forge-eks-budget"
  budget_type  = "COST"
  limit_amount = var.eks_budget_limit
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filters = {
    Service = ["Amazon Elastic Kubernetes Service"]
    Tag = [
      "Project:Nova Forge"
    ]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                 = 80
    threshold_type            = "PERCENTAGE"
    notification_type         = "ACTUAL"
    subscriber_email_addresses = [var.notification_email]
  }

  tags = var.tags
}

resource "aws_budgets_budget" "rds_budget" {
  name         = "nova-forge-rds-budget"
  budget_type  = "COST"
  limit_amount = var.rds_budget_limit
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  cost_filters = {
    Service = ["Amazon Relational Database Service"]
    Tag = [
      "Project:Nova Forge"
    ]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                 = 80
    threshold_type            = "PERCENTAGE"
    notification_type         = "ACTUAL"
    subscriber_email_addresses = [var.notification_email]
  }

  tags = var.tags
}

# =============================================================================
# COST ANOMALY DETECTION
# =============================================================================

# Cost anomaly detector for unusual spending patterns
resource "aws_ce_anomaly_detector" "cost_anomaly_detector" {
  name         = "nova-forge-cost-anomaly-detector"
  detector_type = "DIMENSIONAL"

  specification = jsonencode({
    Dimension      = "SERVICE"
    MatchOptions   = ["EQUALS"]
    Values         = ["EC2-Instance", "RDS", "ElastiCache"]
    MetricType     = "BLENDED_COST"
  })

  tags = var.tags
}

# Cost anomaly subscription
resource "aws_ce_anomaly_subscription" "cost_anomaly_subscription" {
  name         = "nova-forge-cost-anomaly-subscription"
  frequency    = "DAILY"
  monitor_arn_list = [aws_ce_anomaly_detector.cost_anomaly_detector.arn]

  subscriber {
    type    = "EMAIL"
    address = var.notification_email
  }

  threshold_expression {
    and {
      dimension {
        key           = "ANOMALY_TOTAL_IMPACT_ABSOLUTE"
        values        = ["100"]
        match_options = ["GREATER_THAN_OR_EQUAL"]
      }
    }
  }

  tags = var.tags
}

# =============================================================================
# COST ALLOCATION TAGS
# =============================================================================

# Cost allocation tags for better cost tracking
resource "aws_ce_cost_category" "environment_cost_category" {
  name         = "NovaForgeEnvironment"
  rule_version = "CostCategoryExpression.v1"

  rule {
    value = "Production"
    rule {
      tag {
        key    = "Environment"
        values = ["production", "prod"]
      }
    }
  }

  rule {
    value = "Development"
    rule {
      tag {
        key    = "Environment"
        values = ["development", "dev", "staging"]
      }
    }
  }

  rule {
    value = "Shared"
    rule {
      tag {
        key    = "Component"
        values = ["monitoring", "backup", "security"]
      }
    }
  }

  tags = var.tags
}

# =============================================================================
# RESERVED INSTANCE RECOMMENDATIONS
# =============================================================================

# Reserved Instance recommendations (data source for reporting)
data "aws_ce_reservation_coverage" "ri_coverage" {
  time_period {
    start = formatdate("YYYY-MM-DD", timeadd(timestamp(), "-30d"))
    end   = formatdate("YYYY-MM-DD", timestamp())
  }

  group_by {
    type = "DIMENSION"
    key  = "SERVICE"
  }

  granularity = "MONTHLY"
}

# =============================================================================
# COST OPTIMIZATION LAMBDA FUNCTIONS
# =============================================================================

# Lambda function for automated cost optimization
data "archive_file" "cost_optimizer_zip" {
  type        = "zip"
  output_path = "/tmp/cost_optimizer.zip"
  source {
    content = templatefile("${path.module}/lambda/cost_optimizer.py", {
      sns_topic_arn = aws_sns_topic.cost_alerts.arn
    })
    filename = "lambda_function.py"
  }
}

resource "aws_lambda_function" "cost_optimizer" {
  filename         = data.archive_file.cost_optimizer_zip.output_path
  function_name    = "nova-forge-cost-optimizer"
  role            = aws_iam_role.cost_optimizer_role.arn
  handler         = "lambda_function.lambda_handler"
  source_code_hash = data.archive_file.cost_optimizer_zip.output_base64sha256
  runtime         = "python3.9"
  timeout         = 300

  environment {
    variables = {
      SNS_TOPIC_ARN = aws_sns_topic.cost_alerts.arn
      PROJECT_TAG   = "Nova Forge"
    }
  }

  tags = var.tags
}

# IAM role for cost optimizer Lambda
resource "aws_iam_role" "cost_optimizer_role" {
  name = "nova-forge-cost-optimizer-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })

  tags = var.tags
}

# IAM policy for cost optimizer Lambda
resource "aws_iam_role_policy" "cost_optimizer_policy" {
  name = "nova-forge-cost-optimizer-policy"
  role = aws_iam_role.cost_optimizer_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = "arn:aws:logs:*:*:*"
      },
      {
        Effect = "Allow"
        Action = [
          "ec2:DescribeInstances",
          "ec2:DescribeVolumes",
          "ec2:DescribeSnapshots",
          "ec2:StopInstances",
          "ec2:TerminateInstances",
          "ec2:DeleteVolume",
          "ec2:DeleteSnapshot",
          "rds:DescribeDBInstances",
          "rds:StopDBInstance",
          "elasticache:DescribeCacheClusters",
          "cost-explorer:GetCostAndUsage",
          "cost-explorer:GetRightsizingRecommendation",
          "sns:Publish"
        ]
        Resource = "*"
      }
    ]
  })
}

# CloudWatch event rule to trigger cost optimizer
resource "aws_cloudwatch_event_rule" "cost_optimizer_schedule" {
  name                = "nova-forge-cost-optimizer-schedule"
  description         = "Trigger cost optimizer daily"
  schedule_expression = "cron(0 6 * * ? *)"  # Daily at 6 AM UTC

  tags = var.tags
}

resource "aws_cloudwatch_event_target" "cost_optimizer_target" {
  rule      = aws_cloudwatch_event_rule.cost_optimizer_schedule.name
  target_id = "CostOptimizerTarget"
  arn       = aws_lambda_function.cost_optimizer.arn
}

resource "aws_lambda_permission" "allow_cloudwatch" {
  statement_id  = "AllowExecutionFromCloudWatch"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.cost_optimizer.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.cost_optimizer_schedule.arn
}

# =============================================================================
# SNS TOPIC FOR COST ALERTS
# =============================================================================

resource "aws_sns_topic" "cost_alerts" {
  name = "nova-forge-cost-alerts"

  tags = var.tags
}

resource "aws_sns_topic_subscription" "cost_email_alerts" {
  topic_arn = aws_sns_topic.cost_alerts.arn
  protocol  = "email"
  endpoint  = var.notification_email
}

# =============================================================================
# COST DASHBOARD
# =============================================================================

resource "aws_cloudwatch_dashboard" "cost_dashboard" {
  dashboard_name = "Nova-Forge-Cost-Dashboard"

  dashboard_body = jsonencode({
    widgets = [
      {
        type   = "metric"
        x      = 0
        y      = 0
        width  = 12
        height = 6

        properties = {
          metrics = [
            ["AWS/Billing", "EstimatedCharges", "Currency", "USD"]
          ]
          view    = "timeSeries"
          stacked = false
          region  = "us-east-1"
          title   = "Monthly Estimated Charges"
          period  = 86400
        }
      },
      {
        type   = "metric"
        x      = 0
        y      = 6
        width  = 6
        height = 6

        properties = {
          metrics = [
            ["AWS/EKS", "cluster_node_count", "ClusterName", "nova-forge-prod-eks"]
          ]
          view    = "timeSeries"
          stacked = false
          region  = var.aws_region
          title   = "EKS Node Count"
          period  = 300
        }
      }
    ]
  })
}

# =============================================================================
# OUTPUTS
# =============================================================================

output "budget_name" {
  description = "Name of the monthly budget"
  value       = aws_budgets_budget.monthly_budget.name
}

output "cost_anomaly_detector_arn" {
  description = "ARN of the cost anomaly detector"
  value       = aws_ce_anomaly_detector.cost_anomaly_detector.arn
}

output "sns_topic_arn" {
  description = "ARN of the SNS topic for cost alerts"
  value       = aws_sns_topic.cost_alerts.arn
}

output "cost_optimizer_function_name" {
  description = "Name of the cost optimizer Lambda function"
  value       = aws_lambda_function.cost_optimizer.function_name
}