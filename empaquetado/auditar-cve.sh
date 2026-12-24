#!/usr/bin/env bash
# Auditoría OPCIONAL de vulnerabilidades (CVE) de los lockfiles (RF-E21b). Necesita red.
# Solo lee los lockfiles; no los modifica ni instala sus paquetes. Informe en build/registros/.
# Uso: empaquetado/auditar-cve.sh [--estricto] [lockfile...]
#   Sin lockfiles audita los de Linux: ejecución, construcción y calidad.
#   --estricto  falla si no se puede auditar o hay una vulnerabilidad con versión corregida.
# También se activa desde calidad.sh con PROXLAUNCH_AUDITAR_CVE=1 (o =estricto).
set -euo pipefail

NOMBRE_SCRIPT="auditar-cve"
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/comun/lib.sh"

ESTRICTO=()
LOCKFILES=()
for a in "$@"; do
    case "$a" in
        --estricto) ESTRICTO=(--estricto) ;;
        -*) die "opción desconocida: $a" ;;
        *) LOCKFILES+=("$(realpath -- "$a")") ;;
    esac
done
cd "$RAIZ"
[ -n "${REGISTRO_YA_INICIADO:-}" ] || { iniciar_registro auditar-cve; export REGISTRO_YA_INICIADO=1; }
guardia_laboratorio
if [ "${#LOCKFILES[@]}" -eq 0 ]; then
    LOCKFILES=(empaquetado/requisitos/linux-{ejecucion,construccion,calidad}.txt)
fi

# no_disponible <motivo> : sin modo estricto avisa y termina bien.
no_disponible() {
    [ "${#ESTRICTO[@]}" -eq 0 ] || die "auditoría de CVE: $1"
    msg "AVISO: auditoría de CVE omitida: $1 (¿sin red?)"
    exit 0
}

# Preparar la herramienta puede fallar sin red. Se prueba en una subshell con `set -e` activo
# (un `|| ...` lo desactivaría dentro de las funciones).
set +e
( set -e; preparar_uv ) >/dev/null
rc=$?
set -e
[ "$rc" -eq 0 ] || no_disponible "no se pudo obtener uv"
preparar_uv

VENV="$RAIZ/build/venv-auditoria"
set +e
( set -e; crear_entorno "$VENV" empaquetado/auditoria/linux.txt )
rc=$?
set -e
[ "$rc" -eq 0 ] || no_disponible "no se pudo instalar pip-audit"

"$VENV/bin/python" -I empaquetado/comun/auditar_cve.py "${ESTRICTO[@]}" \
    --registros "$RAIZ/build/registros" "${LOCKFILES[@]}"
