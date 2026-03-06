# AWS Stock Agent System

An AI-powered financial agent that provides real-time and historical stock price information with intelligent document retrieval capabilities. Built with FastAPI, LangGraph, and deployed on AWS Agentcore.

## Overview

The AWS Stock Agent System is a cloud-native solution that combines:
- Real-time and historical stock price retrieval using yfinance
- Knowledge base with Amazon financial documents (Annual Reports, Earnings Releases)
- LangGraph ReAct agent for intelligent query processing
- Streaming responses via Server-Sent Events
- AWS Cognito authentication
- Langfuse observability for monitoring agent interactions

### Architecture

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │ HTTPS
       ▼
┌─────────────────────────────────────────┐
│         FastAPI Endpoint                │
│  (AWS Agentcore Runtime)                │
├─────────────────────────────────────────┤
│  ┌──────────────┐  ┌─────────────────┐ │
│  │ Auth         │  │ Streaming       │ │
│  │ Middleware   │  │ Handler         │ │
│  └──────┬───────┘  └────────┬────────┘ │
│         │                   │          │
│         ▼                   ▼          │
│  ┌─────────────────────────────────┐  │
│  │   LangGraph ReAct Agent         │  │
│  ├─────────────────────────────────┤  │
│  │ Tools:                          │  │
│  │ • retrieve_realtime_stock_price │  │
│  │ • retrieve_historical_stock     │  │
│  │ • search_knowledge_base         │  │
│  └─────────────────────────────────┘  │
└─────────────────────────────────────────┘
       │              │              │
       ▼              ▼              ▼
┌──────────┐   ┌──────────┐   ┌──────────┐
│ yfinance │   │Knowledge │   │ Langfuse │
│   API    │   │   Base   │   │  Cloud   │
└──────────┘   └────┬─────┘   └──────────┘
                    │
                    ▼
              ┌──────────┐
              │ S3 Bucket│
              └──────────┘
```

## Prerequisites

### Required Software
- **Python 3.11+**: Programming language runtime
- **Terraform 1.5+**: Infrastructure as code tool
- **AWS CLI 2.x**: AWS command line interface
- **Git**: Version control

### AWS Account Requirements
- Active AWS account with appropriate permissions
- AWS CLI configured with credentials (`aws configure`)
- Permissions to create:
  - Agentcore runtimes
  - Cognito User Pools
  - S3 buckets
  - IAM roles and policies
  - Secrets Manager secrets
  - CloudWatch log groups

### API Keys
- **OpenAI API Key**: For LLM and embeddings (sign up at https://platform.openai.com)
- **Langfuse Account**: Free tier for observability (sign up at https://cloud.langfuse.com)

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd aws-stock-agent
```

### 2. Set Up Python Environment

```bash
# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
source .venv/bin/activate  # On macOS/Linux
# or
.venv\Scripts\activate  # On Windows

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:

```env
# OpenAI Configuration
OPENAI_API_KEY=sk-...

# Langfuse Configuration
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com

# AWS Configuration (optional, uses AWS CLI credentials by default)
AWS_REGION=us-east-1
AWS_PROFILE=default

# Application Configuration
ENVIRONMENT=development
LOG_LEVEL=INFO
```

## Deployment

### Step 1: Process and Upload Documents

Process the financial documents and upload them to S3:

```bash
python scripts/deploy_documents.py
```

This script will:
- Download Amazon financial PDFs
- Extract and chunk text
- Generate embeddings
- Upload to S3 bucket

### Step 2: Deploy Infrastructure

Deploy AWS resources using Terraform:

```bash
cd terraform

# Initialize Terraform
terraform init

# Review planned changes
terraform plan

# Apply infrastructure
terraform apply
```

Note the outputs after deployment:
- `cognito_user_pool_id`
- `cognito_client_id`
- `agentcore_endpoint`
- `s3_bucket_name`

### Step 3: Create Cognito Test User

Create a test user for authentication:

```bash
python scripts/create_test_user.py \
  --user-pool-id <cognito_user_pool_id> \
  --username testuser \
  --email test@example.com \
  --password TestPassword123!
```

### Step 4: Deploy Application to Agentcore

Package and deploy the FastAPI application:

```bash
python scripts/deploy_to_agentcore.py
```

This script will:
- Package the application code
- Upload to Agentcore runtime
- Configure environment variables
- Verify deployment health

### Step 5: Verify Deployment

Check the health endpoint:

```bash
curl https://<agentcore_endpoint>/api/v1/health
```

Expected response:
```json
{
  "status": "healthy",
  "version": "1.0.0"
}
```

## Usage

### Authentication

Get a JWT token from Cognito:

```python
import boto3
from warrant import Aws

# Initialize Cognito client
client = boto3.client('cognito-idp', region_name='us-east-1')

# Authenticate
response = client.initiate_auth(
    ClientId='<cognito_client_id>',
    AuthFlow='USER_PASSWORD_AUTH',
    AuthParameters={
        'USERNAME': 'testuser',
        'PASSWORD': 'TestPassword123!'
    }
)

token = response['AuthenticationResult']['IdToken']
```

### Making Queries

Send a query to the agent:

```python
import httpx

url = "https://<agentcore_endpoint>/api/v1/query"
headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}
data = {
    "query": "What is the stock price for Amazon right now?"
}

with httpx.stream("POST", url, headers=headers, json=data) as response:
    for line in response.iter_lines():
        if line.startswith("data: "):
            event = json.loads(line[6:])
            print(event)
```

### Example Queries

1. **Real-time stock price**:
   ```
   "What is the stock price for Amazon right now?"
   ```

2. **Historical data**:
   ```
   "What were the stock prices for Amazon in Q4 last year?"
   ```

3. **Combined analysis**:
   ```
   "Compare Amazon's recent stock performance to what analysts predicted"
   ```

4. **Document retrieval**:
   ```
   "What is the total amount of office space Amazon owned in North America in 2024?"
   ```

## Testing

### Run Unit Tests

```bash
pytest tests/ -v
```

### Run Integration Tests

```bash
pytest tests/test_api_integration.py -v
pytest tests/test_agent_integration.py -v
```

### Interactive Testing

Use the provided Jupyter notebook:

```bash
jupyter notebook notebooks/test_agent.ipynb
```

The notebook includes:
- Authentication flow
- Sample queries
- Streaming response handling
- Langfuse trace visualization

## Project Structure

```
aws-stock-agent/
├── src/
│   ├── agent/              # LangGraph agent implementation
│   │   ├── agent.py        # Agent logic
│   │   ├── graph.py        # Graph definition
│   │   ├── state.py        # Agent state
│   │   └── observability.py # Langfuse integration
│   ├── api/                # FastAPI application
│   │   ├── app.py          # Main application
│   │   ├── auth.py         # Authentication middleware
│   │   ├── models.py       # Request/response models
│   │   └── streaming.py    # SSE streaming handler
│   ├── knowledge_base/     # Document processing and retrieval
│   │   ├── document_processor.py
│   │   └── vector_store.py
│   └── tools/              # Agent tools
│       ├── stock_tools.py  # Stock price retrieval
│       └── knowledge_base_tools.py
├── terraform/              # Infrastructure as code
│   ├── main.tf
│   ├── agentcore.tf
│   ├── cognito.tf
│   ├── s3.tf
│   ├── iam.tf
│   └── secrets.tf
├── scripts/                # Deployment scripts
│   ├── deploy_documents.py
│   ├── create_test_user.py
│   ├── deploy_infrastructure.py
│   └── deploy_to_agentcore.py
├── tests/                  # Test suite
├── notebooks/              # Jupyter notebooks
│   └── test_agent.ipynb
├── requirements.txt        # Python dependencies
├── .env.example           # Environment template
└── README.md              # This file
```

## Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `OPENAI_API_KEY` | OpenAI API key for LLM and embeddings | Yes | - |
| `LANGFUSE_PUBLIC_KEY` | Langfuse public key | Yes | - |
| `LANGFUSE_SECRET_KEY` | Langfuse secret key | Yes | - |
| `LANGFUSE_HOST` | Langfuse host URL | No | `https://cloud.langfuse.com` |
| `AWS_REGION` | AWS region for deployment | No | `us-east-1` |
| `ENVIRONMENT` | Environment name (dev/prod) | No | `development` |
| `LOG_LEVEL` | Logging level | No | `INFO` |

## Troubleshooting

### Issue: "Unable to locate credentials"

**Problem**: AWS CLI is not configured

**Solution**:
```bash
aws configure
# Enter your AWS Access Key ID, Secret Access Key, and region
```

### Issue: "Cognito authentication failed"

**Problem**: Invalid credentials or user not confirmed

**Solution**:
```bash
# Confirm user manually
aws cognito-idp admin-confirm-sign-up \
  --user-pool-id <user_pool_id> \
  --username testuser
```

### Issue: "yfinance returns no data"

**Problem**: Invalid ticker symbol or market closed

**Solution**:
- Verify ticker symbol is correct (e.g., "AMZN" not "Amazon")
- Check if market is open (yfinance returns limited data when closed)
- Try a different ticker to verify API connectivity

### Issue: "Knowledge base returns no results"

**Problem**: Documents not uploaded or embeddings not generated

**Solution**:
```bash
# Re-run document processing
python scripts/deploy_documents.py --force

# Verify S3 bucket contents
aws s3 ls s3://<bucket_name>/documents/
```

### Issue: "Streaming connection drops"

**Problem**: Network timeout or client disconnection

**Solution**:
- Check network stability
- Increase timeout settings in client
- Verify Agentcore runtime is healthy

### Issue: "Langfuse traces not appearing"

**Problem**: Invalid API keys or network issues

**Solution**:
- Verify Langfuse credentials in `.env`
- Check Langfuse dashboard for API key status
- Ensure outbound HTTPS traffic is allowed

### Issue: "Terraform apply fails"

**Problem**: Insufficient AWS permissions or resource conflicts

**Solution**:
```bash
# Check AWS permissions
aws sts get-caller-identity

# Review Terraform error messages
terraform plan

# Destroy and recreate if needed
terraform destroy
terraform apply
```

### Issue: "High latency on queries"

**Problem**: Cold start or network latency

**Solution**:
- First query may be slower (cold start)
- Enable connection pooling
- Consider caching frequently accessed data
- Check Langfuse traces for bottlenecks

## Monitoring and Observability

### Langfuse Dashboard

Access your Langfuse dashboard at https://cloud.langfuse.com to view:
- Agent traces with full conversation history
- LLM token usage and costs
- Tool invocation patterns
- Latency metrics
- Error rates

### CloudWatch Logs

View application logs:
```bash
aws logs tail /aws/agentcore/<runtime-name> --follow
```

### Metrics

Key metrics to monitor:
- Request rate and latency (P50, P95, P99)
- Error rate by type
- Token usage per request
- Tool invocation frequency
- Authentication success rate

## Security Best Practices

1. **Rotate API Keys**: Regularly rotate OpenAI and Langfuse keys
2. **Use Secrets Manager**: Store sensitive data in AWS Secrets Manager
3. **Enable MFA**: Enable multi-factor authentication for Cognito users
4. **Restrict IAM Roles**: Follow least privilege principle
5. **Enable CloudTrail**: Audit all AWS API calls
6. **Use HTTPS Only**: Never expose HTTP endpoints
7. **Validate Input**: All user input is validated and sanitized
8. **Rate Limiting**: Implement per-user rate limits

## Cost Optimization

- **OpenAI**: Use GPT-3.5-turbo for development, GPT-4 for production
- **Agentcore**: Right-size runtime based on load
- **S3**: Enable lifecycle policies for old documents
- **CloudWatch**: Set log retention policies
- **Langfuse**: Free tier covers most development needs

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

[Your License Here]

## Support

For issues and questions:
- GitHub Issues: [repository-url]/issues
- Documentation: [documentation-url]
- Email: support@example.com

## Acknowledgments

- LangGraph for agent orchestration
- yfinance for stock data
- Langfuse for observability
- AWS for cloud infrastructure
