# Note: AWS Agentcore is a conceptual service for this implementation.
# In a real-world scenario, this would be replaced with the actual AWS service
# (e.g., ECS, Lambda, App Runner, or a custom compute service).
# This file provides a template structure for the runtime configuration.

# For demonstration purposes, we'll use placeholder resources that represent
# the Agentcore runtime configuration. Replace with actual service resources.

resource "aws_ssm_parameter" "agentcore_config" {
  name        = "/${local.name_prefix}/agentcore/config"
  description = "Configuration for Agentcore runtime"
  type        = "String"
  value = jsonencode({
    environment = var.environment
    project     = var.project_name
    role_arn    = aws_iam_role.agentcore_runtime.arn
    s3_bucket   = aws_s3_bucket.documents.id
    cognito = {
      user_pool_id = aws_cognito_user_pool.main.id
      client_id    = aws_cognito_user_pool_client.api_client.id
    }
    secrets = {
      langfuse_public_key = aws_secretsmanager_secret.langfuse_public_key.name
      langfuse_secret_key = aws_secretsmanager_secret.langfuse_secret_key.name
      llm_api_key         = aws_secretsmanager_secret.llm_api_key.name
    }
  })
}

# Environment variables for the runtime
locals {
  agentcore_environment_variables = {
    ENVIRONMENT              = var.environment
    PROJECT_NAME             = var.project_name
    AWS_REGION               = var.aws_region
    S3_DOCUMENTS_BUCKET      = aws_s3_bucket.documents.id
    COGNITO_USER_POOL_ID     = aws_cognito_user_pool.main.id
    COGNITO_CLIENT_ID        = aws_cognito_user_pool_client.api_client.id
    LANGFUSE_PUBLIC_KEY_ARN  = aws_secretsmanager_secret.langfuse_public_key.arn
    LANGFUSE_SECRET_KEY_ARN  = aws_secretsmanager_secret.langfuse_secret_key.arn
    LLM_API_KEY_ARN          = aws_secretsmanager_secret.llm_api_key.arn
    LANGFUSE_HOST            = "https://cloud.langfuse.com"
  }
}

# CloudWatch Log Group for Agentcore runtime
resource "aws_cloudwatch_log_group" "agentcore" {
  name              = "/aws/agentcore/${local.name_prefix}"
  retention_in_days = 7

  lifecycle {
    prevent_destroy = false
  }
}

# Placeholder output for runtime endpoint
# In a real implementation, this would be the actual service endpoint
output "agentcore_endpoint" {
  description = "Agentcore runtime endpoint (placeholder)"
  value       = "https://${local.name_prefix}.agentcore.${var.aws_region}.amazonaws.com"
}
