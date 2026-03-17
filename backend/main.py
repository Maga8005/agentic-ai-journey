# Lambda entrypoint — secrets loader MUST be first, before any project imports
from src.config.secrets_loader import load_secrets
load_secrets()

from fastapi import FastAPI
from mangum import Mangum
from src.adapter.rest.slack_routes import router as slack_router

app = FastAPI(title="Finkargo Slack Support Agent")

app.include_router(slack_router)

# AWS Lambda handler
handler = Mangum(app)
