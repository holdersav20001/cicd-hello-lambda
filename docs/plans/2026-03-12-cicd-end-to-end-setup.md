# CI/CD End-to-End Setup Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Wire the existing scaffolded hello-lambda project to a live GitHub repo and AWS account so the full lint → test → build → deploy-dev → deploy-prod pipeline runs automatically on push.

**Architecture:** GitHub Actions authenticates to AWS via OIDC (no stored credentials). SAM builds and deploys two independent CloudFormation stacks (dev and prod). Prod requires manual approval via a GitHub environment protection rule.

**Tech Stack:** GitHub CLI (`gh`), AWS CLI (`aws`), AWS SAM, GitHub Actions, AWS IAM, AWS CloudFormation, AWS Lambda, AWS API Gateway (HTTP API), Amazon S3.

---

### Task 1: Create the GitHub repository

**Files:**
- No file changes — CLI only

**Step 1: Create the repo and set the remote**

```bash
gh repo create cicd-hello-lambda --public --source=. --remote=origin
```

Expected output: repo URL printed, e.g. `https://github.com/YOUR_USERNAME/cicd-hello-lambda`

**Step 2: Verify the remote is set**

```bash
git remote -v
```

Expected: `origin  https://github.com/YOUR_USERNAME/cicd-hello-lambda.git (fetch/push)`

---

### Task 2: Create GitHub environments

**Files:**
- No file changes — CLI only

**Step 1: Create the dev environment**

```bash
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/environments/dev --method PUT
```

Expected: JSON response with `"name": "dev"`

**Step 2: Create the prod environment**

```bash
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/environments/prod --method PUT
```

Expected: JSON response with `"name": "prod"`

**Step 3: Get your GitHub user ID (needed for the approval gate)**

```bash
gh api user --jq '.id'
```

Note the integer ID — you'll use it in the next step.

**Step 4: Add yourself as required reviewer on prod**

```bash
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/environments/prod \
  --method PUT \
  --field "reviewers=[{\"type\":\"User\",\"id\":YOUR_USER_ID}]"
```

Expected: JSON response showing `"protection_rules"` with a reviewer entry.

---

### Task 3: Set up AWS OIDC identity provider

**Files:**
- No file changes — CLI only

**Step 1: Get your AWS account ID**

```bash
aws sts get-caller-identity --query Account --output text
```

Note this value — replace `YOUR_ACCOUNT_ID` throughout the rest of the plan.

**Step 2: Create the GitHub OIDC provider**

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1
```

Expected: ARN printed, e.g. `arn:aws:iam::YOUR_ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com`

**Step 3: Verify it exists**

```bash
aws iam list-open-id-connect-providers
```

Expected: the GitHub provider ARN appears in the list.

> Note: If you get "EntityAlreadyExists", the provider is already there — skip to Task 4.

---

### Task 4: Create IAM roles for GitHub Actions

**Files:**
- Create (temporary, not committed): `trust-policy-dev.json`, `trust-policy-prod.json`

**Step 1: Write the dev trust policy**

Replace `YOUR_ACCOUNT_ID` and `YOUR_GITHUB_USERNAME` before running:

```bash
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
```

**Step 2: Copy for prod**

```bash
cp trust-policy-dev.json trust-policy-prod.json
```

**Step 3: Create the dev role**

```bash
aws iam create-role \
  --role-name cicd-hello-lambda-github-dev \
  --assume-role-policy-document file://trust-policy-dev.json
```

Expected: JSON with `"RoleName": "cicd-hello-lambda-github-dev"`

**Step 4: Create the prod role**

```bash
aws iam create-role \
  --role-name cicd-hello-lambda-github-prod \
  --assume-role-policy-document file://trust-policy-prod.json
```

Expected: JSON with `"RoleName": "cicd-hello-lambda-github-prod"`

**Step 5: Attach AdministratorAccess to both roles**

SAM needs IAM write permissions to create the Lambda execution role (`CAPABILITY_IAM`). `PowerUserAccess` is not sufficient.

```bash
aws iam attach-role-policy \
  --role-name cicd-hello-lambda-github-dev \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess

aws iam attach-role-policy \
  --role-name cicd-hello-lambda-github-prod \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
```

Expected: no output (success is silent)

**Step 6: Get the role ARNs**

```bash
aws iam get-role --role-name cicd-hello-lambda-github-dev \
  --query Role.Arn --output text

aws iam get-role --role-name cicd-hello-lambda-github-prod \
  --query Role.Arn --output text
```

Note both ARNs — format: `arn:aws:iam::YOUR_ACCOUNT_ID:role/cicd-hello-lambda-github-dev`

**Step 7: Clean up temp files**

```bash
rm trust-policy-dev.json trust-policy-prod.json
```

---

### Task 5: Create S3 artifact buckets

SAM uploads the built Lambda package to S3 before deploying. The bucket names are defined in `samconfig.toml` and must exist before the first pipeline run.

**Files:**
- No file changes — CLI only

**Step 1: Create the dev bucket**

```bash
aws s3 mb s3://cicd-hello-lambda-artifacts-dev --region us-east-1
```

Expected: `make_bucket: cicd-hello-lambda-artifacts-dev`

> Note: S3 bucket names are globally unique. If this name is taken, update `samconfig.toml` with a unique suffix (e.g. append your account ID).

**Step 2: Create the prod bucket**

```bash
aws s3 mb s3://cicd-hello-lambda-artifacts-prod --region us-east-1
```

Expected: `make_bucket: cicd-hello-lambda-artifacts-prod`

**Step 3: Block public access on both**

```bash
aws s3api put-public-access-block \
  --bucket cicd-hello-lambda-artifacts-dev \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

aws s3api put-public-access-block \
  --bucket cicd-hello-lambda-artifacts-prod \
  --public-access-block-configuration \
    "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
```

Expected: no output (success is silent)

---

### Task 6: Set GitHub environment secrets

**Files:**
- No file changes — CLI only

Use the role ARNs from Task 4 Step 6.

**Step 1: Set the dev secret**

```bash
gh secret set AWS_ROLE_ARN_DEV --env dev \
  --body "arn:aws:iam::YOUR_ACCOUNT_ID:role/cicd-hello-lambda-github-dev"
```

Expected: `✓ Set secret AWS_ROLE_ARN_DEV for YOUR_USERNAME/cicd-hello-lambda`

**Step 2: Set the prod secret**

```bash
gh secret set AWS_ROLE_ARN_PROD --env prod \
  --body "arn:aws:iam::YOUR_ACCOUNT_ID:role/cicd-hello-lambda-github-prod"
```

Expected: `✓ Set secret AWS_ROLE_ARN_PROD for YOUR_USERNAME/cicd-hello-lambda`

**Step 3: Verify secrets exist**

```bash
gh secret list --env dev
gh secret list --env prod
```

Expected: `AWS_ROLE_ARN_DEV` and `AWS_ROLE_ARN_PROD` listed respectively.

---

### Task 7: Commit and push

**Files:**
- All existing files get committed

**Step 1: Stage everything**

```bash
git add .
git status
```

Verify the files listed match what's expected (src/, tests/, .github/, template.yaml, samconfig.toml, Makefile, pyproject.toml, docs/, events/, .gitignore, .env.example, README.md, CLAUDE.md).

**Step 2: Commit**

```bash
git commit -m "Initial commit: hello lambda with CI/CD pipeline"
```

Expected: commit hash printed

**Step 3: Push to main**

```bash
git push -u origin main
```

Expected: pipeline triggers immediately. You'll see it appear in GitHub Actions.

---

### Task 8: Verify the pipeline

**Files:**
- No file changes — observation only

**Step 1: Watch the pipeline**

```bash
gh run watch
```

Expected sequence: Lint → Test → SAM Build → Deploy Dev (all green). This takes ~3-5 minutes.

**Step 2: Verify the dev endpoint**

```bash
URL=$(aws cloudformation describe-stacks \
  --stack-name cicd-hello-lambda-dev \
  --query "Stacks[0].Outputs[?OutputKey=='HelloApi'].OutputValue" \
  --output text)
echo $URL
curl --fail "$URL"
```

Expected response body: `{"message": "Hello", "environment": "dev"}`

**Step 3: Approve the prod deploy**

Go to GitHub → Actions → the current run → click **"Review deployments"** → select `prod` → **Approve**.

(CLI alternative if preferred):
```bash
gh run list  # find RUN_ID
gh api repos/{YOUR_GITHUB_USERNAME}/cicd-hello-lambda/actions/runs/{RUN_ID}/pending_deployments \
  --method POST \
  --field "environment_ids=[YOUR_PROD_ENV_ID]" \
  --field "state=approved" \
  --field "comment=Approved"
```

**Step 4: Verify the prod endpoint**

```bash
URL=$(aws cloudformation describe-stacks \
  --stack-name cicd-hello-lambda-prod \
  --query "Stacks[0].Outputs[?OutputKey=='HelloApi'].OutputValue" \
  --output text)
echo $URL
curl --fail "$URL"
```

Expected response body: `{"message": "Hello", "environment": "prod"}`

**Step 5: Done**

Both stacks visible in AWS CloudFormation console. Pipeline fully operational.
