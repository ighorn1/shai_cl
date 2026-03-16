"""
Client LLM utilisant l'API OpenAI-compatible avec function calling.
Compatible avec Ollama (http://localhost:11434/v1).

Remplace LLMClient (agents_core) pour les agents utilisant FunctionCallingAgent.
"""
import json
import logging
from typing import Optional

from openai import OpenAI

logger = logging.getLogger(__name__)


class FunctionCallingLLMClient:
    """
    Client LLM avec function calling natif OpenAI.
    Gère l'historique de conversation et les tool_calls.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434/v1",
        model: str = "",
        temperature: float = 0.3,
        system_prompt: str = "",
    ):
        self.client = OpenAI(base_url=base_url, api_key="ollama")
        self.model = model
        self.temperature = temperature
        self.system_prompt = system_prompt
        self._history: list[dict] = []

    # ──────────────────────────────────────────────
    # Appels LLM
    # ──────────────────────────────────────────────

    def chat_with_tools(self, tools: list[dict], extra_context: str = "") -> object:
        """
        Envoie l'historique en cours + les outils disponibles au LLM.
        Retourne la réponse brute (openai ChatCompletion).
        """
        messages = []

        # System prompt (+ contexte dynamique éventuel)
        full_prompt = self.system_prompt
        if extra_context:
            full_prompt += f"\n\n{extra_context}"
        if full_prompt:
            messages.append({"role": "system", "content": full_prompt})

        # Historique (fenêtre des 20 derniers messages)
        messages.extend(self._history[-20:])

        kwargs: dict = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        try:
            return self.client.chat.completions.create(**kwargs)
        except Exception as e:
            logger.error(f"[FunctionCallingLLMClient] Erreur API: {e}")
            raise

    # ──────────────────────────────────────────────
    # Gestion de l'historique
    # ──────────────────────────────────────────────

    def add_user_message(self, content: str):
        self._history.append({"role": "user", "content": content})

    def add_assistant_message(self, message):
        """Ajoute un message assistant (avec ou sans tool_calls) à l'historique."""
        msg: dict = {"role": "assistant", "content": message.content or ""}
        if message.tool_calls:
            msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in message.tool_calls
            ]
        self._history.append(msg)

    def add_tool_result(self, tool_call_id: str, result: str):
        """Ajoute le résultat d'un tool call à l'historique."""
        self._history.append({
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": result,
        })

    def reset_history(self):
        """Efface l'historique de conversation (compatible avec BaseAgent._handle_system_command)."""
        self._history = []
