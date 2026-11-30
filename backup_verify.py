#!/usr/bin/env python3
"""backup-verify — comprueba que el último snapshot de restic es reciente.

Opcionalmente ejecuta `restic check` para verificar la integridad del repositorio.
Pensado para ejecutarse desde un timer de systemd y avisar si el backup no se hizo.

Autor: Pablo Segovia Alcoceba · Licencia: MIT
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Comprueba la antigüedad del último snapshot de restic."
    )
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=26.0,
        help="edad máxima aceptada del último snapshot, en horas (por defecto 26)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="ejecuta `restic check` tras validar el snapshot",
    )
    parser.add_argument(
        "--read-data-subset",
        default=None,
        help="porcentaje de datos a releer en `restic check`, p. ej. 5%%",
    )
    parser.add_argument(
        "--repo",
        default=os.environ.get("RESTIC_REPOSITORY"),
        help="repositorio restic (por defecto, RESTIC_REPOSITORY)",
    )
    parser.add_argument(
        "--password-file",
        default=os.environ.get("RESTIC_PASSWORD_FILE"),
        help="fichero de contraseña (por defecto, RESTIC_PASSWORD_FILE)",
    )
    parser.add_argument("--json", action="store_true", help="salida en JSON")
    return parser.parse_args()


def restic_env(args: argparse.Namespace) -> dict[str, str]:
    env = os.environ.copy()
    if args.repo:
        env["RESTIC_REPOSITORY"] = args.repo
    if args.password_file:
        env["RESTIC_PASSWORD_FILE"] = args.password_file
    return env


def run_restic(env: dict[str, str], *cmd: str) -> str:
    proc = subprocess.run(
        ["restic", *cmd], env=env, capture_output=True, text=True, check=False
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"restic {' '.join(cmd)} falló")
    return proc.stdout


def latest_snapshot(env: dict[str, str]) -> dict | None:
    raw = run_restic(env, "snapshots", "--json")
    snapshots = json.loads(raw or "[]")
    if not snapshots:
        return None
    return max(snapshots, key=lambda snap: snap.get("time", ""))


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def main() -> int:
    args = parse_args()

    if not shutil.which("restic"):
        print("error: restic no está en PATH", file=sys.stderr)
        return 2

    env = restic_env(args)
    if not env.get("RESTIC_REPOSITORY"):
        print("error: define RESTIC_REPOSITORY o usa --repo", file=sys.stderr)
        return 2

    result: dict = {
        "status": "ok",
        "snapshot": None,
        "age_hours": None,
        "check": None,
        "error": None,
    }

    try:
        snapshot = latest_snapshot(env)
        if snapshot is None:
            result.update(status="fail", error="no hay snapshots en el repositorio")
        else:
            when = parse_time(snapshot["time"])
            age = (datetime.now(timezone.utc) - when).total_seconds() / 3600
            result.update(
                snapshot=snapshot.get("short_id") or snapshot.get("id"),
                age_hours=round(age, 1),
            )
            if age > args.max_age_hours:
                result.update(
                    status="fail",
                    error=(
                        f"último snapshot hace {age:.1f} h "
                        f"(máximo {args.max_age_hours:g} h)"
                    ),
                )

        if args.check and result["status"] == "ok":
            check_cmd = ["check"]
            if args.read_data_subset:
                check_cmd.append(f"--read-data-subset={args.read_data_subset}")
            run_restic(env, *check_cmd)
            result["check"] = "ok"

    except (RuntimeError, json.JSONDecodeError, KeyError, ValueError) as exc:
        result.update(status="fail", error=str(exc))

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result["status"] == "ok":
        print(
            f"OK: último snapshot {result['snapshot']} "
            f"hace {result['age_hours']} h"
        )
        if result["check"]:
            print("OK: restic check")
    else:
        print(f"FALLO: {result['error']}", file=sys.stderr)

    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
