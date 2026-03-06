output "region" {
  description = "AWS region where resources are deployed"
  value       = var.aws_region
}

output "environment" {
  description = "Environment name"
  value       = var.environment
}

output "project_name" {
  description = "Project name"
  value       = var.project_name
}

output "cognito_user_pool_id" {
  description = "Cognito User Pool ID"
  value       = aws_cognito_user_pool.main.id
}

output "cognito_user_pool_arn" {
  description = "Cognito User Pool ARN"
  value       = aws_cognito_user_pool.main.arn
}

output "cognito_user_pool_client_id" {
  description = "Cognito User Pool Client ID"
  value       = aws_cognito_user_pool_client.api_client.id
}

output "s3_documents_bucket_name" {
  description = "S3 bucket name for documents"
  value       = aws_s3_bucket.documents.id
}

output "s3_documents_bucket_arn" {
  description = "S3 bucket ARN for documents"
  value       = aws_s3_bucket.documents.arn
}

output "agentcore_role_arn" {
  description = "IAM role ARN for Agentcore runtime"
  value       = aws_iam_role.agentcore_runtime.arn
}

output "agentcore_role_name" {
  description = "IAM role name for Agentcore runtime"
  value       = aws_iam_role.agentcore_runtime.name
}

output "agentcore_log_group" {
  description = "CloudWatch Log Group for Agentcore runtime"
  value       = aws_cloudwatch_log_group.agentcore.name
}

output "agentcore_environment_variables" {
  description = "Environment variables for Agentcore runtime"
  value       = local.agentcore_environment_variables
  sensitive   = true
}

output "langfuse_public_key_secret_name" {
  description = "Secrets Manager secret name for Langfuse public key"
  value       = aws_secretsmanager_secret.langfuse_public_key.name
}

output "langfuse_secret_key_secret_name" {
  description = "Secrets Manager secret name for Langfuse secret key"
  value       = aws_secretsmanager_secret.langfuse_secret_key.name
}

output "llm_api_key_secret_name" {
  description = "Secrets Manager secret name for LLM API key"
  value       = aws_secretsmanager_secret.llm_api_key.name
}
