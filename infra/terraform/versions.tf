# Minimal AWS infrastructure for the Chukar backend (CF-286/287/288).
# See docs/infrastructure.md. State backend is intentionally not configured here:
# add an S3/DynamoDB (or Terraform Cloud) backend block before using this for real.
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = merge(
      {
        Project     = "chukar-backend"
        Environment = var.environment
        ManagedBy   = "terraform"
      },
      var.extra_tags,
    )
  }
}
