"""
Clasificador Service — classifies support cases into predefined categories
using the Claude API.
"""
import logging
import os
import anthropic

logger = logging.getLogger(__name__)

CATEGORIAS = [
    "ONBOARDING",
    "FACTURACION",
    "ACCESO",
    "DOCUMENTOS",
    "INTEGRACION",
    "BUG",
    "CONSULTA",
    "OTRO",
]

SYSTEM_PROMPT = f"""Eres un clasificador de casos de soporte técnico para Finkargo.
Tu única tarea es leer el texto de un caso y responder con UNA sola palabra:
la categoría que mejor describe el problema.

Categorías válidas: {", ".join(CATEGORIAS)}

Responde ÚNICAMENTE con el nombre de la categoría, sin explicación ni puntuación."""


class ClasificadorService:
    """Classifies support cases using Claude."""

    def __init__(self) -> None:
        self._client = anthropic.AsyncAnthropic(
            api_key=os.environ.get("ANTHROPIC_API_KEY")
        )

    async def clasificar(self, texto: str) -> str:
        """
        Classify the given support case text into a category.

        Returns one of: ONBOARDING, FACTURACION, ACCESO, DOCUMENTOS,
        INTEGRACION, BUG, CONSULTA, OTRO.
        """
        try:
            message = await self._client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=10,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": texto}],
            )
            categoria = message.content[0].text.strip().upper()
            if categoria not in CATEGORIAS:
                logger.warning("Unexpected category '%s', defaulting to OTRO", categoria)
                return "OTRO"
            return categoria

        except Exception as exc:
            logger.error("Classification failed: %s", exc)
            return "OTRO"
