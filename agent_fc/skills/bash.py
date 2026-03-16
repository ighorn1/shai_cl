"""
Exécute une commande bash sur le système local.
"""
import subprocess

DESCRIPTION = "Exécute une commande bash sur le système local et retourne la sortie"

PARAMETERS = {
    "type": "object",
    "properties": {
        "command": {
            "type": "string",
            "description": "La commande bash à exécuter (ex: ls -la /tmp, df -h, systemctl status nginx)",
        },
        "timeout": {
            "type": "integer",
            "description": "Timeout en secondes avant interruption (défaut: 30)",
        },
    },
    "required": ["command"],
}


def run(args: dict, context) -> str:
    command = args.get("command", "").strip()
    timeout = int(args.get("timeout", 30))

    if not command:
        return "Erreur : commande vide"

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = result.stdout.strip()
        error = result.stderr.strip()

        if result.returncode != 0:
            return f"[rc={result.returncode}]\n{error or output}"
        return output or "(pas de sortie)"

    except subprocess.TimeoutExpired:
        return f"Timeout après {timeout}s"
    except Exception as e:
        return f"Erreur : {e}"
