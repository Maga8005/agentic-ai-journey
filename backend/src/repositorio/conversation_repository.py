"""
Conversation Repository — CRUD for chat_conversations in RDS PostgreSQL.
"""
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)


@dataclass
class Conversation:
    """Domain model for a support conversation thread."""

    id: str
    thread_ts: str
    channel_id: str
    jira_ticket: Optional[str]
    categoria: Optional[str]
    messages: List[dict] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ConversationRepository:
    """Data access layer for conversation history."""

    def __init__(self) -> None:
        database_url = os.environ.get("DATABASE_URL", "")
        # SQLAlchemy async requires postgresql+asyncpg driver
        async_url = database_url.replace("postgresql://", "postgresql+asyncpg://")
        self._engine = create_async_engine(async_url, echo=False)
        self._session_factory = sessionmaker(
            self._engine, class_=AsyncSession, expire_on_commit=False
        )

    async def get_or_create(self, thread_ts: str, channel_id: str) -> Conversation:
        """Return existing conversation or create a new one."""
        async with self._session_factory() as session:
            result = await session.execute(
                text(
                    "SELECT id, thread_ts, channel_id, jira_ticket, categoria, messages, "
                    "created_at, updated_at FROM chat_conversations WHERE thread_ts = :ts"
                ),
                {"ts": thread_ts},
            )
            row = result.fetchone()
            if row:
                return Conversation(
                    id=str(row.id),
                    thread_ts=row.thread_ts,
                    channel_id=row.channel_id,
                    jira_ticket=row.jira_ticket,
                    categoria=row.categoria,
                    messages=row.messages or [],
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                )

            new_id = str(uuid.uuid4())
            await session.execute(
                text(
                    "INSERT INTO chat_conversations (id, thread_ts, channel_id, messages) "
                    "VALUES (:id, :ts, :channel, '[]'::jsonb)"
                ),
                {"id": new_id, "ts": thread_ts, "channel": channel_id},
            )
            await session.commit()
            return Conversation(id=new_id, thread_ts=thread_ts, channel_id=channel_id, jira_ticket=None, categoria=None)

    async def append_message(
        self, conversation_id: str, role: str, content: str
    ) -> None:
        """Append a message to the conversation history."""
        async with self._session_factory() as session:
            await session.execute(
                text(
                    "UPDATE chat_conversations "
                    "SET messages = messages || jsonb_build_array("
                    "  jsonb_build_object('role', :role, 'content', :content, 'ts', now())"
                    "), updated_at = now() "
                    "WHERE id = :id"
                ),
                {"role": role, "content": content, "id": conversation_id},
            )
            await session.commit()
