# ---------------------------------------------------------------------------
# GitHub Actions identity
#
# OIDC rather than an access key: each workflow run mints a short-lived token,
# so there is no long-lived AWS credential stored in GitHub at all (S4).
# ---------------------------------------------------------------------------

data "aws_iam_openid_connect_provider" "github" {
  count = var.create_oidc_provider ? 0 : 1
  url   = "https://token.actions.githubusercontent.com"
}

resource "aws_iam_openid_connect_provider" "github" {
  count          = var.create_oidc_provider ? 1 : 0
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
  # AWS validates the provider's certificate chain itself; the thumbprint is
  # retained only because the API still requires the field.
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1"]
}

locals {
  oidc_provider_arn = var.create_oidc_provider ? aws_iam_openid_connect_provider.github[0].arn : data.aws_iam_openid_connect_provider.github[0].arn
}

data "aws_iam_policy_document" "deploy_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [local.oidc_provider_arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    # Gated on the GitHub *Environment*, not just the repository.
    #
    # This repo is public, so anyone can open a pull request. Trusting
    # `pull_request` — or even the repo generally — would hand AWS access to
    # arbitrary submitted workflow code. Requiring `environment:<name>` means
    # only a run that GitHub has admitted to that environment gets a token,
    # and the environment can require your approval first.
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${var.github_repo}:environment:${var.environment}"]
    }
  }
}

resource "aws_iam_role" "deploy" {
  name                 = "${local.name}-deploy"
  description          = "Assumed by GitHub Actions to provision and deploy ${local.name}."
  assume_role_policy   = data.aws_iam_policy_document.deploy_trust.json
  max_session_duration = 3600
}

# ---------------------------------------------------------------------------
# What the deploy role may do
#
# Terraform needs broad create/delete across a handful of services — there is
# no honest way to make that narrow. What is achievable, and worth more than
# a long allow-list, is bounding the blast radius:
#
#   * one region only
#   * no IAM writes at all, so it cannot grant itself anything
#   * no access to billing, Organizations or account settings
#
# The IAM roles this environment needs are created here, once, by you. That is
# why the deploy role never needs iam:CreateRole — privilege escalation is
# absent by construction rather than mitigated by a permissions boundary.
# ---------------------------------------------------------------------------

data "aws_iam_policy_document" "deploy" {
  statement {
    sid    = "ProvisionTheEnvironment"
    effect = "Allow"
    actions = [
      "ec2:*",            # VPC, subnets, security groups, endpoints
      "rds:*",            # the database
      "s3:*",             # attachments bucket + terraform state
      "secretsmanager:*", # database credentials, JWT signing key
      "apprunner:*",      # the container service
      "ecr:*",            # the image it runs
      "logs:*",           # CloudWatch log groups
      "cloudwatch:*",     # alarms
      "application-autoscaling:*",
    ]
    resources = ["*"]

    condition {
      test     = "StringEquals"
      variable = "aws:RequestedRegion"
      values   = [var.region]
    }
  }

  # Read-only IAM: Terraform must look up the roles below to attach them.
  statement {
    sid       = "ReadIamForPlanning"
    effect    = "Allow"
    actions   = ["iam:Get*", "iam:List*"]
    resources = ["*"]
  }

  # Handing a role to App Runner, limited to exactly the two roles created
  # here. Without the service condition, PassRole is a privilege-escalation
  # route in its own right.
  statement {
    sid     = "PassTheAppRunnerRoles"
    effect  = "Allow"
    actions = ["iam:PassRole"]
    resources = [
      aws_iam_role.apprunner_instance.arn,
      aws_iam_role.apprunner_ecr_access.arn,
    ]

    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["tasks.apprunner.amazonaws.com", "build.apprunner.amazonaws.com"]
    }
  }

  statement {
    sid    = "NeverTheseRegardlessOfAnythingAbove"
    effect = "Deny"
    actions = [
      "iam:Create*",
      "iam:Delete*",
      "iam:Attach*",
      "iam:Detach*",
      "iam:Put*",
      "iam:Update*",
      "iam:TagRole",
      "iam:*LoginProfile",
      "iam:*AccessKey*",
      "organizations:*",
      "account:*",
      "aws-portal:*",
      "ce:*",
      "budgets:Modify*",
      "sts:AssumeRole",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "${local.name}-deploy"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}

# ---------------------------------------------------------------------------
# Roles the running application uses
#
# Created here so the deploy role never needs IAM write access. Their policies
# reference resources by name pattern, since those resources are created later
# in envs/dev.
# ---------------------------------------------------------------------------

data "aws_iam_policy_document" "apprunner_build_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["build.apprunner.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "apprunner_ecr_access" {
  name               = "${local.name}-apprunner-ecr"
  description        = "Lets App Runner pull the application image from ECR."
  assume_role_policy = data.aws_iam_policy_document.apprunner_build_trust.json
}

resource "aws_iam_role_policy_attachment" "apprunner_ecr_access" {
  role       = aws_iam_role.apprunner_ecr_access.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
}

data "aws_iam_policy_document" "apprunner_instance_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["tasks.apprunner.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "apprunner_instance" {
  name               = "${local.name}-apprunner-instance"
  description        = "The identity the running container has."
  assume_role_policy = data.aws_iam_policy_document.apprunner_instance_trust.json
}

data "aws_iam_policy_document" "apprunner_instance" {
  # Attachments only. The application never lists or deletes buckets.
  statement {
    sid       = "AttachmentsBucket"
    effect    = "Allow"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["arn:aws:s3:::${local.name}-attachments-*/*"]
  }

  statement {
    sid       = "AttachmentsBucketListing"
    effect    = "Allow"
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${local.name}-attachments-*"]
  }

  # Read its own secrets, nothing else's.
  statement {
    sid       = "OwnSecrets"
    effect    = "Allow"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = ["arn:aws:secretsmanager:${var.region}:${data.aws_caller_identity.current.account_id}:secret:${local.name}/*"]
  }
}

resource "aws_iam_role_policy" "apprunner_instance" {
  name   = "${local.name}-apprunner-instance"
  role   = aws_iam_role.apprunner_instance.id
  policy = data.aws_iam_policy_document.apprunner_instance.json
}
