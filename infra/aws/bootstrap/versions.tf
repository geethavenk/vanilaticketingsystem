terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  # Bootstrap keeps LOCAL state on purpose: it is what creates the state
  # bucket, so it cannot store its state there on the first run. After the
  # first apply you may migrate it in — see README.md. terraform.tfstate is
  # gitignored either way.
}

provider "aws" {
  region  = var.region
  profile = var.profile

  # Every resource is attributable and cleanly destroyable (RULES.md I7).
  default_tags {
    tags = {
      project    = var.project
      managed-by = "terraform"
      layer      = "bootstrap"
    }
  }
}
