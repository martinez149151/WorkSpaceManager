#!/usr/bin/env python3
"""Calcula el code churn (lineas anadidas + eliminadas) por archivo y por componente.

Modos:
  pr       Churn del diff entre --base y --head (Pull Request).
  history  Churn de los commits de los ultimos --days dias (necesita historial completo).
"""
import argparse
import csv
import re
import subprocess
import sys

if __package__:
    from .safe_paths import safe_path
else:
    from safe_paths import safe_path
from collections import defaultdict


def git_ref(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", value):
        raise ValueError("Referencia Git no permitida")
    if ".." in value or "//" in value:
        raise ValueError("Referencia Git no permitida")
    return value


def run(cmd):
    if (
        len(cmd) == 5
        and cmd[:3] == ["git", "diff", "--numstat"]
        and cmd[4] == "--"
    ):
        base, head = cmd[3].split("...")
        safe_cmd = ["git", "diff", "--numstat",
                    git_ref(base) + "..." + git_ref(head), "--"]
    elif (
        len(cmd) == 5
        and cmd[:2] == ["git", "log"]
        and re.fullmatch(r"--since=[0-9]+[.]days", cmd[2])
        and cmd[3:] == ["--numstat", "--format="]
    ):
        safe_cmd = ["git", "log", cmd[2], "--numstat", "--format="]
    else:
        raise ValueError("Comando Git no permitido")

    return subprocess.run(
        safe_cmd, check=True, capture_output=True, text=True
    ).stdout


def component(path):
    parts = path.replace("\\", "/").split("/")
    if "Services" in parts:
        i = parts.index("Services")
        if i + 1 < len(parts):
            return parts[i + 1]
    for name in ("Shared", "WebApp", "MobileApp", "tests", ".github", "deploy", "tools"):
        if name in parts:
            return name
    return "otros"


def parse_numstat(text):
    """Devuelve {archivo: [anadidas, eliminadas]} a partir de la salida de --numstat."""
    files = defaultdict(lambda: [0, 0])
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        add, dele, path = parts
        if add == "-" or dele == "-":  # binarios
            continue
        files[path][0] += int(add)
        files[path][1] += int(dele)
    return files


def aggregate(files):
    by_comp = defaultdict(lambda: [0, 0])
    for path, (a, d) in files.items():
        c = component(path)
        by_comp[c][0] += a
        by_comp[c][1] += d
    return by_comp


def render(files, by_comp, top, warn_lines, title):
    lines = [f"## {title}", "", "| Componente | Añadidas | Eliminadas | Churn |", "|---|---:|---:|---:|"]
    for c, (a, d) in sorted(by_comp.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
        lines.append(f"| {c} | {a} | {d} | {a + d} |")
    lines += ["", f"### Los {top} archivos con más churn", "", "| Archivo | Churn |", "|---|---:|"]
    ranked = sorted(files.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:top]
    for path, (a, d) in ranked:
        lines.append(f"| {path} | {a + d} |")
    warns = [(p, a + d) for p, (a, d) in files.items() if a + d > warn_lines]
    return "\n".join(lines) + "\n", warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["pr", "history"], default="pr")
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--warn-lines", type=int, default=500, help="umbral de aviso por archivo")
    ap.add_argument("--csv", help="fichero CSV de salida")
    ap.add_argument("--summary", help="fichero Markdown de salida (por ejemplo $GITHUB_STEP_SUMMARY)")
    args = ap.parse_args()

    if args.mode == "pr":
        text = run(["git", "diff", "--numstat", f"{args.base}...{args.head}", "--"])
        title = f"Code churn del Pull Request ({args.base}...{args.head})"
    else:
        text = run(["git", "log", f"--since={args.days}.days", "--numstat", "--format="])
        title = f"Code churn de los últimos {args.days} días"

    files = parse_numstat(text)
    by_comp = aggregate(files)
    md, warns = render(files, by_comp, args.top, args.warn_lines, title)
    print(md)
    if args.summary:
        with open(safe_path(args.summary, summary=True), "a", encoding="utf-8") as f:
            f.write(md)
    if args.csv:
        with open(safe_path(args.csv), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["archivo", "componente", "anadidas", "eliminadas", "churn"])
            for p, (a, d) in sorted(files.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
                w.writerow([p, component(p), a, d, a + d])
    for p, n in warns:
        print(f"::warning file={p}::Churn alto ({n} líneas); candidato a refactorización")
    return 0


if __name__ == "__main__":
    sys.exit(main())
