"""
Knowledge Repository — CRUD for knowledge_base in RDS PostgreSQL.
"""
import logging
import os
import uuid
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)


class KnowledgeRepository:
    """Data access layer for the support knowledge base."""

    def __init__(self) -> None:
        database_url = os.environ.get("DATABASE_URL", "")
        async_url = database_url.replace("postgresql://", "postgresql+asyncpg://")
        self._engine = create_async_engine(async_url, echo=False)
        self._session_factory = sessionmaker(
            self._engine, class_=AsyncSession, expire_on_commit=False
        )

    async def upsert(
        self,
        thread_ts: str,
        categoria: str,
        problema: str,
        channel_id: str,
        jira_ticket: str | None = None,
        empresa: str | None = None,
    ) -> None:
        """
        Insert a new knowledge base entry or update the category if the
        thread_ts already exists.
        """
        async with self._session_factory() as session:
            result = await session.execute(
                text("SELECT id FROM knowledge_base WHERE jira_ticket = :jt"),
                {"jt": thread_ts},
            )
            row = result.fetchone()

            if row:
                await session.execute(
                    text(
                        "UPDATE knowledge_base SET categoria = :cat, updated_at = now() "
                        "WHERE id = :id"
                    ),
                    {"cat": categoria, "id": str(row.id)},
                )
            else:
                await session.execute(
                    text(
                        "INSERT INTO knowledge_base "
                        "(id, jira_ticket, categoria, problema, empresa, status) "
                        "VALUES (:id, :jt, :cat, :prob, :emp, 'ABIERTA')"
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "jt": jira_ticket or thread_ts,
                        "cat": categoria,
                        "prob": problema,
                        "emp": empresa,
                    },
                )
            await session.commit()

    async def mark_resolved(self, jira_ticket: str, solucion: str) -> None:
        """Mark a case as resolved and store the solution."""
        async with self._session_factory() as session:
            await session.execute(
                text(
                    "UPDATE knowledge_base "
                    "SET status = 'CERRADA', solucion = :sol "
                    "WHERE jira_ticket = :jt"
                ),
                {"sol": solucion, "jt": jira_ticket},
            )
            await session.commit()
