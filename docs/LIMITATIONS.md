# Limitaciones y bloqueos conocidos

## Acceso de usuario

- Django y el dashboard responden por Tailscale Serve; login CSRF real probado con `reaper` en PostgreSQL. No se probó desde Firefox Android/datos móviles.
- Gunicorn está activo con dos workers gthread y cuatro threads por worker bajo `deck-backend.service`, timeout 90 s y `Restart=on-failure`. `Linger=yes`; no se simuló una caída ni se reinició el host.
- Tailscale Serve es privado: cada cliente debe estar autorizado en el tailnet. No es una URL pública para navegadores arbitrarios.
- El POCO F6 figura online, pero la ruta observada previamente usó la LAN. No hay evidencia de acceso desde Firefox con Wi-Fi doméstico desconectado y datos móviles activos.

## Agente y control remoto

- La credencial del agente activo se rotó y el bearer anterior fue rechazado con HTTP 401. Los agentes actuales envían heartbeats HTTP 200; GNOME autorizó ScreenCast y RemoteDesktop.
- Los puertos 8765 y 8766 están escuchando solo en loopback. Tailscale Serve publica Django; MJPEG usa el proxy autenticado same-origin, sin ruta directa.
- Se recibieron 452 frames reales en 30,046 s a 960×540/15 FPS y el generador del proxy retransmitió 450 frames en 30,001 s. No se ha repetido la prueba desde Firefox Android después de corregir los timeouts.
- La ejecución real de ratón, teclado y texto no está probada. Las pruebas unitarias usan mocks de GNOME.
- GNOME ScreenCast/RemoteDesktop requieren consentimiento en la sesión gráfica. La aceptación de captura en una prueba anterior no acredita autorización de control actual.
- La autorización GNOME está activa en esta ejecución; una futura recreación de la sesión ScreenCast puede volver a solicitar consentimiento.
- No se probó reconexión del agente ni la expiración de presencia con un equipo real.
- La rotación/revocación de credenciales cierra sesiones y cancela operaciones pendientes, pero no puede detener una operación que el agente ya reclamó y empezó a ejecutar.
- El navegador accede al vídeo mediante el proxy de Django, que se conecta al agente en loopback; no hay relay cloud, WebSocket, WebRTC o TURN. Acceso desde clientes fuera del tailnet no está resuelto.
- La causa probada del congelamiento era la terminación de los workers sync de Gunicorn a los 30 s (`WORKER TIMEOUT` y 500), agravada por el timeout de lectura de 8 s de `urllib`. Se corrigieron ambos; la validación real de navegador posterior al cambio sigue pendiente.

## Arquitectura y seguridad

- La API y varios serializadores están concentrados en `backend/api/views.py`; las carpetas de servicios, repositorios y algunas apps son placeholders. Se requiere refactorización gradual, no movimiento masivo.
- Login y registro usan `DatabaseCache` PostgreSQL compartida entre workers; sigue siendo un control básico que no sustituye mecanismos antiabuso de una plataforma pública.
- Los tokens API se guardan como SHA-256; los tokens legacy se migran conservando su validez y se elimina su almacenamiento en claro.
- La TLS local del agente usa certificado de desarrollo autofirmado; la confianza en Android no está validada.
- HSTS tiene 300 segundos. `includeSubDomains` y `preload` no están activos.
- No se validó el firewall con privilegios root ni se ejecutó un escáner CVE de dependencias.
- La suite rápida de Django usa SQLite. Las pruebas que crean bases temporales en PostgreSQL requieren privilegio `CREATEDB`.

## Cloud, IA y publicación

- AWS no está desplegado. La identidad detectada previamente fue root, la sesión AWS actual expiró y no debe usarse para crear recursos, modificar IAM o generar costos.
- El template App Runner/RDS solo pasó parseo YAML local tras endurecerlo; su validación de AWS y cualquier inspección remota requieren una sesión vigente de identidad no-root.
- No hay proveedor de IA configurado; `DisabledProvider` es intencional y no simula resultados.
- No se publicó código ni se hizo público el repositorio. Los archivos personales y no seguidos se conservaron.

## Evidencia actual

Ver respuestas HTTP, pruebas automatizadas y estado de servicios en [MATRIX.md](./MATRIX.md). La prueba remota completa requiere iniciar sesión localmente, registrar el agente, autorizar los portales GNOME y probar el POCO desde una red móvil externa.
