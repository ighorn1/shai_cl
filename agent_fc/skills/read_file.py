"""
Lit le contenu d'un fichier texte.
"""

DESCRIPTION = "Lit et retourne le contenu d'un fichier texte"

PARAMETERS = {
    "type": "object",
    "properties": {
        "path": {
            "type": "string",
            "description": "Chemin absolu ou relatif du fichier à lire",
        },
        "max_lines": {
            "type": "integer",
            "description": "Nombre maximum de lignes à retourner (0 = tout le fichier)",
        },
    },
    "required": ["path"],
}


def run(args: dict, context) -> str:
    path = args.get("path", "").strip()
    max_lines = int(args.get("max_lines", 0))

    if not path:
        return "Erreur : chemin manquant"

    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        if max_lines > 0:
            lines = lines[:max_lines]
        return "".join(lines)
    except FileNotFoundError:
        return f"Fichier introuvable : {path}"
    except PermissionError:
        return f"Permission refusée : {path}"
    except Exception as e:
        return f"Erreur lecture : {e}"
