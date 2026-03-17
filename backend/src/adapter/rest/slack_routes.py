"""
Slack Events adapter — POST /slack/events.

Acknowledges Slack immediately (< 3s) and delegates processing async.
"""
from fastapi import APIRouter, Request, Response
from src.core.servicios.slack_bot_service import SlackBotService

router = APIRouter(prefix="/slack", tags=["slack"])

_service = SlackBotService()


@router.post("/events")
async def slack_events(request: Request) -> Response:
    """
    Receive Slack Events API payloads.

    Returns HTTP 200 immediately to satisfy Slack's 3-second timeout,
    then processes the event asynchronously.
    """
    return await _service.handle_event(request)
