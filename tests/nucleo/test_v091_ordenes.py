"""Órdenes para el administrador (0.9.1): RF-T4.2 a RF-T4.6, RF-T6.2, RF-T6.3, CL-T7, CL-T13.

Derivadas de docs/requisitos/version-0.9.1.md. El texto del servidor (pool, id, volumen) es no
confiable: las listas blancas de RF-T6.2 se prueban con ids reales variados y con inyecciones.
"""

from __future__ import annotations

import pytest

from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.ocupacion.lectura import leer_reservas
from proxlaunch.nucleo.ocupacion.ordenes import (
    ReservaVM,
    clave_de_disco_valida,
    es_volumen_enlazado,
    id_storage_valido,
    orden_refreservation,
    orden_sparse,
    pool_valido,
    reservas_de_vm,
    storage_de,
    volumen_de,
)

from .apoyo_v091 import cfg, cfg_clon, inv_con, st

POOL = "rpool/data"

# --- Listas blancas (RF-T6.2) -------------------------------------------------------------------


@pytest.mark.parametrize(
    "id_",
    ["local-zfs", "datos-zfs", "Local_ZFS", "zfs.fast", "a", "z9", "lab-zfs-sparse", "A.b_c-d"],
)
def test_ca_t2_5_5_ids_reales_de_storage_validos(id_):
    assert id_storage_valido(id_)


@pytest.mark.parametrize(
    "id_",
    [
        "", "1abc", "-a", "_a", ".a", "a b", "a;b", "a$(x)", "a`b`", "a|b", "a&b", "a<b", "a>b",
        "a\nb", "a/b", "a:b", "ñandú", "a'b", 'a"b', "x" * 300, None, 5, ["a"],
    ],
)  # fmt: skip
def test_ca_t6_2_2_ids_de_storage_con_caracteres_no_validos_se_rechazan(id_):
    assert not id_storage_valido(id_)


@pytest.mark.parametrize(
    "pool",
    [
        "rpool",
        "rpool/data",
        "tank/vmdata",
        "a.b:c-d_e/x",
        "labzfs/grueso",
        "labzfs/sparse",
        "p1/a/b/c",
    ],
)
def test_ca_t4_3_1_pools_validos(pool):
    assert pool_valido(pool)


@pytest.mark.parametrize(
    "pool",
    [
        "rpool/data; rm -rf /", "a b", "$(x)", "../x", "a/../b", "..", "a\nb", "`id`", "x|y",
        "a&b", "<b>", "'x'", '"x"', "a\tb", "/abs", "a//b", "a/", "-x", "", " a", "ü/x",
        "x" * 300, None, 5, ["a"],
    ],
)  # fmt: skip
def test_ca_t6_2_1_pools_peligrosos_o_mal_formados_se_rechazan(pool):
    assert not pool_valido(pool)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("vm-100-disk-0", "vm-100-disk-0"),
        ("vm-9999999-disk-12", "vm-9999999-disk-12"),
        ("vm-103-cloudinit", "vm-103-cloudinit"),
        ("local-zfs:vm-103-disk-0", "vm-103-disk-0"),
        ("local-zfs:vm-103-disk-0,size=32G", "vm-103-disk-0"),
        ("local-zfs:vm-103-disk-1,efitype=4m,size=1M", "vm-103-disk-1"),
        ("local-zfs:vm-103-cloudinit,media=cdrom", "vm-103-cloudinit"),
        ("local-zfs:base-9000-disk-0/vm-103-disk-0,size=8G", "vm-103-disk-0"),
        ("base-9000-disk-0/vm-103-disk-0", "vm-103-disk-0"),
    ],
)
def test_ca_t4_2_1_volumen_de_acepta_las_formas_reales_de_la_config(valor, esperado):
    assert volumen_de(valor) == esperado


@pytest.mark.parametrize(
    "valor",
    [
        "z:vm-1-disk-0;ls", "z:vm-1-disk-0$(x)", "z:vm-a-disk-0",
        "z:vm-1-disk-0/../../x", "z:base-1-disk-0/vm-1-disk-0;x", "z:vm-1-disk-0|x",
        "z:vm--disk-0", "z:vm-1-evil-0", "z:`id`", "z:", "", "none", None, 5, ["z:vm-1-disk-0"],
    ],
)  # fmt: skip
def test_ca_t6_2_1_volumenes_con_inyeccion_o_mal_formados_se_rechazan(valor):
    assert volumen_de(valor) is None


def test_ca_t6_2_1_un_prefijo_con_barras_nunca_se_cuela_en_el_volumen_devuelto():
    """Solo se usa la parte tras ``/`` ya validada: el resultado no contiene ``..`` ni ``/``."""
    v = volumen_de("z:../vm-1-disk-0")
    assert v is None or (".." not in v and "/" not in v)


def test_es_volumen_enlazado_distingue_la_forma_base_barra_clon():
    assert es_volumen_enlazado("z:base-9000-disk-0/vm-103-disk-0,size=8G")
    assert not es_volumen_enlazado("z:vm-103-disk-0,size=8G")
    assert not es_volumen_enlazado(None)


def test_storage_de_extrae_el_id_solo_si_es_valido():
    assert storage_de("local-zfs:vm-1-disk-0,size=1G") == "local-zfs"
    assert storage_de("a;b:vm-1-disk-0") is None
    assert storage_de("sin-dos-puntos") is None
    assert storage_de(None) is None


@pytest.mark.parametrize(
    ("clave", "esperado"),
    [
        ("scsi0", True), ("virtio3", True), ("sata1", True), ("ide2", True), ("scsi30", True),
        ("efidisk0", True), ("tpmstate0", True),
        ("unused0", False), ("unused1", False), ("scsihw", False), ("net0", False),
        ("efidisk1", False), ("boot", False), ("", False), (None, False),
    ],
)  # fmt: skip
def test_ca_t4_2_4_solo_las_claves_de_disco_que_crea_la_app(clave, esperado):
    assert clave_de_disco_valida(clave) is esperado


@pytest.mark.parametrize("id_", ["datos-zfs", "Local_ZFS", "zfs.fast", "local-zfs"])
def test_ca_t2_5_5_orden_sparse_usa_exactamente_el_id_real(id_):
    assert orden_sparse(st(id_)) == f"pvesm set {id_} --sparse 1"


@pytest.mark.parametrize("id_", ["a b", "x;ls", "$(id)", "1x", ""])
def test_ca_t6_2_2_orden_sparse_no_se_compone_con_un_id_invalido(id_):
    assert orden_sparse(st(id_)) is None


def test_ca_t4_3_1_orden_refreservation_con_pool_con_barra_se_conserva_completo():
    assert (
        orden_refreservation("tank/vmdata", "vm-110-disk-0")
        == "zfs set refreservation=none tank/vmdata/vm-110-disk-0"
    )


@pytest.mark.parametrize(
    ("pool", "volumen"),
    [
        (None, "vm-1-disk-0"),
        ("rpool", None),
        ("rpool/data; rm -rf /", "vm-1-disk-0"),
        ("a b", "vm-1-disk-0"),
        ("$(x)", "vm-1-disk-0"),
        ("../x", "vm-1-disk-0"),
        ("rpool", "vm-1-disk-0;ls"),
        ("rpool", "vm-1-disk-0 && reboot"),
        ("rpool", "base-1-disk-0/vm-1-disk-0"),
        ("rpool", ""),
    ],
)
def test_ca_t6_2_1_no_se_genera_ninguna_orden_con_valores_invalidos(pool, volumen):
    assert orden_refreservation(pool, volumen) is None


# --- reservas_de_vm: de la config real a las órdenes ----------------------------------------------

CONFIG_BASE = {
    "name": "srv-103",
    "scsi0": "local-zfs:vm-103-disk-0,size=32G",
    "efidisk0": "local-zfs:vm-103-disk-1,efitype=4m,size=1M",
    "ide2": "local-zfs:vm-103-cloudinit,media=cdrom",
    "net0": "virtio=AA:BB:CC:DD:EE:FF,bridge=vmbr0",
}


def inv_zfs(**kw):
    return inv_con(st("local-zfs", sparse=False, pool=POOL, **kw), st("local-lvm", "lvmthin"))


def todas(res: tuple[ReservaVM, ...]) -> list[str]:
    return [o for r in res for o in r.ordenes]


def test_ca_t4_2_1_disco_efi_y_cloudinit_dan_tres_volumenes():
    (r,) = reservas_de_vm(103, "srv-103", "pve1", CONFIG_BASE, inv_zfs())
    assert r.storage == "local-zfs" and r.vmid == 103 and r.nodo == "pve1"
    assert r.ordenes == (
        "zfs set refreservation=none rpool/data/vm-103-disk-0",
        "zfs set refreservation=none rpool/data/vm-103-disk-1",
        "zfs set refreservation=none rpool/data/vm-103-cloudinit",
    )
    assert not r.error_config and not r.volumenes_sin_pool and not r.enlazados


def test_ca_t4_1_1_dos_mvs_con_un_disco_y_efi_dan_cuatro_ordenes_con_la_forma_exacta():
    inv = inv_zfs()
    res = []
    for vmid in (110, 111):
        conf = {
            "scsi0": f"local-zfs:vm-{vmid}-disk-0,size=32G",
            "efidisk0": f"local-zfs:vm-{vmid}-disk-1,size=1M",
        }
        res += reservas_de_vm(vmid, f"m{vmid}", "pve1", conf, inv)
    assert todas(tuple(res)) == [
        "zfs set refreservation=none rpool/data/vm-110-disk-0",
        "zfs set refreservation=none rpool/data/vm-110-disk-1",
        "zfs set refreservation=none rpool/data/vm-111-disk-0",
        "zfs set refreservation=none rpool/data/vm-111-disk-1",
    ]


def test_ca_t4_2_2_disco_en_otro_storage_no_aparece():
    conf = {"scsi0": "local-lvm:vm-104-disk-0,size=32G"}
    assert reservas_de_vm(104, "m", "pve1", conf, inv_zfs()) == ()


def test_ca_t4_2_2_mezcla_solo_lista_el_disco_del_storage_afectado():
    conf = {"scsi0": "local-lvm:vm-104-disk-0", "scsi1": "local-zfs:vm-104-disk-1,size=8G"}
    (r,) = reservas_de_vm(104, "m", "pve1", conf, inv_zfs())
    assert r.ordenes == ("zfs set refreservation=none rpool/data/vm-104-disk-1",)


def test_ca_t4_2_4_unused_y_discos_ajenos_nunca_se_listan():
    conf = {
        "scsi0": "local-zfs:vm-103-disk-0,size=32G",
        "unused0": "local-zfs:vm-103-disk-5",
        "unused1": "local-zfs:vm-77-disk-0",
        "ide0": "local:iso/alpine.iso,media=cdrom",
    }
    (r,) = reservas_de_vm(103, "m", "pve1", conf, inv_zfs())
    assert r.ordenes == ("zfs set refreservation=none rpool/data/vm-103-disk-0",)


@pytest.mark.parametrize("clave", ["scsi0", "scsi13", "virtio0", "sata2", "ide0", "tpmstate0"])
def test_ca_t4_2_1_cada_bus_de_disco_y_tpm_se_reconocen(clave):
    conf = {clave: "local-zfs:vm-103-disk-0,size=4M"}
    (r,) = reservas_de_vm(103, "m", "pve1", conf, inv_zfs())
    assert len(r.ordenes) == 1


def test_ca_t4_2_3_config_ilegible_error_sin_nombres_inventados():
    (r,) = reservas_de_vm(103, "m", "pve1", None, inv_zfs(), storages=["local-zfs"])
    assert r.error_config is True
    assert not r.ordenes and not r.volumenes_sin_pool and not r.enlazados
    assert r.storage == "local-zfs"


def test_ca_t4_2_3_config_ilegible_sin_storages_conocidos_una_sola_entrada_vacia():
    (r,) = reservas_de_vm(103, "m", "pve1", None, inv_zfs())
    assert r.error_config is True and r.storage == ""


def test_ca_t4_2_3_config_ilegible_ignora_storages_que_no_son_afectados():
    res = reservas_de_vm(103, "m", "pve1", None, inv_zfs(), storages=["local-lvm", "local-zfs"])
    assert [r.storage for r in res] == ["local-zfs"]


def test_ca_t4_5_1_sin_pool_no_hay_orden_ejecutable_y_si_lista_de_volumenes():
    inv = inv_con(st("local-zfs", sparse=False, pool=None))
    (r,) = reservas_de_vm(103, "m", "pve1", CONFIG_BASE, inv)
    assert r.ordenes == ()
    assert r.volumenes_sin_pool == ("vm-103-disk-0", "vm-103-disk-1", "vm-103-cloudinit")


def test_ca_t4_5_2_un_pool_con_caracteres_no_validos_se_trata_como_faltante():
    inv = inv_con(st("local-zfs", sparse=False, pool="rpool/data; rm -rf /"))
    (r,) = reservas_de_vm(103, "m", "pve1", CONFIG_BASE, inv)
    assert r.ordenes == ()
    assert "rm -rf" not in repr(r)
    assert len(r.volumenes_sin_pool) == 3


@pytest.mark.parametrize("pool", ["a b", "$(x)", "../x", "`id`", "x|y", "a\nb"])
def test_ca_t6_2_1_pool_peligroso_nunca_aparece_en_la_reserva(pool):
    inv = inv_con(st("local-zfs", sparse=False, pool=pool))
    (r,) = reservas_de_vm(103, "m", "pve1", CONFIG_BASE, inv)
    assert pool not in repr(r)
    assert r.ordenes == ()


def test_ca_t6_2_1_volumen_invalido_no_genera_orden_pero_si_explicacion():
    conf = {"scsi0": "local-zfs:vm-1-disk-0;ls,size=32G"}
    res = reservas_de_vm(1, "m", "pve1", conf, inv_zfs())
    assert todas(res) == []
    assert "vm-1-disk-0;ls" not in repr(res)
    assert res != ()  # el usuario debe recibir la explicación genérica
    assert res[0].volumenes_invalidos == 1 and not res[0].volumenes_sin_pool


def test_ca_t6_2_1_volumen_invalido_no_deja_ninguna_orden_con_el_valor_sospechoso():
    conf = {
        "scsi0": "local-zfs:vm-1-disk-0;ls,size=32G",
        "scsi1": "local-zfs:vm-1-disk-1,size=8G",
    }
    res = reservas_de_vm(1, "m", "pve1", conf, inv_zfs())
    assert todas(res) == ["zfs set refreservation=none rpool/data/vm-1-disk-1"]
    assert "ls" not in " ".join(todas(res)).replace("disk", "")


def test_ca_t6_2_2_un_id_de_storage_invalido_en_la_config_se_ignora():
    conf = {"scsi0": "ev;il:vm-1-disk-0,size=1G"}
    assert reservas_de_vm(1, "m", "pve1", conf, inv_zfs()) == ()


def test_ca_t4_4_clon_enlazado_puro_no_genera_bloque_ni_orden():
    """REG-T-2: el clon enlazado en ZFS no reserva espacio (comprobado en laboratorio)."""
    conf = {"scsi0": "local-zfs:base-9000-disk-0/vm-103-disk-0,size=8G"}
    assert reservas_de_vm(103, "m", "pve1", conf, inv_zfs()) == ()


def test_ca_t4_4_clon_enlazado_mezclado_con_un_disco_propio():
    conf = {
        "scsi0": "local-zfs:base-9000-disk-0/vm-103-disk-0,size=8G",
        "efidisk0": "local-zfs:vm-103-disk-1,size=1M",
    }
    (r,) = reservas_de_vm(103, "m", "pve1", conf, inv_zfs())
    assert r.enlazados == ()  # el volumen enlazado no cuenta
    assert r.ordenes == ("zfs set refreservation=none rpool/data/vm-103-disk-1",)


def test_ca_t4_8_con_sparse_true_en_el_momento_de_crear_no_hay_ordenes():
    inv = inv_con(st("local-zfs", sparse=True, pool=POOL))
    assert reservas_de_vm(103, "m", "pve1", CONFIG_BASE, inv) == ()


def test_ca_t4_8_sparse_ilegible_cuenta_como_afectado_y_da_ordenes():
    inv = inv_con(st("local-zfs", sparse=None, pool=POOL))
    (r,) = reservas_de_vm(103, "m", "pve1", CONFIG_BASE, inv)
    assert len(r.ordenes) == 3


def test_ca_t4_6_zfs_sobre_iscsi_indica_el_portal_donde_ejecutar():
    inv = inv_con(st("san", "zfs", sparse=False, pool="tank", portal="10.9.9.9"))
    (r,) = reservas_de_vm(103, "m", "pve1", {"scsi0": "san:vm-103-disk-0,size=8G"}, inv)
    assert r.remoto == "10.9.9.9"


def test_ca_t4_6_zfs_sobre_iscsi_sin_portal_remoto_es_cadena_vacia_y_zfspool_es_none():
    inv = inv_con(st("san", "zfs", sparse=False, pool="tank"), st("loc", sparse=False, pool="t2"))
    (r1,) = reservas_de_vm(1, "m", "pve1", {"scsi0": "san:vm-1-disk-0"}, inv)
    (r2,) = reservas_de_vm(1, "m", "pve1", {"scsi0": "loc:vm-1-disk-0"}, inv)
    assert r1.remoto == "" and r2.remoto is None


def test_dos_storages_afectados_dos_reservas_por_maquina():
    inv = inv_con(st("za", sparse=False, pool="ta"), st("zb", sparse=None, pool="tb"))
    conf = {"scsi0": "za:vm-5-disk-0", "scsi1": "zb:vm-5-disk-1"}
    res = reservas_de_vm(5, "m", "pve1", conf, inv)
    assert [r.storage for r in res] == ["za", "zb"]
    assert todas(res) == [
        "zfs set refreservation=none ta/vm-5-disk-0",
        "zfs set refreservation=none tb/vm-5-disk-1",
    ]


def test_cl_t13_cien_ordenes_no_se_truncan():
    inv = inv_zfs()
    res = []
    for vmid in range(100, 104):
        conf = {f"scsi{i}": f"local-zfs:vm-{vmid}-disk-{i},size=1G" for i in range(30)}
        res += reservas_de_vm(vmid, "m", "pve1", conf, inv)
    assert len(todas(tuple(res))) == 120


def test_la_reserva_es_inmutable():
    (r,) = reservas_de_vm(103, "m", "pve1", CONFIG_BASE, inv_zfs())
    with pytest.raises(AttributeError):
        r.ordenes = ()  # type: ignore[misc]


# --- leer_reservas: solo lectura, solo MVs afectadas, nunca lanza -------------------------------


class ClienteConfig:
    """Doble del cliente: solo ``config_vm_legible`` (RF-T6.3: ninguna otra operación)."""

    def __init__(self, config=None, error: BaseException | None = None):
        self.config = config
        self.error = error
        self.llamadas: list[tuple[str, int]] = []

    def config_vm_legible(self, nodo: str, vmid: int):
        self.llamadas.append((nodo, vmid))
        if self.error is not None:
            raise self.error
        return self.config


def test_ca_t6_4_1_sin_discos_en_zfs_afectado_no_se_lee_ninguna_config():
    cliente = ClienteConfig(CONFIG_BASE)
    inv = inv_zfs()
    assert (
        leer_reservas(
            cliente, cfg(__import__("proxlaunch").nucleo.modelos.vm.Disco("local-lvm", 8)), inv
        )
        == ()
    )
    assert cliente.llamadas == []


def test_ca_t6_4_1_con_sparse_true_no_se_lee_ninguna_config():
    from proxlaunch.nucleo.modelos.vm import Disco

    cliente = ClienteConfig(CONFIG_BASE)
    inv = inv_con(st("zfs1", sparse=True, pool=POOL))
    assert leer_reservas(cliente, cfg(Disco("zfs1", 8)), inv) == ()
    assert cliente.llamadas == []


def test_ca_t4_2_1_leer_reservas_hace_una_sola_lectura_de_la_maquina_creada():
    from proxlaunch.nucleo.modelos.vm import Disco

    cliente = ClienteConfig({"scsi0": "zfs1:vm-100-disk-0,size=8G"})
    inv = inv_con(st("zfs1", sparse=False, pool=POOL))
    res = leer_reservas(cliente, cfg(Disco("zfs1", 8), vmid=100), inv)
    assert cliente.llamadas == [("pve1", 100)]
    assert todas(res) == ["zfs set refreservation=none rpool/data/vm-100-disk-0"]


@pytest.mark.parametrize(
    "error",
    [
        ErrorProxLaunch(CodigoError.PERMISO_INSUFICIENTE, {"privilegio": "VM.Audit", "ruta": "/"}),
        ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, "500"),
        RuntimeError("boom"),
    ],
    ids=["403", "500", "inesperado"],
)
def test_ca_t4_2_3_y_cl_t7_fallo_al_leer_la_config_produce_error_config_sin_lanzar(error):
    from proxlaunch.nucleo.modelos.vm import Disco

    cliente = ClienteConfig(error=error)
    inv = inv_con(st("zfs1", sparse=False, pool=POOL))
    (r,) = leer_reservas(cliente, cfg(Disco("zfs1", 8), vmid=100), inv)
    assert r.error_config is True and not r.ordenes


def test_cl_t7_la_maquina_ya_no_existe_none_es_error_config():
    from proxlaunch.nucleo.modelos.vm import Disco

    cliente = ClienteConfig(config=None)
    inv = inv_con(st("zfs1", sparse=False, pool=POOL))
    (r,) = leer_reservas(cliente, cfg(Disco("zfs1", 8), vmid=100), inv)
    assert r.error_config is True


def test_ca_t4_4_clon_enlazado_en_zfs_sin_sparse_no_lee_la_config_ni_da_reservas():
    from .apoyo_v091 import catalogo_con, disco_pl, plantilla_catalogo

    pl = plantilla_catalogo((disco_pl("scsi0", "zfs1", 8),))
    inv = inv_con(st("zfs1", sparse=False, pool=POOL), catalogo=catalogo_con(pl))
    cliente = ClienteConfig({"scsi0": "zfs1:base-9000-disk-0/vm-100-disk-0,size=8G"})
    from proxlaunch.nucleo.modelos.origen import ModoClon

    assert leer_reservas(cliente, cfg_clon(ModoClon.ENLAZADO, vmid=100), inv) == ()
    assert cliente.llamadas == []  # sin disco propio no hay nada que leer (REG-T-2)
