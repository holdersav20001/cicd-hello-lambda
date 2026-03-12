import json

import pytest

from src.handler import lambda_handler


@pytest.fixture
def api_gateway_event():
    return {
        "httpMethod": "GET",
        "path": "/hello",
        "headers": {},
        "queryStringParameters": None,
        "body": None,
    }


def test_returns_200(api_gateway_event):
    response = lambda_handler(api_gateway_event, {})
    assert response["statusCode"] == 200


def test_returns_hello(api_gateway_event):
    response = lambda_handler(api_gateway_event, {})
    body = json.loads(response["body"])
    assert body["message"] == "Hello"


def test_returns_environment(api_gateway_event):
    response = lambda_handler(api_gateway_event, {})
    body = json.loads(response["body"])
    assert "environment" in body


def test_content_type_header(api_gateway_event):
    response = lambda_handler(api_gateway_event, {})
    assert response["headers"]["Content-Type"] == "application/json"
