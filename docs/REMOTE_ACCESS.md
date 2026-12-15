# Acceso remoto privado con Tailscale

## Arquitectura seleccionada para la primera conexión externa

El cliente POCO F6 y el PC Ubuntu se conectan al mismo tailnet. Tailscale Serve entrega HTTPS de confianza al teléfono y reenvía dentro del PC:

| Acceso desde Firefox | Servicio local |
|---|---|
| `https://<MagicDNS-del-PC>/` | Django en `127.0.0.1:8000` (ruta activa) |
| `https://<MagicDNS-del-PC>/api/devices/{id}/stream/` | Django autentica usuario/sesión y retransmite MJPEG desde `https://127.0.0.1:8765` |
| API de operaciones autenticada | El agente reclama la cola por HTTPS saliente y ejecuta con GNOME RemoteDesktop; su listener auxiliar `127.0.0.1:8766` no se publica |

Serve es privado al tailnet; no es Funnel. No requiere abrir puertos en el router y no depende de la Wi-Fi doméstica. El proxy termina HTTPS con el certificado Tailscale del MagicDNS. Django fija el upstream de vídeo a loopback:8765 y confía únicamente en el certificado local configurado; Firefox recibe el certificado HTTPS de Tailscale, no el autofirmado.

Los listeners HTTPS 8765/8766 se enlazan a loopback por defecto. El agente anuncia su URL MJPEG local; la API solo devuelve la ruta same-origin protegida y nunca el bearer URL. Ratón, teclado y texto se solicitan mediante la sesión autenticada del dashboard y la cola de operaciones del backend.

## Estado inspeccionado

- Tailscale CLI 1.106.5 y `tailscaled` están activos.
- MagicDNS actual de Ubuntu: `reaper.taile4e181.ts.net`; IPv4 Tailscale actual: `100.66.9.87`.
- El peer `POCO F6` figura online en `100.103.217.0`; `tailscale ping 100.103.217.0` respondió desde `poco-f6` en 127 ms vía `192.168.1.12`. Esto no demuestra conectividad desde otra red: la ruta observada usa una dirección LAN.
- `tailscale serve status` muestra `https://reaper.taile4e181.ts.net` (tailnet only) con `/` hacia `http://127.0.0.1:8000`. No hay Funnel ni rutas directas a MJPEG/control; el stream comparte el origen Django.
- Gunicorn/Django escucha en `127.0.0.1:8000` con PostgreSQL, cookies seguras y redirect HTTPS, bajo `deck-backend.service` (habilitado, activo, `Restart=on-failure`). Detrás de Serve, `/login/` responde 200 y el dashboard anónimo redirige a login. WhiteNoise sirve CSS/JS con nombres versionados y respuestas 200.
- El navegador real aplicó `app.807c8d8fcb27.css` (fondo `rgb(16, 20, 25)`) y cargó `auth.b305b552b279.js`; no hubo fallos de recursos estáticos.
- La causa del aspecto HTML básico era que Gunicorn respondía 404 a `/static/css/app.css` y a ambos scripts; no había `STATIC_ROOT`, `collectstatic` ni WhiteNoise. Se corrigió sin reemplazar el CSS existente.
- Smoke test en vivo: `/login/` devuelve 200; el dashboard sin autenticar redirige (302), `/api/devices/` sin autenticar devuelve 401 y la cookie CSRF incluye `Secure` y `SameSite=Lax`. `reaper` inició sesión y abrió el dashboard contra PostgreSQL; Firefox Android sigue sin probarse.
- Diagnóstico previo de `Failed to fetch`: navegar directamente a `https://127.0.0.1:8000/` intenta TLS contra Gunicorn HTTP. El acceso HTTPS correcto es el MagicDNS servido por Tailscale. No se debe desactivar el redirect HTTPS.
- La vista API de login de DRF estaba exenta del middleware CSRF. Se aplicó `csrf_protect` al endpoint y se añadió una regresión. Prueba en vivo: POST sin token 403; token CSRF y `Referer` HTTPS con credenciales ficticias llega a autenticación (401); cookie `Secure`/`SameSite=Lax`.
- PipeWire/GStreamer está autorizado y activo. La captura actual a 960×540/15 FPS produjo 452 frames en 30,046 s (15,01 FPS); 151/152 hashes JPEG fueron distintos en una muestra de 10 s.
- PostgreSQL está activo y migrado. `reaper` es una cuenta regular; su login CSRF y dashboard fueron probados contra PostgreSQL. SQLite contiene datos de prueba separados.
- Tras los timeouts de consentimiento observados inicialmente, GNOME autorizó ambos servicios. `deck-mjpeg.service` y `deck-control.service` están activos; 8765/8766 escuchan solo en loopback. El control notificó `devices=3` (teclado y puntero); no se enviaron acciones físicas en esta prueba. `Linger=yes`; el reinicio del host no se ha probado.
- Gunicorn ahora usa gthread (2 workers × 4 threads, timeout 90 s). Los logs previos demostraron que el worker sync anterior mataba el stream a los 30 s.
- El inventario de dispositivos y sesiones cambió durante actividad concurrente. Se conservaron todos los registros nuevos; no se limpiaron automáticamente.
- La lectura actual de UFW/nftables requiere privilegios root no disponibles; no se cambiaron reglas ni se abrieron puertos.

Las direcciones anteriores son una observación, no configuración permanente. Confirma la dirección con `tailscale status --json` antes de usarla; no uses la IPv4 de casa como dirección del teléfono.

## Preparación

1. `deck-backend.service` ya inicia Django en `127.0.0.1:8000`; el dispositivo ya está registrado. No inicies procesos duplicados.
2. Usa el MagicDNS actual y configura Django:

```bash
export DJANGO_DEBUG=false
export DJANGO_ALLOWED_HOSTS='127.0.0.1,localhost,reaper.taile4e181.ts.net'
export DJANGO_CSRF_TRUSTED_ORIGINS='https://reaper.taile4e181.ts.net'
export DJANGO_SECURE_COOKIES=true
export DJANGO_SECURE_SSL_REDIRECT=true
export DJANGO_SECRET_KEY='<secreto fuerte generado localmente; no compartir>'
```

`SECURE_PROXY_SSL_HEADER` ya está configurado para `X-Forwarded-Proto: https`. Django mantiene su listener en loopback; el navegador usa el origen HTTPS de Serve.

3. Las unidades de agente ya usan un archivo de entorno privado. No definas `DECK_AGENT_MJPEG_PUBLIC_BASE_URL`: el agente debe anunciar el listener HTTPS loopback para que Django pueda aplicar el proxy autenticado. Si ejecutas manualmente el agente, configura:

```bash
export DECK_BACKEND_URL='https://reaper.taile4e181.ts.net'
export DECK_AGENT_BIND_ADDRESS=127.0.0.1
export DECK_AGENT_ID='<agent_id>'
export DECK_AGENT_TOKEN='<agent_token>'
```

4. La ruta HTTPS de Django ya está activa. Verifica antes de tocar nada:

```bash
tailscale serve status
```

No vuelvas a ejecutar `scripts/tailscale-serve.sh` con la ruta `/` ya activa: el script rechaza cualquier configuración preexistente. No añadas rutas para 8765/8766: el proxy Django entrega vídeo por el mismo origen y no se debe exponer directamente el listener bearer. No publiques 8766 ni uses Funnel.

No ejecutes el modo `--stop` durante la operación actual: retiraría la ruta HTTPS de Django.

El dispositivo Ubuntu ya está registrado y la credencial actual vive en un archivo local protegido, fuera del repositorio. Los dos agentes están activos con heartbeats 200; no reinicies sus unidades durante la prueba Android salvo que se detenga un listener.

## Validación desde el POCO F6

El teléfono debe conectarse a Tailscale con la misma identidad/tailnet y permanecer online. Desde datos móviles u otra Wi-Fi:

1. Abrir `https://reaper.taile4e181.ts.net/login/` en Firefox.
2. Iniciar sesión y registrar un dispositivo.
3. Iniciar los dos agentes y aceptar los diálogos de ScreenCast/RemoteDesktop de GNOME.
4. Confirmar que el heartbeat lo cambia a `online` y que la vista MJPEG entrega frames.
5. Iniciar sesión remota; probar primero movimiento y clic en un área de prueba, luego teclado/texto en un campo vacío; cerrar la sesión.

El POCO está online y responde al ping, pero el camino observado usa la LAN y no demuestra acceso desde datos móviles. La ruta Serve está activa dentro del tailnet; no se afirma que Firefox Android haya abierto el dashboard desde una red externa.

## Cloud y alternativas de transporte

- **MVP actual:** Tailscale Serve HTTPS privado para Django está activo. MJPEG/control y el heartbeat del agente requieren un dispositivo registrado y servicios autorizados; no hay WebSocket implementado ni es necesario para la primera conexión privada.
- **AWS IoT Secure Tunneling:** túnel TCP administrado que funciona detrás de NAT y puede transportar los puertos existentes, pero requiere registrar el dispositivo/credenciales y un proxy cliente en el extremo remoto. No es un origen HTTPS directo que Firefox pueda usar por sí solo; no hay túneles ni Things configurados.
- **WSS/WebRTC:** opción para una futura experiencia web sin cliente Tailscale; exige cambiar el agente y el backend a una capa ASGI/WebSocket y diseñar señalización y relay/TURN para vídeo. No se debe presentar como integración actual.

No se abrió ningún túnel AWS ni se desplegaron recursos. AWS STS identificó previamente la sesión como root; la sesión actual expiró. App Runner no está habilitado para este perfil.
