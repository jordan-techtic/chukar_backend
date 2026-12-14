#!/usr/bin/env bash
# Bootstrap the application S3 bucket with the AWS CLI when Terraform is not available.
# Prefer infra/terraform (it also creates IAM, log group and secret). See docs/infrastructure.md.
# Usage: S3_BUCKET_NAME=chukar-prod-assets AWS_REGION=us-east-1 scripts/create_s3_bucket.sh
set -euo pipefail

BUCKET="${S3_BUCKET_NAME:?Set S3_BUCKET_NAME}"
REGION="${AWS_REGION:-us-east-1}"

if [ "${REGION}" = "us-east-1" ]; then
  aws s3api create-bucket --bucket "${BUCKET}" --region "${REGION}"
else
  aws s3api create-bucket --bucket "${BUCKET}" --region "${REGION}" \
    --create-bucket-configuration "LocationConstraint=${REGION}"
fi

aws s3api put-public-access-block --bucket "${BUCKET}" --public-access-block-configuration \
  "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
aws s3api put-bucket-ownership-controls --bucket "${BUCKET}" \
  --ownership-controls 'Rules=[{ObjectOwnership=BucketOwnerEnforced}]'
aws s3api put-bucket-encryption --bucket "${BUCKET}" --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"},"BucketKeyEnabled":true}]}'
aws s3api put-bucket-versioning --bucket "${BUCKET}" --versioning-configuration Status=Enabled
aws s3api put-bucket-lifecycle-configuration --bucket "${BUCKET}" --lifecycle-configuration '{
  "Rules": [
    {"ID": "expire-healthchecks", "Status": "Enabled", "Filter": {"Prefix": "healthchecks/"},
     "Expiration": {"Days": 1}, "NoncurrentVersionExpiration": {"NoncurrentDays": 1}},
    {"ID": "noncurrent-versions", "Status": "Enabled", "Filter": {},
     "NoncurrentVersionExpiration": {"NoncurrentDays": 30},
     "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7}}
  ]}'

echo "Created bucket ${BUCKET} in ${REGION} (private, SSE-S3, versioned, lifecycle rules)."
echo "Set S3_BUCKET_NAME=${BUCKET} in the application environment."
