"""
Claude Chat Service — multi-turn conversations with conversation history.
"""
import logging
import os
from typing import List
import anthropic

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Eres un asistente de soporte técnico para Finkargo.
Ayudas al equipo a resolver casos del canal #soporte-tech.
Basándote en el historial del hilo, sugiere respuestas claras y concisas."""


class ClaudeChatService:
    """Manages multi-turn conversations with Claude using thread history."""

    def __init__(self) -> None:
        self._client = anthropic.AsyncAnthropic(
            api_key=os.environ.get("ANTHROPIC_API_KEY")
        )

    async def get_suggestion(
        self,
        messages: List[dict],
        categoria: str | None = None,
    ) -> str:
        """
        Generate a response suggestion for the support agent.

        Args:
            messages: Conversation history [{role, content}].
            categoria: Case category for additional context.

        Returns:
            Suggested response text.
        """
        system = SYSTEM_PROMPT
        if categoria:
            system += f"\n\nEste caso está clasificado como: {categoria}."

        try:
            response = await self._client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=512,
                system=system,
                messages=messages,
            )
            return response.content[0].text.strip()

        except Exception as exc:
            logger.error("Claude chat failed: %s", exc)
            return "No se pudo generar una sugerencia en este momento."
