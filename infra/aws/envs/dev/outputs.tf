output "app_url" {
  description = "The customer portal, once an image has been deployed."
  value       = length(aws_apprunner_service.main) > 0 ? "https://${aws_apprunner_service.main[0].service_url}" : "(no image deployed yet — push one, then apply with image_tag)"
}

output "ecr_repository_url" {
  description = "Push the application image here."
  value       = aws_ecr_repository.app.repository_url
}

output "attachments_bucket" {
  value = aws_s3_bucket.attachments.id
}

output "database_endpoint" {
  description = "Private — reachable only from the application."
  value       = aws_db_instance.main.endpoint
}

output "database_url_secret_arn" {
  description = "Read this to run migrations. Never print its value."
  value       = aws_secretsmanager_secret.database_url.arn
}

output "hourly_cost_estimate" {
  description = "Indicative only — check the AWS console for real figures."
  value       = "~$0.04-0.05/hour while running. `make aws-down` destroys it."
}
