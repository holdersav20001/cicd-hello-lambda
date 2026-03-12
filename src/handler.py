import json
import logging
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ENVIRONMENT = os.environ.get("ENVIRONMENT", "local")


def lambda_handler(event: dict, context: object) -> dict:
    logger.info(json.dumps({"event": event, "environment": ENVIRONMENT}))

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": "Hello", "environment": ENVIRONMENT}),
    }
