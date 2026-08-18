resource "aws_db_subnet_group" "main" {
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
}

resource "random_password" "db" {
  length = 32
  # RDS rejects several punctuation characters in a master password, and a
  # URL-encoded password in a connection string is its own source of pain.
  special = false
}

resource "aws_db_instance" "main" {
  identifier     = local.name
  engine         = "postgres"
  engine_version = "16"
  instance_class = var.db_instance_class

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  db_name  = "ticketing"
  username = "ticketing"
  password = random_password.db.result

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.database.id]

  # Never reachable from the internet (RULES.md I4). The subnets have no
  # route out either, so this is belt and braces.
  publicly_accessible = false

  # --- disposable-environment settings -------------------------------------
  # These are deliberately the opposite of what production wants. This
  # environment exists to be destroyed and rebuilt; each of these would
  # otherwise block or complicate that, or leave something behind that bills.

  backup_retention_period = 0     # no automated backups to leave behind
  skip_final_snapshot     = true  # a final snapshot outlives the instance and costs
  deletion_protection     = false # would make `terraform destroy` fail
  apply_immediately       = true  # no waiting for a maintenance window

  # Free-tier-friendly and unnecessary here.
  performance_insights_enabled = false
  monitoring_interval          = 0
  multi_az                     = false

  auto_minor_version_upgrade = true

  lifecycle {
    ignore_changes = [engine_version] # AWS applies minor upgrades itself
  }
}

# ---------------------------------------------------------------------------
# The connection string, as a secret.
#
# Assembled here rather than passed as separate environment variables so the
# application receives exactly one value and nothing is reconstructed at
# runtime. The password is in Terraform state — which is why the state bucket
# is private and encrypted.
# ---------------------------------------------------------------------------

resource "aws_secretsmanager_secret" "database_url" {
  name = "${local.name}/database-url"

  # Immediate deletion. The default 30-day recovery window keeps the *name*
  # reserved, so a rebuild would fail with a confusing "already scheduled for
  # deletion" error until the window expired.
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "database_url" {
  secret_id = aws_secretsmanager_secret.database_url.id
  secret_string = format(
    "postgresql+psycopg://%s:%s@%s/%s",
    aws_db_instance.main.username,
    random_password.db.result,
    aws_db_instance.main.endpoint,
    aws_db_instance.main.db_name,
  )
}
