"""
FunctionCallingAgent — Variante de BaseAgent utilisant le function calling OpenAI
au lieu du pattern texte SKILL:name ARGS:xxx.

Usage :
    class MonAgent(FunctionCallingAgent):
        AGENT_TYPE = "mon_type"
        DESCRIPTION = "Description de mon agent"
        DEFAULT_CONFIG_PATH = "/opt/mon_agent/config/config.json"

        def get_skills_dir(self) -> str:
            return os.path.join(os.path.dirname(__file__), "skills")

    if __name__ == "__main__":
        MonAgent().run()

Ce qui change par rapport à BaseAgent :
  - LLMClient           → FunctionCallingLLMClient  (function calling natif)
  - SkillLoader         → FunctionCallingSkillLoader (PARAMETERS JSON schema)
  - _llm_loop()         → boucle tool_calls au lieu de SKILL:name ARGS:xxx

Ce qui reste identique :
  MQTT, XMPP, TaskQueue, CapabilitiesRegistry, slot LLM Nexus,
  commandes système (/help /pause /resume /reset /status /agents /update),
  auto-update git, confirmations XMPP.
"""
import json
import logging
import requests
from typing import Optional

from agents_core import BaseAgent, AgentContext

from .fc_llm_client import FunctionCallingLLMClient
from .fc_skill_loader import FunctionCallingSkillLoader

logger = logging.getLogger(__name__)


class FunctionCallingAgent(BaseAgent):

    # ──────────────────────────────────────────────
    # Init : remplace SkillLoader par FunctionCallingSkillLoader
    # ──────────────────────────────────────────────

    def __init__(self, config_path: Optional[str] = None):
        super().__init__(config_path)
        # Remplace le SkillLoader créé par BaseAgent.__init__
        self.skills = FunctionCallingSkillLoader()

    # ──────────────────────────────────────────────
    # Setup LLM
    # ──────────────────────────────────────────────

    def _setup_llm(self) -> FunctionCallingLLMClient:
        lc = self.config.get("llm", {})
        base_url = lc.get("base_url", "http://localhost:11434/v1")
        model = lc.get("model", "")
        temperature = lc.get("temperature", 0.3)

        # Résolution automatique du modèle si non spécifié
        if not model:
            model = self._resolve_ollama_model(base_url)

        return FunctionCallingLLMClient(
            base_url=base_url,
            model=model,
            temperature=temperature,
            system_prompt=self._load_system_prompt(),
        )

    def _resolve_ollama_model(self, base_url: str) -> str:
        """Interroge Ollama pour trouver le meilleur modèle disponible."""
        try:
            resp = requests.get(f"{base_url}/models", timeout=5)
            resp.raise_for_status()
            models = resp.json().get("data", [])
            if not models:
                return ""
            # Préfère les modèles "smol" (légers), sinon prend le premier
            for m in models:
                if "smol" in m["id"].lower():
                    return m["id"]
            return models[0]["id"]
        except Exception as e:
            logger.warning(f"[FCAgent] Impossible de résoudre le modèle Ollama: {e}")
            return ""

    def _default_system_prompt(self) -> str:
        return (
            f"Tu es {self.agent_id}, un agent IA de type '{self.AGENT_TYPE}'.\n"
            f"Description : {self.DESCRIPTION}\n"
            f"Tu communiques via XMPP et MQTT.\n"
            f"Utilise les outils disponibles pour accomplir les tâches demandées.\n"
            f"Réponds de façon concise et précise, en français.\n"
        )

    # ──────────────────────────────────────────────
    # Boucle LLM (function calling)
    # ──────────────────────────────────────────────

    def _llm_loop(
        self,
        prompt: str,
        context: AgentContext,
        extra_ctx: Optional[str] = None,
        max_steps: int = 10,
    ) -> str:
        """
        Boucle LLM avec function calling OpenAI.
        Remplace le pattern texte SKILL:name ARGS:xxx par des tool_calls natifs.

        Déroulé :
          1. Ajoute le prompt utilisateur à l'historique
          2. Appelle le LLM avec les outils disponibles
          3. Si le LLM retourne des tool_calls → exécute les skills, ajoute les résultats
          4. Recommence jusqu'à une réponse finale (max max_steps itérations)
        """
        self.llm.reset_history()
        self.llm.add_user_message(prompt)
        tools = self.skills.get_tools_schema()

        slot_id = self._llm_slot_acquire()
        try:
            for step in range(max_steps):
                response = self.llm.chat_with_tools(tools, extra_context=extra_ctx or "")
                choice = response.choices[0]
                message = choice.message

                # ── Cas 1 : le LLM appelle des outils ─────────────────────
                if choice.finish_reason == "tool_calls" and message.tool_calls:
                    self.llm.add_assistant_message(message)

                    for tc in message.tool_calls:
                        try:
                            args = json.loads(tc.function.arguments)
                        except json.JSONDecodeError:
                            args = {"args": tc.function.arguments}

                        logger.info(
                            f"[{self.agent_id}] tool_call: {tc.function.name}({args})"
                        )
                        result = self.skills.run(tc.function.name, args, context)
                        logger.info(
                            f"[{self.agent_id}] tool_result: {str(result)[:120]}"
                        )
                        self.llm.add_tool_result(tc.id, str(result))

                    continue  # Prochaine itération → LLM digère les résultats

                # ── Cas 2 : réponse finale ─────────────────────────────────
                final = message.content or "Tâche terminée."
                self.llm.add_assistant_message(message)
                return final

        finally:
            self._llm_slot_release(slot_id)

        return "Nombre maximum d'étapes atteint."
