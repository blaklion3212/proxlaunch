"""Auditoría de CVE (``empaquetado/comun/auditar_cve.py``, 0.10.0): dependencias omitidas y
nombres de los informes.

pip-audit se sustituye por un doble que escribe el JSON pedido en ``--output``: no hay red.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

RUTA = Path(__file__).resolve().parents[1] / "empaquetado" / "comun" / "auditar_cve.py"

LIMPIA = {"name": "requests", "version": "2.32.0", "vulns": []}
OMITIDA = {"name": "paquete-raro", "skip_reason": "no está en PyPI"}


def vulnerable(*arreglos: str) -> dict:
    vuln = {"id": "PYSEC-0000-1", "fix_versions": list(arreglos), "aliases": []}
    return {"name": "urllib3", "version": "1.0", "vulns": [vuln]}


@pytest.fixture
def auditoria(tmp_path, monkeypatch, capsys):
    """``ejecutar(deps, *opciones)``; ``deps=None`` = pip-audit no deja informe (sin red)."""
    spec = importlib.util.spec_from_file_location("v0100_auditar_cve", RUTA)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    estado: dict = {"deps": [], "ordenes": []}

    def run(orden, **_kw):
        estado["ordenes"].append(orden)
        if estado["deps"] is not None:
            salida = Path(orden[orden.index("--output") + 1])
            salida.write_text(json.dumps({"dependencies": estado["deps"]}), "utf-8")
        return SimpleNamespace(returncode=1, stdout="", stderr="sin conexión")

    monkeypatch.setattr(
        modulo,
        "subprocess",
        SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired),
    )
    lockfile = tmp_path / "requirements.lock"
    lockfile.write_text("# vacío\n", "utf-8")
    registros = tmp_path / "registros"

    def ejecutar(deps, *opciones):
        estado["deps"] = deps
        codigo = modulo.main([str(lockfile), "--registros", str(registros), *opciones])
        return codigo, capsys.readouterr().out

    ejecutar.registros = registros
    ejecutar.estado = estado
    return ejecutar


@pytest.mark.parametrize(("opciones", "esperado"), [((), 0), (("--estricto",), 1)])
def test_una_dependencia_omitida_cuenta_como_sin_auditar(auditoria, opciones, esperado):
    codigo, salida = auditoria([LIMPIA, OMITIDA], *opciones)
    assert codigo == esperado
    assert "paquete-raro no auditada: no está en PyPI" in salida
    assert "1 dependencia(s) sin auditar" in salida
    (informe,) = auditoria.registros.glob("*.txt")
    assert "paquete-raro" in informe.read_text("utf-8")


def test_en_estricto_todo_auditado_y_limpio_sale_con_cero(auditoria):
    codigo, salida = auditoria([LIMPIA], "--estricto")
    assert codigo == 0
    assert "0 dependencia(s) sin auditar" in salida


@pytest.mark.parametrize(("arreglos", "esperado"), [((), 0), (("2.0",), 1)])
def test_en_estricto_solo_bloquea_la_vulnerabilidad_con_parche(auditoria, arreglos, esperado):
    assert auditoria([vulnerable(*arreglos)], "--estricto")[0] == esperado


@pytest.mark.parametrize(("opciones", "esperado"), [((), 0), (("--estricto",), 1)])
def test_sin_informe_de_pip_audit_se_avisa(auditoria, opciones, esperado):
    codigo, salida = auditoria(None, *opciones)
    assert codigo == esperado
    assert "no se pudo auditar" in salida


def test_dos_ejecuciones_seguidas_generan_informes_con_nombres_distintos(auditoria):
    auditoria([LIMPIA])
    primeros = {p.name: p.read_bytes() for p in auditoria.registros.iterdir()}
    assert sorted(Path(n).suffix for n in primeros) == [".json", ".txt"]
    auditoria([OMITIDA])
    todos = {p.name for p in auditoria.registros.iterdir()}
    assert len(todos) == 4
    # Los de la primera ejecución siguen intactos.
    assert all((auditoria.registros / n).read_bytes() == b for n, b in primeros.items())
