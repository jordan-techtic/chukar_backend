#!/usr/bin/env bash
# DevOps: create and tag the application S3 bucket (adjust BUCKET and REGION).
set -euo pipefail

BUCKET="${S3_BUCKET_NAME:-my-app-bucket}"
REGION="${AWS_REGION:-us-east-1}"

if [ "${REGION}" = "us-east-1" ]; then
  aws s3api create-bucket --bucket "${BUCKET}" --region "${REGION}"
else
  aws s3api create-bucket \
    --bucket "${BUCKET}" \
    --region "${REGION}" \
    --create-bucket-configuration "LocationConstraint=${REGION}"
fi

echo "Created bucket ${BUCKET} in ${REGION}"
echo "Set S3_BUCKET_NAME=${BUCKET} in the application environment."