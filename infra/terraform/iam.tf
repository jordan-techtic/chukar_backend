# Least-privilege policy for the app runtime role:
#   - S3: read/write only the app prefixes in the app bucket (+ ListBucket so missing
#     objects return 404 instead of 403)
#   - CloudWatch Logs: write streams/events in the app log group only
#   - Secrets Manager: read the app secret only

data "aws_iam_policy_document" "app" {
  statement {
    sid       = "ListAppBucket"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.app.arn]
  }

  statement {
    sid     = "ReadWriteAppObjects"
    actions = ["s3:GetObject", "s3:PutObject"]
    resources = [
      "${aws_s3_bucket.app.arn}/uploads/*",
      "${aws_s3_bucket.app.arn}/exports/*",
      "${aws_s3_bucket.app.arn}/healthchecks/*",
    ]
  }

  statement {
    sid       = "DeleteHealthcheckProbes"
    actions   = ["s3:DeleteObject"]
    resources = ["${aws_s3_bucket.app.arn}/healthchecks/*"]
  }

  statement {
    sid = "WriteAppLogs"
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents",
      "logs:DescribeLogStreams",
    ]
    resources = [
      aws_cloudwatch_log_group.app.arn,
      "${aws_cloudwatch_log_group.app.arn}:log-stream:*",
    ]
  }

  statement {
    sid       = "ReadAppSecret"
    actions   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
    resources = [aws_secretsmanager_secret.app.arn]
  }
}

resource "aws_iam_policy" "app" {
  name        = "chukar-backend-${var.environment}-app"
  description = "Chukar backend runtime access to its S3 bucket, log group and secret."
  policy      = data.aws_iam_policy_document.app.json
}

data "aws_iam_policy_document" "app_assume" {
  count = var.create_app_role ? 1 : 0

  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = var.app_role_trusted_services
    }
  }
}

resource "aws_iam_role" "app" {
  count = var.create_app_role ? 1 : 0

  name               = var.app_role_name
  assume_role_policy = data.aws_iam_policy_document.app_assume[0].json
}

resource "aws_iam_role_policy_attachment" "app" {
  role       = var.create_app_role ? aws_iam_role.app[0].name : var.app_role_name
  policy_arn = aws_iam_policy.app.arn
}
