# Owned by corporate-ai-platform. This module only reads it.
data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

data "aws_caller_identity" "current" {}

locals {
  # Immutable subject format: owner and repository IDs follow each name.
  github_subject_prefix = "repo:Mangamicker@102830288/banking-api@1497152508"

  # Owned by corporate-ai-sdk. Package ARN: package/<domain>/<repository>/pypi/<namespace>/<name>. PyPI packages have no namespace.
  sdk_release_package_arn = "arn:aws:codeartifact:${var.aws_region}:${data.aws_caller_identity.current.account_id}:package/corporate-ai/corporate-ai-sdk-release/pypi//corporate-ai-sdk"
}

data "aws_iam_policy_document" "sdk_reader_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values = [
        "${local.github_subject_prefix}:pull_request",
        "${local.github_subject_prefix}:ref:refs/heads/main",
      ]
    }
  }
}

resource "aws_iam_role" "sdk_reader" {
  name                 = "banking-api-sdk-reader"
  description          = "Assumed by the banking-api CI workflow on pull requests into main and pushes to main, to download SDK releases."
  assume_role_policy   = data.aws_iam_policy_document.sdk_reader_trust.json
  max_session_duration = 3600
}

data "aws_iam_policy_document" "sdk_reader" {
  statement {
    sid       = "DownloadSdkReleases"
    effect    = "Allow"
    actions   = ["codeartifact:GetPackageVersionAsset"]
    resources = [local.sdk_release_package_arn]
  }
}

resource "aws_iam_role_policy" "sdk_reader" {
  name   = "read-sdk-releases"
  role   = aws_iam_role.sdk_reader.id
  policy = data.aws_iam_policy_document.sdk_reader.json
}
