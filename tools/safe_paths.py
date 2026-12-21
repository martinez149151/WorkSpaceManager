"""Validacion de rutas utilizadas por las herramientas de CI."""

import os
from pathlib import Path


def safe_path(value, summary=False):
    path = Path(value).resolve()
    root = Path.cwd().resolve()

    if summary:
        allowed = os.environ.get("GITHUB_STEP_SUMMARY")
        if allowed and path == Path(allowed).resolve():
            return path

    if not path.is_relative_to(root):
        raise ValueError("Ruta fuera del directorio permitido")

    return path
