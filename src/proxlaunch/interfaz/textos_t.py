"""Textos de la versión 0.9.1 («discos thin») en español llano.

Etiquetas de ocupación de cada disco, avisos V-T01 y V-T02, bloque «Discos que reservan todo su
tamaño» del informe, notas y tooltip del selector de almacenamiento.

Todos los textos pasan por ``QCoreApplication.translate`` con el literal a la vista (nunca un
alias): así ``lupdate`` los extrae al catálogo ``.ts``. Este módulo NO importa ``textos``. El id
del storage, el pool, el portal y los nombres de volumen vienen del servidor: aquí se devuelven
como texto plano y quien los pinte en HTML los escapa. Las órdenes ya llegan validadas por listas
blancas desde el núcleo (RF-T6.2); lo que no pasó esa validación no se interpola nunca.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from PySide6.QtCore import QCoreApplication

from proxlaunch.nucleo.modelos.inventario import TIPOS_ZFS, Storage
from proxlaunch.nucleo.ocupacion.modelos import (
    MOTIVO_ENLAZADO,
    MOTIVO_LUN_EXISTENTE,
    MOTIVO_PLANTILLA_ILEGIBLE,
    MOTIVO_PREALLOCATION,
    MOTIVO_SIN_SPARSE,
    MOTIVO_SPARSE_ILEGIBLE,
    MOTIVO_ZFS_REMOTO,
    DiscoOcupacion,
    Ocupacion,
    OcupacionStorage,
)
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM, id_storage_valido
from proxlaunch.nucleo.validacion import Problema

CODIGO_SPARSE_FALSO = "V-T01"
CODIGO_SPARSE_ILEGIBLE = "V-T02"
CODIGOS_SPARSE = frozenset({CODIGO_SPARSE_FALSO, CODIGO_SPARSE_ILEGIBLE})


def _gib_txt(valor: float) -> str:
    """«32» o «32,5»: sin decimales si es entero."""
    if abs(valor - round(valor)) < 0.05:
        return f"{valor:.0f}"
    return f"{valor:.1f}"


def _gib_con_unidad(valor: float) -> str:
    """«32 GiB», «32,5 GiB» o «menos de 1 GiB» (un EFI o un TPM nunca son «0 GiB»)."""
    if 0 <= valor < 0.95:
        return QCoreApplication.translate("TextosT", "menos de 1 GiB")
    return QCoreApplication.translate("TextosT", "{gib} GiB").format(gib=_gib_txt(valor))


# --- Etiquetas de ocupación por disco (RF-T3) ----------------------------------------------


def _texto_enlazado(d: DiscoOcupacion) -> str:
    """Un clon enlazado comparte el disco base de la plantilla y no reserva espacio (en ZFS se
    comprobó en laboratorio, REG-T-2), tenga o no el almacenamiento sparse."""
    del d
    return QCoreApplication.translate("TextosT", "comparte el disco base; no reserva espacio")


def texto_ocupacion(d: DiscoOcupacion) -> str:
    """Etiqueta de ocupación de un disco: nunca afirma «thin» si no se sabe (RF-T3.3)."""
    if d.enlazado or d.motivo == MOTIVO_ENLAZADO:
        return _texto_enlazado(d)
    o, motivo = d.ocupacion, d.motivo
    if o == Ocupacion.THIN:
        texto = QCoreApplication.translate("TextosT", "thin: ocupa solo lo que se escribe")
        if motivo == MOTIVO_ZFS_REMOTO:
            texto += QCoreApplication.translate(
                "TextosT", " (ZFS sobre iSCSI, sin probar: la reserva se decide en el servidor)"
            )
        return texto
    if o == Ocupacion.RESERVA_TOTAL:
        if d.tamano_gib:
            texto = QCoreApplication.translate("TextosT", "reserva todo su tamaño ({gib})").format(
                gib=_gib_con_unidad(d.tamano_gib)
            )
        else:
            texto = QCoreApplication.translate("TextosT", "reserva todo su tamaño")
        if motivo == MOTIVO_SIN_SPARSE:
            texto += QCoreApplication.translate(
                "TextosT", ": el almacenamiento no tiene activada la opción sparse"
            )
        elif motivo == MOTIVO_PREALLOCATION:
            texto += QCoreApplication.translate(
                "TextosT", ": el almacenamiento preasigna los archivos completos"
            )
        return texto
    if o == Ocupacion.DEPENDE:
        texto = QCoreApplication.translate(
            "TextosT", "normalmente thin (archivo disperso); depende del sistema de archivos"
        )
        if motivo == MOTIVO_PREALLOCATION:
            texto += QCoreApplication.translate(
                "TextosT", " (no se pudo comprobar si el almacenamiento preasigna el espacio)"
            )
        return texto
    if o == Ocupacion.NO_APLICA or motivo == MOTIVO_LUN_EXISTENTE:
        return QCoreApplication.translate(
            "TextosT", "usa un disco ya creado en el servidor de almacenamiento"
        )
    if motivo == MOTIVO_SPARSE_ILEGIBLE:
        return QCoreApplication.translate(
            "TextosT", "no se pudo comprobar sparse: puede que reserve todo su tamaño"
        )
    if motivo == MOTIVO_PLANTILLA_ILEGIBLE:
        return QCoreApplication.translate(
            "TextosT", "no se conoce la ocupación de los discos de la plantilla"
        )
    return QCoreApplication.translate(
        "TextosT", "no se puede saber con este tipo de almacenamiento"
    )


def texto_clave_disco(clave: str) -> str:
    """Nombre llano de un disco a partir de su clave (``scsi0``, ``efidisk0``, ``clon[scsi0]``…)."""
    if clave == "efidisk0":
        return QCoreApplication.translate("TextosT", "UEFI (efidisk0)")
    if clave == "tpmstate0":
        return QCoreApplication.translate("TextosT", "TPM (tpmstate0)")
    if clave == "cloudinit":
        return QCoreApplication.translate("TextosT", "unidad de cloud-init")
    if clave == "clon":
        return QCoreApplication.translate("TextosT", "discos de la plantilla")
    if clave.startswith("importado[") and clave.endswith("]"):
        try:
            n = int(clave[len("importado[") : -1]) + 1
        except ValueError:
            return clave
        return QCoreApplication.translate("TextosT", "disco importado {n}").format(n=n)
    if clave.startswith("clon[") and clave.endswith("]"):
        return QCoreApplication.translate("TextosT", "copia de {clave}").format(
            clave=clave[len("clon[") : -1]
        )
    return clave


def texto_linea_disco(d: DiscoOcupacion) -> str:
    """«scsi0 en «local-zfs»: reserva todo su tamaño (32 GiB)» (texto plano)."""
    nombre = texto_clave_disco(d.clave)
    etiqueta = texto_ocupacion(d)
    if not d.storage:
        return f"{nombre}: {etiqueta}"
    return QCoreApplication.translate("TextosT", "{disco} en «{storage}»: {etiqueta}").format(
        disco=nombre, storage=d.storage, etiqueta=etiqueta
    )


def lineas_ocupacion(discos: Iterable[DiscoOcupacion]) -> list[str]:
    """Una línea por disco que crea la aplicación, en el orden de la configuración."""
    return [texto_linea_disco(d) for d in discos]


def titulo_ocupacion_discos() -> str:
    return QCoreApplication.translate("TextosT", "Ocupación de los discos")


def titulo_ocupacion_storages() -> str:
    return QCoreApplication.translate("TextosT", "Ocupación por almacenamiento")


def _n_discos(n: int) -> str:
    if n == 1:
        return QCoreApplication.translate("TextosT", "1 disco")
    return QCoreApplication.translate("TextosT", "{n} discos").format(n=n)


def texto_ocupacion_storage(o: OcupacionStorage) -> str:
    """««local-zfs»: 6 discos que reservan todo su tamaño (192 GiB)» (RF-T3.5)."""
    n = _n_discos(o.discos)
    gib = _gib_con_unidad(o.gib)
    if o.ocupacion == Ocupacion.THIN:
        detalle = QCoreApplication.translate("TextosT", "{n} thin ({gib})")
    elif o.ocupacion == Ocupacion.RESERVA_TOTAL:
        detalle = QCoreApplication.translate("TextosT", "{n} que reservan todo su tamaño ({gib})")
    elif o.ocupacion == Ocupacion.DEPENDE:
        detalle = QCoreApplication.translate(
            "TextosT", "{n} de archivo disperso, normalmente thin ({gib})"
        )
    elif o.ocupacion == Ocupacion.NO_APLICA:
        detalle = QCoreApplication.translate("TextosT", "{n} ya creados en el servidor")
    else:
        detalle = QCoreApplication.translate(
            "TextosT", "{n} cuya ocupación no se puede saber ({gib})"
        )
    return QCoreApplication.translate("TextosT", "«{storage}»: {detalle}").format(
        storage=o.storage, detalle=detalle.format(n=n, gib=gib)
    )


def lineas_resumen_storages(items: Sequence[OcupacionStorage]) -> list[str]:
    """Una línea por almacenamiento donde nace algún disco del lote."""
    return [texto_ocupacion_storage(o) for o in items]


# --- Avisos V-T01 y V-T02 (RF-T2.5, RF-T2.6) -----------------------------------------------


def _discos_y_gib(prm: Mapping[str, str]) -> str:
    try:
        n = int(prm.get("discos", "0"))
    except ValueError:
        n = 0
    gib = prm.get("gib", "")
    if n <= 0:
        return "—"
    try:
        total = float(gib) if gib else None
    except ValueError:
        total = None
    if total is not None and total < 0.95:
        # Solo EFI o TPM: «0 GiB» sería engañoso.
        if n == 1:
            return QCoreApplication.translate("TextosT", "1 disco pequeño (menos de 1 GiB)")
        return QCoreApplication.translate(
            "TextosT", "{n} discos pequeños (menos de 1 GiB en total)"
        ).format(n=n)
    if gib:
        return QCoreApplication.translate("TextosT", "{n}, {gib} GiB en total").format(
            n=_n_discos(n), gib=gib
        )
    return _n_discos(n)


def _texto_v_t01(prm: Mapping[str, str]) -> str:
    storage = prm.get("storage", "")
    orden = prm.get("orden", "")
    texto = QCoreApplication.translate(
        "TextosT",
        "El almacenamiento «{storage}» no tiene activada la opción sparse: los discos que se "
        "crearán en él, {discos}, reservarán todo su tamaño en ZFS (refreservation).",
    ).format(storage=storage, discos=_discos_y_gib(prm))
    return texto + " " + _consejo_sparse(orden, condicional=False)


def _texto_v_t02(prm: Mapping[str, str]) -> str:
    storage = prm.get("storage", "")
    orden = prm.get("orden", "")
    texto = QCoreApplication.translate(
        "TextosT",
        "No se ha podido leer si «{storage}» tiene sparse; si no lo tiene, los discos que se "
        "crearán en él, {discos}, reservarán todo su tamaño en ZFS (refreservation).",
    ).format(storage=storage, discos=_discos_y_gib(prm))
    return texto + " " + _consejo_sparse(orden, condicional=True)


def _consejo_sparse(orden: str, *, condicional: bool) -> str:
    """Qué hacer con el almacenamiento y qué pasa con los discos de ahora (RF-T2.5)."""
    if orden and condicional:
        accion = QCoreApplication.translate(
            "TextosT",
            "Si no lo tiene activado, un administrador puede ejecutar «{orden}» en el nodo "
            "Proxmox para que los discos nuevos sean thin.",
        ).format(orden=orden)
    elif orden:
        accion = QCoreApplication.translate(
            "TextosT",
            "Para que los discos nuevos sean thin, un administrador puede ejecutar «{orden}» "
            "en el nodo Proxmox.",
        ).format(orden=orden)
    else:
        accion = QCoreApplication.translate(
            "TextosT",
            "Pide a un administrador que active sparse en ese almacenamiento para que los "
            "discos nuevos sean thin.",
        )
    resto = QCoreApplication.translate(
        "TextosT",
        "Solo afecta a discos nuevos: los que se creen ahora seguirán con reserva (al terminar "
        "te daremos las órdenes). Más información en la guía, sección «Discos thin y gruesos».",
    )
    return f"{accion} {resto}"


def texto_problema_t(p: Problema) -> str | None:
    """Mensaje de V-T01 y V-T02; ``None`` si el código no es de la versión 0.9.1."""
    cod = p.codigo.split(".")[0]
    if cod == CODIGO_SPARSE_FALSO:
        return _texto_v_t01(p.params)
    if cod == CODIGO_SPARSE_ILEGIBLE:
        return _texto_v_t02(p.params)
    return None


# Lo que confirma la casilla: ``(código, storage, discos, GiB)`` de cada V-T01/V-T02.
ClaveSparse = tuple[tuple[str, str, str, str], ...]


def clave_sparse(problemas: Iterable[Problema]) -> ClaveSparse:
    """Identifica lo que el usuario confirma con la casilla de V-T01/V-T02: storage, nº de discos
    y GiB. Si cambia cualquiera, la confirmación anterior ya no vale."""
    return tuple(
        sorted(
            (
                p.codigo.split(".")[0],
                p.params.get("storage", ""),
                p.params.get("discos", ""),
                p.params.get("gib", ""),
            )
            for p in problemas
            if p.codigo.split(".")[0] in CODIGOS_SPARSE
        )
    )


def texto_casilla_sparse(seguros: Sequence[str], dudosos: Sequence[str]) -> str:
    """Casilla propia que confirma V-T01 (``seguros``) y V-T02 (``dudosos``): ids de storage."""
    a = ", ".join(f"«{s}»" for s in seguros)
    b = ", ".join(f"«{s}»" for s in dudosos)
    if seguros and dudosos:
        return QCoreApplication.translate(
            "TextosT",
            "Entiendo que los discos de {a} reservarán todo su espacio y que los de {b} puede "
            "que lo reserven",
        ).format(a=a, b=b)
    if dudosos:
        return QCoreApplication.translate(
            "TextosT", "Entiendo que los discos de {b} puede que reserven todo su espacio"
        ).format(b=b)
    return QCoreApplication.translate(
        "TextosT", "Entiendo que los discos de {a} reservarán todo su espacio"
    ).format(a=a)


def texto_casilla_sparse_accesible() -> str:
    return QCoreApplication.translate(
        "TextosT", "Confirmo que los discos de ZFS sin sparse reservarán todo su espacio"
    )


def texto_motivo_casilla_sparse() -> str:
    """Por qué «Crear» está desactivado hasta marcar la casilla de V-T01/V-T02."""
    return QCoreApplication.translate(
        "TextosT",
        "Marca la casilla para confirmar que entiendes que los discos reservarán su espacio.",
    )


def ids_sparse(pares: Iterable[tuple[str, Mapping[str, str]]]) -> tuple[list[str], list[str]]:
    """De ``(código, params)`` saca los ids de storage de V-T01 y de V-T02, sin repetir."""
    seguros: list[str] = []
    dudosos: list[str] = []
    for codigo, prm in pares:
        storage = prm.get("storage", "")
        if not storage:
            continue
        if codigo == CODIGO_SPARSE_FALSO and storage not in seguros:
            seguros.append(storage)
        elif codigo == CODIGO_SPARSE_ILEGIBLE and storage not in dudosos:
            dudosos.append(storage)
    return seguros, dudosos


def ordenes_de_avisos_sparse(pares: Iterable[tuple[str, Mapping[str, str]]]) -> list[str]:
    """Órdenes ``pvesm set … --sparse 1`` de los V-T01/V-T02 (solo las que el núcleo dio por
    seguras, es decir, no vacías), sin repetir."""
    ordenes: list[str] = []
    for codigo, prm in pares:
        orden = prm.get("orden", "")
        if codigo in CODIGOS_SPARSE and orden and orden not in ordenes:
            ordenes.append(orden)
    return ordenes


def texto_boton_copiar_orden_sparse(n: int) -> str:
    """Botón de copiar la orden (o las órdenes) para activar sparse."""
    if n == 1:
        return QCoreApplication.translate("TextosT", "Copiar la orden para activar sparse")
    return QCoreApplication.translate("TextosT", "Copiar las órdenes para activar sparse")


def texto_estado_copiado() -> str:
    return QCoreApplication.translate("TextosT", "Copiado.")


# --- Selector de almacenamiento (RF-T2.8) -----------------------------------------------------


def texto_tooltip_storage(st: Storage) -> str:
    """Aviso para un ZFS sin sparse (o ilegible); vacío en cualquier otro almacenamiento."""
    if st.tipo not in TIPOS_ZFS:
        return ""
    if st.sparse is False:
        return QCoreApplication.translate(
            "TextosT", "Sin sparse: reserva todo el tamaño de cada disco"
        )
    if st.sparse is None:
        return QCoreApplication.translate(
            "TextosT",
            "No se pudo comprobar sparse: puede que reserve todo el tamaño de cada disco",
        )
    return ""


def texto_ayuda_almacenamiento() -> str:
    """Remisión de la ayuda del campo «almacenamiento» a la guía."""
    return QCoreApplication.translate(
        "TextosT", "En ZFS mira la guía, sección «Discos thin y gruesos»."
    )


# --- Bloque del informe «Discos que reservan todo su tamaño» (RF-T4) -------------------------


@dataclass(frozen=True)
class LineaReserva:
    """Una línea del bloque; si ``copiar`` no es ``None`` lleva un botón Copiar con ese texto."""

    texto: str
    copiar: str | None = None


def titulo_reservas() -> str:
    return QCoreApplication.translate("TextosT", "Discos que reservan todo su tamaño")


def texto_explicacion_reservas() -> str:
    return QCoreApplication.translate(
        "TextosT",
        "ZFS reserva por defecto el tamaño completo de cada disco (refreservation). Con "
        "refreservation=none el disco ocupa solo lo que se escribe, pero si el almacenamiento "
        "se llena las máquinas pueden quedarse sin espacio para escribir.",
    )


def texto_nota_no_ejecuta(reservas: Sequence[ReservaVM] = ()) -> str:
    """Dónde se ejecutan las órdenes: en el nodo Proxmox, salvo los zvols de ZFS sobre iSCSI,
    que viven en el servidor de almacenamiento (la nota no contradice la de cada máquina)."""
    remotos = [r for r in reservas if r.remoto is not None]
    if not remotos:
        return QCoreApplication.translate(
            "TextosT",
            "Ejecuta estas órdenes como administrador en el nodo Proxmox. ProxLaunch no ejecuta "
            "estas órdenes.",
        )
    if len(remotos) < len(reservas):
        return QCoreApplication.translate(
            "TextosT",
            "Ejecuta cada orden como administrador donde indica su máquina: en el nodo Proxmox o "
            "en el servidor de almacenamiento. ProxLaunch no ejecuta estas órdenes.",
        )
    portales = list(dict.fromkeys(r.remoto for r in remotos if r.remoto))
    if len(portales) == 1:
        donde = QCoreApplication.translate(
            "TextosT", "en el servidor de almacenamiento {portal}"
        ).format(portal=portales[0])
    else:
        donde = QCoreApplication.translate("TextosT", "en el servidor de almacenamiento")
    return QCoreApplication.translate(
        "TextosT",
        "Ejecuta las órdenes «zfs set» como administrador {donde}; las de «pvesm set», en un "
        "nodo Proxmox. ProxLaunch no ejecuta estas órdenes.",
    ).format(donde=donde)


def texto_nota_futuras() -> str:
    return QCoreApplication.translate(
        "TextosT",
        "Para que los discos que crees más adelante sean thin, activa sparse en el "
        "almacenamiento (solo afecta a discos nuevos):",
    )


def texto_aviso_reservas_lote(n: int) -> str:
    """Aviso breve del progreso del lote: remite al informe, donde están las órdenes."""
    if n == 1:
        return QCoreApplication.translate(
            "TextosT",
            "1 máquina tiene discos que reservan todo su tamaño en ZFS. Abre el informe para ver "
            "las órdenes que los hacen thin.",
        )
    return QCoreApplication.translate(
        "TextosT",
        "{n} máquinas tienen discos que reservan todo su tamaño en ZFS. Abre el informe para ver "
        "las órdenes que los hacen thin.",
    ).format(n=n)


def texto_cabecera_reserva(r: ReservaVM) -> str:
    """«srv-01 (VMID 101) en «local-zfs»»."""
    if r.storage:
        return QCoreApplication.translate(
            "TextosT", "{nombre} (VMID {vmid}) en «{storage}»"
        ).format(nombre=r.nombre, vmid=r.vmid, storage=r.storage)
    return QCoreApplication.translate("TextosT", "{nombre} (VMID {vmid})").format(
        nombre=r.nombre, vmid=r.vmid
    )


def lineas_reserva(r: ReservaVM) -> list[LineaReserva]:
    """Contenido de una máquina: órdenes, volúmenes sin pool, enlazados, notas y errores."""
    lineas: list[LineaReserva] = []
    if r.error_config:
        lineas.append(
            LineaReserva(
                QCoreApplication.translate(
                    "TextosT",
                    "No se pudo leer la configuración de la máquina {vmid}; ejecuta «zfs list "
                    "-t volume» y repite la orden para sus discos.",
                ).format(vmid=r.vmid)
            )
        )
    if r.remoto is not None:
        if r.remoto:
            nota = QCoreApplication.translate(
                "TextosT",
                "El volumen está en el servidor de almacenamiento ({portal}); ejecuta la orden "
                "allí, no en el nodo Proxmox.",
            ).format(portal=r.remoto)
        else:
            nota = QCoreApplication.translate(
                "TextosT",
                "El volumen está en el servidor de almacenamiento; ejecuta la orden allí, no en "
                "el nodo Proxmox.",
            )
        lineas.append(LineaReserva(nota))
    lineas.extend(LineaReserva(o, copiar=o) for o in r.ordenes)
    if r.volumenes_sin_pool:
        lineas.append(
            LineaReserva(
                QCoreApplication.translate(
                    "TextosT",
                    "No se pudo leer el pool de «{storage}». Averígualo con «pvesm status» o "
                    "mirando «/etc/pve/storage.cfg» (campo pool) y ejecuta «zfs set "
                    "refreservation=none POOL/VOLUMEN», cambiando POOL por ese valor y VOLUMEN "
                    "por cada uno de estos volúmenes:",
                ).format(storage=r.storage)
            )
        )
        lista = "\n".join(r.volumenes_sin_pool)
        lineas.append(LineaReserva(", ".join(r.volumenes_sin_pool), copiar=lista))
    if r.volumenes_invalidos:
        lineas.append(
            LineaReserva(
                QCoreApplication.translate(
                    "TextosT",
                    "En «{storage}» hay {n} disco(s) de esta máquina con un nombre de volumen que "
                    "no se reconoce, así que no se compone ninguna orden para ellos. Míralos con "
                    "«zfs list -t volume -o name,volsize,refreservation» y, si alguno reserva "
                    "espacio, ejecuta «zfs set refreservation=none POOL/VOLUMEN» con su nombre "
                    "real.",
                ).format(storage=r.storage, n=r.volumenes_invalidos)
            )
        )
    if r.enlazados:
        lineas.append(
            LineaReserva(
                QCoreApplication.translate(
                    "TextosT",
                    "Estos volúmenes son de una copia enlazada: comprueba con «zfs list -t "
                    "volume -o name,volsize,refreservation» si tienen reserva: {lista}",
                ).format(lista=", ".join(r.enlazados))
            )
        )
    return lineas


def ordenes_sparse_de(reservas: Iterable[ReservaVM]) -> list[str]:
    """``pvesm set <id> --sparse 1`` por storage afectado (solo con id válido y sin repetir)."""
    ids: list[str] = []
    for r in reservas:
        if r.storage and id_storage_valido(r.storage) and r.storage not in ids:
            ids.append(r.storage)
    return [f"pvesm set {i} --sparse 1" for i in ids]


def ordenes_de_reservas(reservas: Iterable[ReservaVM]) -> list[str]:
    """Todas las órdenes copiables (las de cada disco y las de sparse), una por línea."""
    lote = list(reservas)
    ordenes = [o for r in lote for o in r.ordenes]
    return [*ordenes, *ordenes_sparse_de(lote)]


def texto_bloque_reservas(reservas: Sequence[ReservaVM]) -> list[str]:
    """El bloque completo en texto plano para el archivo del informe (vacío sin reservas)."""
    if not reservas:
        return []
    titulo = titulo_reservas()
    lineas = ["", titulo, "-" * len(titulo), texto_explicacion_reservas(), ""]
    for r in reservas:
        lineas.append(f"• {texto_cabecera_reserva(r)}:")
        lineas.extend(f"    {x.texto}" for x in lineas_reserva(r))
    sparse = ordenes_sparse_de(reservas)
    if sparse:
        lineas += ["", texto_nota_futuras()]
        lineas.extend(f"    {o}" for o in sparse)
    lineas += ["", texto_nota_no_ejecuta(reservas)]
    return lineas
