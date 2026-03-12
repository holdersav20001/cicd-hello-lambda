# AWS OIDC Setup for GitHub Actions

This lets GitHub Actions authenticate to AWS without storing long-lived access keys.

## One-time setup (do this in the AWS console or CLI)

### 1. Add GitHub as an OIDC provider in AWS IAM

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com \
  --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1
```

### 2. Create an IAM role for the dev environment

Trust policy (`trust-policy-dev.json`):
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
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
    }
  ]
}
```

```bash
aws iam create-role \
  --role-name cicd-hello-lambda-github-dev \
  --assume-role-policy-document file://trust-policy-dev.json
```

### 3. Attach permissions to the role

The role needs to create/update the CloudFormation stack and Lambda resources:

```bash
# Minimum permissions needed:
# - cloudformation:* (for the stack)
# - lambda:* (for the function)
# - apigateway:* (for HTTP API)
# - iam:PassRole (to assign execution role to Lambda)
# - s3:GetObject, PutObject (for artifact bucket)

# Simplest for learning: attach PowerUserAccess (not for real prod)
aws iam attach-role-policy \
  --role-name cicd-hello-lambda-github-dev \
  --policy-arn arn:aws:iam::aws:policy/PowerUserAccess
```

### 4. Copy the role ARN and add to GitHub secrets

```
Role ARN format: arn:aws:iam::YOUR_ACCOUNT_ID:role/cicd-hello-lambda-github-dev
```

In GitHub: **Settings → Secrets and variables → Actions → New repository secret**
- `AWS_ROLE_ARN_DEV` → the dev role ARN
- `AWS_ROLE_ARN_PROD` → the prod role ARN (create a separate role for prod)

## Verification

After the first successful pipeline run, you should see in AWS:
- CloudFormation stack `cicd-hello-lambda-dev` created
- Lambda function `hello-lambda-dev` deployed
- API Gateway endpoint live
