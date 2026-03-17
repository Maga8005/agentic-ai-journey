"""
AWS Secrets Manager loader.
Must be called before any project imports in main.py.
"""
import json
import os
import logging

logger = logging.getLogger(__name__)


def load_secrets(secret_name: str = "api/production/slack-chatbot") -> None:
    """
    Load secrets from AWS Secrets Manager into environment variables.

    Falls back gracefully to .env / existing env vars for local development.
    """
    try:
        import boto3
        from botocore.exceptions import ClientError

        client = boto3.client("secretsmanager")
        response = client.get_secret_value(SecretId=secret_name)
        secrets = json.loads(response["SecretString"])

        for key, value in secrets.items():
            os.environ.setdefault(key, value)

        logger.info("Secrets loaded from AWS Secrets Manager.")

    except Exception as exc:
        # Local development — rely on .env or environment variables
        logger.warning("Could not load secrets from AWS Secrets Manager: %s", exc)
        _load_dotenv_fallback()


def _load_dotenv_fallback() -> None:
    """Load .env file for local development."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
        logger.info("Loaded secrets from .env file.")
    except ImportError:
        logger.warning("python-dotenv not installed; skipping .env loading.")
