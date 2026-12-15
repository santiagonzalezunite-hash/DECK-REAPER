# Decisiones técnicas

Este registro contiene decisiones vigentes del MVP. Las propuestas futuras se indican como pendientes, no como capacidades existentes.

## DEC-001 — Django permanece en loopback

**Estado:** confirmado.

Gunicorn escucha en `127.0.0.1:8000`; Tailscale Serve termina HTTPS y reenvía al origen HTTP de loopback. El puerto no se cambia ni se expone directamente. El acceso HTTPS válido es el MagicDNS del equipo, no `https://127.0.0.1:8000`.

## DEC-002 — Acceso inmediato privado mediante Tailscale

**Estado:** activo, tailnet-only.

Serve publica solo Django. No se usa Funnel. Cada cliente necesita pertenecer al tailnet. La prueba desde Firefox Android sobre datos móviles sigue pendiente.

## DEC-003 — Agente con REST saliente para el MVP

**Estado:** implementado, integración real pendiente.

El agente usa HTTPS para heartbeat, polling de operaciones y resultados. No se abren puertos entrantes del router ni se afirma que exista WSS. El polling reduce complejidad del MVP; WSS se evaluará si se requiere transporte persistente.

## DEC-004 — Vídeo MJPEG mediante proxy autenticado

**Estado:** proxy implementado y flujo local medido; validación Android posterior al cambio pendiente.

ScreenCast/PipeWire/GStreamer genera MJPEG en el agente. El navegador usa `GET /api/devices/{id}/stream/`, que verifica usuario propietario, sesión activa y presencia reciente, y el backend retransmite desde HTTPS loopback `127.0.0.1:8765` con certificado local fijado. No se publica una ruta Serve directa ni se entrega el bearer del agente al navegador. La captura produjo 452 frames en 30 s y el generador proxy retransmitió 450 frames/2.550 fragmentos en 30 s. WebRTC/TURN queda como alternativa futura si se necesita menor latencia o acceso público.

## DEC-005 — Consentimiento GNOME obligatorio

**Estado:** requisito operativo.

La captura y el control dependen de permisos del portal GNOME de la sesión de escritorio. Los listeners se mantienen en loopback y no se publica el puerto de control. Las pruebas unitarias con mocks no sustituyen el consentimiento ni la prueba física.

## DEC-006 — PostgreSQL como persistencia objetivo

**Estado:** implementado localmente.

Los modelos y migraciones de Django usan PostgreSQL en el entorno local; SQLite se conserva para desarrollo y pruebas rápidas. Las pruebas de PostgreSQL que crean una base temporal requieren el privilegio `CREATEDB` durante su ejecución.

## DEC-007 — WhiteNoise para estáticos de Gunicorn

**Estado:** implementado.

`collectstatic` genera recursos versionados y WhiteNoise los sirve desde `STATIC_ROOT`. Las plantillas generan las URLs mediante `{% static %}`. El diseño existente se conserva.

## DEC-008 — Modo de producción seguro por defecto

**Estado:** aplicado.

Si `DJANGO_ENV` no está definido, `DJANGO_DEBUG=false` selecciona producción y activa las validaciones de arranque. Si no se especifican esas variables, el modo por defecto continúa siendo desarrollo. `.env.example` declara explícitamente producción.

## DEC-009 — IA desacoplada y deshabilitada

**Estado:** interfaz implementada; proveedor real pendiente.

El proveedor deshabilitado no inventa respuestas ni ejecuta operaciones. La IA futura deberá proponer acciones mediante capacidades autorizadas, nunca obtener acceso irrestricto al agente.

## DEC-010 — AWS solo con identidad de mínimo privilegio

**Estado:** sin despliegue.

La identidad AWS detectada anteriormente fue root. No se realizan escrituras, despliegues ni operaciones que generen costos con esa identidad. Primero se necesita un rol o usuario de mínimo privilegio autorizado.

## DEC-011 — Sin publicación automática en GitHub

**Estado:** pendiente de autorización y revisión.

Se preservan los cambios existentes. No se publica ni se hace público el repositorio hasta revisar el diff completo, los archivos no seguidos y los secretos.

## DEC-012 — Refactorización modular incremental

**Estado:** pendiente.

Los módulos placeholder y el API centralizado se documentan en [ARCHITECTURE.md](./ARCHITECTURE.md). No se mueven archivos hasta que exista una responsabilidad clara y pruebas que protejan la compatibilidad.

## DEC-013 — Agente de captura/control solo en loopback

**Estado:** aplicado en la configuración local.

Los listeners de captura y control permanecen en loopback. `DECK_AGENT_MJPEG_PUBLIC_BASE_URL` se eliminó del entorno privado del agente; Django solo acepta como upstream de vídeo `https://127.0.0.1:8765` y usa el endpoint autenticado same-origin. Serve no publica 8765 ni 8766. Esto evita exponer bearer URLs o puertos de control; la transmisión actual debe repetirse cuando GNOME autorice el agente.
