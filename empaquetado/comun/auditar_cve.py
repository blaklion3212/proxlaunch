"""Audita con pip-audit las dependencias fijadas en los lockfiles (RF-E21b).

Se ejecuta con el Python del entorno de auditoría (lo crean ``auditar-cve.sh`` / ``.ps1``). Solo lee
los lockfiles: no instala ni resuelve nada de lo auditado. Necesita red.

Códigos de salida: 0 = auditoría registrada (haya o no vulnerabilidades); 1 = solo con
``--estricto``: no se pudo auditar o hay una vulnerabilidad con versión corregida. Una alerta sin
parche nunca bloquea.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

LIMITE_SEGUNDOS = 300


def auditar(lockfile: Path, salida: Path, cache: str) -> list[dict] | None:
    """Devuelve las dependencias según pip-audit, o ``None`` si no se pudo auditar."""
    salida.unlink(missing_ok=True)
    orden = [
        sys.executable, "-I", "-X", "utf8", "-m", "pip_audit",
        "--requirement", str(lockfile), "--require-hashes", "--disable-pip",
        "--progress-spinner", "off", "--timeout", "20",
        "--cache-dir", cache,
        "--format", "json", "--output", str(salida),
    ]  # fmt: skip
    try:
        res = subprocess.run(
            orden,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=LIMITE_SEGUNDOS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"  pip-audit no terminó en {LIMITE_SEGUNDOS}s")
        return None
    # pip-audit sale con 1 si hay vulnerabilidades: lo que indica éxito es el informe.
    try:
        return json.loads(salida.read_text("utf-8"))["dependencies"]
    except (OSError, ValueError, KeyError):
        for linea in (res.stderr or res.stdout).strip().splitlines()[-3:]:
            print(f"  {linea}")
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("lockfiles", nargs="+", type=Path)
    ap.add_argument("--registros", type=Path, required=True, help="carpeta de los informes")
    ap.add_argument("--estricto", action="store_true")
    args = ap.parse_args(argv)

    # Con microsegundos y PID: dos ejecuciones a la vez no pisan sus informes.
    marca = f"{datetime.now():%Y%m%d-%H%M%S-%f}-{os.getpid()}"
    args.registros.mkdir(parents=True, exist_ok=True)
    informe: list[str] = [f"Auditoría de CVE (pip-audit, base de datos de PyPI), {marca}"]
    sin_auditar = omitidas = con_parche = sin_parche = 0

    def anotar(texto: str) -> None:
        print(texto, flush=True)
        informe.append(texto)

    for lockfile in args.lockfiles:
        salida = args.registros / f"auditoria-cve-{marca}-{lockfile.stem}.json"
        # Caché nueva en cada consulta: sin red no se deben dar por actuales respuestas antiguas.
        with tempfile.TemporaryDirectory() as cache:
            deps = auditar(lockfile, salida, cache)
        if deps is None:
            sin_auditar += 1
            anotar(f"AVISO: {lockfile.name}: no se pudo auditar (¿sin red?)")
            continue
        vulnerables = [d for d in deps if d.get("vulns")]
        # La base de PyPI puede repetir un mismo aviso: se cuenta una vez por identificador.
        for d in vulnerables:
            d["vulns"] = list({v["id"]: v for v in d["vulns"]}.values())
        total = sum(len(d["vulns"]) for d in vulnerables)
        anotar(f"{lockfile.name}: {len(deps)} dependencias, {total} vulnerabilidad(es)")
        for d in deps:
            if d.get("skip_reason"):
                omitidas += 1
                anotar(f"  AVISO: {d['name']} no auditada: {d['skip_reason']}")
        for d in vulnerables:
            for v in d["vulns"]:
                arreglo = ", ".join(v.get("fix_versions") or [])
                if arreglo:
                    con_parche += 1
                else:
                    sin_parche += 1
                alias = ", ".join(v.get("aliases") or [])
                anotar(
                    f"  {d['name']} {d['version']}: {v['id']}"
                    + (f" ({alias})" if alias else "")
                    + f"; corregida en: {arreglo or 'sin parche'}"
                )

    anotar(
        f"Resumen: {con_parche} con parche, {sin_parche} sin parche, "
        f"{sin_auditar} lockfile(s) y {omitidas} dependencia(s) sin auditar"
    )
    registro = args.registros / f"auditoria-cve-{marca}.txt"
    registro.write_text("\n".join(informe) + "\n", "utf-8")
    print(f"Informe: {registro.name}")
    return 1 if args.estricto and (sin_auditar or omitidas or con_parche) else 0


if __name__ == "__main__":
    raise SystemExit(main())
