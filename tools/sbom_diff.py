#!/usr/bin/env python3
"""Compara dos SBOM CycloneDX y lista dependencias anadidas, eliminadas y actualizadas.

Uso: sbom_diff.py base.cdx.json head.cdx.json > diff.md
Si existe GITHUB_OUTPUT, escribe changed=true|false.
"""
import json
import os
import sys

if __package__:
    from .safe_paths import safe_path
else:
    from safe_paths import safe_path
from collections import defaultdict


def load(path):
    with open(safe_path(path), encoding="utf-8") as f:
        data = json.load(f)
    comps = defaultdict(set)
    for c in data.get("components", []):
        if c.get("type") != "library":
            continue
        purl = c.get("purl", "")
        if not purl.startswith("pkg:nuget/"):
            continue
        name = c.get("name", "")
        if name.startswith("WorkSpaceManager"):  # componentes propios
            continue
        comps[name].add(c.get("version", "?"))
    return comps


def main():
    if len(sys.argv) != 3:
        print("Uso: sbom_diff.py base.cdx.json head.cdx.json", file=sys.stderr)
        return 2
    base, head = load(sys.argv[1]), load(sys.argv[2])
    added = sorted(n for n in head if n not in base)
    removed = sorted(n for n in base if n not in head)
    updated = sorted(n for n in head if n in base and head[n] != base[n])

    lines = ["## Cambios de dependencias (diff de SBOM)", ""]
    if not (added or removed or updated):
        lines.append("No hay cambios en las dependencias NuGet.")
    if added:
        lines += ["### Añadidas", "", "| Paquete | Versión |", "|---|---|"]
        lines += [f"| {n} | {', '.join(sorted(head[n]))} |" for n in added] + [""]
    if removed:
        lines += ["### Eliminadas", "", "| Paquete | Versión |", "|---|---|"]
        lines += [f"| {n} | {', '.join(sorted(base[n]))} |" for n in removed] + [""]
    if updated:
        lines += ["### Actualizadas", "", "| Paquete | Antes | Ahora |", "|---|---|---|"]
        lines += [f"| {n} | {', '.join(sorted(base[n]))} | {', '.join(sorted(head[n]))} |" for n in updated] + [""]
    if added or removed or updated:
        lines.append("Este Pull Request cambia dependencias: requiere la aprobación del responsable de seguridad.")
    print("\n".join(lines))

    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"changed={'true' if (added or removed or updated) else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
