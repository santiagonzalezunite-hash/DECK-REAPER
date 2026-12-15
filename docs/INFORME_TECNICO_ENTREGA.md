# Informe técnico de entrega — DECK REMOTE AI

**Fecha:** 15 de diciembre de 2026  
**Equipo:** DECK REAPER  
**Reto:** Reto 5 — Productividad laboral  
**Repositorio:** https://github.com/santiagonzalezunite-hash/DECK-REAPER

## 1. Resumen ejecutivo

DECK REMOTE AI es un prototipo orientado a la productividad laboral cuyo objetivo es permitir que un usuario acceda y administre una computadora propia o expresamente autorizada desde otro dispositivo.

El trabajo publicado contiene un MVP experimental de transmisión de pantalla y control remoto en red local. El historial del repositorio registra la incorporación de dos componentes Python: un servidor de transmisión de pantalla MJPEG basado en GNOME ScreenCast, PipeWire y GStreamer, y un componente de entrada remota mediante GNOME RemoteDesktop Portal. También se documentó una prueba local satisfactoria de visualización de pantalla Ubuntu en un navegador Android.

La integración con AWS fue abordada como parte del despliegue previsto, pero no se dispone de evidencia suficiente para afirmar que la aplicación haya quedado desplegada y accesible desde AWS. Durante la revisión se observó una consulta de AWS Cost Explorer que devolvió `DataUnavailableException` al intentar obtener datos de costos. Esa respuesta significa que los datos solicitados no estaban disponibles; por sí sola no demuestra un fallo de autenticación, desconexión general de AWS ni despliegue exitoso.

## 2. Objetivo

Desarrollar un sistema que facilite la administración remota de equipos autorizados, con foco en acceso desde dispositivos móviles, transmisión de pantalla y control de entrada, manteniendo la seguridad y el consentimiento explícito del usuario del equipo administrado.

## 3. Funcionalidades y componentes incorporados

### 3.1. Transmisión de pantalla

El prototipo `prototype/mvp/deck_mjpeg_server.py` utiliza:
- GNOME ScreenCast Portal para solicitar al usuario autorización para capturar la pantalla.
- PipeWire como transporte de los frames de vídeo.
- GStreamer para procesar y codificar los frames en JPEG.
- Un servidor HTTP que publica el flujo como MJPEG.
- Un token aleatorio en la ruta para evitar que la URL sea completamente predecible.

El historial de desarrollo documenta una prueba local satisfactoria de visualización de la pantalla Ubuntu dentro de un navegador Android. El prototipo está orientado a uso en una red local y no debe exponerse directamente a Internet.

### 3.2. Control remoto de entrada

El prototipo `prototype/mvp/deck_remote_control.py` utiliza GNOME RemoteDesktop Portal para solicitar autorización de teclado y puntero, y expone endpoints HTTP para movimientos y eventos de entrada desde una interfaz web adaptable a móvil.

El control de entrada debe considerarse experimental. La documentación del proyecto registra como pendientes la validación completa de movimientos, clics y teclado, además de controles robustos de autenticación, autorización y sesiones.

### 3.3. Backend y proxy MJPEG

En la sesión de desarrollo del 15 de diciembre se observaron cambios locales en módulos `backend/api/mjpeg_proxy.py` y `backend/api/views.py`. La terminal mostró trazas relacionadas con una URL upstream y una excepción de proxy MJPEG. Por tanto, ese camino de integración requiere corrección y pruebas adicionales antes de considerarse validado.

### 3.4. Seguridad

Los prototipos usan los portales de escritorio que presentan solicitudes de autorización al usuario. Sin embargo, no deben considerarse listos para producción. Quedan pendientes, como mínimo:
- Autenticación y autorización robustas de usuarios y dispositivos.
- Protección de las sesiones y expiración/revocación de tokens.
- HTTPS correctamente configurado para el acceso remoto.
- Validación y límites de entradas.
- Restricción de exposición de servicios y puertos.
- Auditoría y pruebas de seguridad.
- Diseño de conectividad externa que contemple NAT/CGNAT sin abrir interfaces administrativas de forma insegura.

## 4. Estado de AWS

AWS es la plataforma prevista para el despliegue del proyecto. Durante la sesión de integración se observaron verificaciones relacionadas con ECS, CloudFormation, roles de IAM e imágenes de contenedor.

A la fecha de este informe no se dispone de una salida verificable que confirme simultáneamente:
- Un servicio ECS en estado estable con tareas en ejecución.
- Una URL pública o endpoint accesible de la aplicación.
- Una prueba HTTP de extremo a extremo contra esa URL.
- La integración operativa de los componentes del prototipo en ese entorno.

La consulta de Cost Explorer falló con `DataUnavailableException` y un mensaje que indicaba que los datos de costos no estaban disponibles todavía. Por ello no se puede usar esa consulta como prueba de despliegue ni de desconexión de AWS.

**Estado de AWS para esta entrega: integración/despliegue no confirmado.** No se afirma que AWS esté conectado funcionalmente ni que la aplicación se encuentre publicada en la nube. La falta de créditos o de disponibilidad de datos de costos limita la posibilidad de completar y validar el despliegue dentro del alcance actual. Cualquier recurso existente debe revisarse y detenerse/eliminarse según corresponda para evitar cargos inesperados; no se deben crear recursos de pago para intentar completar esta entrega.

## 5. Pruebas y evidencias

| Área | Evidencia disponible | Estado |
|---|---|---|
| ScreenCast / PipeWire | Prototipo de captura implementado y registrado en Git | Prueba local de visualización documentada; validación integral reciente pendiente |
| MJPEG | Endpoint de flujo `/TOKEN/stream` documentado | Visualización local integrada reportada como satisfactoria |
| Control remoto | Prototipo de teclado y puntero mediante RemoteDesktop Portal | Experimental; validación completa pendiente |
| Backend / proxy | Código y trazas de integración visibles en el entorno de desarrollo | Error upstream observado; requiere corrección |
| AWS | Comandos de inspección ECS/CloudFormation/IAM ejecutados; Cost Explorer sin datos disponibles | Despliegue no confirmado |
| Seguridad | Solicitudes de autorización de los portales y tokens en prototipos | Controles de producción pendientes |

## 6. Limitaciones conocidas

1. El MVP se ha probado principalmente en entorno local/red local.
2. La compatibilidad y conectividad desde redes externas no están validadas.
3. La autenticación, autorización y administración de sesiones necesitan endurecimiento.
4. La integración backend-proxy MJPEG presenta una incidencia observada en la sesión de entrega.
5. La infraestructura AWS y el acceso público al sistema no están confirmados.
6. No se debe utilizar este prototipo en un entorno de producción ni exponer sus puertos directamente a Internet.

## 7. Próximos pasos técnicos

1. Corregir y probar el proxy MJPEG con el endpoint upstream correcto y validación de respuestas.
2. Ejecutar pruebas de extremo a extremo del streaming y de teclado/puntero en un entorno local autorizado.
3. Incorporar autenticación/autorización robustas, gestión de sesiones y transporte seguro.
4. Definir la arquitectura de despliegue AWS según los créditos y límites presupuestarios disponibles.
5. Desplegar únicamente cuando exista presupuesto confirmado y validar servicio, tareas y endpoint HTTP.
6. Añadir pruebas automatizadas y documentación de operación/seguridad.

## 8. Conclusión

El proyecto cuenta con un prototipo experimental de transmisión de pantalla y control remoto en red local, con evidencia registrada de visualización local en navegador Android. El trabajo constituye una base técnica para continuar el MVP.

La conexión y el despliegue en AWS no se consideran completados ni verificados en esta entrega. Se deja esta limitación expresamente documentada para mantener la trazabilidad técnica del proyecto y evitar presentar como funcional una infraestructura cuya disponibilidad no ha sido demostrada.

---
**Documento preparado para la entrega técnica del proyecto DECK REMOTE AI.**
