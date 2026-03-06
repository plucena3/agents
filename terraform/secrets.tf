resource "aws_secretsmanager_secret" "langfuse_public_key" {
  name        = "${local.name_prefix}-langfuse-public-key"
  description = "Langfuse public API key for observability"

  recovery_window_in_days = 7

  lifecycle {
    prevent_destroy = false
  }
}

resource "aws_secretsmanager_secret_version" "langfuse_public_key" {
  secret_id     = aws_secretsmanager_secret.langfuse_public_key.id
  secret_string = "PLACEHOLDER_LANGFUSE_PUBLIC_KEY"

  lifecycle {
    ignore_changes = [secret_string]
  }
}

resource "aws_secretsmanager_secret" "langfuse_secret_key" {
  name        = "${local.name_prefix}-langfuse-secret-key"
  description = "Langfuse secret API key for observability"

  recovery_window_in_days = 7

  lifecycle {
    prevent_destroy = false
  }
}

resource "aws_secretsmanager_secret_version" "langfuse_secret_key" {
  secret_id     = aws_secretsmanager_secret.langfuse_secret_key.id
  secret_string = "PLACEHOLDER_LANGFUSE_SECRET_KEY"

  lifecycle {
    ignore_changes = [secret_string]
  }
}

resource "aws_secretsmanager_secret" "llm_api_key" {
  name        = "${local.name_prefix}-llm-api-key"
  description = "LLM API key (OpenAI or similar)"

  recovery_window_in_days = 7

  lifecycle {
    prevent_destroy = false
  }
}

resource "aws_secretsmanager_secret_version" "llm_api_key" {
  secret_id     = aws_secretsmanager_secret.llm_api_key.id
  secret_string = "PLACEHOLDER_LLM_API_KEY"

  lifecycle {
    ignore_changes = [secret_string]
  }
}
