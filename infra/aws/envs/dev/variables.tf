variable "project" {
  type    = string
  default = "ticketing"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "region" {
  type    = string
  default = "eu-central-1"
}

variable "profile" {
  description = "Local AWS profile. Ignored in CI, which assumes the deploy role."
  type        = string
  default     = null
}

variable "image_tag" {
  description = <<-EOT
    Image tag in ECR to run. Leave empty on the very first apply: the ECR
    repository does not exist yet, so there is no image for App Runner to
    start from. Everything else is created, you push an image, then apply
    again with the tag.
  EOT
  type        = string
  default     = ""
}

variable "db_instance_class" {
  description = "Smallest that runs Postgres comfortably. ~$0.018/hour."
  type        = string
  default     = "db.t4g.micro"
}

variable "app_cpu" {
  description = "App Runner vCPU (1024 = 1 vCPU)."
  type        = string
  default     = "256"
}

variable "app_memory" {
  type    = string
  default = "512"
}

variable "log_retention_days" {
  description = "Short by design — this environment is disposable."
  type        = number
  default     = 1
}

variable "admin_email" {
  description = "Address that becomes the first admin. Identity only — the password is generated into Secrets Manager."
  type        = string
  default     = ""
}

variable "admin_name" {
  type    = string
  default = "Administrator"
}
