# AWS Cost Management Module Variables

variable "budget_limit" {
  description = "Monthly budget limit in USD"
  type        = number
  default     = 5000
}

variable "budget_alert_threshold" {
  description = "Budget alert threshold percentage"
  type        = number
  default     = 80
}

variable "eks_budget_limit" {
  description = "EKS specific budget limit in USD"
  type        = number
  default     = 2000
}

variable "rds_budget_limit" {
  description = "RDS specific budget limit in USD"
  type        = number
  default     = 1500
}

variable "notification_email" {
  description = "Email address for cost notifications"
  type        = string
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default     = {}
}