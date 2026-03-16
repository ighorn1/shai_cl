"""
Chargeur de skills compatible avec le function calling OpenAI.

Format d'un skill FC (skills/mon_skill.py) :

    DESCRIPTION = "Ce que fait le skill"

    PARAMETERS = {
        "type": "object",
        "properties": {
            "param1": {"type": "string", "description": "..."},
        },
        "required": ["param1"],
    }

    def run(args: dict, context) -> str:
        ...

Compatibilité ascendante : les anciens skills (DESCRIPTION + USAGE + run(args: str))
sont chargés avec un schéma générique et leur run() reçoit le dict converti en str.
"""
import importlib.util
import json
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


class FunctionCallingSkill:
    def __init__(self, name: str, description: str, parameters: dict, module):
        self.name = name
        self.description = description
        self.parameters = parameters
        self._module = module
        # Détecte si le skill natif accepte un dict ou une str
        self._native_fc = hasattr(module, "PARAMETERS")

    def run(self, args: dict, context) -> str:
        try:
            if self._native_fc:
                return self._module.run(args, context)
            else:
                # Compat anciens skills : convertit le dict en str
                arg_str = args.get("args", json.dumps(args, ensure_ascii=False))
                return self._module.run(arg_str, context)
        except Exception as e:
            logger.error(f"[Skill:{self.name}] Erreur: {e}", exc_info=True)
            return f"Erreur dans le skill '{self.name}': {e}"

    def to_tool_schema(self) -> dict:
        """Retourne le schéma OpenAI tools pour ce skill."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class FunctionCallingSkillLoader:
    """
    Remplace SkillLoader pour les agents FC.
    Compatible avec BaseAgent.run() : expose list_names(),
    load_directory(), capabilities_summary() et system_prompt_section().
    """

    def __init__(self):
        self._skills: dict[str, FunctionCallingSkill] = {}

    def load_directory(self, skills_dir: str):
        if not os.path.isdir(skills_dir):
            logger.warning(f"[FCSkillLoader] Dossier skills introuvable : {skills_dir}")
            return

        for filename in sorted(os.listdir(skills_dir)):
            if filename.startswith("_") or not filename.endswith(".py"):
                continue
            name = filename[:-3]
            path = os.path.join(skills_dir, filename)
            self._load_skill(name, path)

        logger.info(
            f"[FCSkillLoader] {len(self._skills)} skill(s) chargé(s) : {list(self._skills.keys())}"
        )

    def _load_skill(self, name: str, path: str):
        try:
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if not hasattr(module, "run"):
                logger.warning(f"[FCSkillLoader] {name} ignoré : pas de fonction run()")
                return

            description = getattr(module, "DESCRIPTION", f"Skill {name}")

            # Format natif FC : PARAMETERS défini
            if hasattr(module, "PARAMETERS"):
                parameters = module.PARAMETERS
            else:
                # Compat : skill ancien format (USAGE) → schéma générique à un paramètre
                usage = getattr(module, "USAGE", f"SKILL:{name} ARGS:<arguments>")
                parameters = {
                    "type": "object",
                    "properties": {
                        "args": {
                            "type": "string",
                            "description": f"Arguments du skill. Usage : {usage}",
                        }
                    },
                    "required": ["args"],
                }

            self._skills[name] = FunctionCallingSkill(name, description, parameters, module)
            logger.debug(f"[FCSkillLoader] Skill chargé : {name}")

        except Exception as e:
            logger.error(f"[FCSkillLoader] Erreur chargement {name}: {e}")

    def get(self, name: str) -> Optional[FunctionCallingSkill]:
        return self._skills.get(name)

    def run(self, name: str, args: dict, context) -> str:
        skill = self.get(name)
        if skill is None:
            return f"Skill inconnu : '{name}'. Disponibles : {self.list_names()}"
        return skill.run(args, context)

    def list_names(self) -> list[str]:
        return list(self._skills.keys())

    def get_tools_schema(self) -> list[dict]:
        """Retourne la liste des outils au format OpenAI tools."""
        return [s.to_tool_schema() for s in self._skills.values()]

    def capabilities_summary(self) -> list[dict]:
        """Compatible avec BaseAgent._publish_capabilities()."""
        return [
            {
                "name": s.name,
                "description": s.description,
                "usage": json.dumps(s.parameters, ensure_ascii=False),
            }
            for s in self._skills.values()
        ]

    def system_prompt_section(self) -> str:
        """
        Retourne "" : les outils sont déclarés via JSON schema (tool_calls),
        pas via une section textuelle dans le prompt.
        Compatible avec BaseAgent.run() qui appelle cette méthode.
        """
        return ""
