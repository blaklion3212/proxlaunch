# Registro de cambios

Todos los cambios de ProxLaunch que afectan a quien usa la aplicación se anotan en este archivo. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen el
[Versionado Semántico](https://semver.org/lang/es/). El detalle de cada versión está en las
[releases](https://github.com/blaklion3212/proxlaunch/releases).

## [Sin publicar]

## [0.10.0] - 2026-12-24

### Añadido

- Cuando falta un permiso para usar un mapeo de hardware (PCI o USB) o una CPU personalizada, el formulario muestra la
  orden que debe ejecutar el administrador, con un botón para copiarla. Si te conectas con un token de API, incluye
  también la orden para el token.
- Auditoría opcional de vulnerabilidades conocidas en las dependencias, en los scripts de construcción.
- Registro de cambios (este archivo).

### Cambiado

- La guía recomienda mantener los nodos de Proxmox al día y avisa de una versión de QEMU que puede impedir el arranque
  de máquinas con UEFI.

### Corregido

- Cancelar una subida de archivo surte efecto en menos de un segundo, también mientras se conecta o se espera la
  respuesta del servidor (antes podía tardar hasta dos minutos).
- Si se cancela una subida antes de terminar de enviarla, ProxLaunch ya no dice que la copia quedó en el servidor.
- En el modo avanzado ya no se ofrecen las casillas «TPM 2.0» y «Agente de QEMU» con el origen «disco vacío», en el
  que no se aplican.

## [0.9.2] - 2026-12-13

### Cambiado

- Versión de mantenimiento: código interno más limpio, sin cambios en lo que hace la aplicación ni en su aspecto.

## [0.9.1] - 2026-12-13

### Añadido

- El Resumen indica, para cada disco que se va a crear, si será thin (ocupa solo lo que se escribe) o reservará todo su tamaño.
- Aviso y casilla de confirmación antes de crear discos en un almacenamiento ZFS sin la opción `sparse`.
- El informe final da las órdenes para que el administrador libere la reserva de esos discos; ProxLaunch no las ejecuta.
- Compatibilidad con Proxmox VE 9.3 (rango 8.4 a 9.3), con los almacenamientos «VM Disk» y mensajes claros sobre los números de máquina.

### Cambiado

- Un ZFS sin `sparse` cuenta como grueso al calcular el espacio: si el lote no cabe, es un error y no un aviso.

### Corregido

- Un almacenamiento ZFS ya no se da por thin sin comprobar su configuración.
- Un rango de números de máquina agotado en Proxmox 9.3 ya no impide conectar.
- Un token caducado a mitad de la sesión se explica en lugar de mostrarse como un fallo genérico.

## [0.9.0] - 2026-11-23

### Añadido

- Importar una máquina desde libvirt/KVM a partir de su XML, con vista previa de lo que se traslada y una imagen por disco.
- Tarjetas PCI y dispositivos USB mapeados en el clúster, y CPU personalizadas.
- Servidores ARM64 (experimental, sin probar en un servidor ARM64 real).
- Licencia MIT también en español.

### Cambiado

- La versión mínima de Proxmox VE es la 8.4; con la rama 8 se avisa de que ya no recibe actualizaciones de seguridad.

### Eliminado

- Soporte de Proxmox VE 8.0 a 8.3.

### Corregido

- Sin el privilegio `Sys.Audit`, ahora se avisa antes de crear de que la política de etiquetas puede no verse completa.

## [0.8.0] - 2026-11-23

### Añadido

- **Lotes en el servidor:** volver a encontrar los lotes creados, exportarlos a CSV y deshacerlos con doble control.
- Redes virtuales (SDN) en la lista de redes.
- Firewall de la máquina con grupo de seguridad y políticas de entrada y salida.
- Personalizar la red de las copias de una plantilla, conservando la MAC o generando una nueva.
- Columnas de CSV para la red del clon y el firewall.

### Cambiado

- Los lotes que usan la red del clon o el firewall se guardan en formato 5, que las versiones anteriores no abren.

## [0.7.0] - 2026-11-22

### Añadido

- Configuración inicial con cloud-init al clonar una plantilla (usuario, claves SSH, red, DNS y scripts).
- Esperar la IP de cada máquina, copiarla o exportarla.
- Asistente para crear una plantilla a partir de una imagen cloud.
- Columnas de CSV para cloud-init y para esperar la IP.

### Cambiado

- Los lotes que usan cloud-init o esperar la IP se guardan en formato 4, que las versiones anteriores no abren.

### Seguridad

- Las claves SSH privadas se rechazan y la contraseña de cloud-init nunca se guarda en archivos ni registros.
- La suma SHA-256 es obligatoria al descargar una imagen por `http://` o sin verificar el certificado.

## [0.6.0] - 2026-11-21

### Añadido

- Encender la máquina al terminar y arrancarla con el servidor, con orden y espera de arranque.
- Notas de origen automáticas y notas propias.
- Etiquetas propias, comprobadas contra la política de etiquetas del centro de datos.
- Pool, protección contra borrado y MTU y límite de velocidad por tarjeta de red.
- **Deshacer** puede apagar y desproteger máquinas del lote, con confirmación expresa.
- Columnas de CSV para las opciones nuevas.

### Cambiado

- Los lotes y perfiles que usan las opciones nuevas se guardan en formato 3, que las versiones anteriores no abren.

## [0.5.1] - 2026-11-18

### Añadido

- Guía de usuario en PDF.
- Registro de los cierres inesperados en el archivo de registro de la aplicación.

### Corregido

- Las flechas de los controles se ven en la interfaz.

## [0.5.0] - 2026-11-15

### Añadido

- Primera versión con instaladores para Ubuntu (`.deb`) y Windows.
- Conexión a Proxmox VE con API Token o usuario y contraseña (con segundo factor) y comprobación de la huella del certificado.
- Creación de una máquina virtual en modo básico o avanzado, con tema claro u oscuro.
- Creación por lotes, con validación previa, simulación, progreso, informe y deshacer.
- Perfiles de máquina, lotes guardados e importación desde CSV.
- Origen del sistema operativo: instalar desde ISO, usar un disco existente o copiar una plantilla.
- Guía de usuario.

[Sin publicar]: https://github.com/blaklion3212/proxlaunch/compare/v0.10.0...HEAD
[0.10.0]: https://github.com/blaklion3212/proxlaunch/compare/v0.9.2...v0.10.0
[0.9.2]: https://github.com/blaklion3212/proxlaunch/compare/v0.9.1...v0.9.2
[0.9.1]: https://github.com/blaklion3212/proxlaunch/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/blaklion3212/proxlaunch/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/blaklion3212/proxlaunch/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/blaklion3212/proxlaunch/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/blaklion3212/proxlaunch/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/blaklion3212/proxlaunch/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/blaklion3212/proxlaunch/releases/tag/v0.5.0
