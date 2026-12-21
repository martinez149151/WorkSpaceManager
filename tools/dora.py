#!/usr/bin/env python3
"""Calcula las cuatro metricas DORA a partir de los eventos de GitHub.

Fuentes (todas via `gh api`, sin datos manuales):
  - Deployments del entorno de produccion (frecuencia de despliegue, lead time, CFR)
  - Pull Requests y commits (lead time for changes)
  - Issues con etiqueta incident / rollback / hotfix (change failure rate y MTTR)

Uso: dora.py --repo OWNER/REPO [--environment production] [--days 30] [--out f.json] [--summary f.md]
"""
import argparse
import json
import re
import statistics
import subprocess
import sys

if __package__:
    from .safe_paths import safe_path
else:
    from safe_paths import safe_path
from collections import Counter
from datetime import datetime, timedelta, timezone

FAIL_LABELS = ("incident", "rollback", "hotfix")


def ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# ------------------------------------------------------------------ capa de datos
def decode_many(text):
    """`gh api --paginate` concatena un JSON por pagina: se unen todas las listas."""
    dec, i, items, text = json.JSONDecoder(), 0, [], text.strip()
    while i < len(text):
        obj, i = dec.raw_decode(text, i)
        items.extend(obj if isinstance(obj, list) else [obj])
        while i < len(text) and text[i].isspace():
            i += 1
    return items


def validate_endpoint(path):
    pattern = (
        r"repos/[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+/"
        r"[A-Za-z0-9_./-]+"
        r"(?:[?][A-Za-z0-9_=&.-]+)?"
    )
    if not re.fullmatch(pattern, path):
        raise ValueError("Endpoint GitHub no permitido")
    if any(part in (".", "..") for part in path.split("?")[0].split("/")):
        raise ValueError("Endpoint GitHub no permitido")
    return path


def gh_list(path):
    out = subprocess.run(["gh", "api", "--paginate", "--", validate_endpoint(path)], check=True, capture_output=True, text=True).stdout
    return decode_many(out) if out.strip() else []


def gh_obj(path):
    out = subprocess.run(["gh", "api", "--", validate_endpoint(path)], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def fetch_deployments(repo, env):
    result = []
    for d in gh_list(f"repos/{repo}/deployments?environment={env}&per_page=100"):
        statuses = gh_list(f"repos/{repo}/deployments/{d['id']}/statuses?per_page=100")
        states = [s["state"] for s in statuses]
        success_times = [s["created_at"] for s in statuses if s["state"] == "success"]
        result.append({
            "id": d["id"], "sha": d["sha"], "ref": d["ref"], "created_at": d["created_at"],
            "succeeded": bool(success_times),
            "failed": (not success_times) and any(s in ("failure", "error") for s in states),
            "success_at": min(success_times) if success_times else None,
        })
    return sorted(result, key=lambda x: x["created_at"])


def fetch_lead_times(repo, deployments):
    """Para cada despliegue exitoso: primer commit de cada PR incluido -> hora del despliegue."""
    rows, seen, prev_sha = [], set(), None
    for d in [x for x in deployments if x["succeeded"]]:
        if prev_sha:
            shas = [c["sha"] for c in gh_obj(f"repos/{repo}/compare/{prev_sha}...{d['sha']}").get("commits", [])]
        else:
            shas = [d["sha"]]
        for sha in shas:
            prs = [p for p in gh_list(f"repos/{repo}/commits/{sha}/pulls") if p.get("merged_at")]
            if prs:
                for pr in prs:
                    if pr["number"] in seen:
                        continue
                    seen.add(pr["number"])
                    commits = gh_list(f"repos/{repo}/pulls/{pr['number']}/commits?per_page=100")
                    first = min(c["commit"]["author"]["date"] for c in commits)
                    rows.append({"pr": pr["number"], "start": first, "end": d["success_at"]})
            elif sha not in seen:
                seen.add(sha)
                c = gh_obj(f"repos/{repo}/commits/{sha}")
                rows.append({"pr": None, "start": c["commit"]["author"]["date"], "end": d["success_at"]})
        prev_sha = d["sha"]
    return rows


def fetch_issues(repo):
    issues = []
    for label in FAIL_LABELS:
        for i in gh_list(f"repos/{repo}/issues?labels={label}&state=all&per_page=100"):
            if "pull_request" in i:
                continue
            issues.append({
                "number": i["number"], "label": label, "body": i.get("body") or "",
                "created_at": i["created_at"], "closed_at": i.get("closed_at"),
            })
    return issues


# ------------------------------------------------------------------ calculo (puro)
def affected_version(body):
    m = re.search(r"Versi[oó]n afectada[:\s#*]*([A-Za-z0-9._/\-]+)", body or "")
    return m.group(1).lower() if m else None


def matches(deployment, token):
    t = token[4:] if token.startswith("sha-") else token
    return deployment["ref"].lower() == token or (len(t) >= 7 and deployment["sha"].lower().startswith(t))


def hours(seconds):
    return round(seconds / 3600, 2)


def compute(deployments, lead_times, issues, now, days):
    start = now - timedelta(days=days)
    window = [d for d in deployments if ts(d["created_at"]) >= start]
    ok = [d for d in window if d["succeeded"] and ts(d["success_at"]) >= start]

    # 1) Frecuencia de despliegue
    per_week = Counter(ts(d["success_at"]).strftime("%G-W%V") for d in ok)
    per_month = Counter(ts(d["success_at"]).strftime("%Y-%m") for d in ok)
    df = {"total": len(ok), "per_week_avg": round(len(ok) / (days / 7), 2),
          "per_week": dict(sorted(per_week.items())), "per_month": dict(sorted(per_month.items()))}

    # 2) Lead time for changes (mediana y p90)
    durations = sorted((ts(r["end"]) - ts(r["start"])).total_seconds() for r in lead_times
                       if r["end"] and ts(r["end"]) >= start)
    lt = {"count": len(durations)}
    if durations:
        p90 = durations[min(len(durations) - 1, int(round(0.9 * (len(durations) - 1))))]
        lt.update(median_hours=hours(statistics.median(durations)), p90_hours=hours(p90))

    # 3) Change failure rate
    tokens = {t for i in issues if (t := affected_version(i["body"]))}
    failed = [d for d in window if d["failed"] or (d["succeeded"] and any(matches(d, t) for t in tokens))]
    total = [d for d in window if d["succeeded"] or d["failed"]]
    cfr = {"failed": len(failed), "total": len(total),
           "percent": round(100 * len(failed) / len(total), 1) if total else None}

    # 4) MTTR
    times = sorted((ts(i["closed_at"]) - ts(i["created_at"])).total_seconds() for i in issues
                   if i["label"] == "incident" and i["closed_at"] and ts(i["closed_at"]) >= start)
    open_incidents = sum(1 for i in issues if i["label"] == "incident" and not i["closed_at"])
    mttr = {"incidents": len(times), "open_incidents": open_incidents}
    if times:
        mttr.update(mean_hours=hours(statistics.mean(times)), median_hours=hours(statistics.median(times)))

    return {"generated_at": now.isoformat(), "window_days": days,
            "deployment_frequency": df, "lead_time_for_changes": lt,
            "change_failure_rate": cfr, "mttr": mttr}


def to_markdown(m, env):
    df, lt, cfr, mt = m["deployment_frequency"], m["lead_time_for_changes"], m["change_failure_rate"], m["mttr"]
    fmt = lambda v, unit="": "sin datos" if v is None else f"{v}{unit}"
    lines = [f"## Métricas DORA ({env}, últimos {m['window_days']} días)", "",
             "| Métrica | Valor |", "|---|---|",
             f"| Frecuencia de despliegue | {df['total']} despliegues ({df['per_week_avg']} por semana) |",
             f"| Lead Time for Changes (mediana / p90) | {fmt(lt.get('median_hours'), ' h')} / {fmt(lt.get('p90_hours'), ' h')} ({lt['count']} cambios) |",
             f"| Change Failure Rate | {fmt(cfr['percent'], ' %')} ({cfr['failed']} de {cfr['total']}) |",
             f"| MTTR (media / mediana) | {fmt(mt.get('mean_hours'), ' h')} / {fmt(mt.get('median_hours'), ' h')} ({mt['incidents']} incidentes cerrados, {mt['open_incidents']} abiertos) |",
             "", "### Despliegues por semana", "", "| Semana | Despliegues |", "|---|---:|"]
    lines += [f"| {w} | {n} |" for w, n in df["per_week"].items()] or ["| - | 0 |"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--environment", default="production")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--out", default="dora-metrics.json")
    ap.add_argument("--summary")
    args = ap.parse_args()

    deployments = fetch_deployments(args.repo, args.environment)
    lead_times = fetch_lead_times(args.repo, deployments)
    issues = fetch_issues(args.repo)
    metrics = compute(deployments, lead_times, issues, datetime.now(timezone.utc), args.days)

    with open(safe_path(args.out), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)
    md = to_markdown(metrics, args.environment)
    print(md)
    if args.summary:
        with open(safe_path(args.summary, summary=True), "a", encoding="utf-8") as f:
            f.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
