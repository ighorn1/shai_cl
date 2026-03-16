"""
Écrit ou modifie un fichier texte.
"""
import os

DESCRIPTION = "Écrit ou remplace le contenu d'un fichier texte"

PARAMETERS = {
    "type": "object",
    "properties": {
        "path": {
            "type": "string",
            "description": "Chemin absolu ou relatif du fichier à écrire",
        },
        "content": {
            "type": "string",
            "description": "Contenu à écrire dans le fichier",
        },
        "append": {
            "type": "boolean",
            "description": "Si true, ajoute le contenu à la fin du fichier au lieu de l'écraser (défaut: false)",
        },
    },
    "required": ["path", "content"],
}


def run(args: dict, context) -> str:
    path = args.get("path", "").strip()
    content = args.get("content", "")
    append = bool(args.get("append", False))

    if not path:
        return "Erreur : chemin manquant"

    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        mode = "a" if append else "w"
        with open(path, mode, encoding="utf-8") as f:
            f.write(content)
        action = "ajouté dans" if append else "écrit dans"
        return f"Contenu {action} {path} ({len(content)} caractères)"
    except PermissionError:
        return f"Permission refusée : {path}"
    except Exception as e:
        return f"Erreur écriture : {e}"
