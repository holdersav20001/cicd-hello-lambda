# cicd-hello-lambda

![Work in Progress](https://img.shields.io/badge/status-work%20in%20progress-yellow)
![CI](https://github.com/YOUR_USERNAME/cicd-hello-lambda/actions/workflows/deploy.yml/badge.svg)

> A CI/CD learning project. A trivial AWS Lambda function with a full local → dev → prod pipeline.

## What It Does

- Returns `{"message": "Hello", "environment": "dev|prod"}` from an AWS Lambda via API Gateway
- Deploys automatically to **dev** on every push
- Deploys to **prod** only after manual approval in GitHub
- Runs lint + unit tests before every deploy
- Uses AWS OIDC (no stored credentials)

## Architecture

```
git push
    │
    ▼
GitHub Actions
    ├── lint (ruff)
    ├── test (pytest)
    ├── sam build
    ├── deploy → dev (automatic)
    │       └── smoke test
    └── deploy → prod (manual approval required)
            └── smoke test

AWS Resources (per environment):
    Lambda Function
    API Gateway HTTP API
    IAM Execution Role
    CloudWatch Log Group
    S3 Bucket (artifacts)
```

## Tech Stack

| Layer | Technology |
|---|---|
| Function runtime | Python 3.12 |
| Infrastructure as Code | AWS SAM |
| CI/CD | GitHub Actions |
| Local dev | SAM CLI + Docker |
| Testing | pytest |
| Linting | ruff |
| Auth to AWS | GitHub OIDC (no stored keys) |

## Quick Start

```bash
# 1. Install dependencies
make install

# 2. Run tests
make test

# 3. Run locally (requires Docker)
make invoke        # single invocation
make local         # start local API server, then: curl localhost:3000/hello
```

## Environment Variables

| Variable | Description | Required |
|---|---|---|
| `ENVIRONMENT` | `local` / `dev` / `prod` | No (defaults to `local`) |

## Project Structure

```
src/
  handler.py              # Lambda function
tests/
  test_handler.py         # Unit tests
events/
  hello.json              # Test event for sam local invoke
.github/workflows/
  deploy.yml              # CI/CD pipeline
template.yaml             # SAM IaC (Lambda + API Gateway)
samconfig.toml            # Per-environment deploy config
Makefile                  # Common commands
pyproject.toml            # Python deps + tool config
CLAUDE.md                 # Claude Code instructions
```

## Running Tests

```bash
make test           # run tests
make test-cov       # run tests with coverage report
```

## Deployment

### First-time AWS setup (one-off)

```bash
# 1. Create S3 artifact buckets
aws s3 mb s3://cicd-hello-lambda-artifacts-dev
aws s3 mb s3://cicd-hello-lambda-artifacts-prod

# 2. Set up GitHub OIDC trust in AWS (see docs/aws-oidc-setup.md)

# 3. Add GitHub secrets: AWS_ROLE_ARN_DEV, AWS_ROLE_ARN_PROD
```

### Manual deploy

```bash
make deploy-dev     # deploys to dev stack
make deploy-prod    # deploys to prod stack
```

### Via pipeline

Push to any branch → triggers lint + test + deploy to dev.
Merge to `main` + approve the `prod` environment → deploys to prod.

## What I Learned

_To be filled in after completing the project._

---

## Setup Checklist

See [ai-portfolio/19-cicd-pipeline-aws-lambda.md](../new%20projects/ai-portfolio/19-cicd-pipeline-aws-lambda.md) for the full project spec and [ai-portfolio/00-project-checklist.md](../new%20projects/ai-portfolio/00-project-checklist.md) for the standard setup checklist.

### Remaining manual steps
- [ ] Create GitHub repository and push this code
- [ ] Set default branch to `main`, enable branch protection
- [ ] Create `dev` branch
- [ ] Create GitHub environments: `dev` and `prod` (add required reviewers to `prod`)
- [ ] Add GitHub secrets: `AWS_ROLE_ARN_DEV`, `AWS_ROLE_ARN_PROD`
- [ ] Set up AWS OIDC trust (see `docs/aws-oidc-setup.md`)
- [ ] Create S3 artifact buckets in AWS
- [ ] Verify pipeline passes on first push
- [ ] Update CI badge URL in this README
