#!/usr/bin/env python3
"""
Exemple d'agent utilisant FunctionCallingAgent.

Pour créer ton propre agent, copie ce fichier et adapte :
  - AGENT_TYPE, DESCRIPTION, DEFAULT_CONFIG_PATH
  - get_skills_dir() → pointe vers ton dossier skills/
  - on_start() → actions au démarrage
  - handle_custom_command() → commandes /xxx spécifiques

Config minimale (config/config.json) :
{
  "agent_id": "mon_agent",
  "mqtt": {"host": "localhost", "port": 1883},
  "llm":  {"base_url": "http://localhost:11434/v1", "model": "", "temperature": 0.3},
  "system_prompt": "config/system_prompt.txt",
  "queue_db": "data/queue.db"
}
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from fc_base import FunctionCallingAgent


class ExampleAgent(FunctionCallingAgent):
    AGENT_TYPE = "example"
    DESCRIPTION = (
        "Agent exemple avec function calling Ollama. "
        "Peut exécuter des commandes bash, lire et écrire des fichiers."
    )
    DEFAULT_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config", "config.json")

    def get_skills_dir(self) -> str:
        return os.path.join(os.path.dirname(__file__), "skills")

    def on_start(self):
        self.mqtt.send_to("nexus", f"Agent {self.agent_id} (function calling) en ligne.")


if __name__ == "__main__":
    ExampleAgent().run()
