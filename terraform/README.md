# Terraform Infrastructure

This directory contains Terraform configuration for deploying the AWS Stock Agent infrastructure.

## Prerequisites

- Terraform >= 1.0
- AWS CLI configured with appropriate credentials
- AWS account with permissions to create the required resources

## Resources Created

- **Cognito User Pool**: Authentication service for API users
- **S3 Bucket**: Storage for financial documents with versioning enabled
- **IAM Roles & Policies**: Least-privilege access for Agentcore runtime
- **Secrets Manager**: Secure storage for API keys (Langfuse, LLM)
- **CloudWatch Log Group**: Application logging
- **SSM Parameter**: Runtime configuration

## Usage

### Initialize Terraform

```bash
cd terraform
terraform init
```

### Plan Deployment

```bash
terraform plan
```

### Deploy Infrastructure

```bash
terraform apply
```

### Customize Variables

Create a `terraform.tfvars` file:

```hcl
aws_region   = "us-east-1"
environment  = "dev"
project_name = "aws-stock-agent"

tags = {
  Team = "AI"
  Cost = "Development"
}
```

### Update Secrets

After deployment, update the placeholder secrets with actual values:

```bash
# Langfuse Public Key
aws secretsmanager put-secret-value \
  --secret-id aws-stock-agent-dev-langfuse-public-key \
  --secret-string "your-actual-public-key"

# Langfuse Secret Key
aws secretsmanager put-secret-value \
  --secret-id aws-stock-agent-dev-langfuse-secret-key \
  --secret-string "your-actual-secret-key"

# LLM API Key
aws secretsmanager put-secret-value \
  --secret-id aws-stock-agent-dev-llm-api-key \
  --secret-string "your-actual-llm-api-key"
```

### View Outputs

```bash
terraform output
```

### Destroy Infrastructure

```bash
terraform destroy
```

## Important Notes

- The Agentcore runtime configuration is a placeholder. Replace with actual AWS service (ECS, Lambda, App Runner, etc.)
- Secrets are created with placeholder values and must be updated manually
- S3 bucket versioning is enabled with 90-day retention for old versions
- CloudWatch logs are retained for 7 days
- All resources are tagged with environment and project information
