variable "project" {
  description = "Prefix for every resource name."
  type        = string
  default     = "ticketing"
}

variable "environment" {
  description = "Environment this deploy role may manage."
  type        = string
  default     = "dev"
}

variable "region" {
  description = "AWS region. The deploy role is restricted to this region."
  type        = string
  default     = "eu-central-1"
}

variable "profile" {
  description = "Local AWS CLI profile to apply with."
  type        = string
  default     = "personal"
}

variable "github_repo" {
  description = "owner/repo allowed to assume the deploy role."
  type        = string

  validation {
    condition     = can(regex("^[^/]+/[^/]+$", var.github_repo))
    error_message = "Must be in owner/repo form, e.g. geethavenk/vanilaticketingsystem."
  }
}

variable "alert_email" {
  description = "Where budget alerts are sent. You must confirm the SNS-style subscription email AWS sends."
  type        = string

  validation {
    condition     = can(regex("^[^@]+@[^@]+\\.[^@]+$", var.alert_email))
    error_message = "Must be an email address."
  }
}

variable "monthly_budget_usd" {
  description = <<-EOT
    Monthly spend that triggers an alert. This is a "did I forget to destroy
    it?" tripwire, not a spending plan — the dev environment costs roughly
    $0.05/hour while it exists and nothing when destroyed.
  EOT
  type        = number
  default     = 10
}

variable "create_oidc_provider" {
  description = <<-EOT
    Create the GitHub OIDC provider, or reuse an existing one. An account can
    only have one provider per URL, so set this to false if you have already
    connected GitHub to this account for another project.
  EOT
  type        = bool
  default     = true
}
