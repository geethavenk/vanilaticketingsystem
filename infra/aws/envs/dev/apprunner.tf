# Roles come from the bootstrap layer, so this layer never needs IAM write
# access — which is what lets the deploy role deny IAM outright.
data "aws_iam_role" "instance" {
  name = "${local.name}-apprunner-instance"
}

data "aws_iam_role" "ecr_access" {
  name = "${local.name}-apprunner-ecr"
}

resource "aws_apprunner_vpc_connector" "main" {
  vpc_connector_name = local.name
  subnets            = aws_subnet.private[*].id
  security_groups    = [aws_security_group.app.id]
}

# ---------------------------------------------------------------------------
# The service.
#
# Skipped entirely when image_tag is empty. On a first apply there is no image
# in ECR yet, and App Runner cannot be created pointing at nothing — so the
# sequence is: apply (creates everything else) → push an image → apply again
# with the tag.
# ---------------------------------------------------------------------------

resource "aws_apprunner_service" "main" {
  count = var.image_tag == "" ? 0 : 1

  service_name = local.name

  source_configuration {
    auto_deployments_enabled = false # deploys are deliberate, never on push

    authentication_configuration {
      access_role_arn = data.aws_iam_role.ecr_access.arn
    }

    image_repository {
      image_identifier      = "${aws_ecr_repository.app.repository_url}:${var.image_tag}"
      image_repository_type = "ECR"

      image_configuration {
        port = "8000"

        runtime_environment_variables = {
          ENVIRONMENT     = var.environment
          STORAGE_BACKEND = "s3"
          STORAGE_BUCKET  = aws_s3_bucket.attachments.id
          AWS_REGION      = var.region
          ADMIN_EMAIL     = var.admin_email
          ADMIN_NAME      = var.admin_name
        }

        # Resolved by App Runner using the instance role, outside the VPC —
        # which is why no Secrets Manager interface endpoint is needed.
        runtime_environment_secrets = {
          DATABASE_URL   = aws_secretsmanager_secret.database_url.arn
          JWT_SECRET     = aws_secretsmanager_secret.jwt.arn
          ADMIN_PASSWORD = aws_secretsmanager_secret.admin_password.arn
        }
      }
    }
  }

  instance_configuration {
    cpu               = var.app_cpu
    memory            = var.app_memory
    instance_role_arn = data.aws_iam_role.instance.arn
  }

  network_configuration {
    egress_configuration {
      egress_type       = "VPC"
      vpc_connector_arn = aws_apprunner_vpc_connector.main.arn
    }

    # The service itself is reachable from the internet — it is the customer
    # portal. Only its *outbound* traffic goes through the private VPC.
    ingress_configuration {
      is_publicly_accessible = true
    }
  }

  health_check_configuration {
    protocol            = "HTTP"
    path                = "/health"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 1
    unhealthy_threshold = 5
  }

  depends_on = [aws_db_instance.main]
}

# App Runner creates its own log groups. Declaring them keeps retention short
# and, more usefully, means `terraform destroy` takes them with it instead of
# leaving them behind.
resource "aws_cloudwatch_log_group" "service" {
  name              = "/aws/apprunner/${local.name}/service"
  retention_in_days = var.log_retention_days
}
