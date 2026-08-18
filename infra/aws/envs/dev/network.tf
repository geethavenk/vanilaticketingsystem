locals {
  name = "${var.project}-${var.environment}"
}

data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" {
  state = "available"
}

# ---------------------------------------------------------------------------
# A deliberately internet-less VPC.
#
# There is no internet gateway and no NAT gateway, because nothing here needs
# outbound internet:
#
#   * App Runner pulls the image and resolves secrets on its own
#     infrastructure, outside this VPC
#   * the application reaches S3 through the gateway endpoint below
#   * the application makes no other outbound calls
#
# That matters for cost as much as for security. A NAT gateway is ~$32/month —
# more than everything else in this environment combined, and the usual reason
# a personal AWS project gets an unexpected bill. Every resource in this file
# is free.
# ---------------------------------------------------------------------------

resource "aws_vpc" "main" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = local.name }
}

# Two AZs because an RDS subnet group requires it, even for a single instance.
resource "aws_subnet" "private" {
  count = 2

  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(aws_vpc.main.cidr_block, 8, count.index)
  availability_zone = data.aws_availability_zones.available.names[count.index]

  tags = { Name = "${local.name}-private-${count.index}" }
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id
  # No routes: there is nowhere outside the VPC to go, by design.
  tags = { Name = "${local.name}-private" }
}

resource "aws_route_table_association" "private" {
  count          = length(aws_subnet.private)
  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private.id
}

# Gateway endpoint — free, unlike the interface kind. This is what lets the
# application reach the attachments bucket without a NAT gateway.
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [aws_route_table.private.id]

  tags = { Name = "${local.name}-s3" }
}

# ---------------------------------------------------------------------------
# Security groups — the app may reach the database, and nothing else may.
# ---------------------------------------------------------------------------

resource "aws_security_group" "app" {
  name        = "${local.name}-app"
  description = "App Runner VPC connector."
  vpc_id      = aws_vpc.main.id

  egress {
    description = "Outbound to anywhere inside the VPC (database, S3 endpoint)."
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = [aws_vpc.main.cidr_block]
  }

  # The S3 gateway endpoint resolves to AWS-owned prefixes outside the VPC
  # CIDR, so it needs its own rule.
  egress {
    description     = "S3 via the gateway endpoint."
    from_port       = 443
    to_port         = 443
    protocol        = "tcp"
    prefix_list_ids = [aws_vpc_endpoint.s3.prefix_list_id]
  }

  tags = { Name = "${local.name}-app" }
}

resource "aws_security_group" "database" {
  name        = "${local.name}-db"
  description = "PostgreSQL. Reachable only from the application."
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "Postgres from the app only."
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }

  # No egress rules at all: the database has no reason to initiate anything.

  tags = { Name = "${local.name}-db" }
}
