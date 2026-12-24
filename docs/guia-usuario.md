# Manual de usuario de ProxLaunch

ProxLaunch es una aplicación de escritorio para crear máquinas virtuales (MV) en un servidor
**Proxmox VE** (versiones 8.4 a 9.3) sin tener que conocer todos sus detalles. Este manual explica,
pantalla por pantalla, **todas las opciones** que verás, qué hace cada una, qué valores admite y cuál
es su valor por defecto. Está pensado para administradores de sistemas que no son necesariamente
expertos en Proxmox: cada término se explica la primera vez que aparece, y al final hay un
[glosario](#glosario).

Con ProxLaunch puedes:

- crear **una** máquina con un formulario sencillo (modo básico) o detallado (modo avanzado);
- elegir **de dónde sale el sistema operativo**: disco vacío, instalación desde un ISO, un disco ya hecho
  (qcow2, vmdk, raw) o la copia de una plantilla de Proxmox;
- crear **hasta 100 máquinas iguales** de una vez (un **lote**), simular antes de crear y deshacer después;
- **reutilizar configuraciones** (perfiles de máquina) y **guardar y abrir lotes** como archivos;
- **importar una hoja de cálculo (CSV)** en la que cada fila es una máquina distinta;
- **dejar la máquina lista para trabajar**: encenderla al terminar, hacer que arranque con el servidor, añadirle
  notas, etiquetas propias, ponerla en un pool, protegerla contra borrado y ajustar el MTU y el límite de velocidad
  de su red (ver [Opciones de la máquina](#opciones-de-la-máquina));
- **configurar la máquina en su primer arranque** al clonar una plantilla: usuario, clave SSH, contraseña opcional, IP fija
  o DHCP (también **en serie** para un lote), DNS y scripts (ver
  [Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init));
- **conocer la IP de cada máquina** al terminar y copiar o exportar la lista (ver [Esperar la IP](#esperar-la-ip));
- **crear una plantilla a partir de una imagen cloud** (Ubuntu, Debian, Rocky…) sin salir de ProxLaunch (ver
  [Crear una plantilla desde una imagen cloud](#crear-una-plantilla-desde-una-imagen-cloud));
- **conectar las máquinas a redes virtuales (SDN)** que define tu administrador, además de a los bridges de siempre (ver
  [Redes virtuales (SDN)](#redes-virtuales-sdn));
- **cambiar la red de las copias de una plantilla** (otra red, VLAN, tarjeta, MTU, añadir o quitar tarjetas) sin perder la
  dirección MAC (ver [Red del clon](#red-del-clon));
- **activar el firewall de la máquina** con un grupo de seguridad ya preparado y decidir qué pasa con el tráfico que ninguna
  regla menciona (ver [Firewall de la máquina](#firewall-de-la-máquina));
- **encontrar, exportar y deshacer los lotes que ProxLaunch creó en el servidor**, aunque los crearas en otra sesión (ver
  [Lotes en el servidor (inventario)](#lotes-en-el-servidor-inventario));
- **traer una máquina que ya tienes en libvirt/KVM** (virt-manager, `virsh`): ProxLaunch lee su archivo XML, te enseña qué se
  traslada y qué no, y rellena el formulario; los discos los conviertes y subes tú (ver
  [Migrar una máquina desde libvirt](#migrar-una-máquina-desde-libvirt));
- **darle a la máquina una tarjeta PCI o un dispositivo USB del clúster** (una gráfica, una llave de licencias) y **elegir una
  CPU personalizada**, siempre que tu administrador los haya preparado (ver
  [Hardware del clúster y CPU personalizadas](#hardware-del-clúster-y-cpu-personalizadas));
- **crear máquinas en un servidor ARM64**, con la ayuda de ProxLaunch para adaptar el hardware (**experimental**, ver
  [Servidores ARM64 (experimental)](#servidores-arm64-experimental));
- **saber si los discos serán thin o gruesos antes de crear**, sobre todo en almacenamientos ZFS, y recibir al terminar las
  órdenes para corregirlo (ver [Discos thin y gruesos](#discos-thin-y-gruesos)).

Por defecto todas las máquinas se crean **detenidas**: solo se encienden si marcas **Encender al terminar**. ProxLaunch
nunca instala el sistema operativo por ti (con un ISO, la instalación la terminas tú desde la consola de Proxmox).

> **Qué se ha verificado.** ProxLaunch se probó contra un Proxmox VE 9.2 real y, para la versión 0.9.1 (discos thin y
> soporte de la 9.3), contra un Proxmox VE 9.3 real, siempre con un servidor individual. Las novedades de la 0.10.0 (las órdenes para el administrador, también con un token con separación de privilegios, y cancelar una subida) se probaron contra un Proxmox VE 9.3.1 real. Los clústeres de varios nodos (incluido el reparto de un lote entre nodos), Proxmox 8.x
> (incluida la importación de discos en 8.4 o superior) solo se verificaron con respuestas simuladas, y la
> instalación de Windows no se probó con un ISO de Windows real (las pruebas usaron Linux). Las opciones de la máquina de
> la versión 0.6 (encender, notas, etiquetas, pool, protección, MTU y límite, y el Deshacer con apagado y desprotección) se
> verificaron con respuestas simuladas de Proxmox, no contra un servidor real. Lo mismo vale para las funciones de la
> versión 0.7 (cloud-init, esperar la IP y crear una plantilla desde una imagen cloud) y para las de la versión 0.8 (lotes en
> el servidor, redes virtuales, firewall de la máquina y red del clon) y de la versión 0.9 (migrar desde libvirt, hardware
> del clúster y CPU personalizadas). De los discos ZFS thin, **ZFS sobre iSCSI** y **Ceph (rbd)** no se probaron con un
> servidor real. **Los servidores ARM64 son experimentales: ProxLaunch nunca se ha probado en un
> servidor ARM64 real.** Si usas esos casos, revisa siempre el resumen y simula antes de crear.

## Cómo leer este manual

- Los **nombres de botones, menús, campos y mensajes** están en negrita o entre comillas y son los que ves en
  la aplicación.
- Las **capturas** son de la aplicación real con datos inventados: el servidor es `192.0.2.10`, el usuario
  `ana@pve`, el perfil de conexión `Oficina`, el clúster `demo` con los nodos `pve1`, `pve2` y `pve3`
  (en las capturas de un solo servidor, el nodo `pve`). Están en tema claro (salvo una) y no incluyen la barra
  de título del sistema operativo.
- En las **tablas de opciones**, «Modo» indica si el campo se ve en modo **básico** (siempre visible) o solo en
  **avanzado** (ver [Modo avanzado](#modo-avanzado)). «Defecto» es el valor con el que arranca el formulario.
- Los **ejemplos de archivos** (CSV, lotes y perfiles) están en la carpeta [`ejemplos/`](ejemplos/LEEME.md). Todos
  sus datos son ficticios: sustituye los nombres de almacenamientos, redes, nodos, ISO y plantillas por los de
  tu servidor.

## Índice

1. [Instalar y desinstalar ProxLaunch](#instalar-y-desinstalar-proxlaunch)
2. [Antes de empezar](#antes-de-empezar): datos del servidor, [permisos](#permisos-que-hacen-falta) y
   [cómo se prepara un API Token](#cómo-se-prepara-pasos-para-el-administrador)
3. [Primer inicio y conexión](#primer-inicio-y-conexión): ventana de bienvenida, datos de conexión, token,
   «Recordar credenciales», huella del certificado (TOFU) y segundo factor
4. [Crear una máquina en modo básico](#crear-una-máquina-en-modo-básico): recorrido de la ventana y cada
   sección del formulario
5. [Modo avanzado](#modo-avanzado) y [tema](#cambiar-el-tema), con las
   [opciones de la máquina](#opciones-de-la-máquina): encender, arrancar con el servidor, notas, etiquetas, pool,
   protección, MTU y límite de red
6. [Elegir el origen del sistema operativo](#elegir-el-origen-del-sistema-operativo): vacía, ISO, disco
   existente y plantilla
7. [Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init): usuario, claves SSH, contraseña, red
   (DHCP, IP fija e IP en serie), DNS y scripts
8. [Esperar la IP](#esperar-la-ip): conocer la IP de cada máquina al terminar
9. [Crear una plantilla desde una imagen cloud](#crear-una-plantilla-desde-una-imagen-cloud)
10. [Redes virtuales (SDN)](#redes-virtuales-sdn): usar una VNet como si fuera un bridge
11. [Red del clon](#red-del-clon): cambiar la red de las copias de una plantilla
12. [Firewall de la máquina](#firewall-de-la-máquina): grupo de seguridad y políticas
13. [Migrar una máquina desde libvirt](#migrar-una-máquina-desde-libvirt): leer el XML, vista previa, discos y MAC
14. [Hardware del clúster y CPU personalizadas](#hardware-del-clúster-y-cpu-personalizadas): tarjetas PCI, USB y modelos de CPU
15. [Servidores ARM64 (experimental)](#servidores-arm64-experimental)
16. [Discos thin y gruesos](#discos-thin-y-gruesos): etiquetas del Resumen, aviso de ZFS sin `sparse` y órdenes del informe
17. [Transferencias: subir y descargar archivos](#transferencias-subir-y-descargar-archivos)
18. [Entender el progreso y los resultados](#entender-el-progreso-y-los-resultados): tiempo agotado,
    «Comprobar» y deshacer
19. [Crear varias máquinas de una vez (lotes)](#crear-varias-máquinas-de-una-vez-lotes)
20. [Lotes en el servidor (inventario)](#lotes-en-el-servidor-inventario): encontrar, exportar y deshacer lotes
21. [Perfiles de máquina](#perfiles-de-máquina)
22. [Guardar y abrir lotes](#guardar-y-abrir-lotes)
23. [Importar máquinas desde un CSV](#importar-máquinas-desde-un-csv): formato y validación
24. [Lote por filas](#lote-por-filas)
25. [Cambios sin guardar](#cambios-sin-guardar)
26. [Menús y ajustes](#menús-y-ajustes)
27. [Referencia de ventanas y menús](#referencia-de-ventanas-y-menús)
28. [Formatos de archivo](#formatos-de-archivo): CSV, lotes y perfiles, versiones del formato y
    [compatibilidad con 0.5.1, 0.6, 0.7 y 0.8](#compatibilidad-con-versiones-anteriores)
29. [Solución de problemas](#solución-de-problemas): mensajes de error y preguntas frecuentes
30. [Privacidad y seguridad](#privacidad-y-seguridad)
31. [Glosario](#glosario)

### Ejemplo que se repite en el manual

Para no perderte entre opciones, casi todo el manual vuelve a una misma tarea: **«quiero crear 10 servidores
web iguales»** (`srv-web-01` a `srv-web-10`, 2 núcleos, 2 GiB de memoria y un disco de 32 GiB). Verás cómo se hace con
el formulario ([lotes](#crear-varias-máquinas-de-una-vez-lotes)), cómo se guarda para repetirlo
([lote guardado](#guardar-y-abrir-lotes)), cómo se haría con una hoja de cálculo
([CSV](#importar-máquinas-desde-un-csv)) y qué pasa si algo falla.

¿Qué método me conviene?

| Quiero… | Usa | Sección |
|---|---|---|
| Una sola máquina | El formulario | [Modo básico](#crear-una-máquina-en-modo-básico) |
| Muchas máquinas **iguales** (cambian nombre, número y nodo) | Un lote | [Lotes](#crear-varias-máquinas-de-una-vez-lotes) |
| Repetir ese lote otro día o en otro servidor | Un lote guardado | [Guardar y abrir lotes](#guardar-y-abrir-lotes) |
| Máquinas **distintas** entre sí (hardware, origen, nodo por fila) | Un CSV | [Importar desde CSV](#importar-máquinas-desde-un-csv) |
| Partir siempre del mismo hardware (por ejemplo «servidor web de la oficina») | Un perfil de máquina | [Perfiles](#perfiles-de-máquina) |
| Que las máquinas salgan encendidas, con notas, etiquetas, pool o protección | Las opciones de la máquina | [Opciones de la máquina](#opciones-de-la-máquina) |
| Que las copias de una plantilla salgan con usuario, clave SSH e IP ya puestos | Cloud-init | [Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init) |
| Saber qué IP recibió cada máquina | Esperar la IP | [Esperar la IP](#esperar-la-ip) |
| Tener una plantilla de Ubuntu, Debian… sin prepararla a mano en Proxmox | El asistente de plantillas | [Crear una plantilla desde una imagen cloud](#crear-una-plantilla-desde-una-imagen-cloud) |
| Conectar las máquinas a una red virtual (VNet) en lugar de a un bridge | La lista **Red** | [Redes virtuales (SDN)](#redes-virtuales-sdn) |
| Que las copias de una plantilla salgan en otra red, otra VLAN o con otra tarjeta | **Red de las copias** | [Red del clon](#red-del-clon) |
| Que las máquinas salgan con el firewall activado y un grupo de reglas | **Firewall de la máquina** | [Firewall de la máquina](#firewall-de-la-máquina) |
| Ver, exportar o deshacer lotes que creé otro día | **Archivo > Lotes en el servidor…** | [Lotes en el servidor](#lotes-en-el-servidor-inventario) |
| Traer una máquina que tengo en libvirt/KVM (virt-manager, `virsh`) | **Archivo > Importar desde libvirt…** | [Migrar desde libvirt](#migrar-una-máquina-desde-libvirt) |
| Dar a la máquina una gráfica, una llave USB o una CPU «a medida» del clúster | **Hardware del clúster** y la lista **Tipo de CPU** | [Hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas) |
| Crear máquinas en un servidor ARM64 (experimental) | El formulario, con **Arquitectura de este servidor** | [Servidores ARM64](#servidores-arm64-experimental) |
| Saber si los discos serán thin o gruesos (ZFS sin `sparse`) y corregirlo | La sección **Ocupación de los discos** del Resumen y el bloque del informe | [Discos thin y gruesos](#discos-thin-y-gruesos) |

---

## Instalar y desinstalar ProxLaunch

Desde la versión 0.5.0 ProxLaunch se entrega como instalador, sin necesidad de Python ni de preparar un entorno.
Hay uno para **Ubuntu** (un paquete `.deb`) y otro para **Windows** (un `-setup.exe`). Ambos son de 64 bits e incluyen
todo lo que necesitan. Quien desarrolla o prefiere ejecutar desde el código fuente tiene los pasos en el
[README](../README.md#instalación-para-desarrollo).

Los archivos se llaman:

- `proxlaunch_0.6.0_amd64.deb` (Ubuntu 22.04 y 24.04)
- `proxlaunch-0.6.0-windows-x64-setup.exe` (Windows 10 y 11)
- `SHA256SUMS` (las sumas de control de los dos, para comprobar que no están dañados ni alterados)

### Comprobar la descarga (recomendado)

El archivo `SHA256SUMS` tiene una línea por instalador con su «huella» SHA-256. Compara la de tu archivo con la de
esa línea. Si no coincide, **no lo instales**: descárgalo de nuevo.

En **Ubuntu**, desde la carpeta donde dejaste los archivos (`--ignore-missing` evita errores si solo bajaste uno):

```bash
sha256sum -c SHA256SUMS --ignore-missing
```

Debe responder `proxlaunch_0.6.0_amd64.deb: OK`.

En **Windows**, en PowerShell, desde esa carpeta:

```powershell
Get-FileHash -Algorithm SHA256 .\proxlaunch-0.6.0-windows-x64-setup.exe
```

Compara el valor de `Hash` con el de la línea del instalador en `SHA256SUMS` (puedes abrirlo con el Bloc de notas;
mayúsculas y minúsculas no importan).

> Los instaladores **no están firmados** con un certificado de código. La huella de `SHA256SUMS` es la forma de
> comprobar que el archivo es el que se publicó.

### Ubuntu

**Instalar.** Desde la carpeta del `.deb`:

```bash
sudo apt install ./proxlaunch_0.6.0_amd64.deb
```

Escribe `./` al principio: sin ella, `apt` buscaría un paquete en los repositorios. `apt` instala también las
bibliotecas del sistema que ProxLaunch necesita (las de Qt para la ventana en X11, `libxcb-cursor0`, `libegl1`,
`libgl1`, `libfontconfig1`, `libfreetype6` y otras básicas); no tienes que instalar nada a mano. El paquete trae su propio
intérprete de Python, así que **no usa el Python del sistema**.

**Llavero (opcional).** Para que «Recordar credenciales» funcione hace falta un servicio de secretos del escritorio,
por ejemplo GNOME Keyring, que el paquete solo **sugiere**. Si no hay ninguno, ProxLaunch funciona igual, pero no podrá
recordar credenciales.

**Abrir.** Busca «ProxLaunch» en las actividades o el menú de aplicaciones (categoría Red), o escribe `proxlaunch` en
una terminal. `proxlaunch --version` muestra la versión sin abrir la ventana.

**Actualizar.** Instala el `.deb` nuevo con la misma orden `apt install ./…`. Se reemplaza el programa y tus datos y
credenciales se conservan.

**Desinstalar.**

```bash
sudo apt remove proxlaunch    # quita el programa
sudo apt purge proxlaunch     # igual; no hay archivos de configuración del sistema que borrar
```

Ninguna de las dos órdenes toca tu carpeta personal. **Tus datos se conservan.**

**Dónde quedan tus datos.** Son los de tu usuario (las carpetas que elige el sistema para ProxLaunch):

| Carpeta | Qué hay |
|---|---|
| `~/.config/ProxLaunch` | Perfiles de conexión, huellas, preferencias y perfiles de máquina |
| `~/.local/share/ProxLaunch` | Lotes guardados e informes |
| `~/.local/state/ProxLaunch` | Registro de la aplicación |

Para borrarlos tras desinstalar, hazlo tú: `rm -r ~/.config/ProxLaunch ~/.local/share/ProxLaunch ~/.local/state/ProxLaunch`.
Revisa antes lo que hay: no se puede deshacer. **El llavero no se toca**: las credenciales que guardaste siguen en
«Contraseñas y claves» y reaparecen si reinstalas. Para quitarlas, antes de desinstalar borra el perfil de conexión o
desmarca «Recordar credenciales» en ProxLaunch (así se borra su secreto); si ya desinstalaste, abre «Contraseñas y claves»
y elimina a mano las entradas del servicio `ProxLaunch`.

### Windows

**Instalar.** Haz doble clic en `proxlaunch-0.6.0-windows-x64-setup.exe`. El asistente está en español.

- **¿Para quién?** Al inicio eliges entre instalar **solo para ti** (opción predeterminada, no pide permisos de
  administrador) o **para todos los usuarios** del equipo (pide permisos de administrador). Si dudas, deja la
  predeterminada.
- Puedes cambiar la carpeta de instalación y marcar la creación de un acceso directo en el escritorio (viene
  desmarcado). El acceso del menú Inicio siempre se crea.
- Al terminar puedes abrir ProxLaunch desde la última página.

**Aviso de SmartScreen (instalador sin firma).** Como el instalador no está firmado, Windows puede mostrar «Windows
protegió su PC» (el texto puede variar según la versión de Windows). Para continuar:

1. Pulsa **Más información**.
2. Pulsa **Ejecutar de todas formas**.

Hazlo solo si comprobaste la huella como se explica arriba.

**Pantallas muy pequeñas con escala alta.** El asistente de instalación tiene un tamaño fijo. Si la pantalla es muy
pequeña para la escala elegida (por ejemplo 1024 × 768 al 175 %), los botones del asistente pueden quedar fuera de
la pantalla: pulsa **Enter** en cada página para avanzar (equivale a «Siguiente» y, al final, a «Finalizar»).
ProxLaunch, en cambio, se adapta: si una ventana no cabe, su contenido se desplaza y los botones quedan siempre
visibles.

**Actualizar.** Ejecuta el instalador nuevo: se instala encima de la versión anterior (aparece una sola entrada en
«Aplicaciones instaladas») y tus datos y credenciales se conservan. Si ProxLaunch está abierto, el instalador puede
pedirte que lo cierres.

**Desinstalar.** Abre **Configuración → Aplicaciones → Aplicaciones instaladas**, busca ProxLaunch y elige
**Desinstalar**.

- **Instalación «solo para mí».** El desinstalador pregunta: «¿Desea borrar también sus datos de ProxLaunch (perfiles,
  huellas de certificados, preferencias, lotes y registro de este usuario)? Las contraseñas guardadas en el Administrador
  de credenciales de Windows NO se borran. Si no está seguro, elija «No»: sus datos se conservarán.» La respuesta
  predeterminada es **No**. Con «Sí» se borra la carpeta `%LOCALAPPDATA%\ProxLaunch\ProxLaunch` de tu usuario y nada más.
- **Instalación «para todos los usuarios».** El desinstalador no pregunta «¿Borrar también mis datos?» y no borra datos
  de ningún usuario: los datos pertenecen a cada usuario y quien desinstala como administrador no puede borrar con
  seguridad los de los demás. Cada persona puede borrar a mano su carpeta `%LOCALAPPDATA%\ProxLaunch\ProxLaunch` si lo desea.
- **Desinstalación silenciosa** (para administradores): `unins000.exe /VERYSILENT` conserva los datos;
  `unins000.exe /VERYSILENT /BORRARDATOS=1` borra solo los del usuario que desinstala, y solo en la instalación por
  usuario. En la instalación «para todos los usuarios» `/BORRARDATOS=1` se **ignora**.

**El llavero no se toca.** Las credenciales que guardaste en el Administrador de credenciales de Windows siguen ahí y
reaparecen si reinstalas. Para quitarlas, antes de desinstalar borra el perfil de conexión o desmarca «Recordar
credenciales» en ProxLaunch; si ya desinstalaste, abre el **Administrador de credenciales** y elimina a mano las
entradas del servicio `ProxLaunch`.

Para construir y verificar los instaladores (quien empaqueta, no quien usa la aplicación) consulta
[Empaquetado](empaquetado.md).

---

## Antes de empezar

Necesitas tres cosas de tu administrador de Proxmox:

1. **La dirección del servidor:** una IP (por ejemplo `192.0.2.10`) o un nombre (por
   ejemplo `pve1`). El puerto casi siempre es `8006`.
2. **Una forma de entrar:** un **API Token** (recomendado) o un usuario y contraseña.
3. **La huella del certificado del servidor**, para compararla la primera vez que te
   conectes.

### Permisos que hacen falta

Para crear máquinas, la cuenta necesita ciertos permisos. Lo más cómodo es que el
administrador cree un **rol** llamado `ProxLaunchCreador` con estos privilegios:

```text
VM.Allocate
VM.Audit
VM.Config.Options
VM.Config.HWType
VM.Config.CPU
VM.Config.Memory
VM.Config.Network
Datastore.AllocateSpace
SDN.Use
Sys.Audit
VM.Config.Disk
VM.Clone
Datastore.AllocateTemplate
Sys.AccessNetwork
```

Los **10 primeros** son los mínimos para crear máquinas con disco vacío. Los **4 últimos** sirven para instalar
desde un ISO, subir o descargar archivos, importar discos y clonar plantillas:

| Privilegio | Para qué sirve |
|---|---|
| `VM.Config.Disk` | Fijar el orden de arranque con un ISO y ampliar discos. |
| `VM.Clone` | Clonar plantillas. |
| `Datastore.AllocateTemplate` | Subir y descargar ISOs e imágenes de disco. |
| `Sys.AccessNetwork` | Que el servidor descargue archivos desde una dirección web. |

Si no los das, crear máquinas vacías sigue funcionando y ProxLaunch solo desactiva esas
opciones, indicando qué permiso falta. Donde asignar estos permisos (en todo el servidor o solo
donde hacen falta) se explica en
[Permisos para el administrador: alcance acotado](#permisos-para-el-administrador-alcance-acotado).

**El rol no cambia en las versiones 0.6, 0.7, 0.8 ni 0.9**: sigue siendo la misma lista de 14 privilegios. Crear lotes, etiquetar
las máquinas, deshacer un lote, casi todas las [opciones de la máquina](#opciones-de-la-máquina), el
[asistente de plantillas](#privilegios-del-asistente), el [firewall de la máquina](#firewall-de-la-máquina), la
[red del clon](#red-del-clon) y los [lotes en el servidor](#lotes-en-el-servidor-inventario) usan privilegios que ya están
en la lista (borrar una máquina solo exige `VM.Allocate`). Hay privilegios **opcionales** que no forman parte del rol y
habilitan funciones concretas (`VM.PowerMgmt`, `Pool.Audit` y, desde la 0.7, los de cloud-init y de esperar la IP; desde la
0.8, el permiso para usar redes virtuales fuera de la zona local; ver
[Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol)).
Tu administrador, además, puede restringir qué etiquetas se pueden poner (ver
[Etiquetas](#etiquetas-propias-y-política-del-centro-de-datos)).

- Sin `VM.Audit`, la máquina se crea, pero ProxLaunch no puede confirmar cómo quedó y lo
  verás como «creada con avisos».
- Sin `Sys.Audit`, la máquina se crea, pero no verás la memoria y los procesadores libres de
  cada nodo ni el estado del clúster. Tampoco se puede leer la política de etiquetas del centro de datos (ProxLaunch
  avisa, pero no bloquea).
- Sin cualquiera de los demás, Proxmox rechaza la creación. ProxLaunch te avisa al conectar
  de los permisos que faltan.

### Privilegios opcionales (no forman parte del rol)

**No hacen falta para crear máquinas.** Sin ellos ProxLaunch **no avisa al conectar**: solo deja
**desactivada** (no oculta) la opción afectada y escribe debajo qué privilegio falta y dónde. Si ProxLaunch no puede
leer tus permisos, no desactiva nada y es Proxmox quien decide al crear.

| Privilegio | Ruta | Qué habilita | Sin él |
|---|---|---|---|
| `VM.PowerMgmt` | `/vms` | La casilla **Encender al terminar**, y que **Deshacer** pueda apagar a la fuerza las máquinas encendidas del lote. | La casilla sale desactivada; Deshacer **omite** las máquinas encendidas (no las toca). |
| `Pool.Audit` | `/pool` | Ver la lista de pools para elegir uno en **Pool**. | La lista de pools sale desactivada con el motivo; no se puede elegir pool desde el formulario. |

**Privilegios opcionales de la versión 0.7.** Los de cloud-init y de esperar la IP **dependen de la versión de Proxmox**:
ProxLaunch solo te muestra y te pide los que existen en la versión a la que estás conectado.

| Privilegio | Ruta | Versión | Qué habilita | Sin él |
|---|---|---|---|---|
| `VM.Config.Cloudinit` | `/vms` | 9.x (en 8.x vale este o `VM.Config.Network`) | Toda la sección [Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init). | En **8.x** basta `VM.Config.Network`, que ya está en el rol, así que normalmente no hace falta pedir nada. En **9.0 y 9.1** con solo `VM.Config.Network` la sección queda activa con un aviso («puede que Proxmox lo rechace»). Desde la **9.2** hace falta `VM.Config.Cloudinit`: sin él la sección sale desactivada. |
| `VM.Monitor` | `/vms` | Solo 8.x | **Esperar la IP** (preguntar al agente invitado de la máquina). | La casilla **Esperar la IP de cada máquina** sale desactivada. |
| `VM.GuestAgent.Audit` | `/vms` | Solo 9.x | Lo mismo que `VM.Monitor`, en Proxmox 9. (También vale `VM.GuestAgent.Unrestricted`.) | La casilla sale desactivada. |
| `Datastore.AllocateSpace` | `/storage/<almacén de snippets>` | 8.x | Elegir **scripts de configuración (snippets)**. Ya está en el rol, pero compruébalo también sobre el almacenamiento donde están los scripts. | La sección de scripts sale desactivada. |
| `Datastore.Allocate` | `/storage/<almacén de snippets>` | 8.x, **no verificado** | En algunas versiones 8.x Proxmox podría exigirlo para aceptar un script. ProxLaunch lo propone como alternativa, pero no se ha comprobado. | Con solo `Datastore.AllocateSpace` los scripts quedan disponibles con un aviso; si Proxmox los rechaza, pide este privilegio. |

- **Para elegir un script** (snippet) también hace falta poder **ver** el contenido del almacenamiento: `Datastore.Audit` o
  `Datastore.AllocateSpace` en `/storage`. Si no lo tienes, la sección de scripts sale desactivada.
- **`VM.Config.Cloudinit` y `VM.Config.Network` se miran en `/vms`**, igual que `VM.PowerMgmt`: al rellenar el formulario la
  máquina todavía no existe. **DNS y dominio** aceptan siempre `VM.Config.Network`, sin aviso.
- **Para dar de golpe los de la 0.7 a un rol que ya existe**, el texto que genera la aplicación (**Copiar texto para el
  administrador**) incluye la orden `pveum role modify <rol> --privs "…" --append 1` con los privilegios que corresponden
  a tu versión; el administrador la ejecuta en un nodo de Proxmox.
- Los privilegios que usa el asistente de plantillas están en [Privilegios del asistente](#privilegios-del-asistente).

**Privilegios de la versión 0.8.** Casi todo lo nuevo usa privilegios que **ya están en el rol**; la excepción son las redes
virtuales de zonas distintas de la local. ProxLaunch solo desactiva la opción afectada y dice qué falta.

| Privilegio | Ruta | Qué habilita | Sin él |
|---|---|---|---|
| `SDN.Use` | `/sdn/zones/<zona>` (toda la zona), `/sdn/zones/<zona>/<red>` (una VNet) o `/sdn/zones/<zona>/<red>/<vlan>` (una VLAN) | Conectar máquinas a las [redes virtuales (SDN)](#redes-virtuales-sdn) de esa zona. Ya está en el rol, pero con la [asignación acotada](#permisos-para-el-administrador-alcance-acotado) solo cubre `localnetwork`: hay que asignarlo (rol `PVESDNUser`) en cada zona o VNet que uses. | Solo puedes usar bridges. En **Qué puedo hacer en este servidor**, «Usar redes virtuales (SDN)» sale en «No». **No verificado en todas las versiones.** |
| `SDN.Audit` | `/sdn/zones/<zona>` | Ver el alias y el estado de las VNets. **Opcional.** | Las VNets se usan igual, solo sin esa información. **No verificado.** |
| `VM.Audit` | `/vms` | Ver las máquinas del servidor en **Lotes en el servidor**. Ya está en el rol. | Esa ventana sale vacía con el aviso «No ves ninguna máquina en este servidor…». |
| `VM.Allocate` | `/vms/<número>` | **Deshacer** un lote desde **Lotes en el servidor** (borrar la máquina). Ya está en el rol. | Esa máquina sale con el motivo «Tu usuario no puede borrar máquinas…». |
| `VM.Config.Network` | `/vms` | Activar el firewall de la máquina y [cambiar la red de las copias](#red-del-clon). Ya está en el rol. | La sección **Firewall de la máquina** y la opción **Personalizar la red de las copias** salen desactivadas con el motivo. |
| `Sys.Audit` | `/` | **Ver reglas** de un grupo de seguridad y saber si el firewall general está encendido. Ya está en el rol. | Solo pierdes **Ver reglas** y el aviso del firewall general; no se bloquea nada. |
| `VM.Monitor` (8.x) o `VM.GuestAgent.Audit` (9.x) | `/vms` | El botón **Obtener IP** y la casilla de IP al exportar en **Lotes en el servidor** (los mismos que [Esperar la IP](#esperar-la-ip)). | Ese botón y esa casilla salen desactivados con el motivo. |

Para dar el acceso a una VNet, el administrador ejecuta en un nodo de Proxmox (con la red `prod` de la zona `dc1`):

```text
pveum acl modify /sdn/zones/dc1/prod --roles PVESDNUser --users ana@pve
```

Para toda la zona, la ruta es `/sdn/zones/dc1`; para una sola VLAN de esa red, `/sdn/zones/dc1/prod/20`.

**Privilegios de la versión 0.9.** Importar desde libvirt usa los privilegios de importar discos, que ya están en el rol. Lo
nuevo es el **hardware del clúster** y las **CPU personalizadas**, que piden un privilegio que **no** está en el rol:
`Mapping.Use`. ProxLaunch solo desactiva la opción afectada y dice qué falta.

| Privilegio | Ruta | Qué habilita | Sin él |
|---|---|---|---|
| `Mapping.Use` | `/mapping/pci/<mapeo>` o `/mapping/usb/<mapeo>` (o `/mapping/pci`, `/mapping/usb` o `/mapping` para todos) | Dar a una máquina una tarjeta PCI o un dispositivo USB mapeado (ver [Hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas)). También **clonar** una plantilla que ya lleva mapeos. Se concede con el rol `PVEMappingUser`. Además hace falta `VM.Config.HWType`, que ya está en el rol. | Ese mapeo sale **desactivado** en la lista con «Falta el permiso Mapping.Use en /mapping/pci/…». Si no tienes permiso sobre ninguno, la sección entera sale desactivada. |
| `Mapping.Use` | `/mapping/cpu/<modelo>` | Solo en **Proxmox 9.2**: usar una CPU personalizada. | El modelo no se ofrece o Proxmox lo rechaza con «No tienes permiso para usar la CPU personalizada…». |
| `Sys.Audit` | `/nodes` | **Proxmox 8.4 a 9.1:** listar y usar CPU personalizadas (junto a `VM.Config.CPU`, que ya está en el rol). **Proxmox 8.4 a 9.1:** saber si un servidor es x86 o ARM64 (desde 9.2 no hace falta). Ya está en el rol (`Sys.Audit` en `/`). | Las CPU personalizadas no aparecen. Y ProxLaunch no puede saber si el servidor es ARM64: **lo trata como x86** y avisa (ver [Servidores ARM64](#servidores-arm64-experimental)). |

Para dar el acceso a un mapeo, el administrador ejecuta en un nodo de Proxmox (con la tarjeta `gpu-a2`, la llave USB
`llave-hasp` y la CPU `gamer`):

```text
pveum acl modify /mapping/pci/gpu-a2 --roles PVEMappingUser --users ana@pve
pveum acl modify /mapping/usb/llave-hasp --roles PVEMappingUser --users ana@pve
pveum acl modify /mapping/cpu/gamer --roles PVEMappingUser --users ana@pve
```

Si te conectas con un **API Token** que tiene activada la **separación de privilegios**, el permiso del usuario no basta: el
token necesita el suyo, con `--tokens` y el identificador del token (nunca su secreto). Por ejemplo, con el token `lab` de
`ana@pve`:

```text
pveum acl modify /mapping/pci/gpu-a2 --roles PVEMappingUser --tokens ana@pve!lab
```

Desde la 0.10.0, cuando falta uno de estos permisos, el formulario muestra la orden ya preparada y un botón para copiarla (ver
[La orden para el administrador](#la-orden-para-el-administrador)).

Para todos los mapeos PCI la ruta es `/mapping/pci`; para todos los del clúster, `/mapping`. **Qué puedo hacer en este
servidor** tiene tres filas nuevas («Saber si un servidor es ARM», «Usar tarjetas PCI y USB del clúster» y «Usar modelos de CPU
personalizados») que dicen «Sí», «No» o «No lo sé» y, cuando falta un permiso, le dan al administrador la orden con un
ejemplo. Los mapeos y los modelos de CPU los **crea** el administrador en Proxmox (**Datacenter → Mapeo de recursos**):
ProxLaunch solo los usa. La guía del token (**Ayuda > ¿Cómo creo un API Token?**) incluye este paso como el punto 7
(«Opcional, para usar tarjetas PCI o USB del clúster y CPUs personalizadas…») y **Copiar texto para el administrador** lo añade
al mensaje.

- **`VM.PowerMgmt` debe concederse en `/vms`** (con propagar), no solo en una máquina concreta: al rellenar el formulario
  todavía no existe el número de la máquina, así que ProxLaunch solo mira `/vms` para habilitar **Encender al terminar**.
  Si usas la [asignación acotada](#permisos-para-el-administrador-alcance-acotado), añádelo al rol que asignas en `/vms`.
- **`Pool.Audit` en `/pool`.** Sin él, Proxmox devuelve la lista de pools **vacía** sin avisar, así que ProxLaunch no puede
  distinguir «no hay pools» de «no puedes verlos»: usa los permisos para decirlo (ver [Pool](#pool)).
- **Crear una máquina en un pool no necesita ningún privilegio nuevo**: basta `VM.Allocate` sobre la máquina (`/vms/<vmid>`)
  o sobre el pool (`/pool/<id>`).
- **`Sys.Modify` y `Pool.Allocate` nunca se piden.** `Sys.Modify` solo lo tiene el rol Administrator; las etiquetas
  que dependen de él las autoriza el administrador desde el centro de datos (ver
  [Etiquetas](#etiquetas-propias-y-política-del-centro-de-datos)).

![Final de la ventana «¿Cómo creo un API Token?» con el apartado «Privilegios opcionales»: el texto «No forman parte del rol «ProxLaunchCreador» y no hacen falta para crear máquinas: sin ellos ProxLaunch solo desactiva la opción afectada y te explica por qué.», las líneas de VM.PowerMgmt en «/vms» y Pool.Audit en «/pool», las notas sobre Sys.Modify y sobre las etiquetas autorizadas por el administrador, y los botones «Copiar texto para mi administrador» y «Cerrar».](img/67-guia-privilegios-opcionales.png)

*La guía del token (**Ayuda > ¿Cómo creo un API Token?**) incluye este apartado, y «Copiar texto para mi administrador»
lo añade al mensaje (punto 6, «Opcional»).*

### Cómo se prepara (pasos para el administrador)

ProxLaunch trae estos mismos pasos en el menú **Ayuda > ¿Cómo creo un API Token?**
y también en el enlace «¿Cómo creo un API Token?» de la pantalla de conexión.

![Ventana «¿Cómo creo un API Token?»: cinco pasos numerados, la lista de privilegios del rol ProxLaunchCreador, qué se pierde sin los cuatro privilegios nuevos y dónde asignar los permisos, con los botones «Copiar texto para mi administrador» y «Cerrar».](img/11-guia-token.png)

*La guía del token es larga y se desplaza. «Copiar texto para mi administrador» pone el texto en el portapapeles para que se lo envíes.*

1. En la página web de Proxmox, ve a **Datacenter → Permisos → Roles → Crear**. Llama al
   rol `ProxLaunchCreador` y marca los privilegios de la lista de arriba.
2. Ve a **Datacenter → Permisos → Usuarios** y crea un usuario para ProxLaunch (por
   ejemplo `proxlaunch@pve`), o usa uno que ya tengas.
3. Ve a **Datacenter → Permisos → Tokens de API → Añadir**. Elige el usuario, escribe un
   nombre para el token (por ejemplo `lab`) y pulsa **Añadir**. **Copia el secreto que se
   muestra: solo aparece una vez.**
4. Ve a **Datacenter → Permisos → Añadir → Permiso de usuario** (o **de token**). Pon la
   ruta `/`, elige el usuario o el token, el rol `ProxLaunchCreador` y deja marcado
   **Propagar**. Esta es la **alternativa simple**: es cómoda, pero da el permiso sobre todo el
   servidor. Si vas a usar ISOs, importar discos o clonar plantillas, lo recomendado es el
   [alcance acotado](#permisos-para-el-administrador-alcance-acotado).
5. En ProxLaunch, pega el token completo con el formato `usuario@realm!nombre=secreto`.
   Por ejemplo: `proxlaunch@pve!lab=11111111-2222-3333-4444-555555555555`.

Recomendaciones de la propia aplicación:

- Usa siempre un token con los permisos mínimos en lugar de `root@pam`. Si el token se
  filtra, el daño es mucho menor y puedes revocarlo sin cambiar contraseñas.
- Al crear el token puedes desmarcar **Separación de privilegios** solo si ya asignaste los
  permisos al usuario. Si la dejas marcada, el token necesita sus propios permisos
  (paso 4, eligiendo el token).

Un token **no pasa por el segundo factor (2FA)**. Si tu usuario exige un método de 2FA que
ProxLaunch no admite, el token es la salida.

---

## Primer inicio y conexión

### La ventana de bienvenida

Al abrir ProxLaunch por primera vez (o sin una sesión abierta) ves la ventana sin conexión.

![Ventana de ProxLaunch sin conexión: barra superior con la marca y el texto «Sin conexión», el mensaje «Conecta con tu servidor Proxmox para empezar», el botón naranja «Conectar...» y, abajo, la barra de estado «Sin conexión». Arriba, el menú Archivo, Lote, Perfiles, Ajustes y Ayuda.](img/01-bienvenida.png)

Pulsa **Conectar...** (o usa **Archivo > Conectar...**, atajo `Ctrl+K`) para abrir la ventana
**Conectar con Proxmox**.

### Los datos de conexión

Con el método **API Token (recomendado)** la ventana se ve así:

![Ventana «Conectar con Proxmox» en modo básico con el método API Token: perfil nuevo llamado «Oficina», servidor 192.0.2.10, puerto 8006, token enmascarado con puntos, casilla «Recordar credenciales» desmarcada y el grupo «Almacenamientos recordados de este servidor» con «Detectar automáticamente» en las tres filas. Abajo, los botones «Guardar perfil», «Cancelar» y «Probar y conectar».](img/04-conexion-token.png)

Con el método **Usuario y contraseña** aparecen los campos de usuario, realm y contraseña, y si el usuario es
`root` con realm `pam`, un aviso:

![Ventana «Conectar con Proxmox» con el método «Usuario y contraseña»: usuario root, realm pam, contraseña enmascarada y, al pie, el aviso «Estás usando root@pam. Es más seguro usar un API Token con permisos mínimos.»](img/05-conexion-contrasena-root.png)

En **modo avanzado** se añaden dos opciones y los almacenamientos recordados pasan a ser listas editables:

![Ventana «Conectar con Proxmox» en modo avanzado con el perfil guardado «Oficina»: aparecen los botones «Duplicar» y «Eliminar» activos, la casilla «Ignorar verificación SSL» marcada con su texto «La identidad del servidor no se comprobará: la conexión quedará sin verificar», la lista «Forzar compatibilidad con la versión...» en «Detectada» y los almacenamientos recordados «local-lvm» y «local» con botones «Dejar de recordar».](img/06-conexion-avanzado.png)

#### Opciones de la ventana «Conectar con Proxmox»

| Campo | Modo | Para qué sirve | Valores | Defecto | Límites y notas |
|---|---|---|---|---|---|
| **Perfil guardado** | Básico | Carga un perfil de conexión que ya guardaste. | «(Perfil nuevo)» o el nombre de un perfil. | «(Perfil nuevo)» en un equipo sin perfiles. | Al elegir uno se rellenan los campos. |
| **Duplicar** | Básico | Copia el perfil elegido; la copia se llama, por ejemplo, «Oficina (copia)». | Botón. | Desactivado sin perfil elegido. | |
| **Eliminar** | Básico | Borra el perfil elegido, su secreto del llavero y las huellas que solo usaba ese perfil. | Botón; pide confirmar (por defecto «No»). | Desactivado sin perfil elegido. | |
| **Nombre del perfil** | Básico | Un nombre que te ayude a reconocerlo. | Texto libre. | Vacío (se usa el primer servidor). | Si ya existe otro con el mismo nombre ves un aviso que **no bloquea**: «Ya existe otro perfil con este nombre. Puedes guardarlo igualmente, pero costará distinguirlos.» |
| **Servidores (IP o nombre)** | Básico | Dónde está Proxmox. Con varios, ProxLaunch prueba el primero y, si no responde, el siguiente. | Un servidor por línea: IPv4, IPv6 o nombre DNS. | Vacío. | Puedes pegar `https://192.0.2.10:8006`: se quitan `https://`, la ruta y el puerto. Si no es válido: «Escribe solo el nombre o la IP del servidor.» |
| **Puerto** | Básico | Puerto HTTPS de la API. | Entero. | `8006` | 1 a 65535. Si pegas un servidor con puerto (`192.0.2.10:8443`) y dejas el campo en blanco o en 8006, manda el puerto del servidor. |
| **Método** | Básico | Cómo te identificas. | **API Token (recomendado)** o **Usuario y contraseña**. | API Token. | Cambia los campos visibles. |
| **Token** | Básico (método token) | La «llave» creada por tu administrador. | `usuario@realm!nombre=secreto` | Vacío; marcador «usuario@realm!nombre=secreto». | Si no tiene ese formato: «El token debe tener el formato usuario@realm!nombre=secreto.» Con credenciales recordadas ves «(guardado en el llavero)». |
| **¿Cómo creo un API Token?** | Básico | Abre la guía con los pasos y los privilegios (ver [Cómo se prepara](#cómo-se-prepara-pasos-para-el-administrador)). | Enlace. | | |
| **Usuario** | Básico (método contraseña) | Tu usuario, sin el realm. | Texto. | Vacío. | Obligatorio: «Escribe tu usuario.» Si escribes `root@pam` completo se normaliza. |
| **Realm** | Básico (método contraseña) | De dónde viene la cuenta. | `pam`, `pve` o el que escribas (lista editable). | `pam` | |
| **Contraseña** | Básico (método contraseña) | Tu contraseña. | Texto enmascarado. | Vacío. | Obligatoria: «Escribe tu contraseña.» |
| **Recordar credenciales** | Básico | Guarda el token o la contraseña en el llavero del sistema. | Casilla. | **Desmarcada.** | Ver [más abajo](#la-casilla-recordar-credenciales). |
| **Ignorar verificación SSL** | Avanzado | Conectar sin comprobar la huella del servidor. **Es inseguro**: solo en redes de prueba que controles. | Casilla (con botón de ayuda «?»). | Desmarcada. | Con contraseña pide confirmar «Conexión sin verificar» en cada conexión. La barra superior muestra «⚠ Conexión sin verificar». |
| **Forzar compatibilidad con la versión...** | Avanzado | Hace que ProxLaunch se comporte como si el servidor tuviera otra versión de Proxmox. | «Detectada» o una de las versiones conocidas: 8.4, 9.0, 9.1, 9.2 o 9.3. | «Detectada». | Solo para casos especiales. La barra superior lo marca como «(forzada)». Desde la 0.9 ya no se ofrecen las versiones 8.0 a 8.3; si tu configuración guardaba una de ellas, al abrir ProxLaunch vuelve a «Detectada» y te lo dice: «La versión forzada 8.2 ya no se admite; uso «Detectar» en su lugar.» |
| **Almacenamientos recordados de este servidor** | Básico (texto) / Avanzado (listas) | Muestra el almacenamiento que elegiste recordar para **Discos de las máquinas**, **Archivos ISO** y **Discos para importar**. | Nombre o «Detectar automáticamente». | «Detectar automáticamente». | En avanzado, **Dejar de recordar** lo olvida. Si el recordado ya no existe aparece «x (no disponible)». |
| **Guardar perfil** | Básico | Guarda los datos sin conectar. | Botón. | | No exige credenciales; no guarda el secreto salvo que marques «Recordar credenciales». |
| **Cancelar** | Básico | Cierra la ventana sin conectar. | Botón. | | |
| **Probar y conectar** | Básico | Valida, comprueba el certificado, conecta y, si hace falta, pide el segundo factor. | Botón (predeterminado). | | Muestra el estado: «Comprobando el certificado del servidor...», «Conectando...», «Esperando el segundo factor...». |

Los errores de validación salen junto a cada campo, en rojo, antes de enviar nada:

![Ventana «Conectar con Proxmox» con errores: bajo el nombre «Oficina» un aviso naranja de nombre repetido, bajo el servidor «host con espacios» el mensaje en rojo «Escribe solo el nombre o la IP del servidor.» y bajo el token de tres puntos el mensaje «El token debe tener el formato usuario@realm!nombre=secreto.»](img/07-conexion-validacion.png)

#### El token

Un **API Token** es una «llave» que tu administrador crea para que una aplicación entre a Proxmox sin usar una
contraseña personal. Se escribe `usuario@realm!nombre=secreto`; por ejemplo
`proxlaunch@pve!lab=11111111-2222-3333-4444-555555555555` (ficticio). Pégalo completo, sin espacios ni saltos de
línea. Es el método recomendado porque:

- se puede revocar sin cambiar contraseñas y puede tener solo los permisos mínimos;
- **no pasa por el segundo factor (2FA)**, así que sirve si tu usuario usa un método de 2FA que ProxLaunch no admite;
- ProxLaunch no necesita guardar tu contraseña personal.

El token no se renueva: se usa tal cual mientras sea válido. Cómo se crea: ver
[Cómo se prepara](#cómo-se-prepara-pasos-para-el-administrador).

#### La casilla «Recordar credenciales»

**Viene desmarcada.** Con ella desmarcada, el token o la contraseña **no se guardan en ningún sitio**: al cerrar
ProxLaunch desaparecen y se te pedirán otra vez. Déjala así en equipos compartidos.

Si la marcas, el secreto se guarda en el **llavero del sistema** (en Ubuntu, el servicio de secretos del escritorio;
en Windows, el Administrador de credenciales) bajo el nombre `ProxLaunch`; **nunca va a un archivo**. Si tu sistema
no tiene llavero verás «No hay un llavero disponible en este equipo; las credenciales no se guardarán» y tendrás
que escribir el secreto cada vez.

Si desmarcas la casilla en un perfil que ya tenía secreto guardado, la ventana avisa: «Las credenciales guardadas
se borrarán del llavero al guardar o conectar.» Al eliminar un perfil también se borra su secreto.

#### Perfiles de conexión

Un **perfil de conexión** guarda *cómo llegar a un servidor*: nombre, servidores, puerto, método, usuario, realm,
si recuerdas credenciales y los nombres de los almacenamientos recordados. **Nunca** guarda token, contraseña ni
tickets (esos solo van al llavero, y solo si lo pides). Se crea con **Guardar perfil** o al conectar, y se gestiona
con **Duplicar** y **Eliminar**.

> **Los perfiles de conexión no se exportan ni se importan.** Viven solo en el equipo donde los creaste
> (`perfiles.json`, ver [Privacidad y seguridad](#qué-se-guarda-y-dónde)). Para usar el mismo servidor en otro
> equipo, créalo de nuevo. Lo que sí se puede compartir son los
> [perfiles de máquina](#compartir-perfiles-exportar-e-importar), los [lotes guardados](#guardar-y-abrir-lotes) y los
> [CSV](#importar-máquinas-desde-un-csv), que no contienen datos de conexión.

### La huella del certificado (confianza en el primer uso)

Los servidores Proxmox suelen usar un certificado propio. Para saber que hablas con *tu* servidor y no con uno
falso, ProxLaunch usa **confianza en el primer uso** (*TOFU*, «Trust On First Use»): la primera vez te muestra la
**huella SHA-256** del certificado y tú la comparas con la que te dio tu administrador; si la aceptas, ProxLaunch la
guarda y desde entonces avisa si cambia.

La primera vez que te conectas a un servidor y puerto, ProxLaunch **no envía todavía tu token ni tu contraseña**. Antes
abre **Confiar en este servidor**:

![Ventana «Confiar en este servidor»: texto «Es la primera vez que te conectas a este servidor. Comprueba que la huella de abajo coincide con la que te dio tu administrador. No se ha enviado ninguna credencial.», servidor 192.0.2.10, puerto 8006, la huella SHA-256 en una caja de texto monoespaciado y los botones «Cancelar» y «Confiar y continuar».](img/08-huella-primera-vez.png)

1. Pide a tu administrador la huella del certificado del servidor.
2. Compara las dos. Deben ser idénticas.
3. Si coinciden, pulsa **Confiar y continuar**. Si no coinciden o tienes dudas, pulsa **Cancelar** (es el botón
   predeterminado): no se conecta y no se guarda nada.

ProxLaunch guarda la huella de ese servidor y puerto (en `huellas.json`). Las siguientes veces no pregunta.

> Si aparece «No tenemos registro de este servidor porque el archivo de huellas se dañó…», ProxLaunch perdió su
> lista de servidores conocidos. Compara la huella con la de tu administrador antes de confiar, como la primera vez.

#### Si aparece «El certificado del servidor cambió»

![Ventana «El certificado del servidor cambió»: aviso en rojo «El certificado del servidor cambió. Podría ser un cambio legítimo (renovación) o un intento de suplantación. Verifica con tu administrador.», servidor 192.0.2.10:8006, «Huella guardada» y «Huella nueva» en cajas separadas y los botones «Cerrar» y «Reemplazar la huella guardada».](img/09-huella-cambiada.png)

No se envía ninguna credencial. Qué hacer:

1. Pulsa **Cerrar**. No se conecta.
2. Pregunta a tu administrador si renovó el certificado. Si lo hizo, te dará la huella nueva. Una renovación del certificado
   o una **rotación de la CA del clúster** (`pvecm ca rotate`) cambia la huella legítimamente.
   Antes de aceptar, compara la huella nueva con la que el administrador ve en el nodo con `pvenode cert info` (campo
   *fingerprint*, SHA-256).
3. Si coincide con la que te dio y confías, tienes dos caminos:
   - En **modo básico** no hay botón para continuar. Cambia a **Ajustes > Modo > Avanzado** y vuelve a intentarlo.
   - En **modo avanzado** aparece **Reemplazar la huella guardada** (en la captura se ve porque está en avanzado).
     ProxLaunch te pide confirmación antes de reemplazarla.
4. Si el administrador **no** cambió nada, no te conectes: podría ser un intento de suplantación. Avísale.

### Si el servidor pide un código (segundo factor, 2FA)

Si tu cuenta tiene segundo factor, tras escribir el usuario y la contraseña aparece **Código de verificación**:

![Ventana «Código de verificación»: texto «Escribe el código de 6 números que muestra tu aplicación de autenticación.», un campo con 123456, el enlace «Usar una clave de recuperación» y los botones «Cancelar» y «Verificar».](img/10-2fa-codigo.png)

| Elemento | Qué hace | Límites |
|---|---|---|
| Campo del código | Escribe los 6 números de tu aplicación de autenticación. | Exactamente 6 dígitos. |
| **Usar una clave de recuperación** / **Usar el código de la aplicación** | Cambia entre el código de la aplicación y una clave de recuperación. Solo aparece si el servidor admite ambos. | La clave admite hasta 64 caracteres y no puede quedar vacía («Escribe la clave de recuperación.»). Cada clave sirve **una sola vez**. |
| **Verificar** | Envía el código. | Si falla: «El código no es correcto o ya venció. Espera al siguiente código e inténtalo de nuevo.» Puedes reintentar sin volver a escribir usuario y contraseña. |
| **Cancelar** | Cierra sin conectar. | |

ProxLaunch **no guarda** el código ni las claves de recuperación. Si el servidor exige otro método de 2FA (como
llaves de seguridad), verás «Este usuario exige un método de segundo factor que ProxLaunch no admite. Usa un API
Token.»

### Cuando se conecta

Entras a la ventana de trabajo. La barra superior muestra el perfil y el usuario, la versión de Proxmox y el tipo de
sitio (ver [el recorrido de la ventana](#recorrido-de-la-ventana)). La barra de estado dice «Conectado». ProxLaunch lee
entonces los nodos, almacenamientos y redes («Buscando nodos, almacenamientos y redes...»); el botón **Actualizar**
repite esa lectura.

Si usaste varios servidores y el primero no respondía, verás «Conectado a 192.0.2.11 (192.0.2.10 no respondió)». Es
normal.

Avisos que pueden aparecer arriba:

- «Con este usuario no podrás crear máquinas: falta el permiso VM.Allocate». El botón **Crear máquina** queda
  desactivado. Pide el permiso a tu administrador.
- «A tu usuario le faltan permisos recomendados (…). Algunas acciones podrían fallar.»
- «Topología desconocida (N nodos): a tu usuario le falta el permiso Sys.Audit en «/» para ver el clúster. Puedes
  seguir trabajando.»
- Un aviso si el servidor es más nuevo que la última versión que ProxLaunch ha probado. Puedes continuar.
- Con Proxmox VE 8.3 o anterior, ProxLaunch no puede usarse: «Este servidor usa Proxmox 8.2. ProxLaunch necesita la versión
  8.4 o posterior. Actualiza el servidor (las versiones 8.0 a 8.3 ya no se admiten) y vuelve a conectar.» (el número
  cambia según tu servidor). Desde la 0.9 la versión mínima es la **8.4**.
- Con Proxmox 8.4 (la única de la rama 8 que se admite) verás **una sola vez por conexión** el aviso: «La rama 8 de Proxmox ya
  no recibe actualizaciones de seguridad desde agosto de 2026. ProxLaunch sigue funcionando con la 8.4, pero conviene
  actualizar a la versión 9.» No impide trabajar. No aparece con Proxmox 9.
- Si ProxLaunch no puede saber si algún servidor del clúster es x86 o ARM64, lo avisa (ver
  [Servidores ARM64](#servidores-arm64-experimental)).
- **Reintentar**: si algún nodo de un clúster no respondió, ver [Un nodo que no responde](#un-nodo-que-no-responde).

---

## Crear una máquina en modo básico

El **modo básico** es el que ves la primera vez. Muestra lo imprescindible y usa valores seguros para el resto. Pasa el
ratón por encima de un campo, o pulsa su botón «?», para leer una ayuda corta. Con los valores por defecto,
normalmente solo necesitas escribir el **nombre**.

### Recorrido de la ventana

![Ventana de trabajo conectada a un servidor individual en modo básico, de arriba abajo: barra superior «Oficina · ana@pve!lab», «Proxmox VE 9.2» y «Servidor individual»; botón «Actualizar» y «1 nodo(s) encontrados»; grupos «Perfil de máquina» (Servidor pequeño — De fábrica), «Lote» (cantidad 1), «Origen del sistema», «General» (VMID 101, nombre srv-web-01), «Firmware», «Cómputo», «Discos» y «Red». A la derecha el panel «Resumen» con el botón «Crear máquina» y el panel «Progreso». Abajo la barra de estado «Conectado».](img/13-trabajo-individual-basico.png)

| Zona | Qué hay |
|---|---|
| **Barra superior** | La marca, el perfil y el usuario de la sesión (`Oficina · ana@pve!lab`), la versión («Proxmox VE 9.2», con « (forzada)» si la forzaste) y el tipo de sitio: «Servidor individual», «Clúster «demo» — 3 nodos» o «Topología desconocida (N nodos)». Con **Ignorar verificación SSL** añade «⚠ Conexión sin verificar». |
| **Actualizar** | Vuelve a leer nodos, almacenamientos y redes. A su lado: «1 nodo(s) encontrados.» |
| **Perfil de máquina** | Rellena el formulario con un hardware ya preparado. Ver [Perfiles de máquina](#perfiles-de-máquina). |
| **Lote** | La **Cantidad de máquinas**. Con 1 (valor inicial) no ves más. Ver [Lotes](#crear-varias-máquinas-de-una-vez-lotes). |
| **Origen del sistema** | De dónde sale el sistema operativo. Ver [Origen](#elegir-el-origen-del-sistema-operativo). |
| **General, Firmware, Cómputo, Discos, Red** | El formulario de la máquina (siguientes apartados). |
| **Resumen** | Lo que se va a crear, en lenguaje llano, y el botón **Crear máquina**. |
| **Progreso** | Las etapas de la creación (ver [Progreso](#entender-el-progreso-y-los-resultados)). |
| **Barra de estado** | «Sin conexión», «Conectado», «Perfil «X» aplicado», «Se importaron N máquinas desde «f»», etc. |

El formulario es más alto que una pantalla normal: en la aplicación se **desplaza** con la rueda del ratón (las
capturas de este manual lo muestran entero).

### General

| Campo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|
| **Número de máquina (VMID)** | Identifica la máquina en todo el servidor. | Entero. | El siguiente libre del servidor (101 en la captura). | 100 a 999 999 999. Al terminar de escribir se comprueba que esté libre: «El número N ya lo usa otra máquina. Prueba con M». |
| **Nombre** | Nombre de la máquina. | Letras sin acentos, números y guiones; sin guion al principio ni al final; sin guion bajo (`_`). Admite puntos entre partes (nombre DNS). | Vacío (marcador «por ejemplo srv-web-01»). | Hasta 253 caracteres; cada parte entre puntos, hasta 63. |
| **Nodo destino** | Dónde se crea. **Solo aparece en un clúster.** | **Automático** o **Manual** (más una lista de nodos). | Automático. | En Automático ProxLaunch elige el nodo con más memoria y espacio libres y lo dice: «Nodo elegido: pve1 (más memoria y espacio libres)». Los nodos apagados salen como «Sin conexión» y no se pueden elegir. |

Debajo de esos campos, el grupo **General** trae las **opciones de la máquina** (encender al terminar, arrancar con el
servidor, notas, etiquetas y pool; en avanzado, también el orden de arranque y la protección contra borrado). Todas
vienen en su valor por defecto, que equivale al comportamiento de siempre, salvo **Añadir notas de origen**. Se explican
una por una en [Opciones de la máquina](#opciones-de-la-máquina).

![Ventana de trabajo conectada al clúster «demo» con tres nodos: en el grupo General aparece la fila «Nodo destino» con las opciones «Automático» (marcada) y «Manual», y debajo «Nodo elegido: pve1 (más memoria y espacio libres)».](img/14-trabajo-cluster-nodo.png)

#### Un nodo que no responde

Si en un clúster un nodo no responde al leer el servidor, ProxLaunch sigue con los demás, lo marca «Sin conexión» y
muestra un aviso con el botón **Reintentar** (junto a **Actualizar**), que vuelve a leer **solo esos nodos**:

![Ventana de trabajo del clúster «demo» con el aviso «No se pudo leer el nodo pve3: aparece como «Sin conexión».» bajo el botón «Actualizar» y, a la derecha de la misma fila, el botón «Reintentar».](img/15-nodo-caido-reintentar.png)

### Firmware

| Campo | Modo | Para qué sirve | Valores | Defecto |
|---|---|---|---|---|
| **Tipo de arranque** | Básico | El programa con el que arranca la máquina. | **SeaBIOS (clásico)**: sirve para casi todo. **UEFI (OVMF)**: lo piden algunos sistemas, como Windows 11. | SeaBIOS (clásico). |
| **Almacenamiento de UEFI** | Avanzado, solo con UEFI | Dónde se guarda la configuración de UEFI. | «Automático (el del primer disco)» o un almacenamiento. | Automático. |
| **TPM 2.0** | Avanzado | Añade un módulo TPM virtual (Windows 11 lo exige). | Casilla. | Desmarcada (el asistente de sistema operativo la marca en Windows). |
| **Agente de QEMU** | Avanzado | Permite al servidor hablar con el sistema invitado. | Casilla. | Desmarcada (el asistente la marca en Windows). |

### Cómputo

| Campo | Modo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|---|
| **Sockets** | Básico | Procesadores virtuales «físicos». | Lista. | 1 | 1 a 4. |
| **Núcleos por socket** | Básico | Núcleos de cada socket. Debajo ves el total («2 procesadores virtuales en total»). | Entero. | 2 | 1 a 128. |
| **Tipo de CPU** | Avanzado | Qué procesador «ve» la máquina. | `x86-64-v2-AES`, `x86-64-v2`, `x86-64-v3`, `x86-64-v4`, `host`, `kvm64` y, desde la 0.9, el grupo **Personalizados del clúster** (ver [CPU personalizadas](#cpu-personalizadas)). | `x86-64-v2-AES` (en un servidor ARM64, `host`) | `host` rinde más pero impide mover la máquina entre nodos con procesadores diferentes (muestra un aviso). El valor por defecto es el mismo en todo ProxLaunch (formulario, perfiles de fábrica y nuevos). |
| **Memoria (GiB)** | Básico | Memoria RAM. | Número; admite decimales con coma o punto (`0,5` = 512 MiB). | 2 | Mínimo 16 MiB. |
| **Ballooning** | Avanzado | Deja que el servidor recupere memoria que la máquina no usa. | **Predeterminado de Proxmox**, **Activado**, **Desactivado**. | Predeterminado de Proxmox. | |
| **Memoria mínima (GiB)** | Avanzado, con Ballooning **Activado** | La memoria que la máquina conserva siempre. | Número. | 1 | Entre 16 MiB y la memoria total. |

### Discos

| Campo | Modo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|---|
| **Sin disco** | Básico | Crea la máquina sin ningún disco (útil si lo añadirás o importarás después). | Casilla. | Desmarcada; se fuerza si el servidor no tiene almacenamiento apto. | |
| **Controlador SCSI** | Avanzado | El controlador de los discos SCSI. | `virtio-scsi-single` o `virtio-scsi-pci`. | `virtio-scsi-single` | Es el mejor y el único controlador SCSI que permite **IO Thread** (los discos VirtIO lo admiten siempre). |
| **Disco** | Básico | Nombre del dispositivo, asignado solo: `scsi0`, `virtio0`, `sata0`, `ide0`… | (solo lectura) | `scsi0` | Máximos por tipo de conexión: **SCSI 31, VirtIO 16, SATA 6, IDE 4**. |
| **Almacenamiento** | Básico | Dónde se guarda el disco. | Los del nodo con «tipo y espacio libre», por ejemplo «datos (dir, 1024 GiB libres)». | El de más espacio libre. | Obligatorio. Los inactivos salen como «— Inactivo» y los que ya no existen como «x (no existe)». |
| **Tamaño (GiB)** | Básico | Tamaño del disco. | Entero. | 32 | **1 a 65 536 GiB.** |
| **Conexión (bus)** | Avanzado | Tipo de conexión del disco virtual. | SCSI (recomendado), VirtIO (muy rápido; algunos sistemas necesitan controladores), SATA e IDE (los más compatibles y lentos). | SCSI | |
| **Formato** | Avanzado | Cómo se guarda. **raw** ocupa todo el espacio y es el más rápido; **qcow2** crece según se usa y permite instantáneas. | Automático, raw, qcow2. | Automático. | qcow2 solo en almacenamientos de tipo directorio, NFS o CIFS; en los demás aparece desactivado como «(automático, raw)». |
| **Discard** | Avanzado | Avisa al almacenamiento de qué espacio ya no se usa para que lo recupere. | Casilla. | Marcada. | Se desactiva si el bus no lo admite. |
| **SSD** | Avanzado | Hace que el sistema vea el disco como de estado sólido. | Casilla. | Marcada. | No disponible con VirtIO. |
| **IO Thread** | Avanzado | Dedica un hilo propio al disco; mejora el rendimiento con mucha actividad. | Casilla. | Marcada. | Solo con VirtIO, o con SCSI y `virtio-scsi-single`. |
| **Quitar** | Básico | Quita ese disco. | Botón. | | Siempre queda uno, salvo que marques **Sin disco**. |
| **Agregar disco** | Básico | Añade otro disco. | Botón. | | Respeta el máximo por tipo de conexión. |

Los almacenamientos marcados como «VM Disk» (contenido `vm-vol`, que trae Proxmox 9.3) se ofrecen como destino de los discos
igual que los de «Disk image». Si eliges un ZFS **sin la opción `sparse`**, la lista lo marca en la nota («Sin sparse:
reserva todo el tamaño de cada disco») y el Resumen te avisa: ver [Discos thin y gruesos](#discos-thin-y-gruesos).

Debajo de la tabla pueden aparecer avisos: por ejemplo, si un almacenamiento «solo ocupa el espacio a medida que se
usa» y los discos suman más de lo libre. Con el origen **Vacía, sin sistema operativo** (el predeterminado), el
disco se crea **vacío**: ProxLaunch **no instala ningún sistema operativo**.

### Red

| Campo | Modo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|---|
| **Interfaz** | Básico | Nombre de la tarjeta, asignado solo: `net0`, `net1`… | (solo lectura) | `net0` | **Máximo 32 interfaces.** |
| **Red (bridge)** | Básico | El «conmutador virtual» al que se conecta (lo habitual es `vmbr0`). Desde la 0.8 también puede ser una [red virtual (VNet)](#redes-virtuales-sdn). | Los bridges del nodo y, si tu usuario puede usarlas, sus VNets. | `vmbr0` si existe; si no, el primero. Marcador «Elige una red». | Obligatorio. Los que ya no existen salen como «x (no existe)». Sin redes: «El nodo no tiene redes (bridges) disponibles» y no puedes crear. |
| **Tarjeta** | Avanzado | El tipo de tarjeta de red. | **VirtIO** (la más rápida) o **Intel E1000** (más compatible con sistemas antiguos). | VirtIO | |
| **VLAN** | Básico | Etiqueta de VLAN, si tu red la usa. | Entero o vacío. | Vacío («Sin VLAN»). | 1 a 4094. |
| **MTU** | Avanzado | Tamaño máximo de paquete de la tarjeta. Ver [MTU y límite de velocidad](#mtu-y-límite-de-velocidad-de-la-red). | **Heredar del bridge**, **Igual al bridge** o un número. | Heredar del bridge. | Número de 576 a 65520. Solo con tarjeta **VirtIO**. |
| **Límite (MB/s)** | Avanzado | Velocidad máxima de la tarjeta. | Número (admite decimales) o vacío («Sin límite»). | Vacío (sin límite). | Mayor que 0 y hasta 1 000 000 000. Vale con cualquier tarjeta. |
| **Quitar** / **Agregar interfaz** | Básico | Quita o añade una interfaz. | Botones. | | |

### Resumen y crear

A la derecha, el panel **Resumen** muestra lo que se va a crear: nombre, número, nodo, arranque, procesadores,
memoria, discos y redes, y debajo las [opciones de la máquina](#opciones-de-la-máquina): la línea **Notas de origen**
sale siempre, y el resto (**Notas**, **Encender al terminar**, **Arrancar con el servidor**, **Etiquetas**, **Pool**,
**Orden de arranque**, **Espera de arranque**, **Proteger contra borrado**) solo cuando difieren de su valor por defecto.

- Si algo está mal, el panel lo lista bajo «Para crear la máquina hay que corregir:», el botón **Crear máquina** queda
  desactivado y cada error aparece también junto a su campo:

![Ventana de trabajo con errores: el VMID «150», el nombre «Srv_web» y la memoria «abc» están rodeados en rojo con sus mensajes («El nombre solo puede tener letras sin acentos, números y guiones, y no puede empezar ni terminar con guion.», «La memoria debe ser de al menos 16 MiB.», «El número 150 ya lo usa otra máquina. Prueba con 151»); el selector de perfil muestra «(modificado)» y «Compatibilidad del perfil», y el panel Resumen lista los tres errores con el botón «Crear máquina» desactivado.](img/16-formulario-errores.png)

- Si un valor oculto del modo avanzado no es el predeterminado, el resumen lo muestra bajo «Opciones avanzadas que se
  aplicarán (ocultas en modo básico)». Nada se aplica a escondidas.
- Pueden aparecer avisos que **no** bloquean: por ejemplo, si pides más núcleos o memoria de los que tiene el nodo.
- La sección **Ocupación de los discos** dice, disco por disco, si ocupará solo lo que se escriba (thin) o todo su tamaño.
  Si algún disco nace en un ZFS sin `sparse`, hay que marcar una casilla para poder crear (ver
  [Discos thin y gruesos](#discos-thin-y-gruesos)).
- Con la **Cantidad de máquinas** en 2 o más, el botón pasa a llamarse **Ver resumen** (ver [Lotes](#crear-varias-máquinas-de-una-vez-lotes)).
- Cuando todo esté bien, pulsa **Crear máquina**. La máquina se crea **detenida**, salvo que hayas marcado **Encender al
  terminar**.

---

## Modo avanzado

Cámbialo en **Ajustes > Modo > Avanzado** (ver [Menús y ajustes](#menús-y-ajustes)). Al cambiar no pierdes lo que ya
escribiste, y ProxLaunch recuerda tu elección. Al volver a **Básico**, las opciones que cambiaste se **conservan**
(solo se ocultan) y el resumen te las sigue mostrando.

![Ventana de trabajo en modo avanzado con el origen «Vacía»: en Firmware aparecen «Tipo de arranque» UEFI (OVMF), «Almacenamiento de UEFI», «TPM 2.0» y «Agente de QEMU» marcados; en Cómputo, 2 sockets, 4 núcleos, tipo de CPU x86-64-v3, memoria 8 GiB, Ballooning «Activado» y «Memoria mínima (GiB)» 2; en Discos, «Controlador SCSI» y dos discos con las columnas de conexión, formato, Discard, SSD e IO Thread; en Red, dos interfaces con tarjeta y VLAN. En el grupo Lote aparece «Etiquetar las máquinas» y en Perfil de máquina el botón «Administrar perfiles...».](img/21-avanzado-formulario.png)

Lo que añade el modo avanzado está en las tablas de la sección anterior (columna **Modo** = Avanzado). Además:

- **Opciones de la máquina:** **Orden de arranque**, **Espera (s)** y **Proteger contra borrado** en el grupo
  **General**, y las columnas **MTU** y **Límite (MB/s)** en la tabla de red
  ([Opciones de la máquina](#opciones-de-la-máquina)).
- **Perfil de máquina:** el botón **Administrar perfiles...** y el menú **Perfiles > Administrar perfiles…**
  ([Perfiles](#perfiles-de-máquina)).
- **Lote:** separador, número inicial, relleno, VMID inicial, nodos elegidos, reparto y **Etiquetar las máquinas**
  ([Lotes](#crear-varias-máquinas-de-una-vez-lotes)).
- **Origen:** **Tipo de copia**, **Guardar la copia en**, procesadores (sockets) y tipo de CPU al clonar, y la casilla
  **Disco compatible (SATA)** ([Origen](#elegir-el-origen-del-sistema-operativo)).
- **Conexión:** **Ignorar verificación SSL**, **Forzar compatibilidad con la versión...**, listas de almacenamientos
  recordados y **Reemplazar la huella guardada**.
- **CSV:** las listas **Codificación** y **Separador** siempre visibles ([CSV](#importar-máquinas-desde-un-csv)).
- **Descargas:** la casilla **Comprobar el certificado del servidor web (recomendado)**
  ([Transferencias](#descargar-un-archivo-en-el-servidor)).

### Discos y red en detalle

La tabla de discos del modo avanzado muestra todas las columnas. Las casillas que no se pueden usar en una
combinación se **desactivan**, y al pasar el ratón ves el motivo. En la captura, el disco `virtio0` tiene **SSD**
desactivado (no se admite con VirtIO) y el disco `sata0` tiene **IO Thread** desactivado (necesita VirtIO o SCSI con
`virtio-scsi-single`):

![Tabla de discos con las columnas Disco, Almacenamiento, Tamaño (GiB), Conexión (bus), Formato, Discard, SSD e IO Thread, y dos filas: virtio0 en local-lvm de 32 GiB con SSD sin marcar, y sata0 en datos de 100 GiB con IO Thread sin marcar; debajo, los botones «Quitar» y «Agregar disco».](img/22-avanzado-discos.png)

La tabla de red añade la **Tarjeta** y la **VLAN** de cada interfaz:

![Tabla de redes con las columnas Interfaz, Red (bridge), Tarjeta y VLAN: net0 en vmbr0 con VirtIO y sin VLAN, y net1 en vmbr1 con VirtIO y VLAN 120; debajo, «Agregar interfaz».](img/23-avanzado-red.png)

Si vuelves a modo básico, ProxLaunch vuelve a verificar siempre por huella, aunque el perfil de conexión tuviera
«Ignorar verificación SSL» activo.

### Cambiar el tema

**Ajustes > Tema** ofrece **Automático** (valor inicial: sigue el tema claro u oscuro de tu sistema, en vivo),
**Oscuro** y **Claro**. Si la detección falla (es frecuente en Linux), se usa el oscuro; elige a mano si lo necesitas.
El tema se recuerda entre sesiones.

![La misma ventana de trabajo del servidor individual en tema oscuro: fondo gris muy oscuro, textos claros y el mismo formulario y panel Resumen de la captura del modo básico.](img/24-tema-oscuro.png)

---

## Opciones de la máquina

Desde la versión 0.6, además del hardware, puedes decidir **cómo queda la máquina** al terminar de crearse: si se
enciende, si arranca con el servidor, qué notas y etiquetas lleva, en qué pool está, si está protegida contra borrado y
cómo se comporta su red (MTU y límite de velocidad). Estas opciones aparecen en el grupo **General** (y las de red, en la
tabla **Red**) y funcionan igual en una máquina suelta, en un [lote](#opciones-de-la-máquina-en-un-lote), en un
[CSV](#columnas-del-csv) y en un [lote guardado](#guardar-y-abrir-lotes).

Todas vienen con un valor por defecto que **reproduce el comportamiento de siempre** (la máquina se crea detenida, sin
notas propias, sin etiquetas extra, sin pool y sin protección), con una excepción: **Añadir notas de origen** viene
marcada.

En modo básico ves las que cambian lo que más se usa; el modo avanzado añade el orden de arranque, la protección y las
columnas de red. Con el modo básico, lo que hayas fijado en avanzado se sigue aplicando y el resumen lo lista bajo
«Opciones avanzadas que se aplicarán (ocultas en modo básico)».

![Ventana de trabajo en modo básico con todas las opciones de la máquina fijadas: en General, «Encender al terminar», «Arrancar con el servidor», «Añadir notas de origen» e «Incluir mi usuario en las notas» marcadas (con el aviso «Cualquiera con acceso a la máquina en Proxmox podrá ver tu usuario.»), el campo «Notas» con «Servidor web del equipo de ejemplo», «Etiquetas» con «web, produccion» y «Pool» con «produccion». En Red solo se ven la interfaz, el bridge y la VLAN. A la derecha, el panel Resumen con las líneas «Notas de origen: sí, con tu usuario», «Notas», «Encender al terminar», «Arrancar con el servidor», «Etiquetas», «Pool» y, bajo «Opciones avanzadas que se aplicarán (ocultas en modo básico)», el orden y la espera de arranque, la protección y el MTU y el límite de las dos redes.](img/61-opciones-general.png)

*Modo básico. Lo que se fijó en modo avanzado sigue aplicándose y el resumen lo muestra.*

![La misma ventana en modo avanzado: bajo «Pool» aparecen «Orden de arranque» (2), «Espera (s)» (30) y «Proteger contra borrado» (marcada), y la tabla de red añade las columnas «MTU» y «Límite (MB/s)»: net0 con MTU 1500 y límite 100, net1 con MTU «Igual al bridge» y límite 12.5. El grupo Lote muestra «Etiquetar las máquinas».](img/62-opciones-avanzadas.png)

*Modo avanzado: todas las opciones visibles.*

### Resumen de las opciones

| Opción | Modo | Defecto | Qué hace en Proxmox | Privilegio | ¿La guarda un perfil? | Columna CSV |
|---|---|---|---|---|---|---|
| **Encender al terminar** | Básico | Desmarcada | Enciende la máquina al final, con una orden aparte. | `VM.PowerMgmt` en `/vms` (**opcional**) | No | `encender` |
| **Arrancar con el servidor** | Básico | Desmarcada | `onboot=1`: se enciende sola cuando arranca el servidor. | `VM.Config.Options` | **Sí** | `arranque_auto` |
| **Orden de arranque** | Avanzado | Vacío | Parte `order` de `startup`. | `VM.Config.Options` | No | — |
| **Espera (s)** | Avanzado | Vacío | Parte `up` de `startup`. | `VM.Config.Options` | No | — |
| **Añadir notas de origen** | Básico | **Marcada** | Escribe un bloque con la versión, la fecha, el lote y el perfil en las notas (`description`). | `VM.Config.Options` (no en clones) | No | — (usa el formulario) |
| **Incluir mi usuario en las notas** | Básico | Desmarcada | Añade tu usuario al bloque anterior. | Igual que las notas | No | — (usa el formulario) |
| **Notas** | Básico | Vacío | Tu texto, en las notas de la máquina. | Igual que las notas | No | `notas` |
| **Etiquetas** | Básico | Vacío | Tus etiquetas, además de `proxlaunch` y `lote-…`. | `VM.Config.Options` | No | `etiquetas` |
| **Pool** | Básico | Ninguno | Crea la máquina dentro de un pool existente. | `VM.Allocate` (rol); `Pool.Audit` (**opcional**) para ver la lista | No | `pool` |
| **Proteger contra borrado** | Avanzado | Desmarcada | `protection=1`: Proxmox no deja eliminarla. | `VM.Config.Options` | No | `proteger` |
| **MTU** (por tarjeta) | Avanzado | Heredar del bridge | `mtu` en la tarjeta. Solo VirtIO. | `VM.Config.Network` | **Sí** | `mtu` (tarjeta 1) |
| **Límite (MB/s)** (por tarjeta) | Avanzado | Sin límite | `rate` en la tarjeta. | `VM.Config.Network` | **Sí** | `limite_red` (tarjeta 1) |

«Un perfil» guarda solo el hardware (y, de las opciones, las dos marcadas con **Sí**); ver
[Perfiles de máquina](#perfiles-de-máquina). Ninguna de las opciones nuevas depende de la versión de Proxmox: funcionan
de la 8.4 a la 9.3.

### Cuando una opción está desactivada

Si a tu usuario le falta el privilegio que una opción necesita, esa opción **no se oculta: queda desactivada** y debajo
se explica qué privilegio falta y en qué ruta. Si ya tenía un valor (por ejemplo, de un lote guardado), vuelve a su valor
por defecto y ProxLaunch lo dice: «Se restableció «Encender al terminar» a su valor por defecto.»

![Ventana de trabajo en modo básico con un usuario sin los privilegios opcionales: «Encender al terminar» desmarcada y desactivada, con el aviso ««Encender al terminar» no está disponible: tu usuario no tiene el privilegio VM.PowerMgmt en «/vms». Pídeselo a tu administrador.»; «Arrancar con el servidor» y «Añadir notas de origen» disponibles, y «Pool» desactivado en «Ninguno» con el aviso «No puedes ver la lista de pools: falta el privilegio Pool.Audit en «/pool». Eso no significa que no existan pools; pídeselo a tu administrador.» El Resumen solo muestra «Notas de origen: sí».](img/63-opciones-deshabilitadas.png)

Si ProxLaunch no consigue leer tus permisos, no desactiva nada: Proxmox decide al crear. Un privilegio concedido solo en
una máquina concreta (`/vms/<número>`) no basta para habilitar **Encender al terminar**, porque el número todavía no existe
al rellenar el formulario (ver [Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol)).

### Encender al terminar y arrancar con el servidor

**Encender al terminar** (defecto: desmarcada). Cuando la máquina termina de crearse **y de ajustarse** (por ejemplo,
cuando ya se ampliaron los discos), ProxLaunch envía una orden de encendido. Es siempre lo **último** que hace con la
máquina; la petición de creación nunca lleva el encendido. Necesita el privilegio opcional `VM.PowerMgmt` en `/vms`.

- Si la orden de encendido **falla**, la máquina queda **creada y apagada**, se marca como «Lista, con avisos» con el
  texto «Se creó, pero no se pudo encender. Enciéndela desde Proxmox si la necesitas.» y el lote **sigue** con las demás
  máquinas. Un fallo al encender nunca pausa el lote ni deshace nada.
- Si a la máquina le quedan **ajustes por aplicar**, o si se confirmó su creación después (con **Comprobar ahora**), **no se
  enciende** y el aviso dice: «No se encendió: quedaron ajustes por aplicar o su creación se confirmó después (al
  comprobarla). Revisa la máquina y, si hace falta, enciéndela desde Proxmox.»
- Mientras se enciende, la tabla del lote muestra «Ajustando la máquina».
- Los perfiles **no** guardan esta casilla: cada vez decides tú.

Ejemplo: para dejar listos 10 servidores web ya encendidos, marca **Encender al terminar** antes de **Ver resumen**; en la
[simulación](#simulación) verás al final de cada máquina la orden `POST …/status/start`.

**Arrancar con el servidor** (defecto: desmarcada). Hace que la máquina se encienda sola cada vez que arranca el servidor
Proxmox (`onboot=1`). Necesita `VM.Config.Options` (ya está en el rol). Con la casilla desmarcada no se envía nada. Un
perfil de máquina sí guarda esta casilla. En un clon se aplica en el ajuste posterior a la copia; si ese ajuste falla,
la máquina existe y ves «Se creó, pero falta aplicar el arranque con el servidor. Puedes reintentar los ajustes.»
(botón **Reintentar ajustes**).

**Orden de arranque** y **Espera (s)** (modo avanzado, defecto: vacíos). Fijan el orden y el retraso con que Proxmox
arranca las máquinas cuando arranca el servidor (`startup=order=N,up=S`). Son números enteros de 0 en adelante; un campo
vacío omite su parte y, con los dos vacíos, no se envía nada. Ejemplo: bases de datos con orden `1` y espera `60`, y
servidores de aplicación con orden `2`: primero arrancan las bases y, tras 60 segundos, las aplicaciones. Se pueden fijar
aunque **Arrancar con el servidor** esté desmarcada (ProxLaunch las envía igualmente y el resumen las muestra). Un valor
no válido da «El orden de arranque debe ser un número entero de 0 o más.» (o «La espera de arranque…»). Necesitan
`VM.Config.Options`.

### Notas de la máquina

Las notas son el texto que Proxmox muestra en la ficha de la máquina (su «descripción»). Hay tres controles:

| Control | Defecto | Qué hace |
|---|---|---|
| **Añadir notas de origen** | **Marcada** | Escribe un bloque automático que dice que la máquina la creó ProxLaunch. |
| **Incluir mi usuario en las notas** | Desmarcada | Añade tu usuario al bloque. Solo se puede marcar si **Añadir notas de origen** lo está. Aviso: «Cualquiera con acceso a la máquina en Proxmox podrá ver tu usuario.» |
| **Notas** | Vacío (marcador «Texto libre para la descripción de la máquina (opcional)») | Tu propio texto, de varias líneas. |

El bloque automático tiene este aspecto (las líneas sin dato se omiten; el perfil sale si usaste uno y el usuario solo si
marcaste la casilla):

```text
Creada con ProxLaunch 0.6.0

- Fecha: 2026-11-21T21:49:20+00:00
- Lote: a1b2c3d4
- Perfil: Servidor pequeño
- Usuario: ana@pve
```

La fecha va en formato ISO 8601, con segundos y zona horaria. El usuario es solo `usuario@realm`: nunca el secreto del
token ni el nombre del token. Los valores del bloque se escriben «escapados» para que un nombre de perfil con signos de
Markdown no se interprete como formato. Tu texto libre va **debajo** del bloque, separado por una línea en blanco; si
desmarcas **Añadir notas de origen**, solo va tu texto, y si además dejas **Notas** vacío no se envía nada.

Cosas que conviene saber:

- **Markdown.** Proxmox muestra las notas con formato Markdown. Tu texto libre se envía **tal cual**, sin escapar: si
  incluye enlaces o código HTML, el resumen del lote avisa: «Aviso: las notas contienen enlaces o código HTML. Revisa
  que sean de confianza antes de crear.»
- **Saltos de línea y caracteres.** Se envían solo saltos de línea simples. Los caracteres de control (salvo el salto de
  línea y el tabulador) y los de dirección de texto se **eliminan** con un aviso: «Las notas tienen caracteres de control
  (no imprimibles): se eliminarán al crear.» Los espacios y líneas en blanco **del final** no se conservan.
- **Un `%` seguido de dos cifras** (por ejemplo `%41`) se altera con un carácter invisible en servidores Proxmox
  anteriores a 8.3 (y cuando no se conoce la versión), porque esas versiones lo leen como un código de dirección web y
  corrompen el texto.
- **Límite.** Proxmox admite **8192 caracteres**. ProxLaunch cuenta el total (el bloque automático, tu texto y, en un
  clon, las notas de la plantilla): desde **7500** avisa («Las notas ocupan N de los 8192 caracteres que admite Proxmox:
  queda poco espacio.») y por encima de **8192** **bloquea** («Las notas ocupan N caracteres y Proxmox admite 8192:
  sobran M. Acórtalas.»). ProxLaunch cuenta **caracteres**; *no verificado:* si Proxmox 8.x cuenta caracteres o bytes. Con
  textos con acentos, `ñ` o emoji en esa versión podría rechazar notas que ProxLaunch da por buenas; en ese caso verás «Las
  notas superan los 8192 caracteres que admite Proxmox. Acórtalas y vuelve a intentarlo.»
- **Si el texto parece una credencial** (por ejemplo `usuario@realm!nombre=secreto`), ProxLaunch no lo guarda en lotes ni
  acepta esa celda en un CSV (ver [Seguridad de los archivos](#seguridad-de-los-archivos-csv)).
- **Clones.** Al copiar una plantilla, tus notas se añaden **debajo** de las notas de la plantilla, separadas por una
  línea en blanco; nunca las reemplazan. Si ProxLaunch no puede leer las notas de la plantilla, **no añade las suyas**
  para no pisarlas y avisa: «No se añadieron las notas de origen: no se pudo leer la descripción de la plantilla y así no
  se pisan sus notas.» Con **Añadir notas de origen** desmarcada y **Notas** vacío no se envía nada y Proxmox conserva las de
  la plantilla. En un clon las notas no necesitan `VM.Config.Options`.
- **Perfiles.** Un perfil no guarda las notas ni las casillas. Un lote guardado sí guarda las tres cosas.

Ejemplo: con **Notas** = `Servidor web del equipo de ejemplo` y las dos casillas marcadas, la descripción que recibe
Proxmox es el bloque anterior, una línea en blanco y esa frase. Es lo que enseña la [simulación](#simulación)
(captura 65).

### Etiquetas propias y política del centro de datos

El campo **Etiquetas** (defecto: vacío; marcador «por ejemplo web, produccion») te deja añadir tus propias
[etiquetas](#etiquetas-qué-son-y-para-qué-sirven). Se **suman** a las que ProxLaunch ya pone (`proxlaunch` y
`lote-<código>`): `tags` queda, por ejemplo, `proxlaunch;lote-a1b2c3d4;web;produccion` (primero las de ProxLaunch, después las
tuyas, sin repetir). Si desmarcas **Etiquetar las máquinas** (modo avanzado), solo se quitan las de ProxLaunch; las tuyas se
mantienen. Necesitan `VM.Config.Options`.

- **Cómo escribirlas.** Separadas por comas (también se acepta `;`); los espacios alrededor y las repetidas se quitan.
  Solo minúsculas, números, `_`, `-`, `+` y `.`, hasta 128 caracteres, empezando por una letra minúscula, un número o `_`.
  Una mayúscula **no se corrige sola**: se rechaza con «La etiqueta «Web» no es válida: usa minúsculas, números, «_», «-»,
  «+» y «.», sin espacios, y empieza por una letra, un número o «_» (máximo 128 caracteres).»
- **Perfiles.** Un perfil no guarda las etiquetas.
- **Clones.** Las etiquetas se aplican después de copiar la plantilla.

**La política del centro de datos.** En Proxmox, el administrador puede limitar qué etiquetas pueden poner los usuarios
(**Datacenter → Opciones → Etiquetas**). ProxLaunch lee esa configuración antes de crear (necesita `Sys.Audit` en `/`) y
comprueba **todas** las etiquetas que va a enviar: `proxlaunch`, `lote-…` y las tuyas. Esto también vale cuando no
escribes etiquetas propias. Un usuario con `Sys.Modify` en `/` (el rol Administrator) no tiene restricciones.

| Política del centro de datos | Qué se rechaza |
|---|---|
| Libre (la predeterminada, o sin configurar) | Solo las etiquetas **registradas** (`registered-tags`). |
| Ninguna (`none`) | Todas. |
| Lista (`list`) | Las que no estén en la lista de etiquetas permitidas a usuarios (`user-allow-list`) ni entre las ya existentes. |
| Existentes (`existing`) | Las que no existan ya en el centro de datos. |

Si alguna etiqueta no está permitida, la validación previa **bloquea** la creación (aparece como error en el resumen, el
botón **Crear** queda desactivado y **no se envía nada a Proxmox**) y el mensaje dice cuál autorizar:

- «La etiqueta «x» está registrada en el centro de datos y tu usuario no puede aplicarla (hace falta Sys.Modify en «/»).
  Pídele a tu administrador que la aplique o que la quite del registro.»
- «El centro de datos no deja a tu usuario poner etiquetas (política «none») y esta máquina llevaría «x». Pídele a tu
  administrador que la autorice.»
- «Tu administrador no ha autorizado la etiqueta «x». Pídele que la añada a las etiquetas permitidas del centro de datos.»

Detalles de la comprobación:

- **Comparación exacta.** ProxLaunch compara con las listas del centro de datos de forma exacta, **distinguiendo
  mayúsculas y minúsculas**: no se puede verificar cómo compara Proxmox, y así nunca deja pasar algo que Proxmox
  rechazaría.
- **En un clon** solo se evalúan las etiquetas **que añades** respecto a las que ya tiene la plantilla.
- **Con permisos desconocidos.** Si ProxLaunch no puede saber si tienes `Sys.Modify`, el rechazo pasa a ser solo un
  **aviso** (se añade «No se pudieron leer tus permisos, así que quizá Proxmox sí la acepte.») y no bloquea.
- **Si tu usuario no tiene `Sys.Audit` en `/`**, Proxmox solo le enseña parte de la política y ProxLaunch no puede fiarse
  de ella: avisa por cada etiqueta, sin bloquear, con «No se pudo leer la política de etiquetas porque tu usuario no tiene
  Sys.Audit en «/». Quizá Proxmox rechace la etiqueta «…»; si lo hace, las máquinas se crearán sin ella y el lote no
  aparecerá en «Lotes en el servidor».» Si quieres poder deshacer el lote desde la app, pide `Sys.Audit` en `/` o que el
  administrador permita las etiquetas `lote-…` y `proxlaunch`.
- **Si no se puede leer la política** por otro motivo, solo avisa: «No se pudo leer la política de etiquetas
  del centro de datos, así que no se pudo comprobar si tus etiquetas están permitidas. Si Proxmox las rechaza, la máquina
  no se creará.»
- **En un lote por filas**, una etiqueta no permitida sale **una sola vez**, con la lista de filas afectadas.
- Si, aun así, Proxmox acepta la orden pero la tarea falla por una etiqueta, el lote se **pausa** como siempre
  («Seguir sin etiquetas»; ver [Pausas](#pausas-el-lote-se-detiene-y-te-pregunta)).

Qué hace el administrador: en **Datacenter → Opciones → Etiquetas** añade las etiquetas necesarias a la lista de etiquetas
permitidas a usuarios (`user-allow-list`) o, si estaban registradas (`registered-tags`), las aplica él o las quita del
registro. No hace falta darle `Sys.Modify` a ProxLaunch.

### Pool

Un **pool** de Proxmox agrupa máquinas, almacenamientos y otros recursos (por ejemplo, para repartir permisos por
departamento). La lista **Pool** (defecto: **Ninguno**, que no envía nada) te deja crear la máquina directamente dentro de
uno.

- Solo muestra los pools que **ya existen**: ProxLaunch no crea pools. Se admiten pools **anidados** (`padre/hijo`, hasta
  tres niveles). El nombre admite letras, números, `_`, `-` y `/`; si no, ves «El nombre del pool no es válido: usa letras,
  números, «_» y «-», y «/» para separar pools anidados (hasta 3 niveles).»
- **Qué privilegio hace falta.** Para **ver** la lista, `Pool.Audit` en `/pool` (opcional). Para **crear** en un pool no hace
  falta nada nuevo: basta `VM.Allocate` en la máquina (`/vms/<número>`) **o** en el pool (`/pool/<id>`). Si no lo tienes en
  ninguna de las dos rutas, la validación lo bloquea: «Para crear la máquina en el pool «x» falta el privilegio VM.Allocate en
  «/vms» o en «/pool/x».» `Pool.Allocate` no se pide nunca.
- **Estados de la lista:** con `Pool.Audit` y pools, aparecen **Ninguno** y los pools; con `Pool.Audit` pero sin pools,
  solo **Ninguno** y «No hay pools en este servidor.»; sin `Pool.Audit`, la lista está **desactivada** con «No puedes ver la
  lista de pools: falta el privilegio Pool.Audit en «/pool». Eso no significa que no existan pools; pídeselo a tu
  administrador.» (captura 63) —sin ese permiso Proxmox devuelve la lista vacía sin avisar, y por eso ProxLaunch usa tus
  permisos para distinguir ambos casos—; si no sabe si tienes el permiso, avisa «No sabemos si puedes ver la lista de
  pools…» pero deja elegir; y si falla la lectura, la lista queda desactivada con «No se pudo leer la lista de pools del
  servidor. Inténtalo de nuevo.»
- **Un pool que no existe.** Si un lote guardado o un CSV nombra un pool que este servidor no tiene, el formulario lo
  muestra como «x (no existe)» y la validación **bloquea**: «El pool «x» no existe en este servidor.» Si no se puede
  comprobar (no puedes ver la lista), solo avisa («No se pudo comprobar que el pool «x» exista…») y Proxmox decide al crear
  («El pool «x» no existe en Proxmox. No se creó la máquina.»). Al **cambiar de servidor**, un pool que el nuevo servidor no
  tiene vuelve a **Ninguno** con el aviso «Se restableció «Pool» a su valor por defecto. El servidor no tiene el pool «x».»
- **Clones y Deshacer.** En un clon, el pool va en la propia orden de copia. Al deshacer, la máquina sale sola del pool al
  borrarse.
- Un perfil no guarda el pool.

Ejemplo: elige `produccion` para que las 10 máquinas del lote queden en ese pool y hereden sus permisos.

### Proteger contra borrado

**Proteger contra borrado** (modo avanzado, defecto: desmarcada) crea la máquina con la protección activada
(`protection=1`): Proxmox **no deja eliminarla** hasta que alguien quite la protección. Útil para servidores de producción.
Necesita `VM.Config.Options`. En un clon se aplica en el ajuste posterior a la copia. Un perfil no la guarda.

**Efecto en Deshacer.** Una máquina protegida no se puede deshacer sin más: ver
[Deshacer](#deshacer) (con confirmación expresa se le quita la protección y se elimina).

### MTU y límite de velocidad de la red

En modo avanzado, cada tarjeta de la tabla **Red** tiene dos campos más (ver la captura 62). Necesitan `VM.Config.Network`
(ya está en el rol).

| Campo | Defecto | Valores | Efecto |
|---|---|---|---|
| **MTU** | **Heredar del bridge** | **Heredar del bridge** (no se envía), **Igual al bridge** (`mtu=1`) o un número de **576 a 65520** (se puede escribir) | Fija el tamaño máximo de paquete de la tarjeta. |
| **Límite (MB/s)** | Vacío («Sin límite») | Número mayor que 0 y hasta 1 000 000 000; admite decimales (`12.5`) | Limita la velocidad de la tarjeta (`rate`). |

- **El MTU solo vale con una tarjeta VirtIO.** Con otro modelo (por ejemplo Intel E1000) el campo queda desactivado y, si
  cambias de VirtIO a otro modelo, vuelve a **Heredar del bridge**: «El MTU solo se aplica a tarjetas VirtIO: con otra
  tarjeta queda en «Heredar».» Un valor fuera de rango da «El MTU de la tarjeta 1 debe ser «Igual al bridge» o un número entre
  576 y 65520.» El límite sí se admite con cualquier tarjeta; uno no válido da «El límite de velocidad de la tarjeta 1 debe
  ser un número mayor que 0 y no superior a 1 000 000 000 (en MB/s).»
- **Resultado.** Con MTU 1500 y límite 100 en la primera tarjeta, la tarjeta se envía como
  `virtio,bridge=vmbr0,mtu=1500,rate=100`. El resumen lo lista como «Red 1: MTU 1500» y «Red 1: límite 100 MB/s».
- **Clones.** La red se copia de la plantilla: estas dos opciones no se aplican.
- **Perfiles y CSV.** Un perfil **sí** guarda MTU y límite de cada tarjeta. En un CSV, `mtu` y `limite_red` se aplican a la
  **primera** tarjeta.

### Opciones de la máquina en un lote

En un [lote](#crear-varias-máquinas-de-una-vez-lotes) todas las máquinas reciben **las mismas opciones**, las del
formulario. En un [CSV](#columnas-del-csv) cada fila puede fijar las suyas con las columnas `encender`, `arranque_auto`,
`notas`, `etiquetas`, `pool`, `proteger`, `mtu` y `limite_red`; una celda vacía usa lo que tenga marcado el formulario al
importar. Las casillas de **Añadir notas de origen** y **Incluir mi usuario en las notas** valen para todo el lote: no
tienen columna.

![Resumen del lote «Vas a crear 5 máquinas»: tabla de srv-web-01 a srv-web-05, los totales y el espacio, y debajo las líneas «Notas de origen: sí, con tu usuario», «Notas: Servidor web del equipo de ejemplo (34 caracteres)», «Encender al terminar: sí», «Arrancar con el servidor: sí», «Etiquetas: web, produccion», «Pool: produccion», «Orden de arranque: 2», «Espera de arranque: 30 s» y «Proteger contra borrado: sí», seguidas del reparto y los botones «Volver al formulario», «Copiar resumen», «Simular» y «Crear 5 máquinas».](img/64-lote-resumen-opciones.png)

El resumen del lote lista las opciones que no están en su valor por defecto (**Notas de origen** sale siempre), con la
longitud de las notas entre paréntesis. En un [lote por filas](#lote-por-filas), si las filas no coinciden, la línea dice
«varía según la fila» (por ejemplo, «Etiquetas: varía según la fila») o «sí en N de M máquinas» (por ejemplo, «Encender al
terminar: sí en 2 de 5 máquinas»).

## Elegir el origen del sistema operativo

Arriba del formulario, en el grupo **Origen del sistema**, aparece la pregunta **¿Cómo quieres crear la máquina?**
con cuatro opciones. ProxLaunch **no enciende** la máquina en ninguna de ellas: la crea detenida y, si instalas desde
un ISO, tú terminas la instalación desde la consola de Proxmox.

![Grupo «Origen del sistema» con las cuatro opciones: «Vacía, sin sistema operativo» (marcada), «Instalar desde un archivo ISO», «Usar un disco existente (qcow2, vmdk, raw)» y «Copiar una plantilla de Proxmox», esta última desactivada con el motivo «Falta el permiso VM.Clone en «/vms/9000» para clonar la plantilla. Pídeselo a tu administrador.»; debajo, el botón «¿Por qué no puedo usar alguna opción?» y la nota «La máquina se crea con un disco vacío y sin sistema operativo. Instálalo después desde la consola de Proxmox.»](img/25-origen-selector-capacidades.png)

### Las cuatro opciones

| Opción | Cuándo usarla | Qué eliges después | Qué necesita el servidor |
|---|---|---|---|
| **Vacía, sin sistema operativo** (defecto) | La de siempre: «La máquina se crea con un disco vacío y sin sistema operativo. Instálalo después desde la consola de Proxmox.» | Nada. | Nada especial. |
| **Instalar desde un archivo ISO** | Quieres instalar un sistema desde cero. La máquina arranca desde el ISO. | **Elegir ISO…** y el **Sistema operativo**. | Un almacenamiento con contenido ISO; permiso `VM.Config.Disk` para fijar el orden de arranque. |
| **Usar un disco existente (qcow2, vmdk, raw)** | Ya tienes un disco con el sistema instalado. | **Elegir disco…** y, si quieres, **Ampliar el disco a**. | Proxmox 8.4 o superior y un almacenamiento de tipo directorio, NFS o CIFS con contenido «Import». |
| **Copiar una plantilla de Proxmox** | Tu administrador dejó una máquina ya instalada como modelo y quieres copias. | **Elegir plantilla…** y los **Ajustes de la copia (opcional)**. | Permiso `VM.Clone` sobre la plantilla. |

- Una opción que no se puede usar **no se oculta**: aparece desactivada con el motivo escrito debajo (como en la
  captura). Sin conexión, las tres últimas dicen «Conéctate a un servidor para ver si esta opción está disponible.»
- Si ya elegiste un archivo o una plantilla y cambias de opción, ProxLaunch pregunta (**Cambiar la forma de crear la
  máquina**): «Si cambias, se pierde lo que elegiste: …». Elige **Cambiar** o **Cancelar**.
- Mientras corre un lote o una creación, el selector queda bloqueado.

#### ¿Por qué no puedo usar alguna opción?

Ese botón (o **Ayuda > Qué puedo hacer en este servidor…**) abre una tabla con las cosas que ProxLaunch puede
hacer (nueve de siempre, desde la 0.8 cinco más y desde la 0.9 tres más; ver la tabla de abajo), si están disponibles en *tu* servidor y por qué
no:

![Ventana «Qué puedo hacer en este servidor»: versión «Proxmox VE 9.2 · nodo pve», tabla con las columnas «Qué quieres hacer», «Estado» y «Por qué» y nueve filas (usar un ISO y importar un disco disponibles; subir y descargar ISO, subir y descargar imagen de disco, clonar, fijar el orden de arranque y ampliar el disco no disponibles, cada una con el permiso que falta), el texto «Qué pedirle a tu administrador» y los botones «Copiar texto para el administrador» y «Cerrar».](img/37-capacidades-servidor.png)

| Elemento | Qué hace |
|---|---|
| Tabla | Una fila por vía: usar un ISO, subir un ISO, descargar un ISO desde una dirección web, importar un disco del servidor, subir una imagen de disco, descargar una imagen de disco, clonar una plantilla, fijar el orden de arranque y ampliar el disco. **Estado**: «Disponible», «Con aviso» o «No disponible». |
| Filas de la versión 0.8 | **Ver y deshacer mis lotes en el servidor** (necesita `VM.Audit`), **Usar redes virtuales (SDN)** (necesita `SDN.Use` fuera de la zona `localnetwork`), **Activar el firewall de las máquinas** y **Cambiar la red de las copias** (las dos, `VM.Config.Network` en `/vms`) y **Saber si el firewall general está encendido** (`Sys.Audit` en `/`; sin él solo pierdes un aviso). **Estado** de estas filas: «Sí», «No» o «No se pudo comprobar» (cuando ProxLaunch no puede leer tus permisos: puedes intentarlo y, si falta alguno, te dirá cuál). Con la fila de redes virtuales en «No», la explicación lleva el comando `pveum acl modify …` para tu administrador. |
| Filas de la versión 0.9 | **Saber si un servidor es ARM** (en 8.4 a 9.1 necesita `Sys.Audit`; sin él ProxLaunch trata el servidor como x86), **Usar tarjetas PCI y USB del clúster** (necesita `Mapping.Use` en un mapeo) y **Usar modelos de CPU personalizados** (`Sys.Audit` en `/nodes` en Proxmox 8.4 a 9.1; `Mapping.Use` en `/mapping/cpu/<modelo>` en 9.2). **Estado:** «Sí», «No» o «No lo sé». Con «No», la explicación lleva la orden `pveum acl modify …` con un ejemplo para tu administrador. Ver [Privilegios de la versión 0.9](#privilegios-opcionales-no-forman-parte-del-rol). |
| **Qué pedirle a tu administrador** | Un texto listo para enviar con lo que falta (permisos, contenido «Import», plantillas). |
| **Copiar texto para el administrador** | Lo copia al portapapeles. |
| **Cerrar** | Cierra la ventana. |

### Instalar desde un archivo ISO

Un **ISO** es la imagen del disco de instalación de un sistema operativo, como el CD con el que se instalaría.

![Grupo «Origen del sistema» con «Instalar desde un archivo ISO» marcada: el archivo elegido «ubuntu-24.04-server.iso» con el botón «Elegir ISO...» y el grupo «Sistema operativo» con «Linux» elegido y el texto «Para Linux no hace falta cambiar nada más.»](img/26-origen-iso-linux.png)

1. Pulsa **Elegir ISO…**. Se abre **Elegir un archivo ISO**.

![Ventana «Elegir un archivo ISO»: el texto «Estos son los archivos ISO que hay en el servidor. Si el tuyo no está, súbelo desde tu equipo o haz que el servidor lo descargue.», el campo «Filtrar por nombre», una tabla ordenable con Nombre, Almacenamiento, Nodo, Tamaño, Fecha y Nota (debian-12.iso, ubuntu-24.04-server.iso, virtio-win-0.1.271.iso con la nota «Drivers virtio-win para Windows» y windows-11-es.iso) y los botones «Subir desde mi equipo...», «Descargar en el servidor...», «Actualizar», «Cancelar» y «Elegir».](img/31-catalogo-iso.png)

2. Escribe en **Filtrar por nombre** para encontrar el tuyo. Las filas que no se pueden elegir quedan desactivadas con
   el motivo escrito. **Actualizar** vuelve a leer el servidor.
3. Si el ISO no está, usa **Subir desde mi equipo…** o **Descargar en el servidor…** (ver
   [Transferencias](#transferencias-subir-y-descargar-archivos)). Al terminar, el archivo nuevo queda elegido.
4. Elige el ISO y pulsa **Elegir** (también sirve un doble clic). Debajo del botón verás su nombre.
5. Elige el **Sistema operativo** (ver [El asistente de sistema operativo](#el-asistente-de-sistema-operativo)).
6. Pulsa **Crear máquina** como siempre.

| Elemento del catálogo | Para qué sirve |
|---|---|
| **Filtrar por nombre** | Reduce la tabla mientras escribes. |
| Tabla (Nombre, Almacenamiento, Nodo, Tamaño, Fecha, Nota) | Se ordena pulsando en la cabecera. Muestra hasta 500 archivos por almacenamiento. |
| **Subir desde mi equipo…** / **Descargar en el servidor…** | Traen un ISO nuevo (se desactivan con el motivo si falta permiso). |
| **Actualizar** | Vuelve a leer el catálogo. |
| **Cancelar** / **Elegir** | Cierra sin elegir / confirma el archivo seleccionado. |

La máquina se crea con el ISO puesto como CD y con el orden de arranque disco, CD y red. Fijar ese orden necesita el
permiso `VM.Config.Disk`: si no hay certeza de que lo tienes, ProxLaunch crea la máquina sin fijar el orden. En ese
caso pide a tu administrador que, en Proxmox, ponga el CD en el orden de arranque (pestaña «Opciones» → «Orden de
arranque»).

### El asistente de sistema operativo

En el grupo **Sistema operativo** eliges qué vas a instalar (**Elige el sistema operativo…**). El asistente ajusta la
máquina a ese sistema (arranque, TPM, controlador de discos, tarjeta de red) y **no toca** los núcleos, la memoria ni el
tamaño del disco. Antes de crear nada ves exactamente qué cambió, con el aviso «Para Windows 11 el asistente va a
cambiar:» y una lista «antes → después» (o «Para … no hace falta cambiar nada más.»).

| Sistema | Qué ajusta el asistente |
|---|---|
| **Linux** | Controlador `virtio-scsi-single` y tarjeta de red VirtIO. Respeta el tipo de arranque que tengas. |
| **Windows 11** | Arranque UEFI (OVMF) con tipo de máquina q35, **TPM** (obligatorio), agente de QEMU, controlador `virtio-scsi-single`, red VirtIO y el segundo CD de drivers. |
| **Windows Server 2022 / 2025** | Igual que Windows 11, pero el TPM no es obligatorio. |
| **Windows 10** y **Windows Server 2016 / 2019** | Arranque UEFI, agente de QEMU, controlador, red VirtIO y CD de drivers; sin TPM. |
| **Otro sistema** | No cambia nada más. |

![Grupo «Origen del sistema» con el ISO «windows-11-es.iso» y «Windows 11» elegido: la casilla «Disco compatible (SATA): no hace falta cargar un controlador al instalar», la lista «Para Windows 11 el asistente va a cambiar» (Arranque SeaBIOS → UEFI, TPM 2.0 no → sí, Agente de QEMU no → sí) y el grupo «Drivers de Windows (virtio-win)» con «Se usará el CD de drivers «virtio-win-0.1.271.iso»» y los botones «Elegir otro ISO de drivers...», «Descargarlo en el servidor», «Ya lo tengo en mi equipo» y la casilla «Crear sin los drivers».](img/27-origen-iso-windows-drivers.png)

Avisos que no bloquean (aparecen en el formulario):

- **Mínimos de Windows.** Windows 11: 2 núcleos, 4 GiB de memoria y 64 GiB de disco; los demás Windows: 1 núcleo, 2 GiB
  y 32 GiB.
- **Red Hat 10.** «Si vas a instalar RHEL 10 (o Rocky, Alma, CentOS Stream 10), necesita un procesador x86-64-v3. Elige
  ese tipo de CPU o «host».» Si el nombre del ISO parece de esa familia, el aviso lo dice.
- **Windows 11** sin UEFI o sin TPM: «Windows 11 exige arranque UEFI (OVMF).» / «Windows 11 exige un TPM 2.0.»

| Opción | Modo | Qué hace |
|---|---|---|
| **Sistema operativo** | Básico | Elige el asistente. «Elige el sistema operativo…» = sin asistente. |
| **Disco compatible (SATA): no hace falta cargar un controlador al instalar** | Avanzado, con un Windows | Pone el primer disco en SATA para que Windows lo vea sin drivers (más lento que SCSI). Desmarcada por defecto. |

> Los perfiles de fábrica **Windows 11 (escritorio)**, **Windows Server** y **Linux (Red Hat y otros)** dejan el
> hardware y el sistema operativo ya elegidos. Solo te queda elegir el ISO.

#### Windows y los drivers virtio-win

Windows no trae los controladores de los discos y la red virtuales de Proxmox. Por eso, al elegir un Windows,
ProxLaunch añade un **segundo CD** llamado **virtio-win** para cargarlos durante la instalación (grupo **Drivers de
Windows (virtio-win)**):

| Situación | Qué ves | Qué hace cada botón |
|---|---|---|
| Hay un ISO que empieza por `virtio-win` en el servidor | «Se usará el CD de drivers «virtio-win-0.1.271.iso».» (el nombre será el del archivo que tengas). | **Elegir otro ISO de drivers…** abre el catálogo de drivers. |
| No hay ninguno | «No hay ningún ISO de virtio-win en el servidor. Elige cómo conseguirlo.» | **Descargarlo en el servidor** hace que Proxmox lo descargue de una dirección fija y comprueba su huella SHA-256. **Ya lo tengo en mi equipo** lo sube desde tu equipo. |
| No quieres los drivers | Marca **Crear sin los drivers**: «La máquina se creará sin el CD de drivers.» y el aviso «Sin los drivers, Windows no verá el disco VirtIO ni la red.» | |

ProxLaunch conoce la versión **0.1.302** de virtio-win. Si eliges otro ISO de drivers puedes crear la máquina, pero antes
verás: «Se usará el CD de drivers «…», que no es la versión que conoce ProxLaunch. Comprueba que es de confianza antes de
crear la máquina.»

### Usar un disco existente (importar)

Crea la máquina con un disco que ya tiene un sistema instalado (qcow2, vmdk o raw), en lugar de empezar vacía.

![Grupo «Origen del sistema» con «Usar un disco existente (qcow2, vmdk, raw)» marcada: el archivo «debian-12-generic.qcow2» con el botón «Elegir disco...», el campo «Ampliar el disco a» con «60 GiB» y el grupo «Sistema operativo» en «Elige el sistema operativo...».](img/28-origen-importar.png)

**Qué necesita tu servidor:**

- Proxmox **8.4 o superior**, que desde la 0.9 es la versión mínima de ProxLaunch: esta opción está disponible en todos los
  servidores que se admiten. (Los mensajes que antes explicaban que Proxmox 8.0 a 8.3 no permitía importar ya no existen.)
- Un almacenamiento de tipo **directorio, NFS o CIFS** con el contenido **«Import»** activado (lo activa un
  administrador en **Datacenter → Almacenamiento → Editar → Contenido**). Si no hay: «Para importar discos, pide a tu
  administrador que active el contenido «Import» en un almacenamiento de tipo directorio, NFS o CIFS.»

| Opción | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|
| **Elegir disco…** | Abre **Elegir un disco existente** («Estos son los discos (qcow2, vmdk, raw) que hay en el servidor para importar.»), con **Subir desde mi equipo…** y **Descargar en el servidor…**. | Un archivo del catálogo. | Vacío. | |
| **Ampliar el disco a** | Agranda el primer disco al importarlo. | Entero en GiB. | «Tamaño del disco importado» (0 = no ampliar). | Hasta 1 000 000 GiB. Necesita `VM.Config.Disk`. |
| **Sistema operativo** | El asistente (opcional). | Igual que en ISO. | Sin asistente. | |

Nota de la ventana: «El primer disco de la máquina será la copia del disco importado.»

**¿Vienes de libvirt/KVM (virt-manager, `virsh`)?** En este mismo origen hay un botón **Rellenar desde un XML de libvirt…**
(y el menú **Archivo > Importar desde libvirt…**) que lee la descripción de tu máquina y rellena el formulario por ti, incluidos
varios discos. Se explica en [Migrar una máquina desde libvirt](#migrar-una-máquina-desde-libvirt).

**Qué discos no se pueden importar.** ProxLaunch revisa el archivo antes de subirlo y te dice por qué no sirve: depende
de otro archivo (un disco base), está cifrado, está formado por varios archivos, es una **OVA** («Un archivo OVA no se
puede importar tal cual. Extrae el disco que lleva dentro y súbelo.»), tiene una versión no compatible o parece
incompleto. Las OVA y la migración desde VMware no están soportadas.

**En un lote**, cada máquina recibe su propia copia del disco, así que ocupa espacio propio: con muchas máquinas, el
espacio necesario se multiplica. Las importaciones se hacen de una en una por nodo y, como mucho, dos a la vez hacia el
mismo almacenamiento.

### Copiar una plantilla (clonar)

Una **plantilla de Proxmox** es una máquina ya instalada que se marcó como modelo. Al clonarla obtienes máquinas nuevas
con su mismo sistema, sin instalar nada. Los discos, la red y el tipo de arranque los da la plantilla: lo que tengas
en esas secciones del formulario se ignora. Desde la versión 0.8 puedes cambiar la red de las copias con el grupo
**Red de las copias** (ver [Red del clon](#red-del-clon)) y activar el [firewall](#firewall-de-la-máquina).

1. Pulsa **Elegir plantilla…**. Se abre **Elegir una plantilla de Proxmox**:

![Ventana «Elegir una plantilla de Proxmox»: tabla con Nombre, VMID, Nodo, Tamaño de los discos y Nota; la fila «plantilla-debian12» (VMID 9000, 8 GiB) es elegible y la fila «plantilla-ubuntu» (9001) aparece en gris con la nota «Falta el permiso VM.Clone»; botones «Actualizar», «Cancelar» y «Elegir» (este último desactivado hasta elegir una fila).](img/32-catalogo-plantillas.png)

2. Las plantillas que no se pueden usar aparecen desactivadas con el motivo («Falta el permiso VM.Clone», o «Bloqueada
   (…): espera a que termine lo que Proxmox está haciendo con ella»). Si no ves ninguna: «No veo ninguna plantilla con tu
   cuenta. Pide el permiso VM.Audit o crea la plantilla en Proxmox (clic derecho en la máquina → Convertir en plantilla).»
3. Elige una y pulsa **Elegir**.

![Grupo «Origen del sistema» con «Copiar una plantilla de Proxmox» marcada en modo básico: «plantilla-debian12 (VMID 9000)» con el botón «Elegir plantilla...», el texto «Rápido y ligero (recomendado): la copia comparte el disco con la plantilla y se crea en segundos. Si el almacenamiento no lo permite, Proxmox hace una copia independiente.», un aviso naranja «Se hará una copia independiente: tarda más y ocupa el espacio completo del disco.» y el grupo «Ajustes de la copia (opcional)» con Núcleos, Memoria (MiB) y Disco principal (GiB) en «Igual que la plantilla».](img/29-origen-clonar-basico.png)

En **modo avanzado** aparecen más opciones:

![Grupo «Origen del sistema» con «Copiar una plantilla de Proxmox» en modo avanzado: «Tipo de copia» en «Completo» con el aviso «Se hará una copia independiente: tarda más y ocupa el espacio completo del disco.», «Guardar la copia en» «El de la plantilla» y, en «Ajustes de la copia (opcional)», Procesadores (sockets), Núcleos, Tipo de CPU, Memoria (MiB) y Disco principal (GiB), todos «Igual que la plantilla».](img/30-origen-clonar-avanzado.png)

| Opción | Modo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|---|
| **Elegir plantilla…** | Básico | Abre el catálogo de plantillas. | Una plantilla elegible. | Vacío. | |
| **Tipo de copia** | Avanzado | Cómo se copia el disco. En básico no eliges: se usa «Rápido y ligero (recomendado)». | **Automático**, **Enlazado**, **Completo**. | Automático. | |
| **Guardar la copia en** | Avanzado, con copia **Completa** | Almacenamiento de destino. | «El de la plantilla» o un almacenamiento. | «El de la plantilla». | |
| **Procesadores (sockets)** | Avanzado | Cambia los sockets respecto a la plantilla. | Entero; 0 = «Igual que la plantilla (N)». | 0 | Máximo 64. |
| **Núcleos** | Básico | Cambia los núcleos. | Entero; 0 = igual. | 0 | Máximo 1024. |
| **Tipo de CPU** | Avanzado | Cambia el tipo de CPU. | Texto; vacío = «Igual que la plantilla (x86-64-v2-AES)». | Vacío. | Letras, números, `.`, `_` y `-`. |
| **Memoria (MiB)** | Básico | Cambia la memoria. **¡Ojo, aquí la unidad es MiB, no GiB!** | Entero en **MiB** (2048 MiB = 2 GiB); 0 = igual. | 0 | Máximo 16 000 000. |
| **Disco principal (GiB)** | Básico | Tamaño absoluto del disco principal. | Entero en GiB; 0 = igual. | 0 | Máximo 1 000 000. |

> **Atención con las unidades.** En el formulario normal la memoria va en **GiB**; en los **Ajustes de la copia** va
> en **MiB**. Si quieres una copia con 4 GiB, escribe `4096`. (En un CSV, en cambio, `memoria` se entiende en GiB si no
> pones unidad; ver [Columnas](#columnas-del-csv)).

Nota de la ventana: «El hardware, los discos y la red se copian de la plantilla. Arriba eliges solo lo que quieres
cambiar.»

**Tipo de copia: enlazada o completa.**

- **Rápido y ligero** (clon *enlazado*): la copia comparte el disco con la plantilla, se crea en segundos y casi no
  ocupa espacio, pero depende de ella. **No borres la plantilla mientras existan sus copias.** En algunos
  almacenamientos (por ejemplo `lvmthin`) Proxmox deja borrar una plantilla con copias enlazadas: ProxLaunch no promete
  ninguna protección, así que ten cuidado.
- **Copia independiente** (clon *completo*): duplica todo el disco. Tarda más y ocupa más, pero la máquina no depende de
  nada.

Antes de crear, ProxLaunch te dice cuál será: «Se hará una copia rápida y ligera. Las máquinas comparten el disco base con
la plantilla: no borres la plantilla mientras existan.» o «Se hará una copia independiente: tarda más y ocupa el espacio
completo del disco.»

**Cuántas a la vez.** En un lote, ProxLaunch crea como máximo **3 clones enlazados a la vez por nodo** (el tope se cuenta
en el **nodo de la plantilla**, aunque las máquinas nuevas vayan a otros nodos). Las copias completas se hacen de una en
una por nodo y, como mucho, dos a la vez hacia el mismo almacenamiento.

**Si un ajuste falla.** Si la copia se crea pero un ajuste no se pudo aplicar, ves «La máquina «x» se clonó, pero no se
pudo …. Puedes reintentar los ajustes o deshacer.» El botón **Reintentar ajustes** vuelve a aplicar solo las
etiquetas, los procesadores, la memoria o el tamaño del disco que faltaron; **no crea máquinas nuevas**. Si la memoria
nueva queda por debajo de la memoria mínima (ballooning) de la plantilla, ProxLaunch baja también ese mínimo para que
Proxmox lo acepte.

**Deshacer** una copia borra la máquina nueva, **nunca la plantilla**.

**Cloud-init y esperar la IP.** Cuando eliges una plantilla, debajo del formulario aparece el grupo **Configuración inicial
(cloud-init)**, para dejar puestos el usuario, la clave SSH y la red de cada copia (ver
[Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init)). Y si no tienes una plantilla de Ubuntu,
Debian o similar, puedes crearla con **Archivo > Crear plantilla desde imagen cloud…** (ver
[Crear una plantilla desde una imagen cloud](#crear-una-plantilla-desde-una-imagen-cloud)).

### Orígenes en lotes, perfiles y CSV

- **Lotes.** En un lote normal todas las máquinas usan el mismo origen (el mismo ISO, disco o plantilla). Ver
  [Lotes](#crear-varias-máquinas-de-una-vez-lotes).
- **Perfiles.** Los perfiles de fábrica **Windows 11 (escritorio)**, **Windows Server** y **Linux (Red Hat y otros)**
  traen el hardware y el sistema operativo para instalar desde un ISO (ver [Perfiles de fábrica](#perfiles-de-fábrica)).
- **Lotes guardados.** Recuerdan el origen y el **nombre** del ISO, del disco o de la plantilla (nunca direcciones web,
  rutas de tu equipo ni huellas). Al abrirlos, ProxLaunch comprueba que existan en este servidor; si no, aparece **Este
  lote no encaja en este servidor** (ver [Si el lote «no encaja»](#si-el-lote-no-encaja-en-este-servidor)).
- **CSV.** Cada fila puede tener su propio origen con las columnas `origen`, `fuente`, `so`, `virtio` y `modo_clon`
  (ver [Columnas del CSV](#columnas-del-csv)).
- **Perfiles de máquina.** No guardan cloud-init ni «Esperar la IP»: solo el hardware (y las opciones que ya se indicaban).

### Permisos para el administrador: alcance acotado

Esta parte es para quien administra Proxmox. Para usar ISOs, importar discos y clonar plantillas, el rol
`ProxLaunchCreador` lleva los 14 privilegios de [Permisos que hacen falta](#permisos-que-hacen-falta). Dónde se asignan
importa mucho, porque `VM.Clone` permite copiar el contenido de una máquina.

**Recomendado: asignación acotada.** La guía de ProxLaunch (**Ayuda > ¿Cómo creo un API Token?**) propone estas
asignaciones, en **Datacenter → Permisos**:

| Ruta | Rol | Propagar | Para qué |
|---|---|---|---|
| `/pool/plantillas-proxlaunch` | `ProxLaunchCreador` | Sí | Que `VM.Clone` valga **solo** para las plantillas de ese pool. |
| `/vms` | `ProxLaunchMaquinas` | Sí | Crear máquinas (el segundo rol, sin `VM.Clone`). |
| `/storage/<almacenamiento>` | `ProxLaunchCreador` | — | Solo en los que se usarán para ISOs, imágenes importadas y discos (`Datastore.AllocateTemplate` y `Datastore.AllocateSpace`). |
| `/nodes/<nodo>` | `ProxLaunchCreador` | — | Solo en los nodos que descargarán archivos desde una dirección web (`Sys.AccessNetwork`). |
| `/sdn/zones/localnetwork` | `ProxLaunchCreador` | — | Usar la red (`SDN.Use`) de los bridges. |
| `/sdn/zones/<zona>` o `/sdn/zones/<zona>/<red>` | `PVESDNUser` (o `ProxLaunchCreador`) | — | **Solo si usas [redes virtuales](#redes-virtuales-sdn)** (versión 0.8): `SDN.Use` en cada zona o VNet que quieras ofrecer. |
| `/` | `ProxLaunchCreador` | **No** | Solo para ver el estado de los nodos (`Sys.Audit`). |

En las filas con «—», la guía de ProxLaunch no indica nada especial sobre **Propagar**.

**Privilegios opcionales (versión 0.6).** Si quieres que los usuarios puedan **Encender al terminar** y que
**Deshacer** apague máquinas, añade `VM.PowerMgmt` al rol que asignas en `/vms` (en este esquema, `ProxLaunchMaquinas`).
Si quieres que puedan elegir un pool, asigna `Pool.Audit` en la ruta `/pool` (ver
[Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol)). Ninguno de los dos cambia el alcance del resto
de permisos.

**Privilegios opcionales (versión 0.7).** Para cloud-init y para esperar la IP, añade al rol que asignas en `/vms` (en este
esquema, `ProxLaunchMaquinas`) `VM.Config.Cloudinit` y, según tu versión, `VM.Monitor` (8.x) o `VM.GuestAgent.Audit` (9.x).
Para usar scripts de configuración (snippets) en 8.x, asigna el rol también sobre el almacenamiento donde están los scripts
(`/storage/<almacenamiento de snippets>`). El asistente de plantillas no pide nada nuevo: ver
[Privilegios del asistente](#privilegios-del-asistente).

**Privilegios de la versión 0.8.** El firewall de la máquina, la red del clon y los lotes en el servidor usan privilegios
que ya están en `ProxLaunchMaquinas` (`VM.Config.Network`, `VM.Audit`, `VM.Allocate`) y `Sys.Audit` en `/`. Lo único nuevo
es dar `SDN.Use` en las zonas o VNets que quieras ofrecer (ver
[Privilegios de la versión 0.8](#privilegios-opcionales-no-forman-parte-del-rol)). **Una plantilla conectada a una VNet**
exige además que quien clona tenga `SDN.Use` sobre esa VNet: si no, Proxmox responde 403 al clonar.

Pasos:

1. En **Datacenter → Permisos → Pools** crea el pool `plantillas-proxlaunch` y añade **solo las plantillas que
   ProxLaunch podrá clonar**.
2. Crea el rol `ProxLaunchCreador` con los 14 privilegios y asígnalo en la ruta `/pool/plantillas-proxlaunch` con
   **Propagar**.
3. Crea un segundo rol, `ProxLaunchMaquinas`, con los privilegios de máquina del rol anterior **sin `VM.Clone`**, y
   asígnalo en `/vms` con **Propagar**:

   ```text
   VM.Allocate
   VM.Audit
   VM.Config.Options
   VM.Config.HWType
   VM.Config.CPU
   VM.Config.Memory
   VM.Config.Network
   VM.Config.Disk
   ```

4. Asigna `ProxLaunchCreador` en `/storage/<almacenamiento>`, `/nodes/<nodo>` y `/sdn/zones/localnetwork`, y en `/`
   **sin** marcar **Propagar**.

Con esto, `VM.Clone` solo vale dentro del pool: fuera de él, Proxmox responde 403 (acceso denegado).

**Alternativa simple.** Asignar el rol `ProxLaunchCreador` una sola vez en la ruta `/` con **Propagar**. Es más cómodo,
pero el permiso alcanza a todo el servidor: quien consiga el token podría **clonar cualquier máquina y leer sus
discos**, subir archivos a cualquier almacenamiento y hacer que los nodos descarguen direcciones web. Úsala solo en un
entorno de pruebas o si confías plenamente en quien guarde el token.

**Lo que la asignación acotada no limita.** `VM.Audit` **no queda limitado al pool**: el token ve todas las máquinas y
plantillas del servidor. Por eso las demás plantillas **pueden verse en la lista** (aparecen desactivadas con «Falta el
permiso VM.Clone»), pero ProxLaunch **no las clonará**: la planificación lo bloquea con «Falta el permiso VM.Clone en
«/vms/…» para clonar la plantilla.»

**Limpieza periódica (importante).** Algunos rechazos de una subida dejan archivos `/var/tmp/pveupload-*` en el nodo. El
rol **no puede borrarlos**, a propósito: no tiene `Datastore.Allocate`. Si se repiten subidas fallidas, esos archivos
pueden **llenar el sistema de archivos raíz** del nodo. ProxLaunch avisa cuando queda poco espacio en la raíz antes de
subir («…tiene poco espacio temporal…»), pero **el administrador debe borrar esos archivos de vez en cuando**, por
ejemplo revisando `/var/tmp` en cada nodo.

Para el resto, **Copiar texto para el administrador** (en **Qué puedo hacer en este servidor**) genera un mensaje listo
para enviar con los privilegios, las asignaciones y los pasos de «Import» y plantillas.

---

## Configuración inicial con cloud-init

Cuando una máquina nueva arranca por primera vez suele haber que hacer siempre lo mismo: crear un usuario, dejarle tu
clave para entrar por SSH y darle una IP. **Cloud-init** hace eso solo. Es un programa que viene **dentro** de las imágenes
de servidores en la nube (Ubuntu, Debian, Rocky…): en el primer arranque lee unos datos que Proxmox le entrega y configura
la máquina, sin que tengas que abrir su consola. ProxLaunch rellena esos datos por ti al crear las copias de una plantilla.

Ejemplo que se sigue en toda la sección: **«quiero 4 servidores web (`srv-web-01` a `srv-web-04`), con el usuario `deploy`,
mi clave SSH y las IP `192.168.1.50` a `192.168.1.53`»**.

![Formulario en modo avanzado con «Copiar una plantilla de Proxmox» elegida y el grupo «Configuración inicial (cloud-init)» relleno: usuario «deploy», una clave SSH con el resumen «1 clave: ssh-ed25519 (ana@portatil)», «Tarjeta de red 1 (net0)» en «IP fija» con «192.168.1.50/24» y la puerta de enlace «192.168.1.1», servidores DNS, dominio de búsqueda «lab.local» y el apartado «Scripts de configuración (avanzado)».](img/68-seccion-cloudinit.png)

*El grupo **Configuración inicial (cloud-init)** del formulario, con valores de ejemplo.*

### Palabras que conviene conocer

Si no eres experto en Proxmox, estas son las ideas que usa esta sección (también están en el [glosario](#glosario)):

| Palabra | Qué es, con un ejemplo |
|---|---|
| **Cloud-init** | El programa de la imagen que configura la máquina en su primer arranque. *Ejemplo:* crea el usuario `deploy`, le pone tu clave y le asigna la IP `192.168.1.50`. |
| **Imagen cloud** | Un disco ya instalado y mínimo que la distribución publica para servidores (por ejemplo, `noble-server-cloudimg-amd64.img` de Ubuntu). No trae instalador: se importa tal cual y cloud-init lo personaliza al arrancar. Ver [Crear una plantilla desde una imagen cloud](#crear-una-plantilla-desde-una-imagen-cloud). |
| **Plantilla** | Una máquina «modelo» de la que se sacan copias (clones). No se enciende ni se edita. Para usar cloud-init, la plantilla necesita una **unidad cloud-init**: un pequeño disco virtual donde Proxmox deja los datos que cloud-init leerá. |
| **Clave SSH pública** | Una línea de texto (el archivo que termina en `.pub`) que dejas en la máquina para poder entrar por SSH sin contraseña. *Ejemplo:* `ssh-ed25519 AAAAC3Nza… ana@portatil`. Tiene una pareja, la **clave privada**, que se queda en tu equipo y **nunca se comparte**: ver [Claves SSH](#claves-ssh). |
| **Agente invitado (QEMU guest agent)** | Un programa que corre **dentro** de la máquina y le cuenta a Proxmox cosas como su IP. Sin él, ProxLaunch no puede saber la IP. Ver [Esperar la IP](#esperar-la-ip). |
| **Script o snippet** | Un archivo de texto (normalmente YAML) guardado en el servidor que cloud-init usa como guion de configuración. *Ejemplo:* un script que instala el agente invitado. Lo crea el administrador. |
| **DHCP** | La red le da a la máquina una IP **sola**, sin que escribas nada (la que tu router o servidor DHCP reparta). Cómoda, pero la IP puede cambiar. |
| **IP fija** | Tú eliges la dirección de la máquina, con su máscara. *Ejemplo:* `192.168.1.50/24`. La máquina siempre tiene esa IP. |
| **IP en serie** | En un lote, la primera máquina recibe la IP que escribas y cada una de las siguientes la IP siguiente: `.50`, `.51`, `.52`, `.53`… |
| **Máscara (`/24`)** | Dice qué parte de la IP es «la red». `/24` equivale a `255.255.255.0`: todas las IP `192.168.1.x` están en la misma red. |
| **Puerta de enlace** | La dirección del router por el que la máquina sale a otras redes e internet. *Ejemplo:* `192.168.1.1`. |
| **DNS** | Los servidores que traducen nombres a IP (por ejemplo, `1.1.1.1` y `8.8.8.8`). |
| **Dominio de búsqueda** | Se añade a los nombres cortos: con `lab.local`, escribir `srv01` equivale a `srv01.lab.local`. |

### Qué hace y cuándo está disponible

- **Solo al clonar una plantilla.** El grupo **Configuración inicial (cloud-init)** aparece en el formulario únicamente con
  el origen **Copiar una plantilla de Proxmox**. Con disco vacío, ISO o disco existente no se muestra. Si una fila de un CSV
  pide cloud-init con otro origen, da error: «La configuración inicial (cloud-init) solo se puede usar al clonar una
  plantilla.»
- **La plantilla necesita unidad cloud-init.** Si no la tiene, el grupo queda desactivado y dice por qué: «Esta plantilla no
  tiene unidad cloud-init, así que Proxmox no podría entregar estos datos a la máquina. Usa una plantilla creada con «Crear
  plantilla desde imagen cloud» o añade una unidad «CloudInit Drive» a la plantilla en Proxmox.» Si ProxLaunch no consigue
  leer la plantilla, deja rellenar el grupo pero avisa de que, sin unidad, Proxmox no entregará los datos.
- **Todo es opcional.** Lo que dejes vacío **se queda como lo tiene la plantilla**: ProxLaunch no lo envía. En gris, dentro
  del campo, verás lo que hereda («Heredado de la plantilla: …»).
- **Windows.** Con una plantilla de Windows, ProxLaunch avisa de que cloud-init no está probado con Windows y puede no
  funcionar, y **no deja poner contraseña** («Con Windows, Proxmox guardaría la contraseña sin cifrar; no se permite.»).
- **Modo básico y avanzado.** En básico ves **Usuario**, **Claves SSH**, **Contraseña (opcional)**, la **red de cada
  tarjeta** y (si usas [Esperar la IP](#esperar-la-ip)) **Activar el agente invitado**. El modo avanzado añade **Servidores
  DNS**, **Dominio de búsqueda**, **Actualizar paquetes** y **Scripts de configuración**. Cambiar de modo no borra lo que
  escribiste.
- **Una tarjeta por cada tarjeta de red de la plantilla** (`net0`, `net1`…). Si cambias de plantilla y la nueva no tiene una
  tarjeta que ya habías configurado, esa tarjeta vuelve a su valor por defecto con el aviso «Se restableció la tarjeta de red
  N: la plantilla elegida no la tiene.»
- **Cómo se aplica.** ProxLaunch **clona** la plantilla y **después** aplica la configuración inicial a la copia. Si ese
  último paso falla, la máquina **existe** y ves «Se creó, pero falta aplicar la configuración inicial (cloud-init). Puedes
  reintentar los ajustes.»; el botón **Reintentar ajustes** vuelve a aplicarla sin crear máquinas nuevas. Mientras falte
  algún ajuste, la máquina **no se enciende**.
- **Los perfiles de máquina no la guardan.** Sí se guarda en un [lote guardado](#qué-se-guarda) y se puede fijar fila por fila
  en un [CSV](#columnas-de-cloud-init-y-esperar-la-ip).

### Los campos, de un vistazo

| Campo | Modo | Defecto | Qué hace | Ejemplo |
|---|---|---|---|---|
| **Usuario** | Básico | Vacío («Heredado de la plantilla» o el de la imagen) | Usuario que se crea. | `deploy` |
| **Claves SSH** + **Añadir archivo .pub…** | Básico | Vacío | Claves públicas con las que se puede entrar. | `ssh-ed25519 AAAAC3Nza… ana@portatil` |
| **Contraseña (opcional)** + **Repite la contraseña** + **Mostrar** | Básico | Vacío | Contraseña del usuario. Opcional y poco recomendable. | (mínimo 8 caracteres) |
| **Tarjeta de red N (netN)**: **Sin configurar** / **DHCP** / **IP fija** | Básico | **Sin configurar** | Cómo recibe su IP cada tarjeta. | **IP fija** |
| **IP con máscara** | Básico, con IP fija | Vacío | La dirección de la máquina (en un lote, la de la primera). | `192.168.1.50/24` |
| **Sumar 1 a cada máquina del lote** | Básico, con IP fija y más de una máquina | **Marcada** | IP en serie. | Marcada |
| **Puerta de enlace** | Básico, con IP fija | Vacío | El router de esa red. | `192.168.1.1` |
| **Activar el agente invitado** | Básico, solo con **Esperar la IP** y una plantilla sin agente | Desmarcada | Activa la opción del agente en la máquina. | Marcada |
| **Servidores DNS** | Avanzado | Vacío («Heredado de la plantilla») | Servidores DNS, separados por espacio o coma. | `1.1.1.1, 8.8.8.8` |
| **Dominio de búsqueda** | Avanzado | Vacío | Dominio que se añade a los nombres cortos. | `lab.local` |
| **Actualizar paquetes** | Avanzado | **Como la plantilla** | **Como la plantilla**, **Sí** o **No**. | **No** |
| **Scripts de configuración**: **Datos de usuario**, **Datos del proveedor**, **Red**, **Metadatos** | Avanzado | **Como la plantilla** | Scripts (snippets) del servidor. | `local:snippets/agente.yaml` |

### Usuario

El nombre del usuario que se crea en la máquina, por ejemplo `deploy`. **Vacío** = se usa el de la imagen (en Ubuntu es
`ubuntu`). No puede tener espacios, `:` ni caracteres de control (error). Si no sigue el patrón habitual (minúsculas,
números, `_` y `-`, hasta 32 caracteres), ProxLaunch avisa de que Proxmox lo acepta pero cloud-init podría rechazarlo.

### Claves SSH

Una clave SSH tiene dos partes: la **pública** (un texto que puedes repartir) y la **privada** (un archivo secreto que se
queda en tu equipo). La máquina guarda la pública; quien tenga la privada puede entrar. En ProxLaunch **solo se usa la
pública**.

- **Pegar.** Escribe o pega **una clave por línea**. Una clave pública empieza por su tipo (`ssh-ed25519`, `ssh-rsa`,
  `ecdsa-sha2-nistp256`…) seguido de un texto largo y, a menudo, un comentario con tu nombre: `ssh-ed25519 AAAAC3Nza… ana@portatil`.
- **Añadir archivo .pub…** abre el selector de archivos (empieza en la carpeta `.ssh` de tu usuario, donde suelen estar) y
  añade al campo el contenido de uno o varios archivos `.pub`. Un archivo de más de 64 KiB o que no sea de texto se descarta
  con su motivo.
- **Debajo del campo** ProxLaunch resume lo que entendió, **sin mostrar el cuerpo de la clave**: «2 claves: ssh-ed25519
  (ana@portatil), ssh-rsa».
- **Las claves repetidas se descartan** con el aviso «Se descartaron N claves repetidas.» Límites: hasta **20 claves** y
  **8 KiB** en total. Una clave con opciones por delante (`command=…`, `from=…`) no se admite.
- **Una clave privada se rechaza.** Si pegas (o eliges en un archivo) algo que parece una clave privada (empieza por
  `-----BEGIN … PRIVATE KEY-----`, o es un archivo de clave de PuTTY), ProxLaunch **la borra del campo al instante** y dice:
  «Eso parece una clave privada. Nunca la pegues aquí: usa solo la clave pública (el archivo que termina en .pub).» Nunca
  la guarda ni la conserva. **La clave privada no se comparte con nadie ni se escribe en ningún formulario.**

Si una línea no vale ves, por ejemplo, «Línea 2: no empieza por un tipo de clave conocido (por ejemplo ssh-ed25519 o
ssh-rsa).» (nunca repite el contenido de la línea).

Para saber cuál es tu clave pública: en Ubuntu o Windows 10/11 (PowerShell), con `cat ~/.ssh/id_ed25519.pub` o
`type $env:USERPROFILE\.ssh\id_ed25519.pub`. Si no tienes ninguna, se crea con `ssh-keygen -t ed25519`.

### Contraseña opcional

Es **opcional** y, si puedes, usa claves SSH en su lugar. La contraseña sirve sobre todo para **entrar por la consola de
Proxmox** si falla la red o las claves.

En el formulario, la contraseña está justo debajo de las claves SSH (ver la captura del principio de la sección).

- **Aviso de seguridad (se muestra siempre bajo el campo):** «Las claves SSH son más seguras. La contraseña sirve para
  entrar por la consola de Proxmox si falla la red; quien tenga acceso a la consola o a la configuración podría obtenerla.
  Úsala solo para pruebas o como último recurso.»
- **Hay que escribirla dos veces** (**Contraseña** y **Repite la contraseña**). La casilla **Mostrar** enseña las dos
  mientras las escribes. Si no coinciden: «Las dos contraseñas no coinciden.»
- **Mínimo 8 caracteres** (máximo 128, sin saltos de línea). Con menos: «La contraseña debe tener al menos 8 caracteres. Con
  menos, Proxmox la acepta pero es fácil de adivinar, así que no se admite.»
- **No se guarda nunca en un archivo ni en un registro.** Ni en un lote guardado, ni en un perfil, ni en un CSV, ni en el
  informe. Un lote guardado que la usaba se vuelve a abrir con el aviso «Este lote usaba una contraseña de cloud-init y no
  se guardó. Vuelve a escribirla antes de crear las máquinas.»
- **Solo vive en la memoria de ProxLaunch**, y solo mientras hace falta. Al pulsar **Crear**, los campos del formulario se
  vacían (la contraseña pasa al lote). **Se olvida** cuando el lote ya no la necesita, y siempre al **descartar el lote**
  (cerrar su resultado, empezar otro), al **desconectar** y al **salir**.
- **Si ya la olvidó y vuelves a necesitarla** (por ejemplo, al reintentar los ajustes de una máquina), ves: «La contraseña
  ya no está en memoria; vuelve a escribirla.» (o, en **Reintentar ajustes**: «La contraseña de cloud-init ya no está en
  memoria (por seguridad no se guarda). Vuelve a escribirla y reintenta los ajustes.») Escríbela de nuevo en el formulario.
- **En el resumen** solo ves «Contraseña inicial: definida (oculta)». En la simulación va enmascarada.
- **Windows:** no se permite (ver arriba).
- **Quién puede verla.** La contraseña se envía a Proxmox y queda en la configuración de la máquina: cualquiera con acceso a
  esa configuración o a la consola podría obtenerla. Por eso es la opción menos segura.

### Red de cada tarjeta

Cada tarjeta de red de la plantilla (`net0`, `net1`…) tiene su propio bloque, titulado «Tarjeta de red 1 (net0)», con tres
modos:

| Modo | Qué hace | Cuándo usarlo |
|---|---|---|
| **Sin configurar** (defecto) | No toca la red: la máquina se queda como la plantilla («Heredado de la plantilla: …»). | Cuando la plantilla ya está bien configurada. |
| **DHCP** | La máquina pide su IP a la red. | Redes con DHCP y no te importa qué IP recibe. |
| **IP fija** | Tú pones la dirección. | Servidores que deben tener siempre la misma IP. |

Con **IP fija** se activan estos campos:

- **IP con máscara.** La dirección **con su máscara**, por ejemplo `192.168.1.50/24`. Sin la máscara es un error («falta la
  máscara (por ejemplo 192.168.1.50/24)»). Reglas: la máscara debe estar entre `/8` y `/30`; cada número de la dirección
  entre 0 y 255 y sin ceros a la izquierda; no vale una dirección reservada (`0.0.0.0`, loopback, multicast o link-local) ni
  la dirección de red o de difusión de su red.
- **Puerta de enlace.** El router, por ejemplo `192.168.1.1`. Debe estar en la **misma red** que la IP y no ser la misma
  dirección. Es opcional. Una puerta con DHCP o sin configurar da error («solo vale con IP fija»).
- **Sumar 1 a cada máquina del lote.** Solo aparece en un lote; ver abajo.

**ProxLaunch no puede comprobar si una IP ya está en uso en tu red.** Eso lo tienes que saber tú: elige direcciones fuera
del reparto de tu DHCP y que nadie más use. En el resumen verás siempre este recordatorio.

#### IP en serie en un lote

En un lote, si pones una **IP fija**, todas las máquinas tendrían la misma dirección. Para evitarlo, la casilla **Sumar 1 a
cada máquina del lote** viene **marcada**: la primera máquina recibe la IP que escribas (**«IP de la primera máquina, por
ejemplo 192.168.1.50/24»**), la segunda la siguiente, y así. Con nuestro ejemplo de 4 máquinas:

| N.º | Nombre | IP que recibe |
|---|---|---|
| 1 | `srv-web-01` | `192.168.1.50/24` |
| 2 | `srv-web-02` | `192.168.1.51/24` |
| 3 | `srv-web-03` | `192.168.1.52/24` |
| 4 | `srv-web-04` | `192.168.1.53/24` |

![Resumen de un lote de 4 máquinas con IP fija en serie: bajo la tabla de máquinas, la lista «IP que recibirá cada máquina (calculadas antes de crear)» con «srv-web-01 → net0: 192.168.1.50/24» hasta «srv-web-04 → net0: 192.168.1.53/24» y el recordatorio «ProxLaunch no puede comprobar si una IP ya está en uso en tu red.»](img/69-cloudinit-ip-en-serie.png)

*El resumen calcula y muestra, **antes de crear nada**, la IP de cada máquina. Si la lista es larga, muestra las 40
primeras y «… y N máquinas más».*

Qué puede salir mal (todo se avisa antes de crear):

- **La serie no cabe.** «La serie de IP de la tarjeta 1 no cabe: «srv-web-04» recibiría 192.168.1.255/24, que es la
  dirección de red o de difusión.» (o «…que es la puerta de enlace», o «…que se sale de la red»). Baja la cantidad o empieza
  en otra IP.
- **Sin serie y más de una máquina.** «Las 4 máquinas del lote tendrían la misma IP en la tarjeta de red 1. Marca «Sumar 1 a
  cada máquina» o usa DHCP.»
- **Una IP repetida** (por ejemplo, en un lote por filas): «La IP 192.168.1.50 se repite: la usan «a» y «b».»
- La serie se calcula **sumando** a la IP inicial según el orden de las máquinas del lote.
- En un [CSV](#columnas-de-cloud-init-y-esperar-la-ip) no hay serie: cada fila escribe su IP.

### DNS y dominio

*(Modo avanzado.)* **Servidores DNS**: direcciones IP separadas por espacio o coma, por ejemplo `1.1.1.1, 8.8.8.8`. Vacío =
los de la plantilla (o los del servidor Proxmox). Si escribes algo que no es una IP, ves «Los DNS no son válidos: escribe
direcciones IP (por ejemplo 1.1.1.1 o 8.8.8.8) separadas por espacio o coma.»; con más de tres, un aviso («Has puesto N
servidores DNS; lo habitual es usar hasta tres.»). **Dominio de búsqueda**: un nombre como `lab.local`, sin espacios.
Basta el privilegio `VM.Config.Network` en cualquier versión.

### Actualizar paquetes en el primer arranque

*(Modo avanzado.)* Si está en **Sí**, en el primer arranque la máquina actualiza el sistema; **puede tardar varios minutos**.
**Como la plantilla** (defecto) no cambia nada; si la plantilla no lo define, Proxmox lo trata como «sí». **No** lo
desactiva. Si usas [Esperar la IP](#esperar-la-ip) con un plazo corto (60 segundos o menos) y las actualizaciones activadas,
ProxLaunch avisa: «Con las actualizaciones activadas, el primer arranque puede tardar más que el plazo de 60 s. Sube el
plazo o desactiva «Actualizar paquetes».»

### Activar el agente invitado

El **agente invitado** (`qemu-guest-agent`) es lo que permite a Proxmox saber la IP de la máquina. La casilla **Activar el
agente invitado** aparece **solo** cuando marcas [Esperar la IP](#esperar-la-ip) y la plantilla **no** tiene el agente
activado. Al marcarla, ProxLaunch activa la opción **Agente QEMU** en la máquina. **Ojo: eso no instala el programa**: tiene
que estar instalado dentro del sistema (ver [Instalar el agente invitado con un script](#instalar-el-agente-invitado-con-un-script)).
Necesita `VM.Config.Options` (ya está en el rol).

### Scripts de configuración (snippets)

*(Modo avanzado.)* Un **script** (en Proxmox, *snippet*) es un archivo de texto, normalmente YAML, guardado en el servidor,
que cloud-init usa como guion de configuración. Con uno puedes, por ejemplo, **instalar el agente invitado** o crear más
usuarios. **ProxLaunch no los crea ni los sube**: los deja el **administrador** en un almacenamiento con el contenido
**Fragmentos** (*snippets*); tú solo los eliges.

Hay cuatro tipos, cada uno con su lista:

| Tipo | Para qué sirve |
|---|---|
| **Datos del proveedor** (*vendor*) | **Recomendado.** Añade pasos a la configuración que genera Proxmox (instalar paquetes, ejecutar órdenes) **sin sustituir** el usuario ni las claves de arriba. |
| **Datos de usuario** (*user*) | **Sustituye** los datos que genera Proxmox: el usuario, las claves y la contraseña de arriba se **ignoran** (ProxLaunch lo avisa). Solo para quien sabe lo que hace. |
| **Red** (*network*) | Sustituye la configuración de red. |
| **Metadatos** (*meta*) | Datos de identidad de la máquina. |

En cada lista eliges: **Como la plantilla** (defecto), **Ninguno** (quita el que traiga la plantilla), uno de los scripts del
servidor o **Escribir a mano…**, donde escribes el identificador con la forma `almacén:snippets/archivo`, por ejemplo
`local:snippets/agente.yaml` (sin la lista del servidor, ProxLaunch no puede comprobar que exista). Un script de más de
**1 MiB** sale desactivado «(demasiado grande: máximo 1 MiB)» y todos juntos no pueden pasar de **3 MiB**.

Si el nodo no tiene ningún almacenamiento con el contenido «Fragmentos», la sección sale desactivada («Pide al administrador
que active el contenido «Fragmentos» (snippets) en un almacenamiento de archivos.»). Los privilegios necesarios dependen de
la versión (ver [Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol)).

El botón **Ver ejemplo para instalar el agente invitado…** muestra un script de ejemplo con un botón **Copiar**; está
explicado en [Instalar el agente invitado con un script](#instalar-el-agente-invitado-con-un-script).

### Lo que ves en el resumen, la simulación y el progreso

- **Resumen.** Las líneas «Usuario inicial», «Claves SSH» (número, tipo y comentario), «Contraseña inicial: definida
  (oculta)», «Red net0: DHCP» o «Red net0: IP fija 192.168.1.50/24, puerta 192.168.1.1 (sumando 1 a cada máquina)», «Activar
  el agente invitado» y, en modo avanzado, «DNS», «Dominio de búsqueda», «Actualizar paquetes al arrancar» y «Script: …».
  En modo básico, lo avanzado que hayas fijado se sigue aplicando y se lista como oculto.
- **Simulación.** Incluye la orden que fija la configuración inicial y la de la contraseña; la contraseña sale **enmascarada**
  y las claves SSH solo como cantidad (`[2]`). Solo **lee** del servidor.
- **Progreso.** La máquina pasa por «Ajustando la máquina» mientras se aplican estos datos.
- **Si falta un permiso** al aplicarlos: «Se creó, pero no se pudo guardar la configuración inicial (cloud-init): a tu
  usuario le falta el permiso VM.Config.Cloudinit en «/vms/…». La máquina no se encendió. Pídeselo a tu administrador y
  reintenta los ajustes.» (lo mismo con «la contraseña»).

### Ejemplo completo: 4 servidores web

1. Elige **Copiar una plantilla de Proxmox** y una plantilla con unidad cloud-init (por ejemplo `plantilla-ubuntu`).
2. En el bloque **Lote**, pon cantidad 4 y prefijo `srv-web`.
3. En **Configuración inicial (cloud-init)**: **Usuario** `deploy`; **Claves SSH**, tu clave pública (o **Añadir archivo
   .pub…**); **Tarjeta de red 1 (net0)** en **IP fija**, **IP con máscara** `192.168.1.50/24`, **Puerta de enlace**
   `192.168.1.1`, con **Sumar 1 a cada máquina del lote** marcada.
4. (Avanzado) **Servidores DNS** `1.1.1.1, 8.8.8.8` y **Dominio de búsqueda** `lab.local`.
5. Pulsa **Ver resumen**: comprueba la lista «IP que recibirá cada máquina» y pulsa **Simular** si quieres ver las órdenes.
6. **Crear 4 máquinas**. Al terminar, `ssh deploy@192.168.1.50` debería entrar con tu clave.

Un lote y un CSV listos para abrir están en [`ejemplos/`](ejemplos/LEEME.md): el CSV
[`mvs-cloudinit.csv`](ejemplos/mvs-cloudinit.csv) y el lote
[`lote-cloudinit.proxlaunch-lote.json`](ejemplos/lote-cloudinit.proxlaunch-lote.json) (sustituye las plantillas, redes y
claves por las tuyas).

---

## Esperar la IP

Al crear máquinas con DHCP, o aunque pongas una IP fija, a menudo quieres saber **qué IP tiene cada una** para entrar por
SSH. Con **Esperar la IP de cada máquina**, ProxLaunch **pregunta a Proxmox por la IP** de cada máquina cuando termina de
encenderse y la muestra en la columna **IP** del progreso. Se lo cuenta el **agente invitado** (un programa que corre dentro
de la máquina).

![Grupo General del formulario con «Encender al terminar» marcada, «Esperar la IP de cada máquina» marcada con el plazo de 120 segundos y, en el grupo de cloud-init, la casilla «Activar el agente invitado» junto al aviso de que el programa debe estar instalado dentro de la máquina.](img/70-esperar-ip.png)

*La casilla **Esperar la IP de cada máquina** (con su plazo) junto a **Encender al terminar**.*

### Qué hace falta

1. **Encender al terminar** marcada. La IP solo se conoce con la máquina encendida; sin ella la casilla se desactiva con el
   texto «La IP solo se puede conocer con la máquina encendida: marca «Encender al terminar».» (y se desmarca sola si
   quitas **Encender al terminar**). Encender necesita [`VM.PowerMgmt`](#privilegios-opcionales-no-forman-parte-del-rol).
2. **El privilegio para preguntar al agente**: `VM.Monitor` (Proxmox 8.x) o `VM.GuestAgent.Audit` (Proxmox 9.x), en `/vms`. Sin
   él la casilla queda desactivada: «Tu usuario no puede preguntar a la máquina por su IP: falta el permiso … Pídeselo a tu
   administrador.»
3. **El agente invitado activado en Proxmox** (la opción **Agente QEMU** de la máquina). Si usas una plantilla sin agente,
   marca **Activar el agente invitado** en el grupo de cloud-init. Si no está activado, ProxLaunch avisa antes de crear:
   «La plantilla no tiene activado el agente invitado, así que no se podrá saber la IP. Marca «Activar el agente invitado»
   en la configuración inicial y asegúrate de que el programa esté instalado dentro de la máquina.»
4. **El programa instalado dentro de la máquina.** Esto es lo que más falla: **las imágenes oficiales de Ubuntu y Debian no
   traen el agente**; las de Rocky y AlmaLinux sí. ProxLaunch lo recuerda con un aviso («Las imágenes de Ubuntu y Debian no
   traen el agente invitado instalado: sin él no se podrá saber la IP. Las de Rocky y Alma sí lo traen.»). Se instala dentro
   de la máquina (paquete `qemu-guest-agent`) o, mejor, con un [script de cloud-init](#instalar-el-agente-invitado-con-un-script).

Funciona con cualquier origen (también con ISO o disco importado). Con ellos no hay cloud-init que active el agente por ti:
la máquina debe tener marcada la casilla **Agente de QEMU** y el programa instalado dentro; si no, ves «La máquina no tiene
activado el agente invitado (casilla «Agente de QEMU»), así que no se podrá saber la IP.»

### El plazo

El **Plazo (segundos)** es cuánto espera ProxLaunch **por máquina**: por defecto **120 s**, entre **10 y 1800**. Pasado el
plazo sin IP, la máquina **ya está creada** y solo se marca el motivo. Mientras tanto, ProxLaunch pregunta **cada pocos
segundos (como mínimo cada 5)**; con muchas máquinas espacia las preguntas. Si usas [Actualizar
paquetes](#actualizar-paquetes-en-el-primer-arranque), sube el plazo: actualizar puede tardar varios minutos. Un plazo fuera
de rango da «El plazo debe ser un número entero de segundos entre 10 y 1800.»

**Esperar la IP nunca cambia el resultado de crear la máquina**: si no hay IP, la máquina se crea igual y solo se avisa.

### La columna IP y sus estados

Si alguna máquina pidió la IP, la tabla del progreso añade la columna **IP** (entre **Nodo** y **Detalle**):

![Progreso de un lote de 4 máquinas con la columna «IP»: tres máquinas con «✓ 192.168.1.50», «✓ 192.168.1.51» y «✓ 192.168.1.52», una con «● Esperando la IP…», el resumen «3 con IP · 0 sin IP · 0 no aplicable · 1 esperando», el aviso «La creación terminó. Se está esperando la IP de 1 máquina; no hace falta esperar para usar el resto.» y los botones «Dejar de esperar la IP», «Copiar lista de IPs» y «Exportar IPs…».](img/71-progreso-con-ip.png)

*La columna **IP**, el resumen de IP y los botones de la espera.*

| Lo que ves en la celda | Qué significa | Qué hacer |
|---|---|---|
| ○ **Pendiente** | La máquina aún no se creó o no se encendió. | Esperar. |
| ● **Esperando la IP…** | Se está preguntando al agente. | Esperar (hasta el plazo). |
| ✓ **192.168.1.50** (verde) | Se obtuvo la IP principal. | Nada. Si no coincide con la IP fija que pediste: «No coincide con la IP fija que se configuró (…). Revisa la red de la máquina.» |
| ⚠ **192.168.1.50 (a revisar)** | Solo se encontró una dirección que no es una IPv4 de la **primera** tarjeta (puede ser de otra tarjeta o IPv6). | Compruébala antes de usarla. |
| – **Sin agente** | La máquina no tiene activado el agente invitado en Proxmox. | Actívalo (Opciones → Agente QEMU) y vuelve a encenderla. |
| ⚠ **El agente no responde** | El agente no contestó a tiempo. Lo habitual: **no está instalado** (Ubuntu y Debian). | Instálalo dentro de la máquina (`qemu-guest-agent`) o usa un script de cloud-init. |
| ⚠ **Sin IP** | El agente respondió, pero no halló ninguna IP útil (se ignoran las direcciones locales y las de Docker o de puentes). Puede que aún no tenga red. | Revisa la red de la máquina. El detalle nombra las interfaces ignoradas. |
| ✕ **Sin permiso** | Falta `VM.Monitor` o `VM.GuestAgent.Audit` sobre la máquina. | Pídelo a tu administrador. |
| – **No aplica** | No se esperó su IP: la máquina no se encendió o no llegó a crearse. | Nada. |
| – **Se dejó de esperar** | Pulsaste **Dejar de esperar la IP**, o la máquina se eliminó. La máquina no se tocó. | Nada. |
| ✕ **Error** | Un error inesperado al consultar. | Mira la IP en Proxmox, en el resumen de la máquina. |

Cada estado lleva **símbolo y texto**, no solo color. Al seleccionar una fila ves la explicación completa. Encima de la
tabla, un resumen cuenta las máquinas: «3 con IP · 1 sin IP · 0 no aplicable» (y « · N esperando» mientras dura la espera).

### Botones: dejar de esperar, copiar y exportar

| Botón | Qué hace |
|---|---|
| **Dejar de esperar la IP** | Deja de preguntar a las máquinas por su IP. Pasan a «Se dejó de esperar». **Las máquinas ya creadas no se tocan** y el lote no se deshace. Aparece mientras alguna siga esperando. |
| **Copiar lista de IPs** | Copia al portapapeles una línea por máquina con **nombre, un tabulador y la IP** (solo las que tienen IP): se pega bien en una hoja de cálculo. |
| **Exportar IPs…** | Guarda un CSV (separador `,`, UTF-8 con marca BOM) con las columnas `nombre`, `vmid`, `nodo`, `ip`, `otras_ips` y `estado`. El nombre sugerido es `ips-lote-<código>.csv`. No lleva usuario, claves ni contraseña. Si el archivo existe, el diálogo de guardado pide confirmar. |

Con **una sola máquina** no hay tabla: bajo el resultado ves «Esperando su IP (hasta 120 s)… Puedes seguir usando
ProxLaunch.», con el botón **Dejar de esperar la IP**, y al final la IP o el motivo («IP: …»).

**Puedes seguir trabajando**: la espera no bloquea la ventana; las máquinas ya listas se pueden usar mientras otras aún
esperan. El [**Informe** del lote](#informe) añade una sección **Direcciones IP** (resumen, una fila por máquina con su
estado y su IP, y la explicación de las que no la tienen).

### Deshacer y cerrar con una espera en marcha

- **Deshacer** corta antes la espera de las máquinas que elijas y luego las elimina. El diálogo avisa: «Algunas máquinas
  todavía esperan su IP. Si las eliminas, se dejará de esperar antes de borrarlas.»
- **Cerrar ProxLaunch** con la espera en marcha pregunta (**Se está esperando la IP de las máquinas**): «ProxLaunch sigue
  esperando la IP de algunas máquinas. Si cierras, dejará de esperar. Las máquinas no se tocan y no pasa nada en el
  servidor.» (**Cerrar de todos modos** o **Seguir en ProxLaunch**). Al cerrar, la espera se descarta: no se retoma al
  volver a abrir.
- **Desconectar** (o **Archivo > Cerrar sesión**) también descarta la espera de los lotes de la sesión.

**ProxLaunch no puede comprobar si una IP está en uso en tu red.** Solo te muestra la IP que la máquina dice tener. Si pones
IP fija, elige direcciones libres.

### Instalar el agente invitado con un script

Como las imágenes de Ubuntu y Debian no traen el agente, lo más cómodo es instalarlo **en el primer arranque** con un
**script de cloud-init**. Este es el que propone ProxLaunch (también en **Ver ejemplo para instalar el agente
invitado…**, con el botón **Copiar**):

```yaml
#cloud-config
package_update: true
packages:
  - qemu-guest-agent
runcmd:
  - systemctl enable --now qemu-guest-agent
```

Es de tipo **Datos del proveedor** (*vendor*). **ProxLaunch no puede subirlo**; lo tiene que dejar un administrador:

1. Guardar el texto como, por ejemplo, `agente.yaml` en la carpeta de scripts de un almacenamiento con el contenido
   **Fragmentos** (en el almacenamiento `local` suele ser `/var/lib/vz/snippets`), **en cada nodo** donde crearás máquinas.
2. En el formulario (modo avanzado), en **Scripts de configuración**, elegir `agente.yaml` en **Datos del proveedor**.
3. Marcar **Esperar la IP de cada máquina** (con el plazo suficiente: el script instala paquetes en el primer arranque).

**Privilegio.** Para elegir el script hace falta poder ver el almacenamiento (`Datastore.Audit` o `Datastore.AllocateSpace`)
y, en Proxmox 8.x, `Datastore.AllocateSpace` sobre ese almacenamiento (y, no verificado, `Datastore.Allocate`); en 9.x basta
`Datastore.AllocateSpace`. Ver [Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol).

---

## Crear una plantilla desde una imagen cloud

Las **imágenes cloud** son discos ya instalados que las distribuciones publican para servidores (Ubuntu, Debian, Rocky,
AlmaLinux…). Para usarlas en Proxmox hay que **subirlas, crear una máquina con ese disco, ajustarla y convertirla en
plantilla**: muchos pasos manuales. El asistente **Crear plantilla desde imagen cloud** lo hace por ti, y después ya puedes
**clonar** esa plantilla con [cloud-init](#configuración-inicial-con-cloud-init).

Se abre desde **Archivo > Crear plantilla desde imagen cloud…** (ver [el menú Archivo](#archivo)).

### Cuándo está disponible

- **Proxmox 8.4 o superior.** Es la versión mínima de ProxLaunch desde la 0.9, así que está disponible en todos los
  servidores que se admiten (antes de la 8.4 Proxmox no permite subir imágenes de disco al contenido «Importar»).
- **Un almacenamiento con el contenido «Importar»** en el nodo (de tipo directorio, NFS o CIFS). Si no hay: «Ningún
  almacenamiento de este nodo admite el contenido «Importar». Pide al administrador que lo active (Centro de datos →
  Almacenamiento) en uno de tipo directorio, NFS o CIFS.»
- **Sin otra operación en marcha.** Si hay una transferencia, un lote o una simulación en curso, la opción no se abre:
  «Hay una transferencia, un lote o una simulación en curso. Espera a que termine o cancélala.»
- **Los privilegios** de [Privilegios del asistente](#privilegios-del-asistente).

### Las cinco etapas

El asistente hace, en este orden:

1. **Poner la imagen en el servidor** (la subes desde tu equipo, el servidor la descarga, o usas una que ya está).
2. **Crear la máquina e importar el disco.**
3. **Ampliar el disco** al tamaño que pidas.
4. **Guardar los valores de cloud-init** (opcional).
5. **Convertir en plantilla.**

![Parte superior del asistente «Crear plantilla desde imagen cloud»: el texto «Qué vas a hacer» con las cinco etapas, el apartado «1. La imagen» con las tres formas de elegirla («Un archivo de mi equipo», «Una dirección web (la descarga el servidor)» y «Una imagen que ya está en el servidor»), el campo de la suma de verificación y el apartado «2. Dónde se crea».](img/72-asistente-plantilla-imagen.png)

*La parte superior del asistente. Todos los apartados tienen un botón «?» con su ayuda.*

### 1. La imagen: tres orígenes

| Origen | Qué haces | Notas |
|---|---|---|
| **Un archivo de mi equipo** | Pulsa **Elegir archivo…** y elige la imagen (`.qcow2`, `.img`, `.raw` o `.vmdk`). ProxLaunch **la sube** al servidor. | Lee solo la cabecera del archivo para saber su formato y su tamaño virtual. |
| **Una dirección web (la descarga el servidor)** | Pega la dirección (`https://…`). El **servidor** la descarga, no tu equipo. | En modo básico solo se aceptan direcciones **https**. Necesita `Sys.AccessNetwork` en el nodo. |
| **Una imagen que ya está en el servidor** | Elígela de la lista (**Actualizar lista** la vuelve a leer). | Sin descarga ni subida; la suma no se usa. |

**Extensiones admitidas:** `.qcow2`, `.raw`, `.vmdk` e `.img`. Un archivo `.img` (como los de Ubuntu) es en realidad un
**qcow2** sin la extensión adecuada: ProxLaunch lo sube con el nombre `.qcow2` **sin tocar su contenido** («Se subirá como
«…qcow2» (el contenido del archivo no cambia).»); si resulta ser un disco en bruto, lo sube como `.raw`. Si el `.img` no es
ninguno de los dos, no lo renombra a ciegas: «Conviértelo antes a qcow2.» Con una **dirección web** `.img` se pide como
`.qcow2` y se avisa («La dirección termina en «.img». Se pedirá al servidor con la extensión «.qcow2» porque las imágenes
cloud de este tipo son qcow2.»). **Otros formatos (ISO, OVA, ZIP…) no se pueden importar como disco** y se rechazan; si tu
imagen es un `.ova`, conviértela antes a qcow2 o vmdk.

Ejemplos de direcciones oficiales (revisa en la web de cada distribución cuál es la vigente; el asistente nunca descarga nada
por su cuenta):

- Ubuntu 24.04: `https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-amd64.img`
- Debian 12: `https://cloud.debian.org/images/cloud/bookworm/latest/debian-12-genericcloud-amd64.qcow2`
- AlmaLinux 9: `https://repo.almalinux.org/almalinux/9/cloud/x86_64/images/AlmaLinux-9-GenericCloud-latest.x86_64.qcow2`

#### La suma de verificación (SHA-256)

Una **suma SHA-256** es un código de 64 letras y números (la «huella») que identifica **exactamente** un archivo: si cambia
un solo byte, la suma cambia. Las distribuciones publican la de cada imagen; si la escribes, ProxLaunch comprueba que lo que
llegó al servidor **es** lo publicado. Si no coincide, **no se usa nada**: «La suma no coincide: la descarga no es la
esperada. No se usó el archivo.»

- **Dónde está.** En la misma carpeta de la imagen suele haber un archivo `SHA256SUMS`. Ejemplo de Ubuntu
  (`https://cloud-images.ubuntu.com/noble/current/SHA256SUMS`), con una línea por archivo:

  ```text
  1f2e3d4c5b6a79881f2e3d4c5b6a79881f2e3d4c5b6a79881f2e3d4c5b6a7988 *noble-server-cloudimg-amd64.img
  ```

  Copia **solo los 64 caracteres del principio** (la suma), sin el asterisco ni el nombre del archivo, y pégalos en el campo
  **Opcional: suma de verificación (SHA-256…)**. (Los valores de este ejemplo son inventados.)
- **Formato.** Solo números y letras de la A a la F. Se admiten 64 caracteres (SHA-256) y 128 (SHA-512), y también MD5 (32) y
  SHA-1 (40), que protegen poco.
- **Archivo de tu equipo:** solo SHA-256 (64 caracteres).
- **Imagen ya en el servidor:** la suma no se usa.
- **Es obligatoria** (SHA-256 o SHA-512) cuando **nada garantiza** que la descarga no fue alterada: con una dirección
  **`http://`** (solo en modo avanzado) o **sin verificar el certificado** (casilla del modo avanzado). Entonces ves: «Con una
  dirección http:// o sin verificar los certificados nada garantiza que el archivo no fue alterado por el camino, así que
  hace falta la suma de verificación SHA-256 o SHA-512. Suele publicarla la distribución junto a la imagen, por ejemplo en el
  archivo SHA256SUMS de Ubuntu.» Con MD5 o SHA-1 en esos casos, solo se avisa de que son débiles.
- **Con `https://` y el certificado verificado** (lo normal) la suma es opcional, pero **conviene ponerla**.

En **modo avanzado** aparece además la casilla **Comprobar el certificado del servidor web (recomendado)**. Si la desmarcas,
el servidor podría descargar un archivo de un sitio falso, y la confirmación final te lo recuerda.

### 2 y 3. Dónde se crea y la máquina modelo

| Campo | Defecto | Qué hace |
|---|---|---|
| **Nodo** | El nodo actual | Dónde se crea. |
| **Imagen importada en** | El primer almacenamiento con «Importar» | Dónde queda el archivo de la imagen. **ProxLaunch no lo borra después.** |
| **Disco de la máquina en** | El primer almacenamiento de discos | Dónde queda el disco de la plantilla. Si es de tipo **LVM grueso**, avisa: las copias solo podrán ser clones completos. |
| **Nombre** | Sugerido a partir del archivo | Nombre de la plantilla: letras sin acentos, números y guiones, hasta 63 caracteres. |
| **Número (VMID)** | El primer libre (desde 100) | El número de la máquina. |
| **Procesadores** | 1 socket × 2 núcleos | |
| **Memoria** | 2 GiB | |
| **Tamaño final del disco** | 10 GiB (o el tamaño de la imagen, si es mayor) | El disco **solo puede crecer**: si pides menos que la imagen no se amplía («El tamaño pedido (8 GiB) no supera el de la imagen (10 GiB): el disco no se ampliará (solo puede crecer).»). |
| **Firmware** | **SeaBIOS (el clásico)** | O **UEFI (OVMF)**. |
| **Red** | El primer bridge | Bridge, modelo (**VirtIO** o **Intel E1000**) y VLAN (**Sin VLAN**). |

### 4. Opciones para imágenes cloud

Tres casillas, **marcadas por defecto**, que las imágenes cloud esperan:

| Casilla | Qué hace | Privilegio |
|---|---|---|
| **Unidad cloud-init (donde Proxmox deja los datos)** | Añade el pequeño disco donde Proxmox deja usuario, claves y red. **Sin ella, [cloud-init](#configuración-inicial-con-cloud-init) no funciona en las copias.** | `VM.Config.Disk` |
| **Consola serie (la que esperan las imágenes cloud)** | Activa la consola serie. Con ella, la consola gráfica clásica de Proxmox (noVNC) **se queda en negro**: usa la consola **xterm.js** (la de texto). | `VM.Config.HWType` |
| **Agente invitado (para conocer la IP de las copias)** | Activa la opción del agente. Las imágenes de Ubuntu y Debian **no traen el programa**: ProxLaunch avisa y propone [instalarlo con un script](#instalar-el-agente-invitado-con-un-script). | `VM.Config.Options` |

Si falta un privilegio, esa casilla sale desmarcada y desactivada, con el motivo.

### 5. Valores de cloud-init para las copias (opcional)

Un grupo con casilla propia (**Valores de cloud-init para las copias**, desmarcado). Si lo marcas, dejas guardados valores que
**heredarán todas las copias** (que luego pueden cambiarlos):

| Campo | Qué hace |
|---|---|
| **Usuario** | Usuario por defecto (vacío = el de la imagen). Ejemplo: `ubuntu`. |
| **Claves SSH** + **Añadir archivo .pub…** | Claves públicas (una por línea). La clave privada se rechaza, igual que en el formulario. |
| **Pedir IP por DHCP en la primera tarjeta (recomendado)** | Marcada por defecto. |
| **DNS** y **Dominio** | Por ejemplo `1.1.1.1 8.8.8.8` y `lab.local`. |
| **Actualizar paquetes** | **Como la plantilla (sin cambios)**, **Sí, actualizar en el primer arranque** o **No actualizar**. |

**Qué no hay, a propósito:** **contraseña** («Aquí no hay campo de contraseña a propósito: se copiaría a todas las
máquinas»), **IP fija** (solo la primera tarjeta y por DHCP; la IP fija se elige al clonar) ni **scripts** (se eligen al
clonar). Necesita `VM.Config.Cloudinit` o `VM.Config.Network`, según la versión.

### 6. Confirmar

![Final del asistente: el apartado «5. Valores de cloud-init (opcional)» marcado, con usuario, claves y DHCP, y el apartado «6. Confirmar» con la casilla «Entiendo que la plantilla no se puede encender ni volver a convertir en máquina normal; solo sirve para crear copias» y el botón «Crear plantilla».](img/73-asistente-plantilla-confirmar.png)

*La casilla de confirmación y los valores de cloud-init de la plantilla.*

- **Convertir en plantilla es irreversible.** Una plantilla no se enciende ni vuelve a ser una máquina normal: solo sirve para
  crear copias. **ProxLaunch no puede borrarla**; si te equivocas, se borra desde Proxmox (y no se puede mientras tenga copias
  enlazadas). Por eso **Crear plantilla** queda desactivado hasta marcar **«Entiendo que la plantilla no se puede encender ni
  volver a convertir en máquina normal; solo sirve para crear copias»**.
- **Ya hay un archivo con ese nombre** en el servidor: eliges **Usar la que ya está (recomendado)** o **Reemplazarla por la
  nueva**.
- Con poco espacio temporal en el nodo aparece **Entiendo que la subida puede fallar** (igual que en las
  [transferencias](#transferencias-subir-y-descargar-archivos)).
- Al pulsar **Crear plantilla**, ProxLaunch hace primero **comprobaciones previas que solo leen** («Comprobando el servidor
  (solo lecturas, no se escribe nada)…») y luego abre una última confirmación, **Crear la plantilla**, con el resumen («Se
  va a crear la plantilla «ubuntu-2404» (número 9000) en el nodo «pve», con un disco de 10 GiB en «local-lvm», a partir de
  «…»…»). El botón predeterminado es **Cancelar**.

### Mientras trabaja: pasos, reintentar, comprobar ahora y omitir

El asistente muestra las cinco etapas con un símbolo y un estado cada una:

| Símbolo | Estado | Significa |
|---|---|---|
| ○ | **Pendiente** | Aún no se llegó. |
| ● | **En curso** | Trabajando (con barra de avance y tiempo transcurrido). |
| ✓ | **Hecho** | Terminó bien. |
| ✕ | **Falló** | Dio un error (el mensaje dice cuál). |
| – | **Omitido** | Elegiste continuar sin ese paso. |
| ? | **No sabemos cómo acabó** | Se perdió la conexión o se dejó de esperar y no se sabe si el paso se hizo. |

![Asistente tras un fallo: los pasos con «✓ 1. Poner la imagen en el servidor — Hecho», «✕ 2. Crear la máquina e importar el disco — Falló», los demás «Pendiente», el mensaje del error y lo que quedó en el servidor, y los botones «Reintentar este paso» y «Borrar la máquina a medio crear…».](img/74-asistente-plantilla-fallo.png)

*Tras un fallo, el asistente explica **qué quedó en el servidor** y ofrece las acciones que tienen sentido.*

Nunca repite un paso ya hecho. Cuando algo se detiene, ves qué quedó en el servidor y qué puedes hacer:

| Paso detenido | Qué puede haber quedado | Acciones |
|---|---|---|
| 1. Imagen | Un archivo parcial o nada en el almacenamiento de importación (ProxLaunch no borra archivos del almacenamiento). | **Reintentar la imagen** |
| 2. Crear | Una máquina a medio crear con el número reservado. | **Reintentar este paso** (puedes cambiar el **Número (VMID)** para reintentar con otro), **Borrar la máquina a medio crear…** |
| 3. Ampliar | La máquina está completa, pero el disco no se amplió. | **Reintentar este paso** o **Continuar sin ampliar** |
| 4. cloud-init | La máquina está completa, pero sin los valores de cloud-init. | **Reintentar este paso** o **Continuar sin cloud-init** |
| 5. Convertir | La máquina está completa, pero todavía no es una plantilla. | **Reintentar la conversión** o **Dejarla como máquina normal** |

- **Reintentar / Continuar** reanuda en el primer paso sin resolver. «Continuar» aparece cuando se detuvo (por ejemplo, al
  cerrar) sin fallar.
- **Comprobar ahora** aparece cuando un paso quedó en «No sabemos cómo acabó»: consulta el servidor (**solo lee, no cambia
  nada**) y reconcilia el estado. Para ese paso **no** hay «Reintentar» hasta saber qué pasó, para no duplicar nada.
- **Continuar sin ampliar / sin cloud-init / Dejarla como máquina normal** omiten el paso 3, 4 o 5 **solo si falló**. Las
  consecuencias: sin ampliar, el disco tiene el tamaño de la imagen; sin cloud-init, las copias no heredarán esos valores;
  «Dejarla como máquina normal» deja una máquina normal que puedes encender o convertir tú en Proxmox.
- **Errores típicos de convertir:** «No se puede convertir en plantilla una máquina encendida. Apágala y reintenta.»; «…con
  instantáneas (snapshots). Bórralas en Proxmox y reintenta.»; «La máquina no está apagada…»; o bloqueada por otra tarea de
  Proxmox.

### Borrar la máquina a medio crear

Si el paso 2 o uno posterior falla y quedó una máquina a medio hacer, puede aparecer **Borrar la máquina a medio crear…**.
Es una acción **manual**, nunca automática, con confirmación: «Se va a eliminar de Proxmox la máquina «x» (número N), que
este asistente dejó a medio crear. Esta acción no se puede deshacer. La imagen del almacenamiento de importación no se
borra.»

Para evitar borrar algo ajeno, el botón **solo se ofrece si se cumplen TODAS estas condiciones**, que ProxLaunch comprueba
justo antes (solo lecturas):

- El asistente **reservó ese número** en esta sesión (hay un identificador de la tarea de creación).
- La máquina tiene **el nombre que el asistente pidió**.
- **No** es ya una plantilla, **no** está bloqueada por otra tarea, **no** tiene protección contra borrado y **no** está
  encendida.
- Tu usuario tiene `VM.Allocate` sobre ella.

**Cuándo NO se ofrece**, y qué ves:

| Motivo | Mensaje |
|---|---|
| No consta que el asistente la creara, o no se pudo leer su estado | «No puedo confirmar que la máquina sea tuya (no consta que este asistente la creara, o no se pudo leer su estado), así que no la borro. Si la máquina es de este asistente, bórrala desde Proxmox (menú «Más» → «Eliminar»).» |
| Está encendida | «No se ofrece borrarla: está encendida. Apágala en Proxmox primero.» |
| Está bloqueada | «No se ofrece borrarla: está bloqueada por otra tarea de Proxmox.» |
| Tiene protección | «No se ofrece borrarla: tiene la protección contra borrado activada.» |
| Falta el privilegio | «No se ofrece borrarla: tu usuario no tiene el permiso VM.Allocate sobre la máquina.» |
| Cualquier otra condición | «No se ofrece borrarla: no cumple todas las condiciones de seguridad (nombre, plantilla, bloqueos).» |

Si la máquina ya es plantilla (paso 5 hecho), no se ofrece borrar nada: ya no es «a medio crear».

### Al terminar

Verás «La plantilla «x» (número N) está lista en «almacén». Ya puedes usarla en «Clonar una plantilla» (actualiza la lista de
plantillas si no aparece).» ProxLaunch **actualiza solo la lista de plantillas** y dice «Plantilla creada. Ya puedes
clonarla.». Bajo el resultado, «Para tener en cuenta:» repite los avisos que apliquen (la consola serie, el agente que hay
que instalar, el LVM grueso, el `.img` pedido como `.qcow2`). Si omitiste la conversión: «La máquina «x» (número N) quedó
como máquina normal, no como plantilla. Puedes convertirla en plantilla desde Proxmox cuando quieras.»

**Cerrar con el asistente trabajando.** Si cierras el asistente en pleno trabajo: «El asistente está trabajando. Si lo
cierras, ProxLaunch dejará de esperar, pero lo que ya se envió al servidor seguirá su curso y no se borrará nada. Después
podrás ver en Proxmox cómo quedó.» Si cierras ProxLaunch entero, la pregunta es **Hay una plantilla en creación**: «El
asistente de plantillas está trabajando. Si cierras, ProxLaunch dejará de esperar: lo que ya se envió seguirá en Proxmox y no
se borrará nada.» (**Cerrar de todos modos** o **Seguir en ProxLaunch**).

### Privilegios del asistente

El asistente **no necesita ningún privilegio fuera del rol** `ProxLaunchCreador`. Cada control que no puedes usar queda
desactivado con el motivo:

| Qué | Privilegio | Dónde |
|---|---|---|
| Subir la imagen de tu equipo | `Datastore.AllocateTemplate` | `/storage/<almacén de importación>` |
| Que el servidor descargue la dirección web | `Datastore.AllocateTemplate` y `Sys.AccessNetwork` (también vale `Sys.Modify` en `/`, que ProxLaunch nunca pide) | Almacén y `/nodes/<nodo>` |
| Crear la máquina e importar el disco | `VM.Allocate`, `VM.Config.CPU`, `VM.Config.Memory`, `VM.Config.Network`, `VM.Config.HWType`, `VM.Config.Options`, `Datastore.AllocateSpace`, `SDN.Use` | `/vms`, almacén y red |
| Ampliar el disco y añadir la unidad cloud-init | `VM.Config.Disk` | `/vms` |
| Consola serie | `VM.Config.HWType` | `/vms` |
| Agente invitado | `VM.Config.Options` | `/vms` |
| Valores de cloud-init | `VM.Config.Cloudinit` o `VM.Config.Network` (ver [versiones](#privilegios-opcionales-no-forman-parte-del-rol)) | `/vms` |
| Convertir en plantilla y borrar lo medio creado | `VM.Allocate` | `/vms` |

Si te falta un privilegio, el origen o la casilla afectados quedan desactivados con el motivo (por ejemplo, sin
`Datastore.AllocateTemplate` no puedes subir un archivo ni pedir una descarga, pero sí usar una imagen que ya esté en el
servidor).

---

## Redes virtuales (SDN)

Hasta la versión 0.7, una máquina solo se podía conectar a un **bridge** (por ejemplo `vmbr0`). Desde la 0.8 también puede
conectarse a una **red virtual** (en Proxmox, una *VNet* de **SDN**, «red definida por software»). Es una red que **crea y
mantiene tu administrador** de Proxmox y reparte por una **zona**. Para ProxLaunch (y para Proxmox) se usa igual que un
bridge: eliges su nombre en la lista **Red**.

*Ejemplo:* el administrador creó la VNet `prod` en la zona `dc1`, con la VLAN 20 ya incluida. En el formulario eliges `prod`
y la máquina queda en esa red, sin que tú tengas que saber qué zona ni qué VLAN hay detrás.

![Tabla «Red» del formulario en modo avanzado con tres tarjetas: net0 en vmbr0; net1 en «prod — Producción» con VLAN 30; net2 en «lab — Pruebas», con la VLAN desactivada y el aviso «net2: Esta red virtual no admite VLAN (no es «vlanaware»).»](img/80-redes-con-vnets.png)

*La tabla **Red** con dos redes virtuales: se ven por su nombre y su alias, sin la zona.*

### Palabras que conviene conocer

| Palabra | Qué es, con un ejemplo |
|---|---|
| **Zona (SDN)** | Un área de red definida por el administrador que agrupa varias VNets. *Ejemplo:* la zona `dc1`. La zona `localnetwork` es la «normal»: son los bridges de cada servidor. |
| **VNet (red virtual)** | Una red dentro de una zona, con su propio nombre. *Ejemplo:* la VNet `prod` de la zona `dc1`. |
| **Alias** | Un texto descriptivo que el administrador puede ponerle a la VNet. Se ve así: `prod — Red de producción`. |
| **VLAN-aware («vlanaware»)** | Una VNet que admite etiquetas de VLAN **dentro** de ella. Si no lo es, la VLAN ya viene definida por la propia red y ProxLaunch **no te deja poner otra**. |

### Qué hace y cuándo está disponible

- **Dónde aparecen.** En la lista **Red** de la tabla de redes del formulario y en la de **Red de las copias** al
  [clonar](#red-del-clon). Si hay VNets, la lista se divide en dos grupos: **Bridges del servidor** y **Redes virtuales
  (SDN)**. Sin VNets, la lista es la plana de siempre. **La lista no muestra la zona**: de cada VNet ves su nombre y su
  alias (`prod — Producción`). La zona solo aparece en los mensajes de permiso (403), para que sepas qué pedir.
- **Qué VNets ves.** Solo las que tu usuario puede usar. Si no ves ninguna, ProxLaunch dice: «No ves ninguna red virtual.
  Puede que no haya ninguna o que tu usuario no tenga permiso para usarlas. Pide al administrador el permiso «SDN.Use» en la
  zona (/sdn/zones/<zona>) o en la red virtual que quieras usar. Si la acaba de crear, pídele también que aplique la
  configuración de SDN.»
- **Versión de Proxmox.** El SDN viene incluido en todas las versiones que ProxLaunch admite (8.4 o posterior).
- **Si no se pudo leer.** «No se pudieron leer las redes virtuales (SDN) del nodo pve2; solo se muestran los bridges.» No
  bloquea: sigues pudiendo usar los bridges.
- **VLAN.** Con una VNet que **no** es *vlanaware* el campo **VLAN** se desactiva y se vacía («Esta red virtual no admite VLAN
  (no es «vlanaware»). La VLAN ya viene definida en la propia red virtual.»). Si aun así llega una VLAN (por ejemplo, desde
  un CSV), la validación la marca como error: la máquina se crearía pero no arrancaría.
- **MTU.** ProxLaunch no conoce el MTU de una VNet, así que **no puede avisarte** si el que pones es demasiado grande.
- **Lotes en varios nodos.** Solo se ofrecen las redes que existen en **todos** los nodos elegidos. Lo demás se resume:
  «2 redes no se muestran porque no existen en todos los nodos elegidos.» y, si un nodo no respondió, «No pude leer las redes
  de pve3; las redes mostradas se comprobaron solo en los demás nodos.» Si una VNet no existe en alguno de los nodos
  del lote: «La red virtual «prod» no existe en el servidor pve2. Elige una red que exista en todos los servidores del
  lote.»
- **Direcciones libres.** Si la VNet reparte las IP por sí sola (IPAM, la gestión de direcciones de Proxmox) y se quedó sin direcciones: «La red virtual no tiene
  direcciones libres (zona «dc1»). Pide al administrador que amplíe el rango o elige otra red.»
- **ProxLaunch solo usa las VNets: no las crea ni las edita.** Si el administrador creó una hace poco, tiene que **aplicar la
  configuración de SDN** para que exista en los nodos.

### Privilegios

| Qué | Privilegio | Ruta | Defecto en el rol |
|---|---|---|---|
| Conectar una máquina a una VNet | `SDN.Use` | `/sdn/zones/<zona>`, `/sdn/zones/<zona>/<red>` o `/sdn/zones/<zona>/<red>/<vlan>` | Está en el rol, pero con la asignación acotada solo cubre `localnetwork`. |
| Ver el alias y el estado de las VNets | `SDN.Audit` (opcional, **no verificado**) | `/sdn/zones/<zona>` | No está en el rol. Sin él las VNets se usan igual. |

El administrador da el acceso con el rol predefinido de Proxmox `PVESDNUser`. Para la VNet `prod` de la zona `dc1` y el
usuario `ana@pve`:

```text
pveum acl modify /sdn/zones/dc1/prod --roles PVESDNUser --users ana@pve
```

Para toda la zona, `/sdn/zones/dc1`; para una sola VLAN, `/sdn/zones/dc1/prod/20`.

**Qué ves si falta el permiso.** Si Proxmox rechaza la red al crear o al clonar (error 403), ProxLaunch nombra la zona y la
red y dice qué pedir. Los cuatro casos:

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Proxmox no te deja usar la red «prod»: a tu usuario le falta el permiso SDN.Use en /sdn/zones/dc1/prod. Pídeselo al administrador o elige otra red. | Elegiste esa VNet y no tienes `SDN.Use` sobre ella. | Pide el permiso o elige otra red. |
| Proxmox no te deja conectar la tarjeta net1 a la red «prod»: … | Lo mismo, pero en una tarjeta concreta. | Igual. |
| Proxmox no te deja clonar: la plantilla usa la red «prod» y tu usuario no tiene el permiso SDN.Use sobre ella. … | La **plantilla** está conectada a una VNet que no puedes usar. | Pide el permiso o usa una plantilla en otra red. |
| Proxmox no te deja cambiar la tarjeta net0 porque la plantilla la conecta a la red «prod» y tu usuario no tiene el permiso SDN.Use sobre ella. … | Estás reescribiendo una tarjeta que la plantilla conecta a una VNet que no puedes usar. | Igual. |

**Si usas la lista pero no ves el grupo de VNets** y tu administrador ya te dio el permiso, pulsa **Actualizar** (los
permisos se leen al conectar y al actualizar).

### Redes virtuales en archivos

- **CSV.** La columna `red` (alias `bridge`) acepta el nombre de una VNet igual que el de un bridge.
- **Lotes y perfiles.** Guardan el **nombre** de la red como el de un bridge; al abrirlos en otro servidor, si esa VNet no
  existe, aparece [Este lote no encaja en este servidor](#si-el-lote-no-encaja-en-este-servidor).

---

## Red del clon

Al clonar una plantilla, cada copia **hereda las tarjetas de red de la plantilla**: la misma red, VLAN y tipo de tarjeta.
Hasta la versión 0.7 no había forma de cambiarlo desde ProxLaunch. Desde la 0.8, el grupo **Red de las copias** te deja
**cambiar** la red de las tarjetas, **quitarlas** o **añadir** otras, y sigue **conservando la dirección MAC** de cada
tarjeta (la «matrícula» de la tarjeta: un identificador único que usan el router y el DHCP para reconocer la máquina).

*Ejemplo:* tu plantilla `plantilla-debian12` tiene dos tarjetas en el bridge `vmbr0` (`net0` y `net1`), pero quieres que
en las 4 copias la segunda esté en la VNet `prod`, VLAN 20, y añadirles una tercera en `vmbr0`. Eliges **Personalizar la red
de las copias**, cambias la red de `net1` y pulsas **Añadir tarjeta** (aparece `net2`).

![Grupo «Red de las copias» con «Personalizar la red de las copias» seleccionada: una tabla con las columnas Interfaz, Red, Tarjeta, VLAN, MTU y Límite (MB/s), la tarjeta net1 cambiada a la red «prod — Producción» con VLAN 20 y MTU 1400, net0 en vmbr0 con MTU 1500 y net2 en vmbr0 con MTU «Heredar», las casillas «Generar una MAC nueva» sin marcar, los botones «Quitar» y el botón «Añadir tarjeta».](img/83-seccion-red-clon.png)

*El grupo **Red de las copias** con la tarjeta `net1` cambiada. Las columnas MTU y Límite solo se ven en modo avanzado.*

### Dónde aparece y cuándo está disponible

- **Solo al clonar una plantilla.** El grupo **Red de las copias** se muestra únicamente con el origen **Copiar una plantilla
  de Proxmox**, debajo de los ajustes de la copia.
- **Necesita leer la plantilla.** Hasta que ProxLaunch lee su configuración dice: «Todavía no se leyó la configuración de la
  plantilla; espera un momento para poder personalizar su red.» Si la plantilla no tiene tarjetas: «La plantilla no tiene
  tarjetas de red.»
- **Por defecto no se toca nada.** El modo **Como la plantilla** (el valor por defecto) deja la red exactamente como en 0.7.
- **Privilegio.** `VM.Config.Network` en `/vms` (ya está en el rol). Sin él, **Personalizar la red de las copias** queda
  desactivado con el motivo; si ya lo habías elegido, vuelve a **Como la plantilla** con un aviso.
- **Versión.** Todas las admitidas (Proxmox 8.4 o posterior).
- **Cómo se aplica.** ProxLaunch **clona** la plantilla y **después** lee la configuración de la copia y le envía los
  cambios de red de una sola vez, partiendo de lo que la copia **ya tiene**. Así la tarjeta **conserva la MAC que la copia ya
  recibió** y solo cambia lo que tú pediste. Si ese último paso falla, la máquina **existe** y no se enciende: ves «Se creó,
  pero falta aplicar la red de la copia. Puedes reintentar los ajustes.» y **Reintentar ajustes** lo vuelve a aplicar sin
  crear máquinas nuevas.
- **También con el firewall.** Si activas el [firewall de la máquina](#firewall-de-la-máquina) en un clon, ProxLaunch usa
  este mismo paso para poner `firewall=1` en **todas** las tarjetas, aunque dejes la red **Como la plantilla**.

### Las opciones

Con **Personalizar la red de las copias** se muestra una fila por cada tarjeta de la plantilla (`net0`, `net1`…). Los valores
de partida son los de la plantilla; **solo se envía lo que cambies**.

| Opción | Modo | Para qué sirve | Valores | Defecto | Límites y privilegio |
|---|---|---|---|---|---|
| **Como la plantilla** / **Personalizar la red de las copias** | Básico | Elige si se cambia algo. | Dos opciones. | **Como la plantilla**. | Personalizar necesita `VM.Config.Network` en `/vms`. |
| **Interfaz** | Básico | Nombre de la tarjeta, asignado solo: `net0`, `net1`… | (solo lectura) | El de la plantilla. | **Máximo 32** tarjetas (`net0` a `net31`). |
| **Red** | Básico | El bridge o la [VNet](#redes-virtuales-sdn) a la que se conecta. | Los bridges del nodo y, si puedes usarlas, sus VNets. | La de la plantilla. | Si la red nueva es una VNet, hace falta `SDN.Use` sobre ella. Ejemplo: `prod`. |
| **Tarjeta** | Básico | El tipo de tarjeta. | **VirtIO** o **Intel E1000**. | El de la plantilla. | |
| **VLAN** | Básico | Etiqueta de VLAN. | Entero 1 a 4094 o vacío («Sin VLAN»). Ejemplo: `20`. | La de la plantilla. | Vacía **quita** la VLAN de la plantilla. Con una VNet que no es *vlanaware*, desactivada. |
| **MTU** | Avanzado | Tamaño máximo de paquete. Ver [MTU y límite de velocidad](#mtu-y-límite-de-velocidad-de-la-red). | Vacío («Heredar»), `1` (igual al bridge) o 576 a 65520. Ejemplo: `1500`. | El de la plantilla. | **Solo con VirtIO**: con E1000 el campo se desactiva y, si llega un valor, se ignora con un aviso. |
| **Límite (MB/s)** | Avanzado | Velocidad máxima de la tarjeta. | Número mayor que 0 o vacío («Sin límite»). Ejemplo: `100`. | El de la plantilla. | Hasta 1 000 000 000. |
| **Generar una MAC nueva** | Básico | Pide a Proxmox otra dirección MAC para esa tarjeta. | Casilla. | **Desmarcada**: se conserva la MAC. | Solo en tarjetas que ya existen. Resultado: «La tarjeta net0 recibirá una dirección MAC nueva (Proxmox la genera).» |
| **Quitar** / **Conservar** | Básico | Quita la tarjeta de la copia (su fila se atenúa y dice «Esta tarjeta se quitará de la copia.») o la deja. | Botón. | **Conservar**. | Al quitar `netN` también se quita su `ipconfigN` de cloud-init. |
| **Añadir tarjeta** | Básico | Añade una tarjeta nueva en el primer índice libre. | Botón. | — | Máximo 32. Una tarjeta nueva **no tiene MAC que conservar**: Proxmox le da una. Por defecto, VirtIO y la primera red de la lista. Si no cabe: «Una máquina admite como máximo 32 tarjetas de red.» |

**Una tarjeta que ProxLaunch no entiende** (por ejemplo, con opciones poco habituales) se muestra **en solo lectura** («No
entendí la tarjeta net2 de la plantilla; se deja como está y no se puede cambiar.») y **nunca se reescribe**. Si activas el
firewall, esa tarjeta se queda **sin firewall** y la máquina **no se enciende** (ver [Firewall](#firewall-de-la-máquina)).

### Lo que ProxLaunch comprueba

| Mensaje (resumido) | Tipo | Qué hacer |
|---|---|---|
| La VLAN debe ser un número entre 1 y 4094 (por ejemplo, 20). | Error | Corrígela. |
| La red virtual «x» no admite VLAN en la tarjeta (no es «vlanaware»). Quita la VLAN o elige otra red… | Error | Quita la VLAN o cambia de red. |
| La MTU N es mayor que la de la red (M); Proxmox podría negarse a arrancar la máquina. Usa «Igual al bridge» o un valor menor. | Aviso | Baja el valor. |
| Has configurado la IP de la tarjeta N pero la vas a quitar. Quita su configuración o conserva la tarjeta. | Error | Quita esa tarjeta de [cloud-init](#configuración-inicial-con-cloud-init) o no la quites. |
| La máquina se quedará sin tarjetas de red y no tendrá conexión. | Aviso | Conserva o añade una tarjeta. |
| La plantilla usa la red «x» y tu usuario no tiene permiso para usarla; clonar o cambiar su tarjeta puede fallar con un error 403. | Aviso | Pide `SDN.Use` o cambia de plantilla. |
| No entendí la tarjeta N de la plantilla; la dejo como está. | Aviso | Nada: no se toca. |
| No pude leer la configuración de la copia, así que no cambié su red para no perder su MAC. Usa «Reintentar ajustes». | Error de la copia | **Reintentar ajustes**. |
| No se cambió la red de la copia: la tarjeta que querías añadir ya está ocupada por otra red (la plantilla cambió desde que preparaste el lote). No se tocó nada. | Error de la copia | Revisa la red y reintenta. |
| No se cambió la red de la copia: su configuración cambió mientras la preparaba (alguien la editó a la vez). | Error de la copia | **Reintentar ajustes**. |

### Lo que ves en el resumen y el informe

- **Resumen:** una línea **Red de la copia** con **lo que pediste** para cada tarjeta, por ejemplo `net1: cambiar (prod)`
  o `net2: quitar`. Con **Como la plantilla** no aparece nada; «personalizada, sin cambios» si elegiste personalizar sin
  tocar nada. El Resumen **no** lista las tarjetas finales.
- **Informe:** solo aquí aparece el resultado por tarjeta, además de «red aplicada» (o «red no aplicada» si faltó):
  `net0: virtio, red prod, VLAN 20, MAC conservada, con firewall`, o «quitada net1» / «añadida net2».

![Panel Resumen con las líneas «Red de la copia: net1: cambiar (prod)» y «Firewall: activado, grupo web, entrada Bloquear, salida Permitir, DHCP automático».](img/84-resumen-red-firewall.png)

*El Resumen con una red personalizada y el firewall activado.*

### En lotes, CSV y archivos

- **Lote.** La red personalizada vale para **todas** las copias del lote.
- **CSV.** La columna `reescribir_red` fila por fila; ver [Columnas de red del clon y firewall](#columnas-de-red-del-clon-y-firewall).
- **Lote guardado.** Se guarda en el [formato 5](#lote-guardado-archivo-de-lote). Los **perfiles de máquina no la guardan**.
- **Ejemplo:** [`lote-red-firewall.proxlaunch-lote.json`](ejemplos/lote-red-firewall.proxlaunch-lote.json).

---

## Firewall de la máquina

El **firewall de Proxmox** filtra el tráfico que entra y sale de una máquina virtual. Funciona con **reglas**. Desde la
versión 0.8, ProxLaunch puede activarlo al crear la máquina y ponerle un **grupo de seguridad**.

Un **grupo de seguridad** es un paquete de reglas con nombre que el **administrador** ya preparó en Proxmox (en **Centro de
datos > Firewall > Grupos de seguridad**). *Ejemplos:* el grupo `web` permite los puertos 80 y 443; el grupo `ssh`, el 22.
ProxLaunch **no crea ni edita grupos ni reglas**: solo elige uno de los que existen y lo aplica a la máquina.

![Grupo «Firewall de la máquina» con «Activar el firewall» marcada: la lista «Grupo de seguridad» con «web — Servidores web» elegido y los botones «Recargar» y «Ver reglas», las dos políticas («Bloquear» la entrada y «Permitir» la salida) con su explicación, la casilla «Permitir que la máquina pida su IP por DHCP» y el aviso sobre acceso por la red.](img/81-seccion-firewall.png)

*El grupo **Firewall de la máquina** con un grupo elegido.*

### Palabras que conviene conocer

| Palabra | Qué es, con un ejemplo |
|---|---|
| **Firewall (de la máquina)** | El filtro de Proxmox para **una** máquina. Es distinto del *firewall general* del centro de datos. |
| **Firewall general (del centro de datos)** | El interruptor global en **Centro de datos > Firewall**. **Si está apagado, el firewall de la máquina no hace nada** aunque lo actives. Lo enciende el administrador; ProxLaunch **nunca lo enciende** (encenderlo cierra el acceso a los servidores salvo los puertos permitidos). |
| **Grupo de seguridad** | Un conjunto de reglas con nombre, hecho por el administrador. *Ejemplo:* `web` (puertos 80 y 443). |
| **Política** | Qué hace el firewall con el tráfico que **ninguna regla menciona**: **Bloquear** (lo descarta) o **Permitir** (lo deja pasar). |
| **Entrada y salida** | La entrada es lo que **llega** a la máquina; la salida, lo que **sale** de ella. |
| **DHCP** | Servicio que reparte IP automáticamente. Con la entrada en Bloquear, su respuesta no llegaría y la máquina se quedaría **sin IP**. |

### Las opciones

Todas están en el grupo **Firewall de la máquina** del formulario (visible con cualquier origen). Mientras **Activar el
firewall** esté **desmarcada** (el valor por defecto) no se envía nada y la máquina se crea exactamente como en 0.7.

| Opción | Modo | Para qué sirve | Valores | Defecto | Límites y privilegio |
|---|---|---|---|---|---|
| **Activar el firewall** | Básico | Enciende el firewall **de esta máquina** y muestra el resto. | Casilla. | **Desmarcada**. | `VM.Config.Network` en `/vms` (ya está en el rol). Sin él, la sección sale desactivada con el motivo. |
| **Grupo de seguridad** | Básico | El grupo de reglas que se aplica a todas las tarjetas. Se busca escribiendo; solo vale uno **de la lista**. | **Sin grupo** o un grupo del servidor (se ve «web — Servidores web»). Ejemplo: `web`. | **Sin grupo**. | Nombre de 2 a 18 caracteres, empieza por letra; letras, números, `-` y `_`. Si el servidor no tiene: «El servidor no tiene grupos de seguridad. Los crea el administrador en Centro de datos > Firewall > Grupos de seguridad.» |
| **Recargar** | Básico | Vuelve a leer la lista de grupos. | Botón. | — | |
| **Ver reglas** | Básico | Muestra las reglas del grupo elegido (solo lectura): «• in: ACCEPT (…)». | Botón. | — | `Sys.Audit` en `/` (ya está en el rol). Sin él: «Para ver las reglas del grupo hace falta el permiso «Sys.Audit» en «/». Pídeselo a tu administrador.» Puedes elegir el grupo igualmente. |
| **Si ninguna regla lo permite, el tráfico que entra** | Básico | Política de **entrada**. | **Bloquear** o **Permitir**. | **Bloquear** (recomendado). | |
| **…el tráfico que sale** | Básico | Política de **salida**. | **Bloquear** o **Permitir**. | **Permitir** (lo habitual). | |
| **Permitir que la máquina pida su IP por DHCP** | Básico | Deja pasar la respuesta del servidor DHCP. | Casilla. | **Automático**: se marca sola si alguna tarjeta usa DHCP en [cloud-init](#configuración-inicial-con-cloud-init). Si la tocas, manda lo que elijas. | Tiene sentido con la entrada en Bloquear. |
| **Entiendo que la máquina no aceptará conexiones por la red** | Básico | Confirmación obligatoria. | Casilla. | **Desmarcada**. | Solo aparece con la entrada en **Bloquear** y **Sin grupo**. |

**Qué significan las dos políticas, con ejemplos:**

- **Entrada = Bloquear** (lo recomendado): nadie entra a la máquina salvo lo que permita el grupo. *Ejemplo:* con el grupo
  `ssh`, solo se puede entrar por el puerto 22.
- **Entrada = Permitir:** entra todo lo que ninguna regla prohíba. Menos seguro.
- **Salida = Permitir** (lo habitual): la máquina puede conectarse a donde quiera.
- **Salida = Bloquear:** solo sale lo que el grupo permita. *Ejemplo:* con el grupo `web` y la salida en Bloquear, la máquina
  no podrá ni descargar actualizaciones, salvo que el grupo lo permita.

### Qué hace ProxLaunch en el servidor

Con el firewall activado, ProxLaunch hace estas cosas, en este orden:

1. Pone `firewall=1` en **todas las tarjetas** de la máquina (al crearla, o al reescribir la red de un clon).
2. Envía a la máquina las **opciones del firewall**: activado y las dos políticas **siempre explícitas** (para no depender de
   los valores por defecto de cada versión), y `dhcp=1` si procede.
3. Añade **una regla** que aplica el grupo elegido a todas las tarjetas, con el comentario `ProxLaunch`. Si la máquina ya
   tenía esa regla del grupo activa (porque la plantilla ya la traía), **no la duplica**: «El grupo «web» ya estaba en la
   plantilla: no se añadió otra regla.»

Si la **plantilla ya traía firewall y reglas**, las copias las **heredan** y se suma el grupo que elijas («Esta plantilla ya
traía firewall y reglas; las copias las heredan y se sumará el grupo que elijas.»).

### Avisos y errores que verás

| Mensaje | Tipo | Qué significa | Qué hacer |
|---|---|---|---|
| El firewall general de Proxmox (Centro de datos > Firewall) está apagado: las reglas de esta máquina se guardan pero no se aplican. ProxLaunch no lo enciende… | Aviso | El interruptor global está apagado, así que el firewall de la máquina no filtra. No bloquea. | Pide al administrador que lo encienda (con cuidado: bloquea el acceso a los servidores salvo los puertos permitidos). |
| No pude comprobar si el firewall general está encendido (falta el permiso «Sys.Audit»). Las reglas se guardarán igualmente. | Aviso | No se pudo leer. | Nada; sigue. |
| Con el firewall activo, la entrada en Bloquear y ningún grupo, la máquina no aceptaría ninguna conexión por la red. Elige un grupo, cambia la entrada a Permitir o marca que lo entiendes. | **Error** | Una máquina **aislada**: no podrías entrar por SSH ni RDP. | Elige un grupo, pon la entrada en **Permitir** o marca **Entiendo que la máquina no aceptará conexiones por la red**. |
| La máquina no aceptará conexiones por la red (firewall activo, entrada en Bloquear y ningún grupo). Podrás usar la consola de Proxmox. | Aviso | Marcaste **Entiendo…**: sigues adelante sabiéndolo. | Nada. |
| La máquina pedirá su IP por DHCP pero el firewall bloqueará la respuesta y se quedará sin IP. Marca «Permitir que la máquina pida su IP por DHCP». | Aviso | Desmarcaste DHCP con DHCP en cloud-init y la entrada en Bloquear. | Marca la casilla. |
| El grupo «x» no permite ninguna conexión entrante; no podrás entrar por la red (por ejemplo, por SSH). Podrás usar la consola de Proxmox. | Aviso | El grupo no trae ninguna regla de entrada que acepte. | Elige otro grupo (usa **Ver reglas**). |
| El grupo de seguridad «x» no existe en este servidor. Elige uno de la lista… | Error | El grupo no está (lote guardado de otro servidor, o lo borraron). | Elige otro. |
| El nombre del grupo debe empezar por una letra y tener entre 2 y 18 caracteres: letras, números, guion y guion bajo (por ejemplo, «web-01»). | Error | Nombre mal escrito (típico en un CSV). | Corrígelo. |
| No pude leer los grupos de seguridad del servidor, así que no puedo asegurar que el grupo exista. Reintenta o desactiva el firewall. | Error | Falló la lectura. | **Recargar**, o desactiva el firewall. |
| Falta el permiso «VM.Config.Network» en /vms para activar el firewall. Pídeselo a tu administrador. | Error | Falta el privilegio. | Pídelo. |
| Esto no está disponible en la versión N de Proxmox. | Error | Versión sin esa función. | Actualiza Proxmox. |
| La tarjeta net2 de la plantilla no se entiende: quedará sin firewall (el resto de tarjetas sí lo tendrá). | Aviso | Una tarjeta rara no se toca. | Revisa esa tarjeta en Proxmox. |
| No pude comprobar si la plantilla ya tiene firewall. | Aviso | Lectura fallida. | Nada. |

![Grupo «Firewall de la máquina» con la entrada en «Bloquear» y «Sin grupo»: el texto de riesgo «Con la entrada en Bloquear, solo entra el tráfico que permita el grupo…», la casilla «Entiendo que la máquina no aceptará conexiones por la red» y el mensaje de error «Con el firewall activo, la entrada en Bloquear y ningún grupo, la máquina no aceptaría ninguna conexión por la red…».](img/82-firewall-aviso-aislada.png)

*Una máquina **aislada**: sin grupo y con la entrada en Bloquear, ProxLaunch no te deja crearla hasta que marques **Entiendo…**
(o elijas un grupo, o pongas la entrada en Permitir). Seguirás pudiendo usar la **consola de Proxmox**.*

### Si algo queda a medias

- **La máquina no se enciende** si queda algún ajuste de red o de firewall pendiente, aunque hayas marcado **Encender al
  terminar**.
- **Una tarjeta quedó sin firewall.** Si una tarjeta de la plantilla no se entiende (no se puede reescribir), con el firewall
  pedido la máquina **no se enciende**: «No se encendió: la tarjeta net1 de la plantilla no tiene firewall. Revísala en
  Proxmox y enciéndela a mano.» Así no queda una máquina encendida con una tarjeta desprotegida.
- **Riesgo de una máquina a medias.** Si el firewall ya está activo en las tarjetas pero faltan sus opciones o la regla del
  grupo, Proxmox usa sus políticas por defecto y la máquina puede quedar sin conexión entrante. El informe lo dice («Riesgo: la
  máquina quedó a medias… No se encendió. Reintenta los ajustes o usa la consola de Proxmox.»). **Reintentar ajustes** completa
  las opciones o la regla que falten **sin duplicar** la regla.
- **Sin permiso.** «Se creó, pero no se pudo aplicar las opciones del firewall: a tu usuario le falta el permiso
  VM.Config.Network en «/vms». La máquina no se encendió. Pídeselo a tu administrador y reintenta los ajustes.»
- **El grupo desapareció.** «El grupo de seguridad «web» ya no existe en el servidor, así que no se aplicó la regla. La máquina
  no se encendió. Elige otro grupo o pide al administrador que lo cree de nuevo.»

### En lotes, CSV y archivos

- **Lote.** El mismo firewall para todas las máquinas del lote. En el **Resumen** aparece una línea **Firewall**: `activado,
  grupo web, entrada Bloquear, salida Permitir, DHCP automático` (y **Aislamiento** si lo aceptaste).
- **CSV.** Las columnas `cortafuegos`, `grupo_seguridad`, `politica_entrada` y `politica_salida` permiten fijarlo fila por
  fila; ver [Columnas de red del clon y firewall](#columnas-de-red-del-clon-y-firewall).
- **Lote guardado.** Se guarda en el [formato 5](#lote-guardado-archivo-de-lote). **La confirmación «Entiendo que la máquina
  no aceptará conexiones…» nunca se guarda**: al abrir el lote hay que volver a marcarla. Los **perfiles de máquina** no
  guardan el firewall.
- **Ejemplos:** [`mvs-red-firewall.csv`](ejemplos/mvs-red-firewall.csv) y
  [`lote-red-firewall.proxlaunch-lote.json`](ejemplos/lote-red-firewall.proxlaunch-lote.json).

---

## Migrar una máquina desde libvirt

**libvirt** es el programa que usan **virt-manager** y la orden **`virsh`** para manejar máquinas **KVM** en un servidor Linux
que no es Proxmox. Cada máquina de libvirt se describe en un archivo **XML**. Si tienes máquinas así y quieres pasarlas a
Proxmox, ProxLaunch **lee ese XML, te enseña qué se puede trasladar y qué no, y rellena el formulario por ti**. Tú revisas el
resultado, subes los discos y creas la máquina como siempre.

Dos ideas que conviene tener claras desde el principio:

- **ProxLaunch no se conecta a libvirt ni ejecuta nada en tu equipo.** Nunca lanza `virsh` ni `qemu-img`. Solo **lee el archivo
  XML** que tú eliges y te **muestra órdenes de texto** (con un botón **Copiar**) para que las ejecutes tú, en el servidor
  de libvirt, cuando haga falta.
- **Los discos los conviertes y los subes tú.** El XML dice qué discos tiene la máquina, pero no los contiene. ProxLaunch te
  ayuda a elegir (o subir) la imagen de cada disco, igual que en [Usar un disco existente](#usar-un-disco-existente-importar).

![Ventana «Importar desde libvirt» con un archivo XML leído: la lista «Servidor de destino» y la casilla «Conservar la MAC de origen» (desmarcada), la tabla «Concepto · En libvirt · En Proxmox · Estado» con filas como Nombre, Memoria, Tipo de CPU, Arranque y Discos, cada una con su estado («✔ Migrado», «⚠ Aproximado», «– No se migra») y, debajo, el recuadro de avisos y los botones «Cancelar» y «Rellenar el formulario».](img/86-libvirt-vista-previa.png)

*La vista previa de una máquina de libvirt. Nada cambia en el formulario hasta que pulsas **Rellenar el formulario**.*

### Palabras que conviene conocer

| Palabra | Qué es, con un ejemplo |
|---|---|
| **libvirt / KVM** | libvirt es el programa que gestiona máquinas KVM (virtualización de Linux). *Ejemplo:* la máquina que ves en virt-manager. |
| **XML de la máquina** | Un archivo de texto con la configuración de **una** máquina: memoria, procesadores, discos, redes… *Ejemplo:* `app-linux-ejemplo.xml`. |
| **`virsh dumpxml`** | La orden que genera ese archivo. *Ejemplo:* `virsh dumpxml --inactive app-linux-ejemplo > maquina.xml`. |
| **Imagen de disco** | El archivo que contiene el disco (qcow2, raw o vmdk). *Ejemplo:* `app-sistema.qcow2`. |
| **Backing file (disco «en capas»)** | Un disco qcow2 que no está completo: depende de otro archivo base. Proxmox no lo admite; hay que **aplanarlo** a un solo archivo. |
| **Snapshot interno** | Una «foto» del disco guardada dentro del mismo archivo. Al importar solo se copia el estado actual: **las fotos se pierden**. |
| **NVRAM** | La memoria donde el arranque UEFI guarda con qué disco arrancar. No se traslada; Proxmox crea una nueva. |
| **TPM** | Un chip virtual de seguridad (Windows 11 lo pide). Se crea uno **nuevo y vacío**: no se traslada lo que había dentro. |
| **MAC** | La «matrícula» de una tarjeta de red (por ejemplo `52:54:00:12:34:56`). Ver [la dirección MAC](#la-dirección-mac-conservarla-o-no). |

### Qué necesitas

- Una **conexión lista** a un servidor Proxmox. Sin ella la opción sale desactivada: «Conéctate a un servidor para traer una
  máquina de libvirt.» También se desactiva si tienes abierto un [lote por filas](#lote-por-filas) o hay otro asistente o
  trabajo en marcha.
- **El XML de la máquina.** Se genera en el servidor de libvirt (ver el apartado siguiente).
- **Los discos**, convertidos a **un solo archivo** y subidos al servidor Proxmox (o listos en tu equipo para subirlos desde
  ProxLaunch). Se necesitan los mismos permisos y el mismo almacenamiento con contenido «Import» que para
  [importar un disco](#usar-un-disco-existente-importar): ya están en el rol.
- Proxmox 8.4 o posterior (la versión mínima de ProxLaunch).

### Cómo obtener el XML y preparar los discos

Todo esto se hace **en el servidor de libvirt**, no en ProxLaunch. El asistente tiene un enlace **Cómo obtener el XML** que
muestra estas cuatro órdenes con un botón **Copiar** al lado de cada una (solo copian el texto al portapapeles; no las
ejecutan):

| Orden | Para qué sirve |
|---|---|
| `virsh dumpxml --inactive nombre-de-la-maquina > maquina.xml` | Guarda la descripción de la máquina en un archivo. **No uses `--security-info`**: añadiría las contraseñas al archivo. |
| `virsh domblklist nombre-de-la-maquina` | Lista los discos de la máquina y los archivos que usan. |
| `qemu-img info --backing-chain disco.qcow2` | Comprueba si un disco depende de otra imagen. Si salen **varios archivos**, hay que aplanarlo. |
| `qemu-img convert -O qcow2 entrada.qcow2 salida.qcow2` | **Aplana** el disco en un solo archivo, listo para subirlo a Proxmox. |

![Ventana «Importar desde libvirt» con el enlace «Cómo obtener el XML» abierto: las cuatro órdenes (virsh dumpxml --inactive nombre-de-la-maquina > maquina.xml, virsh domblklist, qemu-img info --backing-chain y qemu-img convert) con su explicación y un botón «Copiar» junto a cada una.](img/87-libvirt-como-obtener-xml.png)

*Cada orden se puede copiar con su botón **Copiar**. ProxLaunch nunca las ejecuta.*

Consejos:

- **Apaga la máquina original** antes de copiar sus discos: una copia hecha con la máquina encendida puede quedar
  inconsistente.
- Si la máquina tiene **instantáneas o discos «en capas»**, aplana el disco con `qemu-img convert` (sin la opción `-B`).
- Un disco **raw** o **vmdk** también sirve, pero ProxLaunch no puede comprobar si depende de otro archivo; si Proxmox lo
  rechaza, aplánalo.
- El XML **no debe llevar contraseñas**. ProxLaunch nunca lee la contraseña de la consola (VNC o SPICE) que pueda traer el
  archivo, pero tú no compartas ese archivo.

### Paso a paso

1. Abre el asistente con **Archivo > Importar desde libvirt…**, o con el botón **Rellenar desde un XML de libvirt…** del
   origen **Usar un disco existente**. Se abre la ventana **Importar desde libvirt**: «Elige el archivo XML de una máquina de
   libvirt (la que genera «virsh dumpxml»). Aquí solo se revisa: el formulario no cambia hasta que pulses «Rellenar el
   formulario». Nada del archivo se guarda.»
2. Pulsa **Elegir archivo XML…** y elige tu `maquina.xml`. Mientras lo lee verás «Leyendo el archivo…». Se lee **solo ese
   archivo**, de hasta 4 MiB.
3. Elige el **Servidor de destino** (los nodos del formulario; en un clúster, el que usarás). Sirve para comprobar el tipo de
   procesador y las redes.
4. Decide si marcas **Conservar la MAC de origen** (por defecto está **desmarcada**; ver
   [la dirección MAC](#la-dirección-mac-conservarla-o-no)).
5. Revisa la **vista previa** (ver abajo). Si todo está bien, pulsa **Rellenar el formulario**. Si el formulario ya tenía datos
   tuyos, ProxLaunch pregunta antes (**Reemplazar lo que escribiste**): «El formulario ya tiene datos tuyos. Al rellenarlo se
   reemplazan el nombre, la CPU, la memoria, los discos y las redes por los de la máquina de libvirt.» **Reemplazar** o
   **Cancelar**.
6. En la ventana principal verás «Formulario rellenado desde libvirt. Elige la imagen de cada disco.» Falta **elegir la imagen
   de cada disco** (ver [Una imagen por disco](#una-imagen-por-disco)) y revisar el resto.
7. Pulsa **Crear máquina** como siempre. Antes verás el [resumen](#el-resumen-con-lo-nuevo-de-la-versión-09).

### La vista previa: qué se traslada y qué no

La tabla tiene cuatro columnas: **Concepto**, **En libvirt**, **En Proxmox** y **Estado**. El estado se escribe con palabras y
un símbolo (no depende solo del color):

| Estado | Qué significa |
|---|---|
| **✔ Migrado** | Se traslada tal cual. |
| **⚠ Aproximado** | Se traslada con un cambio o una aproximación; lee el aviso. Ejemplo: un modelo de CPU sin equivalente exacto. |
| **– No se migra** | Proxmox no puede o ProxLaunch no lo traslada; **se pierde** salvo que lo repongas a mano. Ejemplo: la pantalla remota, el sonido. |
| **✖ Bloquea** | Hay algo que impide rellenar. **Rellenar el formulario** queda desactivado y la ventana te dice «Rellenar el formulario» no está disponible por esto: con cada motivo, a la vista (no solo al pasar el ratón). |

Debajo de la tabla, un recuadro reúne los **avisos y explicaciones** de cada fila. Si cambias el **Servidor de destino** o la
casilla de la MAC, la tabla se recalcula.

Qué se traslada y qué no, en llano:

| En libvirt | En Proxmox |
|---|---|
| **Nombre** | Nombre de la máquina, limpiado para que sea un nombre válido (espacios a guiones, sin símbolos raros). *Ejemplo:* «Web Server #1 (prod)» pasa a `Web-Server-1-prod`. Si no queda nada válido, `migrada`. |
| **Memoria** | La misma, redondeada hacia arriba a MiB. Mínimo 16 MiB. |
| **Procesadores** | Sockets y núcleos. Si la máquina usaba hilos (hyper-threading), se multiplican los núcleos y te avisa. |
| **Tipo de CPU** | `host` si usaba «host-passthrough» (avisa: no permite mover la máquina entre servidores distintos). Un modelo concreto sin equivalente exacto pasa a la CPU por defecto o a una parecida (**Aproximado**). Las opciones avanzadas de CPU **no se trasladan**. |
| **Arranque** | UEFI (OVMF) si la máquina arrancaba con UEFI; si no, SeaBIOS. La **NVRAM no se traslada**. |
| **TPM** | Se activa un TPM v2.0 **nuevo y vacío**. |
| **Discos** | Un disco de Proxmox por cada disco de libvirt, con su tipo de conexión (VirtIO, SCSI, SATA, IDE). Ver [Una imagen por disco](#una-imagen-por-disco). Los CD y disquetes **no se trasladan**. |
| **Tarjetas de red** | Una tarjeta por cada una de libvirt (VirtIO, o e1000 si la origen lo era), con VLAN, MTU y límite de velocidad si los traía. La red (bridge) la eliges tú. |
| **Sistema operativo** | Se propone Linux, Windows 10, Windows 11 u «Otro», según lo que diga el XML. Si no está claro, se marca **Aproximado** y puedes cambiarlo. |
| **Agente de la máquina** | Se activa el agente invitado si el XML lo traía. |
| Pantalla remota, sonido, vigilante (watchdog), generador de números, consolas serie… | **No se migra.** |
| Tarjetas PCI o dispositivos USB físicos (`hostdev`) | **No se migra.** Si necesitas uno, usa [Hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas) (necesita que tu administrador haya creado un mapeo). |

**Un XML que ProxLaunch no acepta.** Estos son los mensajes de la lectura, y qué hacer:

| Mensaje | Qué hacer |
|---|---|
| El archivo es demasiado grande para ser la descripción de una máquina (…). El límite es de 4 MiB. ¿Es el archivo correcto? | Elige el XML de la máquina, no un disco ni otro archivo. |
| El archivo contiene instrucciones que ProxLaunch no acepta por seguridad (DOCTYPE o ENTITY). Un XML normal de libvirt no las trae; vuelve a generarlo con «virsh dumpxml». | Genera el XML de nuevo con `virsh dumpxml`. |
| No pude leer el archivo como la descripción de una máquina de libvirt (…). Genera uno nuevo con «virsh dumpxml --inactive nombre > maquina.xml». | El archivo está incompleto, mal formado o no es un XML de libvirt. |
| Esta máquina no es de tipo KVM (…); ProxLaunch solo sabe traer máquinas KVM. | Máquinas Xen, LXC, etc. no se pueden traer. |
| La máquina es … pero el servidor … es …. Elige un servidor del mismo tipo. | La máquina es de otra arquitectura (por ejemplo ARM64 y el servidor es x86). Elige otro **Servidor de destino**. |
| Esta máquina usaba emulación completa (sin KVM). En Proxmox se creará con KVM y puede comportarse distinto. | Aviso; revisa que arranque. |

**Avisos que verás en las filas** (casi todos en **Aproximado** o **No se migra**; ninguno impide rellenar):

- «La memoria de arranque (NVRAM) no se traslada. Si la máquina no arranca, entra al menú UEFI (Esc al arrancar) y añade la
  entrada de arranque, por ejemplo \EFI\ubuntu\shimx64.efi.»
- «El TPM se crea nuevo (v2.0); su contenido no se traslada (BitLocker y claves guardadas se pierden).»
- «La CPU «…» no tiene equivalente exacto en Proxmox; uso «…». Las opciones avanzadas de CPU no se trasladan.»
- «El tipo de disco «…» no existe en la app; uso «…». En Windows necesitas los drivers VirtIO.» (también para una tarjeta de
  red de un modelo antiguo).
- «No estoy seguro del sistema operativo («…»). Elige el tipo correcto en la lista.»
- «Estos elementos no se trasladan: …. Si necesitas una tarjeta PCI o USB, usa «Hardware del clúster».»
- «Este archivo contiene contraseñas (VNC/SPICE). No las he leído; no compartas el archivo y, si lo subiste a algún sitio,
  cámbialas.»

**Redes.** Si en el servidor de destino existe un bridge con **el mismo nombre** que usaba la máquina (por ejemplo `vmbr0`),
se propone ya elegido. Si no, la tarjeta queda **sin red** y **Crear** no se habilita hasta que elijas una. Dos casos
frecuentes: «La tarjeta 0 era la red NAT de libvirt, que Proxmox no tiene. Elige un bridge o una red virtual del servidor.» y
«La tarjeta 0 usaba una conexión directa a la tarjeta física (macvtap), que Proxmox no tiene. Elige un bridge del servidor.»

### Una imagen por disco

Cada disco de la máquina de libvirt es una fila de la tabla de **Discos** del formulario. El primero (o el marcado como de
arranque) es el **disco del sistema**: su imagen se elige con **Elegir disco…**, como siempre. Para los demás aparece el
apartado **Imagen de cada disco que no es el del sistema**, con una fila por disco: su nombre (por ejemplo «Disco 2
(virtio1)»), la imagen elegida y dos controles:

| Control | Qué hace |
|---|---|
| **Elegir imagen…** | Abre el catálogo de imágenes del servidor, con **Subir desde mi equipo…** y **Descargar en el servidor…** (ver [Transferencias](#transferencias-subir-y-descargar-archivos)). |
| **Crear vacío** | En lugar de importar una imagen, crea un disco **nuevo y vacío** del tamaño que tenga la fila. Útil para un disco de datos que ya no necesitas copiar. Elegir una imagen y marcar **Crear vacío** se excluyen: manda la última elección. |

Mientras no elijas, la fila dice «Sin imagen elegida» y la máquina **no se puede crear**: «Elige la imagen del disco «…» (o
márcalo «Crear vacío» o «No migrar»). El disco del sistema no se puede omitir.» Una vez elegida se ve su nombre; con **Crear
vacío**, «Se creará vacío».

![Formulario en el origen «Usar un disco existente» tras rellenar desde libvirt: la imagen del disco del sistema «debian-12-generic.qcow2» y, en «Imagen de cada disco que no es el del sistema», dos filas: «Disco 2 (virtio1)» con la imagen «ubuntu-24.04-cloudimg.qcow2» y «Disco 3 (virtio2)» con el texto «Se creará vacío» y la casilla «Crear vacío» marcada.](img/88-libvirt-imagenes-por-disco.png)

*Un disco con su imagen y otro que se creará vacío.*

- **ProxLaunch propone la imagen por ti** cuando en el almacenamiento «Import» del servidor **ya hay un archivo con el mismo
  nombre** que el de la máquina original (por ejemplo `app-datos.qcow2`). Queda elegida, pero **compruébalo**: ProxLaunch no
  puede mirar dentro de una imagen que ya está en el servidor y lo dice («No puedo comprobar si «…» depende de otra imagen. Si
  Proxmox la rechaza, aplánala con: qemu-img convert -O qcow2 origen.qcow2 plano.qcow2.»).
- **Varios discos.** Se admiten todos los que quepan en cada tipo de conexión: hasta 31 SCSI, 16 VirtIO, 6 SATA y 4 IDE. Si no
  caben: «Hay N discos … y ese tipo admite como máximo M. Cambia el tipo de algunos discos.»
- **Espacio.** ProxLaunch suma el tamaño de **todos** los discos y avisa si no caben en el almacenamiento destino: «Los discos
  necesitan … y en «…» quedan ….»
- **Discos que no son archivos.** Un disco de red, un directorio o una unidad de bloque no se puede traer: «El disco «…» es de
  tipo …; ProxLaunch solo sabe traer discos que sean archivos. Copia su contenido a un archivo y elige ese.»
- **Un lote de varias copias** usa **las mismas imágenes** en cada copia (cada copia las importa por separado, así que ocupa
  espacio propio).

**Imágenes con problemas.** Al elegir una imagen **qcow2 de tu equipo** ProxLaunch lee solo su cabecera y avisa:

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Este disco depende de otro archivo (backing file) y Proxmox no lo admite. Aplánalo antes con: qemu-img convert -O qcow2 origen.qcow2 plano.qcow2 (sin la opción -B). | **Bloquea.** El disco está «en capas». | Aplánalo con la orden indicada y elige el archivo nuevo. |
| Este disco tiene fotos (snapshots) internas. Solo se copia el estado actual; las fotos se pierden. | Aviso; se puede seguir. | Nada, o guarda aparte lo que necesites. |
| libvirt indica que el disco «…» puede depender de otra imagen. Asegúrate de usar una imagen aplanada. | Aviso del XML. | Comprueba con `qemu-img info --backing-chain`. |

### La dirección MAC: conservarla o no

La **MAC** identifica a una tarjeta de red. **Por defecto la máquina nueva recibe una MAC nueva**, que genera Proxmox; es lo
más seguro. Marca **Conservar la MAC de origen** solo si necesitas que la máquina conserve la misma (por ejemplo, porque tu
DHCP le da una IP según su MAC o por una licencia atada a la tarjeta).

- Al marcarla verás: «Apaga la máquina original antes de encender la nueva: dos máquinas con la misma MAC en la misma red se
  estorban.»
- **Solo con una copia.** Con varias copias se repetiría la MAC: «No puedes conservar la MAC si creas N copias (se repetiría).
  Crea una sola o usa una MAC nueva.» La casilla sale desactivada.
- Cada tarjeta que trae MAC en el XML tiene su casilla **Conservar la MAC de origen** en la tabla de **Redes** del formulario
  (con la MAC entre paréntesis, por ejemplo `52:54:00:12:34:56`); puedes decidir tarjeta por tarjeta. Sin MAC en el XML, no hay
  casilla.
- Formato: `52:54:00:ab:cd:ef` con el primer byte **par**. Si no, «La MAC «…» no es válida (usa el formato 52:54:00:ab:cd:ef y que
  el primer byte sea par).»
- Si la MAC ya está en una máquina del clúster que ProxLaunch ha leído, avisa: «La MAC conservada «…» ya la usa la máquina N del
  clúster. Si la máquina original sigue encendida habrá un conflicto de red.»

### El resumen con lo nuevo de la versión 0.9

El **Resumen** muestra líneas nuevas solo cuando las usas: **Discos importados** («disco 2: copia de «app-datos.qcow2»; disco
3: vacío»), **MAC conservada** («net0 (52:54:00:12:34:56)»), **Hardware del clúster** (con **Tipo de máquina** `q35` si hay una
tarjeta PCIe), **CPU** («personalizada «custom-ejemplo»») y, en un servidor ARM64, **Servidor** y **Valores adaptados a
ARM64**. Si no usas nada de esto, el resumen es el de siempre.

![Resumen de una máquina traída de libvirt con las líneas nuevas de la versión 0.9: «Discos importados» (disco 2: copia de «ubuntu-24.04-cloudimg.qcow2»; disco 3: vacío), «MAC conservada» (net0 con su MAC), «Hardware del clúster» (tarjeta PCI «gpu-ejemplo» con «pcie, pantalla principal» y USB «llave-ejemplo»), «Tipo de máquina» q35 y los avisos correspondientes.](img/93-resumen-fase-d.png)

*El resumen enseña lo que ProxLaunch va a pedir a Proxmox con lo nuevo de la 0.9. Los datos son inventados.*

### Qué se guarda (y qué no)

- **El XML y su contenido no se guardan** en ningún archivo, ni la ruta del archivo. La ruta tampoco se recuerda.
- Un **lote guardado** de una máquina traída de libvirt lleva las imágenes de cada disco y, si la elegiste, la MAC conservada:
  se escribe en el **formato 6** (ver [Lote guardado](#lote-guardado-archivo-de-lote)). Ejemplo:
  [`lote-libvirt.proxlaunch-lote.json`](ejemplos/lote-libvirt.proxlaunch-lote.json).
- Un **perfil** guarda el hardware (CPU, memoria, tipo de arranque, discos y redes), pero **no** las imágenes, las rutas ni la
  MAC.
- El **CSV** no importa XML ni varias imágenes: una fila con origen `importar` usa una sola imagen, como antes.

### Si algo sale mal

- **No arranca después de migrar.** Entra a la consola de la máquina en Proxmox. Con UEFI, la memoria de arranque (NVRAM) es
  nueva: pulsa **Esc** al arrancar, entra al menú UEFI y añade la entrada de arranque del sistema (por ejemplo
  `\EFI\ubuntu\shimx64.efi`). En Windows, un disco o una tarjeta de red de tipo VirtIO necesitan los drivers de virtio-win
  (ProxLaunch lo avisa cuando cambia el tipo de un disco o de una tarjeta).
- **La red no funciona.** Comprueba que elegiste el bridge correcto y, si conservaste la MAC, que apagaste la máquina original.
- **Crear no se habilita.** Mira el aviso rojo del formulario: lo más habitual es un disco sin imagen elegida o una tarjeta
  sin red.

---

## Hardware del clúster y CPU personalizadas

Esta sección reúne dos funciones que dependen de lo que tu administrador haya preparado en Proxmox. Las dos son
**opcionales**: si no las usas, las máquinas se crean exactamente como en la 0.8.

- **Hardware del clúster:** darle a la máquina una **tarjeta PCI** (por ejemplo, una gráfica) o un **dispositivo USB** (por
  ejemplo, una llave de licencias) del servidor.
- **CPU personalizadas:** elegir un tipo de procesador «a medida» que el administrador definió para todo el clúster.

### Palabras que conviene conocer

| Palabra | Qué es, con un ejemplo |
|---|---|
| **Mapeo de recursos** | Un nombre que el administrador le pone a una tarjeta PCI o a un dispositivo USB de un servidor, para que **puedas dárselo a una máquina sin ser administrador**. *Ejemplo:* `gpu-ejemplo` (una gráfica) y `llave-ejemplo` (una llave USB de licencias). Se crean en **Datacenter → Mapeo de recursos**. |
| **PCI / PCIe** | La ranura de la placa donde van las tarjetas (gráficas, tarjetas de red, controladoras). PCIe es la versión moderna; casi todas las gráficas actuales lo son. |
| **USB** | Un dispositivo conectado por USB al servidor. *Ejemplo:* una llave de licencias. |
| **Passthrough (paso directo)** | Entregar una pieza física del servidor **entera** a una máquina virtual, para que la use como si fuera suya. Mientras la máquina esté encendida, **nadie más** puede usarla. |
| **Gráfica principal** | La tarjeta pasa a ser la pantalla de la máquina: necesitas conectar un monitor a la propia tarjeta; la consola de Proxmox deja de mostrar imagen. |
| **q35** | Un tipo de máquina virtual moderno que las tarjetas PCIe necesitan. ProxLaunch lo pone por ti. |
| **Migración en vivo** | Mover una máquina **encendida** a otro servidor sin apagarla. Con una tarjeta o un USB asignados normalmente no es posible. |
| **Modelo de CPU personalizado** | Un procesador «a medida» definido por el administrador para todo el clúster. *Ejemplo:* `custom-ejemplo`. Su nombre siempre empieza por `custom-`. |

### Qué necesita tu cuenta

- El administrador tiene que haber **creado el mapeo** y haberte dado el permiso **`Mapping.Use`** sobre él (rol
  `PVEMappingUser`). No forma parte del rol `ProxLaunchCreador`. Ver
  [Privilegios de la versión 0.9](#privilegios-opcionales-no-forman-parte-del-rol).
- Además, `VM.Config.HWType` (ya está en el rol).
- **Sin permiso**, ese mapeo aparece **desactivado** en la lista con el motivo («Falta el permiso Mapping.Use en
  /mapping/pci/gpu-ejemplo»). Si no tienes permiso sobre ninguno, la sección entera queda desactivada con la explicación y
  se te da la orden que debe ejecutar el administrador (ver [La orden para el administrador](#la-orden-para-el-administrador)).
  ProxLaunch **solo ve los mapeos sobre los que tienes algún permiso**: si el administrador creó uno y no lo ves, falta el
  permiso.
- «Qué puedo hacer en este servidor» tiene la fila **Usar tarjetas PCI y USB del clúster** (y **Usar modelos de CPU
  personalizados**): **Sí**, **No** o **No lo sé**, con el motivo.

![Ventana «Qué puedo hacer en este servidor» con las tres filas nuevas de la versión 0.9: «Saber si un servidor es ARM», «Usar tarjetas PCI y USB del clúster» y «Usar modelos de CPU personalizados», cada una con su estado y, si algo falta, el permiso y la orden que debe ejecutar el administrador.](img/92-capacidades-fase-d.png)

*Las tres filas de la versión 0.9 en **Qué puedo hacer en este servidor**.*

### El grupo «Hardware del clúster»

Está en el formulario y se ve igual en modo básico y avanzado. Empieza con una explicación («Un mapeo es un nombre que el
administrador le pone a una tarjeta PCI (por ejemplo, una gráfica) o a un dispositivo USB (por ejemplo, una llave de licencias)
del servidor, para que puedas dárselo a una máquina sin ser administrador.») y una casilla:

1. Marca **Dar a la máquina tarjetas PCI o USB del clúster**. ProxLaunch lee entonces los mapeos del clúster («Leyendo los
   mapeos del clúster…»). Se leen **una sola vez por conexión**, solo cuando abres la sección.
2. Pulsa **Añadir tarjeta PCI** o **Añadir dispositivo USB** y elige un mapeo en la lista (**Elige un mapeo**). Cada mapeo se
   ve así: `gpu-ejemplo — Tarjeta gráfica de la sala de pruebas (en pve1, pve2)`, con los servidores donde existe.
3. Marca las opciones que necesite (ver la tabla).
4. Repite para más dispositivos. **Quitar** borra una fila. **Releer** vuelve a leer los mapeos del clúster.

![Grupo «Hardware del clúster» del formulario: la casilla «Dar a la máquina tarjetas PCI o USB del clúster» marcada, una fila de tarjeta PCI con el mapeo «gpu-ejemplo» y las casillas «Es una tarjeta PCIe» y «Es la gráfica principal» marcadas, una fila USB con «llave-ejemplo», y los botones «Añadir tarjeta PCI», «Añadir dispositivo USB» y «Releer» junto a los avisos.](img/89-seccion-hardware-cluster.png)

*Una gráfica PCIe como pantalla principal y una llave USB. Los nombres son inventados.*

| Opción | Se aplica a | Para qué sirve | Defecto | Notas |
|---|---|---|---|---|
| **Es una tarjeta PCIe** | PCI | La tarjeta es PCIe (la mayoría de gráficas modernas). | Desmarcada | Obliga al tipo de máquina **q35**: ProxLaunch lo pone por ti y lo avisa («La tarjeta PCIe necesita el tipo de máquina «q35»; lo pongo yo.»). No existe en servidores ARM64. |
| **Es la gráfica principal** | PCI | La tarjeta física es la pantalla principal de la máquina. | Desmarcada | Necesita **Es una tarjeta PCIe** («Para usar la tarjeta como gráfica principal, marca también «Es una tarjeta PCIe».»). La consola de Proxmox deja de mostrar pantalla («pongo «sin pantalla virtual»»): conecta un monitor a la tarjeta. |
| **Mostrar la ROM** | PCI | Enseña a la máquina la ROM de la tarjeta. | **Marcada** | Desmárcala solo si el sistema no arranca o la tarjeta falla al iniciarse. |
| **Mantener el controlador del servidor** | PCI | El servidor conserva el controlador de la tarjeta mientras la máquina está apagada. | Desmarcada | Solo con **Proxmox 9.1 o posterior** (si no, no se ofrece: «Necesita Proxmox 9.1 o posterior.»). |
| **USB 3** | USB | Presenta el dispositivo como USB 3 (más rápido). | Desmarcada | Una llave de licencias suele funcionar igual en USB 2. |

**Límites.** Hasta **16 tarjetas PCI** y **5 dispositivos USB** por máquina («Ya tienes 16 tarjetas PCI, el máximo de una
máquina.»). No puedes elegir el mismo mapeo dos veces en la misma máquina: «El mapeo «…» está dos veces en la misma máquina;
quita una.»

### Lo que ProxLaunch comprueba

- **Que el mapeo existe en cada servidor del lote.** «El mapeo «gpu-ejemplo» no tiene dispositivo en pve3. Quita esos servidores
  del lote o elige otro mapeo.» Un mapeo que ya no existe (por ejemplo, al abrir un lote guardado en otro servidor): «El mapeo
  «…» ya no existe en este servidor. Elige otro.»
- **Que Proxmox lo da por válido en ese servidor** (la comprobación **por nodo**, que se hace una vez por mapeo y servidor, no
  una por máquina): «Proxmox dice que el mapeo «…» no es válido en pve1: …. Avisa al administrador.» (suele significar que
  cambió el hardware del servidor). Si no se pudo comprobar: «No pude comprobar si el mapeo «…» es válido en …. Lo intentaré
  igualmente al crear la máquina.» No bloquea.
- **Un dispositivo por máquina encendida.** Una tarjeta física solo puede usarla **una máquina encendida a la vez**. Si el lote
  tiene más máquinas en un servidor que dispositivos, avisa: «Solo podrán arrancar 2 de las 5 máquinas de pve1 a la vez con el
  mapeo «gpu-ejemplo»: cada dispositivo lo usa una sola máquina encendida.» Las máquinas se **crean todas**; lo que no cabe es
  encenderlas a la vez.
- **Sin migración en vivo:** «Con hardware asignado la máquina no se podrá migrar encendida a otro servidor.» (salvo mapeos que
  admiten migración en vivo, que la lista marca como «[admite migración en vivo]»).
- **Permiso:** «Falta el permiso «Mapping.Use» en /mapping/pci/gpu-ejemplo.»
- **ProxLaunch nunca asigna un dispositivo por su dirección real** (solo mapeos con nombre), porque eso solo lo puede hacer el
  administrador.

### Plantillas y clones con hardware

- Si **clonas una plantilla que ya trae mapeos**, ProxLaunch avisa: «La plantilla usa mapeos (…); necesitas «Mapping.Use» en
  ellos y no podrán arrancar dos copias a la vez con el mismo dispositivo.»
- Si la plantilla trae un dispositivo **asignado directamente** (sin mapeo), **no se puede clonar**: «La plantilla usa
  dispositivos asignados directamente; solo el administrador puede clonarla. Crea una plantilla con mapeos.»
- Al clonar, el hardware se aplica **después de clonar**, en un paso aparte («asignar el hardware del clúster»). Si ese paso
  falla, la máquina queda creada pero **no se enciende**, y puedes usar **Reintentar ajustes**. Causas conocidas: «La plantilla ya
  usa todas las ranuras PCI o USB que admite una máquina; quita alguna del hardware del clúster o elige otra plantilla.» y «Uno de
  los mapeos elegidos ya no es válido; revisa el hardware del clúster y reintenta.»

### Si Proxmox lo rechaza al crear o encender

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| No tienes permiso para usar el mapeo «…» (falta «Mapping.Use» en /mapping/pci/…). Pide al administrador que te lo dé. | Falta el permiso. | Pásale al administrador la ruta indicada (ver [Permisos](#privilegios-opcionales-no-forman-parte-del-rol)) o la [orden que muestra el formulario](#la-orden-para-el-administrador). |
| El mapeo «…» no tiene dispositivo en este servidor (…). | El mapeo no existe en el servidor donde se creó la máquina. | Elige otro servidor o mapeo. |
| El hardware del servidor cambió y el mapeo «…» ya no es válido. Avisa al administrador. | El administrador debe revisar el mapeo. | Avísale. |
| La tarjeta PCIe del mapeo «…» necesita que la máquina sea de tipo «q35». | La máquina no es q35. | Marca **Es una tarjeta PCIe** o cambia el tipo de máquina. |
| El dispositivo USB del mapeo «…» ya lo usa otra máquina encendida. | Un USB mapeado solo admite una máquina encendida por servidor. | Apaga la otra o usa otro dispositivo. |

Cuando Proxmox da un texto propio, ProxLaunch lo muestra a continuación («Proxmox dijo: …»), siempre saneado y recortado.

### CPU personalizadas

Con el modo **avanzado**, la lista **Tipo de CPU** gana un grupo **Personalizados del clúster** con los modelos `custom-…` que
el administrador definió (por ejemplo `custom-ejemplo`). Se leen **por servidor**, solo cuando eliges nodo, y **solo se ofrecen
los que existen en todos los servidores donde se crearán las máquinas**.

![Lista «Tipo de CPU» desplegada con los tipos fijos (x86-64-v2-AES, x86-64-v3, host, kvm64…) y, debajo, el grupo «Personalizados del clúster» con «custom-ejemplo» y «custom-laboratorio»; «custom-ejemplo» está elegido.](img/90-cpu-personalizada.png)

*La lista **Tipo de CPU** con el grupo **Personalizados del clúster**.*

| Aviso | Qué significa |
|---|---|
| «1 modelo no se muestra por no existir en todos los servidores.» (plural: «N modelos no se muestran por no existir en todos los servidores.») | Hay modelos que solo existen en algunos nodos del lote; no se ofrecen para no fallar a mitad. |
| El clúster no tiene CPUs personalizadas que puedas usar. | No hay ninguna, o falta el permiso. |
| No pude leer las CPUs personalizadas del servidor; solo se ofrecen los tipos fijos. | Falló la lectura (por ejemplo, un 403). Puedes seguir con los tipos fijos. |
| En servidores ARM64 de esta versión de Proxmox no se pueden listar las CPUs personalizadas. | Limitación de la versión de Proxmox. |
| La CPU personalizada «…» no existe en pve2. Elige otra o pide al administrador que la cree. | Pasa al abrir un perfil, un lote guardado o un CSV con un modelo que este clúster no tiene. |
| No pude leer las CPUs personalizadas del servidor; no puedo asegurar que «…» exista. | Aviso: podrás crear, pero Proxmox puede rechazarlo. |

**Permisos de las CPU personalizadas** (ver [Privilegios de la versión 0.9](#privilegios-opcionales-no-forman-parte-del-rol)):

- **Proxmox 8.4 a 9.1:** `Sys.Audit` en `/nodes` (ya está en el rol) y `VM.Config.CPU` (también).
- **Proxmox 9.2:** `Mapping.Use` en `/mapping/cpu/<modelo>`. Si falta, Proxmox responde «No tienes permiso para usar la CPU
  personalizada «…» (falta «Mapping.Use» en /mapping/cpu/…). Pide al administrador que te lo dé.»

Si falta alguno de estos permisos, debajo de **Tipo de CPU** (modo avanzado) aparece qué pedir: ver
[La orden para el administrador](#la-orden-para-el-administrador).

Un **perfil** guarda el tipo de CPU (también `custom-…`), pero **no guarda los mapeos** (dependen del clúster). En un CSV se
escribe en la columna `tipo_cpu`.

### La orden para el administrador

Desde la 0.10.0, cuando te falta un permiso de mapeo o de CPU personalizada, el propio formulario muestra un bloque de aviso
que dice qué pedir. En los mapeos y en las CPU de Proxmox 9.2 incluye la orden `pveum` completa, con tu usuario, y un botón
para copiarla. **ProxLaunch nunca ejecuta esas órdenes**: tú se las pasas al administrador y él las ejecuta en un servidor de
Proxmox.

**Dónde aparece:**

| Qué falta | Dónde sale el bloque | Qué pide |
|---|---|---|
| `Mapping.Use` en todos los mapeos (la sección está desactivada) | En el grupo **Hardware del clúster**, encima de la casilla. | Una orden para `/mapping/pci` y otra para `/mapping/usb`. El texto explica cómo dar solo un mapeo. |
| `Mapping.Use` en algún mapeo concreto, de la lista o ya elegido | En el mismo grupo, debajo de los botones (con la casilla marcada). | La orden de cada mapeo, `/mapping/pci/<mapeo>` o `/mapping/usb/<mapeo>`. |
| CPU personalizada, **Proxmox 9.2** | Debajo de **Tipo de CPU** (modo avanzado). | Con un modelo `custom-…` elegido, `/mapping/cpu/<modelo>` (el nombre va sin `custom-`). Sin permiso sobre ningún modelo, `/mapping/cpu`. |
| CPU personalizada, **Proxmox 8.4 a 9.1** | Debajo de **Tipo de CPU** (modo avanzado). | Solo el texto, **sin orden ni botón**: `Sys.Audit` en `/nodes` (por ejemplo, el rol `PVEAuditor` en `/`) o `VM.Config.CPU` en `/vms` (por ejemplo, el rol `PVEVMAdmin` en `/vms`), según cuál falte. |

**Ejemplo.** Si `ana@pve` no tiene permiso sobre el mapeo `gpu-ejemplo`, el bloque dice:

> Para que ana@pve pueda usar el mapeo «gpu-ejemplo», el administrador ejecuta en un servidor de Proxmox: pveum acl modify
> /mapping/pci/gpu-ejemplo --roles PVEMappingUser --users ana@pve. Para todos los mapeos de este tipo: /mapping/pci.

y el botón **Copiar la orden** deja en el portapapeles solo esto, en texto plano:

```text
pveum acl modify /mapping/pci/gpu-ejemplo --roles PVEMappingUser --users ana@pve
```

**Con un API Token.** Si te conectaste con un token (por ejemplo `ana@pve!lab`), el texto añade «Si el token tiene la
separación de privilegios activada, hace falta también la segunda orden: …» y el botón pasa a llamarse **Copiar las
órdenes**. Copia una orden por línea:

```text
pveum acl modify /mapping/pci/gpu-ejemplo --roles PVEMappingUser --users ana@pve
pveum acl modify /mapping/pci/gpu-ejemplo --roles PVEMappingUser --tokens ana@pve!lab
```

La segunda hace falta si el token tiene la separación de privilegios activada. Ni el texto ni lo que se copia incluyen nunca el
**secreto** del token, solo su identificador.

![Grupo «Hardware del clúster» en una conexión con el token «ana@pve!lab»: debajo de los botones, el aviso para los mapeos sin permiso «gpu-ejemplo» y «llave-ejemplo», con las órdenes pveum con --users y --tokens, y el botón «Copiar las órdenes».](img/96-orden-admin-mapeos.png)

**Varios mapeos sin permiso.** El bloque detalla como mucho **3 mapeos**. Si hay más, añade «Hay más mapeos sin permiso (N);
«Copiar las órdenes» las incluye todas.», donde N es el número de los que no se detallan. El botón copia las órdenes de todos:
primero, para cada mapeo, la de `--users` y, si usas token, la de `--tokens`.

**Cuando no se puede copiar.** Las órdenes solo se arman con valores seguros para escribirlos en una consola. Si alguno no lo
es (por ejemplo, lleva espacios o símbolos especiales), el texto muestra un marcador en su lugar y esa orden no se copia:

| Valor no seguro | Marcador en el texto | Botón |
|---|---|---|
| Tu usuario | `usuario@pve` | No aparece. |
| El identificador de un mapeo | `<mapeo>` | Copia solo las órdenes de los demás mapeos; si no queda ninguna, no aparece. |
| El nombre de una CPU personalizada (9.2) | `<modelo>` | No aparece. |

Si lo único que no es seguro es el nombre del token, se ofrece solo la orden del usuario (`--users`).

Puedes además seleccionar el texto del bloque con el ratón o el teclado.

### En lotes, CSV y archivos

- **Lote.** Las mismas tarjetas y dispositivos para todas las máquinas del lote. En el **Resumen**, la línea **Hardware del
  clúster**: «tarjeta PCI «gpu-ejemplo» (pcie, pantalla principal), USB «llave-ejemplo»» y, con PCIe, **Tipo de máquina: q35**.
- **CSV.** Las columnas `mapeo_pci` y `mapeo_usb` (ids separados por `;`) permiten fijarlo fila por fila (ver
  [Columnas de hardware del clúster](#columnas-de-hardware-del-clúster)). Ejemplo:
  [`mvs-hardware-cluster.csv`](ejemplos/mvs-hardware-cluster.csv).
- **Lote guardado.** Guarda los mapeos y sus opciones en el [formato 6](#lote-guardado-archivo-de-lote).
- **Perfiles.** No guardan mapeos.

---

## Servidores ARM64 (experimental)

> **Experimental.** ProxLaunch **nunca se ha probado en un servidor ARM64 real**. Lo que se explica aquí funciona *en teoría*
> y está verificado solo con respuestas simuladas. Puede que la máquina **no arranque**. Si te pasa, mira su consola en Proxmox.
> No uses esta función para algo importante sin probarla antes.

Los servidores Proxmox casi siempre son **x86** (procesadores Intel o AMD). Existen servidores **ARM64** (también llamados
**aarch64**, como los procesadores de muchos móviles y de algunos servidores). Una máquina virtual de un tipo **solo funciona
en un servidor del mismo tipo**, y las ARM64 necesitan un hardware virtual distinto. ProxLaunch lo adapta por ti.

### Palabras que conviene conocer

| Palabra | Qué es, con un ejemplo |
|---|---|
| **x86 / x86_64** | El tipo de procesador de casi todos los servidores y PC (Intel, AMD). |
| **ARM64 / aarch64** | Otro tipo de procesador. Un servidor ARM64 solo ejecuta máquinas ARM64. |
| **UEFI (OVMF)** | El arranque moderno. En ARM64 es el **único** que existe (no hay SeaBIOS). |
| **Experimental** | Que aún no se ha probado en un servidor real. |

### Cómo reconoce ProxLaunch un servidor ARM64

Al conectar, ProxLaunch averigua el tipo de procesador de **cada servidor** del clúster, sin que hagas nada. Primero mira lo que
dice el propio clúster (Proxmox 9.2) y, si no, pregunta al servidor por su sistema. Para esto último necesita el permiso
**`Sys.Audit`** (ya está en el rol).
Con Proxmox 9.2 o posterior no le hace falta ese permiso: el clúster solo anuncia la arquitectura de los servidores que no
son x86, así que un servidor que no la anuncia es x86 y ProxLaunch no avisa.

- En la lista **Nodo destino**, un servidor ARM64 aparece como **pve-arm (ARM64, experimental)**. Uno x86 sale con su nombre
  de siempre.
- Si no puede saberlo (falta `Sys.Audit`, el servidor no responde…), lo **trata como x86** y te lo dice: «No pude saber si el
  servidor … es x86 o ARM (falta el permiso «Sys.Audit»). Lo trato como x86. Si es ARM64, indícalo en Opciones avanzadas.»
- En el **modo avanzado**, en **Arquitectura de este servidor**, puedes decírselo tú:

| Opción | Qué hace |
|---|---|
| **Detectarla automáticamente** (defecto) | ProxLaunch lo averigua. Debajo ves lo que ha encontrado: «Detectada: ARM64 (por el sistema del servidor).», «No pude saber el tipo de procesador del servidor; lo trato como x86. Si es ARM64, elígelo aquí.» |
| **x86 (Intel o AMD)** | Lo fuerzas a x86. |
| **ARM64 (experimental, sin probar en un servidor arm64)** | Lo fuerzas a ARM64. Se muestra «Elegida por ti: ARM64.» |

![Formulario con el nodo «pve-arm (ARM64, experimental)» elegido en «Nodo destino» y, en modo avanzado, la lista «Arquitectura de este servidor» en «Detectarla automáticamente» con el texto «Detectada: ARM64», el aviso «ARM64: experimental, sin probar en un servidor arm64» y los valores adaptados (tipo de arranque UEFI, tipo de CPU host, conexión de disco SCSI).](img/91-nodo-arm64-experimental.png)

*Un nodo ARM64 elegido: ProxLaunch muestra la marca «experimental» y adapta el hardware.*

### Qué adapta ProxLaunch en un servidor ARM64

Cuando el servidor elegido es ARM64, ProxLaunch cambia **automáticamente** estos valores y te lo cuenta, en un aviso y en el
resumen: «Cambié estos valores porque el servidor es ARM64: tipo de arranque: seabios → ovmf; tipo de CPU: x86-64-v2-AES →
host. Revisa que te sirvan.» (así lo muestra la aplicación, con los nombres técnicos de cada valor)

| Valor | En x86 (como siempre) | En ARM64 |
|---|---|---|
| **Tipo de arranque** | SeaBIOS o UEFI | **Siempre UEFI**, sin tipo de máquina `q35` (se omite). |
| **Tipo de CPU** | `x86-64-v2-AES` y los demás | **`host`** por defecto (también `max`). Los tipos x86 no existen. |
| **Discos** | SCSI, VirtIO, SATA, IDE | Solo **SCSI** (`virtio-scsi-single`) o **VirtIO**. No hay SATA ni IDE. |
| **CD (ISO, drivers, cloud-init)** | En IDE | Como un disco **SCSI**; el de cloud-init, en `scsi1`. |
| **Tarjeta de red** | VirtIO o e1000 | Solo **VirtIO**. |
| **Pantalla** | La de siempre | Pantalla virtual **VirtIO**. |
| **TPM** | v2.0 | v2.0 (igual). Las claves de arranque seguro se preparan solo para Windows. |
| **Tarjetas PCIe** | Sí | **No**: en ARM64 no existe el tipo de máquina q35. |

- **Opciones que desaparecen.** En un servidor ARM64 la interfaz **oculta** las opciones IDE, SATA, SeaBIOS, los tipos de CPU
  x86 y la tarjeta e1000, y las que quedan fijas se ven desactivadas con el motivo («en ARM64 el firmware es siempre UEFI»). En
  **Hardware del clúster**, **Es una tarjeta PCIe** y **Es la gráfica principal** salen desactivadas: «No disponible en
  servidores ARM64: allí no existe el tipo de máquina «q35».»
- **Un valor que no se puede adaptar** es un error: «…» no existe en servidores ARM64 (…). Elige …. Por ejemplo, un CSV que
  pida `sata` o `seabios` para una fila de un nodo ARM64, o una tarjeta PCIe.
- **Perfiles, lotes guardados y CSV hechos para x86** se abren en un nodo ARM64 **sin error**: los valores x86 se adaptan en
  memoria y se listan en el aviso de arriba. **El archivo no cambia** hasta que lo guardes tú.
- **CPU personalizadas** en ARM64: ver [CPU personalizadas](#cpu-personalizadas).

### Lo que no se mezcla

- **Un lote usa servidores de un solo tipo.** Si eliges nodos x86 y ARM64 a la vez: «Un lote no puede mezclar servidores x86 y
  ARM64 (pve1 es x86; pve-arm es ARM64). Crea un lote para cada tipo.» En el reparto automático, los nodos de otro tipo no se
  eligen; con nodos elegidos a mano, es un error; y en un CSV el error se asocia a la fila que corresponde.
- **No se clona una plantilla de otro tipo.** «La plantilla «…» es de un servidor x86 y no se puede clonar en pve-arm (ARM64).
  Elige un servidor del mismo tipo.» (y a la inversa). Para clonar en ARM64 hace falta una plantilla creada en un servidor ARM64.
- **Importar desde libvirt:** una máquina ARM64 solo se puede traer a un servidor ARM64 («La máquina es aarch64 pero el servidor
  pve1 es x86_64. Elige un servidor del mismo tipo.»). Una máquina de 32 bits (i686) se crea como x86 de 64 bits.

### Avisos de la 0.9 sobre ARM64

| Dónde | Mensaje |
|---|---|
| Al comprobar y en el formulario | «El servidor pve-arm es ARM64. Esto es experimental: ProxLaunch aún no se ha probado en un servidor ARM64 y la máquina podría no arrancar. Si pasa, mira la consola en Proxmox.» |
| Resumen e informe del lote | «ARM64: experimental, sin probar en un servidor arm64». |
| Ayuda «?» de **Arquitectura de este servidor** | Explica qué es ARM64 y qué hacer si no arranca. |

Si tu máquina ARM64 **no arranca**: abre su consola en Proxmox y mira qué dice; comprueba que el disco, el ISO y el tipo de
arranque son los de la tabla anterior. Cuéntale a tu administrador lo que ves en la consola.

---

## Discos thin y gruesos

Desde la 0.9.1 ProxLaunch te dice, **antes de crear**, si el disco de cada máquina ocupará solo lo que se escriba en él
(**thin**) o si reservará de golpe todo su tamaño (**grueso**). La diferencia importa sobre todo en los almacenamientos **ZFS**,
donde un ajuste del almacenamiento que a menudo se pasa por alto hace que los discos nazcan gruesos.

### Palabras que conviene conocer

| Palabra | Qué significa |
|---|---|
| **Disco thin** | Un disco de 32 GiB que ocupa en el almacenamiento solo lo que la máquina ha escrito (por ejemplo 3 GiB). Permite prometer más espacio del que hay, a costa de que, si el almacenamiento se llena, las máquinas no puedan escribir. |
| **Disco grueso** | Un disco de 32 GiB que reserva los 32 GiB en cuanto se crea, aunque la máquina no escriba nada. Nunca se queda sin sitio por culpa de otras máquinas, pero gasta espacio por adelantado. |
| **ZFS** | Un sistema de archivos con almacenamiento en bloques que Proxmox usa mucho. Cada disco de una máquina es un volumen (un *zvol*, con nombres como `vm-120-disk-0`) dentro de un **pool**. |
| **`sparse`** | La opción `sparse` del almacenamiento ZFS de Proxmox. **Con `sparse 1` los discos nuevos son thin; sin ella (valor por defecto) son gruesos.** Se cambia en el almacenamiento, no en la máquina. |
| **`refreservation`** | La propiedad de ZFS que reserva espacio para un volumen. En un disco grueso vale algo más que su tamaño (`volsize`); en uno thin vale `none`. |

### Cómo es cada tipo de almacenamiento

ProxLaunch lee el tipo de cada almacenamiento y, en los ZFS, también su opción `sparse`. Esto es lo que dice de los discos que
**crea ProxLaunch**:

| Tipo de almacenamiento | El disco que se crea | Lo que dice el Resumen |
|---|---|---|
| **lvmthin** | Thin. | «thin: ocupa solo lo que se escribe» |
| **lvm** (normal) | Grueso: el volumen se reserva entero. | «reserva todo su tamaño (32 GiB)» |
| **zfspool con `sparse 1`** | Thin. | «thin: ocupa solo lo que se escribe» |
| **zfspool sin `sparse`** (o `sparse 0`) | Grueso: `refreservation` algo mayor que el tamaño. | «reserva todo su tamaño (32 GiB): el almacenamiento no tiene activada la opción sparse» |
| **zfspool** si no se pudo leer `sparse` | No se sabe; se trata con prudencia como grueso. | «no se pudo comprobar sparse: puede que reserve todo su tamaño» |
| **zfs** (ZFS sobre iSCSI) | Como `zfspool`: depende de `sparse`. El volumen vive en el servidor de almacenamiento. | Igual que `zfspool`; si es thin añade «(ZFS sobre iSCSI, sin probar: la reserva se decide en el servidor)». |
| **rbd** (Ceph) | Thin. | «thin: ocupa solo lo que se escribe» |
| **dir**, **nfs**, **cifs** con disco **qcow2** | Thin (archivo disperso), salvo que el almacenamiento tenga `preallocation` en `full` o `falloc`. | «thin…» o, con esa preasignación, «reserva todo su tamaño (…): el almacenamiento preasigna los archivos completos» |
| **dir**, **nfs**, **cifs** y **btrfs** con disco **raw** | Depende del sistema de archivos. | «normalmente thin (archivo disperso); depende del sistema de archivos» |
| **iscsi** (LUN directo) | No crea disco: usa uno que ya existe. | «usa un disco ya creado en el servidor de almacenamiento» |
| Cualquier otro tipo | No se puede saber. | «no se puede saber con este tipo de almacenamiento» |

ProxLaunch **nunca afirma «thin» si no lo sabe**: ante la duda, lo dice con palabras de duda.

### Qué ves en el Resumen

El panel **Resumen** de una máquina tiene la sección **Ocupación de los discos**, con una línea por cada disco que crea
ProxLaunch. No solo los de datos: también aparecen el disco de arranque UEFI, el TPM y la unidad de cloud-init, porque en un
ZFS son volúmenes como los demás. Por ejemplo, con una máquina de 32 GiB con UEFI en un almacenamiento `zfs-datos` sin
`sparse`:

> • scsi0 en «zfs-datos»: reserva todo su tamaño (32 GiB): el almacenamiento no tiene activada la opción sparse
> • UEFI (efidisk0) en «zfs-datos»: reserva todo su tamaño (menos de 1 GiB): el almacenamiento no tiene activada la opción sparse

Los nombres de las líneas son los de cada tipo de disco: `scsi0`, `virtio0`… para los de datos; **UEFI (efidisk0)**, **TPM
(tpmstate0)**, **unidad de cloud-init**, **disco importado 1** (de un disco existente), **copia de scsi0** (de un clon completo) y
**discos de la plantilla**. Un disco que nace de **clonar una plantilla con la opción de clon enlazado** dice «comparte el disco
base; no reserva espacio»: no ocupa nada propio, y eso es así tenga o no `sparse` el almacenamiento.

En un lote, en lugar de una línea por disco, el resumen tiene **Ocupación por almacenamiento**, con una línea por
almacenamiento: ««zfs-datos»: 20 discos que reservan todo su tamaño (320 GiB)» (o «… thin (…)», «… de archivo disperso,
normalmente thin (…)», «… ya creados en el servidor», «… cuya ocupación no se puede saber (…)»).

### El aviso y la casilla de confirmación

Si **algún disco** de la máquina o del lote va a nacer en un ZFS sin `sparse` (**V-T01**) o en uno cuyo `sparse` no se ha podido
leer (**V-T02**), el resumen añade un aviso y **desactiva Crear** hasta que marques una casilla propia. El aviso de V-T01 dice,
con tus datos:

> El almacenamiento «zfs-datos» no tiene activada la opción sparse: los discos que se crearán en él, 2 discos, 32 GiB en
> total, reservarán todo su tamaño en ZFS (refreservation). Para que los discos nuevos sean thin, un administrador puede
> ejecutar «pvesm set zfs-datos --sparse 1» en el nodo Proxmox. Solo afecta a discos nuevos: los que se creen ahora seguirán
> con reserva (al terminar te daremos las órdenes). Más información en la guía, sección «Discos thin y gruesos».

![Panel Resumen de una máquina con el disco y el UEFI en «zfs-datos», un ZFS sin sparse: la sección «Ocupación de los discos» con las líneas «scsi0 en «zfs-datos»: reserva todo su tamaño (32 GiB)» y «UEFI (efidisk0)…», el aviso del almacenamiento sin la opción sparse con la orden «pvesm set zfs-datos --sparse 1», la casilla «Entiendo que los discos de «zfs-datos» reservarán todo su espacio» y el botón «Crear máquina» desactivado.](img/94-resumen-zfs-sin-sparse.png)

| Aviso | Cuándo sale | Texto de la casilla |
|---|---|---|
| **V-T01** | ProxLaunch **leyó** el almacenamiento y no tiene `sparse`. | «Entiendo que los discos de «zfs-datos» reservarán todo su espacio» |
| **V-T02** | No se pudo leer `sparse` (por ejemplo, un permiso). El texto empieza «No se ha podido leer si «x» tiene sparse; si no lo tiene…» y la orden se ofrece «si no lo tiene activado». | «Entiendo que los discos de «x» puede que reserven todo su espacio» |
| Los dos a la vez | Hay almacenamientos de cada tipo. | «Entiendo que los discos de «a» reservarán todo su espacio y que los de «b» puede que lo reserven» |

Mientras la casilla no esté marcada, el botón **Crear** (o **Crear N máquinas**) sigue desactivado y el panel dice «Marca la
casilla para confirmar que entiendes que los discos reservarán su espacio.». Detalles:

- **La casilla no se recuerda:** hay que marcarla cada vez, y se desmarca sola si cambia lo que reserva el lote (otro
  almacenamiento, otra cantidad de discos u otros GiB).
- **Es independiente de «Entiendo el riesgo de sobreasignar espacio»** (ver [El resumen y la confirmación](#el-resumen-y-la-confirmación)):
  un lote puede pedir las dos.
- **Se vuelve a comprobar al crear.** Justo antes de crear y al **Simular**, ProxLaunch relee la opción `sparse`. Si el
  administrador la activó mientras tanto no hace falta reconectar. Si lo que reservaría ya no coincide con lo que
  confirmaste, no crea nada y avisa: «Los discos que reservan espacio cambiaron: revisa el resumen y vuelve a pulsar Crear.»
  (en un lote, el resumen se vuelve a mostrar con «ahora hay discos en ZFS sin sparse que debes confirmar»).
- En el asistente [Crear una plantilla desde una imagen cloud](#crear-una-plantilla-desde-una-imagen-cloud) el mismo aviso
  sale como información, sin casilla.
- El **selector de almacenamiento** y el diálogo **Elegir almacenamiento** marcan un ZFS sin `sparse` en la columna **Nota**
  (y en su ayuda emergente): «Sin sparse: reserva todo el tamaño de cada disco» o «No se pudo comprobar sparse: puede que
  reserve todo el tamaño de cada disco».

**Espacio.** Un ZFS sin `sparse` ya **no se considera sobreasignable**: si los discos del lote no caben en lo que queda libre,
es un **error** (como en un almacenamiento grueso), no un aviso con casilla. Con `sparse 1` sigue valiendo lo de
[sobreasignar](#el-resumen-y-la-confirmación).

### Qué ves al terminar: el informe con las órdenes

Cuando termina la creación, ProxLaunch **lee la configuración real** de cada máquina que creó y, si alguno de sus discos quedó
en un ZFS que reserva todo su tamaño, añade el bloque **Discos que reservan todo su tamaño**: en el panel de la máquina creada,
en el **Informe** del lote y en su texto (el que copias o guardas). En el progreso del lote verás un aviso que remite al
informe: «3 máquinas tienen discos que reservan todo su tamaño en ZFS. Abre el informe para ver las órdenes que los hacen
thin.»

![Bloque «Discos que reservan todo su tamaño» del informe: una explicación de refreservation, dos máquinas (srv-web-01 con VMID 120 y srv-web-02 con VMID 121) en «zfs-datos» con una orden «zfs set refreservation=none tanque/vmdata/vm-120-disk-0» por disco y un botón «Copiar» al lado de cada una, la orden «pvesm set zfs-datos --sparse 1» para los discos futuros, la nota de que ProxLaunch no ejecuta estas órdenes y el botón «Copiar todas».](img/95-informe-reservas-zfs.png)

Para cada máquina, el bloque lista:

- una orden **`zfs set refreservation=none <pool>/<volumen>`** por cada volumen suyo (disco, UEFI, TPM, cloud-init), con un
  botón **Copiar** al lado que copia **solo** esa orden como texto plano (aparece «Copiado.»);
- debajo, «Para que los discos que crees más adelante sean thin, activa sparse en el almacenamiento (solo afecta a discos
  nuevos):» y la orden **`pvesm set <almacenamiento> --sparse 1`**, una por almacenamiento afectado;
- el botón **Copiar todas**, que copia todas las órdenes del bloque, una por línea;
- la nota «Ejecuta estas órdenes como administrador en el nodo Proxmox. ProxLaunch no ejecuta estas órdenes.»

Casos especiales:

- **ZFS sobre iSCSI:** el volumen está en el **servidor de almacenamiento**, no en el nodo Proxmox. El bloque lo dice («El
  volumen está en el servidor de almacenamiento (…); ejecuta la orden allí, no en el nodo Proxmox.») y la nota final distingue
  dónde ejecutar las órdenes `zfs set` y dónde las de `pvesm set`.
- **Sin el `pool`:** si ProxLaunch no pudo leer el `pool` del almacenamiento no compone órdenes con un nombre inventado: te da
  la lista de volúmenes y explica cómo averiguar el pool (`pvesm status` o `/etc/pve/storage.cfg`, campo `pool`).
- **Un volumen con nombre no reconocido** no genera orden (por seguridad no se escribe en una orden nada que no tenga la forma
  de un volumen de Proxmox); el bloque lo explica y propone mirarlo con `zfs list -t volume -o name,volsize,refreservation`.
- **No se pudo leer la configuración** de una máquina: «No se pudo leer la configuración de la máquina 120; ejecuta «zfs list
  -t volume» y repite la orden para sus discos.»
- Las **copias enlazadas** de una plantilla no entran en el bloque: no reservan espacio propio.
- El **CSV** del informe **no** lleva las órdenes: solo el texto del informe.

### Cómo ejecutar las órdenes y comprobar el resultado

Las órdenes las ejecuta **un administrador, en el nodo** (por SSH o desde **Nodo > Shell** de la web de Proxmox), con
permisos de administrador. Un ejemplo con datos ficticios: almacenamiento `zfs-datos`, pool `tanque/vmdata` y la máquina
`srv-web-01` (VMID 120).

1. **Mira antes** cómo están los volúmenes de esa máquina:

   ```text
   zfs list -t volume -o name,volsize,refreservation -r tanque/vmdata
   ```

   ```text
   NAME                           VOLSIZE  REFRESERV
   tanque/vmdata/vm-120-disk-0        32G      33.0G
   tanque/vmdata/vm-120-disk-1         1M      1.03M
   ```

   Un `REFRESERV` algo mayor que `VOLSIZE` quiere decir que el volumen reserva todo su tamaño (los números exactos cambian
   según el pool).

2. **Ejecuta** las órdenes del bloque (puedes pulsar **Copiar todas** y pegarlas):

   ```text
   zfs set refreservation=none tanque/vmdata/vm-120-disk-0
   zfs set refreservation=none tanque/vmdata/vm-120-disk-1
   pvesm set zfs-datos --sparse 1
   ```

3. **Comprueba** que ya no reservan:

   ```text
   zfs list -t volume -o name,volsize,refreservation -r tanque/vmdata
   ```

   ```text
   NAME                           VOLSIZE  REFRESERV
   tanque/vmdata/vm-120-disk-0        32G       none
   tanque/vmdata/vm-120-disk-1         1M       none
   ```

   Con `refreservation=none` el disco ocupa solo lo que se escribe. La última orden, `pvesm set … --sparse 1`, **no cambia
   los discos que ya existen**: solo hace que los **siguientes** discos que cree Proxmox (con ProxLaunch o sin él) nazcan thin.

Los volúmenes se ven también con el comando `pvesm list zfs-datos`. Si tu almacenamiento tiene otro nombre o pool, cambia
esos datos por los tuyos; el informe ya trae las órdenes con los nombres reales.

> **Cuidado con el espacio.** Con discos thin, si el pool se llena, las máquinas pueden quedarse sin sitio para escribir y
> fallar. Activa los avisos de espacio del pool y no prometas más del que puedas ampliar.

### Por qué ProxLaunch no ejecuta las órdenes

- **Cambiar la configuración de un almacenamiento o de un volumen es una decisión del administrador** y se hace con permisos
  que ProxLaunch no tiene ni pide: el rol `ProxLaunchCreador` **no cambia** en esta versión y no incluye ningún permiso para
  modificar almacenamientos ni ejecutar órdenes en el nodo.
- **ProxLaunch nunca toca máquinas que ya existían**, ni mueve ni cambia sus discos: solo crea las suyas y, como mucho, te da
  las órdenes de **esas** máquinas.
- **`sparse` afecta a todo el almacenamiento**, a todos los usuarios y a las máquinas que se creen después con cualquier
  herramienta. Es razonable que lo decida quien administra el almacenamiento.
- **Pasar un disco a thin cambia el riesgo** (ya no tiene el espacio garantizado): conviene que lo decida una persona con
  la información del pool.

Por eso ProxLaunch **te avisa antes**, **te pide confirmar** y **te da las órdenes después**. Si prefieres que los discos
nazcan thin desde la primera máquina, pide al administrador que active `sparse` **antes** de crear: no hace falta reconectar,
ProxLaunch lo relee al pulsar **Crear** o **Simular**.

### Permisos

No hay privilegios nuevos. ProxLaunch lee `sparse`, `pool` y `preallocation` de la lista de almacenamientos con el rol
mínimo de siempre. Si un servidor no deja leerlo, el almacenamiento sale como «no se pudo comprobar» (V-T02) y no se rompe
nada.

---

## Transferencias: subir y descargar archivos

Si el ISO o el disco que necesitas no está en el servidor, puedes **subirlo desde tu equipo** o hacer que **el servidor
lo descargue** de una dirección web. Los dos caminos se abren desde el catálogo (**Subir desde mi equipo…** y
**Descargar en el servidor…**), y también existen para discos importables y para el CD de drivers virtio-win.

> **Importante.** Lo que subes o descargas **queda en el servidor hasta que un administrador lo borre**: ProxLaunch no
> puede borrarlo, ni siquiera con un usuario administrador. Solo se hace **una transferencia a la vez**.

### Subir un archivo desde tu equipo

Se abre **Subir un ISO desde mi equipo** (o **Subir un disco desde mi equipo**, que acepta `.qcow2`, `.vmdk`, `.raw` y
`.img`; el de ISO acepta `.iso` e `.img`):

![Ventana «Subir un ISO desde mi equipo» con el archivo «ubuntu-24.04-server.iso» elegido, el «Nombre en el servidor» «ubuntu-24.04-server.iso», el resumen «ubuntu-24.04-server.iso · 2,6 GiB», el texto «Se subirá «ubuntu-24.04-server.iso» (2,6 GiB) al almacenamiento «local» del nodo «pve».», el aviso naranja «Esta subida no se puede deshacer desde ProxLaunch (requeriría un permiso de administrador). Si te equivocas, pídele al administrador que borre el archivo.» y los botones «Subir» y «Cancelar».](img/33-subida-iso-lista.png)

| Elemento | Para qué sirve | Notas |
|---|---|---|
| **Archivo del equipo** / **Elegir archivo…** | Eliges el archivo. ProxLaunch lo revisa (que de verdad parezca un ISO o un disco) y muestra nombre y tamaño. | Solo se muestra el nombre, nunca la ruta. |
| **Nombre en el servidor** | Cómo se llamará allí. ProxLaunch propone un nombre válido. | **Nunca sobrescribe.** Se activa tras inspeccionar el archivo. |
| **Usar el existente** / **Cambiar el nombre** | Aparecen si ya hay un archivo con ese nombre. | Ver la captura siguiente. |
| **Entiendo que la subida puede fallar** | Casilla que hay que marcar si el nodo tiene poco espacio temporal. | Aviso: «El nodo «pve1» tiene poco espacio temporal (… libres) para recibir un archivo de …. La subida podría fallar.» |
| **Subir** / **Reintentar** / **Cancelar** | Inicia, repite o cierra. Durante el envío el botón dice **Cancelar subida**. | |
| Progreso | Etapas **Calculando la huella del archivo**, **Enviando**, **Esperando al servidor** y **Verificando**, con velocidad y tiempo restante cuando se conocen (nunca inventa porcentajes). | |

Si ya existe un archivo con ese nombre:

![Ventana «Subir un ISO desde mi equipo» con el mismo archivo elegido y, bajo el resumen, dos botones nuevos: «Usar el existente» y «Cambiar el nombre», encima del aviso «Esta subida no se puede deshacer desde ProxLaunch».](img/34-subida-ya-existe.png)

«Ya existe un archivo llamado «x» en «y». ProxLaunch no lo sobrescribe: usa el que ya está o elige otro nombre.»

**Verificación SHA-256.** Antes de enviar, ProxLaunch calcula la huella SHA-256 del archivo y la manda con él: el
servidor comprueba que lo recibido coincide. Al final, ProxLaunch verifica además que el archivo del servidor es el que
enviaste. Si algo no coincide verás «El archivo llegó dañado: la huella no coincide. No quedó guardado.» o «El servidor
dice que terminó, pero el archivo no coincide con el que enviaste. No lo uses.»

**Cancelar.** Mientras se envía, **Cancelar subida** devuelve «Se canceló. No se guardó ningún archivo.» o, si quedó algo
a medias, «Se canceló, pero el archivo parcial quedó guardado: pídele al administrador que lo borre.» La cancelación
**no siempre es inmediata**: puede tardar unos segundos mientras se conecta y mucho más si el servidor está terminando de
copiar (hasta unos 2 minutos); cerrar ProxLaunch en ese momento también puede tardar unos 6 segundos.

**Una a la vez.** Si ya hay una en curso: «Hay una transferencia en curso. Espera a que termine o cancélala.»

### Descargar un archivo en el servidor

Aquí el propio servidor de Proxmox descarga el archivo, sin pasar por tu equipo.

![Ventana «Descargar un ISO en el servidor»: «Dirección web» con https://deb.example.com/debian-12.iso y el botón «Comprobar», el campo «Huella» con el marcador «Opcional: huella (sha256, sha512...)», «Nombre en el servidor» debian-12.iso, la casilla marcada «Comprobar el certificado del servidor web (recomendado)», «El servidor ve: «deb.example.com/debian-12.iso» Nombre: debian-12.iso Tamaño: 628 MiB», los avisos de que la descarga la hace el servidor y de que la dirección quedará en el registro de tareas, y los botones «Descargar» y «Cancelar».](img/35-descarga-url.png)

| Elemento | Modo | Para qué sirve | Notas |
|---|---|---|---|
| **Dirección web** + **Comprobar** | Básico | El servidor consulta la dirección (sin abrirla en tu equipo) y dice qué ve: nombre, tamaño y tipo. | Lo normal es `https://`. Con `http://` avisa de que no se puede garantizar que no fue alterado y pide confirmar. También avisa si apunta a un equipo de la red interna o a un puerto distinto de 80 y 443. |
| **Huella** | Básico | Opcional, recomendada: Proxmox comprueba al terminar que lo descargado coincide y, si no, descarta el archivo. | Admite md5, sha1, sha224, sha256, sha384 y sha512; con un algoritmo antiguo (MD5, SHA-1) avisa y sugiere SHA-256 o SHA-512. |
| **Nombre en el servidor** | Básico | Nombre del archivo allí. | Se activa tras comprobar. |
| **Comprobar el certificado del servidor web (recomendado)** | Avanzado | Verifica el certificado de la web de origen. | Marcada por defecto; desmarcarla pide confirmación. |
| **Descargar** / **Cancelar** | Básico | Inicia o cierra. | Una vez empezada la descarga no se puede cancelar desde ProxLaunch. |

Textos fijos de la ventana: «La descarga la hace el servidor: una vez empezada, no se puede cancelar desde ProxLaunch.
Solo puedes dejar de esperar.» y «La dirección quedará en el registro de tareas del servidor.»

Descargar desde una dirección web necesita el permiso `Sys.AccessNetwork` en el nodo; está disponible en todas las
versiones que ProxLaunch admite (8.4 o posterior).

### Dejar de esperar

Cuando ProxLaunch ya envió todo el archivo y el servidor lo está copiando, el botón cambia de **Cancelar subida** a
**Dejar de esperar**. Pulsarlo no detiene nada en el servidor; solo hace que ProxLaunch deje de esperar: «Dejaste de
esperar. El archivo ya se envió y el servidor sigue copiándolo: no se puede cancelar desde ProxLaunch y puede aparecer en
el catálogo cuando termine. Revísalo allí más tarde.» Con una descarga: «La descarga sigue en el servidor y no se puede
cancelar desde ProxLaunch. Cuando termine, abre el catálogo para ver el resultado.»

### El diálogo «Elegir almacenamiento»

En cada sitio los almacenamientos tienen nombres distintos. ProxLaunch **no se fija en el nombre**: mira qué contenido
admite cada uno (discos de máquinas, ISOs o discos para importar; desde Proxmox 9.3 también cuentan como discos de máquinas
los marcados «VM Disk») y, si hay uno solo, lo usa sin preguntar. Si hay
**varios**, te pregunta **una vez por servidor** y lo recuerda.

![Ventana «Elegir almacenamiento»: «Hay varios almacenamientos para discos de máquinas. ¿Cuál usar siempre en este servidor?», tabla con Almacenamiento, Tipo, Espacio libre, Compartido y Nota (local-lvm lvmthin 500 GiB / 1000 GiB; datos dir 1 TiB / 2 TiB, seleccionada, con la nota «Más espacio libre»), la casilla marcada «Recordar mi elección» y los botones «Cancelar» y «Usar este».](img/36-elegir-storage.png)

| Elemento | Para qué sirve | Defecto |
|---|---|---|
| Tabla (Almacenamiento, Tipo, Espacio libre, Compartido, Nota) | Los candidatos. El de más espacio libre viene marcado «Más espacio libre». Un ZFS sin `sparse` añade «Sin sparse: reserva todo el tamaño de cada disco» (o «No se pudo comprobar sparse: puede que reserve todo el tamaño de cada disco»); ver [Discos thin y gruesos](#discos-thin-y-gruesos). | Preseleccionado el de más espacio libre; el doble clic acepta. |
| **Recordar mi elección** | Guarda solo el **nombre** del almacenamiento en el perfil de conexión de este servidor. | Marcada. |
| **Usar este** / **Cancelar** | Acepta o cierra. | |
| **Elegir otro** / **Dejar de recordar** | Solo si el almacenamiento recordado ya no está disponible. | |

**Cuándo sale:** al elegir **Instalar desde un archivo ISO** o **Usar un disco existente**, si hay varios almacenamientos
para discos de máquinas y todavía no recordaste ninguno; y al subir o descargar un archivo, si hay varios para ese
contenido. **Cuándo NO sale:** al conectar, ni con el origen **Vacía, sin sistema operativo** (ahí ProxLaunch propone el
de más espacio libre).

**Si el que recordabas desaparece**, ProxLaunch no lo sustituye en silencio: «El almacenamiento «x» que usabas en este
servidor ya no está disponible o ya no admite imágenes ISO. Elige otro.» Puedes revisarlos cuando quieras en **Ajustes >
Almacenamientos recordados…** y en la ventana de conexión.

### Archivos subidos en esta sesión

**Archivo > Archivos subidos en esta sesión…** muestra lo que subiste o descargaste desde que abriste ProxLaunch:

![Ventana «Archivos subidos en esta sesión»: aviso «Estos archivos quedan en el servidor hasta que un administrador los borre: ProxLaunch no puede borrarlos. La lista solo existe mientras la aplicación está abierta y no se guarda sola.», tabla con Hora, Tipo, Archivo, Almacenamiento, Nodo, Tamaño y Estado (ubuntu-24.04-server.iso subida desde tu equipo y debian-12.iso descargada en el servidor, ambas «Terminada») y los botones «Copiar lista», «Guardar como .txt...» y «Cerrar».](img/38-archivos-subidos-sesion.png)

Usa **Copiar lista** o **Guardar como .txt…** para enviársela a tu administrador. Si ya no los necesitas, pide que los
borren desde Proxmox (en el almacenamiento, sección «ISO Images» o «Import»). Sin transferencias, la lista dice que está
vacía.

---

## Entender el progreso y los resultados

Al pulsar **Crear máquina**, los campos del formulario se bloquean y el panel **Progreso** muestra las etapas, sin
porcentajes inventados:

1. Validando datos
2. Enviando a Proxmox
3. Creando la máquina
4. Comprobando el resultado
5. Listo

(Al clonar una plantilla aparece además **Ajustando la máquina**, antes de «Listo».) Cuando Proxmox acepta la orden
aparece el **Identificador de la tarea (UPID)** con el botón **Copiar UPID**: es útil si tienes que hablar con tu
administrador.

![Panel Progreso durante la creación: la barra naranja con el texto «Creando la máquina», las etapas «✓ Validando datos» y «✓ Enviando a Proxmox» en verde, «● Creando la máquina» en curso y «Comprobando el resultado» y «Listo» pendientes, el identificador de la tarea con el botón «Copiar UPID» y el botón «Ver detalles técnicos». Los campos del formulario y el botón «Crear máquina» están bloqueados.](img/17-progreso-en-curso.png)

El botón **Ver detalles técnicos** (y **Ocultar detalles técnicos**) muestra el texto original de Proxmox, el código del
error y el registro de la tarea. Úsalo para pedir ayuda; no hace falta para el día a día.

### Los resultados posibles

| Resultado | Qué verás | Qué significa y qué hacer |
|---|---|---|
| **OK** | «Máquina srv-web-01 (101) creada en pve1» en verde; botones **Crear otra** y **Deshacer…**. | La máquina existe (ProxLaunch lo comprueba al terminar). **Crear otra** conserva la configuración, vacía el nombre y busca un número libre. |
| **Con avisos** | «Creada con avisos» y el registro de la tarea desplegado; **Crear otra** y **Deshacer…**. | Se creó, pero Proxmox dejó algún aviso. Léelo en los detalles técnicos. |
| **Error** | Un mensaje en español (ver [Solución de problemas](#mensajes-de-error-frecuentes)) y **Volver al formulario**. | No se creó. Corrige el problema y vuelve a intentarlo: tus datos siguen en el formulario. |
| **Parcial** | «La máquina quedó parcialmente creada; elimínala desde Proxmox». | Falló, pero quedó algo creado. Usa **Deshacer…** o elimínala desde Proxmox. |
| **Tiempo agotado** | «La tarea sigue en marcha en Proxmox, no sabemos si terminó». Botones **Seguir esperando**, **Comprobar ahora** y **Volver al formulario**. | Ver [Tiempo agotado](#tiempo-agotado). |
| **Conexión perdida** | «Se perdió la conexión mientras se creaba la máquina; la tarea puede haber terminado». Botones **Comprobar ahora** y **Volver al formulario**. | Se cortó la comunicación más de 60 segundos. Pulsa **Comprobar ahora**. Los cortes breves se recuperan solos. |
| **Envío incierto** | «No sabemos si Proxmox recibió la orden de crear la máquina. Pulsa «Comprobar» antes de intentarlo de nuevo.» Botones **Comprobar** y **Volver al formulario**. | La conexión falló justo al enviar. **No vuelvas a crear la máquina todavía.** Pulsa **Comprobar**. |
| **Cancelado** | «No se creó; puedes intentarlo de nuevo.» y **Volver al formulario**. | Es el resultado de **Comprobar** cuando la máquina no existe. Ya puedes crearla de nuevo con seguridad. |

Resultado correcto:

![Panel Progreso con todas las etapas marcadas con ✓, la barra completa con el texto «Listo» y el mensaje en verde «Máquina srv-web-01 (101) creada en pve1»; debajo, el UPID con «Copiar UPID», «Ver detalles técnicos» y los botones «Crear otra» y «Deshacer...». La barra de estado repite el mensaje.](img/18-progreso-ok.png)

Un error con los detalles técnicos desplegados:

![Panel Progreso tras un error: «No hay espacio suficiente en «local-lvm» para crear el disco. Libera espacio o elige otro almacenamiento.» en rojo, el UPID y los detalles técnicos desplegados (Resultado: error, VMID: 101, Nodo: pve1, UPID, Código: sin_espacio, storage: local-lvm y el mensaje original de Proxmox), con el botón «Volver al formulario».](img/19-progreso-error-detalles.png)

#### Tiempo agotado

ProxLaunch espera una tarea hasta **10 minutos** (algo más en los orígenes que copian discos grandes). Si pasa ese
tiempo, la tarea **sigue en marcha en Proxmox**: no es un fallo.

![Panel Progreso con el aviso naranja «La tarea sigue en marcha en Proxmox, no sabemos si terminó», el UPID y los botones «Seguir esperando», «Comprobar ahora» y «Volver al formulario».](img/20-progreso-tiempo-agotado.png)

| Botón | Qué hace |
|---|---|
| **Seguir esperando** | Espera otro periodo. |
| **Comprobar ahora** | Pregunta **una vez** por el estado de esa tarea y actualiza el resultado. |
| **Volver al formulario** | Vuelve a editar. Si no sabes si se creó, avisa antes (ver abajo). |

#### Botones extra según el caso

| Botón | Cuándo aparece | Qué hace |
|---|---|---|
| **Crear sin etiquetas** | Con una sola máquina, si el servidor no permitió poner etiquetas (la tarea falló por eso). | Vuelve a crear la máquina **sin** las etiquetas `proxlaunch` y `lote-…`. Después, **Deshacer…** solo podrá eliminarla si el nombre coincide. Ver [Etiquetas](#etiquetas-qué-son-y-para-qué-sirven). |
| **Reintentar ajustes** | Al clonar, si la copia se creó pero falló un ajuste posterior (etiquetas, arranque con el servidor, protección contra borrado, procesadores, memoria o disco). | Reaplica **solo** esos ajustes; no crea máquinas nuevas. |
| **Deshacer…** | Tras **OK**, **Con avisos** o **Parcial**. | Elimina la máquina que acabas de crear, con confirmación (ver [Deshacer](#deshacer)). |

#### El botón «Comprobar»

Existe para evitar que crees la **misma máquina dos veces** cuando no sabes si la primera orden llegó.

- Sin identificador de tarea (envío incierto), **Comprobar** pregunta a Proxmox si la máquina ya existe y **no envía nada
  nuevo**. Tres respuestas posibles: «La máquina sí se creó. Verifica en Proxmox que quedó como esperabas.», «No se creó;
  puedes intentarlo de nuevo.» o «No se pudo comprobar si la máquina existe. Revisa la conexión e inténtalo de nuevo antes
  de volver a crearla.»
- Con identificador (tiempo agotado o conexión perdida), el botón se llama **Comprobar ahora** y consulta el estado de
  esa tarea.

Si pulsas **Volver al formulario** sin saber si la máquina se creó, ProxLaunch avisa: «Todavía no sabemos si se creó… Si
vuelves al formulario y la creas otra vez, podrías duplicarla. ¿Volver de todos modos?»

#### Si cierras ProxLaunch mientras se crea

Te pregunta: «Se está creando una máquina. Si cierras ProxLaunch, la tarea sigue ejecutándose en el servidor Proxmox,
pero ya no verás su resultado. ¿Cerrar de todos modos?» La tarea **no se detiene**. Al volver, revisa en Proxmox si la
máquina existe.

---

## Crear varias máquinas de una vez (lotes)

Un **lote** crea de 1 a 100 máquinas iguales con un solo clic. Todas comparten la configuración del formulario
(procesadores, memoria, discos, red...) y solo cambian el **nombre**, el **número** y, si tienes un clúster, el **nodo**.
Como en el resto de ProxLaunch, las máquinas se crean **detenidas** (salvo que marques **Encender al terminar**), y con el
disco **vacío** salvo que elijas otro [origen del sistema operativo](#elegir-el-origen-del-sistema-operativo) (en un lote
normal, todas usan el mismo). Las [opciones de la máquina](#opciones-de-la-máquina-en-un-lote) (encender, notas, etiquetas,
pool, protección…) valen para todas las del lote.

Si necesitas máquinas **distintas** entre sí, mira [Importar máquinas desde un CSV](#importar-máquinas-desde-un-csv) y
[Lote por filas](#lote-por-filas). Para repetir un lote otro día, [Guardar y abrir lotes](#guardar-y-abrir-lotes).

Un lote es más delicado que crear una sola máquina, así que ProxLaunch te enseña un resumen antes de enviar nada, te
deja **simular** primero y te permite **deshacer** lo que crea. Si algo no sale bien en una máquina, las demás siguen.

### Ejemplo: 10 servidores web iguales

1. En el grupo **Perfil de máquina** deja **Servidor pequeño** (2 núcleos, 2 GiB, un disco de 32 GiB).
2. En el grupo **Lote**, escribe **Cantidad de máquinas** `10` y **Prefijo** `srv-web`. La vista previa dirá «Se llamarán:
   srv-web-01, srv-web-02, srv-web-03 … srv-web-10».
3. Pulsa **Ver resumen** y revisa la tabla (10 filas, `srv-web-01` a `srv-web-10`, con sus VMID, nodo y almacenamiento).
4. (Recomendado la primera vez) Pulsa **Simular**: no crea nada.
5. Pulsa **Crear 10 máquinas** y sigue el progreso. Con 10 máquinas ProxLaunch no pide confirmación extra (la pide con
   **más de 10**).
6. Si no te convence el resultado, **Deshacer…** borra lo que creó el lote.

### Cantidad y nombres

El grupo **Lote** está encima del formulario. Con **Cantidad de máquinas** en `1` (valor inicial) no ves nada más. En
cuanto escribes **2 o más**, el bloque muestra el resto de los campos, el formulario deja de pedir el nombre, el número y el
nodo de una máquina (los fija el lote) y el botón **Crear máquina** pasa a llamarse **Ver resumen**.

![Grupo «Lote» en modo básico con un clúster: «Cantidad de máquinas» 5, «Prefijo» srv-web, la vista previa «Se llamarán: srv-web-01, srv-web-02, srv-web-03 ... srv-web-05» y «Dónde crearlas» con «Automático» marcado y «Un nodo» con la lista pve1.](img/45-lote-bloque-basico.png)

En modo avanzado y con un clúster el bloque ofrece todo esto:

![Grupo «Lote» en modo avanzado con un clúster de tres nodos: Cantidad 5, Prefijo srv-web, vista previa, «Separador» Guion (-), «Número inicial» 1, «Relleno (dígitos)» 2, «Número de máquina inicial (VMID)» vacío con el marcador «automático», «Dónde crearlas» con «Nodos elegidos» marcado y las casillas pve1, pve2 y pve3 marcadas, «Reparto» Equilibrado y la casilla marcada «Etiquetar las máquinas».](img/46-lote-bloque-avanzado-cluster.png)

| Campo | Modo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|---|
| **Cantidad de máquinas** | Básico | Cuántas crear. | Entero. | 1 | 1 a 100. Si pasas de 100: «El máximo por lote es 100 máquinas. Divide el trabajo en varios lotes.» ProxLaunch nunca recorta la cantidad por su cuenta. |
| **Prefijo** | Básico | El principio del nombre de todas. | Letras sin acentos, números, guiones y puntos (`[A-Za-z0-9.-]`). | Vacío. | Obligatorio: «Escribe un prefijo para los nombres.» |
| Vista previa | Básico | Cómo se llamarán. Muestra los tres primeros y el último («srv-web-01, srv-web-02, srv-web-03 … srv-web-10»); con cuatro o menos, todos. | — | — | Si el nombre no es válido ves el motivo en lugar de la vista previa. |
| **Separador** | Avanzado | Lo que va entre prefijo y número. | **Guion (-)** (`srv-01`) o **Ninguno** (`srv01`). | Guion (-) | |
| **Número inicial** | Avanzado | Con qué número empieza la numeración. | Entero. | 1 | 0 a 999 999. Con 5: `srv-05`, `srv-06`… |
| **Relleno (dígitos)** | Avanzado | Dígitos mínimos del número (ceros a la izquierda). | Entero. | 2 | 0 a 8. |
| **Número de máquina inicial (VMID)** | Avanzado | Primer VMID del lote. | Entero o vacío. | Vacío («automático»). | 100 a 999 999 999. |
| **Dónde crearlas** | Básico (solo clúster) | Nodo(s) de destino. | **Automático**, **Un nodo** (+ lista) o **Nodos elegidos** (+ casillas; solo avanzado). | Automático. | Los nodos apagados («Sin conexión») no se pueden elegir. |
| **Reparto** | Avanzado (con Automático o Nodos elegidos) | Cómo se reparten entre nodos. | **Equilibrado** o **Por turnos**. | Equilibrado. | |
| **Etiquetar las máquinas** | Avanzado | Pone las etiquetas `proxlaunch` y `lote-…`. | Casilla (con ayuda «?»). | Marcada. | Ver [Etiquetas](#etiquetas-qué-son-y-para-qué-sirven). |

**Relleno de ceros.** Si hacen falta más dígitos, **todos** los nombres usan los mismos para que se ordenen bien: un lote
de 120 con relleno 2 se llama `srv-web-001` … `srv-web-120`, no `srv-web-01` … `srv-web-120`.

Ejemplos de nombres resultantes:

| Prefijo | Separador | Número inicial | Relleno | Cantidad | Nombres |
|---|---|---|---|---|---|
| `srv-web` | Guion (-) | 1 | 2 | 10 | `srv-web-01` … `srv-web-10` |
| `srv` | Guion (-) | 5 | 2 | 3 | `srv-05`, `srv-06`, `srv-07` |
| `srv` | Ninguno | 1 | 2 | 3 | `srv01`, `srv02`, `srv03` |
| `srv-web` | Guion (-) | 1 | 2 | 120 | `srv-web-001` … `srv-web-120` |

### Números de máquina (VMID)

Cada máquina necesita un **número** propio en todo el servidor. En el lote:

- **Automático:** si dejas **Número de máquina inicial (VMID)** vacío, ProxLaunch toma el siguiente número libre del
  servidor y asigna los siguientes en orden.
- **Saltos:** si alguno de esos números ya lo usa otra máquina (aunque tú no puedas verla), ProxLaunch **lo salta** y te lo
  dice en el resumen: «Se saltaron los números 101 (ya los usa otra máquina).» Los números se agrupan en rangos
  (`101–103, 110`).
- **Manual** (solo modo avanzado): escribe un número inicial. Si está ocupado, el lote empieza en el siguiente libre. Si
  no hay suficientes libres: «No encontré N números de máquina libres a partir del X. Prueba con otro número inicial o con
  menos máquinas.»
- **Si alguien se te adelanta:** otra persona puede usar uno de tus números entre el resumen y el envío. Esa máquina **no
  se crea** («El número N lo usó otra persona mientras tanto. Esta máquina no se creó.») y el lote sigue con las demás.
  Luego puedes usar [Reintentar pendientes](#reintentar-pendientes).

### Dónde se crean

En un **servidor individual** no hay nada que elegir. En un **clúster**, **Dónde crearlas** ofrece:

| Opción | Qué hace |
|---|---|
| **Automático** | Reparte entre los nodos que pueden alojarlas (encendidos y con el almacenamiento y la red que pides). Es lo normal. |
| **Un nodo** | Todas van al nodo que elijas. Si no caben ahí, avisa; no las manda a otro por su cuenta. |
| **Nodos elegidos** (avanzado) | Marcas los nodos entre los que se reparte. |

Con **Automático** o **Nodos elegidos**, el **Reparto** puede ser **Equilibrado** (cada máquina va al nodo con más memoria
libre en ese momento, contando las que ya le tocaron) o **Por turnos** (una a cada nodo, en orden alfabético, y vuelta a
empezar; predecible, pero no mira la memoria libre). El resumen dice cuántas recibe cada nodo y por qué («Equilibrado:
más memoria libre», «lo elegiste tú», «es el único nodo disponible»...).

### Etiquetas: qué son y para qué sirven

Una **etiqueta** es una marca de texto que Proxmox muestra junto a la máquina. Por defecto ProxLaunch pone dos:

- `proxlaunch`: indica que la creó ProxLaunch. Es la misma en todos tus lotes.
- `lote-` seguido de un código (por ejemplo `lote-a1b2c3d4`): identifica **este** lote. El mismo código aparece en el
  informe.

Sirven para: **encontrar** en Proxmox lo que creó un lote; **demostrar que una máquina es del lote** cuando hubo un corte
y no se sabe si se creó; y **deshacer con seguridad** (ProxLaunch comprueba la etiqueta antes de borrar).

**Cómo desactivarlas.** En modo avanzado, la casilla **Etiquetar las máquinas** viene marcada. Si la desmarcas, las
máquinas se crean sin etiquetas. **Qué se pierde sin etiquetas:** ProxLaunch ya no puede demostrar de quién es una máquina
que apareció tras un corte (la deja como «Existe, sin confirmar de quién es» y no la ofrece para deshacer); «Deshacer…»
solo borra las que confirmó que creó él mismo, con el nombre y el número del lote; y te costará más encontrar el lote en
Proxmox.

**Cuándo conviene desactivarlas.** Si tu administrador restringió qué etiquetas pueden poner los usuarios, ProxLaunch
lo detecta **antes de crear** (si puede leer esa política) y la validación **bloquea** el lote diciendo qué etiqueta debe
autorizar el administrador (ver
[Etiquetas propias y política del centro de datos](#etiquetas-propias-y-política-del-centro-de-datos)). Si no pudo
comprobarlo y Proxmox acepta la orden pero la tarea falla con un error de permiso, ProxLaunch **pausa el lote** y te
ofrece **Seguir sin etiquetas** (ver [Pausas](#pausas-el-lote-se-detiene-y-te-pregunta)); con una sola máquina ofrece
**Crear sin etiquetas**. Esta restricción es poco habitual.

Además de estas dos, puedes añadir **tus propias etiquetas** en el campo **Etiquetas** (ver
[Etiquetas propias](#etiquetas-propias-y-política-del-centro-de-datos)).

### El resumen y la confirmación

Al pulsar **Ver resumen**, ProxLaunch consulta el servidor (no crea nada) y muestra:

![Resumen del lote «Vas a crear 5 máquinas»: tabla con N.º, Nombre, VMID, Nodo, Almacenamiento y Discos (GiB) (srv-web-01 a srv-web-05, VMID 101 a 105, nodo pve1, almacenamiento datos, 32 GiB), «Totales: 5 máquinas, 10 procesadores virtuales, 10 GiB de memoria», «Espacio en «datos» en pve1: 160 GiB de 1024 GiB libres», «Reparto: pve1: 5 máquinas (Equilibrado: más memoria libre)» y los botones «Volver al formulario», «Copiar resumen», «Simular» y «Crear 5 máquinas».](img/47-lote-resumen.png)

| Elemento | Qué es |
|---|---|
| Tabla | Una fila por máquina: **N.º**, **Nombre**, **VMID**, **Nodo**, **Almacenamiento** y **Discos (GiB)**. En un [lote por filas](#lote-por-filas) añade **Procesadores**, **Memoria (GiB)** y **Sistema operativo**. |
| Totales, espacio y reparto | Cuánto pide el lote, cuánto hay libre en cada almacenamiento y cuántas máquinas recibe cada nodo; los números saltados. |
| IP que recibirá cada máquina | Solo con [IP fija](#red-de-cada-tarjeta): la lista «máquina → IP» calculada antes de crear (ver [IP en serie](#ip-en-serie-en-un-lote)). |
| Errores (✕) y avisos (⚠) | Siempre **antes** de los botones. |
| **Volver al formulario** | Vuelve a editar; cualquier cambio invalida el resumen. |
| **Copiar resumen** | Lo copia al portapapeles. |
| **Simular** | Hace todo menos crear (ver [Simulación](#simulación)). |
| **Crear N máquinas** | Envía el lote. |
| **Nodo de destino para el reintento** | Solo en un [reintento](#reintentar-pendientes): lista «Los mismos nodos de antes» y los nodos. |

Los **errores** impiden crear: **Crear N máquinas** queda desactivado y ves «Corrige los errores marcados para poder crear
las máquinas.» El más habitual es que no quepan los discos:

![Resumen «Vas a crear 40 máquinas» bloqueado: el error en rojo «Las 40 máquinas necesitan 1280 GiB en «datos» del nodo pve y solo hay 1024 GiB libres. Caben 32.», un aviso naranja de memoria («En «pve» pides 80 GiB de memoria y hay 50 GiB libres. Las máquinas se crean apagadas; el problema aparecerá al encenderlas.»), el botón «Reducir a 32» y el botón «Crear 40 máquinas» desactivado.](img/48-lote-resumen-no-caben.png)

El botón **Reducir a N** baja la cantidad a las que caben y vuelve a generar el resumen. ProxLaunch nunca crea un lote a
medias por su cuenta.

Los **avisos** no bloquean. Los más frecuentes:

- **Nombre repetido:** «Ya existe una máquina llamada «srv-web-01» (número 105).» Proxmox permite dos máquinas con el
  mismo nombre, pero luego cuesta distinguirlas.
- **Memoria:** «En «pve2» pides 96 GiB de memoria y hay 64 GiB libres. Las máquinas se crean apagadas; el problema
  aparecerá al encenderlas.»
- **Memoria de un nodo desconocida** (falta `Sys.Audit`) y **permisos sin verificar**.
- **Espacio sobreasignado.** Algunos almacenamientos «solo ocupan el espacio a medida que se usa». Con ellos puedes pedir
  más discos de los que caben: «Estás pidiendo 300 GiB y solo hay 150 GiB libres en «local-lvm». Funciona mientras las
  máquinas no usen todo su disco; si se llena, todas las máquinas de ese almacenamiento pueden fallar.» Para continuar
  marca **Entiendo el riesgo de sobreasignar espacio** (no se recuerda). Si pides **más de 3 veces** lo que hay libre, ya
  es un error.
- **Discos que reservan todo su tamaño (ZFS sin `sparse`).** El resumen tiene una sección **Ocupación por almacenamiento**
  y, si hay ZFS sin `sparse`, un aviso con su propia casilla: «Entiendo que los discos de «zfs-datos» reservarán todo su
  espacio». Un ZFS sin `sparse` no se puede sobreasignar: si no caben, es un error. Al terminar, el informe trae las órdenes
  para dejarlos thin. Ver [Discos thin y gruesos](#discos-thin-y-gruesos).

**Confirmar.** Pulsa **Crear N máquinas**. Con **más de 10 máquinas** ProxLaunch pregunta otra vez (**Confirmar el
envío**): «Se enviarán N máquinas a Proxmox. ¿Continuar?», con **Crear las máquinas** o **Cancelar**. Si desde el resumen
pasaron **más de 5 minutos**, vuelve a leer el servidor antes de enviar; si algo cambió, no envía y te enseña el resumen
nuevo.

### Simulación

**Simular** hace **todo lo que haría el lote de verdad, menos crear**: vuelve a leer el servidor, planifica y comprueba
todo (espacio, nombres, nodos, memoria, permisos...).

![Resultado de «Simular»: título «Vas a crear 5 máquinas», la etiqueta «SIMULACIÓN — no se creó nada», la tabla de máquinas, totales y reparto, y debajo los detalles técnicos desplegados con la petición exacta de cada máquina (POST /nodes/pve1/qemu con vmid, name, sockets, cores, cpu, memory, scsihw, scsi0, net0 y tags). Botones «Volver al formulario», «Copiar resumen», «Informe de la simulación...», «Simular» y «Crear de verdad estas 5 máquinas».](img/49-lote-simulacion.png)

- Muestra el mismo resumen, marcado como «SIMULACIÓN — no se creó nada», y en detalles técnicos la orden exacta que se
  enviaría por cada máquina. No lleva claves ni cabeceras.
- **Informe de la simulación…** lo exporta (ver [Informe](#informe)).
- **Qué garantiza:** durante la simulación ProxLaunch solo **lee** del servidor. Puedes simular todas las veces que quieras,
  también con un usuario sin permiso para crear.
- **Qué no puede garantizar:** que Proxmox acepte cada máquina (por ejemplo, que otra persona use un número entre la
  simulación y el envío, que el espacio cambie, o que Proxmox rechace las etiquetas). Por eso, al pulsar **Crear de verdad
  estas N máquinas**, ProxLaunch vuelve a planificar y validar todo antes de enviar.
- **Con otra versión forzada** (modo avanzado) la simulación valida contra esa versión y lo indica. Si forzaste una versión
  **más nueva** que la del servidor, solo puedes simular.
- Con **una sola máquina** no hay resumen ni simulación: **Crear máquina** funciona como en el modo básico.

**Con las opciones de la máquina.** La simulación enseña también lo que cambian las [opciones](#opciones-de-la-máquina):
`tags` con tus etiquetas, `onboot`, `startup`, `description` (con las notas ya compuestas, el bloque automático y tu
texto), `pool` y `protection`, además de `mtu` y `rate` dentro de `net0`. Si marcaste **Encender al terminar**, la
última petición de cada máquina es `POST /nodes/<nodo>/qemu/<número>/status/start`, siempre después de todos los demás
ajustes:

![Resultado de «Simular» para 5 máquinas con las opciones fijadas: «SIMULACIÓN — no se creó nada», las líneas de opciones del resumen y, en los detalles técnicos desplegados, la petición de creación con net0, tags «proxlaunch;lote-a1b2c3d4;web;produccion», onboot 1, startup «order=2,up=30», description con el bloque «Creada con ProxLaunch 0.6.0», la fecha, el lote, el perfil y el usuario seguido de la nota, pool «produccion» y protection 1, y al final «POST /nodes/pve1/qemu/101/status/start». Botones «Volver al formulario», «Copiar resumen», «Informe de la simulación...», «Simular» y «Crear de verdad estas 5 máquinas».](img/65-simulacion-encender.png)

La simulación solo **lee** del servidor, también con estas opciones: no enciende ni protege nada.

### Mientras se crea: el progreso del lote

Al confirmar, el formulario se bloquea y aparece el progreso, con el título «Creando N máquinas»:

![Progreso del lote «Creando 12 máquinas»: barra «6 de 12 terminadas · 1 con error · 2 en curso», la casilla «Mostrar solo problemas», tabla con Estado, Nombre, VMID, Nodo y Detalle (varias «✓ Lista» en verde, una «✕ Con error» con «No hay espac...», dos «● Creando la máquina» en naranja y cuatro «○ Pendiente») y el botón «Cancelar lote».](img/50-lote-progreso-en-curso.png)

| Elemento | Qué hace |
|---|---|
| Barra | «7 de 20 terminadas · 1 con error · 2 en curso». Solo cuenta terminadas: no inventa porcentajes ni tiempos. Añade «N sin confirmar» y «N sin enviar» si los hay. |
| **Mostrar solo problemas** | Filtra la tabla. |
| Tabla (Estado, Nombre, VMID, Nodo, Detalle) | Una fila por máquina; el estado lleva siempre símbolo y texto. Si alguna máquina pidió [esperar la IP](#la-columna-ip-y-sus-estados), aparece además la columna **IP**. |
| Al seleccionar una fila | Aparece su **UPID** con **Copiar UPID** y sus detalles técnicos. |
| **Cancelar lote** | Ver [Cancelar y «Dejar de esperar»](#cancelar-y-dejar-de-esperar). |

ProxLaunch crea **una máquina a la vez por nodo** y hasta **4 nodos en paralelo**. No cierres la ventana mientras tanto
(ver [Cerrar ProxLaunch con un lote en curso](#cerrar-proxlaunch-con-un-lote-en-curso)).

### Estados de cada máquina

| Símbolo y estado | Qué significa | Qué hacer |
|---|---|---|
| ○ **Pendiente** | Está en la cola. | Esperar. |
| ● **Validando datos**, **Enviando a Proxmox**, **Creando la máquina**, **Comprobando el resultado**, **Ajustando la máquina** | Las etapas de una máquina. | Esperar. |
| ✓ **Lista** | Se creó y ProxLaunch lo comprobó. | Nada. Si dice «Se creó aunque Proxmox tardó en responder.», hubo un corte pero existe. |
| ⚠ **Lista, con avisos** | Se creó, pero Proxmox dejó algún aviso, o no se pudo **encender** («Se creó, pero no se pudo encender. Enciéndela desde Proxmox si la necesitas.») o falta un ajuste. | Lee los detalles técnicos o el aviso de la máquina. La máquina existe. Más avisos de encendido en [Encender al terminar](#encender-al-terminar-y-arrancar-con-el-servidor). |
| ✕ **Con error** | No se creó (el detalle dice por qué). | Corrige la causa y usa **Reintentar pendientes**. |
| ◐ **Quedó a medias** | Falló, pero quedó algo creado. | **Deshacer…** o bórrala en Proxmox. |
| ? **Sin confirmar (sigue en Proxmox)** | ProxLaunch esperó el tiempo máximo (10 minutos, o más si copiaba discos grandes) y la tarea sigue. No es un fallo. | **Comprobar ahora** más tarde. |
| ? **No sabemos si se creó** | Se cortó la conexión y no se sabe si Proxmox la creó. | **No la crees otra vez.** Pulsa **Comprobar ahora**. |
| – **No enviada** | Nunca salió hacia Proxmox, así que **no existe** («cancelaste el lote», «el lote se detuvo», «el nodo no respondió»…). | **Reintentar pendientes**. |
| – **No se creó** | Hubo un corte, pero ProxLaunch comprobó tres veces que no existe. | **Reintentar pendientes**. |
| ? **Existe, sin confirmar de quién es** | Existe, pero sin la etiqueta del lote. Podría ser de otra persona con el mismo número. | Verifícala en Proxmox. ProxLaunch no la borrará. |

**«No sabemos si se creó» y «Comprobar ahora».** ProxLaunch **nunca vuelve a enviar** una máquina que pudo haberse creado:
podría duplicarla. Antes de rendirse comprueba hasta tres veces (al instante, a los 5 y a los 15 segundos). Si sigue sin
saberlo, la deja así; al terminar el lote selecciona la fila y pulsa **Comprobar ahora**, o **Comprobar la dudosa** /
**Comprobar las N dudosas**. La comprobación **solo lee**.

### Pausas: el lote se detiene y te pregunta

A veces seguir enviando sería inútil o peligroso. ProxLaunch **pausa el lote** y abre un diálogo; si lo cierras sin
decidir, el botón **Decidir qué hacer…** vuelve a abrirlo.

![Diálogo «El lote se detuvo por un problema general»: «Proxmox no aceptó la etiqueta de la máquina. No se creó.», «No se enviará ninguna máquina más hasta que decidas.», una explicación sobre seguir sin etiquetas y los botones «Seguir sin etiquetas», «Reintentar» y «Cancelar lote» (este último, el seguro, con el foco).](img/51-lote-pausa.png)

| Título | Cuándo | Botones |
|---|---|---|
| **El lote se detuvo por un problema general** | Un error que afectaría a todas: sesión caducada, credenciales que dejaron de valer, cambió la huella, falta `VM.Allocate` o Proxmox no aceptó la etiqueta. Se detiene al **primer** caso. | **Reconectar…** (errores de sesión), **Seguir sin etiquetas** (etiqueta rechazada), **Reintentar**, **Cancelar lote**. |
| **El lote se detuvo: el mismo error se repite** | Fallaron **3 máquinas seguidas por la misma causa**. | **Continuar** (no vuelve a preguntar por esa causa en este lote), **Detener el lote**. |
| **El lote se detuvo: se perdió la conexión** | Conexión cortada más de 60 segundos. | **Comprobar y continuar**, **Cancelar lote**. |

El botón seguro (**Cancelar lote** o **Detener el lote**) es el que tiene el foco al abrirse.

- **Comprobar y continuar:** mira qué pasó con las máquinas sin confirmar y envía **solo las que faltaban**.
- **Reconectar…:** si vuelves a entrar al **mismo perfil**, el lote continúa; con otro servidor, el lote anterior queda
  cerrado.
- **Seguir sin etiquetas:** te pide confirmar; si aceptas con **Preparar el lote sin etiquetas**, se cancela este lote y se
  arma uno nuevo con lo que faltaba, cuyo resumen ves antes de crear nada.
- **Si un solo nodo deja de responder**, no se pausa todo: sus máquinas quedan «No enviada» y los demás nodos siguen.

### Cancelar y «Dejar de esperar»

**Cancelar lote** detiene los envíos. Si ya salió alguna máquina, pregunta (**Cancelar el lote**): «Las máquinas que ya se
enviaron seguirán creándose en Proxmox y se esperará su resultado. Las demás no se enviarán.» (**Cancelar el lote** o
**Seguir creando**). Las pendientes pasan a «No enviada». ProxLaunch **sigue esperando** las que ya estaban en marcha y
**no detiene ninguna tarea en Proxmox**; mientras espera, el botón pasa a **Dejar de esperar** (esas máquinas quedan como
«No sabemos si se creó»).

### Al terminar el lote

Cuando todas tienen resultado, el título pasa a «Lote terminado (N máquinas)»:

![Lote terminado (12 máquinas): barra «12 de 12 terminadas · 1 con error · 1 sin confirmar», tabla con varias máquinas «✓ Lista», una «✕ Con error» («No hay espacio suficiente en «datos»...») y una «? Sin confirmar (sigue en Proxmox)», y los botones «Comprobar la dudosa», «Deshacer...», «Reintentar pendientes», «Informe» y «Volver al formulario».](img/52-lote-progreso-terminado.png)

| Botón | Cuándo aparece |
|---|---|
| **Comprobar la dudosa** / **Comprobar las N dudosas**, **Comprobar ahora** | Hay máquinas «No sabemos si se creó» o «Sin confirmar». |
| **Deshacer…** | Siempre; se activa si hay algo que ProxLaunch pueda borrar. |
| **Reintentar pendientes** | Hay máquinas «No enviada», «No se creó» o «Con error». |
| **Reintentar ajustes** | Hay clones creados a los que les falta algún ajuste (etiquetas, arranque con el servidor, protección contra borrado, procesadores, memoria, disco o la [configuración inicial de cloud-init y la contraseña](#configuración-inicial-con-cloud-init)). Solo reenvía esos ajustes; no crea máquinas. Si la contraseña ya no está en memoria, hay que volver a escribirla. (No sale en la captura porque no hay clones.) |
| **Dejar de esperar la IP**, **Copiar lista de IPs**, **Exportar IPs…** | Solo si el lote usó [Esperar la IP](#esperar-la-ip). |
| **Informe** | Siempre. |
| **Volver al formulario** | Siempre. Si hay máquinas sin confirmar avisa: «No sabemos si algunas máquinas se crearon. Si vuelves y repites el lote, podrías duplicarlas.» |

En **Archivo > Ver el último lote** puedes volver a ver el último lote mientras no abras otro.

### Reintentar pendientes

**Reintentar pendientes** arma un **lote nuevo** con las máquinas que **no se crearon** («No enviada», «No se creó» y «Con
error»), con sus mismos nombres y números, y pasa por el resumen y la confirmación como cualquier lote (también puedes
**Simular**). Tiene su propio código de etiqueta. En el resumen aparece **Nodo de destino para el reintento**: **Los
mismos nodos de antes** conserva el reparto; elegir un nodo lleva todas a ese. **Nunca** incluye máquinas que podrían
existir («Lista», «Quedó a medias», «No sabemos si se creó», «Sin confirmar», «Existe, sin confirmar de quién es»):
compruébalas primero.

### Deshacer

**Deshacer…** elimina de Proxmox las máquinas que creó **este lote** en **esta sesión**. Nunca ocurre solo y siempre pide
confirmación.

![Ventana «Deshacer lo creado por el lote»: «¿Qué quieres deshacer?» con «Todo lo que creó el lote» marcado y «Solo las incompletas»; una lista con casillas (srv-web-01 a srv-web-04 marcadas «Lista», srv-web-05 «Falló y no se creó nada.» y srv-web-06 «No se envió: no existe en Proxmox.», estas dos desactivadas), la nota «Los archivos que subiste (ISOs e imágenes de disco) y las plantillas no se eliminan...», el aviso rojo «Se eliminarán estas 4 máquinas y sus discos de Proxmox. Esta acción no se puede deshacer.» y los botones «Eliminar 4 máquinas» y «Cancelar» (con el foco).](img/53-lote-deshacer.png)

| Elemento | Qué hace |
|---|---|
| **Todo lo que creó el lote** (defecto) / **Solo las incompletas** | Alcance: las incompletas son las «a medias», las «Lista, con avisos» y las rescatadas tras un corte. |
| Lista con casillas | Las que ProxLaunch no puede borrar salen desactivadas con el motivo. |
| **Eliminar N máquinas** / **Cancelar** | Confirma / cierra. **Cancelar** tiene el foco. |

Mientras borra ves «Deshaciendo el lote» y una tabla con el estado de cada máquina (**Pendiente**, **Comprobando**,
**Eliminando**, **Eliminada**, **Ya no existía**, **No se pudo eliminar**, **No se tocó**, **No sabemos si se eliminó**,
**No se procesó**). **Detener lo que falta** interrumpe el resto.

**Qué borra:** la máquina y los discos que tiene asignados (incluido el de UEFI). **Qué NO borra nunca:** máquinas ajenas
(solo las del lote, con su nombre y número y, si usaste etiquetas, con la etiqueta); máquinas bloqueadas por una tarea de
Proxmox; discos sueltos; archivos subidos ni plantillas; ni lo que no está en el lote. Las máquinas **encendidas** o
**protegidas contra borrado** del lote solo se tocan con tu confirmación expresa (ver
[Deshacer con máquinas encendidas o protegidas](#deshacer-con-máquinas-encendidas-o-protegidas)); si no la das, se omiten
(«Apágala en Proxmox y vuelve a intentarlo»). **Hasta cuándo:** solo mientras ProxLaunch siga abierto y conectado al
**mismo servidor**. Para deshacer un lote **después** de cerrar ProxLaunch, usa
[Lotes en el servidor](#lotes-en-el-servidor-inventario) (versión 0.8).

### Deshacer con máquinas encendidas o protegidas

Desde la versión 0.6, una máquina del lote que está **encendida** (por ejemplo, porque usaste **Encender al terminar**) o
**protegida contra borrado** ya no bloquea el Deshacer: puedes pedirle a ProxLaunch que la **apague a la fuerza**, le
**quite la protección** y la elimine. Como esto puede hacer perder datos no guardados, **siempre hay una confirmación
expresa**:

1. Eliges qué deshacer en **Deshacer lo creado por el lote** y pulsas **Eliminar N máquinas**.
2. ProxLaunch **lee** el estado de las máquinas elegidas («Comprobando las máquinas antes de deshacer…»; solo consulta, no
   cambia nada). Si ninguna está encendida o protegida (ni hay omisiones ni máquinas ilegibles), sigue sin preguntar más,
   como antes. Si no puede hacer la comprobación, no elimina nada: «No se pudo comprobar el estado de las máquinas antes de
   deshacer. No se eliminó nada; inténtalo de nuevo.»
3. Si hay máquinas encendidas o protegidas, se abre **Confirmar Deshacer con apagado o desprotección**:

![Ventana «Confirmar Deshacer con apagado o desprotección»: «Se apagarán a la fuerza estas máquinas encendidas. Se perderán los datos que no estén guardados:» con srv-web-01 (VMID 101) y srv-web-02 (VMID 102); «Se quitará la protección contra borrado a estas máquinas:» con srv-web-02 (VMID 102) y srv-web-03 (VMID 103); el aviso «Si no se puede quitar la protección de una máquina, no se eliminará y, si estaba encendida, quedará apagada.»; «Se omitirán porque están encendidas y tu usuario no tiene el privilegio VM.PowerMgmt para apagarlas:» con srv-web-04 (VMID 104); el cierre «Después se eliminarán junto con las demás máquinas que elegiste. Solo se tocan máquinas creadas por este lote; esto no se puede deshacer.»; la casilla desmarcada «Entiendo que se apagarán o desprotegerán máquinas y que puedo perder datos»; la nota sobre «Eliminar sin apagar ni desproteger» y los botones «Apagar, desproteger y eliminar» (desactivado), «Eliminar sin apagar ni desproteger» y «Cancelar».](img/66-deshacer-confirmacion-forzada.png)

| Elemento | Qué hace |
|---|---|
| Listas «Se apagarán…» y «Se quitará la protección…» | Cada máquina por **nombre y número (VMID)**. Es la lista exacta de lo que se tocará: solo esas, y ninguna más. |
| «Se omitirán porque…» | Las que no se tocarán porque falta `VM.PowerMgmt` (para apagar) o `VM.Config.Options` (para quitar la protección). |
| «No se pudo comprobar el estado de estas máquinas…» | Las que ProxLaunch no pudo leer. Si están encendidas o protegidas se omitirán; si no, se eliminarán. |
| Casilla **Entiendo que se apagarán o desprotegerán máquinas y que puedo perder datos** | Viene **desmarcada**. Sin marcarla no se puede forzar. |
| **Apagar, desproteger y eliminar** | Apaga y desprotege **solo las máquinas confirmadas** (las de las listas) y elimina todo lo que elegiste. Desactivado hasta marcar la casilla. No aparece si no hay ninguna que forzar. |
| **Eliminar sin apagar ni desproteger** | Las encendidas y protegidas **se omiten** y se quedan en Proxmox; el resto se elimina como siempre. |
| **Cancelar** | Es el botón predeterminado (y el de **Esc**): no se hace nada. |

Qué pasa con cada máquina confirmada, en este orden: **se apaga a la fuerza** (equivale a quitarle la corriente), **se le
quita la protección** y **se elimina**. Antes de cada paso ProxLaunch vuelve a comprobar que sigue siendo una máquina del
lote y que no está bloqueada.

- **Solo las confirmadas.** Si una máquina cambió después de que la vieras en el diálogo (por ejemplo, alguien la encendió
  mientras leías), **no está en la lista confirmada** y se omite como sin confirmar.
- **Si algo falla, no se elimina.** Si no se puede apagar o quitar la protección, la máquina **no se elimina**, queda con su
  motivo («No se pudo apagar «x», así que no se eliminó. Apágala desde Proxmox y vuelve a intentarlo.» o «No se pudo quitar
  la protección de «x», así que no se eliminó. Quítala desde Proxmox y vuelve a intentarlo.») y Deshacer sigue con las demás. Si
  no se puede quitar la protección de una máquina que estaba encendida, queda **apagada** (se apaga antes).
- **Sin privilegio.** Sin `VM.PowerMgmt` una máquina encendida se omite: «x» está encendida y no se pudo apagar: falta el
  privilegio VM.PowerMgmt. Apágala en Proxmox y vuelve a intentarlo.» Sin `VM.Config.Options` una protegida se omite: «x»
  está protegida y no se pudo desproteger: falta el privilegio VM.Config.Options. Quita la protección en Proxmox y vuelve a
  intentarlo.»
- **Nunca se fuerza** una máquina que no es del lote (ajena) ni una **bloqueada** por una tarea de Proxmox.
- **Informe.** El informe del lote anota por máquina lo que se hizo («Hecho: apagada a la fuerza, desprotegida, eliminada.») o
  por qué se omitió.

### Informe

**Informe** abre una ventana con el resultado completo del lote, en texto plano:

![Ventana «Informe del lote» con texto monoespaciado: «ProxLaunch — Informe del lote a1b2c3d4», fecha, perfil «Oficina», versión de Proxmox 9.2, servidor «clúster «demo»», el bloque «Resumen» (Pedidas 5, Creadas 3, Con error 1, Sin confirmar 1) y la tabla de máquinas con N.º, Nombre, VMID, Nodo, Resultado, Duración y UPID; botones «Copiar informe», «Guardar informe...» y «Cerrar».](img/54-lote-informe.png)

- **Copiar informe** lo pone en el portapapeles. **Guardar informe…** lo guarda como `.txt` (UTF-8); el nombre sugerido es
  `informe-lote-<código>.txt` (`simulacion-<código>.txt` para una simulación). Dan **exactamente el mismo texto**.
- Contiene: código del lote, fecha, perfil, versión de Proxmox y tipo de sitio; **Resumen**; tabla de **Máquinas**; **Detalle
  de las máquinas con problemas**; **Configuración de las máquinas**; avisos del plan; sección **Deshacer** (si la hubo); y
  **Cómo encontrar estas máquinas en Proxmox** (etiquetas y rango de números). Si alguna máquina quedó con discos que
  reservan todo su tamaño en ZFS, añade el bloque **Discos que reservan todo su tamaño** con las órdenes para el
  administrador (ver [Discos thin y gruesos](#discos-thin-y-gruesos)); en la ventana tiene además botones **Copiar** y
  **Copiar todas**.
- **No contiene:** la dirección ni la IP del servidor, tu usuario, claves, tokens, contraseñas o tickets (del UPID se
  oculta el usuario). Tampoco el contenido de la configuración inicial de cloud-init (usuario, claves SSH o contraseña).
  Sí contiene nombres de máquinas, de nodos y de tu perfil y, si usaste [Esperar la IP](#esperar-la-ip), una sección
  **Direcciones IP** con la IP de cada máquina: revísalo antes de enviarlo fuera de tu organización.
- Con un lote hecho, **Lote > Guardar el informe del lote como CSV…** lo guarda en una hoja de cálculo (ver
  [Formatos de archivo](#informe-del-lote-en-csv)).

### Cerrar ProxLaunch con un lote en curso

Si cierras con un lote en marcha (o deshaciendo), ProxLaunch pregunta (**Hay un lote en curso**): «Hay un lote en curso (X
de N terminadas). Si cierras, las tareas ya enviadas seguirán en Proxmox, pero ProxLaunch no enviará el resto ni podrá
deshacer lo creado.» Opciones: **Seguir en ProxLaunch** y **Cerrar de todos modos**. Si cierras: no se envía ninguna máquina
más; **las tareas ya enviadas no se detienen**; se guarda un **informe parcial** (`parcial-<código>.txt`) en la carpeta
`informes` de tus datos; y la próxima vez verás «El último lote se cerró sin terminar. Informe: <ruta>». El lote **no se
restaura**: revisa en Proxmox qué se creó (por la etiqueta `lote-<código>` o por el rango de números). Desde la 0.8 puedes
volver a encontrar ese lote con [Lotes en el servidor](#lotes-en-el-servidor-inventario).

---

## Lotes en el servidor (inventario)

El **Deshacer** de siempre solo funciona con el lote que acabas de crear y mientras ProxLaunch sigue abierto. Si lo cierras,
ya no puedes borrar lo que creó. Desde la versión 0.8, **Archivo > Lotes en el servidor…** abre una ventana que **vuelve a
encontrar** los lotes que ProxLaunch creó en el servidor, aunque los hicieras otro día o en otra sesión, y te deja **verlos,
exportarlos a CSV y deshacerlos**.

¿Cómo los reconoce? ProxLaunch marca cada máquina que crea con **dos etiquetas**: `proxlaunch` y `lote-<código>` (por
ejemplo `lote-ab12cd34`). El **código** de 8 caracteres identifica al lote. La ventana busca esas etiquetas en el servidor.

![Menú «Archivo» desplegado con «Conectar...», «Cerrar sesión», «Ver el último lote», «Archivos subidos en esta sesión…», «Lotes en el servidor…», «Crear plantilla desde imagen cloud…», «Importar desde libvirt…» y «Salir».](img/85-menu-lotes-servidor.png)

*El menú **Archivo** con la entrada nueva **Lotes en el servidor…**.*

### Cuándo está disponible

- **Archivo > Lotes en el servidor…** se activa con una conexión lista (en todas las versiones de Proxmox admitidas). Sin
  conexión: «Conéctate a un servidor para ver sus lotes.»
- Necesitas **`VM.Audit`** en `/vms` para ver las máquinas (ya está en el rol). Sin él la lista sale vacía: «No ves ninguna
  máquina en este servidor. Puede que no haya ninguna o que tu usuario no tenga el permiso «VM.Audit». Pide al
  administrador que te lo dé.»
- Solo se abre **una** ventana a la vez. Si cambias de servidor, la ventana se cierra sola y nada se ejecuta contra el
  servidor nuevo.
- **Lo que no encuentra:** las máquinas creadas con **Seguir sin etiquetas** o sin ninguna etiqueta. Esas se borran desde
  Proxmox, o desde **Lote > Deshacer** si el lote sigue abierto en esta sesión.

### La lista de lotes

![Ventana «Lotes en el servidor»: el texto de introducción sobre las etiquetas «proxlaunch» y «lote-<código>», el cuadro de búsqueda, el botón «Comprobar», el contador «3 lote(s) encontrado(s).», una tabla con las columnas Lote, Máquinas, Se pueden deshacer, Fecha y Aviso con tres lotes («sin leer» en las columnas de deshacer y fecha) y, abajo, las casillas «Incluir la IP…» y «Exportar todos los lotes» con los botones «Obtener IP», «Exportar CSV…», «Deshacer…» y «Cerrar». El botón «Cancelar la lectura» aparece solo mientras se lee.](img/77-inventario-lotes.png)

Al abrirla se lee la lista del servidor con **una sola petición**; solo **leer** (no cambia nada).

| Elemento | Qué hace | Valores | Defecto |
|---|---|---|---|
| Cuadro de búsqueda | Filtra por **código de lote o nombre de máquina**. | Texto, por ejemplo `ab12` o `srv-web`. | Vacío (todos). |
| **Comprobar** | Vuelve a leer la lista y el lote elegido. Solo lee. | Botón. | — |
| **Cancelar la lectura** | Corta lo que se esté leyendo; lo que llegue tarde se descarta. | Botón, solo visible mientras lee. | — |
| Columna **Lote** | El código de 8 caracteres. | `ab12cd34`. | — |
| Columna **Máquinas** | Cuántas máquinas lleva esa etiqueta. | Número. | — |
| Columna **Se pueden deshacer** | Cuántas de ellas puede borrar ProxLaunch desde aquí. | Número, o «sin leer» hasta elegir el lote. | «sin leer» |
| Columna **Fecha** | Cuándo se creó, según la **nota de origen** de las máquinas. | `2026-11-20 10:15` o «desconocida». | «sin leer» |
| Columna **Aviso** | «Abierto en esta sesión.», «No parece creado por ProxLaunch.» o el aviso del código no válido. | Texto. | Vacío. |

Mensajes de la lista: «N lote(s) encontrado(s).», «Ninguna de las N máquinas que ves lleva una etiqueta de lote, así que no
hay nada que mostrar aquí.» y «Ningún lote coincide con la búsqueda.» Un código que no tiene 8 caracteres de ProxLaunch
sale con «El código «x» no es de ProxLaunch (debería ser de 8 caracteres como «ab12cd34»). No se puede deshacer desde aquí.»

### El detalle de un lote

Elige un lote y ProxLaunch lee **la configuración de cada máquina** (una lectura por máquina, con un máximo de lecturas a la
vez) para saber si es suya de verdad. No se repite la lectura hasta que pulses **Comprobar**.

![Detalle de un lote: tabla con las columnas Nombre, VMID, Nodo, Estado, Bloqueo, Plantilla, Protegida, Nota de origen, IP y Se puede deshacer desde aquí, con casillas marcadas en las máquinas deshacibles y el motivo en las que no.](img/78-inventario-detalle.png)

| Columna | Qué muestra |
|---|---|
| **Nombre**, **VMID**, **Nodo** | La máquina y dónde está. El nombre lleva la **casilla** para deshacerla (solo si se puede). |
| **Estado** | «encendida», «apagada» o «desconocido (Proxmox aún no lo informa)». |
| **Bloqueo** | Si Proxmox está haciendo algo con ella (copia de seguridad, clonación, migración, snapshot…). |
| **Plantilla**, **Protegida** | «sí» / «no». |
| **Nota de origen** | «coincide» (la nota dice que es de este lote), «de otro lote» o «falta». |
| **IP** | Vacía hasta pulsar **Obtener IP**. |
| **Se puede deshacer desde aquí** | «Sí», o «No se puede deshacer desde aquí:» y el motivo. |

### Exportar a CSV

**Exportar CSV…** guarda un CSV (UTF-8 con BOM, separador `;`) con una fila por máquina. **No sirve para importar**: es solo
un informe. Nunca lleva la nota completa ni credenciales.

| Elemento | Qué hace | Defecto |
|---|---|---|
| **Exportar todos los lotes** | Exporta todos los lotes de la lista (los que no se habían leído se leen antes) en vez de solo el elegido. | Desmarcada. El archivo se sugiere como `lote-<código>.csv`, o `lotes-servidor.csv` con todos. |
| **Incluir la IP (necesita el agente invitado)** | Añade las columnas `ip` e `ip_estado`. | Desmarcada. |
| **Obtener IP** | Pregunta al agente invitado de cada máquina del lote por su IP. | Necesita `VM.Monitor` (8.x) o `VM.GuestAgent.Audit` (9.x) en `/vms`. Sin él: «Para ver la IP tu usuario necesita el privilegio X en las máquinas. Pídeselo a tu administrador.» |

Columnas del CSV: `lote`, `fecha`, `nombre`, `vmid`, `nodo`, `estado`, `bloqueo`, `plantilla`, `protegida`, `etiquetas`,
`nota_origen` (`coincide`, `falta` u `otro_lote`), `deshacible`, `motivo` y, con IP, `ip` e `ip_estado`. Si no eliges ruta, no se
crea nada. Al terminar: «CSV guardado en «lote-ab12cd34.csv».»

### Deshacer un lote del servidor: doble control

Este es el único botón de la ventana que **escribe** en el servidor. Como puede borrar máquinas de otro día, tiene **doble
control**: una máquina solo se puede deshacer si **las dos cosas son ciertas** y, además, tú escribes el código del lote.

**Control 1: ProxLaunch debe poder demostrar que la máquina es suya.** Se lee su configuración **justo ahora** y se exige:

1. Lleva las **dos etiquetas**: `proxlaunch` y `lote-<código>` (la del lote que estás deshaciendo).
2. Su **nota de origen** («Creada con ProxLaunch…») nombra **el mismo lote**.
3. **No es una plantilla.**

Nunca se decide por el nombre de la máquina. Cada máquina que no cumple sale **sin casilla** y con su motivo:

| Motivo en la columna | Qué significa |
|---|---|
| Le falta la etiqueta «x». Sin las dos etiquetas no puedo asegurar que la creó ProxLaunch… | Le falta `proxlaunch` o `lote-<código>`. |
| No tiene la nota «Creada con ProxLaunch» de este lote (se creó con la nota desactivada o alguien la cambió)… / Su nota dice que es del lote x. | La nota falta o es de otro lote. |
| Es una plantilla; no se borra desde aquí. | Las plantillas no se tocan. |
| Está ocupada (copia de seguridad en curso…); espera a que termine. | Proxmox tiene un bloqueo sobre ella. |
| Proxmox aún no informa su estado; pulsa «Comprobar» en unos segundos. / No se pudo leer su configuración. / El servidor de pve2 no responde. / Ya no existe. | No se pudo comprobar. |
| Tu usuario no puede borrar máquinas (falta «VM.Allocate» en /vms/N). Pide el permiso al administrador. | Falta `VM.Allocate`. |

**Control 2: lista desmarcable y código escrito.** Los pasos:

1. Las máquinas que se pueden deshacer vienen **marcadas** (casilla junto al nombre). **Desmarca** las que quieras **conservar**.
   Máximo **100 a la vez**: «Se pueden borrar como máximo 100 máquinas a la vez. Desmarca algunas y repite el proceso.»
2. Pulsa **Deshacer…**. Si algo lo impide, el botón sale desactivado y el motivo se ve debajo: «Marca al menos una máquina para
   deshacer.», «Ninguna máquina de este lote se puede deshacer desde aquí…» o, si el lote sigue abierto en esta sesión,
   «Este lote sigue abierto en esta sesión. Usa Lote > Deshacer para no borrar dos veces.»
3. ProxLaunch **relee** el estado de las marcadas («Comprobando las máquinas antes de borrar…»). Si alguna está **encendida o
   protegida**, aparece [Confirmar Deshacer con apagado o desprotección](#deshacer-con-máquinas-encendidas-o-protegidas), con su
   casilla desmarcada: sin ella no se apaga ni se desprotege nada.
4. Aparece **Confirmar el borrado**: «Se borrarán N máquinas del lote ab12cd34 y sus discos. No se puede deshacer.» y «Escribe
   el código del lote (ab12cd34) para confirmar. Así evitas borrar por error.» **Borrar definitivamente** queda
   **desactivado** hasta que el texto coincide con el código (no distingue mayúsculas ni espacios en los extremos). **Cancelar**
   es el botón predeterminado (y el de **Esc**).

![Panel de confirmación dentro de la ventana «Lotes en el servidor», con el aviso en rojo «Se borrarán 3 máquinas del lote e5f60718 y sus discos. No se puede deshacer.», el texto «Escribe el código del lote (e5f60718) para confirmar», un campo de texto y los botones «Borrar definitivamente» (desactivado) y «Cancelar».](img/79-inventario-deshacer-codigo.png)

5. Se borra máquina por máquina, **releyendo su configuración justo antes de cada borrado** (si ya no cumple el control 1, se
   omite). Ves una tabla **Resultado del borrado** con el estado de cada una y el botón **Detener el borrado** (no se envía
   ninguna eliminación más; las ya enviadas siguen). Al terminar: «3 eliminada(s), 1 sin tocar.» y la lista se relee.

**Qué se borra y qué no.** Igual que el [Deshacer de siempre](#deshacer): la máquina y los discos que tiene asignados; **sin
purgar** (ProxLaunch no usa la opción «purge» de Proxmox, así que no limpia a la máquina de otras configuraciones como
trabajos de copia de seguridad) y **sin borrar discos sueltos**. Nunca toca plantillas, archivos subidos ni máquinas ajenas.

- **No puedes cerrar la ventana mientras borra.** Pulsa **Detener el borrado** y espera: «Se están borrando máquinas…».
- **Mientras se deshace un lote desde aquí**, **Lote > Deshacer** de ese mismo lote queda bloqueado: «Este lote se está
  deshaciendo desde «Lotes en el servidor». Espera a que termine.» Y al revés (ver arriba).
- **«Ya no estaba(n) (no la borró ProxLaunch)»** cuenta las que desaparecieron antes de que ProxLaunch llegara a borrarlas.

---

## Perfiles de máquina

Un **perfil de máquina** es una configuración de **hardware** ya preparada: procesadores, memoria, tipo de arranque,
discos y red. Al elegirlo, ProxLaunch rellena el formulario. Sirve para no volver a escribir lo mismo cada vez. **No es
una plantilla de Proxmox ni un perfil de conexión.**

- **Lo que un perfil aplica:** el tipo de arranque, los sockets y núcleos, el tipo de CPU, la memoria, el ballooning, los
  discos (tamaño, conexión, formato y opciones) y las redes (con el **MTU** y el **límite de velocidad** de cada
  tarjeta), y, de las [opciones de la máquina](#opciones-de-la-máquina), solo **Arrancar con el servidor**.
- **Lo que nunca toca:** el **nombre** de la máquina, su **número (VMID)**, el **nodo** y el bloque **Lote**. Un perfil
  tampoco elige el archivo ISO ni instala nada por sí solo, y **no guarda** **Encender al terminar**, las notas, las
  etiquetas, el pool, la protección contra borrado ni el orden y la espera de arranque: esas las decides cada vez. Desde la
  0.7 tampoco guarda la [configuración inicial de cloud-init](#configuración-inicial-con-cloud-init) ni **Esperar la IP**
  (por eso un perfil no hace que un lote pase al formato 4).

El grupo **Perfil de máquina** está arriba del formulario, en modo básico y avanzado. Con un lote en marcha queda
desactivado.

![Grupo «Perfil de máquina» con «Servidor mediano — De fábrica» elegido, el resumen «4 núcleos · 4 GiB · 1 disco de 64 GiB», la descripción «Para aplicaciones web.», el botón de ayuda «?» y el botón «Guardar como perfil...».](img/39-selector-perfil.png)

| Elemento | Modo | Qué hace |
|---|---|---|
| Lista de perfiles | Básico | **Personalizado** (solo un estado), los 9 de fábrica («Servidor pequeño — De fábrica») y los tuyos. Al abrir el formulario se aplica **Servidor pequeño**. |
| Resumen y descripción | Básico | Por ejemplo «4 núcleos · 4 GiB · 1 disco de 64 GiB». |
| «?» | Básico | Ayuda sobre qué es un perfil. |
| **Guardar como perfil…** | Básico | Abre [Guardar como perfil de máquina](#guardar-tu-propio-perfil). |
| **Guardar cambios en el perfil «X»** | Básico, solo con un perfil **tuyo** modificado | Reemplaza su hardware (pide confirmar). |
| **Administrar perfiles…** | Avanzado | Abre [Administrar perfiles](#administrar-perfiles-modo-avanzado). |
| **Avisos del perfil** + **Cerrar** | Básico | Panel con las pistas que no sirvieron. |
| **Compatibilidad del perfil** | Básico | Con ✕ lo que impide crear; con ⚠ lo que solo conviene saber. |

### Perfiles de fábrica

ProxLaunch trae nueve perfiles. **No se pueden modificar ni borrar**; si quieres una variante, duplícala. El **id** es
el que se escribe en la columna `perfil` de un CSV (no depende del idioma):

| Perfil | Id (para el CSV) | Para qué | Núcleos | Memoria | Disco |
|---|---|---|---|---|---|
| **Servidor pequeño** (el que se aplica al abrir) | `fabrica.servidor-pequeno` | Pruebas y servicios ligeros. | 2 | 2 GiB | 32 GiB |
| **Servidor mediano** | `fabrica.servidor-mediano` | Aplicaciones web. | 4 | 4 GiB | 64 GiB |
| **Base de datos** | `fabrica.base-de-datos` | Bases de datos. | 4 | 8 GiB | 100 GiB |
| **Servidor grande** | `fabrica.servidor-grande` | Cargas pesadas. | 8 | 16 GiB | 128 GiB |
| **Escritorio (hardware compatible)** | `fabrica.escritorio-compatible` | Sistemas sin controladores virtio: disco SATA, tarjeta Intel E1000 y arranque UEFI. | 4 | 4 GiB | 80 GiB |
| **Mínimo** | `fabrica.minimo` | Disco y red básicos, para probar. | 1 | 512 MiB | 8 GiB |
| **Windows 11 (escritorio)** | `fabrica.windows-11` | Instalar Windows 11: UEFI, TPM y agente de QEMU. El ISO se elige después. | 4 | 8 GiB | 64 GiB |
| **Windows Server** | `fabrica.windows-server` | Instalar Windows Server 2022 o 2025: UEFI, TPM y agente. El ISO se elige después. | 4 | 8 GiB | 80 GiB |
| **Linux (Red Hat y otros)** | `fabrica.linux-red-hat` | Instalar Linux, en especial Red Hat, Rocky o Alma. El ISO se elige después. | 2 | 4 GiB | 40 GiB |

Todos usan un solo socket y una interfaz de red. Los seis primeros crean un disco vacío; los tres últimos dejan marcado el
origen «Instalar desde un archivo ISO» **sin archivo**: tú lo eliges.

### Usar un perfil

1. En **Perfil de máquina**, abre la lista y elige uno.
2. El formulario se rellena con su hardware. La barra de estado dice «Perfil «Servidor mediano» aplicado». Tu nombre,
   número y nodo siguen como estaban.
3. Sigue como siempre: **Crear máquina**, o **Ver resumen** si es un lote.

**Qué pasa con las opciones de la máquina.** Al aplicar un perfil, **Arrancar con el servidor** toma el valor del perfil y
**Encender al terminar** vuelve a quedar **desmarcada** (el perfil nunca la guarda). Las notas, las etiquetas, el pool, el
orden y la espera de arranque y la protección contra borrado **se quedan como las tenías** en el formulario. El **MTU** y
el **límite de velocidad** de cada tarjeta sí vienen del perfil. Un perfil guardado con 0.5.1 se aplica con MTU «Heredar
del bridge», sin límite y con **Arrancar con el servidor** desmarcada.

**«(modificado)» y «Personalizado».** Si cambias cualquier dato de hardware después de elegir un perfil, la lista dice, por
ejemplo, «Servidor mediano — De fábrica (modificado)»: el perfil guardado no cambia. Si abres un lote guardado, o el perfil
que usabas se elimina, la lista muestra «Personalizado». **Si ya cambiaste cosas y eliges otro perfil**, ProxLaunch
pregunta (**Cambiar de perfil**: «Se reemplazarán los ajustes de hardware que cambiaste.»): **Reemplazar** o **Cancelar**.

**Almacenamiento y red del perfil (pistas).** Un perfil puede recordar en qué almacenamiento y bridge estaba cada disco e
interfaz. Son **pistas**: si existen en el nodo se usan; si no, ProxLaunch usa los predeterminados y te avisa. Nunca
inventa un almacenamiento.

![Grupo «Perfil de máquina» con un perfil propio modificado: «Servidor web de la oficina (modificado)», el aviso «El perfil pedía el almacenamiento «almacen-viejo», que no existe en «pve1». Se usó «datos».» con el botón «Cerrar», el bloque «Compatibilidad del perfil» con «✕ Memoria: La memoria debe ser de al menos 16 MiB.» y los botones «Guardar como perfil...» y «Guardar cambios en el perfil «Servidor web de la oficina»».](img/40-selector-perfil-modificado.png)

### Guardar tu propio perfil

1. Deja el formulario como quieres el hardware.
2. Pulsa **Guardar como perfil…** o abre **Perfiles > Guardar como perfil de máquina…**.
3. Completa el diálogo y pulsa **Guardar perfil** («Perfil «X» guardado»).

![Ventana «Guardar como perfil de máquina»: «Se guardará el hardware actual del formulario: procesador, memoria, discos y redes (con su MTU y límite de velocidad), y si arranca con el servidor. No se guarda el nombre de la máquina, su número ni el nodo.», el resumen «4 núcleos · 4 GiB · 2 discos (132 GiB en total)», «Nombre del perfil» con «Servidor web», «Descripción (opcional)», la casilla marcada «Recordar los nombres de almacenamiento y red (solo sirven en servidores que los tengan)» y los botones «Guardar perfil» y «Cancelar».](img/41-guardar-perfil.png)

| Campo | Modo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|---|
| **Nombre del perfil** | Básico | Cómo se verá en la lista. | Texto. | «Mi perfil» (o «… (2)» si ya existe). | 1 a 60 caracteres; no puede repetir el de otro perfil (de fábrica o tuyo); no puede parecer un token. |
| **Descripción (opcional)** | Avanzado | Para qué sirve. | Texto. | Vacío. | Hasta 200 caracteres. |
| **Recordar los nombres de almacenamiento y red…** | Avanzado (en básico se usa el valor por defecto) | Guarda los nombres como pistas. También recuerda el origen (ISO, disco, plantilla) y el nombre del archivo. | Casilla. | Marcada. | Si la desmarcas, el perfil queda con origen «disco vacío» y sin pistas. |

Puedes tener hasta **100 perfiles propios**. Si el formulario tiene errores, el diálogo los lista («Corrige esto en el
formulario antes de guardar el perfil») y no te deja guardar. **Guardar como perfil…** no está disponible en un
[lote por filas](#lote-por-filas).

### Administrar perfiles (modo avanzado)

En **Ajustes > Modo > Avanzado**, **Perfiles > Administrar perfiles…** abre la gestión:

![Ventana «Administrar perfiles de máquina»: texto «Un perfil de máquina es un punto de partida con el hardware ya elegido (procesador, memoria, discos y red). No es una plantilla de Proxmox ni un perfil de conexión.», tabla con Nombre, Tipo y Resumen de los nueve perfiles «De fábrica» y «Servidor web de la oficina» (Propio, seleccionado), su descripción y los botones «Usar en el formulario», «Guardar el formulario como perfil...», «Duplicar...», «Renombrar...», «Eliminar...», «Importar...», «Exportar...» y «Cerrar».](img/42-administrar-perfiles.png)

| Botón | Qué hace |
|---|---|
| **Usar en el formulario** | Aplica el perfil elegido. |
| **Guardar el formulario como perfil…** | Lo mismo que **Guardar como perfil…**. |
| **Duplicar…** | Hace una copia editable; propone «Copia de X». Sirve para partir de uno de fábrica. |
| **Renombrar…** | Cambia nombre y descripción de un perfil tuyo. |
| **Eliminar…** | Pide confirmar («¿Eliminar el perfil «X»? Los lotes que ya guardaste no cambian.»). |
| **Importar…** / **Exportar…** | Ver más abajo. |
| **Cerrar** | Cierra. |

Con uno de fábrica, **Renombrar…** y **Eliminar…** están desactivados y la ventana explica: «Los perfiles de fábrica no se
pueden cambiar. Duplícalo para hacer tu propia versión.»

### Compartir perfiles: exportar e importar

**Exportar.** Elige uno o varios perfiles y pulsa **Exportar…**:

![Ventana «Exportar perfiles»: «Se exportará el perfil «Servidor web de la oficina».», la casilla desmarcada «Incluir los nombres de almacenamiento y red», el texto «El archivo nunca incluye contraseñas, tokens, direcciones ni nombres de usuario.» y los botones «Elegir dónde guardar...» y «Cancelar».](img/43-exportar-perfiles.png)

La casilla **Incluir los nombres de almacenamiento y red** viene **desmarcada** (esos nombres son de tu servidor y casi
nunca existen en el de otra persona). El archivo se llama, por ejemplo, `servidor-web.proxlaunch-perfiles.json`.

**Importar.** Pulsa **Importar…** y elige un archivo de perfiles. **Todavía no se guardó nada.**

![Ventana «Importar perfiles de máquina»: «El archivo tiene 3 perfiles. Se pueden importar 2.», «Todavía no se guardó nada.», tabla con Importar, Nombre, Resumen y Estado («✔ Nuevo» para «Servidor de bases de datos», «⚠ Nombre repetido: se conservan ambos» para «Servidor web de la oficina» y «✖ No válido» para «Servidor de pruebas»), el grupo «Este nombre ya existe» con «Conservar ambos (el importado se renombra)», «Reemplazar el perfil que ya tengo» y «Omitir este perfil», y los botones «Importar 2 perfiles» y «Cancelar».](img/44-importar-perfiles.png)

| Estado | Qué significa |
|---|---|
| ✔ Nuevo | Se importará tal cual. |
| ⚠ Nombre repetido: se conservan ambos | Ya tienes uno igual. En **Este nombre ya existe** eliges **Conservar ambos (el importado se renombra)** (lo normal), **Reemplazar el perfil que ya tengo** (solo con perfiles tuyos y con una confirmación más) u **Omitir este perfil**. Un perfil de fábrica nunca se reemplaza. |
| ✖ No válido | El archivo trae ese perfil dañado; no se puede marcar. |

Pulsa **Importar N perfiles**. Los importados son siempre perfiles **tuyos**. Límite: 100 perfiles. El formato del archivo
está en [Formatos de archivo](#perfiles-de-máquina-archivo-de-perfiles).

### Dónde se guardan

Tus perfiles van en `perfiles_maquina.json`, en la carpeta de configuración (ver
[Qué se guarda y dónde](#qué-se-guarda-y-dónde)). Si el archivo se dañó, ProxLaunch guarda una copia y empieza con la lista
vacía. Si lo creó una versión más nueva de ProxLaunch, tus perfiles se muestran pero no se pueden modificar.

---

## Guardar y abrir lotes

Un **lote guardado** es un archivo que recuerda cómo preparaste un lote, para repetirlo otro día o en otro servidor. Se
guarda como `.proxlaunch-lote.json`. Ejemplos listos para abrir: [`lote-homogeneo.proxlaunch-lote.json`](ejemplos/lote-homogeneo.proxlaunch-lote.json)
(3 servidores web iguales) y [`lote-por-filas.proxlaunch-lote.json`](ejemplos/lote-por-filas.proxlaunch-lote.json) (3 máquinas
distintas). Su estructura está en [Formatos de archivo](#lote-guardado-archivo-de-lote).

El menú es **Lote**:

![Menú «Lote» desplegado: «Abrir lote...» Ctrl+O, «Guardar lote...» Ctrl+S, «Guardar lote como...» Ctrl+Shift+S, una línea separadora, «Importar desde CSV...», «Descargar plantilla CSV...», otra línea separadora y «Guardar el informe del lote como CSV...».](img/02-menu-lote.png)

| Opción | Atajo | Qué hace | Cuándo está activa |
|---|---|---|---|
| **Abrir lote…** | Ctrl+O | Carga un lote guardado. | Con sesión lista y sin lote en curso. **Necesita estar conectado.** |
| **Guardar lote…** | Ctrl+S | Guarda el lote actual. | Con sesión lista (también con un lote en marcha). |
| **Guardar lote como…** | Ctrl+Shift+S | Guarda con otro nombre o en otro sitio. | Igual que la anterior. |
| **Importar desde CSV…** | | Ver [Importar desde CSV](#importar-máquinas-desde-un-csv). | Sin lote en curso; no exige conexión (la vista previa avisa). |
| **Descargar plantilla CSV…** | | Guarda un CSV de ejemplo. | Siempre. |
| **Guardar el informe del lote como CSV…** | | Guarda el resultado del último lote en CSV. | Con un lote de más de una máquina (en curso o terminado). |

### Qué se guarda

El lote es **autocontenido**: lleva la configuración de hardware (con los nombres de almacenamiento y red que usaste), la
cantidad, el patrón de nombres, el número de máquina inicial **solo si lo escribiste tú**, dónde crearlas, el reparto, si
etiquetar, el nombre del lote y la versión de Proxmox con la que lo guardaste. Desde la versión 0.6 guarda también las
[opciones de la máquina](#opciones-de-la-máquina): **Encender al terminar**, **Arrancar con el servidor**, orden y espera de
arranque, las casillas y el texto de las notas, las etiquetas propias, el pool, **Proteger contra borrado** y, por tarjeta,
el MTU y el límite de velocidad. En un [lote por filas](#lote-por-filas) guarda además cada fila (con lo que sobrescribe
de esas opciones).

> **Compatibilidad.** Si el lote usa alguna de esas opciones, se guarda en el **formato 3** y **ProxLaunch 0.5.1 no lo
> abre** (dice que lo creó una versión más nueva). Un lote que no usa ninguna se sigue guardando en el formato 1 o 2, que
> 0.5.1 sí abre. Ver [Compatibilidad con versiones anteriores](#compatibilidad-con-versiones-anteriores). Ejemplo listo para
> abrir: [`lote-con-opciones.proxlaunch-lote.json`](ejemplos/lote-con-opciones.proxlaunch-lote.json).

**Desde la versión 0.7**, el lote guarda también la [configuración inicial de cloud-init](#configuración-inicial-con-cloud-init)
(usuario, **claves SSH públicas**, red de cada tarjeta con su IP o IP en serie y puerta de enlace, DNS, dominio, actualizar
paquetes, **identificadores** de los scripts y la casilla del agente invitado) y [Esperar la IP](#esperar-la-ip) con su plazo.
Fíjate en que las **claves públicas** y las **direcciones IP** quedan escritas en el archivo: son datos que se pueden
compartir, pero no son secretos de ProxLaunch. **La contraseña nunca se guarda**: al abrir un lote que la usaba ves «Este lote
usaba una contraseña de cloud-init y no se guardó. Vuelve a escribirla antes de crear las máquinas.»

> **Compatibilidad (0.7).** Un lote que usa cloud-init o **Esperar la IP** se guarda en el **formato 4**, que **ProxLaunch
> 0.6.0 no abre** (ni 0.5.1). Un lote que no usa nada de la versión 0.7 se sigue guardando en el formato de antes, que 0.6.0
> sí abre. Ver [Compatibilidad con versiones anteriores](#compatibilidad-con-versiones-anteriores). Ejemplo listo para
> abrir: [`lote-cloudinit.proxlaunch-lote.json`](ejemplos/lote-cloudinit.proxlaunch-lote.json).

**Desde la versión 0.8**, el lote guarda también la [red del clon](#red-del-clon) (qué tarjetas se cambian, quitan o añaden)
y el [firewall de la máquina](#firewall-de-la-máquina) (activado, grupo, políticas y DHCP). **No se guarda** la casilla
«Entiendo que la máquina no aceptará conexiones por la red»: al abrir el lote hay que volver a marcarla.

> **Compatibilidad (0.8).** Un lote que usa la red del clon o el firewall se guarda en el **formato 5**, que **ProxLaunch
> 0.7.0 no abre** (ni 0.6.0 ni 0.5.1). Un lote que no usa nada de la 0.8 se sigue guardando en el formato de antes. Ejemplo
> listo para abrir: [`lote-red-firewall.proxlaunch-lote.json`](ejemplos/lote-red-firewall.proxlaunch-lote.json).

**Desde la versión 0.9**, el lote guarda también el [hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas) (los
mapeos PCI y USB con sus opciones) y, si vienes de [libvirt](#migrar-una-máquina-desde-libvirt), las **imágenes de cada disco** y
la **MAC conservada**. **No se guarda** el archivo XML ni su contenido ni su ruta. Una CPU personalizada se guarda como un tipo
de CPU más. Si al abrir el lote el servidor ya no tiene un mapeo o una CPU, ProxLaunch lo dice («El mapeo «…» ya no existe en
este servidor. Elige otro.») y no crea nada hasta que lo corrijas.

> **Compatibilidad (0.9).** Un lote que usa mapeos PCI o USB, una MAC conservada o más de una imagen de disco se guarda en el
> **formato 6**, que **ProxLaunch 0.8.0 no abre** (ni las anteriores). Un lote que no usa nada de la 0.9 se sigue guardando en
> el formato de antes. Ejemplo listo para abrir:
> [`lote-libvirt.proxlaunch-lote.json`](ejemplos/lote-libvirt.proxlaunch-lote.json) (una máquina de libvirt con dos discos y
> la MAC conservada). Si lo abres en un servidor ARM64, los valores x86 se adaptan en pantalla (ver
> [Servidores ARM64](#servidores-arm64-experimental)).

**No se guarda nunca:** datos de conexión (servidor, usuario, token, contraseña), la contraseña de cloud-init, el resumen,
los números ya reservados, el código del lote ni la casilla de sobreasignar espacio. Si algún texto que escribiste parece una credencial
(`usuario@realm!token=...`), ProxLaunch **no guarda** y te dice en qué campo (sin mostrar el valor).

### Guardar

1. Prepara el lote (también vale con **1** máquina).
2. **Lote > Guardar lote…**. Se abre **Guardar lote**:

![Ventana «Guardar lote»: «Se guarda la configuración del lote para volver a usarla. No se guardan las máquinas creadas ni ningún dato de conexión (servidor, usuario o credenciales).», el aviso «El lote tiene problemas; se comprobará otra vez al abrirlo.», «Nombre del lote» con «Servidores web de prueba», las opciones «Guardar como un archivo nuevo...» (marcada) y «Sobrescribir el archivo «lote-web.proxlaunch-lote.json»» y los botones «Elegir dónde guardar...» y «Cancelar».](img/55-guardar-lote.png)

| Campo | Para qué sirve | Valores | Defecto | Límites |
|---|---|---|---|---|
| **Nombre del lote** | El nombre que lleva dentro el archivo. | Texto (marcador «Por ejemplo: Servidores web de pruebas»). | Un nombre sugerido. | 1 a 60 caracteres; no puede parecer una credencial. |
| Aviso «El lote tiene problemas…» | Solo si el lote tiene errores: se guarda como borrador. | — | — | Excepción: un campo numérico con texto que no es un número impide guardar. |
| **Guardar como un archivo nuevo…** / **Sobrescribir el archivo «x»** | Solo aparecen si el lote viene de un archivo que abriste o guardaste. | Radios. | Archivo nuevo. | Sobrescribir pide confirmar. |
| **Elegir dónde guardar…** / **Cancelar** | Elige la carpeta (ProxLaunch sugiere la carpeta `lotes` de tus datos) / cierra. | | | |

Al terminar verás «Lote guardado en «archivo.json»».

### Abrir

1. Conéctate a un servidor. **Lote > Abrir lote…** y elige el archivo (si hay [cambios sin guardar](#cambios-sin-guardar),
   antes te pregunta).
2. ProxLaunch lee y comprueba **todo el archivo** antes de tocar nada. Si algo falla, el formulario **no cambia** y ves el
   motivo con la lista de campos. Si va bien: «Lote «X» cargado».
3. El formulario y el bloque **Lote** quedan rellenados. **No se crea nada**: revisa y pulsa **Ver resumen**.

El selector **Perfil de máquina** queda en «Personalizado». ProxLaunch **no vigila ni vuelve a leer** el archivo: si lo
cambias con otro programa, ábrelo de nuevo.

**Avisos del archivo.** Un panel que puedes cerrar con **Cerrar** te cuenta lo que no se usó: campos desconocidos, datos que
parecen una credencial («El archivo traía datos que parecen una credencial. No se usaron. Si eran reales, cámbialas.») o
que el lote se guardó con una versión de Proxmox más nueva.

**Lotes guardados con versiones anteriores.** ProxLaunch 0.7 abre los lotes de las versiones 1 a 3 del formato (los de 0.5 y
0.6). Los abre con las opciones nuevas en su valor por defecto (sin encender, sin notas propias, sin etiquetas extra, sin
pool, sin protección, MTU «Heredar» y sin límite, **sin cloud-init y sin esperar la IP**), de modo que se crean **igual que
antes**. En particular, **Añadir notas de origen** queda **desmarcada** al abrir un lote antiguo, aunque en un formulario
nuevo venga marcada.

**Un pool que ya no existe.** Si el lote nombra un pool que este servidor no tiene, el pool se muestra como «x (no existe)» y
la validación lo bloquea hasta que elijas otro o «Ninguno» (ver [Pool](#pool)).

### Si el lote «no encaja» en este servidor

Un lote guardado en otro servidor puede nombrar un almacenamiento, una red o un nodo que **este** servidor no tiene.
ProxLaunch **nunca los cambia por su cuenta**:

![Panel «Este lote no encaja en este servidor»: «Algunos valores guardados en el lote no existen aquí. Elige otros para poder continuar: ProxLaunch no cambia nada por su cuenta.», un renglón «✖ El almacenamiento «viejo» no existe en este servidor o no admite discos.» con el botón «Usar otro...» y otro «✖ El nodo «pve9» no existe o está sin conexión.» con los botones «Usar otro...» y «Pasar a Automático».](img/56-lote-no-encaja.png)

| Botón | Qué hace |
|---|---|
| **Usar otro…** | Abre **Usar otro valor** con lo que sí hay en el servidor («Almacenamiento que reemplaza a «datos»:»). Lo eliges y se cambia en todo el lote. |
| **Pasar a Automático** | Solo para nodos: deja que ProxLaunch elija el nodo. |

En un [lote por filas](#lote-por-filas) cada renglón añade a cuántas máquinas afecta («Afecta a 3 máquinas (n.º 2, 5, 7).»).
Mientras tanto, en las tablas el valor aparece como «viejo (no existe)» y no puedes seguir. Si el lote usa **Nodos
elegidos** y alguno no existe, desmarca ese nodo (en modo avanzado) o usa **Pasar a Automático**.

---

## Importar máquinas desde un CSV

Con **Lote > Importar desde CSV…** creas un lote con **una máquina por cada fila** de una hoja de cálculo. Cada fila
puede tener su propia configuración; el resultado es un [lote por filas](#lote-por-filas). **Nada se crea** al importar:
después hay un resumen que debes confirmar, como en cualquier lote.

> **Archivos de ejemplo** (carpeta [`ejemplos/`](ejemplos/LEEME.md)):
> [`mvs-minimo.csv`](ejemplos/mvs-minimo.csv) · [`mvs-mixtas.csv`](ejemplos/mvs-mixtas.csv) ·
> [`mvs-multidisco-cluster.csv`](ejemplos/mvs-multidisco-cluster.csv) · [`mvs-con-errores.csv`](ejemplos/mvs-con-errores.csv) ·
> [`mvs-escrito-a-mano.csv`](ejemplos/mvs-escrito-a-mano.csv) · [`mvs-opciones.csv`](ejemplos/mvs-opciones.csv) ·
> [`mvs-cloudinit.csv`](ejemplos/mvs-cloudinit.csv) · [`mvs-red-firewall.csv`](ejemplos/mvs-red-firewall.csv) ·
> [`mvs-hardware-cluster.csv`](ejemplos/mvs-hardware-cluster.csv)

### Paso a paso

1. (Opcional) **Lote > Descargar plantilla CSV…**: elige el separador (**; (Excel en español)** o **, (Excel en inglés)**) y
   dónde guardarla (`plantilla-proxlaunch.csv`).
2. Ábrela en Excel o LibreOffice Calc, cambia los datos y guarda como **CSV UTF-8**.
3. **Lote > Importar desde CSV…** y elige tu archivo (si hay [cambios sin guardar](#cambios-sin-guardar), antes te
   pregunta).
4. Revisa la **vista previa** y pulsa **Continuar**.
5. Aparece el [lote por filas](#lote-por-filas): pulsa **Ver resumen**.

### El CSV más sencillo: tres servidores

El archivo [`mvs-minimo.csv`](ejemplos/mvs-minimo.csv) solo tiene nombre, núcleos, memoria y disco:

```text
"nombre";"cpu";"memoria";"disco"
"srv-01";"2";"4";"40"
"srv-02";"2";"4";"40"
"srv-03";"4";"8";"80"
```

Se abre en una hoja de cálculo así:

| nombre | cpu | memoria | disco |
|---|---|---|---|
| srv-01 | 2 | 4 | 40 |
| srv-02 | 2 | 4 | 40 |
| srv-03 | 4 | 8 | 80 |

Todo lo que no escribes (red, almacenamiento, firmware…) sale del **Perfil base** del diálogo (por defecto, **Servidor
pequeño**) y el origen es disco vacío. Los CSV **no necesitan** las comillas ni la plantilla de la aplicación: el archivo
[`mvs-escrito-a-mano.csv`](ejemplos/mvs-escrito-a-mano.csv) es texto simple, sin comillas, con `;` y con la columna `red`:

```text
nombre;cpu;memoria;disco;red
lab-01;2;4;40;vmbr0
lab-02;2;4;40;vmbr0
lab-03;4;8;80;vmbr0
```

### Reglas generales del formato

- **Una fila = una máquina.** La primera fila no vacía es el **encabezado**. Las filas vacías no cuentan.
- **Separador de columnas:** `;`, `,`, **tabulador** y `|` (barra vertical). Se detecta solo; también vale una primera línea
  `sep=;`. Los CSV que escribe ProxLaunch usan `;` por defecto.
- **Codificación:** UTF-8 (con o sin marca BOM), UTF-16, Windows-1252 e ISO-8859-1. Se detecta sola.
- **Nombres de columna:** no distinguen mayúsculas ni acentos, y espacio, guion y guion bajo valen igual (`disco_2` =
  `disco2`; `Tipo CPU` = `tipo-cpu` = `tipo_cpu`). Las columnas desconocidas se **ignoran con un aviso**.
- **Celda vacía** = «usa el valor del perfil» (en `nodo` y `vmid`, «que elija ProxLaunch»).
- **Qué manda cuando hay varios valores** (de menor a mayor): los valores normales de ProxLaunch, luego el **perfil**
  (el de la columna `perfil`, o el **Perfil base** si la celda está vacía) y por último las **columnas del archivo**. Si una
  fila dice `memoria` = 8 y su perfil trae 4 GiB, se crea con 8 GiB.
- **Límites:** hasta **100 filas** (sin contar el encabezado ni las vacías), **70 columnas**, **256 caracteres por celda**
  (las columnas `notas` y `ci_claves` admiten hasta **8192**) y **1 MiB** por archivo. Si te pasas, ProxLaunch no recorta: te pide dividir el
  archivo.
- **Numeración de filas:** como en Excel; el encabezado es la fila 1, así que tu primera máquina es la **fila 2**.
- **Credenciales:** una columna cuyo nombre parece una credencial (`token`, `password`, `contraseña`, `secreto`, `ticket`,
  `csrf`, `apikey`, `credencial`) se ignora **sin leer sus celdas**. **Única excepción:** la columna `ci_contrasena` (y sus
  nombres `cipassword` y `ci_password`), la contraseña de [cloud-init](#columnas-de-cloud-init-y-esperar-la-ip), que sí se
  lee y se trata como secreto.
- **Error de todo el archivo:** una columna repetida («La columna «cpu» aparece dos veces.»), datos en una columna sin
  encabezado o la falta de `nombre`.

### Columnas del CSV

Solo **`nombre`** es obligatoria. Las demás son opcionales.

| Columna (alias) | Obligatoria | Valores admitidos | Unidades | Ejemplo | Notas |
|---|---|---|---|---|---|
| `nombre` (`name`, `hostname`) | **Sí** | Nombre DNS: letras sin acentos, números y guiones; sin `_` ni guion al inicio o final. | — | `web-01` | Un nombre que empieza por `ejemplo-` da un aviso («Parece una fila de ejemplo de la plantilla.»). |
| `perfil` (`profile`) | No | Nombre visible del perfil (sin importar mayúsculas ni acentos) o su id. | — | `fabrica.servidor-mediano` | Los ids están en [Perfiles de fábrica](#perfiles-de-fábrica). Si no existe o es ambiguo: error. Vacío = perfil base. |
| `vmid` (`id`) | No | Entero de 100 a 999 999 999. | — | `210` | Vacío = automático. No se puede repetir en el archivo. |
| `nodo` (`node`) | No | Nombre de un nodo en línea. | — | `pve1` | Solo en clúster. Vacío = reparto automático. |
| `cpu` (`cores`, `nucleos`) | No | Entero de 1 a 128. | Núcleos **por socket** | `4` | En un clon es un ajuste de núcleos. |
| `sockets` (`zocalos`) | No | Entero de 1 a 4. | — | `1` | Uso avanzado. |
| `memoria` (`ram`, `memoria_gib`, `memoria_mib`) | No | Número con unidad opcional. | **GiB** si no pones unidad (o **MiB** si la columna se llama `memoria_mib`); admite `M`, `MiB`, `MB`, `G`, `GiB`, `GB`, `T`, `TiB`, `TB`. | `16 GiB`, `4096 MiB`, `4` | Debe dar un número entero de MiB. En un clon es un ajuste sobre la plantilla. |
| `disco` (`disco1`, `disco_gib`, `tamano_disco`) | No | GiB enteros desde 1; `0`, `ninguno`, `ninguna`, `sin disco` o `sin_disco` = sin disco. | **GiB** si no pones unidad (admite `MiB`, `GiB`, `TiB`). | `40`, `200 GiB` | Con origen `importar` significa «ampliar el disco a»; con `clonar`, el tamaño del disco principal. |
| `almacenamiento` (`storage`, `almacenamiento1`) | No | Id de un almacenamiento con contenido de discos. | — | `local-lvm` | Vacío = el del perfil o el de más espacio libre. |
| `disco2` … `disco8`, `almacenamiento2` … `almacenamiento8` | No | Igual que `disco` y `almacenamiento`. | GiB | `500`, `datos` | Hasta **8 discos**. Un almacenamiento sin tamaño en un disco que no existe es un error. |
| `red` (`bridge`, `red1`) | No | Nombre de un bridge. | — | `vmbr0` | |
| `vlan` (`vlan1`) | No | Entero de 1 a 4094. | — | `20` | |
| `modelo_red` (`tarjeta_red`) | No | `virtio` o `e1000`. | — | `virtio` | Uso avanzado. |
| `firmware` (`bios`) | No | `seabios` (o `bios`); `ovmf` (o `uefi`). | — | `uefi` | |
| `tipo_cpu` (`cpu_tipo`) | No | Letras, números, `.`, `_` y `-`. | — | `x86-64-v3` | Uso avanzado. |
| `origen` (`source`) | No | `vacio` (o `disco vacio`), `iso`, `importar` (`imagen`, `importar disco`), `clonar` (`plantilla`, `clonar plantilla`). | — | `iso` | Vacío = el origen del perfil. Escribe `vacio` explícitamente si el perfil sugiere un ISO. |
| `fuente` (`origen_archivo`, `iso`, `plantilla`, `imagen`) | **Sí, con `iso`, `importar` o `clonar`** | **Nombre** del ISO (`.iso`, `.img`), de la imagen (`.qcow2`, `.raw`, `.vmdk`) o de la plantilla; también un volid `almacenamiento:iso/archivo.iso`. | — | `ubuntu-24.04-server.iso` | **Nunca una dirección web ni una ruta de tu equipo.** Para descargar un archivo al servidor usa «Descargar en el servidor» dentro de la aplicación. |
| `so` (`sistema`) | No | `linux`, `windows 10`, `windows 11`, `windows server 2016/2019`, `windows server 2022/2025`, `otro`. | — | `windows 11` | Solo con `iso` o `importar`. Aplica el asistente (UEFI, TPM, agente de QEMU, drivers). Con `iso` es necesaria si el perfil no define el sistema. |
| `virtio` (`drivers`) | No | `si` o `no` (también `yes`, `true`, `1`, `false`, `0`). | — | `si` | Solo Windows con `iso`. Vacío = detectar el ISO de virtio-win. |
| `modo_clon` (`clon`) | No | `auto`, `enlazado` o `completo`. | — | `enlazado` | Solo con `clonar`. Vacío = `auto`. |
| `encender` (`start`) | No | `si` o `no` (también `yes`, `true`, `1`, `false`, `0`). | — | `si` | Enciende la máquina al terminar. Vacío = lo que marque el formulario. Ver [abajo](#columnas-de-opciones-de-la-máquina). |
| `arranque_auto` (`onboot`) | No | `si` o `no`. | — | `si` | La máquina arranca con el servidor. Vacío = el formulario. |
| `notas` (`notes`) | No | Texto libre, hasta 8192 caracteres. | — | `Servidor web de la oficina` | Notas de la máquina. Una celda entre comillas puede llevar saltos de línea. Vacío = el formulario. |
| `etiquetas` (`tags`) | No | Etiquetas separadas por `,` o `;`. | — | `web,produccion` | Se suman a `proxlaunch` y `lote-…`. Vacío = las del formulario. |
| `pool` | No | Nombre de un pool existente (admite `padre/hijo`); `ninguno`, `ninguna`, `sin pool` o `none` = sin pool. | — | `produccion` | Vacío = el pool del formulario. |
| `proteger` (`protection`) | No | `si` o `no`. | — | `si` | Protege contra borrado. Vacío = el formulario. |
| `mtu` | No | `heredar` (`inherit`), `igual` (`same`, `bridge`) o un entero de 576 a 65520. | — | `1500` | Solo VirtIO; **primera tarjeta**. Uso avanzado. |
| `limite_red` (`rate`) | No | Número mayor que 0 (admite decimales). | **MB/s** (sin unidad escrita) | `100`, `12.5` | **Primera tarjeta**. Uso avanzado. |
| `ci_usuario` (`ciuser`, `ci_user`) | No | Nombre de usuario (sin espacios ni `:`). | — | `deploy` | Cloud-init, solo con `clonar`. Ver [abajo](#columnas-de-cloud-init-y-esperar-la-ip). |
| `ci_claves` (`sshkeys`, `ssh_keys`, `claves_ssh`) | No | Claves SSH **públicas**, separadas por salto de línea o `;`. | — | `ssh-ed25519 AAAAC3Nza… ana@portatil` | Hasta **8192** caracteres. Una clave privada es un error. |
| `ci_contrasena` (`cipassword`, `ci_password`) | No | Contraseña de 8 a 128 caracteres. | — | (no la escribas en archivos que compartas) | **Secreta**: se enmascara y nunca se guarda. No está en la plantilla CSV. |
| `ci_ip` (`ipconfig0`) | No | `dhcp`, `heredar` (sin configurar) o una IPv4 con máscara. | — | `192.168.1.50/24` | Primera tarjeta (`net0`). |
| `ci_puerta` (`puerta_enlace`) | No | Una IPv4 de la misma red que `ci_ip`. | — | `192.168.1.1` | Solo con IP fija. |
| `ci_dns` (`nameserver`) | No | Direcciones IP separadas por espacio, `,` o `;`. | — | `1.1.1.1;8.8.8.8` | Uso avanzado. |
| `ci_dominio` (`searchdomain`, `dominio_busqueda`) | No | Un nombre de dominio. | — | `lab.local` | Uso avanzado. |
| `ci_actualizar` (`ciupgrade`) | No | `si` o `no`. | — | `no` | Actualizar paquetes en el primer arranque. Uso avanzado. |
| `ci_snippet_usuario` (`cicustom_user`, `snippet_user`) | No | Identificador `almacén:snippets/archivo`, o `ninguno`. | — | `local:snippets/usuarios.yaml` | Script «Datos de usuario». Uso avanzado. |
| `ci_snippet_vendor` (`cicustom_vendor`, `snippet_vendor`) | No | Igual. | — | `local:snippets/agente.yaml` | Script «Datos del proveedor». Uso avanzado. |
| `ci_snippet_red` (`cicustom_network`, `snippet_network`) | No | Igual. | — | `local:snippets/red.yaml` | Script «Red». Uso avanzado. |
| `ci_snippet_meta` (`cicustom_meta`, `snippet_meta`) | No | Igual. | — | `local:snippets/meta.yaml` | Script «Metadatos». Uso avanzado. |
| `esperar_ip` (`wait_ip`, `wait_for_ip`) | No | `si` o `no`. | — | `si` | [Esperar la IP](#esperar-la-ip). Pide que la máquina se encienda. |
| `reescribir_red` (`rewrite_net`, `red_clon`) | No | `si` o `no`. | — | `si` | Solo con `clonar`. Ver [abajo](#columnas-de-red-del-clon-y-firewall). Uso avanzado. |
| `cortafuegos` (`firewall`) | No | `si` o `no`. | — | `si` | Activa el [firewall](#firewall-de-la-máquina) de la fila. Vacío = el formulario. |
| `grupo_seguridad` (`security_group`, `firewall_group`) | No | Nombre de un grupo de seguridad: 2 a 18 caracteres, empieza por letra; letras, números, `-` y `_`. | — | `web` | Si el grupo no existe en el servidor, da error al comprobar. Vacío = el del formulario. |
| `politica_entrada` (`policy_in`) | No | `bloquear` (o `drop`) o `permitir` (o `accept`). | — | `bloquear` | Vacío = la del formulario (por defecto, Bloquear). Uso avanzado. |
| `politica_salida` (`policy_out`) | No | `bloquear` (o `drop`) o `permitir` (o `accept`). | — | `permitir` | Vacío = la del formulario (por defecto, Permitir). Uso avanzado. |
| `mapeo_pci` (`pci_mapping`) | No | Identificadores de mapeos PCI separados por `;` (hasta 16). Letras, números, `.`, `_` y `-` (hasta 64 caracteres). | — | `gpu-ejemplo` o `gpu-ejemplo;gpu-secundaria` | Vacío = lo del formulario. Uso avanzado. Ver [Columnas de hardware del clúster](#columnas-de-hardware-del-clúster). |
| `mapeo_usb` (`usb_mapping`) | No | Identificadores de mapeos USB separados por `;` (hasta 5). Mismas reglas. | — | `llave-ejemplo` | Vacío = lo del formulario. Uso avanzado. |

**Equivalencias que enseñan los ejemplos:**

- `origen=importar`: el `disco` de la fila es el tamaño al que se amplía el disco importado.
- `origen=clonar`: `cpu` y `memoria` son ajustes sobre la plantilla; si los dejas vacíos, la copia queda igual que la
  plantilla.
- `origen=iso` con `so=windows 11` y `virtio=si`: instala Windows 11 con el ISO de drivers virtio-win detectado.

#### Columnas de opciones de la máquina

Las ocho columnas nuevas (`encender`, `arranque_auto`, `notas`, `etiquetas`, `pool`, `proteger`, `mtu` y `limite_red`)
sirven para fijar, **fila por fila**, las [opciones de la máquina](#opciones-de-la-máquina). Cómo se comportan:

- **Celda vacía = lo del formulario.** Si dejas la celda vacía (o no pones la columna), la fila usa lo que tengas marcado en
  el formulario al importar. Una celda vacía **no** significa «no»: para anular algo del formulario escribe `no` (o
  `ninguno` en `pool`, o `heredar` en `mtu`).
- **Sí y no.** En `encender`, `arranque_auto` y `proteger` valen `si`, `yes`, `true` y `1` (sí) y `no`, `false` y `0` (no),
  con o sin acento y sin distinguir mayúsculas. Otro valor (`quizá`) da error en esa celda, con el nombre de la columna y el
  valor.
- **Etiquetas.** Separadas por `,` o `;` (pon la celda entre comillas si el separador del archivo es la coma). Con la celda
  vacía, la fila lleva las etiquetas del formulario; si la fila escribe etiquetas, **sustituyen** a las del formulario (las
  de ProxLaunch, `proxlaunch` y `lote-…`, se mantienen siempre).
- **Notas.** Hasta 8192 caracteres por celda. No hay columna para las casillas **Añadir notas de origen** ni **Incluir mi
  usuario en las notas**: se usa lo que marque el formulario para todo el lote. Si la celda parece contener un API Token o
  caracteres no admitidos, la fila da error y el valor no se muestra.
- **Pool.** Un nombre de pool, `ninguno` para no usar pool aunque el formulario tenga uno, o vacío (el del formulario).
- **MTU y límite de red.** Solo afectan a la **primera tarjeta** de la máquina. `mtu` acepta `heredar`, `igual` (igual al
  bridge) o un número de 576 a 65520, y solo vale con tarjeta VirtIO (con `modelo_red` = `e1000` da error). `limite_red` va en
  MB/s, sin escribir la unidad. En un clon, estas dos columnas no se aplican (la red es de la plantilla).
- **Un perfil con «Arrancar con el servidor».** Si la fila elige un perfil (columna `perfil`) que lo tiene marcado y
  `arranque_auto` está vacía, la fila arranca con el servidor.
- **Qué se valida cuándo.** La vista previa comprueba el formato (sí/no, etiquetas, rangos de MTU y límite, pool bien
  escrito). Lo que depende del servidor (si el pool existe, si tus privilegios alcanzan, si las etiquetas están permitidas)
  se comprueba al pulsar **Ver resumen**: por ejemplo, una fila con `encender` = `si` sin el privilegio `VM.PowerMgmt` se
  bloquea y el mensaje nombra el privilegio que falta.
- **Plantilla y archivos antiguos.** La plantilla CSV de la aplicación ya incluye estas columnas. Un CSV de 0.5.1 (sin
  ellas) se lee igual que antes.

Ejemplo: [`mvs-opciones.csv`](ejemplos/mvs-opciones.csv), con cuatro máquinas. Como texto:

```text
"nombre";"perfil";"cpu";"memoria";"disco";"almacenamiento";"red";"encender";"arranque_auto";"notas";"etiquetas";"pool";"proteger";"mtu";"limite_red"
"web-01";"fabrica.servidor-mediano";"";"";"";"local-lvm";"vmbr0";"si";"si";"Servidor web de la oficina";"web,produccion";"produccion";"si";"1500";"100"
"web-02";"fabrica.servidor-mediano";"";"";"";"local-lvm";"vmbr0";"";"";"";"";"";"";"";""
"bd-01";"fabrica.base-de-datos";"";"";"";"local-lvm";"vmbr0";"no";"si";"Base de datos principal";"bd;produccion";"ninguno";"si";"igual";""
"lab-01";"fabrica.minimo";"";"";"";"local-lvm";"vmbr0";"no";"no";"";"laboratorio";"";"no";"heredar";"12.5"
```

En una hoja de cálculo (a la derecha del bridge `vmbr0` empiezan las columnas de opciones):

| nombre | perfil | almacenamiento | red | encender | arranque_auto | notas | etiquetas | pool | proteger | mtu | limite_red |
|---|---|---|---|---|---|---|---|---|---|---|---|
| web-01 | fabrica.servidor-mediano | local-lvm | vmbr0 | si | si | Servidor web de la oficina | web,produccion | produccion | si | 1500 | 100 |
| web-02 | fabrica.servidor-mediano | local-lvm | vmbr0 | | | | | | | | |
| bd-01 | fabrica.base-de-datos | local-lvm | vmbr0 | no | si | Base de datos principal | bd;produccion | ninguno | si | igual | |
| lab-01 | fabrica.minimo | local-lvm | vmbr0 | no | no | | laboratorio | | no | heredar | 12.5 |

(La hoja omite las columnas vacías `cpu`, `memoria` y `disco` para caber.) Lo que enseña cada fila: `web-01` lo fija todo;
`web-02` no fija nada y hereda lo del formulario; `bd-01` separa las etiquetas con `;`, no usa pool aunque el formulario
tenga uno y pone el MTU «igual al bridge»; `lab-01` escribe `no` en lugar de dejar la celda vacía, anula el MTU del perfil
con `heredar` y limita la tarjeta a 12.5 MB/s.

#### Columnas de cloud-init y esperar la IP

Las trece columnas nuevas de la versión 0.7 (`ci_usuario`, `ci_claves`, `ci_contrasena`, `ci_ip`, `ci_puerta`, `ci_dns`,
`ci_dominio`, `ci_actualizar`, `ci_snippet_usuario`, `ci_snippet_vendor`, `ci_snippet_red`, `ci_snippet_meta` y
`esperar_ip`) fijan, **fila por fila**, la [configuración inicial con cloud-init](#configuración-inicial-con-cloud-init) y
[Esperar la IP](#esperar-la-ip). Cómo se comportan:

- **Celda vacía = lo del formulario**, igual que en las columnas de opciones. Para anular algo del formulario escribe `no`
  (o `ninguno` en un script, o `heredar` en `ci_ip`).
- **Solo al clonar.** Una fila con cloud-init y un origen que no sea `clonar` da error («La configuración inicial
  (cloud-init) solo se puede usar al clonar una plantilla.»).
- **La red es de la primera tarjeta** (`net0`). `ci_ip` acepta `dhcp`, `heredar` (sin configurar) o una IP con máscara
  (`192.168.1.50/24`); `ci_puerta` solo vale con IP fija. **No hay IP en serie en el CSV**: cada fila escribe su IP, y dos
  filas con la misma IP dan error («La IP 192.168.1.50 se repite: la usan «a» y «b».»).
- **Claves.** `ci_claves` admite varias claves públicas separadas por salto de línea (en una celda entre comillas) o por `;`.
  Una clave privada da error en esa celda («Eso parece una clave privada. Nunca la pegues aquí…»); el contenido de la celda
  nunca se repite en los mensajes.
- **`ci_contrasena` es especial, porque es una contraseña:**
  - Se **reconoce a propósito** aunque su nombre parezca una credencial (las demás columnas así se ignoran). Solo valen
    esos tres nombres (`ci_contrasena`, `cipassword`, `ci_password`); los alias traducidos no se aplican a ella.
  - **Se enmascara siempre** en pantalla (••••••), también en la columna «Valor del archivo» del detalle y en los errores.
  - **Nunca se guarda**: no entra en un lote guardado, ni en el informe, ni en el CSV de **Descargar filas con error…**
    (esa columna no se copia). **No está en la plantilla CSV descargable.**
  - Tiene las mismas reglas que en el formulario (8 a 128 caracteres).
  - Al importar un CSV que la usa, ves el aviso «Este CSV contiene contraseñas en texto claro. Bórralo cuando termines;
    ProxLaunch no las guarda.» Un archivo así **tiene contraseñas en claro**: guárdalo con cuidado y bórralo al terminar.
  - Si descartas el lote (o desconectas), se **olvida**: habrá que importar el CSV otra vez.
- **`esperar_ip`** con `si` exige que esa fila se encienda (columna `encender` o casilla del formulario); si no, error («La IP
  solo se puede conocer con la máquina encendida: marca «Encender al terminar».»). El plazo es el del formulario.
- **Qué se valida cuándo.** La vista previa comprueba el formato; lo que depende del servidor (si la plantilla tiene unidad
  cloud-init, si existen los scripts, tus privilegios) se comprueba al pulsar **Ver resumen**.
- **La plantilla CSV** que descarga ProxLaunch incluye las doce columnas **menos** `ci_contrasena`. Su fila `ejemplo-05`, que
  clona una plantilla, lleva `ci_usuario` = `ubuntu` y `ci_ip` = `dhcp`. Un CSV de la versión 0.6 (sin estas columnas) se lee
  igual que antes.

![Vista previa de «Importar desde CSV» con mvs-cloudinit.csv: el aviso «Este CSV contiene contraseñas en texto claro. Bórralo cuando termines; ProxLaunch no las guarda.», una tabla de filas correctas y, al seleccionar una, el detalle con la columna «ci_contrasena» enmascarada como «••••••».](img/75-importar-csv-cloudinit.png)

*La vista previa de un CSV con cloud-init: la contraseña se ve siempre enmascarada y ProxLaunch avisa de que el archivo la
lleva en claro.*

Ejemplo: [`mvs-cloudinit.csv`](ejemplos/mvs-cloudinit.csv) (sustituye las plantillas, redes, claves y contraseñas por las
tuyas). Un fragmento, con la clave abreviada con «…» (en el archivo va completa) y una contraseña inventada:

```text
"nombre";"origen";"fuente";"encender";"ci_usuario";"ci_claves";"ci_contrasena";"ci_ip";"ci_puerta";"ci_dns";"ci_dominio";"esperar_ip"
"web-01";"clonar";"plantilla-ubuntu";"si";"deploy";"ssh-ed25519 AAAAC3Nza… ana@portatil";"";"192.168.1.50/24";"192.168.1.1";"1.1.1.1;8.8.8.8";"lab.local";"si"
"web-02";"clonar";"plantilla-ubuntu";"si";"deploy";"ssh-ed25519 AAAAC3Nza… ana@portatil";"";"192.168.1.51/24";"192.168.1.1";"1.1.1.1;8.8.8.8";"lab.local";"si"
"lab-01";"clonar";"plantilla-ubuntu";"si";"ubuntu";"";"clave-de-pruebas-1";"dhcp";"";"";"";"si"
```

Qué enseña cada fila: `web-01` y `web-02` usan clave SSH e **IP fija distinta** (en un CSV la «serie» la escribes tú);
`lab-01` usa DHCP y una contraseña solo para pruebas.

#### Columnas de red del clon y firewall

Las cinco columnas nuevas de la versión 0.8 (`reescribir_red`, `cortafuegos`, `grupo_seguridad`, `politica_entrada` y
`politica_salida`) fijan, **fila por fila**, la [red del clon](#red-del-clon) y el [firewall](#firewall-de-la-máquina). Cómo
se comportan:

- **Celda vacía = lo del formulario**, igual que en las demás columnas de opciones. Para anular algo del formulario escribe
  `no` (en `reescribir_red` y `cortafuegos`).
- **`reescribir_red`** (solo al clonar):
  - **`si`**: las columnas `red`, `vlan`, `modelo_red`, `mtu` y `limite_red` de la fila se aplican a la **primera tarjeta
    (`net0`) de la copia**, conservando su **MAC**. Lo que dejes vacío **se conserva** como está en la plantilla (`mtu` =
    `heredar` quita el MTU). Ejemplo: `reescribir_red` = `si` y `red` = `prod` con `vlan` = `20`.
  - **`no`**: la red queda **como la plantilla**, aunque el formulario tenga otra cosa.
  - **vacía**: lo que tenga **Red de las copias** en el formulario.
  - **Sin `reescribir_red`, las columnas `red`, `vlan`… no tocan la tarjeta de un clon** (como en 0.7: la red es la de la
    plantilla).
  - `si` en una fila que **no** clona da error: «reescribir_red» solo vale en filas que clonan una plantilla.»
  - Desde el CSV solo se cambia `net0` y la MAC siempre se conserva; para añadir o quitar tarjetas o pedir una MAC nueva usa el
    formulario.
- **`cortafuegos`**: `si` activa el firewall en esa fila; `no` lo apaga aunque el formulario lo tenga activado (y en esa fila
  **no** se heredan el grupo ni las políticas del formulario).
- **`grupo_seguridad`**: el nombre del grupo. Que **existe** en el servidor se comprueba al pulsar **Ver resumen** («El grupo
  de seguridad «x» no existe en este servidor…»). Un nombre mal escrito se marca ya en la vista previa.
- **`politica_entrada` / `politica_salida`**: `bloquear` o `permitir` (o `drop` / `accept`). Otro valor da error con los
  valores admitidos.
- **Coherencia.** Un grupo o una política distinta de la de fábrica en una fila **sin** firewall activo da error: «Has indicado
  un grupo o una política de firewall pero el firewall no está activado en esta fila. Pon «cortafuegos = sí» o quita esos
  valores.»
- **Una fila sin grupo, con firewall activo y la entrada en Bloquear** deja la máquina aislada (da el error «…ninguna
  conexión por la red…»); el CSV no tiene casilla para aceptarlo, así que **da siempre un grupo o pon `politica_entrada` en
  `permitir`**. (Si el formulario ya tiene el firewall activado y la confirmación marcada, la fila la hereda.)
- **El DHCP** no tiene columna: es automático (se permite si la tarjeta usa DHCP por cloud-init).
- **La plantilla CSV** que descarga ProxLaunch incluye las cinco columnas, con `grupo_seguridad` vacío (depende del servidor).
  La fila `ejemplo-02` lleva `cortafuegos` = `no`; la que clona (`ejemplo-05`) lleva `reescribir_red` = `no`, `cortafuegos` =
  `si` y las dos políticas en `permitir`. Un CSV de 0.7 (sin estas columnas) se lee igual que antes.
- **Con una versión anterior:** ProxLaunch 0.7.0 **ignora** estas columnas con un aviso («columnas desconocidas»), así que un
  CSV con `cortafuegos` abierto en 0.7.0 **crearía las máquinas sin firewall**. Usa 0.8.

Ejemplo: [`mvs-red-firewall.csv`](ejemplos/mvs-red-firewall.csv), con cuatro máquinas. Como texto:

```text
"nombre";"origen";"fuente";"reescribir_red";"red";"vlan";"cortafuegos";"grupo_seguridad";"politica_entrada";"politica_salida"
"web-01";"clonar";"plantilla-debian12";"si";"vmbr1";"20";"si";"web";"bloquear";"permitir"
"web-02";"clonar";"plantilla-debian12";"no";"";"";"si";"ssh";"bloquear";"permitir"
"bd-01";"clonar";"plantilla-ubuntu";"si";"prod";"";"si";"bd";"bloquear";"bloquear"
"lab-01";"vacio";"";"";"vmbr0";"";"no";"";"";""
```

Qué enseña cada fila: `web-01` cambia `net0` a `vmbr1` con VLAN 20 y activa el firewall con el grupo `web`; `web-02` deja la red
**como la plantilla** (`no`) pero activa el firewall con el grupo `ssh`; `bd-01` mueve `net0` a la VNet `prod` y bloquea
también la salida; `lab-01` no clona (disco vacío), usa `vmbr0` de forma normal y deja el firewall apagado.

#### Columnas de hardware del clúster

Las dos columnas nuevas de la versión 0.9, `mapeo_pci` y `mapeo_usb`, dan a cada fila las tarjetas PCI y los dispositivos USB
del clúster (ver [Hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas)). Cómo se comportan:

- Cada celda lleva los **identificadores de los mapeos** separados por **`;`**: `gpu-ejemplo;gpu-secundaria`. Son los nombres
  que el administrador puso en **Datacenter → Mapeo de recursos**; no son las direcciones del hardware.
- **Celda vacía = lo del formulario.** Si el formulario ya tiene tarjetas o USB, la fila las hereda; si no, no lleva ninguna.
  Una celda con identificadores **sustituye** a lo del formulario para esa fila, y cada identificador toma las opciones
  (**Es una tarjeta PCIe**, **Es la gráfica principal**, **USB 3**…) que ya tenga en el formulario; uno nuevo usa las de por
  defecto. Las opciones de cada mapeo se fijan en el formulario, no en el CSV.
- **La CPU personalizada** va en la columna que ya existe, `tipo_cpu`: `custom-ejemplo`.
- Un identificador mal escrito o más de 16 PCI o 5 USB dan error en esa fila (y solo en esa), con el motivo: «Fila 3, columna
  «mapeo_pci»: el identificador del mapeo no es válido (usa letras, números, «.», «_» y «-», hasta 64 caracteres).» o «Una máquina
  admite como máximo 5 dispositivos USB (hay 6).» Si el mapeo no existe en el servidor, ProxLaunch lo marca con el
  error «El mapeo «…» ya no existe en este servidor. Elige otro.»
- En una fila de un nodo **ARM64**, un mapeo PCI con **Es una tarjeta PCIe** en el formulario da error («las tarjetas PCIe no
  existen en servidores ARM64»).
- **La plantilla CSV** que descarga ProxLaunch incluye las dos columnas. La fila `ejemplo-02` lleva `ejemplo-gpu` y
  `ejemplo-llave` como muestra: son ficticios, sustitúyelos por los de tu servidor (o bórralos). Un CSV de 0.8 (sin estas
  columnas) se lee igual que antes.
- **Con una versión anterior:** ProxLaunch 0.8.0 **ignora** estas columnas con un aviso («columnas desconocidas»): un CSV con
  `mapeo_pci` abierto en 0.8.0 **crearía las máquinas sin la tarjeta**. Usa 0.9.

Ejemplo: [`mvs-hardware-cluster.csv`](ejemplos/mvs-hardware-cluster.csv), con cuatro máquinas. Como texto:

```text
"nombre";"nodo";"origen";"tipo_cpu";"mapeo_pci";"mapeo_usb"
"grafico-01";"pve1";"vacio";"custom-ejemplo";"gpu-ejemplo";"llave-ejemplo"
"grafico-02";"pve2";"vacio";"";"gpu-ejemplo";""
"licencias-01";"pve1";"vacio";"";"";"llave-ejemplo"
"doble-gpu-01";"pve1";"vacio";"";"gpu-ejemplo;gpu-secundaria";""
```

Qué enseña cada fila: `grafico-01` usa una CPU personalizada, una gráfica y una llave USB en `pve1`; `grafico-02` usa la misma
gráfica en `pve2`; `licencias-01` solo lleva la llave USB; `doble-gpu-01` lleva **dos** tarjetas PCI. Los mapeos
`gpu-ejemplo`, `gpu-secundaria` y `llave-ejemplo` y la CPU `custom-ejemplo` son inventados: sustitúyelos por los de tu clúster.

#### Unidades y números

| Dato | Qué puedes escribir | Notas |
|---|---|---|
| `memoria` | `8` (se entiende **GiB**), `4 GiB`, `512 MiB`, `1 TiB`; también `M`, `G`, `T`, `MB`, `GB`, `TB` | `MB`, `GB` y `TB` se toman como `MiB`, `GiB` y `TiB` (1 GB = 1024 MiB) y ProxLaunch lo avisa. Debe dar una cantidad entera de MiB (`0,5` = 512 MiB vale; `0,3` no). |
| `disco`, `disco2`… | `100` (se entiende **GiB**), `500 GiB`, `1 TiB`, `2048 MiB` | Debe dar un número entero de GiB, de 1 en adelante. |
| `cpu`, `sockets`, `vmid`, `vlan` | `2` o `2.0` | `2.5` no vale. |
| decimales | `0,5` o `0.5` | Con coma se avisa («se usó la coma como separador decimal»). |
| miles | **no los uses** | `1.000` o `1,000` es ambiguo: «¿Quisiste decir mil o uno? Escribe 1000 o 1.» |

Una unidad escrita en la celda manda sobre el nombre de la columna. No se admiten signos, exponentes, hexadecimales ni
`NaN`. Si una memoria pasa de 1024 GiB (o de la memoria libre del nodo que más tiene), ProxLaunch avisa «Pides 4096 GiB de
memoria. ¿Querías MiB?» pero no lo bloquea.

### Ejemplo con orígenes mezclados

[`mvs-mixtas.csv`](ejemplos/mvs-mixtas.csv) crea 7 máquinas con distinto origen: disco vacío, ISO de Linux, ISO de Windows 11,
disco importado y dos clones.

```text
"nombre";"perfil";"cpu";"memoria";"disco";"almacenamiento";"red";"vlan";"nodo";"vmid";"origen";"fuente";"so";"virtio";"modo_clon"
"web-01";"fabrica.servidor-mediano";"";"";"";"local-lvm";"vmbr0";"";"";"";"vacio";"";"";"";""
"db-01";"fabrica.base-de-datos";"";"16 GiB";"200 GiB";"local-lvm";"vmbr1";"20";"pve1";"210";"vacio";"";"";"";""
"ubuntu-01";"";"2";"4 GiB";"40 GiB";"";"vmbr0";"";"";"";"iso";"ubuntu-24.04-server.iso";"linux";"";""
"win11-01";"fabrica.windows-11";"4";"8 GiB";"80 GiB";"";"vmbr0";"";"";"";"iso";"windows-11-es.iso";"windows 11";"si";""
"debian-img-01";"";"2";"2 GiB";"60 GiB";"";"vmbr0";"";"";"";"importar";"debian-12-generic.qcow2";"linux";"";""
"clon-01";"";"2";"4 GiB";"";"";"";"";"";"";"clonar";"plantilla-debian12";"";"";"enlazado"
"clon-02";"";"";"";"";"";"";"";"";"";"clonar";"plantilla-ubuntu";"";"";"auto"
```

En una hoja de cálculo:

| nombre | perfil | cpu | memoria | disco | almacenamiento | red | vlan | nodo | vmid | origen | fuente | so | virtio | modo_clon |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| web-01 | fabrica.servidor-mediano | | | | local-lvm | vmbr0 | | | | vacio | | | | |
| db-01 | fabrica.base-de-datos | | 16 GiB | 200 GiB | local-lvm | vmbr1 | 20 | pve1 | 210 | vacio | | | | |
| ubuntu-01 | | 2 | 4 GiB | 40 GiB | | vmbr0 | | | | iso | ubuntu-24.04-server.iso | linux | | |
| win11-01 | fabrica.windows-11 | 4 | 8 GiB | 80 GiB | | vmbr0 | | | | iso | windows-11-es.iso | windows 11 | si | |
| debian-img-01 | | 2 | 2 GiB | 60 GiB | | vmbr0 | | | | importar | debian-12-generic.qcow2 | linux | | |
| clon-01 | | 2 | 4 GiB | | | | | | | clonar | plantilla-debian12 | | | enlazado |
| clon-02 | | | | | | | | | | clonar | plantilla-ubuntu | | | auto |

Lo que enseña cada fila: `web-01` toma el hardware del perfil y solo fija almacenamiento y red; `db-01` fija además
VLAN, nodo y VMID; `ubuntu-01` instala desde un ISO; `win11-01` instala Windows 11 con drivers virtio-win;
`debian-img-01` importa un disco y lo **amplía a 60 GiB** (`disco`); `clon-01` clona con 2 núcleos y 4 GiB y `clon-02`
clona sin ajustes (queda igual que la plantilla). Sustituye `local-lvm`, `vmbr0`, `pve1`, los nombres de ISO, imagen y
plantilla por los de tu servidor.

### Ejemplo con dos discos en un clúster

[`mvs-multidisco-cluster.csv`](ejemplos/mvs-multidisco-cluster.csv): dos bases de datos con un segundo disco de 500 GiB en
`datos`, VLAN 30 y un nodo por fila, más un servidor de aplicación.

```text
"nombre";"perfil";"cpu";"memoria";"disco";"almacenamiento";"disco2";"almacenamiento2";"red";"vlan";"nodo"
"bd-01";"fabrica.base-de-datos";"8";"32 GiB";"100 GiB";"local-lvm";"500 GiB";"datos";"vmbr1";"30";"pve1"
"bd-02";"fabrica.base-de-datos";"8";"32 GiB";"100 GiB";"local-lvm";"500 GiB";"datos";"vmbr1";"30";"pve2"
"app-01";"fabrica.servidor-mediano";"";"";"";"";"";"";"vmbr0";"";"pve1"
```

### La vista previa

Al elegir el archivo se abre **Importar desde CSV**. Con [`mvs-mixtas.csv`](ejemplos/mvs-mixtas.csv) se ve así:

![Ventana «Importar desde CSV» con el archivo mvs-mixtas.csv: los textos «Cada fila del archivo es una máquina. Aquí solo se revisa: no se crea nada hasta que confirmes el resumen del lote.», los botones «Elegir otro archivo...» y «Descargar plantilla...», el «Perfil base» «Servidor pequeño», la línea «Codificación UTF-8 (BOM) · separador «;» · 7 filas: 6 correctas, 1 con aviso, 0 con error», una tabla de siete filas (Incluir, Fila, Nombre, Perfil, VMID, Nodo, Núcleos, Memoria, Disco, Almacenamiento, Red y Estado) casi todas «✔ Correcta» y la de win11-01 «⚠ Con aviso», el panel de detalle de la fila 2 y los botones «Descargar filas con error...» (desactivado), «Cancelar» y «Continuar».](img/57-csv-vista-previa-ok.png)

| Elemento | Modo | Qué hace |
|---|---|---|
| Nombre del archivo | Básico | Solo el nombre, nunca la ruta. |
| **Elegir otro archivo…** / **Descargar plantilla…** | Básico | Cambia de archivo / guarda la plantilla. |
| **Perfil base** (+ «?») | Básico | Aporta lo que el CSV no dice. Por defecto el perfil que tengas aplicado, o «Servidor pequeño». Si lo cambias, todo se revisa de nuevo. |
| **Codificación** | Avanzado | **Detectar**, **UTF-8 (BOM)**, **UTF-8**, **UTF-16**, **Windows-1252**, **ISO-8859-1**. Relee el archivo. |
| **Separador** | Avanzado, o cuando hay duda | **Detectar**, `;`, `,`, **Tabulador** y `\|`. Relee el archivo. |
| Línea de resumen | Básico | «Codificación UTF-8 (BOM) · separador «;» · 7 filas: 6 correctas, 1 con aviso, 0 con error». |
| **Mostrar solo problemas** / **Copiar errores** | Básico | Oculta las correctas / copia la lista de errores. |
| Tabla | Básico | **Incluir**, **Fila**, **Nombre**, **Perfil**, **VMID**, **Nodo**, **Núcleos**, **Memoria**, **Disco**, **Almacenamiento**, **Red** y **Estado** («✔ Correcta», «⚠ Con aviso», «✖ Con error»). La casilla **Incluir** deja fuera filas; las filas con error no se pueden marcar. |
| Detalle | Básico | Al seleccionar una fila: sus problemas y el **Valor del archivo** de cada celda. Muestra los primeros cinco problemas y «y N más». |
| **Descargar filas con error…** | Básico | Guarda `tu-archivo-errores.csv` con **solo** las filas con error, tus mismas columnas más `fila_original`, `columna` y `problema`. Corrígelo y vuelve a importarlo: esas tres columnas se ignoran. |
| **Cancelar** | Básico | Cierra sin importar. |
| **Continuar** | Básico | Sigue al lote por filas. Si hay errores cambia a **Importar solo la fila correcta** / **Importar solo las N filas correctas**, o dice «No hay filas correctas para importar». |

**Separador ambiguo.** Si ProxLaunch no puede decidir entre dos separadores, usa `,` y avisa: «No se pudo saber qué
separador usa el archivo. Elige uno en la lista «Separador».» En modo básico la lista **Separador** aparece solo cuando hay
duda; si ves símbolos raros, guarda el archivo como **CSV UTF-8**.

**Sin conexión.** Puedes abrir la vista previa sin conexión, pero solo se comprueba lo que no depende del servidor y
aparece «Sin conexión: aún no se comprobó contra el servidor. Conéctate a un servidor para poder continuar.»; **Continuar**
queda desactivado.

### Validación: un archivo con errores a propósito

[`mvs-con-errores.csv`](ejemplos/mvs-con-errores.csv) tiene 8 filas de datos (filas 2 a 9 en la numeración de Excel) y está
hecho para practicar:

```text
"nombre";"perfil";"cpu";"memoria";"disco";"vmid";"origen";"fuente";"so"
"ejemplo-web";"fabrica.servidor-mediano";"2";"4";"40";"";"vacio";"";""
"";"fabrica.servidor-mediano";"2";"4";"40";"";"vacio";"";""
"srv_malo";"fabrica.servidor-mediano";"2";"4";"40";"";"vacio";"";""
"web-dup";"fabrica.servidor-mediano";"2";"4";"40";"150";"vacio";"";""
"web-dup";"fabrica.servidor-mediano";"2";"4 GB";"40";"150";"vacio";"";""
"mem-mal";"fabrica.servidor-mediano";"2";"abc";"40";"";"vacio";"";""
"sin-perfil";"fabrica.no-existe";"2";"4";"40";"";"vacio";"";""
"iso-url";"";"2";"4";"40";"";"iso";"https://example.com/a.iso";"linux"
```

![Ventana «Importar desde CSV» con mvs-con-errores.csv en modo avanzado: «Perfil base», «Codificación» y «Separador» (con «?»), tres avisos naranjas sobre unidades («En la columna «memoria» había números sin unidad: se entendieron como GiB.», lo mismo para «disco» y «En la columna «memoria», «GB» se tomó como GiB (1 GB = 1024 MiB).»), la línea «8 filas: 0 correctas, 1 con aviso, 7 con error», la casilla marcada «Mostrar solo problemas», la tabla con las filas marcadas ⚠ o ✖ (VMID 150 repetido, nombre «srv_malo», «abc» en memoria, «fabrica.no-existe» en perfil), el detalle de la fila 2 y los botones «Descargar filas con error...», «Corregir el archivo» (principal) e «Importar solo la fila correcta».](img/58-csv-vista-previa-errores.png)

La vista previa indica **0 correctas, 1 con aviso y 7 con error**: la fila 2 solo tiene un aviso y se puede importar; las
otras 7 no. Los tres **avisos de todo el archivo** (no impiden importar) son los de unidades sin escribir y «GB»
tomado como GiB. Estos son los **11 problemas** por fila, con el texto exacto de la aplicación:

| Fila | Resultado | Texto |
|---|---|---|
| 2 | Aviso (se puede importar) | Fila 2, columna «nombre»: Parece una fila de ejemplo de la plantilla. |
| 3 | Error | Fila 3, columna «nombre»: Falta el nombre. |
| 4 | Error | Fila 4, columna «nombre»: El nombre solo puede tener letras sin acentos, números y guiones, y no puede empezar ni terminar con guion. |
| 5 | Error | Fila 5, columna «nombre»: Las filas 5, 6 tienen el mismo nombre «web-dup». |
| 5 | Error | Fila 5, columna «vmid»: Las filas 5, 6 tienen el mismo número de máquina «150». |
| 6 | Error | Fila 6, columna «nombre»: Las filas 5, 6 tienen el mismo nombre «web-dup». |
| 6 | Error | Fila 6, columna «vmid»: Las filas 5, 6 tienen el mismo número de máquina «150». |
| 7 | Error | Fila 7, columna «memoria»: «abc» no es un número. Escribe, por ejemplo, 4 GiB. |
| 8 | Error | Fila 8, columna «perfil»: No existe el perfil «fabrica.no-existe». Perfiles disponibles: … |
| 9 | Error | Fila 9, columna «fuente»: Aquí va el nombre de un archivo del servidor, no una dirección web. Para descargar usa «Descargar en el servidor». |
| 9 | Error | Fila 9, columna «fuente»: Elige un ISO. |

(La lista de «Perfiles disponibles» varía según tu versión y tus perfiles propios.) Qué practicar:

1. Marca **Mostrar solo problemas** para ver solo las filas con ⚠ o ✖; selecciona una para leer su detalle.
2. **Copiar errores** o **Descargar filas con error…** para llevarte la lista.
3. Pulsa **Corregir el archivo** (cierra la vista previa sin cambiar nada) y arregla el CSV; o bien
   **Importar solo la fila correcta** (en general, **Importar solo las N filas correctas**): ProxLaunch lista las filas que
   se quedarían fuera («Se importarán 8 de 10 filas del archivo. No se importarán estas filas: …») y te pide confirmar con
   **Importar esas filas** o **Cancelar**.

Al terminar verás «Se importaron N máquinas desde «archivo.csv»» y el [lote por filas](#lote-por-filas).

### Seguridad de los archivos CSV

- ProxLaunch **solo lee** tu CSV; nunca lo modifica.
- Las celdas se tratan como texto: nunca se ejecuta una fórmula ni se abre un enlace.
- **Contraseñas.** Si tu CSV lleva la columna `ci_contrasena`, las contraseñas están **en claro dentro del archivo**:
  ProxLaunch las enmascara en pantalla y no las guarda en ninguna parte, pero el archivo es tuyo. Bórralo al terminar o no
  uses esa columna y escribe la contraseña en el formulario.
- Los CSV que **escribe** ProxLaunch (plantilla, filas con error, informe) llevan todas las celdas entre comillas, en UTF-8
  con marca (BOM), y si una celda empieza por `=`, `+`, `-` o `@` se le antepone un apóstrofo (`'`) para que Excel no la
  tome por una fórmula. Al reimportar un archivo así, ese apóstrofo se quita una vez.

---

## Lote por filas

Un **lote por filas** es un lote en el que **cada máquina tiene su propia configuración**. Nace al
[importar un CSV](#importar-máquinas-desde-un-csv) o al abrir un lote que se guardó así. Es un solo lote: un resumen, una
confirmación, un informe y un **Deshacer…**.

![Ventana de trabajo con un lote por filas: el título «7 máquinas desde el archivo «mvs-mixtas.csv»», las notas «Cada máquina trae su propia configuración. Para cambiar algo, corrige el archivo e impórtalo de nuevo, o quita las filas que no quieras.» y «En las máquinas clonadas, los procesadores, la memoria y los discos salen de la plantilla: aquí solo ves lo que pediste cambiar y «—» significa «igual que la plantilla».», una tabla con Fila, Nombre, VMID, Nodo, Procesadores, Memoria (GiB), Discos (GiB), Almacenamiento, Red y Sistema operativo (por ejemplo «Disco vacío», «ISO: ubuntu-24.04-server.iso (Lin…», «Disco importado: debian-12-gene…» y «Clon: plantilla-debian12 (Enlazado…»), el botón «Ver resumen» y los botones «Salir del lote por filas», «Quitar las filas seleccionadas», «Revisar filas...» y «Guardar lote...». A la derecha, el panel Progreso. La barra de estado dice «Se importaron 7 máquinas desde «mvs-mixtas.csv»».](img/59-lote-por-filas.png)

El formulario y el selector de perfil desaparecen y en su lugar hay una tabla de solo lectura. El bloque **Lote** oculta la
cantidad, el prefijo y el destino (cada fila trae lo suyo) y deja, en modo avanzado, el reparto, el número de máquina
inicial para las filas sin número y **Etiquetar las máquinas**.

| Columna de la tabla | Qué muestra |
|---|---|
| **Fila** | El número de fila de tu archivo (la primera máquina es la 2). |
| **Nombre**, **VMID**, **Nodo** | Lo que pediste; «Automático» si lo dejaste vacío. |
| **Procesadores**, **Memoria (GiB)**, **Discos (GiB)** | El hardware de cada máquina. En un clon, «—» significa «igual que la plantilla». |
| **Almacenamiento**, **Red** | Destino del primer disco y de la primera interfaz. |
| **Sistema operativo** | El origen de la fila: «Disco vacío», «ISO: nombre (sistema)», «Disco importado: nombre» o «Clon: plantilla (modo)». |

| Botón | Qué hace |
|---|---|
| **Ver resumen** | Prepara el resumen. Si hay errores en las filas queda desactivado: «Corrige los errores marcados para poder ver el resumen.» |
| **Revisar filas…** | Solo si viene de un CSV: reabre la vista previa, comprobada de nuevo contra el servidor actual. |
| **Guardar lote…** | Guarda el lote por filas (ver [Guardar y abrir lotes](#guardar-y-abrir-lotes)). |
| **Quitar las filas seleccionadas** | Saca del lote las filas que marques. Tu CSV no cambia. Si quitas todas, vuelves al formulario. |
| **Salir del lote por filas** | Vuelve al formulario normal. Con [cambios sin guardar](#cambios-sin-guardar), pregunta antes. |

No hay forma de editar una fila dentro de la aplicación: corrige el CSV e impórtalo otra vez.

### El resumen de un lote por filas

Es el resumen de siempre ([El resumen y la confirmación](#el-resumen-y-la-confirmación)), con estas diferencias:

- La tabla muestra **Fila**, **Procesadores**, **Memoria (GiB)** y **Sistema operativo**, y los errores dicen «Fila 4: …».
- Si importaste solo una parte del archivo: «Se van a crear 8 de las 10 filas del archivo.»
- **No caben todas.** En lugar de **Reducir a N**, dice qué filas sobran («No caben las filas: 3, 7.») y ofrece **Quitar las
  filas que no caben**.
- **Un número de máquina ocupado.** «Fila 4: el número 150 ya lo usa otra máquina.» ProxLaunch **no lo cambia solo**:
  pulsa **Asignar automáticamente** (por fila, o **Asignar automáticamente a las N filas**).
- **Un nodo que no sirve.** «Fila 3: «pve2» está sin conexión.»

Después, como siempre: **Simular** y **Crear N máquinas**. **Reintentar pendientes** conserva la configuración, el nombre,
el número y el nodo de cada fila.

---

## Cambios sin guardar

ProxLaunch no quiere que pierdas un lote por descuido. Si hay un lote **cargado, importado o editado** y todavía no lo
guardaste (o cambiaste algo desde que lo guardaste), antes de continuar te pregunta:

![Caja «Cambios sin guardar» con un icono de advertencia: «¿Guardar el lote antes de continuar? Si no lo guardas, se perderán los cambios del lote.» y los botones «Guardar», «No guardar» y «Cancelar» (este último con el foco).](img/60-cambios-sin-guardar.png)

| Botón | Qué hace |
|---|---|
| **Guardar** | Abre **Guardar lote**; al terminar, sigue con lo que ibas a hacer. |
| **No guardar** | Sigue y descarta los cambios. |
| **Cancelar** | No hace nada; sigues donde estabas. Tiene el foco: pulsar Intro sin mirar no pierde nada. |

Pregunta al **cerrar ProxLaunch**, en **Archivo > Cerrar sesión**, **Lote > Abrir lote…**, **Lote > Importar desde CSV…**,
al **cambiar de servidor** (**Archivo > Conectar...**) y al **Salir del lote por filas**. También cuenta si lo único que
hiciste fue cambiar el formulario o el bloque **Lote** a mano. Si cierras con un lote **en marcha**, solo ves el aviso de
[cerrar con un lote en curso](#cerrar-proxlaunch-con-un-lote-en-curso).

---

## Menús y ajustes

La barra de menús tiene cinco menús. Los de **Lote** y el detalle de cada opción están en
[Guardar y abrir lotes](#guardar-y-abrir-lotes).

### Archivo

| Opción | Atajo | Qué hace |
|---|---|---|
| **Conectar...** | Ctrl+K | Abre **Conectar con Proxmox**. |
| **Cerrar sesión** | | Cierra la sesión actual (con [cambios sin guardar](#cambios-sin-guardar), pregunta). |
| **Ver el último lote** | | Vuelve a mostrar el último lote. Desactivada hasta que haya uno. |
| **Archivos subidos en esta sesión…** | | Ver [Archivos subidos](#archivos-subidos-en-esta-sesión). |
| **Lotes en el servidor…** | | Abre la ventana [Lotes en el servidor](#lotes-en-el-servidor-inventario): encuentra, exporta y deshace los lotes que ProxLaunch creó. Activa con sesión lista; sin conexión dice «Conéctate a un servidor para ver sus lotes.» |
| **Crear plantilla desde imagen cloud…** | | Abre el [asistente](#crear-una-plantilla-desde-una-imagen-cloud) que convierte una imagen cloud (Ubuntu, Debian…) en una plantilla. Desactivada sin conexión y mientras haya una transferencia, un lote o un asistente en marcha. |
| **Importar desde libvirt…** | | Abre el asistente de [Migrar una máquina desde libvirt](#migrar-una-máquina-desde-libvirt). Desactivada sin conexión: «Conéctate a un servidor para traer una máquina de libvirt.» |
| **Salir** | Atajo estándar de salir | Cierra ProxLaunch. |

![Menú «Archivo» desplegado con «Conectar...», «Cerrar sesión», «Ver el último lote», «Archivos subidos en esta sesión…», «Crear plantilla desde imagen cloud…» y «Salir».](img/76-menu-archivo-plantilla.png)

*El menú **Archivo** desde la versión 0.7.*

### Lote

**Abrir lote…**, **Guardar lote…**, **Guardar lote como…**, **Importar desde CSV…**, **Descargar plantilla CSV…** y
**Guardar el informe del lote como CSV…**: ver la tabla de [Guardar y abrir lotes](#guardar-y-abrir-lotes).

### Perfiles

| Opción | Qué hace | Cuándo está activa |
|---|---|---|
| **Guardar como perfil de máquina…** | Guarda el hardware del formulario. | Con sesión lista, sin lote en curso y fuera de un lote por filas. |
| **Administrar perfiles…** | Abre la gestión de perfiles. | **Solo se muestra en modo avanzado.** |

### Ajustes

![Menú «Ajustes» desplegado sobre la ventana del clúster «demo»: «Almacenamientos recordados...», «Tema» con el submenú «Automático», «Oscuro» y «Claro» (marcado), y «Modo» con el submenú «Básico» (marcado) y «Avanzado».](img/03-menu-ajustes.png)

| Opción | Qué hace | Valores | Defecto |
|---|---|---|---|
| **Almacenamientos recordados…** | Revisa los almacenamientos recordados de este servidor. | — | Activa solo si hay un almacenamiento recordado que ya no está disponible. |
| **Tema** | Colores de la aplicación. | **Automático** (sigue al sistema), **Oscuro**, **Claro**. | Automático. |
| **Modo** | Cuánto detalle muestran los formularios. | **Básico**, **Avanzado**. | Básico. |

Tema y modo se guardan y se recuerdan en la siguiente sesión (archivo `preferencias.json`).

### Ayuda

| Opción | Qué hace |
|---|---|
| **Qué puedo hacer en este servidor…** | Abre la tabla de capacidades (ver [¿Por qué no puedo usar alguna opción?](#por-qué-no-puedo-usar-alguna-opción)). Activa con sesión lista. |
| **¿Cómo creo un API Token?** | Abre la guía del token ([Cómo se prepara](#cómo-se-prepara-pasos-para-el-administrador)). |
| **Acerca de ProxLaunch** | Abre la ventana de información. |

![Ventana «Acerca de ProxLaunch»: el logotipo, «ProxLaunch 0.6.0», «Compatible con Proxmox VE», la nota «Asistente para crear máquinas virtuales. Proxmox es una marca de Proxmox Server Solutions GmbH; ProxLaunch es un proyecto independiente.», la nota sobre las etiquetas «proxlaunch» y «lote-...», una lista desplegable «Licencia de la fuente Open Sans (SIL Open Font License)», el texto de la licencia y el botón «Cerrar».](img/12-acerca-de.png)

**Acerca de ProxLaunch** muestra la versión, que la aplicación es compatible con Proxmox VE (ProxLaunch es un proyecto
independiente; Proxmox es una marca de Proxmox Server Solutions GmbH), la nota de que las máquinas que crea llevan la
etiqueta `proxlaunch` (y otra `lote-…` si se crean en un lote) y la **licencia de cada fuente** incluida (Open Sans y
JetBrains Mono): elige una en la lista para leer su texto.

---

## Referencia de ventanas y menús

Un índice rápido para quien busca «¿qué hace esta ventana?». Cada fila lleva a la sección donde se explican todas sus
opciones.

### Ventanas y diálogos

| Ventana o diálogo | Cómo se abre | Captura | Para qué sirve | Sección |
|---|---|---|---|---|
| Ventana principal sin conexión | Al iniciar | [01](img/01-bienvenida.png) | Bienvenida y botón **Conectar...** | [Primer inicio](#la-ventana-de-bienvenida) |
| Ventana de trabajo | Tras conectar | [13](img/13-trabajo-individual-basico.png), [14](img/14-trabajo-cluster-nodo.png) | Formulario, resumen y progreso | [Modo básico](#crear-una-máquina-en-modo-básico) |
| **Conectar con Proxmox** | **Archivo > Conectar...** (`Ctrl+K`) | [04](img/04-conexion-token.png) a [07](img/07-conexion-validacion.png) | Datos del servidor, token o contraseña, perfiles de conexión | [Los datos de conexión](#los-datos-de-conexión) |
| **Confiar en este servidor** | Primera conexión a un servidor | [08](img/08-huella-primera-vez.png) | Aceptar la huella del certificado | [La huella](#la-huella-del-certificado-confianza-en-el-primer-uso) |
| **El certificado del servidor cambió** | Si la huella no coincide | [09](img/09-huella-cambiada.png) | Avisar de un posible cambio o suplantación | [Si aparece…](#si-aparece-el-certificado-del-servidor-cambió) |
| **Código de verificación** | Cuenta con 2FA | [10](img/10-2fa-codigo.png) | Segundo factor | [2FA](#si-el-servidor-pide-un-código-segundo-factor-2fa) |
| **¿Cómo creo un API Token?** | **Ayuda** o enlace en la conexión | [11](img/11-guia-token.png) | Pasos y privilegios para el administrador | [Cómo se prepara](#cómo-se-prepara-pasos-para-el-administrador) |
| **Acerca de ProxLaunch** | **Ayuda > Acerca de ProxLaunch** | [12](img/12-acerca-de.png) | Versión, marca y licencias | [Ayuda](#ayuda) |
| **Qué puedo hacer en este servidor** | **Ayuda** o «¿Por qué no puedo usar alguna opción?» | [37](img/37-capacidades-servidor.png) | Capacidades y permisos que faltan | [Origen](#por-qué-no-puedo-usar-alguna-opción) |
| **Elegir un archivo ISO** (y disco o drivers) | **Elegir ISO…** / **Elegir disco…** | [31](img/31-catalogo-iso.png) | Escoger un archivo del servidor | [ISO](#instalar-desde-un-archivo-iso) |
| **Elegir una plantilla de Proxmox** | **Elegir plantilla…** | [32](img/32-catalogo-plantillas.png) | Escoger una plantilla | [Clonar](#copiar-una-plantilla-clonar) |
| **Subir un ISO desde mi equipo** | Desde el catálogo | [33](img/33-subida-iso-lista.png), [34](img/34-subida-ya-existe.png) | Enviar un archivo al servidor | [Subir](#subir-un-archivo-desde-tu-equipo) |
| **Descargar un ISO en el servidor** | Desde el catálogo | [35](img/35-descarga-url.png) | Que el servidor descargue de una web | [Descargar](#descargar-un-archivo-en-el-servidor) |
| **Elegir almacenamiento** | Al haber varios candidatos | [36](img/36-elegir-storage.png) | Recordar el almacenamiento por servidor | [Elegir almacenamiento](#el-diálogo-elegir-almacenamiento) |
| **Archivos subidos en esta sesión** | **Archivo > Archivos subidos en esta sesión…** | [38](img/38-archivos-subidos-sesion.png) | Lista para el administrador | [Archivos subidos](#archivos-subidos-en-esta-sesión) |
| **Guardar como perfil de máquina** | **Guardar como perfil…** | [41](img/41-guardar-perfil.png) | Guardar el hardware del formulario | [Guardar tu propio perfil](#guardar-tu-propio-perfil) |
| **Administrar perfiles de máquina** | **Perfiles > Administrar perfiles…** (avanzado) | [42](img/42-administrar-perfiles.png) | Usar, duplicar, renombrar, eliminar, importar y exportar | [Administrar](#administrar-perfiles-modo-avanzado) |
| **Exportar perfiles** / **Importar perfiles de máquina** | Desde Administrar perfiles | [43](img/43-exportar-perfiles.png), [44](img/44-importar-perfiles.png) | Compartir perfiles | [Compartir](#compartir-perfiles-exportar-e-importar) |
| Resumen del lote | **Ver resumen** | [47](img/47-lote-resumen.png) a [49](img/49-lote-simulacion.png) | Revisar, simular y confirmar | [Resumen](#el-resumen-y-la-confirmación) |
| Progreso del lote | **Crear N máquinas** | [50](img/50-lote-progreso-en-curso.png), [52](img/52-lote-progreso-terminado.png) | Seguir cada máquina | [Progreso del lote](#mientras-se-crea-el-progreso-del-lote) |
| **El lote se detuvo…** | Error global o repetido | [51](img/51-lote-pausa.png) | Decidir cómo seguir | [Pausas](#pausas-el-lote-se-detiene-y-te-pregunta) |
| **Deshacer lo creado por el lote** | **Deshacer…** | [53](img/53-lote-deshacer.png) | Borrar lo que creó el lote | [Deshacer](#deshacer) |
| **Informe del lote** | **Informe** | [54](img/54-lote-informe.png) | Resultado en texto | [Informe](#informe) |
| **Guardar lote** | **Lote > Guardar lote…** | [55](img/55-guardar-lote.png) | Guardar un lote | [Guardar](#guardar) |
| **Este lote no encaja en este servidor** | Al abrir un lote | [56](img/56-lote-no-encaja.png) | Sustituir valores que no existen | [No encaja](#si-el-lote-no-encaja-en-este-servidor) |
| **Importar desde CSV** | **Lote > Importar desde CSV…** | [57](img/57-csv-vista-previa-ok.png), [58](img/58-csv-vista-previa-errores.png) | Vista previa y validación | [Vista previa](#la-vista-previa) |
| Lote por filas | Tras importar | [59](img/59-lote-por-filas.png) | Máquinas con configuración propia | [Lote por filas](#lote-por-filas) |
| **Cambios sin guardar** | Al cerrar, abrir o importar | [60](img/60-cambios-sin-guardar.png) | Evitar perder un lote | [Cambios sin guardar](#cambios-sin-guardar) |
| Opciones de la máquina (básico y avanzado) | Ventana de trabajo | [61](img/61-opciones-general.png), [62](img/62-opciones-avanzadas.png) | Encender, arrancar con el servidor, notas, etiquetas, pool, protección, MTU y límite | [Opciones de la máquina](#opciones-de-la-máquina) |
| Opciones desactivadas por falta de privilegio | Usuario sin `VM.PowerMgmt` o `Pool.Audit` | [63](img/63-opciones-deshabilitadas.png) | Ver qué privilegio falta | [Cuando una opción está desactivada](#cuando-una-opción-está-desactivada) |
| Resumen de lote con opciones | **Ver resumen** | [64](img/64-lote-resumen-opciones.png) | Revisar las opciones de todo el lote | [Opciones en un lote](#opciones-de-la-máquina-en-un-lote) |
| Simulación con encendido | **Simular** | [65](img/65-simulacion-encender.png) | Ver `description`, `tags`, `startup` y el encendido final | [Simulación](#simulación) |
| **Confirmar Deshacer con apagado o desprotección** | **Deshacer…** con máquinas encendidas o protegidas | [66](img/66-deshacer-confirmacion-forzada.png) | Confirmar el apagado a la fuerza y la desprotección | [Deshacer](#deshacer-con-máquinas-encendidas-o-protegidas) |
| Privilegios opcionales en la guía del token | **Ayuda > ¿Cómo creo un API Token?** | [67](img/67-guia-privilegios-opcionales.png) | `VM.PowerMgmt`, `Pool.Audit`, los de cloud-init y de esperar la IP (según tu versión) y lo que no se pide | [Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol) |
| **Configuración inicial (cloud-init)** (grupo del formulario) | Origen **Copiar una plantilla de Proxmox** | [68](img/68-seccion-cloudinit.png) | Usuario, claves SSH, contraseña, red, DNS y scripts | [Cloud-init](#configuración-inicial-con-cloud-init) |
| Resumen de un lote con IP en serie | **Ver resumen** con IP fija y **Sumar 1 a cada máquina** | [69](img/69-cloudinit-ip-en-serie.png) | Ver la IP que recibirá cada máquina antes de crear | [IP en serie](#ip-en-serie-en-un-lote) |
| **Esperar la IP de cada máquina** | Grupo General del formulario (con **Encender al terminar**) | [70](img/70-esperar-ip.png) | Pedir la IP de cada máquina y el plazo | [Esperar la IP](#esperar-la-ip) |
| Progreso con la columna **IP** | **Crear N máquinas** con **Esperar la IP** | [71](img/71-progreso-con-ip.png) | Ver las IP, dejar de esperar, copiar y exportar | [La columna IP](#la-columna-ip-y-sus-estados) |
| **Crear plantilla desde imagen cloud** | **Archivo > Crear plantilla desde imagen cloud…** | [72](img/72-asistente-plantilla-imagen.png), [73](img/73-asistente-plantilla-confirmar.png), [74](img/74-asistente-plantilla-fallo.png) | Convertir una imagen cloud en plantilla (etapas, confirmación y fallos) | [Crear una plantilla](#crear-una-plantilla-desde-una-imagen-cloud) |
| **Se está esperando la IP de las máquinas** | Cerrar ProxLaunch con la espera en marcha | — | Avisar de que se dejará de esperar | [Deshacer y cerrar](#deshacer-y-cerrar-con-una-espera-en-marcha) |
| **Hay una plantilla en creación** | Cerrar ProxLaunch con el asistente trabajando | — | Avisar de que lo ya enviado sigue su curso | [Al terminar](#al-terminar) |
| Vista previa de un CSV con cloud-init | **Lote > Importar desde CSV…** con `ci_contrasena` | [75](img/75-importar-csv-cloudinit.png) | Ver la contraseña enmascarada y el aviso | [Columnas de cloud-init](#columnas-de-cloud-init-y-esperar-la-ip) |
| Menú **Archivo** con el asistente | **Archivo** | [76](img/76-menu-archivo-plantilla.png) | Abrir el asistente de plantillas | [Archivo](#archivo) |
| **Lotes en el servidor** | **Archivo > Lotes en el servidor…** | [77](img/77-inventario-lotes.png), [78](img/78-inventario-detalle.png) | Encontrar, exportar y deshacer los lotes creados por ProxLaunch | [Lotes en el servidor](#lotes-en-el-servidor-inventario) |
| **Confirmar el borrado** | **Deshacer…** dentro de **Lotes en el servidor** | [79](img/79-inventario-deshacer-codigo.png) | Escribir el código del lote antes de borrar | [Doble control](#deshacer-un-lote-del-servidor-doble-control) |
| Lista **Red** con redes virtuales | Ventana de trabajo, con VNets visibles | [80](img/80-redes-con-vnets.png) | Elegir un bridge o una VNet | [Redes virtuales](#redes-virtuales-sdn) |
| **Firewall de la máquina** (grupo del formulario) | Ventana de trabajo | [81](img/81-seccion-firewall.png), [82](img/82-firewall-aviso-aislada.png) | Activar el firewall, elegir grupo y políticas | [Firewall](#firewall-de-la-máquina) |
| **Red de las copias** (grupo del formulario) | Origen **Copiar una plantilla de Proxmox** | [83](img/83-seccion-red-clon.png) | Cambiar, quitar o añadir tarjetas de las copias | [Red del clon](#red-del-clon) |
| Resumen con red y firewall | **Crear máquina** / **Ver resumen** | [84](img/84-resumen-red-firewall.png) | Ver lo que se pidió | [Red del clon](#lo-que-ves-en-el-resumen-y-el-informe) |
| Menú **Archivo** con «Lotes en el servidor…» | **Archivo** | [85](img/85-menu-lotes-servidor.png) | Abrir el inventario | [Archivo](#archivo) |
| **Importar desde libvirt** (vista previa) | **Archivo > Importar desde libvirt…** | [86](img/86-libvirt-vista-previa.png) | Leer el XML, revisar qué se traslada y rellenar el formulario | [Migrar desde libvirt](#la-vista-previa-qué-se-traslada-y-qué-no) |
| **Importar desde libvirt** con «Cómo obtener el XML» | El enlace **Cómo obtener el XML** | [87](img/87-libvirt-como-obtener-xml.png) | Copiar las órdenes de `virsh` y `qemu-img` | [Cómo obtener el XML](#cómo-obtener-el-xml-y-preparar-los-discos) |
| Imagen de cada disco | Origen **Usar un disco existente** tras rellenar desde libvirt | [88](img/88-libvirt-imagenes-por-disco.png) | Elegir la imagen de cada disco o marcar **Crear vacío** | [Una imagen por disco](#una-imagen-por-disco) |
| **Hardware del clúster** (grupo del formulario) | Ventana de trabajo | [89](img/89-seccion-hardware-cluster.png) | Dar tarjetas PCI y dispositivos USB mapeados | [Hardware del clúster](#el-grupo-hardware-del-clúster) |
| Lista **Tipo de CPU** con «Personalizados del clúster» | Modo avanzado | [90](img/90-cpu-personalizada.png) | Elegir una CPU `custom-…` | [CPU personalizadas](#cpu-personalizadas) |
| Servidor ARM64 (experimental) | Elegir un nodo ARM64 | [91](img/91-nodo-arm64-experimental.png) | Ver la marca «experimental» y los valores adaptados | [Servidores ARM64](#servidores-arm64-experimental) |
| **Qué puedo hacer en este servidor** con las filas de la 0.9 | **Ayuda > Qué puedo hacer en este servidor…** | [92](img/92-capacidades-fase-d.png) | Saber si puedes usar ARM, mapeos y CPU personalizadas | [Qué necesita tu cuenta](#qué-necesita-tu-cuenta) |
| Resumen con lo nuevo de la 0.9 | **Crear máquina** / **Ver resumen** | [93](img/93-resumen-fase-d.png) | Ver discos importados, MAC, hardware y CPU | [El resumen](#el-resumen-con-lo-nuevo-de-la-versión-09) |
| La orden para el administrador (mapeos sin permiso) | Grupo **Hardware del clúster**, cuando falta `Mapping.Use` | [96](img/96-orden-admin-mapeos.png) | Copiar las órdenes `pveum` para pasárselas al administrador | [La orden para el administrador](#la-orden-para-el-administrador) |

### Menús

| Menú | Capturas | Opciones | Sección |
|---|---|---|---|
| **Archivo** | [76](img/76-menu-archivo-plantilla.png), [85](img/85-menu-lotes-servidor.png) | Conectar..., Cerrar sesión, Ver el último lote, Archivos subidos en esta sesión…, Lotes en el servidor…, Crear plantilla desde imagen cloud…, Importar desde libvirt…, Salir | [Archivo](#archivo) |
| **Lote** | [02](img/02-menu-lote.png) | Abrir lote…, Guardar lote…, Guardar lote como…, Importar desde CSV…, Descargar plantilla CSV…, Guardar el informe del lote como CSV… | [Guardar y abrir lotes](#guardar-y-abrir-lotes) |
| **Perfiles** | — | Guardar como perfil de máquina…, Administrar perfiles… (solo avanzado) | [Perfiles](#perfiles) |
| **Ajustes** | [03](img/03-menu-ajustes.png) | Almacenamientos recordados…, Tema, Modo | [Ajustes](#ajustes) |
| **Ayuda** | [12](img/12-acerca-de.png) | Qué puedo hacer en este servidor…, ¿Cómo creo un API Token?, Acerca de ProxLaunch | [Ayuda](#ayuda) |

### Cajas de confirmación

| Título de la caja | Cuándo aparece | Botones |
|---|---|---|
| Cambios sin guardar | Con un lote sin guardar | **Guardar**, **No guardar**, **Cancelar** (foco) |
| Cambiar de perfil | Eliges otro perfil con cambios hechos | **Reemplazar**, **Cancelar** |
| Cambiar la forma de crear la máquina | Cambias de origen con archivo o plantilla elegidos | **Cambiar**, **Cancelar** |
| Confirmar el envío | Lote de más de 10 máquinas | **Crear las máquinas**, **Cancelar** |
| Cancelar el lote | Cancelas con máquinas ya enviadas | **Cancelar el lote**, **Seguir creando** |
| Seguir sin etiquetas | Eliges **Seguir sin etiquetas** en una pausa | **Preparar el lote sin etiquetas** y cancelar |
| Confirmar Deshacer con apagado o desprotección | Al deshacer, hay máquinas del lote encendidas o protegidas | **Apagar, desproteger y eliminar** (desactivado hasta marcar la casilla), **Eliminar sin apagar ni desproteger**, **Cancelar** (predeterminado) |
| Confirmar el borrado | **Deshacer…** en **Lotes en el servidor**, después de la comprobación | Campo para escribir el código del lote; **Borrar definitivamente** (desactivado hasta que coincide) y **Cancelar** (predeterminado) |
| Hay un lote en curso | Cierras con un lote en marcha | **Seguir en ProxLaunch**, **Cerrar de todos modos** |
| Se está esperando la IP de las máquinas | Cierras con la [espera de IP](#esperar-la-ip) en marcha y nada más | **Cerrar de todos modos**, **Seguir en ProxLaunch** |
| Hay una plantilla en creación | Cierras ProxLaunch con el [asistente de plantillas](#crear-una-plantilla-desde-una-imagen-cloud) trabajando | **Cerrar de todos modos**, **Seguir en ProxLaunch** |
| Crear la plantilla | Pulsas **Crear plantilla** en el asistente (tras las comprobaciones que solo leen) | **Crear la plantilla**, **Cancelar** (predeterminado) |
| Todavía no sabemos si se creó | **Volver al formulario** con una máquina dudosa | **Sí** / **No** («¿Volver de todos modos?») |
| Reemplazar la huella guardada, Conexión sin verificar, Eliminar perfil | En la conexión (avanzado) | **Sí** / **No** (por defecto, **No**) |

---

## Formatos de archivo

ProxLaunch trabaja con **cuatro** tipos de archivo. Solo los tres primeros sirven para crear máquinas; el cuarto es interno
y no se comparte. Los ejemplos están en la carpeta [`ejemplos/`](ejemplos/LEEME.md).

| # | Archivo | Extensión sugerida | Cómo se importa | Cómo se exporta | ¿Sirve para crear MVs? | Ejemplo |
|---|---|---|---|---|---|---|
| 1 | CSV de máquinas | `.csv` (filtro `*.csv *.txt`) | **Lote > Importar desde CSV…** | **Lote > Descargar plantilla CSV…** (plantilla) | **Sí:** una fila = una MV (lote por filas) | [`mvs-*.csv`](ejemplos/LEEME.md#qué-es-cada-archivo) (también [`mvs-hardware-cluster.csv`](ejemplos/mvs-hardware-cluster.csv)) |
| 2 | Lote guardado | `.proxlaunch-lote.json` | **Lote > Abrir lote…** (`Ctrl+O`) | **Lote > Guardar lote…** (`Ctrl+S`) | **Sí:** lote homogéneo o por filas | [`lote-homogeneo`](ejemplos/lote-homogeneo.proxlaunch-lote.json), [`lote-por-filas`](ejemplos/lote-por-filas.proxlaunch-lote.json), [`lote-cloudinit`](ejemplos/lote-cloudinit.proxlaunch-lote.json), [`lote-red-firewall`](ejemplos/lote-red-firewall.proxlaunch-lote.json), [`lote-libvirt`](ejemplos/lote-libvirt.proxlaunch-lote.json) |
| 3 | Perfiles de máquina | `.proxlaunch-perfiles.json` | **Administrar perfiles… > Importar…** | **Administrar perfiles… > Exportar…** | **Indirecto:** aporta hardware; no crea nada por sí solo | [`perfiles-ejemplo`](ejemplos/perfiles-ejemplo.proxlaunch-perfiles.json) |
| 4 | Perfiles de conexión | `perfiles.json` (carpeta de configuración) | **No hay importar** | **No hay exportar** | **No** (solo servidor y credenciales) | — |

> **Los perfiles de conexión no se exportan ni se importan.** Para usar un servidor en otro equipo hay que crear su perfil
> de nuevo (el token o la contraseña nunca viajan en archivos).

**Límites comunes:** CSV hasta 1 MiB, 70 columnas, 256 caracteres por celda (8192 en las columnas `notas` y `ci_claves`) y 100 filas; lote
guardado hasta 1 MiB; archivo de perfiles hasta 256 KiB y 100 perfiles (también 100 perfiles propios en total); nombre de
perfil o de lote hasta 60 caracteres; descripción hasta 200; versión máxima de formato legible: 6. Las cadenas que parecen
credenciales se descartan y avisan. Un lote guardado de 100 máquinas con notas muy largas en cada fila puede acercarse al
límite de 1 MiB: si lo supera, ProxLaunch no lo guarda y lo dice. Un archivo creado por una versión más nueva de ProxLaunch no se abre: «Este archivo lo creó una versión más nueva
de ProxLaunch. Actualiza la aplicación para abrirlo.»

### CSV de máquinas

Reglas, [columnas](#columnas-del-csv), unidades y [validación](#validación-un-archivo-con-errores-a-propósito) están en
[Importar máquinas desde un CSV](#importar-máquinas-desde-un-csv). La plantilla que descarga ProxLaunch tiene las columnas
más usadas (en 0.6, también las de [opciones de la máquina](#columnas-de-opciones-de-la-máquina); en 0.7, las de
[cloud-init y esperar la IP](#columnas-de-cloud-init-y-esperar-la-ip), **salvo `ci_contrasena`**, que nunca está en la
plantilla; en 0.8, las de [red del clon y firewall](#columnas-de-red-del-clon-y-firewall); en 0.9, las de
[hardware del clúster](#columnas-de-hardware-del-clúster)). En total son **42 columnas** y cinco filas de ejemplo
(dos con disco vacío y una por cada origen: ISO, disco existente y plantilla). Sus nombres empiezan por `ejemplo-`; si las
importas tal cual, ProxLaunch avisa «Parece una fila de ejemplo de la plantilla.» Las dos primeras filas muestran algunas
opciones (`arranque_auto`, `notas`, `etiquetas`, `pool`, `mtu`, `limite_red`…) y la que clona una plantilla (`ejemplo-05`)
un ejemplo de cloud-init (`ci_usuario` = `ubuntu` y `ci_ip` = `dhcp`) y de firewall (`cortafuegos` = `si`, sin grupo y con las dos políticas en `permitir`; `reescribir_red` = `no`). `ejemplo-02` lleva `cortafuegos` = `no` y los dos ejemplos ficticios de mapeos (`ejemplo-gpu` en `mapeo_pci` y `ejemplo-llave` en `mapeo_usb`: sustitúyelos por los de tu servidor o bórralos). Las demás celdas quedan vacías. El texto del archivo
(separador `;`; ProxLaunch escribe **todas las celdas entre comillas**, en UTF-8 con BOM):

```text
"nombre";"perfil";"cpu";"memoria";"disco";"almacenamiento";"red";"vlan";"nodo";"vmid";"origen";"fuente";"so";"virtio";"modo_clon";"encender";"arranque_auto";"notas";"etiquetas";"pool";"proteger";"mtu";"limite_red";"ci_usuario";"ci_claves";"ci_ip";"ci_puerta";"ci_dns";"ci_dominio";"ci_actualizar";"ci_snippet_usuario";"ci_snippet_vendor";"ci_snippet_red";"ci_snippet_meta";"esperar_ip";"reescribir_red";"cortafuegos";"grupo_seguridad";"politica_entrada";"politica_salida";"mapeo_pci";"mapeo_usb"
"ejemplo-01";"fabrica.servidor-mediano";"";"8";"100";"local-lvm";"vmbr0";"";"";"";"vacio";"";"";"";"";"";"si";"Servidor de ejemplo";"web,prod";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";""
"ejemplo-02";"";"2";"4 GiB";"40";"";"vmbr1";"20";"pve2";"250";"vacio";"";"";"";"";"no";"";"";"";"ninguno";"no";"heredar";"50";"";"";"";"";"";"";"";"";"";"";"";"";"";"no";"";"";"";"ejemplo-gpu";"ejemplo-llave"
"ejemplo-03";"";"2";"4";"32";"";"";"";"";"";"iso";"ejemplo-instalador.iso";"linux";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";""
"ejemplo-04";"";"2";"4";"40";"";"";"";"";"";"importar";"ejemplo-disco.qcow2";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";"";""
"ejemplo-05";"";"4";"8";"80";"";"";"";"";"";"clonar";"ejemplo-plantilla";"";"";"auto";"";"";"";"";"";"";"";"";"ubuntu";"";"dhcp";"";"";"";"";"";"";"";"";"";"no";"si";"";"permitir";"permitir";"";""
```

#### Informe del lote en CSV

**Lote > Guardar el informe del lote como CSV…** guarda el resultado del último lote con estas columnas (sin direcciones, sin
UPID y sin identificadores de tarea):

| Columna | Contenido |
|---|---|
| `numero` | Número de la máquina en el lote. |
| `nombre`, `vmid`, `nodo` | Nombre, número de máquina y nodo. |
| `desenlace` | Resultado (por ejemplo, creada, con error, sin confirmar). |
| `resultado` | El mensaje en lenguaje llano. |
| `codigo_error` | Código del error, si lo hubo. |
| `duracion_s` | Segundos que tardó, si se conocen. |
| `origen`, `fuente`, `modo_clon`, `ajustes` | De dónde sale el sistema operativo (nombre del archivo o plantilla; nunca URL ni ruta), el modo de clon y los ajustes del clon. |

### Lote guardado (archivo de lote)

Es un JSON de texto con la clave `"formato": "proxlaunch.lote"`. Lo normal es abrirlo, ajustarlo y volver a guardarlo desde
la aplicación; **no lo edites a mano** salvo que sepas lo que haces. Hay dos tipos (`"tipo"`): `homogeneo` (máquinas
iguales, con cantidad y patrón de nombres) y `por_filas` (una configuración por máquina).

Fragmento real de [`lote-homogeneo.proxlaunch-lote.json`](ejemplos/lote-homogeneo.proxlaunch-lote.json) (3 servidores web
iguales):

```json
{
  "app_version": "0.5.0",
  "formato": "proxlaunch.lote",
  "homogeneo": {
    "cantidad": 3,
    "config": {
      "cores": 2,
      "memoria_mib": 2048,
      "firmware": "seabios",
      "origen": "disco_vacio",
      "discos": [{ "bus": "scsi", "storage": "local-lvm", "tamano_gib": 32 }],
      "redes": [{ "bridge": "vmbr0", "modelo": "virtio", "vlan": null }]
    },
    "destino": { "algoritmo": "equilibrado", "modo": "automatico", "nodos": [] },
    "etiquetar": true,
    "patron": { "inicio": 1, "prefijo": "srv-web", "relleno": 2, "separador": "-" },
    "vmid_inicial": null
  },
  "nombre": "Servidores web de prueba",
  "tipo": "homogeneo",
  "version_formato": 1,
  "version_proxmox": "9.2"
}
```

(El fragmento omite varias claves del archivo real para abreviar: `ballooning`, `con_disco`, `controlador_scsi`, `sockets`,
`storage_efi`, `tipo_cpu` y, en cada disco, `discard`, `formato`, `iothread` y `ssd`. Abre el archivo de ejemplo para verlo
completo.)

| Clave | Qué es | Unidad o valores |
|---|---|---|
| `formato`, `version_formato`, `app_version` | Tipo de archivo y versión del formato (1 a 6) y de ProxLaunch que lo guardó. | `proxlaunch.lote` |
| `nombre` | Nombre del lote (el de **Guardar lote**). | Hasta 60 caracteres. |
| `tipo` | `homogeneo` o `por_filas`. | |
| `version_proxmox` | Versión de Proxmox con la que se guardó. | Texto, por ejemplo `9.2`. |
| `homogeneo.cantidad` | Número de máquinas. | 1 a 100. |
| `homogeneo.patron` | `prefijo`, `separador`, `inicio` (número inicial) y `relleno` (dígitos). | Igual que el bloque **Lote**. |
| `homogeneo.vmid_inicial` | VMID inicial, solo si lo escribiste. | Entero o `null` (automático). |
| `homogeneo.destino` | `modo` (`automatico`…), `algoritmo` (`equilibrado`…) y `nodos`. | |
| `homogeneo.etiquetar` | Si pone las etiquetas del lote. | `true` / `false` |
| `config` | El hardware: `cores`, `sockets`, `memoria_mib`, `firmware`, `tipo_cpu`, `discos`, `redes`, `origen`… | **Ojo:** la memoria va en **MiB** (`2048`) y los discos en GiB (`tamano_gib`). |
| `config.origen` | De dónde sale el sistema. | En los ejemplos: `disco_vacio`, `iso`, `clonar_plantilla`. El ISO o la plantilla van en `detalle_origen` (solo el **nombre**, nunca URL ni ruta). |
| `config.encender`, `config.arranque_auto`, `config.proteger` | Las casillas **Encender al terminar**, **Arrancar con el servidor** y **Proteger contra borrado**. *(Formato 3.)* | `true`. Solo se escriben si valen `true`. |
| `config.arranque_orden`, `config.arranque_espera` | **Orden de arranque** y **Espera (s)**. *(Formato 3.)* | Enteros de 0 en adelante. |
| `config.notas_origen`, `config.notas_usuario`, `config.notas` | **Añadir notas de origen**, **Incluir mi usuario en las notas** y el texto de **Notas**. | `true` / `true` / texto de hasta 8192 caracteres. `notas_usuario` y `notas` piden el formato 3; `notas_origen` se guarda en el archivo, pero por sí sola **no** sube el formato. |
| `config.etiquetas_usuario`, `config.pool` | Las etiquetas propias y el pool. *(Formato 3.)* | Lista de textos / nombre del pool (`padre/hijo` admitido). |
| `config.redes[].mtu`, `config.redes[].limite_mb` | MTU y límite de velocidad de cada tarjeta. *(Formato 3.)* | `1` (igual al bridge) o 576 a 65520 / número de MB/s mayor que 0. |
| `config.cloudinit` (y `opciones.cloudinit`) | La [configuración inicial de cloud-init](#configuración-inicial-con-cloud-init): `usuario`, `claves` (claves **públicas**), `tarjetas` (cada una con `indice`, `modo`, `ip`, `serie` y `puerta`), `dns`, `dominio`, `actualizar`, `snippets` (`user`, `vendor`, `network`, `meta`) y `activar_agente`. *(Formato 4.)* | `modo`: `sin_configurar`, `dhcp` o `fija`. **Nunca lleva la contraseña**: si la había, solo se anota `con_acceso_local: true`. |
| `config.esperar_ip` (y `opciones.esperar_ip`) | [Esperar la IP](#esperar-la-ip): `activo` y `plazo_s`. *(Formato 4.)* | `true` y de 10 a 1800. Solo se escribe si está activa. |
| `config.red_clon` (y `opciones.red_clon`) | La [red del clon](#red-del-clon): `modo` (`plantilla` o `personalizar`) y `tarjetas`, cada una con `indice` (0 a 31), `accion` (`conservar`, `cambiar`, `quitar` o `añadir`), `bridge`, `modelo` (`virtio` o `e1000`), `vlan`, `mtu`, `limite_mb` y `mac_nueva`. *(Formato 5.)* | En una tarjeta `cambiar`, **una clave presente es un campo que se cambia** (con `null` se **quita** ese valor, por ejemplo `"vlan": null`) y una **ausente se conserva**. En `añadir` se usan todos los valores escritos. `mac_nueva` solo se escribe si vale `true`. Solo se escribe si la red se personaliza. |
| `config.firewall` (y `opciones.firewall`) | El [firewall de la máquina](#firewall-de-la-máquina): `activo`, `grupo` (solo si hay uno), `politica_entrada`, `politica_salida` y `dhcp`. *(Formato 5.)* | `politica_*`: `bloquear` o `permitir` (por defecto, entrada `bloquear` y salida `permitir`). `dhcp`: `auto`, `si` o `no`. **Nunca lleva la confirmación «Entiendo…»** (se ignora si un archivo antiguo la trae). Solo se escribe si difiere del valor por defecto. |
| `config.hardware_cluster` | Las tarjetas y dispositivos del [hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas): `pci` (lista; cada una con `mapeo` y, solo si valen distinto del defecto, `pcie`, `x_vga`, `rombar` y `driver_keep`) y `usb` (cada uno con `mapeo` y `usb3`). *(Formato 6.)* | Hasta 16 `pci` y 5 `usb`. `mapeo`: letras, números, `.`, `_` y `-`. `rombar` solo se escribe si es `false`. |
| `config.redes[].mac_conservada` | La MAC de origen que se conserva en esa tarjeta ([importar desde libvirt](#la-dirección-mac-conservarla-o-no)). *(Formato 6, solo en lotes.)* | Texto `52:54:00:12:34:56` en minúsculas, con el primer byte par. Solo cuenta con el origen **Usar un disco existente**. |
| `config.detalle_origen.imagenes` | Las imágenes de los discos segundo en adelante de una máquina traída de [libvirt](#una-imagen-por-disco): cada una con `disco` (la posición del disco contando desde 0: `1` es el segundo disco), `imagen` (`nombre` y `volid`, o `null` = pendiente de elegir) y, solo si es `true`, `crear_vacio`. *(Formato 6.)* | El primer disco (posición 0, el del sistema) sigue en `detalle_origen.imagen`. |
| `homogeneo.opciones` (o `por_filas.opciones`) | Las opciones que valen para todo el lote. | Mismas claves que arriba (sin las de arranque ni las de red). |
| `por_filas.filas[].opciones` | Lo que **una fila** sobrescribe de las opciones del lote. | `encender`, `arranque_auto`, `notas`, `etiquetas_usuario`, `pool` y `proteger` y, desde la 0.7, `cloudinit` (con `tarjeta0`: solo la primera tarjeta) y `esperar_ip`; desde la 0.8, `red_clon` y `firewall` (este con solo `activo`, `grupo`, `politica_entrada` y `politica_salida`: lo que falta se hereda); lo que no aparece, se hereda. |

**Un lote de formato 6.** [`lote-libvirt.proxlaunch-lote.json`](ejemplos/lote-libvirt.proxlaunch-lote.json) es una máquina traída
de libvirt con **dos discos**: el primero, el del sistema, va en `detalle_origen.imagen`; el segundo, en `imagenes`; y la tarjeta
de red conserva la MAC de origen (una `52:54:00:…` inventada). Fragmento, abreviado:

```json
{
  "config": {
    "origen": "importar_disco",
    "detalle_origen": {
      "imagen": { "nombre": "app-sistema.qcow2", "volid": "local:import/app-sistema.qcow2" },
      "imagenes": [
        { "disco": 1, "imagen": { "nombre": "app-datos.qcow2", "volid": "local:import/app-datos.qcow2" } }
      ]
    },
    "redes": [
      { "bridge": "vmbr0", "mac_conservada": "52:54:00:12:34:56", "modelo": "virtio", "vlan": null }
    ]
  },
  "version_formato": 6
}
```

Con mapeos del clúster, la `config` lleva además, por ejemplo,
`"hardware_cluster": { "pci": [{ "mapeo": "gpu-ejemplo", "pcie": true }], "usb": [{ "mapeo": "llave-ejemplo" }] }`.

El lote **por filas** ([`lote-por-filas.proxlaunch-lote.json`](ejemplos/lote-por-filas.proxlaunch-lote.json)) usa la clave
`por_filas` con `destino.algoritmo`, `etiquetar`, `vmid_inicial` y una lista `filas`; cada fila tiene `nombre`, `vmid`,
`nodo` (`null` = automático), `origen` (en el ejemplo, el número de fila del CSV del que salió: 2, 4 y 7) y su propia
`config`. Es el resultado de importar filas de [`mvs-mixtas.csv`](ejemplos/mvs-mixtas.csv). Fragmento de una fila de ese
lote (la que instala un ISO de Linux):

```json
{
  "config": {
    "cores": 2,
    "memoria_mib": 4096,
    "origen": "iso",
    "tipo_so": "linux",
    "detalle_origen": {
      "drivers": null,
      "iso": { "nombre": "ubuntu-24.04-server.iso", "volid": null },
      "sin_drivers": false
    }
  },
  "nodo": null,
  "nombre": "ubuntu-01",
  "origen": 4,
  "vmid": null
}
```

(De nuevo, abreviado: la `config` real también trae discos, redes, firmware y demás.)

**Qué NO contiene un lote guardado:** servidor, usuario, token, contraseña, el resumen, los números ya reservados ni el
código del lote.

### Perfiles de máquina (archivo de perfiles)

JSON con la clave `"formato": "proxlaunch.perfiles"`, una lista `perfiles` y `version_formato`. Cada perfil tiene `nombre`
(hasta 60 caracteres), `descripcion` (hasta 200) y su `config` de hardware. Los nombres de almacenamiento y de red se
guardan como **pistas** (`storage_preferido`, `bridge_preferido`, `storage_efi_preferido`): son `null` si al exportar no
marcaste **Incluir los nombres de almacenamiento y red**. Fragmento real de
[`perfiles-ejemplo.proxlaunch-perfiles.json`](ejemplos/perfiles-ejemplo.proxlaunch-perfiles.json) (el primero de los dos
perfiles, un servidor web sencillo):

```json
{
  "app_version": "0.5.0",
  "formato": "proxlaunch.perfiles",
  "perfiles": [
    {
      "config": {
        "cores": 4,
        "sockets": 1,
        "memoria_mib": 4096,
        "firmware": "seabios",
        "origen": "disco_vacio",
        "discos": [{ "bus": "scsi", "storage_preferido": null, "tamano_gib": 50 }],
        "redes": [{ "bridge_preferido": null, "modelo": "virtio", "vlan": null }]
      },
      "descripcion": "Servidor web con 4 núcleos, 4 GiB y 50 GiB de disco.",
      "nombre": "Servidor web de la oficina"
    }
  ],
  "version_formato": 2
}
```

(Abreviado; el segundo perfil del archivo es un escritorio Windows 11 con ISO sugerido `windows-11-es.iso` y las pistas
`local-lvm`, `local` y `vmbr0`.) Para usarlo: **Perfiles > Administrar perfiles… > Importar…** (modo avanzado). Un perfil
importado no crea nada: aporta el hardware que luego eliges en el selector de perfil o en la columna `perfil` de un CSV.

### Perfiles de conexión

Se guardan solo en `perfiles.json` de la carpeta de configuración del usuario, sin secretos. **No hay forma de exportarlos
ni importarlos**; para llevar un servidor a otro equipo se crea de nuevo su perfil en **Conectar con Proxmox**.

### Compatibilidad con versiones anteriores

Los lotes guardados y los archivos de perfiles llevan un número de versión del formato (`version_formato`). Desde ProxLaunch
0.9 la versión más alta es la **6**. **ProxLaunch 0.9.0 abre los archivos de las versiones 0.5, 0.6, 0.7 y 0.8.**

| Archivo | ¿Lo abre 0.9.0? | ¿Lo abre 0.8.0? | ¿Lo abre 0.7.0? | ¿Lo abre 0.6.0? | ¿Lo abre 0.5.1? |
|---|---|---|---|---|---|
| Lote o perfiles de versión **1** o **2** (de 0.5.x o anteriores) | Sí. Las opciones nuevas toman su valor por defecto y se crea **igual que antes**. | Sí. | Sí. | Sí. | Sí. |
| Lote o perfiles de versión **3** (usan alguna opción de la 0.6) | Sí. | Sí. | Sí. | Sí. | **No**: «Este archivo lo creó una versión más nueva de ProxLaunch. Actualiza la aplicación para abrirlo.» |
| Lote de versión **4** (usa **cloud-init** o **Esperar la IP**) | Sí. | Sí. | Sí. | **No**: el mismo mensaje de «versión más nueva». | **No**. |
| Lote de versión **5** (usa la **red del clon** o el **firewall de la máquina**) | Sí. | Sí. | **No**: el mismo mensaje. | **No**. | **No**. |
| Lote de versión **6** (usa **hardware del clúster**, **MAC conservada** o **más de una imagen** al importar desde libvirt) | Sí. | **No**: el mismo mensaje. | **No**. | **No**. | **No**. |
| Perfiles de máquina | Sí (los perfiles **no guardan** cloud-init, esperar la IP, red del clon, firewall, mapeos, MAC ni imágenes, así que **no suben** de versión). | Sí. | Sí. | Sí. | Según su versión (ver arriba). |
| CSV de 0.5.1 a 0.8 (sin las columnas nuevas) | Sí, se lee igual que antes. | — | — | — | — |
| CSV con columnas de cloud-init o `esperar_ip` | Sí. | Sí. | Sí. | Lo abre, pero **ignora** las columnas que no conoce con un aviso (las de cloud-init **no se aplican**). | Igual. |
| CSV con `reescribir_red`, `cortafuegos`, `grupo_seguridad`, `politica_entrada` o `politica_salida` | Sí. | Sí. | Lo abre, pero **ignora** esas columnas con un aviso: **no se aplica el firewall ni la red del clon**. | Igual. | Igual. |
| CSV con `mapeo_pci` o `mapeo_usb` | Sí. | Lo abre, pero **ignora** esas columnas con un aviso: **no se asignan las tarjetas ni los USB**. | Igual. | Igual. | Igual. |

- **Cuándo se escribe la versión 6.** ProxLaunch 0.9 escribe un **lote** en versión 6 **solo si usa** tarjetas PCI o dispositivos
  USB del clúster, una **MAC conservada** o **más de una imagen** de disco al importar desde libvirt (en el lote o en alguna
  fila). Si no usa nada de esto lo escribe **como lo hacía la 0.8** (versión 1 a 5) y las versiones anteriores lo siguen
  abriendo. Una **CPU personalizada** (`custom-…`) y los valores de **ARM64** no suben el formato: son textos que ya existían.
  Un archivo con datos fuera de rango (por ejemplo, 17 tarjetas PCI o una MAC mal escrita) se marca como no válido y nombra el
  campo (`…hardware_cluster.pci[0].mapeo`) sin ejecutar nada. **Nunca se guardan** el XML de libvirt, su contenido ni su ruta.
- **Cuándo se escribe la versión 5.** ProxLaunch 0.8 escribe un **lote** en versión 5 **solo si usa la red del clon
  personalizada o el firewall de la máquina** (activado o con algo distinto del valor por defecto, en el lote o en alguna
  fila). Si no usa nada de la 0.8, lo escribe en la versión que le tocaba antes (1 a 4) y las versiones anteriores lo siguen
  abriendo. Un firewall o una red del clon **con los valores por defecto** no se escriben ni suben el formato. Al abrir un
  v5 con un valor fuera de rango (por ejemplo, una VLAN de 5000), ProxLaunch marca el archivo como no válido y nombra el
  campo (`…red_clon.tarjetas[0].vlan`) sin ejecutar nada.
- **Cuándo se escribe la versión 4.** ProxLaunch 0.7 y 0.8 escriben un **lote** en versión 4 **solo si usa cloud-init o Esperar la
  IP** (con la casilla marcada). Si no usa ninguna, lo escribe en la versión más baja posible (1, 2 o 3), igual que antes, y
  0.6.0 lo sigue abriendo. Un plazo cambiado con **Esperar la IP** desmarcada no se escribe y no sube el formato.
- **Cuándo se escribe la versión 3.** ProxLaunch 0.6, 0.7 y 0.8 escriben un lote o un perfil en versión 3 **solo si usa alguna
  opción de la 0.6** (por ejemplo, un lote con **Encender al terminar**, notas propias, etiquetas, pool, protección, MTU o
  límite; o un perfil con **Arrancar con el servidor** o con MTU o límite en alguna tarjeta). Si no usa ninguna, lo escribe en
  la versión más baja posible (1 o 2), igual que antes, y 0.5.1 lo sigue abriendo. Los perfiles de fábrica no cambian.
- **La contraseña de cloud-init nunca viaja en el archivo.** Un lote de versión 4 que la usaba solo guarda una marca de «tenía
  contraseña» y, al abrirlo, ProxLaunch pide escribirla de nuevo.
- **La casilla «Añadir notas de origen».** Viene marcada por defecto, pero **por sí sola no sube el formato**: se guarda en el
  archivo, y un lote que solo la usa sigue siendo de versión 1 o 2. 0.5.1 lo abre y, al no conocer ese dato, lo ignora y
  muestra el aviso de campos desconocidos («Se ignoró 1 campo que ProxLaunch no conoce.»).
- **Abrir un archivo antiguo no lo modifica.** Los archivos de terceros solo se leen. Si lo vuelves a guardar con 0.9, se
  escribe con la versión que le corresponda según lo que use. Esto vale también para un perfil o un lote hecho para x86 que
  abres con un servidor ARM64: los valores se adaptan **en pantalla**, pero el archivo no cambia hasta que lo guardes.
- **Un archivo de una versión futura** (más de 6) se rechaza con el mismo mensaje de «versión más nueva».
- **Perfiles exportados** con alguna opción de la 0.6 (versión 3) tampoco se pueden importar en 0.5.1; los demás sí.

---

## Solución de problemas

### Mensajes de error frecuentes

Los textos de la columna «Mensaje» son los que muestra ProxLaunch. El mensaje original de Proxmox está en «Ver detalles
técnicos». Los errores de creación salen en el panel [Progreso](#los-resultados-posibles) (captura 19); los de archivos y CSV,
junto al campo o en la vista previa (captura 58).

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Las credenciales no son válidas. Revisa el usuario, el token o la contraseña. | Proxmox rechazó la entrada. Por seguridad no dice si falló el usuario o la contraseña. | Revisa mayúsculas, el realm y que el token esté completo. |
| No se pudo contactar con el servidor (192.0.2.10:8006) | No hubo respuesta a tiempo (10 s por servidor). | Revisa la IP, el puerto, tu red o VPN. Prueba con otro servidor del perfil. |
| No se pudo contactar con ninguno de los servidores del perfil: … | Ninguno responde. Cada línea dice el motivo. | Revisa red y VPN; pregunta si el servidor está encendido. |
| El certificado del servidor cambió… | La huella ya no coincide con la guardada. | Ver [Si aparece «El certificado del servidor cambió»](#si-aparece-el-certificado-del-servidor-cambió). |
| Primero hay que confiar en el certificado del servidor (…). | Intentaste conectar sin aceptar la huella. | Vuelve a **Probar y conectar** y acepta la huella si coincide. |
| El token debe tener el formato usuario@realm!nombre=secreto. | El token está incompleto o tiene espacios. | Pégalo completo, sin espacios ni saltos de línea. |
| Escribe solo el nombre o la IP del servidor. | El servidor tiene un formato no válido. | Usa solo una IP o un nombre. |
| El código no es correcto o ya venció. … | Código de 2FA incorrecto o caducado. | Espera al siguiente código; revisa la hora de tu equipo. |
| Este usuario exige un método de segundo factor que ProxLaunch no admite. Usa un API Token. | El usuario usa llaves de seguridad u otro método no admitido. | Conecta con un API Token. |
| Tu sesión expiró. Vuelve a iniciar sesión. | La sesión caducó (por ejemplo, tras suspender el equipo). | Se abre la ventana de conexión; entra de nuevo. **No pierdes lo escrito.** |
| Este servidor usa Proxmox 8.2. ProxLaunch necesita la versión 8.4 o posterior. Actualiza el servidor (las versiones 8.0 a 8.3 ya no se admiten) y vuelve a conectar. | Versión no compatible (el número es el de tu servidor). Desde la 0.9 la mínima es la 8.4. | Pide actualizar Proxmox o usa otro servidor. |
| La rama 8 de Proxmox ya no recibe actualizaciones de seguridad desde agosto de 2026. ProxLaunch sigue funcionando con la 8.4, pero conviene actualizar a la versión 9. | Aviso (una vez por conexión) con Proxmox 8.4. No impide nada. | Planifica actualizar a Proxmox 9. |
| La versión forzada 8.2 ya no se admite; uso «Detectar» en su lugar. | Tu configuración guardaba una versión forzada anterior a la 8.4. | Nada: ya se usa **Detectada**. |
| Tu usuario no tiene permiso para realizar esta acción. Falta VM.Allocate en /vms/100. … | Falta un permiso (el mensaje dice cuál y dónde). | Pídelo a tu administrador ([Permisos](#permisos-que-hacen-falta)). |
| El número 100 ya lo usa otra máquina. Prueba con 101 | El VMID está ocupado. | Usa el sugerido o escribe otro. |
| El número 100 ya se usó antes en el clúster y Proxmox no deja repetirlo. Prueba con 101 | Proxmox 9.3 apunta cada número usado (incluso de máquinas ya borradas) y, si el clúster lo exige, no permite reutilizarlo. En un lote: «…ya se usó antes en el clúster y no se puede repetir. Esta máquina no se creó.» | Escribe otro número o usa el sugerido. |
| El número 90 es menor que el mínimo que permite el clúster (100). Elige uno mayor o igual. / El número 100000 no es menor que el máximo que fija el clúster (99999). Elige uno más bajo. | El administrador fijó en Proxmox 9.3 un rango de números para el clúster y el tuyo queda fuera. | Elige un número dentro del rango. En un lote, ProxLaunch lo dice así: «No hay N números libres dentro del rango que permite el clúster (100 a 999). Elige otro número inicial, pon menos máquinas o pide a tu administrador que amplíe el rango.» |
| No quedan números de máquina libres en el rango del clúster (100 a 999). Pide a tu administrador que lo amplíe. | Se acabaron los números del rango (Proxmox 9.3). La conexión sigue funcionando; solo falla el número automático. | Pide ampliar el rango o escribe un número libre. |
| Proxmox no pudo anotar el número 100 como usado en el clúster y no creó la máquina. Vuelve a intentarlo; si se repite, avisa a tu administrador. | Proxmox 9.3 no consiguió registrar el número y por eso no creó la máquina (no queda nada a medias). | Vuelve a pulsar **Crear**; si se repite, avisa al administrador. |
| El servidor «pve2» tiene Proxmox 9.1 y para conservar la identidad de la máquina necesita 9.2 o posterior. Actualiza ese servidor primero o elige otro. | Para conservar la identidad de la máquina (por ejemplo, al clonar en otro nodo) ese nodo tiene una versión de Proxmox demasiado antigua. | Actualiza el nodo de destino o elige otro. |
| Las credenciales no son válidas… Si el token es correcto, puede que haya caducado: la política de tokens del clúster puede limitar su vida. Pide a tu administrador uno nuevo. | La política de tokens del clúster puede limitar cuánto dura un API Token; el tuyo pudo caducar (también a mitad de una sesión). | Pide un token nuevo (ver [Cómo se prepara un API Token](#cómo-se-prepara-pasos-para-el-administrador)). |
| El certificado del servidor cambió. Podría ser un cambio legítimo (renovación del certificado, o renovación o rotación de la CA del clúster con «pvecm ca rotate») o un intento de suplantación. Verifica con tu administrador y, antes de aceptar, compara la huella SHA-256 con la que muestra «pvenode cert info» en el nodo. | La huella ya no coincide. Una renovación o rotación de la CA del clúster reemite los certificados de todos los nodos. | Ver [Si aparece «El certificado del servidor cambió»](#si-aparece-el-certificado-del-servidor-cambió). |
| El almacenamiento «zfs-datos» no tiene activada la opción sparse: los discos que se crearán en él… reservarán todo su tamaño en ZFS (refreservation). … | Aviso V-T01 (o V-T02 «No se ha podido leer si «x» tiene sparse…»): los discos nacerán gruesos. | Marca la casilla si lo aceptas o pide al administrador `pvesm set zfs-datos --sparse 1`. Ver [Discos thin y gruesos](#discos-thin-y-gruesos). |
| Los discos que reservan espacio cambiaron: revisa el resumen y vuelve a pulsar Crear. | Entre el resumen y **Crear**, el almacenamiento cambió su opción `sparse` (o el lote cambió). No se creó nada. | Revisa el resumen, vuelve a marcar la casilla si hace falta y pulsa **Crear**. |
| No hay espacio suficiente en «local-lvm» para crear el disco. Libera espacio o elige otro almacenamiento. | El almacenamiento se llenó. | Reduce el tamaño, elige otro almacenamiento o libera espacio. |
| El disco pide 200 GiB y «local-lvm» solo tiene 150 GiB libres. | Antes de enviar, ProxLaunch ve que no cabe. | Reduce el tamaño o cambia de almacenamiento. |
| Ningún nodo tiene N GiB libres en un almacenamiento para discos… | En Automático ningún nodo tiene sitio. | Reduce los discos o libera espacio. |
| El nodo pve2 no está disponible | El nodo elegido cayó antes de enviar. No se creó nada. | Elige otro nodo o pulsa **Actualizar**. |
| «x» ya no existe en el nodo. Actualiza y elige de nuevo. | Un almacenamiento o red desapareció. | Pulsa **Actualizar** y vuelve a elegir. |
| Este servidor no tiene almacenamiento para discos de máquinas virtuales | No hay dónde guardar discos. | Marca **Sin disco** o pide que habiliten un almacenamiento. |
| Proxmox no entendió el valor de … / Proxmox rechazó el valor de … | Proxmox no aceptó un parámetro. | Corrige el campo indicado o copia los **detalles técnicos** para tu administrador. |
| Proxmox no devolvió el identificador de la tarea | La respuesta llegó sin UPID. | Pulsa **Actualizar** y comprueba en Proxmox si la máquina existe antes de repetir. |
| Proxmox dijo que la tarea terminó, pero la máquina N no aparece en el nodo X. | Raro: terminó, pero la máquina no se ve. | Revisa en Proxmox y en los detalles técnicos. |
| Proxmox respondió con un error que no conocemos | Un error que ProxLaunch no sabe traducir. | Abre **Ver detalles técnicos**, copia el texto y compártelo con tu administrador. |
| No se pudo leer el nodo X: aparece como «Sin conexión». | Falló la lectura de un nodo; los demás siguen. | Pulsa **Reintentar** (junto a **Actualizar**). |
| No hay un llavero disponible en este equipo; las credenciales no se guardarán | Marcaste «Recordar credenciales» pero no hay llavero. | La conexión continúa; tendrás que escribir el secreto cada vez. |

#### Mensajes de archivos, perfiles y CSV

En todos, **tu archivo original no se modifica** y, si falla al abrir o importar, el formulario queda como estaba.

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| No se pudo leer el archivo. Si está abierto en otro programa (como Excel), ciérralo o guarda una copia. | El archivo no existe, no tienes permiso o otro programa lo tiene bloqueado. | Cierra Excel u otro programa, o trabaja con una copia. Revisa la ruta y los permisos. |
| No se puede abrir este archivo: es demasiado grande (límite 1 MiB). / …no es un archivo normal. / …tiene demasiados elementos (máximo 100). | Superó el tamaño permitido o trae más de 100 perfiles. | Divide el contenido en varios archivos. |
| Este archivo no es un archivo de ProxLaunch del tipo que buscas. | Elegiste un archivo de otro tipo (por ejemplo, un lote donde se esperaban perfiles). | Usa la opción que corresponde: perfiles en **Administrar perfiles… > Importar…**, lotes en **Lote > Abrir lote…**, CSV en **Lote > Importar desde CSV…**. |
| Este archivo lo creó una versión más nueva de ProxLaunch. Actualiza la aplicación para abrirlo. | El formato es más nuevo que esta versión. | Actualiza ProxLaunch. |
| El archivo está dañado o tiene datos no válidos: … | Falta un dato, tiene un valor que no corresponde o no es JSON válido. Se muestran hasta 10 campos y «y N más». | Corrige esos campos o vuelve a guardar el archivo desde ProxLaunch. |
| El archivo tiene 130 filas; el máximo por lote es 100. Divide el archivo en partes. | El CSV supera los límites (filas, columnas o celdas). | Divide el CSV en archivos de hasta 100 filas, 70 columnas y 256 caracteres por celda (8192 en `notas`). |
| No pude leer el archivo CSV (fila 12). Guárdalo como «CSV UTF-8» desde Excel. / Hay unas comillas sin cerrar en la fila 12… | Caracteres ilegibles o comillas sin cerrar. | En Excel: **Guardar como > CSV UTF-8**. Revisa la fila indicada. |
| El archivo no tiene máquinas. | El CSV solo tiene encabezado. | Añade filas. |
| Falta la columna «nombre». Columnas reconocidas: … / La columna «cpu» aparece dos veces. / Hay datos en columnas que no tienen encabezado (columnas 7). | El encabezado no sirve. | Añade o renombra `nombre`, quita las repetidas o ponle encabezado a la columna con datos. Ver [Columnas](#columnas-del-csv). |
| «abc» no es un número. Escribe, por ejemplo, 4 GiB. (y variantes) | Una celda no se puede leer como número o unidad. | Corrígela. Ver [Unidades y números](#unidades-y-números). |
| ¿Quisiste decir mil o uno? Escribe 1000 o 1. | Número con separador de miles (`1.000`). | Escríbelo sin separador. |
| No existe el perfil «x». Perfiles disponibles: … / Hay más de un perfil llamado «x». Escribe el nombre exacto. | La columna `perfil` nombra uno que no existe o está repetido. | Escribe el nombre como está en la lista o su id (`fabrica.servidor-mediano`). |
| Las filas 3, 9 tienen el mismo nombre «web-01». / …el mismo número de máquina «150». | Nombres o números repetidos entre filas. | Cambia uno; ambas filas quedan con error hasta entonces. |
| Fila 5: «pve2» está sin conexión. / El nodo no existe en este servidor. / Ningún nodo del servidor puede alojar esta máquina. | La fila nombra un nodo, almacenamiento o red que este servidor no tiene. | Corrige la celda o déjala vacía. |
| No se pudo guardar el archivo: … No se cambió nada. | No se pudo escribir (sin espacio, sin permiso, abierto en otro programa, ruta larga…). El anterior sigue intacto. | Libera espacio, elige otra carpeta o cierra el programa que lo tiene abierto. |
| No se guardó: el campo «…» parece contener una credencial (usuario@realm!token). Bórrala y vuelve a guardar. | Un texto tiene la forma de un API Token. | Borra ese texto y guarda de nuevo. |
| Los perfiles de fábrica no se pueden cambiar. Duplícalo para hacer tu propia versión. | Intentaste modificar un perfil de fábrica. | Usa **Duplicar…**. |
| Tus perfiles se crearon con una versión más nueva de ProxLaunch; no se pueden modificar. | Tu `perfiles_maquina.json` es de una versión más nueva. | Actualiza ProxLaunch. |
| Este lote no encaja en este servidor: … | El lote nombra un almacenamiento, red o nodo que este servidor no tiene. | Ver [Si el lote «no encaja»](#si-el-lote-no-encaja-en-este-servidor). |
| Escribe un nombre de 1 a 60 caracteres. / Ya existe un perfil con ese nombre. / Llegaste al máximo de 100 perfiles. Elimina alguno para crear otro. / Parece un token de acceso. No lo escribas aquí. | El nombre del perfil o del lote no es válido. | Elige otro nombre o elimina un perfil que no uses. |

También verás avisos (⚠) que no impiden seguir: «Se ignoró 1 campo que ProxLaunch no conoce.», «El archivo traía datos que
parecen una credencial. No se usaron. Si eran reales, cámbialas.», «En la columna «memoria» había números sin unidad: se
entendieron como GiB.» y «En la columna «disco», «GB» se tomó como GiB (1 GB = 1024 MiB).»

#### Mensajes de las opciones de la máquina

Los textos entre «x» o «N» cambian en cada caso. Los privilegios y las rutas se explican en
[Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol).

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| «Encender al terminar» no está disponible: tu usuario no tiene el privilegio VM.PowerMgmt en «/vms». Pídeselo a tu administrador. | Falta el privilegio opcional para encender. La casilla queda desactivada. | Pide `VM.PowerMgmt` en `/vms`, o deja la casilla y enciende la máquina desde Proxmox. |
| Se creó, pero no se pudo encender. Enciéndela desde Proxmox si la necesitas. | La máquina existe, pero falló la orden de encendido. | Enciéndela desde Proxmox. No hay nada que deshacer. |
| No se encendió: quedaron ajustes por aplicar o su creación se confirmó después (al comprobarla). … | No se encendió por prudencia. | Revisa la máquina y, si hace falta, enciéndela desde Proxmox. |
| Se creó, pero falta aplicar el arranque con el servidor / la protección contra borrado. Puedes reintentar los ajustes. | En un clon, el ajuste posterior falló. | Pulsa **Reintentar ajustes**. |
| La etiqueta «x» no es válida: usa minúsculas, números, «_», «-», «+» y «.», sin espacios, y empieza por una letra, un número o «_» (máximo 128 caracteres). | Una etiqueta propia no cumple las reglas. | Corrígela (por ejemplo, `Web` → `web`). |
| La etiqueta «x» está registrada en el centro de datos y tu usuario no puede aplicarla (hace falta Sys.Modify en «/»). … / El centro de datos no deja a tu usuario poner etiquetas (política «none»)… / Tu administrador no ha autorizado la etiqueta «x». … | La política de etiquetas del centro de datos no permite esa etiqueta a tu usuario. No se envía nada. | Pide al administrador que la autorice (ver [Etiquetas](#etiquetas-propias-y-política-del-centro-de-datos)) o quítala. |
| No se pudo leer la política de etiquetas del centro de datos, así que no se pudo comprobar si tus etiquetas están permitidas. … | Aviso: ProxLaunch no pudo leer la política (por ejemplo, falta `Sys.Audit`). No bloquea. | Sigue; si Proxmox rechaza las etiquetas, la máquina no se creará. |
| Las notas ocupan N de los 8192 caracteres que admite Proxmox: queda poco espacio. | Aviso a partir de 7500 caracteres. | Acorta las notas si puedes. |
| Las notas ocupan N caracteres y Proxmox admite 8192: sobran M. Acórtalas. / Las notas superan los 8192 caracteres que admite Proxmox. … | Las notas son demasiado largas. | Acórtalas. |
| Las notas tienen caracteres de control (no imprimibles): se eliminarán al crear. | Aviso: el texto trae caracteres invisibles. | Revísalo; no bloquea. |
| No se añadieron las notas de origen: no se pudo leer la descripción de la plantilla y así no se pisan sus notas. | En un clon, ProxLaunch no pudo leer las notas de la plantilla. | Añade tus notas desde Proxmox si las necesitas. |
| No puedes ver la lista de pools: falta el privilegio Pool.Audit en «/pool». … | Sin `Pool.Audit`, el desplegable **Pool** está desactivado. | Pide `Pool.Audit` en `/pool`. |
| No sabemos si puedes ver la lista de pools … / No se pudo leer la lista de pools del servidor. Inténtalo de nuevo. | No se pudieron comprobar los permisos o falló la lectura. | Reintenta con **Actualizar**. |
| El pool «x» no existe en este servidor. / … no existe en Proxmox. No se creó la máquina. | El pool ya no existe. | Elige otro pool o «Ninguno». |
| Para crear la máquina en el pool «x» falta el privilegio VM.Allocate en «/vms» o en «/pool/x». | No tienes `VM.Allocate` ni en la máquina ni en el pool. | Pide el privilegio en una de las dos rutas. |
| El MTU de la tarjeta N debe ser «Igual al bridge» o un número entre 576 y 65520. / El MTU de la tarjeta N solo se aplica a tarjetas VirtIO. … | MTU fuera de rango o con una tarjeta que no es VirtIO. | Corrige el valor o elige VirtIO. |
| El límite de velocidad de la tarjeta N debe ser un número mayor que 0 y no superior a 1 000 000 000 (en MB/s). | Límite no válido. | Corrígelo o déjalo vacío. |
| «x» está encendida y no se pudo apagar: falta el privilegio VM.PowerMgmt. … / «x» está protegida y no se pudo desproteger: falta el privilegio VM.Config.Options. … | En Deshacer, falta el privilegio para apagar o desproteger esa máquina; se omite. | Apágala o quítale la protección desde Proxmox, o pide el privilegio. |
| No se pudo apagar «x», así que no se eliminó. … / No se pudo quitar la protección de «x», así que no se eliminó. … | Falló un paso previo al borrado. | Hazlo desde Proxmox y vuelve a intentarlo. |

#### Mensajes de cloud-init, esperar la IP y plantillas desde imagen

Los textos entre «x» o «N» cambian en cada caso. ProxLaunch **nunca** repite en un mensaje una contraseña ni el cuerpo de
una clave: solo nombra el número de línea, el campo o el motivo.

**Cloud-init**

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Esta plantilla no tiene unidad cloud-init, así que Proxmox no podría entregar estos datos a la máquina. … | La plantilla no tiene el pequeño disco de cloud-init. El grupo sale desactivado. | Usa una plantilla creada con **Crear plantilla desde imagen cloud** o añade una unidad «CloudInit Drive» a la plantilla en Proxmox (Hardware, Añadir). |
| No se pudo leer la configuración de la plantilla «x», así que no se sabe si tiene unidad cloud-init. … | Aviso: no se pudo comprobar. | Puedes seguir; si la plantilla no tiene unidad, Proxmox no entregará los datos. |
| Eso parece una clave privada. Nunca la pegues aquí: usa solo la clave pública (el archivo que termina en .pub). | Pegaste o elegiste una clave privada. Se borra al instante. | Usa el archivo `.pub`. Si esa clave privada se compartió, considérala comprometida y crea otra con `ssh-keygen`. |
| Línea 2: no empieza por un tipo de clave conocido (por ejemplo ssh-ed25519 o ssh-rsa). / …le falta el cuerpo de la clave. / …el cuerpo de la clave no es válido. / …lleva opciones por delante (command=…, from=…), que no se admiten. | Una línea de claves no es una clave pública. | Corrige esa línea o bórrala. |
| Hay demasiadas claves SSH (máximo 20). / Las claves SSH ocupan demasiado (máximo 8 KiB en total). | Límites de claves. | Quita claves. |
| Ese archivo es demasiado grande para ser una clave pública (máximo 64 KiB). / Ese archivo no es de texto. … / No se pudo leer ese archivo. … | **Añadir archivo .pub…** no pudo usar el archivo. | Elige el archivo `.pub` correcto. |
| Proxmox rechazó una de las claves SSH. Revisa que sean claves públicas completas. | Proxmox no aceptó una clave. | Pega la línea completa de la clave pública. |
| Las dos contraseñas no coinciden. / La contraseña debe tener al menos 8 caracteres. … / La contraseña no puede superar los 128 caracteres. / …saltos de línea ni caracteres de control. | La contraseña no cumple las reglas. | Corrígela. |
| Con Windows, Proxmox guardaría la contraseña sin cifrar; no se permite. | Plantilla de Windows con contraseña. | Quita la contraseña. |
| La contraseña ya no está en memoria; vuelve a escribirla. / La contraseña de cloud-init ya no está en memoria (por seguridad no se guarda). Vuelve a escribirla y reintenta los ajustes. | ProxLaunch ya la olvidó (descartaste el lote, desconectaste…). | Escríbela de nuevo en el formulario. |
| Este lote usaba una contraseña de cloud-init y no se guardó. Vuelve a escribirla antes de crear las máquinas. | Abriste un lote guardado que la tenía. | Escríbela de nuevo. |
| Este CSV contiene contraseñas en texto claro. Bórralo cuando termines; ProxLaunch no las guarda. | Aviso: tu CSV usa la columna `ci_contrasena`. | Guárdalo con cuidado y bórralo al terminar. |
| Se creó, pero falta aplicar la configuración inicial (cloud-init). Puedes reintentar los ajustes. / Se creó y la configuración inicial se aplicó, pero falta poner la contraseña. … | La máquina existe, pero ese último paso falló. | Pulsa **Reintentar ajustes**. |
| Se creó, pero no se pudo guardar la configuración inicial (cloud-init) / la contraseña: a tu usuario le falta el permiso VM.Config.Cloudinit en «/vms/…». La máquina no se encendió. … | Falta un privilegio. | Pídelo a tu administrador y reintenta los ajustes. |
| La IP de la tarjeta de red N no es válida: falta la máscara (por ejemplo 192.168.1.50/24). (y otros motivos: la máscara debe estar entre /8 y /30; cada número debe estar entre 0 y 255; no uses ceros a la izquierda; es una dirección reservada; no es una dirección IPv4) | La IP está mal escrita. | Corrígela. |
| La IP de la tarjeta de red N es la dirección de red o de difusión de su red: elige otra. | Es la primera o la última de la red. | Elige otra. |
| La puerta de enlace de la tarjeta de red N no es válida: no está en la misma red que la IP. (o: es la misma que la IP de la máquina / es la dirección de red o de difusión) / …solo vale con IP fija. | La puerta no corresponde. | Usa una dirección de la misma red, o quita la puerta. |
| La serie de IP de la tarjeta N no cabe: «x» recibiría 192.168.1.255, que … | En un lote, la IP en serie se sale de la red o choca con la puerta. | Baja la cantidad o empieza en otra IP. |
| Las N máquinas del lote tendrían la misma IP en la tarjeta de red N. Marca «Sumar 1 a cada máquina» o usa DHCP. | Una IP fija sin serie en un lote. | Marca la serie o usa DHCP. |
| La IP 192.168.1.50 se repite: la usan «a» y «b». | Dos máquinas del lote con la misma IP. | Cambia una. |
| Los DNS no son válidos: escribe direcciones IP … / Has puesto N servidores DNS; lo habitual es usar hasta tres. / El dominio de búsqueda no es válido: usa un nombre como lab.local, sin espacios. | DNS o dominio mal escritos (o aviso por demasiados DNS). | Corrígelos. |
| La tarjeta de red N no existe: una máquina tiene hasta 32. / La plantilla no tiene la tarjeta de red N. / La tarjeta de red N está repetida. | Una tarjeta que la plantilla no tiene (típico en un lote guardado con otra plantilla). | Cambia la plantilla o quita esa tarjeta. |
| El nodo «x» no tiene ningún almacenamiento con el contenido «Fragmentos» (snippets). Pide al administrador que lo active. | No hay dónde estén los scripts. | Pide que active «Fragmentos» en un almacenamiento. |
| El script «x» no existe en el nodo «y». / Proxmox no encuentra el script «x». … | El script no está en ese nodo. | Déjalo en el almacenamiento de **cada nodo** donde crees máquinas, o elige otro. |
| El script «x» pesa más de 1 MiB, el máximo que admite Proxmox. / Los scripts elegidos suman más de 3 MiB, el máximo que admite Proxmox. | Scripts demasiado grandes. | Usa otros más pequeños. |
| Con «Datos de usuario» elegido, el usuario, las claves y la contraseña de arriba se ignoran: ese script sustituye a los datos que genera Proxmox. | Aviso. | Usa «Datos del proveedor» si quieres mantener el usuario y las claves de arriba. |
| El identificador del script «x» no es válido: usa almacén:snippets/archivo, sin espacios, comas ni «..». | El texto de **Escribir a mano…** no tiene la forma correcta. | Escríbelo como `local:snippets/agente.yaml`. |
| La plantilla «x» ya tiene scripts que ProxLaunch no sabe interpretar: solo se puede dejar «Como la plantilla». | La plantilla trae scripts con un formato que ProxLaunch no entiende. | Déjalos como están. |
| «x» no está disponible: tu usuario no tiene el privilegio … en «/vms». Pídeselo a tu administrador. (con «x» el nombre de la opción: cloud-init, contraseña, DNS y dominio, scripts, esperar la IP o activar el agente) | Falta un privilegio opcional. La opción queda desactivada. | Ver [Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol). |

**Esperar la IP**

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| La IP solo se puede conocer con la máquina encendida: marca «Encender al terminar». | **Esperar la IP** sin **Encender al terminar**. | Marca **Encender al terminar**. |
| El plazo debe ser un número entero de segundos entre 10 y 1800. | Plazo fuera de rango. | Corrígelo. |
| La plantilla no tiene activado el agente invitado, así que no se podrá saber la IP. … / La máquina no tiene activado el agente invitado (casilla «Agente de QEMU»), así que no se podrá saber la IP. | Aviso: sin agente activado no hay IP. | Marca **Activar el agente invitado** o la casilla **Agente de QEMU**. |
| Las imágenes de Ubuntu y Debian no traen el agente invitado instalado: sin él no se podrá saber la IP. Las de Rocky y Alma sí lo traen. | Aviso. | Instálalo dentro de la máquina o usa [un script](#instalar-el-agente-invitado-con-un-script). |
| Con las actualizaciones activadas, el primer arranque puede tardar más que el plazo de 60 s. Sube el plazo o desactiva «Actualizar paquetes». | Aviso: el plazo es corto. | Sube el plazo. |
| La máquina se creó, pero no se pudo conocer su IP. Mira la columna «IP» para ver el motivo. | La máquina existe; falló la IP. | Ver la tabla de [estados de la columna IP](#la-columna-ip-y-sus-estados). |
| El agente invitado no respondió en el plazo. Suele pasar con las imágenes de Ubuntu y Debian, que no traen el agente: … | El agente no está instalado o no arrancó. | Instálalo (`qemu-guest-agent`). |
| La IP que tiene la máquina no coincide con la IP fija que se pidió. | Aviso: la máquina tiene otra IP. | Revisa la red de la máquina. |
| Tu usuario no puede preguntar a la máquina por su IP: falta el permiso VM.Monitor (Proxmox 8) o VM.GuestAgent.Audit (Proxmox 9) … | Falta el privilegio del agente. | Pídelo a tu administrador. |

**Crear una plantilla desde una imagen cloud**

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Ningún almacenamiento de este nodo admite el contenido «Importar». … / El almacenamiento elegido para la imagen no admite el contenido «Importar» en este nodo. | No hay almacenamiento con «Importar». | Pide que lo activen (tipo directorio, NFS o CIFS). |
| El archivo debe terminar en .qcow2, .img, .raw o .vmdk. Otros formatos (ISO, OVA, ZIP…) no se pueden importar como disco. | Extensión no admitida. | Convierte la imagen. |
| El archivo «.img» no es una imagen qcow2 ni un disco en bruto: no se renombra a ciegas. Conviértelo antes a qcow2. / El contenido del archivo no corresponde a su extensión. … | El contenido no es lo que dice la extensión. | Conviértelo o renómbralo al formato correcto. |
| Con una dirección http:// o sin verificar los certificados nada garantiza que el archivo no fue alterado por el camino, así que hace falta la suma de verificación SHA-256 o SHA-512. … | Falta la suma obligatoria. | Copia la suma de la web de la distribución (por ejemplo, de `SHA256SUMS`). |
| La suma SHA-1 es débil: no protege bien contra un archivo manipulado. Mejor usa SHA-256 o SHA-512. | Aviso (MD5 o SHA-1 con descarga sin garantías). | Usa SHA-256. |
| Para un archivo de tu equipo solo se admite la suma SHA-256 (64 caracteres). / La suma de verificación no tiene un formato válido: solo números y letras de la A a la F, con la longitud de su algoritmo (64 caracteres para SHA-256). | La suma está mal. | Pega **solo** el código, sin el nombre del archivo. |
| La suma no coincide: la descarga no es la esperada. Esperada «…», obtenida «…». No se usó el archivo. | El archivo no es el que dice la distribución (dañado o manipulado). | No lo uses; descárgalo otra vez o revisa la suma. |
| Proxmox no aceptó el archivo porque su formato no coincide con la extensión. … | Proxmox rechazó la imagen. | Elige una imagen `.qcow2` o `.raw`, o impórtala a mano. |
| Ya hay un archivo con ese nombre en el servidor. Elige si usar el que ya está o reemplazarlo. | Nombre repetido. | Elige **Usar la que ya está** o **Reemplazarla por la nueva**. |
| Marca la casilla de que entiendes que la plantilla no se puede deshacer. | Falta confirmar. | Marca la casilla. |
| El nombre de la plantilla no es válido: usa letras sin acentos, números y guiones (sin espacios ni guiones al principio o al final), hasta 63 caracteres. | Nombre mal escrito. | Corrígelo. |
| El almacenamiento «x» no guarda discos de máquinas en el nodo «y». Elige otro. | Destino no válido. | Elige otro almacenamiento. |
| Una de las opciones marcadas necesita el permiso X en «Y», que tu usuario no tiene. … | Falta un privilegio. | Desmarca esa opción o pídelo. |
| Aquí no hay campo de contraseña a propósito… / Una plantilla nunca lleva contraseña: se copiaría a todas las máquinas. / Los scripts (snippets) se eligen al clonar, no en la plantilla. / En la plantilla solo se puede configurar la primera tarjeta de red y por DHCP. La IP fija se elige al clonar. | Lo que el asistente no deja guardar en la plantilla. | Hazlo al clonar. |
| No se puede convertir en plantilla una máquina encendida. Apágala y reintenta. / …con instantáneas (snapshots). Bórralas en Proxmox y reintenta. / La máquina está bloqueada por otra tarea de Proxmox (…). Espera a que termine y reintenta. | No se pudo convertir. | Haz lo que dice el mensaje y pulsa **Reintentar la conversión**. |
| No sabemos cómo terminó el paso «x» (se perdió la conexión o se dejó de esperar). Pulsa «Comprobar ahora» … | Quedó en duda. | **Comprobar ahora**. |
| La imagen se quedó en el almacenamiento de importación. ProxLaunch no la borra: … | Aviso: la imagen sigue en el servidor. | Pide al administrador que la elimine si ya no la necesitas. |
| La máquina del intento anterior («x», VMID N) sigue en Proxmox. ProxLaunch no la borra: si no la quieres, bórrala a mano desde Proxmox. | Reintentaste con otro número y quedó la anterior. | Bórrala desde Proxmox si no la quieres. |
| Se borró la máquina a medio crear. Puedes reintentar la creación (con otro VMID si quieres). / Se pidió borrar la máquina a medio crear, pero se dejó de esperar: la tarea sigue en Proxmox. Comprueba allí si se borró. | Resultado de **Borrar la máquina a medio crear…**. | Reintenta, o comprueba en Proxmox. |
| No se amplió el disco: el tamaño pedido no supera el de la imagen (el disco solo puede crecer). / …no pudimos comprobar que tengas el permiso VM.Config.Disk. Amplíalo en Proxmox si lo necesitas. | Aviso del paso 3. | Amplía el disco en Proxmox si lo necesitas. |
| El almacenamiento de destino es de tipo LVM grueso: las copias de esta plantilla solo podrán ser clones completos (no enlazados). | Aviso. | Nada; solo afecta al modo de clonar. |

#### Mensajes de redes virtuales, red del clon, firewall y lotes en el servidor

Los textos entre «x» o «N» cambian en cada caso. Los avisos de validación (⚠) no impiden crear; los errores sí.

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Proxmox no te deja usar la red «x»: a tu usuario le falta el permiso SDN.Use en /sdn/zones/z/x. … (y variantes con «conectar la tarjeta netN», «clonar» o «cambiar la tarjeta netN») | Falta `SDN.Use` sobre una VNet. | Ver [Redes virtuales](#redes-virtuales-sdn). Pide el permiso o elige otra red. |
| No ves ninguna red virtual. Puede que no haya ninguna o que tu usuario no tenga permiso para usarlas. … | Aviso: la lista no trae VNets. | Pide `SDN.Use` en la zona o VNet y que apliquen la configuración de SDN. |
| La red virtual «x» no admite VLAN en la tarjeta (no es «vlanaware»). … | Pusiste VLAN en una VNet que no la admite. | Quita la VLAN o cambia de red. |
| La red virtual «x» no existe en el servidor N. Elige una red que exista en todos los servidores del lote. | La VNet no está en todos los nodos del lote. | Elige otra o limita los nodos. |
| La red virtual no tiene direcciones libres. Pide al administrador que amplíe el rango o elige otra red. | La VNet se quedó sin IP. | Pide ampliar el rango. |
| El grupo de seguridad «x» ya no existe en el servidor, así que no se aplicó la regla. La máquina no se encendió. … | El grupo desapareció tras crear. | Elige otro grupo y **Reintentar ajustes**. |
| Se creó, pero no se pudo aplicar la red / las opciones del firewall / la regla del grupo de seguridad: a tu usuario le falta el permiso … La máquina no se encendió. … | Falta un privilegio en un paso posterior al clon. | Pídelo y **Reintentar ajustes**. |
| Se creó, pero falta aplicar la red de la copia / las opciones del firewall / la regla del grupo de seguridad. Puedes reintentar los ajustes. | La máquina existe, pero ese último paso falló. | **Reintentar ajustes**. |
| No se cambió la red de la copia: … (la tarjeta ya estaba ocupada / su configuración cambió mientras la preparaba) | ProxLaunch **no pisó nada** porque la copia no era la que esperaba. | Revisa y **Reintentar ajustes**. |
| No se encendió: la tarjeta N de la plantilla no tiene firewall. Revísala en Proxmox y enciéndela a mano. | Una tarjeta ilegible no se pudo proteger. | Ponle `firewall=1` en Proxmox y enciende la máquina. |
| Con el firewall activo, la entrada en Bloquear y ningún grupo, la máquina no aceptaría ninguna conexión por la red. … | Máquina aislada. | Ver [Firewall de la máquina](#avisos-y-errores-que-verás). |
| El firewall general de Proxmox … está apagado: las reglas de esta máquina se guardan pero no se aplican. … | Aviso. | Lo enciende el administrador. |
| Has indicado un grupo o una política de firewall pero el firewall no está activado en esta fila. Pon «cortafuegos = sí» o quita esos valores. | Fila de CSV incoherente. | Corrígela. |
| «reescribir_red» solo vale en filas que clonan una plantilla. | `reescribir_red` = `si` en una fila que no clona. | Pon `origen` = `clonar` o quítala. |
| La política debe ser «Bloquear» o «Permitir». | Valor no válido en `politica_entrada` / `politica_salida`. | Usa `bloquear` o `permitir`. |
| Esto no está disponible en la versión N de Proxmox. | La función necesita otra versión. | Actualiza Proxmox. |
| No ves ninguna máquina en este servidor. … permiso «VM.Audit». | **Lotes en el servidor** sin `VM.Audit`. | Pídelo. |
| El código «x» no es de ProxLaunch (debería ser de 8 caracteres como «ab12cd34»). No se puede deshacer desde aquí. | La etiqueta `lote-…` no tiene un código de ProxLaunch. | Bórralo desde Proxmox. |
| Le falta la etiqueta «x». … / No tiene la nota «Creada con ProxLaunch» de este lote… / Su nota dice que es del lote x. / Es una plantilla… | La máquina no pasa el [doble control](#deshacer-un-lote-del-servidor-doble-control). | Si de verdad es tuya, bórrala desde Proxmox. |
| Este lote sigue abierto en esta sesión. Usa Lote > Deshacer para no borrar dos veces. | El lote está abierto en la ventana principal. | Usa **Lote > Deshacer**. |
| Se pueden borrar como máximo 100 máquinas a la vez. Desmarca algunas y repite el proceso. | Más de 100 marcadas. | Desmarca y repite. |
| Se están borrando máquinas. Detén el borrado y espera a que termine antes de cerrar esta ventana. | Cerraste durante el borrado. | **Detener el borrado** y espera. |
| Faltan máquinas por leer. Pulsa «Comprobar» para leerlas de nuevo. / Lectura cancelada. Pulsa «Comprobar» para volver a leer. | La lectura del lote no terminó. | **Comprobar**. |

#### Mensajes del origen del sistema operativo

Los puntos suspensivos (…) son datos que cambian en cada caso.

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| Para importar discos, pide a tu administrador que active el contenido «Import» en un almacenamiento de tipo directorio, NFS o CIFS. | No hay almacenamiento con contenido «Import». | Pide al administrador que lo active. Puedes copiar el texto desde **Qué puedo hacer en este servidor**. |
| Falta el permiso Sys.AccessNetwork en el nodo «…» para descargar desde una dirección web. … | Tu cuenta no puede hacer que el servidor descargue de Internet. | Pide el permiso o usa **Subir desde mi equipo…**. |
| Falta el permiso … en «…» para …. | Falta un privilegio del rol en esa ruta. | Ver [Permisos](#permisos-que-hacen-falta). |
| Para guardar el disco importado necesitas el permiso Datastore.AllocateSpace en «…». | La cuenta no puede crear discos allí. | Pide el permiso o elige otro almacenamiento. |
| No puedes ver los archivos de «…»: falta el permiso Datastore.Audit o Datastore.AllocateSpace. | El catálogo de ese almacenamiento no se puede leer. | Pide el permiso o elige otro almacenamiento. |
| El almacenamiento «…» que usabas en este servidor ya no está disponible o ya no admite …. Elige otro. | El recordado desapareció. | **Elegir otro** o **Dejar de recordar**. |
| Ningún almacenamiento activo de este servidor guarda …. | No hay dónde guardar ese contenido. | Pide al administrador que lo active. |
| Ya existe un archivo llamado «…» en «…». ProxLaunch no lo sobrescribe: usa el que ya está o elige otro nombre. | Ya hay un archivo con ese nombre. | **Usar el existente** o **Cambiar el nombre**. |
| El archivo pesa … y «…» solo tiene … libres. | No cabe en el almacenamiento. | Libera espacio o elige otro. |
| El nodo «…» tiene poco espacio temporal (… libres) para recibir un archivo de …. La subida podría fallar. | Poco espacio en la raíz del nodo. | Marca **Entiendo que la subida puede fallar** solo si aceptas el riesgo; mejor pide liberar espacio. |
| Hay una transferencia en curso. Espera a que termine o cancélala. | Solo se hace una a la vez. | Espera o cancela la actual. |
| El archivo cambió mientras se subía. Vuelve a intentarlo. | El archivo de tu equipo se modificó. | Súbelo de nuevo sin tocarlo. |
| Se cortó la conexión mientras se subía el archivo. | La subida se interrumpió. | **Reintentar** y comprueba en el catálogo que no quedó un archivo a medias. |
| El archivo llegó dañado: la huella no coincide. No quedó guardado. | La huella SHA-256 no es la del archivo. | Vuelve a subirlo. |
| El servidor dice que terminó, pero el archivo no coincide con el que enviaste. No lo uses. | Falló la verificación final. | No lo uses: pide que lo borren y súbelo otra vez. |
| El servidor no pudo descargar … desde …: …. Prueba a descargarlo en tu equipo y subirlo. | La descarga falló (red, dirección, huella…). | Revisa la dirección y la huella, o súbelo desde tu equipo. |
| Este disco depende de otro archivo (un disco base). Conviértelo a un qcow2 independiente antes de subirlo. (también: cifrado, varios archivos, OVA, versión no compatible, incompleto) | El disco no se puede importar tal cual. | Conviértelo como dice el mensaje. |
| Importar desde una ruta del servidor exige ser administrador (root). Sube el archivo desde tu equipo. | Escribiste una ruta del servidor como fuente. | Usa **Subir desde mi equipo…** o elige del catálogo. |
| Aquí va el nombre de un archivo del servidor, no una dirección web. Para descargar usa «Descargar en el servidor». | Escribiste una URL en `fuente`. | Escribe solo el nombre del archivo. |
| … «…» ya no está en el servidor. Elige otra. | El ISO, disco o plantilla desapareció entre el resumen y la creación. | Elige otra fuente. |
| No encuentro «…» en «…». Disponibles: …. | La fuente nombrada no está en ese nodo. | Elige una de las disponibles. |
| No veo ninguna plantilla con tu cuenta. Pide el permiso VM.Audit o crea la plantilla en Proxmox (clic derecho en la máquina → Convertir en plantilla). | No hay plantillas visibles. | Pide el permiso o crea una plantilla. |
| No se puede clonar así: …. | Proxmox no permite esa copia (plantilla bloqueada, ya no es plantilla, sin soporte, TPM con la plantilla encendida…). | Lee el motivo; por ejemplo, usa «Copia independiente». |
| La máquina «…» se clonó, pero no se pudo …. Puedes reintentar los ajustes o deshacer. | La copia existe, pero un ajuste falló. | **Reintentar ajustes** o **Deshacer…**. |
| Se usará el CD de drivers «…», que no es la versión que conoce ProxLaunch. … | Aviso: no es virtio-win 0.1.302. No impide crear. | Comprueba el origen del ISO. |

#### Mensajes de libvirt, hardware del clúster, CPU personalizadas y ARM64

Los puntos suspensivos (…) son datos que cambian en cada caso. Los avisos no impiden crear; los errores sí.

| Mensaje | Qué significa | Qué hacer |
|---|---|---|
| El archivo es demasiado grande para ser la descripción de una máquina (…). El límite es de 4 MiB. ¿Es el archivo correcto? | Elegiste un archivo que no es un XML de máquina. | Elige el XML que genera `virsh dumpxml`. |
| El archivo contiene instrucciones que ProxLaunch no acepta por seguridad (DOCTYPE o ENTITY). … | El XML trae instrucciones que un XML de libvirt normal no tiene. | Genera el XML de nuevo con `virsh dumpxml`. |
| No pude leer el archivo como la descripción de una máquina de libvirt (…). Genera uno nuevo con «virsh dumpxml --inactive nombre > maquina.xml». | El archivo está mal formado, incompleto o no es de libvirt. | Genéralo de nuevo. |
| Esta máquina no es de tipo KVM (…); ProxLaunch solo sabe traer máquinas KVM. | Es otro tipo de virtualización (Xen, LXC…). | No se puede traer con ProxLaunch. |
| La máquina es … pero el servidor … es …. Elige un servidor del mismo tipo. | Arquitecturas distintas (por ejemplo, una máquina ARM64 y un servidor x86). | Elige otro **Servidor de destino**. |
| Elige la imagen del disco «…» (o márcalo «Crear vacío» o «No migrar»). El disco del sistema no se puede omitir. | Un disco de la máquina no tiene imagen. | **Elegir imagen…** o **Crear vacío** (el del sistema necesita su imagen). Ver [Una imagen por disco](#una-imagen-por-disco). |
| Este disco depende de otro archivo (backing file) y Proxmox no lo admite. Aplánalo antes con: qemu-img convert -O qcow2 origen.qcow2 plano.qcow2 (sin la opción -B). | El disco está «en capas». | Aplánalo y elige el archivo nuevo. |
| Hay N discos … y ese tipo admite como máximo M. Cambia el tipo de algunos discos. | Demasiados discos del mismo tipo de conexión. | Pasa algunos a otro tipo. |
| Los discos necesitan … y en «…» quedan …. | No caben los discos en el almacenamiento. | Libera espacio o elige otro. |
| La tarjeta N era la red NAT de libvirt, que Proxmox no tiene. Elige un bridge o una red virtual del servidor. / …usaba una conexión directa a la tarjeta física (macvtap)… / …usaba Open vSwitch… | La red de origen no tiene equivalente. | Elige un bridge (o una red virtual) del servidor. |
| No puedes conservar la MAC si creas N copias (se repetiría). Crea una sola o usa una MAC nueva. | **Conservar la MAC de origen** con varias copias. | Crea una sola copia o desmarca la casilla. |
| La MAC «…» no es válida (usa el formato 52:54:00:ab:cd:ef y que el primer byte sea par). | MAC mal escrita. | Corrígela o deja que Proxmox genere una nueva. |
| El mapeo «…» ya no existe en este servidor. Elige otro. | Un lote guardado, un perfil o un CSV nombra un mapeo que este servidor no tiene. | Elige otro mapeo. |
| El mapeo «…» no tiene dispositivo en …. Quita esos servidores del lote o elige otro mapeo. | El mapeo existe, pero no en todos los servidores del lote. | Quita esos servidores o elige otro mapeo. |
| No hay mapeos que puedas usar (o no pude leerlos). Pide al administrador que cree un mapeo y te dé el permiso «Mapping.Use» sobre él. | La lista sale vacía. | Pídelo; ver [Permisos](#privilegios-opcionales-no-forman-parte-del-rol). |
| No pude leer los mapeos de PCI (o USB). | Falló la lectura de una de las dos listas; la otra se muestra. | **Releer**. |
| No tienes permiso para usar el mapeo «…» (falta «Mapping.Use» en /mapping/pci/…). Pide al administrador que te lo dé. | Falta `Mapping.Use`. | Pásale al administrador la [orden que muestra el formulario](#la-orden-para-el-administrador) (botón **Copiar la orden** o **Copiar las órdenes**). |
| Para usar la tarjeta como gráfica principal, marca también «Es una tarjeta PCIe». | **Es la gráfica principal** sin PCIe. | Marca **Es una tarjeta PCIe**. |
| Una máquina admite como máximo 16 tarjetas PCI y 5 dispositivos USB. | Demasiados dispositivos. | Quita alguno. |
| El mapeo «…» está dos veces en la misma máquina; quita una. | Mapeo repetido. | Quita la fila repetida. |
| Solo podrán arrancar K de las N máquinas de … a la vez con el mapeo «…»… | Aviso: hay menos dispositivos que máquinas. | Se crean todas; enciende solo las que quepan. |
| «Mantener el controlador del servidor» necesita Proxmox 9.1 o posterior (esta versión es …). | Opción de PCI no disponible en esta versión. | Desmárcala. |
| La CPU personalizada «…» no existe en …. Elige otra o pide al administrador que la cree. | El modelo `custom-…` no existe en algún servidor. | Elige otro tipo de CPU. |
| No tienes permiso para usar la CPU personalizada «…» (falta «Mapping.Use» en /mapping/cpu/…). / (falta «Sys.Audit» en /nodes) | Falta el permiso de CPU personalizadas (según tu versión de Proxmox). | Pídelo; el formulario indica [qué pedir](#la-orden-para-el-administrador). Ver [Permisos](#privilegios-opcionales-no-forman-parte-del-rol). |
| No pude saber si el servidor … es x86 o ARM (falta el permiso «Sys.Audit»). Lo trato como x86. Si es ARM64, indícalo en Opciones avanzadas. | No se pudo leer el tipo de procesador. | Pide `Sys.Audit` o elige **Arquitectura de este servidor** en modo avanzado. |
| El servidor no tiene IOMMU activado: no puede pasar tarjetas PCI a las máquinas. El administrador debe activarlo en la BIOS y en el arranque de Proxmox. | Al encender, Proxmox no pudo preparar la tarjeta PCI porque el servidor no tiene IOMMU. | Pide al administrador que active la virtualización de E/S (VT-d o AMD-Vi) y IOMMU en Proxmox. |
| La tarjeta PCIe del mapeo «…» necesita que la máquina sea de tipo «q35». | Al encender, la tarjeta se marcó como PCIe en una máquina que no es q35. | Elige el tipo de máquina q35 o desmarca PCIe. |
| Un lote no puede mezclar servidores x86 y ARM64 (… es x86; … es ARM64). Crea un lote para cada tipo. | El lote usa nodos de los dos tipos. | Haz un lote por tipo de servidor. |
| La plantilla «…» es de un servidor x86 y no se puede clonar en … (ARM64). Elige un servidor del mismo tipo. | Plantilla y servidor de distinto tipo. | Elige un servidor del mismo tipo que la plantilla. |
| «…» no existe en servidores ARM64 (…). Elige …. | Un valor x86 que no se puede adaptar (por ejemplo, PCIe, SATA o SeaBIOS en un CSV). | Cambia el valor. |
| Cambié estos valores porque el servidor es ARM64: …. Revisa que te sirvan. | Aviso: se adaptaron valores x86. | Revisa la lista. |
| El servidor … es ARM64. Esto es experimental… | Aviso permanente de ARM64. | Si no arranca, mira la consola en Proxmox. |

### Preguntas frecuentes

**¿ProxLaunch instala el sistema operativo en la máquina?**
No lo instala por ti: prepara la máquina y, por defecto, la deja detenida. Con **Instalar desde un archivo ISO** la máquina queda con el
ISO puesto (y, en Windows, con el CD de drivers virtio-win) y tú terminas la instalación desde la consola de Proxmox. Con
**Usar un disco existente** o **Copiar una plantilla**, la máquina ya trae su sistema. La instalación desatendida, las OVA
y la migración desde VMware no están soportadas.

**¿ProxLaunch enciende la máquina?** Solo si lo pides: por defecto se crea detenida. Si marcas **Encender al terminar** (necesita
el privilegio opcional `VM.PowerMgmt`), la enciende al final, después de todos los ajustes. Si el encendido falla, la máquina
queda creada y apagada, con un aviso. Ver [Encender al terminar](#encender-al-terminar-y-arrancar-con-el-servidor).

**La casilla «Encender al terminar» (o la lista «Pool») está desactivada.** Falta un privilegio opcional: `VM.PowerMgmt` en
`/vms` para encender, `Pool.Audit` en `/pool` para ver los pools. Debajo del campo, ProxLaunch dice cuál. Ver
[Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol).

**No me deja crear porque una etiqueta «no está autorizada».** Tu administrador limitó las etiquetas que pueden poner los
usuarios. Pídele que añada esa etiqueta (y `proxlaunch` y `lote-…` si también las bloquea) a las etiquetas permitidas del
centro de datos, o quita tus etiquetas propias. Ver
[Etiquetas propias](#etiquetas-propias-y-política-del-centro-de-datos).

**Guardé un lote con 0.6 y 0.5.1 no lo abre.** Los lotes y perfiles que usan opciones nuevas son de formato 3, que
0.5.1 no entiende. Abre ese archivo con 0.6 o 0.7 (ver [Compatibilidad](#compatibilidad-con-versiones-anteriores)).

**Guardé un lote con mapeos, MAC conservada o varios discos de libvirt y 0.8.0 no lo abre.** Es de formato 6, que 0.8.0 no
entiende («Este archivo lo creó una versión más nueva de ProxLaunch»). Ábrelo con 0.9. Un CSV con `mapeo_pci` o `mapeo_usb`
abierto en 0.8.0 no da error, pero **ignora** esas columnas con un aviso y crea las máquinas sin las tarjetas.

**Guardé un lote con cloud-init en 0.7 y 0.6.0 no lo abre.** Un lote que usa cloud-init o **Esperar la IP** es de formato 4,
que 0.6.0 no entiende («Este archivo lo creó una versión más nueva de ProxLaunch»). Ábrelo con 0.7. Los lotes que no usan
nada de la 0.7 se siguen guardando en el formato de antes.

**Guardé un lote con firewall o red del clon en 0.8 y 0.7.0 no lo abre.** Un lote que usa la red del clon personalizada o el
firewall es de formato 5, que 0.7.0 no entiende. Ábrelo con 0.8. Un **CSV** con `cortafuegos` abierto en 0.7.0 no da error,
pero **ignora esas columnas y no activa el firewall**.

**¿Qué es el firewall de la máquina y qué es un grupo de seguridad?** El firewall filtra lo que entra y sale de la máquina. Un
grupo de seguridad es un paquete de reglas con nombre que crea tu administrador (por ejemplo `web`: puertos 80 y 443). Ver
[Firewall de la máquina](#firewall-de-la-máquina).

**Activé el firewall pero la máquina responde a todo.** Casi seguro el **firewall general** del centro de datos
(**Centro de datos > Firewall**) está apagado: ProxLaunch avisa «…las reglas de esta máquina se guardan pero no se aplican» y
**no lo enciende**. Pídele al administrador que lo encienda con cuidado: bloquea el acceso a los servidores salvo los puertos
permitidos.

**No puedo entrar por SSH a una máquina nueva con firewall.** Con la entrada en **Bloquear**, solo entra lo que permita el
grupo. Mira con **Ver reglas** si el grupo abre el 22 (Linux) o el 3389 (Windows). Mientras tanto usa la **consola de
Proxmox**. Si usas IP por DHCP, marca **Permitir que la máquina pida su IP por DHCP**.

**No me deja crear porque «la máquina no aceptaría ninguna conexión por la red».** Elegiste firewall con la entrada en Bloquear
y **Sin grupo**. Elige un grupo, pon la entrada en **Permitir** o marca **Entiendo que la máquina no aceptará conexiones por
la red** si lo quieres así.

**No veo redes virtuales en la lista Red.** Tu usuario no tiene `SDN.Use` sobre ellas, o no hay ninguna aplicada. Pídele al
administrador `SDN.Use` en `/sdn/zones/<zona>` (rol `PVESDNUser`) y que aplique la configuración de SDN. Ver [Redes virtuales (SDN)](#redes-virtuales-sdn).

**¿Cambiar la red de la copia cambia su MAC?** No, salvo que marques **Generar una MAC nueva**: ProxLaunch reenvía la MAC que
la copia ya tiene. Una tarjeta **añadida** recibe una MAC nueva de Proxmox (no tiene otra que conservar). Ver
[Red del clon](#red-del-clon).

**Cerré ProxLaunch y quiero borrar el lote que creé ayer.** Usa **Archivo > Lotes en el servidor…**: encuentra el lote por sus
etiquetas, y lo deshace con doble control y escribiendo su código. Ver
[Lotes en el servidor](#lotes-en-el-servidor-inventario).

**«Lotes en el servidor» no encuentra mi lote.** Solo ve las máquinas con las etiquetas `proxlaunch` y `lote-<código>`. Si
creaste el lote con **Seguir sin etiquetas** o quitaste las etiquetas en Proxmox, bórralo desde Proxmox. Tampoco ve las
máquinas si tu usuario no tiene `VM.Audit`.

**¿Qué es cloud-init y para qué sirve aquí?** Es el programa de las imágenes de servidores que, en el primer arranque, crea el
usuario, pone tu clave SSH y configura la red con los datos que ProxLaunch le deja. Evita entrar a cada máquina a configurarla.
Ver [Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init).

**La sección «Configuración inicial (cloud-init)» no aparece, o está desactivada.** Solo aparece al **clonar una plantilla**.
Si sale desactivada, debajo dice por qué: la plantilla no tiene **unidad cloud-init** (se la añade en Proxmox, o se usa una
plantilla creada con [el asistente](#crear-una-plantilla-desde-una-imagen-cloud)) o falta un privilegio (`VM.Config.Cloudinit`
o `VM.Config.Network`, según tu versión; ver [Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol)).

**¿Cuál es mi clave SSH pública?** El archivo que termina en `.pub` en la carpeta `.ssh` de tu usuario (por ejemplo
`id_ed25519.pub`). Pulsa **Añadir archivo .pub…** o pega su contenido (una línea). Si no tienes ninguna, créala fuera de
ProxLaunch con `ssh-keygen -t ed25519`.

**Pegué mi clave y ProxLaunch dijo que es privada y la borró.** Pegaste el archivo **sin** `.pub` (o su contenido). Ese es el
secreto: no se comparte con nadie. Usa el archivo con la extensión `.pub`. Si ya lo habías pegado en otro sitio (un chat, un
correo), crea una pareja de claves nueva.

**¿Dónde queda la contraseña que pongo en cloud-init?** Se envía a Proxmox y queda en la configuración de la máquina (cualquiera
con acceso a ella podría obtenerla). ProxLaunch **no la guarda nunca** en un archivo, un perfil, un CSV, el informe ni el
registro, y la olvida al descartar el lote, al desconectar y al salir. Si puedes, usa mejor una clave SSH.

**¿Puedo usar una contraseña de menos de 8 caracteres?** No: ProxLaunch la rechaza («La contraseña debe tener al menos 8
caracteres…»), aunque Proxmox la aceptaría.

**Me pide «vuelve a escribirla» la contraseña.** ProxLaunch ya la había olvidado (por ejemplo, porque descartaste el lote o te
desconectaste). Escríbela de nuevo en el formulario; nunca se recupera de un archivo.

**¿Qué diferencia hay entre DHCP e IP fija?** Con **DHCP** la red le da a la máquina la IP que quiera (puede cambiar). Con
**IP fija** tú eliges la dirección y siempre es la misma; en un lote, con **Sumar 1 a cada máquina del lote** reciben `.50`,
`.51`, `.52`… ProxLaunch **no puede comprobar** si esa IP ya está en uso en tu red: elígela libre.

**Mi lote de IP fija no me deja crear («tendrían la misma IP»).** En un lote hay que marcar **Sumar 1 a cada máquina del
lote** (viene marcada) o usar DHCP. Si la serie no cabe en la red, baja la cantidad o empieza en otra IP.

**«Esperar la IP» está desactivada.** Hace falta marcar antes **Encender al terminar** (y tener `VM.PowerMgmt`) y tener el
privilegio de consultar al agente (`VM.Monitor` en Proxmox 8, `VM.GuestAgent.Audit` en Proxmox 9). Debajo de la casilla se
dice cuál falta.

**Esperar la IP dice «El agente no responde» (o «Sin agente»).** El agente invitado no está activado o, lo más habitual, **no
está instalado** dentro de la máquina: las imágenes de Ubuntu y Debian no lo traen. Instálalo (`qemu-guest-agent`) o usa el
[script de ejemplo](#instalar-el-agente-invitado-con-un-script) al crear las máquinas. La máquina **no tiene ningún problema**:
solo ProxLaunch no puede saber su IP.

**¿Qué pasa si cierro ProxLaunch mientras espera las IP?** Te avisa («Se está esperando la IP de las máquinas»); si cierras,
deja de esperar y las máquinas no se tocan. Al volver a abrir no se retoma: mira las IP en Proxmox.

**¿Puedo crear una plantilla de Ubuntu sin tocar Proxmox?** Sí, con **Archivo > Crear plantilla desde imagen cloud…**. Ver
[Crear una plantilla desde una imagen cloud](#crear-una-plantilla-desde-una-imagen-cloud).

**«Crear plantilla desde imagen cloud…» está desactivado.** No hay conexión, o hay una transferencia, un lote
o un asistente en marcha. Si el asistente se abre pero no te deja crear, lee el mensaje: suele ser que ningún almacenamiento
tiene el contenido «Importar» o que falta un privilegio.

**¿Qué es la suma SHA-256 y cuál pongo?** Un código de 64 letras y números que identifica **exactamente** un archivo. La
publica la distribución junto a la imagen (en Ubuntu, el archivo `SHA256SUMS`). Copia solo los 64 caracteres. Es **obligatoria**
con una dirección `http://` o sin verificar el certificado, y recomendable siempre. Ver
[La suma de verificación](#la-suma-de-verificación-sha-256).

**¿Puedo usar un `.ova` o un `.iso` como imagen?** No: el asistente solo admite `.qcow2`, `.img`, `.raw` y `.vmdk`. Convierte
antes la imagen.

**Me equivoqué al crear la plantilla, ¿la puedo deshacer?** Convertir en plantilla no se puede deshacer y ProxLaunch no puede
borrarla; bórrala desde Proxmox (no se puede mientras tenga copias enlazadas). Si el asistente se detuvo **antes** de
convertir, **Borrar la máquina a medio crear…** (si se ofrece) limpia la máquina, pero **no** la imagen del almacenamiento.

**La consola de Proxmox se ve en negro con mi plantilla.** Tiene **consola serie**, que es lo que esperan las imágenes cloud.
En Proxmox, abre la consola **xterm.js** (la de texto) en lugar de noVNC.

**El asistente se detuvo y dice «No sabemos cómo terminó el paso».** Se perdió la conexión o se dejó de esperar. Pulsa
**Comprobar ahora**: solo lee del servidor y te dice qué se hizo. No repitas el paso a mano.

**¿Por qué el asistente de plantilla no deja poner contraseña ni IP fija?** Porque una plantilla se copia a muchas máquinas:
una contraseña o una IP fija se copiarían a todas. Esos datos se eligen **al clonar** (ver
[Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init)).

**No veo las opciones ISO, disco existente o plantilla (están desactivadas).**
Cada una dice debajo por qué. Lo más habitual es que falte un permiso (`VM.Config.Disk`, `VM.Clone`,
`Datastore.AllocateTemplate`, `Sys.AccessNetwork`), que el servidor no tenga un almacenamiento con ese contenido (ISO o
«Import») o que no haya plantillas. Abre **Ayuda > Qué puedo hacer en este
servidor…** y usa **Copiar texto para el administrador**.

**¿Por qué me pregunta qué almacenamiento usar, y por qué a veces no?**
Solo pregunta cuando hay **varios** candidatos, al elegir **Instalar desde un archivo ISO** o **Usar un disco existente**, o
al subir o descargar un archivo. Lo que eliges se recuerda por servidor; puedes cambiarlo en **Ajustes > Almacenamientos
recordados…**.

**Subí un ISO por error, ¿cómo lo borro?** ProxLaunch no puede borrar lo que sube. Pide al administrador que lo borre desde
Proxmox («ISO Images» o «Import»). **Archivo > Archivos subidos en esta sesión…** te da la lista para enviársela.

**Pulsé «Cancelar subida» y tarda en parar.** Es normal: puede tardar unos segundos al conectar y más si el servidor ya estaba
terminando de copiar. Si ya se envió todo, el botón pasa a **Dejar de esperar**.

**¿Puedo clonar cualquier plantilla?** Solo las que tu cuenta tenga permiso de clonar (`VM.Clone`). Con la asignación acotada
de permisos, ese permiso vale solo para las plantillas del pool del administrador; las demás pueden verse pero salen
desactivadas.

**Borré una plantilla y mis máquinas dejaron de funcionar.** Un clon «rápido y ligero» comparte el disco con la plantilla.
Si necesitas máquinas independientes elige **Copia independiente** (modo avanzado: **Completo**).

**¿Cuántas copias se crean a la vez?** Hasta 3 clones enlazados a la vez por nodo (en el nodo de la plantilla). Las copias
completas y las importaciones, de una en una por nodo.

**Una subida falló varias veces y el nodo se quedó sin espacio.** Algunos rechazos dejan archivos `/var/tmp/pveupload-*` en el
nodo que ProxLaunch no puede borrar. Avisa al administrador (ver «Limpieza periódica» en
[Permisos para el administrador](#permisos-para-el-administrador-alcance-acotado)).

**¿Puedo crear varias máquinas a la vez?** Sí, hasta 100 por lote ([Lotes](#crear-varias-máquinas-de-una-vez-lotes)). Si
necesitas máquinas **distintas** en el mismo lote, usa un [lote por filas](#lote-por-filas) (se crea
[importando un CSV](#importar-máquinas-desde-un-csv)). No se edita una máquina suelta dentro del lote: corrige el archivo e
impórtalo otra vez, o quita esa fila.

**¿Puedo editar o borrar máquinas existentes?** No, salvo dos cosas: **Deshacer…** borra las máquinas que **creó el lote que
acabas de hacer**, y **Archivo > Lotes en el servidor…** (0.8) borra las de un lote antiguo **creado por ProxLaunch** (con sus
etiquetas y su nota, y escribiendo su código). Si alguna está encendida o protegida, solo la apaga o desprotege
con tu confirmación expresa ([Deshacer con máquinas encendidas o protegidas](#deshacer-con-máquinas-encendidas-o-protegidas)). ProxLaunch tampoco gestiona contenedores (LXC) ni alta
disponibilidad.

**¿Qué pasa si se corta la luz o se cierra ProxLaunch en mitad de un lote?** Las tareas ya enviadas siguen en Proxmox y
terminan solas. ProxLaunch no puede retomar el lote, pero desde la 0.8 puedes volver a encontrarlo y deshacerlo con
**Archivo > Lotes en el servidor…** ([ver](#lotes-en-el-servidor-inventario)). También puedes buscar en Proxmox las máquinas
por la etiqueta `proxlaunch` (o `lote-<código>`) o por el rango de números. Si cerraste con el aviso normal, guardó un informe parcial.

**¿Puedo probar un lote sin crear nada?** Sí, con **Simular**. Solo lee del servidor.

**¿Por qué dice que mis discos «reservan todo su tamaño»?** Porque se crean en un almacenamiento ZFS que no tiene la opción
`sparse`: cada disco reserva su tamaño completo. No es un fallo de ProxLaunch. Marca la casilla si lo aceptas, o pide a tu
administrador que active `sparse` (y, para los discos ya creados, `zfs set refreservation=none …`). Ver
[Discos thin y gruesos](#discos-thin-y-gruesos).

**¿Qué versiones de Proxmox funcionan?** De la **8.4** a la 9.3 (desde la 0.9; las versiones 8.0 a 8.3 ya no se admiten:
actualiza el servidor). Una versión más nueva se admite con un aviso. Con la rama 8 verás un aviso de que ya no recibe
actualizaciones de seguridad: conviene pasar a Proxmox 9. Los privilegios de cloud-init y de esperar la IP cambian entre la
8.x y la 9.x (ver [Privilegios opcionales](#privilegios-opcionales-no-forman-parte-del-rol)).

**Mantén los nodos actualizados.** Proxmox publica correcciones de seguridad en la rama 9.3, así que conviene que el
administrador las aplique. Antes de actualizar, ten en cuenta que la versión **11.1.3-5** del paquete `pve-qemu-kvm` puede
colgar el arranque de las máquinas con UEFI (OVMF), como las que ProxLaunch crea con el tipo de arranque **UEFI (OVMF)**. La
corrección es la **11.1.3-7**, que a 2026-12-23 estaba en el repositorio de pruebas. Actualiza a la 11.1.3-7 en cuanto llegue
al repositorio que uses y, mientras tanto, no instales la 11.1.3-5. Después de actualizar, comprueba que las máquinas con UEFI
arrancan.

**¿Qué diferencia hay entre un perfil de máquina y un lote guardado?** Un perfil guarda **solo el hardware** y no el nombre,
el número ni el nodo. Un lote guardado recuerda **todo el lote**: hardware, cantidad, nombres, números y dónde crearlas. Los
perfiles se gestionan en el menú **Perfiles**; los lotes, en **Lote**.

**Usé un perfil, ¿se cambió mi nombre o mi número de máquina?** No. Un perfil nunca cambia el nombre, el VMID, el nodo ni el
bloque **Lote**.

**Elegí un perfil y me dijo que el almacenamiento «x» no existe.** Es normal si el perfil recordaba nombres de otro servidor
(son solo pistas). ProxLaunch usó el almacenamiento o la red predeterminados del nodo y te lo dijo.

**¿Puedo modificar o borrar un perfil de fábrica?** No. Duplícalo (**Perfiles > Administrar perfiles… > Duplicar…**, en modo
avanzado) y modifica tu copia.

**¿Puedo llevar mis perfiles de conexión a otro equipo?** No: no se exportan ni se importan. Crea el perfil de nuevo.

**Abrí un lote guardado y no me deja avanzar.** Mira el panel **Este lote no encaja en este servidor** y elige otros valores
con **Usar otro…** o **Pasar a Automático**.

**¿Por qué «Abrir lote…» está desactivado?** Hace falta estar conectado y sin un lote en curso. **Importar desde CSV…** sí
te deja ver la vista previa sin conexión, pero no continuar.

**Mi CSV sale con letras raras o todo en una sola columna.** En Excel, **Guardar como > CSV UTF-8**. En modo avanzado puedes
elegir a mano la **Codificación** y el **Separador** (`;`, `,`, tabulador o `|`) en la vista previa.

**Los números de fila no coinciden con mi lista.** La numeración es la de Excel: el encabezado es la fila 1, así que tu
primera máquina es la fila 2.

**¿Qué pasa con las filas de ejemplo de la plantilla?** Se importan, pero con un aviso. Cámbialas o desmárcalas en la columna
**Incluir**.

**Importé 10 filas y solo se crean 8.** Hubo filas con error y elegiste **Importar solo las N filas correctas**, o las
desmarcaste. El resumen lo dice. Usa **Revisar filas…** para volver a la vista previa.

**¿ProxLaunch cambia mi CSV?** No. Los archivos que abres se leen y nunca se modifican.

**Me avisó de «credencial» pero yo no puse ninguna.** ProxLaunch ignora las columnas cuyo nombre contiene `token`, `password`,
`contraseña`, `secreto`, `ticket`, `csrf`, `apikey` o `credencial`, y rechaza al guardar textos con forma de
`usuario@realm!token=...`. Renombra la columna o cambia el texto.

**¿Por qué no hay botón para saltarme el aviso de huella en modo básico?** Por seguridad: solo el modo avanzado permite
reemplazar una huella, y siempre con confirmación.

**Me equivoqué de modo, ¿pierdo lo que escribí?** No. Cambiar entre básico y avanzado solo muestra u oculta campos.

**¿Puedo traer una máquina que tengo en virt-manager o libvirt?** Sí: **Archivo > Importar desde libvirt…**. Lees su XML,
revisas qué se traslada y qué no, eliges la imagen de cada disco y creas la máquina. ProxLaunch **no ejecuta nada** en tu
equipo: las órdenes (`virsh`, `qemu-img`) las ejecutas tú en el servidor de libvirt. Ver
[Migrar una máquina desde libvirt](#migrar-una-máquina-desde-libvirt).

**¿Se traslada todo de la máquina de libvirt?** No. Se trasladan el nombre, la memoria, los procesadores, el arranque, el TPM
(vacío), los discos (con tus imágenes) y las tarjetas de red. **No** se trasladan la memoria de arranque UEFI (NVRAM), el
contenido del TPM, las fotos (snapshots) internas de los discos, la pantalla remota, el sonido ni las tarjetas PCI o USB físicas.
La vista previa lo dice fila por fila antes de que cambies nada.

**¿ProxLaunch convierte o sube los discos de libvirt por mí?** Solo **sube** los archivos que tú elijas (con **Subir desde mi
equipo…**). **No convierte ni aplana**: si un disco depende de otro archivo (backing file), ProxLaunch lo detecta en un qcow2 de
tu equipo y te da la orden `qemu-img convert` para que la ejecutes tú.

**¿Por qué mi máquina de libvirt tiene la red «sin elegir»?** Porque el bridge que usaba no existe en el servidor de Proxmox con
el mismo nombre (o era la red NAT `default` de libvirt, que Proxmox no tiene). Elige uno de la lista.

**¿Debo conservar la MAC de origen?** Normalmente **no**: déjala desmarcada y Proxmox genera una nueva. Conserva la MAC solo si algo
depende de ella (un DHCP con reserva, una licencia). Y **apaga la máquina original** antes de encender la nueva. Solo vale con
una copia.

**No veo tarjetas PCI ni dispositivos USB en «Hardware del clúster».** ProxLaunch solo ve los **mapeos** sobre los que tu
usuario tiene permiso. Pídele al administrador que cree el mapeo (**Datacenter → Mapeo de recursos**) y te dé `Mapping.Use` (rol
`PVEMappingUser`) sobre él. **Qué puedo hacer en este servidor** te da el texto con la orden. Ver
[Hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas).

**Mi máquina con una tarjeta asignada no arranca.** Una tarjeta física solo la puede usar una máquina encendida a la vez, y la
máquina no se puede migrar encendida. Comprueba que no la use otra máquina, que el mapeo exista en ese servidor y, para una
tarjeta PCIe, que la máquina sea de tipo `q35` (ProxLaunch lo pone si marcaste **Es una tarjeta PCIe**).

**No veo mi CPU personalizada.** Solo se ofrecen las que existen en **todos** los servidores donde se crearán las máquinas, y
hace falta permiso: `Sys.Audit` en `/nodes` (Proxmox 8.4 a 9.1) o `Mapping.Use` en `/mapping/cpu/<modelo>` (9.2). En un servidor
ARM64 de algunas versiones no se pueden listar.

**¿Funciona ProxLaunch con servidores ARM64?** Es **experimental**: nunca se ha probado en un servidor ARM64 real. Detecta el tipo
de cada servidor, adapta el hardware (arranque UEFI, CPU `host`, discos SCSI o VirtIO) y no mezcla servidores x86 y ARM64 en un
lote. Si una máquina ARM64 no arranca, mira su consola en Proxmox. Ver [Servidores ARM64](#servidores-arm64-experimental).

**ProxLaunch dice que mi Proxmox 8.2 ya no se admite.** Desde la 0.9 la versión mínima es la **8.4**. Actualiza el servidor.
Con Proxmox 8.4 verás un aviso de que la rama 8 ya no recibe actualizaciones de seguridad: sigue funcionando, pero conviene pasar
a la 9.

**¿Hay más idiomas?** Por ahora, solo español. **¿Funciona en macOS?** No está previsto.

**¿Funciona con usuarios de LDAP o Active Directory?** El campo **Realm** es editable y puedes escribir el de tu servidor,
pero solo se han previsto `pam` y `pve`. *No verificado:* otros realms.

**No verificado en Windows:** los mensajes «el archivo está abierto en otro programa» (por ejemplo, un CSV abierto en Excel) y
«la ruta es demasiado larga» (más de 260 caracteres) no se han comprobado todavía en un Windows real.

**ProxLaunch se cerró solo.** Vuelve a abrirlo y busca en la carpeta de registro:

- Windows: `%LOCALAPPDATA%\ProxLaunch\ProxLaunch\Logs` (pega la ruta en la barra de direcciones del Explorador).
- Ubuntu: `~/.local/state/ProxLaunch/log`.

En `proxlaunch.log`, las líneas `CRITICAL` con «Error no controlado» muestran el error y dónde ocurrió. Si el cierre fue
interno (de Qt o del sistema), al volver a abrir verás un aviso en el registro y la traza estará en `fallo-nativo.txt.1`.
Comparte esos archivos con quien te dé soporte (ver [qué contienen](#qué-se-guarda-y-dónde)).

**No puedo guardar mis credenciales.** Revisa que tu sistema tenga un llavero (en Ubuntu, el servicio de secretos del
escritorio). Si no, verás un aviso y tendrás que escribir el secreto cada vez.

**La ventana no abre en Ubuntu.** Revisa el [README](../README.md): puede faltar alguna biblioteca del sistema.

---

## Privacidad y seguridad

### Qué se guarda y dónde

ProxLaunch guarda sus datos en las carpetas de tu usuario que elige tu sistema operativo (ver
[la tabla de Ubuntu](#ubuntu) y, en Windows, `%LOCALAPPDATA%\ProxLaunch\ProxLaunch`).

| Archivo | Qué contiene |
|---|---|
| `perfiles.json` | Tus perfiles de conexión: nombre, servidores, puerto, método, usuario, realm, si recuerdas credenciales y el **nombre** de los almacenamientos que pediste recordar. **Nunca** token, contraseña ni tickets. |
| `huellas.json` | Las huellas de los servidores en los que confiaste, por servidor y puerto. |
| `preferencias.json` | Tema, modo (básico o avanzado) y versión forzada. |
| `perfiles_maquina.json` | Tus [perfiles de máquina](#perfiles-de-máquina): solo hardware y, si lo dejaste marcado, los nombres de almacenamiento y red. Nunca nombres de máquina, números, nodos, servidores, usuarios ni secretos. |
| `proxlaunch.log` (carpeta de registro) | Registro de lo que hace la aplicación, incluidos los errores no controlados. Se rota solo (hasta 5 copias de 1 MB). |
| `fallo-nativo.txt` y `.1` (carpeta de registro) | Traza de un cierre interno (de Qt o del sistema). Se borra al cerrar ProxLaunch con normalidad; si queda, al abrir se guarda como `.1` (máximo 256 KB). Solo lleva nombres de archivos y funciones, pero esas rutas pueden incluir tu nombre de usuario. |
| `informes/` (carpeta de datos) | Carpeta que **sugiere** ProxLaunch al guardar un informe de lote y donde deja el informe parcial (`parcial-<código>.txt`). Sin host, IP, usuario ni secretos, pero con nombres de máquinas y nodos. |
| `lotes/` (carpeta de datos) | Carpeta que **sugiere** ProxLaunch al guardar un [lote](#guardar-y-abrir-lotes). Sin servidor, usuario ni secretos. Sí lleva el texto de tus **Notas** y tus etiquetas y, desde la 0.7, tus **claves SSH públicas**, las **direcciones IP**, el usuario, los DNS y los identificadores de scripts de cloud-init, así que no escribas ahí nada que no quieras compartir. **Nunca** la contraseña de cloud-init. |

En Linux y otros sistemas tipo Unix, el registro y todos los archivos que escribe ProxLaunch (perfiles, lotes, CSV e
informes) se crean con permisos solo para tu usuario (0600), y sus carpetas propias, también (0700). Si compartes un
archivo con otra persona, ella tendrá que poder leerlo: cópialo con sus permisos.

**El XML de libvirt.** Al [migrar desde libvirt](#migrar-una-máquina-desde-libvirt) ProxLaunch lee **solo el archivo que
eliges**, con límites de tamaño, y rechaza los XML con instrucciones peligrosas (DOCTYPE o ENTITY). Nunca abre una ruta que
aparezca dentro del XML (solo la muestra como texto), nunca lee las contraseñas de la consola VNC o SPICE que el archivo
pueda traer y no guarda el XML, su contenido ni su ruta en ningún archivo. Si el XML trae contraseñas, ProxLaunch lo avisa:
no compartas ese archivo.

**Archivos de otras personas.** Los perfiles, lotes y CSV que abres o importas se **leen y nunca se modifican**. ProxLaunch
comprueba su tamaño y su contenido antes de usarlos y no ejecuta nada de lo que traen. Nada que parezca una credencial se
guarda en un lote, un perfil ni un CSV; si lo encuentra, te avisa **qué campo** lo tiene, sin mostrar el valor.

### Tu token o contraseña

- **No se guardan** por defecto: «Recordar credenciales» viene **desmarcada**. Al cerrar ProxLaunch, el secreto desaparece.
- Si la marcas, el secreto va al **llavero del sistema** bajo el nombre `ProxLaunch`; nunca a un archivo. Si la desmarcas en
  un perfil que lo tenía, se borra del llavero al guardar o conectar; al eliminar el perfil, también.
- La contraseña no se conserva en memoria tras iniciar sesión: ProxLaunch usa un «ticket» temporal de Proxmox (dura 2 horas y
  se renueva solo antes de vencer). Los tokens no se renuevan.
- El código de 2FA y las claves de recuperación **nunca** se guardan.

### Las claves y la contraseña de cloud-init

- **Clave SSH pública.** Es un dato que se puede compartir; **la clave privada nunca**. ProxLaunch **rechaza** una clave
  privada pegada o elegida en un archivo, la borra del campo al instante y no la conserva. Las claves públicas que escribes
  **se guardan** en los [lotes guardados](#qué-se-guarda-y-dónde), junto con las IP: si compartes el archivo, las compartes.
- **Contraseña de cloud-init.** Es **opcional y la opción menos segura**: se envía a Proxmox y queda en la configuración de la
  máquina, donde la verá quien tenga acceso a ella o a su consola. En ProxLaunch:
  - Se escribe en campos enmascarados (con una casilla **Mostrar** que tú decides marcar), y hay que repetirla.
  - **No se guarda nunca** en un archivo: ni en un lote guardado (solo una marca de «tenía contraseña»), ni en un perfil, ni en
    un CSV, ni en el informe, ni en el registro. El resumen solo dice «definida (oculta)» y la simulación la muestra
    enmascarada.
  - Solo vive **en la memoria**, y solo mientras hace falta. Se **olvida** al descartar el lote, al desconectar y al salir.
  - Si tu **CSV** tiene la columna `ci_contrasena`, las contraseñas están en claro en ese archivo: es tuyo y tienes que
    cuidarlo y borrarlo. ProxLaunch las enmascara en pantalla y no las copia al CSV de «filas con error».
  - Con una plantilla de **Windows** no se permite.
  - Una **plantilla** creada con el asistente **nunca** lleva contraseña.
- **Scripts (snippets).** ProxLaunch solo guarda su **identificador** (`almacén:snippets/archivo`), nunca su contenido.
- **Direcciones IP de las máquinas.** El **informe** del lote y **Exportar IPs…** las incluyen (no incluyen el servidor, tu
  usuario, claves ni la contraseña).

### Los registros no llevan secretos

El registro enmascara (`***`) tokens, contraseñas, tickets, cabeceras de autorización, cookies y códigos de segundo factor.
Sí registra datos técnicos como el UPID, el número de máquina, el nodo y los errores de Proxmox, que puedes compartir con tu
administrador.

### Conexión

- La comunicación es siempre cifrada (HTTPS) y se verifica la huella del servidor. Las credenciales **no se envían** antes
  de que resuelvas la huella.
- ProxLaunch se conecta de forma directa: ignora las variables de proxy del sistema y el archivo `.netrc`.
- ProxLaunch no usa el nombre ni el logo de Proxmox como identidad propia.

---

## Glosario

| Palabra | Qué significa |
|---|---|
| **Proxmox VE** | El programa instalado en tus servidores que permite crear y gestionar máquinas virtuales. |
| **Máquina virtual (MV)** | Un «ordenador dentro del servidor», con procesador, memoria, disco y red virtuales. |
| **Nodo** | Cada servidor físico de Proxmox. |
| **Clúster** | Varios nodos que trabajan juntos. Con un solo servidor, ProxLaunch dice «Servidor individual». |
| **Almacenamiento (storage)** | El lugar del servidor donde se guardan los discos de las máquinas. |
| **Contenido de un almacenamiento** | Lo que admite guardar: discos de máquinas (`images`), ISOs (`iso`) o discos para importar (`import`). |
| **Bridge (red)** | El «conmutador virtual» que conecta la máquina a tu red. Lo habitual es `vmbr0`. |
| **SDN (red definida por software)** | La función de Proxmox con la que el administrador define **zonas** y **redes virtuales** que se reparten por los servidores. |
| **Zona (SDN)** | Un área de red del SDN que agrupa varias VNets. La zona `localnetwork` son los bridges normales de cada servidor. |
| **VNet (red virtual)** | Una red dentro de una zona del SDN. Se elige en la lista **Red** como un bridge. Ver [Redes virtuales (SDN)](#redes-virtuales-sdn). |
| **MAC (dirección MAC)** | La «matrícula» de una tarjeta de red (por ejemplo `52:54:00:12:34:56`): un identificador único que usan el router y el DHCP para reconocer la máquina. ProxLaunch la conserva al cambiar la red de una copia. Al traer una máquina de libvirt, por defecto recibe una nueva; **Conservar la MAC de origen** la mantiene (con una sola copia y apagando la máquina original). |
| **libvirt / KVM** | libvirt es el programa (virt-manager, `virsh`) que gestiona máquinas KVM en un servidor Linux que no es Proxmox. Cada máquina se describe en un archivo XML. Ver [Migrar una máquina desde libvirt](#migrar-una-máquina-desde-libvirt). |
| **XML de libvirt** | El archivo de texto con la configuración de una máquina de libvirt; se genera con `virsh dumpxml`. ProxLaunch solo lo lee. |
| **Backing file** | Un disco qcow2 que depende de otro archivo base («disco en capas»). Proxmox no lo admite: hay que aplanarlo con `qemu-img convert`. |
| **Mapeo de recursos** | Un nombre que el administrador le pone a una tarjeta PCI o a un dispositivo USB de un servidor (por ejemplo `gpu-ejemplo`) para que otros usuarios puedan dárselo a una máquina sin ser administradores. Se crean en **Datacenter → Mapeo de recursos** y se usan con el permiso `Mapping.Use`. Ver [Hardware del clúster](#hardware-del-clúster-y-cpu-personalizadas). |
| **Passthrough (paso directo)** | Entregar una pieza física del servidor (una gráfica, un USB) **entera** a una máquina virtual. Mientras esa máquina esté encendida, nadie más la puede usar, y la máquina no se puede migrar encendida. |
| **PCI / PCIe** | La ranura de la placa donde van las tarjetas (gráficas, tarjetas de red…). PCIe es la versión moderna; necesita el tipo de máquina `q35`. |
| **q35** | Un tipo de máquina virtual moderno que las tarjetas PCIe necesitan. ProxLaunch lo pone solo si hace falta; no existe en ARM64. |
| **Modelo de CPU personalizado (`custom-…`)** | Un tipo de procesador «a medida» que el administrador define para todo el clúster. Se elige en la lista **Tipo de CPU**, grupo **Personalizados del clúster**. |
| **ARM64 / aarch64** | Un tipo de procesador distinto del x86 (Intel y AMD). Un servidor ARM64 solo ejecuta máquinas ARM64. ProxLaunch lo soporta de forma **experimental**. Ver [Servidores ARM64](#servidores-arm64-experimental). |
| **x86 / x86_64** | El tipo de procesador de casi todos los servidores y PC (Intel y AMD). |
| **NVRAM (UEFI)** | La memoria donde el arranque UEFI guarda con qué disco arrancar. Al migrar desde libvirt no se traslada. |
| **Firewall de la máquina / firewall general** | El filtro de Proxmox para una máquina, y el interruptor global del centro de datos sin el cual el primero no actúa. ProxLaunch nunca enciende el general. |
| **Grupo de seguridad** | Un paquete de reglas del firewall con nombre (por ejemplo `web`: puertos 80 y 443) que crea el administrador y ProxLaunch solo elige. |
| **Política (del firewall)** | Qué hace el firewall con el tráfico que ninguna regla menciona: **Bloquear** o **Permitir**. Hay una para la entrada y otra para la salida. |
| **Inventario de lotes** | La ventana **Archivo > Lotes en el servidor…**, que encuentra por sus etiquetas los lotes creados por ProxLaunch. Ver [Lotes en el servidor](#lotes-en-el-servidor-inventario). |
| **VLAN** | Una división lógica de la red identificada por un número (1 a 4094). |
| **VMID (número de máquina)** | El número que identifica a la máquina en todo el servidor (desde 100). No se puede repetir. |
| **API Token** | Una «llave» que un administrador crea para que una aplicación entre a Proxmox sin contraseña personal. Se escribe `usuario@realm!nombre=secreto`. |
| **Realm** | De dónde viene la cuenta de usuario. Los más comunes son `pam` (usuarios del sistema) y `pve` (usuarios propios de Proxmox). |
| **Huella (del certificado)** | La «firma» SHA-256 del servidor, una cadena de pares de letras y números. Sirve para comprobar que hablas con el servidor correcto. |
| **TOFU (confianza en el primer uso)** | Método por el que aceptas la huella una primera vez y desde entonces ProxLaunch avisa si cambia. |
| **2FA (segundo factor)** | Un segundo paso de seguridad al iniciar sesión: normalmente un código de 6 números de una aplicación de tu teléfono. |
| **Llavero** | El servicio de tu sistema (en Ubuntu, «Contraseñas y claves»; en Windows, el Administrador de credenciales) donde se guardan secretos. |
| **Tarea (UPID)** | Al pedir crear una máquina, Proxmox abre una «tarea». El UPID es su identificador. |
| **Disco thin / disco grueso** | Un disco **thin** ocupa solo lo que se escribe; uno **grueso** reserva todo su tamaño al crearse. Ver [Discos thin y gruesos](#discos-thin-y-gruesos). |
| **`sparse` (ZFS)** | Opción de un almacenamiento ZFS de Proxmox: con `sparse 1` los discos nuevos son thin. Se activa con `pvesm set <almacenamiento> --sparse 1` y solo afecta a discos nuevos. |
| **`refreservation` (ZFS)** | Propiedad de un volumen ZFS que le reserva espacio. `zfs set refreservation=none <pool>/<volumen>` deja el disco thin. ProxLaunch da la orden pero nunca la ejecuta. |
| **Firmware (tipo de arranque)** | El programa con el que arranca la máquina: SeaBIOS (clásico) o UEFI (moderno). |
| **TPM** | Un módulo de seguridad virtual; Windows 11 lo exige. |
| **Agente de QEMU** | Un programa dentro del sistema invitado que permite al servidor comunicarse con él. |
| **Ballooning** | Mecanismo que deja al servidor recuperar la memoria que la máquina no usa. |
| **Bus (conexión) del disco** | La forma en que el disco se conecta a la máquina: SCSI, VirtIO, SATA o IDE. |
| **raw / qcow2** | Formatos de disco: raw ocupa todo el espacio y es el más rápido; qcow2 crece según se usa y permite instantáneas. |
| **Almacenamiento thin** | Uno que «solo ocupa el espacio a medida que se usa»; permite pedir más disco del que hay libre (con riesgo). |
| **MiB y GiB** | Unidades de memoria y disco: 1 GiB = 1024 MiB. |
| **Lote** | Un grupo de máquinas que se crean de una vez (hasta 100). Normalmente iguales; solo cambian nombre, número y nodo. |
| **Lote por filas** | Un lote en el que cada máquina trae su propia configuración (el caso de un CSV con máquinas distintas). |
| **Lote guardado** | Un archivo `.proxlaunch-lote.json` con la definición de un lote. No guarda datos de conexión. |
| **Etiqueta** | Una marca de texto que Proxmox muestra junto a la máquina. ProxLaunch usa `proxlaunch` y `lote-<código>`, y puedes añadir las tuyas. |
| **Política de etiquetas** | La configuración del centro de datos de Proxmox que limita qué etiquetas pueden poner los usuarios. ProxLaunch la comprueba antes de crear. |
| **Notas (descripción)** | El texto libre que Proxmox muestra en la ficha de una máquina. ProxLaunch puede añadir un bloque automático («notas de origen») y tu propio texto. Máximo 8192 caracteres. |
| **Pool** | Un grupo de recursos de Proxmox (máquinas, almacenamientos) sobre el que se reparten permisos. Pueden ser anidados (`padre/hijo`). |
| **Protección contra borrado** | Un ajuste de la máquina por el que Proxmox no deja eliminarla hasta que se quite. |
| **Arranque con el servidor (`onboot`)** | Hace que la máquina se encienda sola cuando arranca el servidor Proxmox. El **orden** y la **espera** (`startup`) indican en qué orden y con qué retraso. |
| **MTU** | El tamaño máximo de paquete de una tarjeta de red. **Igual al bridge** usa el del bridge. Solo se fija en tarjetas VirtIO. |
| **Privilegio opcional** | Un privilegio que no forma parte del rol `ProxLaunchCreador` y que solo habilita una función concreta: `VM.PowerMgmt` (encender y apagar), `Pool.Audit` (ver pools) y, desde la 0.7, `VM.Config.Cloudinit` (cloud-init), `VM.Monitor` o `VM.GuestAgent.Audit` (esperar la IP, según la versión) y los de los scripts; desde la 0.8, `SDN.Use` en las zonas o redes virtuales que quieras usar (con la asignación acotada); desde la 0.9, `Mapping.Use` en los mapeos (o, en Proxmox 9.2, en `/mapping/cpu/<modelo>`). |
| **Perfil de máquina** | Una configuración de hardware ya preparada que rellena el formulario. No es una plantilla de Proxmox ni un perfil de conexión. |
| **Perfil de conexión** | Los datos para llegar a un servidor (sin secretos). No se exporta. |
| **CSV** | Un archivo de texto con una tabla, que puedes crear y editar con Excel o LibreOffice Calc. Cada fila es una máquina. |
| **ISO** | La imagen del disco de instalación de un sistema operativo, como el CD con el que se instalaría. |
| **Origen del sistema operativo** | De dónde sale el sistema de la máquina: un disco vacío, un ISO, un disco ya hecho que se importa o la copia de una plantilla. |
| **Plantilla (de Proxmox)** | Una máquina ya instalada que se marcó como modelo. Al clonarla obtienes máquinas nuevas con su mismo sistema. |
| **Clon enlazado y completo** | Un clon enlazado comparte el disco base con la plantilla (rápido, pero depende de ella). Un clon completo copia todo el disco y es independiente. |
| **virtio-win** | Un CD de controladores (drivers) que Windows necesita para ver el disco y la red virtuales de Proxmox. |
| **Huella de un archivo (SHA-256)** | Un código que identifica un archivo. Si dos copias tienen la misma huella, son idénticas. |
| **Suma de verificación (SHA-256)** | La huella de un archivo, de 64 letras y números, que la distribución publica junto a su imagen (por ejemplo, en `SHA256SUMS`). Sirve para comprobar que lo descargado es exactamente lo publicado. Ver [La suma de verificación](#la-suma-de-verificación-sha-256). |
| **Cloud-init** | El programa de las imágenes de servidores que configura la máquina en su primer arranque (usuario, claves, red) con datos que Proxmox le entrega. Ver [Configuración inicial con cloud-init](#configuración-inicial-con-cloud-init). |
| **Imagen cloud** | Un disco ya instalado y mínimo (Ubuntu, Debian, Rocky…) que se publica para servidores. No trae instalador: se importa tal cual y cloud-init lo personaliza al arrancar. |
| **Unidad cloud-init (CloudInit Drive)** | El pequeño disco virtual donde Proxmox deja los datos de cloud-init. Sin él, la máquina no recibe usuario ni red. |
| **Clave SSH pública / privada** | Una pareja de claves para entrar a una máquina sin contraseña. La **pública** (archivo `.pub`) se puede repartir; la **privada** se queda en tu equipo y **nunca se comparte**. ProxLaunch rechaza una privada. |
| **Agente invitado (QEMU guest agent)** | Un programa que corre dentro de la máquina y le cuenta a Proxmox su IP y otros datos. Las imágenes de Ubuntu y Debian no lo traen. Es lo que permite [Esperar la IP](#esperar-la-ip). |
| **Script (snippet)** | Un archivo de texto (normalmente YAML) guardado en un almacenamiento con el contenido «Fragmentos» que cloud-init usa como guion. Lo crea el administrador; ProxLaunch solo lo elige. |
| **DHCP** | La red le da a la máquina su IP automáticamente. |
| **IP fija** | Una IP que eliges tú y que no cambia. Se escribe con su máscara: `192.168.1.50/24`. |
| **IP en serie** | En un lote con IP fija, la primera máquina recibe la IP que escribas y cada una de las siguientes la IP siguiente (`.50`, `.51`, `.52`…). |
| **Máscara de red (`/24`)** | Indica qué parte de la IP identifica la red. `/24` equivale a `255.255.255.0`. |
| **Puerta de enlace** | La dirección del router por el que la máquina sale a otras redes e internet. |
| **DNS** | Servidores que traducen nombres (`pve1.lab.local`) a direcciones IP. |
| **Dominio de búsqueda** | Un sufijo que se añade a los nombres cortos: con `lab.local`, `srv01` equivale a `srv01.lab.local`. |
| **Consola serie / xterm.js** | La consola de texto que esperan las imágenes cloud. Con ella, la consola gráfica (noVNC) de Proxmox se ve en negro: usa xterm.js. |
