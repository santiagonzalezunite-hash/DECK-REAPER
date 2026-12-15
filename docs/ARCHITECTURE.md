# Arquitectura actual de DECK REMOTE AI

## Alcance y estado

Este documento describe lo implementado y separa explícitamente las capacidades objetivo que todavía no se han probado o desplegado.

## Topología actual

```text
Firefox / navegador
       |
       | HTTPS privado del tailnet
       v
Tailscale Serve :443
       |
       | HTTP de loopback
       v
Gunicorn 127.0.0.1:8000
       |
       +---- Django REST, sesión/CSRF, templates y WhiteNoise
       |
       +---- PostgreSQL local (o SQLite para desarrollo/pruebas)

Agente Ubuntu -- HTTPS REST saliente --> Django
       |                                  |
       |                                  +-- PostgreSQL
       +-- GNOME ScreenCast/PipeWire
       +-- GNOME RemoteDesktop
       |
       +-- MJPEG HTTPS loopback :8765
       +-- control HTTPS loopback :8766

Vídeo:
Firefox -- sesión HTTPS --> Django /api/devices/{id}/stream/
                               |
                               +-- proxy TLS --> 127.0.0.1:8765

Control:
Firefox -- sesión/CSRF --> Django --> cola REST autenticada
                                      ^          |
                                      +-- polling+-- agente --> GNOME RemoteDesktop
                                                   +-- listener auxiliar :8766 (loopback)
```

La ruta observada de Tailscale Serve publica únicamente `/` hacia `http://127.0.0.1:8000`. Es privada al tailnet y no es Funnel. El agente permanece en loopback por defecto; no se deben publicar los puertos de captura o control directamente en Internet.

Gunicorn usa dos workers `gthread`, cuatro threads por worker y timeout de 90 segundos para permitir respuestas MJPEG de larga duración. Los agentes están activos y envían heartbeats; sus listeners siguen limitados a loopback.

## Componentes implementados

### Django

- `backend/config/` configura WSGI, rutas, sesiones, CSRF, seguridad HTTPS y archivos estáticos.
- `backend/api/` contiene endpoints, serializadores y pruebas de login, dispositivos, sesiones, operaciones y autenticación de agente.
- Apps Django presentes: `devices`, `sessions`, `operations` y `audit`; autenticación y usuarios utilizan componentes integrados de Django.
- Django REST Framework usa sesión/CSRF para el navegador y token para clientes autenticados. Las operaciones del agente usan credenciales propias presentadas en headers.
- `backend/apps/authentication`, `users`, `connections`, `monitoring` y `security`, así como algunas carpetas de persistencia/servicios, son actualmente placeholders; no implican funcionalidades separadas.
- WhiteNoise sirve desde `backend/staticfiles`. `collectstatic` genera los nombres versionados utilizados por las plantillas.

### Agente

- `agent/integrations/backend_client.py` implementa heartbeat y polling HTTPS saliente.
- `deck_remote_control.py` usa el portal GNOME RemoteDesktop y limita las operaciones a una lista permitida.
- `deck_mjpeg_server.py` usa GNOME ScreenCast, PipeWire y GStreamer para capturar y codificar MJPEG.
- El stream del dashboard pasa por `backend/api/mjpeg_proxy.py`: valida propietario/sesión/presencia y limita el upstream a HTTPS loopback `127.0.0.1:8765`, con el certificado local fijado. El bearer URL del agente no se entrega al navegador.
- `agent/security/tls.py` configura TLS 1.2 o posterior para los listeners locales. El certificado del agente es de desarrollo, no un certificado público confiable para clientes Android.
- Las carpetas `agent/config`, `execution`, `integrations` y `monitoring` son placeholders o no contienen aún una capa funcional independiente. La ejecución está integrada actualmente en los módulos de comunicación.

### Frontend y datos

- `frontend/templates/` y `frontend/static/` contienen login, dashboard, CSS responsive y JavaScript.
- PostgreSQL es el destino de persistencia. SQLite se utiliza cuando no se configura `POSTGRES_DB`, incluida la suite rápida de API.
- Los modelos de Django están dentro de sus apps; no existe todavía una capa de repositorios separada.

### IA e infraestructura

- `ai/integrations/provider.py` define una interfaz y un proveedor deshabilitado. No hay modelo real configurado.
- `infrastructure/aws/` contiene una plantilla inicial. No hay despliegue AWS ni recursos creados por esta auditoría.

## Flujos y contratos

1. El usuario abre el origen MagicDNS HTTPS desde un dispositivo autorizado del tailnet.
2. Django autentica la sesión web; las solicitudes mutables del navegador usan CSRF.
3. El propietario registra un dispositivo. Django guarda el hash de una credencial aleatoria y muestra el token del agente una sola vez.
4. El agente se conecta hacia Django mediante HTTPS, envía heartbeat autenticado y reclama operaciones pendientes por polling.
5. Django restringe sesiones y operaciones al propietario y al dispositivo correspondiente. El agente devuelve el resultado por HTTPS.
6. La imagen se retransmite como MJPEG desde el agente al endpoint autenticado de Django y llega al navegador por el mismo origen HTTPS de Serve.

No se implementó WebSocket, WSS, WebRTC, TURN ni un relay cloud. El video comparte el origen Serve/Django; el control se solicita por API y se entrega al agente mediante polling autenticado. Serve no publica rutas directas a los puertos 8765/8766.

## Clasificación de diferencias con la estructura objetivo

- **Justificada:** el MVP usa polling REST autenticado en vez de WSS, y mantiene Django en loopback detrás de Tailscale Serve.
- **Incompleta:** hay paquetes placeholder para autenticación, usuarios, monitorización, seguridad, persistencia, servicios y ejecución que aún no tienen responsabilidad implementada.
- **Inconsistente:** `backend/api/views.py` reúne varias responsabilidades y los modelos viven en apps, no en `backend/persistence/`. No se trasladan módulos hasta que una refactorización tenga límites y pruebas claros.
- **Sin evidencia de duplicación o ciclos:** la inspección realizada no justificó mover o reconstruir módulos por esos motivos.

## Arquitectura futura

Tailscale cubre acceso privado para dispositivos autorizados del tailnet; no permite que cualquier navegador de Internet acceda. Para acceso público se necesita un backend HTTPS público con identidad, secretos, monitorización y controles de costos, además de un canal saliente del agente y un relay apropiado para vídeo/control. La opción de transporte público sigue pendiente de diseño y validación. No se debe convertir la ruta privada actual en Funnel como sustituto de esa arquitectura.

## Evidencia operativa

La matriz de pruebas y limitaciones está en [MATRIX.md](./MATRIX.md); la topología privada y las instrucciones de prueba externa están en [REMOTE_ACCESS.md](./REMOTE_ACCESS.md).
