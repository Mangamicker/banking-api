output "sdk_reader_role_arn" {
  description = "ARN of banking-api-sdk-reader, piped into the AWS_SDK_READER_ROLE_ARN repository secret. Holds the account ID."
  value       = aws_iam_role.sdk_reader.arn
  sensitive   = true
}
