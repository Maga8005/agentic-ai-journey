"""
Slack Bot Service — handles incoming Slack events and responds asynchronously.

Pattern: acknowledge immediately → process async → reply via Slack API.
"""
import asyncio
import logging
import os
from fastapi import Request, Response
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.fastapi.async_handler import AsyncSlackRequestHandler

from src.core.servicios.clasificador_service import ClasificadorService
from src.core.servicios.claude_chat_service import ClaudeChatService
from src.repositorio.conversation_repository import ConversationRepository
from src.repositorio.knowledge_repository import KnowledgeRepository

logger = logging.getLogger(__name__)


class SlackBotService:
    """Handles Slack event lifecycle: receive → classify → respond."""

    def __init__(self) -> None:
        self._app = AsyncApp(
            token=os.environ.get("SLACK_BOT_TOKEN"),
            signing_secret=os.environ.get("SLACK_SIGNING_SECRET"),
        )
        self._handler = AsyncSlackRequestHandler(self._app)
        self._clasificador = ClasificadorService()
        self._claude = ClaudeChatService()
        self._conv_repo = ConversationRepository()
        self._kb_repo = KnowledgeRepository()

        self._register_handlers()

    def _register_handlers(self) -> None:
        """Register Slack event handlers."""

        @self._app.event("message")
        async def on_message(event: dict, say, client) -> None:
            """Process new messages in #soporte-tech."""
            # Only handle messages in threads (replies) or new top-level messages
            thread_ts = event.get("thread_ts") or event.get("ts")
            channel_id = event.get("channel", "")
            text = event.get("text", "")

            if not text or event.get("bot_id"):
                return

            asyncio.create_task(
                self._process_message(
                    text=text,
                    thread_ts=thread_ts,
                    channel_id=channel_id,
                    client=client,
                )
            )

    async def _process_message(
        self, text: str, thread_ts: str, channel_id: str, client
    ) -> None:
        """Classify the case and store it in the knowledge base."""
        try:
            categoria = await self._clasificador.clasificar(text)
            conversation = await self._conv_repo.get_or_create(
                thread_ts=thread_ts, channel_id=channel_id
            )
            await self._conv_repo.append_message(
                conversation_id=conversation.id,
                role="user",
                content=text,
            )
            await self._kb_repo.upsert(
                thread_ts=thread_ts,
                categoria=categoria,
                problema=text,
                channel_id=channel_id,
            )
            logger.info("Case %s classified as %s", thread_ts, categoria)

        except Exception as exc:
            logger.error("Error processing message %s: %s", thread_ts, exc)

    async def handle_event(self, request: Request) -> Response:
        """Entry point from the REST adapter."""
        return await self._handler.handle(request)
