output "deploy_role_arn" {
  description = "Set this as AWS_DEPLOY_ROLE_ARN in the GitHub repository."
  value       = aws_iam_role.deploy.arn
}

output "apprunner_instance_role_arn" {
  description = "Consumed by envs/dev."
  value       = aws_iam_role.apprunner_instance.arn
}

output "apprunner_ecr_access_role_arn" {
  description = "Consumed by envs/dev."
  value       = aws_iam_role.apprunner_ecr_access.arn
}

output "state_bucket" {
  description = "Terraform state bucket for envs/dev."
  value       = aws_s3_bucket.state.id
}

output "region" {
  value = var.region
}

output "next_steps" {
  value = <<-EOT

    Bootstrap complete. Nothing here bills meaningfully — leave it standing.

    1. Tell GitHub which role to assume:
         gh variable set AWS_DEPLOY_ROLE_ARN \
           --body "${aws_iam_role.deploy.arn}" \
           --repo ${var.github_repo}

    2. Create the '${var.environment}' GitHub Environment and add yourself as
       a required reviewer, so a deploy cannot run without your approval:
         https://github.com/${var.github_repo}/settings/environments

    3. Confirm the budget alert email AWS has sent to ${var.alert_email}.
       Unconfirmed means no alert when you forget to destroy something.

    4. Then the environment itself:  cd ../envs/dev
  EOT
}
