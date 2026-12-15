# DECK REMOTE AI

## 1. Descripción

DECK REMOTE AI es un prototipo de productividad laboral cuyo objetivo es permitir que un usuario acceda y administre una computadora propia o expresamente autorizada desde otro dispositivo, especialmente un teléfono móvil.

El proyecto forma parte del **Reto 5 — Productividad laboral** del hackathon y prioriza modularidad, seguridad, validación técnica y documentación honesta del estado de desarrollo.

## 2. MVP experimental

El repositorio contiene prototipos locales para:

- Captura de pantalla autorizada mediante GNOME ScreenCast Portal.
- Transporte de vídeo mediante PipeWire y procesamiento con GStreamer.
- Publicación de la pantalla como flujo MJPEG.
- Control experimental de teclado y puntero mediante GNOME RemoteDesktop Portal.
- Interfaz web adaptable a dispositivos móviles.

Los componentes principales del prototipo están en `prototype/mvp/`.

## 3. Arquitectura

- **Prototipo de captura:** GNOME ScreenCast Portal, PipeWire y GStreamer.
- **Transmisión:** servidor HTTP MJPEG.
- **Control remoto:** GNOME RemoteDesktop Portal y endpoints HTTP.
- **Backend / API:** módulos de aplicación y proxy MJPEG.
- **Infraestructura:** AWS previsto para despliegue, no confirmado como desplegado.

La arquitectura todavía requiere consolidación para producción. El prototipo actual se orienta a pruebas locales y redes autorizadas.

## 4. Estado de desarrollo — 15 de diciembre de 2026

| Componente | Estado |
|---|---|
| Captura de pantalla local | Prototipo implementado; prueba local de visualización documentada |
| Streaming MJPEG | Integración local reportada como satisfactoria |
| Teclado y puntero | Prototipo experimental; validación completa pendiente |
| Backend / proxy MJPEG | En integración; se observó una incidencia upstream que requiere corrección |
| AWS | Integración/despliegue no confirmado |
| Seguridad de producción | Pendiente de endurecimiento y auditoría |

Consulta el informe completo en [docs/INFORME_TECNICO_ENTREGA.md](docs/INFORME_TECNICO_ENTREGA.md).

## 5. Seguridad y uso

Los prototipos dependen de la autorización interactiva de los portales de escritorio. Están destinados exclusivamente a equipos propios o expresamente autorizados. No se deben exponer directamente a Internet ni utilizar en producción sin autenticación robusta, transporte seguro, gestión de sesiones, controles de acceso y pruebas de seguridad.

## 6. Tecnologías

- Python
- GNOME Desktop Portals
- PipeWire
- GStreamer
- HTTP / MJPEG
- Git y GitHub
- AWS (plataforma de despliegue prevista; estado no confirmado)

## 7. Equipo y repositorio

**Equipo:** DECK REAPER  
**Repositorio:** https://github.com/santiagonzalezunite-hash/DECK-REAPER
