# CI/CD End-to-End Setup Design

**Date:** 2026-03-12
**Goal:** Get the existing scaffolded pipeline fully working — from local code to live AWS Lambda in dev and prod.

## Overview

Four phases, executed in order:

1. Create GitHub repo and configure environments
2. Set up AWS OIDC provider and IAM roles
3. Create S3 artifact buckets
4. Commit, push, and verify the pipeline

---

## Phase 1: GitHub Repo & Environments

```bash
# Create repo and set remote (don't push yet — AWS isn't set up)
gh repo create cicd-hello-lambda --public --source=. --remote=origin

# Create the dev and prod environments
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/environments/dev --method PUT
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/environments/prod --method PUT

# Add yourself as required reviewer on prod
gh api user --jq '.id'   # note this ID
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/environments/prod \
  --method PUT \
  --field "reviewers=[{\"type\":\"User\",\"id\":YOUR_USER_ID}]"

# Set environment-scoped secrets (after you have the role ARNs from Phase 2)
gh secret set AWS_ROLE_ARN_DEV --env dev \
  --body "arn:aws:iam::YOUR_ACCOUNT_ID:role/cicd-hello-lambda-github-dev"
gh secret set AWS_ROLE_ARN_PROD --env prod \
  --body "arn:aws:iam::YOUR_ACCOUNT_ID:role/cicd-hello-lambda-github-prod"
```

---

## Phase 2: AWS OIDC Provider & IAM Roles

```bash
# Get your account ID (needed throughout)
aws sts get-caller-identity --query Account --output text

# Create the GitHub OIDC provider (one-time per AWS account)
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1

# Create trust policy files
cat > trust-policy-dev.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::YOUR_ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
      },
      "StringLike": {
        "token.actions.githubusercontent.com:sub": "repo:YOUR_GITHUB_USERNAME/cicd-hello-lambda:*"
      }
    }
  }]
}
EOF

# Same trust policy for prod (separate role)
cp trust-policy-dev.json trust-policy-prod.json

# Create the roles
aws iam create-role \
  --role-name cicd-hello-lambda-github-dev \
  --assume-role-policy-document file://trust-policy-dev.json

aws iam create-role \
  --role-name cicd-hello-lambda-github-prod \
  --assume-role-policy-document file://trust-policy-prod.json

# Attach AdministratorAccess
# SAM needs IAM write permissions to create the Lambda execution role (CAPABILITY_IAM).
# PowerUserAccess won't work here. Fine for learning — lock this down in real projects.
aws iam attach-role-policy \
  --role-name cicd-hello-lambda-github-dev \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess

aws iam attach-role-policy \
  --role-name cicd-hello-lambda-github-prod \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess

# Get the role ARNs — use these as GitHub secrets in Phase 1
aws iam get-role --role-name cicd-hello-lambda-github-dev \
  --query Role.Arn --output text
aws iam get-role --role-name cicd-hello-lambda-github-prod \
  --query Role.Arn --output text
```

---

## Phase 3: S3 Artifact Buckets

SAM uploads build artifacts to these buckets before deploying. They must exist before the first pipeline run. Names match `samconfig.toml`.

```bash
aws s3 mb s3://cicd-hello-lambda-artifacts-dev --region us-east-1
aws s3 mb s3://cicd-hello-lambda-artifacts-prod --region us-east-1

# Block all public access
aws s3api put-public-access-block \
  --bucket cicd-hello-lambda-artifacts-dev \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

aws s3api put-public-access-block \
  --bucket cicd-hello-lambda-artifacts-prod \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

---

## Phase 4: Commit, Push & Verify

```bash
# Commit everything and push — triggers the full pipeline
git add .
git commit -m "Initial commit: hello lambda with CI/CD pipeline"
git push -u origin main

# Watch the pipeline run
gh run watch

# After deploy-dev completes, verify the live dev endpoint
aws cloudformation describe-stacks \
  --stack-name cicd-hello-lambda-dev \
  --query "Stacks[0].Outputs[?OutputKey=='HelloApi'].OutputValue" \
  --output text

# Approve the prod deploy gate (easiest via GitHub UI: Actions → run → Review deployments)
# Or via CLI:
gh run list   # find the run ID
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/actions/runs/{RUN_ID}/pending_deployments \
  --method POST \
  --field "environment_ids=[YOUR_ENV_ID]" \
  --field "state=approved" \
  --field "comment=Approved"

# After prod deploys, verify the live prod endpoint
aws cloudformation describe-stacks \
  --stack-name cicd-hello-lambda-prod \
  --query "Stacks[0].Outputs[?OutputKey=='HelloApi'].OutputValue" \
  --output text
```

---

## Pipeline Flow (for reference)

```
push to main/dev
    └── lint
        └── test
            └── sam build
                └── deploy-dev  (auto)
                    └── [approval gate]
                        └── deploy-prod  (manual approval, main branch only)
```

## Key Design Decisions

- **OIDC auth** — no long-lived AWS credentials stored as secrets; GitHub exchanges a short-lived token at runtime
- **Environment-scoped secrets** — `AWS_ROLE_ARN_DEV` only accessible in the `dev` environment, `AWS_ROLE_ARN_PROD` only in `prod`
- **AdministratorAccess** — required because SAM creates IAM execution roles for Lambda (`CAPABILITY_IAM`); acceptable for learning, scope down in production
- **Separate CloudFormation stacks** — `cicd-hello-lambda-dev` and `cicd-hello-lambda-prod` are fully independent
- **Prod approval gate** — configured as a GitHub environment protection rule requiring manual review before prod deploy runs
