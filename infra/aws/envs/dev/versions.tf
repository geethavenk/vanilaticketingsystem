terraform {
  required_version = ">= 1.10"

  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 5.80" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }

  # The bucket name contains the account ID, so it is supplied at init time
  # from backend.hcl (gitignored) rather than committed to a public repo:
  #
  #   terraform init -backend-config=backend.hcl
  #
  backend "s3" {
    key    = "envs/dev/terraform.tfstate"
    region = "eu-central-1"
    # Locking via S3 conditional writes — no DynamoDB table to pay for or
    # forget to delete (Terraform >= 1.10).
    use_lockfile = true
    encrypt      = true
  }
}

provider "aws" {
  region  = var.region
  profile = var.profile

  default_tags {
    tags = {
      project    = var.project
      env        = var.environment
      managed-by = "terraform"
      layer      = "env"
    }
  }
}
