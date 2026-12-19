#!/usr/bin/env python3
"""dockerclean - Safe Docker Storage Analyzer & Retention-Based Pruner."""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Befehl fehlgeschlagen ({' '.join(cmd)}): {res.stderr.strip()}")
    return res.stdout


def fetch_docker_df() -> list[dict]:
    out = run_cmd(["docker", "system", "df", "--format", "{{json .}}"])
    rows = []
    for line in out.splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def fetch_dangling_volumes() -> list[str]:
    out = run_cmd(["docker", "volume", "ls", "-qf", "dangling=true"])
    return [line.strip() for line in out.splitlines() if line.strip()]


def print_df_table(rows: list[dict], dangling_vols: list[str]) -> None:
    print(f"{'TYPE':<18} {'TOTAL':<8} {'ACTIVE':<8} {'SIZE':<14} {'RECLAIMABLE'}")
    print("-" * 70)
    for r in rows:
        print(
            f"{r.get('Type', ''):<18} {str(r.get('TotalCount', '')):<8} "
            f"{str(r.get('Active', '')):<8} {r.get('Size', ''):<14} {r.get('Reclaimable', '')}"
        )
    print(f"\nVerwaiste (dangling) Volumes: {len(dangling_vols)}")


def send_discord_summary(webhook_url: str, days: int, actions: list[str]) -> None:
    if not webhook_url or "DEINE_ID" in webhook_url:
        return
    host = socket.gethostname()
    payload = {
        "embeds": [
            {
                "title": f"dockerclean Report ({host})",
                "description": f"Aufgeräumt (älter als {days} Tage):\n" + "\n".join(f"- {a}" for a in actions),
                "color": 0x38BDF8,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "footer": {"text": "dockerclean"},
            }
        ]
    }
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "dockerclean/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8):
        pass


def prune_docker(days: int, include_volumes: bool) -> list[str]:
    until_filter = f"until={days * 24}h"
    actions: list[str] = []

    steps = [
        ("Gestoppte Container", ["docker", "container", "prune", "-f", "--filter", until_filter]),
        ("Ungenutzte Images", ["docker", "image", "prune", "-a", "-f", "--filter", until_filter]),
        ("Build-Cache", ["docker", "builder", "prune", "-f", "--filter", until_filter]),
    ]
    if include_volumes:
        steps.append(("Verwaiste Volumes", ["docker", "volume", "prune", "-f"]))

    for label, cmd in steps:
        out = run_cmd(cmd)
        reclaimed = next((line.strip() for line in reversed(out.splitlines()) if "reclaimed" in line.lower()), "OK")
        actions.append(f"{label}: {reclaimed}")
        print(f"[PRUNE] {label} -> {reclaimed}")

    return actions


def main() -> int:
    parser = argparse.ArgumentParser(description="dockerclean: Docker Storage Analyzer & Safe Pruner")
    parser.add_argument("--days", type=int, default=14, help="Nur Ressourcen älter als X Tage löschen (Standard: 14)")
    parser.add_argument("--auto", action="store_true", help="Bereinigung wirklich ausführen (ohne Flag = nur Analyse)")
    parser.add_argument("--volumes", action="store_true", help="Auch verwaiste Volumes löschen (nur mit --auto)")
    parser.add_argument("--discord-webhook", default=os.getenv("DISCORD_WEBHOOK_URL", ""), help="Optionaler Discord Webhook")
    args = parser.parse_args()

    try:
        rows = fetch_docker_df()
        dangling_vols = fetch_dangling_volumes()
    except Exception as exc:
        print(f"Fehler bei Docker-Abfrage: {exc}", file=sys.stderr)
        return 1

    print("=== Docker Storage Übersicht (Vorher) ===")
    print_df_table(rows, dangling_vols)

    if not args.auto:
        print(f"\n[DRY-RUN] Keine Daten gelöscht. Nutze '--auto --days {args.days}' zum sicheren Aufräumen.")
        return 0

    print(f"\nStarte Bereinigung (Retention: {args.days} Tage)...")
    actions = prune_docker(days=args.days, include_volumes=args.volumes)

    print("\n=== Docker Storage Übersicht (Nachher) ===")
    print_df_table(fetch_docker_df(), fetch_dangling_volumes())

    if args.discord_webhook:
        try:
            send_discord_summary(args.discord_webhook, args.days, actions)
        except Exception as exc:
            print(f"[WARN] Discord-Meldung fehlgeschlagen: {exc}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
