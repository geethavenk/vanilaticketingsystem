# ---------------------------------------------------------------------------
# Attachments
#
# Never publicly readable. Downloads go through the API, which re-checks that
# the caller owns the ticket — see ARCHITECTURE.md. A public bucket would
# route around that check entirely.
# ---------------------------------------------------------------------------

resource "aws_s3_bucket" "attachments" {
  bucket = "${local.name}-attachments-${data.aws_caller_identity.current.account_id}"

  # Disposable environment: destroy should not fail because someone uploaded
  # a test file. Production would never set this.
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "attachments" {
  bucket                  = aws_s3_bucket.attachments.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "attachments" {
  bucket = aws_s3_bucket.attachments.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# ---------------------------------------------------------------------------
# Container image
# ---------------------------------------------------------------------------

resource "aws_ecr_repository" "app" {
  name = local.name

  # Images survive `terraform destroy` otherwise, and keep billing per GB.
  force_delete = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 5 images; older ones are just storage cost."
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 5
      }
      action = { type = "expire" }
    }]
  })
}

# ---------------------------------------------------------------------------
# JWT signing key
#
# Generated here so it never passes through a human's hands or a chat window.
# The application refuses to start if it sees the development default
# (see Settings.check_deployable).
# ---------------------------------------------------------------------------

resource "random_password" "jwt" {
  length  = 64
  special = false
}

resource "aws_secretsmanager_secret" "jwt" {
  name                    = "${local.name}/jwt-secret"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "jwt" {
  secret_id     = aws_secretsmanager_secret.jwt.id
  secret_string = random_password.jwt.result
}

# ---------------------------------------------------------------------------
# First admin
#
# Generated, never typed. The entrypoint uses it once on the first boot of a
# fresh database; after that bootstrap_admin refuses. Retrieve it with:
#
#   aws secretsmanager get-secret-value \
#     --secret-id ticketing-dev/admin-password --query SecretString --output text
# ---------------------------------------------------------------------------

resource "random_password" "admin" {
  length  = 24
  special = false
}

resource "aws_secretsmanager_secret" "admin_password" {
  name                    = "${local.name}/admin-password"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "admin_password" {
  secret_id     = aws_secretsmanager_secret.admin_password.id
  secret_string = random_password.admin.result
}
