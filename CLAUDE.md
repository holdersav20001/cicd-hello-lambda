# cicd-hello-lambda — Claude Code Instructions

## Project Overview
A CI/CD learning project. A trivial AWS Lambda function (returns "Hello") with a full
local → dev → prod pipeline using GitHub Actions and AWS SAM. The function is intentionally
simple — the goal is to learn the pipeline, not build an application.

## Tech Stack
- **Runtime:** Python 3.12 on AWS Lambda
- **IaC:** AWS SAM (`template.yaml`)
- **CI/CD:** GitHub Actions (`.github/workflows/deploy.yml`)
- **Local dev:** `sam local invoke` / `sam local start-api` (requires Docker)
- **Testing:** pytest
- **Linting:** ruff

## Key Architecture Decisions
- SAM is used instead of raw CloudFormation — it's a shorthand layer that compiles down to CFN
- `samconfig.toml` holds per-environment deploy config (dev and prod profiles)
- GitHub OIDC is used to authenticate to AWS — no long-lived credentials stored as secrets
- The prod deploy job requires a GitHub environment approval gate (set up in GitHub repo settings)
- Two separate CloudFormation stacks: `cicd-hello-lambda-dev` and `cicd-hello-lambda-prod`

## File Structure
```
src/handler.py          ← Lambda handler (the only application code)
tests/test_handler.py   ← pytest unit tests
template.yaml           ← SAM IaC (Lambda + API Gateway)
samconfig.toml          ← Per-environment deploy config
.github/workflows/      ← CI/CD pipeline
events/hello.json       ← Test event for sam local invoke
Makefile                ← Common commands
pyproject.toml          ← Python deps + ruff/pytest config
```

## Common Commands
```bash
make install        # Set up venv and install deps
make test           # Run pytest
make lint           # Run ruff
make build          # sam build
make local          # sam local start-api (requires Docker)
make invoke         # sam local invoke with test event
make deploy-dev     # Build + deploy to dev
make deploy-prod    # Build + deploy to prod
```

## Testing Instructions
- All tests are in `tests/test_handler.py`
- Run with `pytest` or `make test`
- Tests import directly from `src.handler` — no mocking of AWS services needed
- Keep tests fast and pure (no network calls, no AWS SDK calls)

## Cost Guardrails
- Max $5/hr for any agent sessions on this project
- Use claude-haiku-4-5 for: file reads, grep, simple edits
- Use claude-sonnet-4-6 for: code generation, debugging, planning
