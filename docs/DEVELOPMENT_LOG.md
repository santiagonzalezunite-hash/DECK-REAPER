
## Reporte histórico — Integración de transmisión MJPEG y control remoto

**Estado actual: no reproducido en la auditoría remota más reciente.**

### Problema
La pantalla se transmitía correctamente al abrir su URL directamente, pero no aparecía integrada en el panel de control remoto.

### Causa raíz
Se utilizaba el endpoint raíz `/TOKEN/`, que devuelve una página HTML, en lugar del endpoint `/TOKEN/stream`, que entrega el flujo MJPEG.

El panel utiliza un elemento HTML `<img>`, que necesita recibir directamente el flujo de imágenes.

### Solución
Se utilizó la dirección:

`https://IP:8765/TOKEN/stream`

### Resultado reportado históricamente
- Puerto 8765: transmisión de pantalla MJPEG mediante HTTPS.
- Puerto 8766: control remoto mediante HTTPS.
- Cliente: navegador Android.
- Interfaz: vídeo, ratón y teclado integrados en una misma página.

El registro previo afirma que se visualizó la pantalla dentro del panel. En esa auditoría no se obtuvo un frame MJPEG ni se enviaron entradas físicas; por eso no se considera validación vigente ni acceso remoto desde otra red.

### Pendiente
- Validación funcional completa de ratón, clics y teclado.
- Autenticación y autorización robustas.
- Gestión de sesiones y expiración de tokens.
- Acceso seguro desde redes externas; Tailscale Serve está preparado, pero no configurado ni probado desde Android.
- Integración real con AWS.

## 2026-12-14 — Backend y PostgreSQL integrados

- Django REST API y frontend de sesión/CSRF conectados.
- PostgreSQL local instalado, migrado y probado; el usuario de aplicación no es superusuario.
- Se comprobaron persistencia tras reinicio y las pruebas Django contra PostgreSQL.
- El agente usa heartbeat REST autenticado y polling opt-in para no perder operaciones entre procesos.
- El flujo HTTP agente/backend se verificó con prueba de integración y reporte de resultado.
- JavaScript pasó `node --check`; las acciones GNOME se probaron con mocks para evitar enviar teclas o clics al escritorio durante tests.
- HTTPS/TLS 1.2 sigue en los servicios 8765/8766.
- CloudFormation App Runner/RDS/Secrets Manager pasó validación de AWS en `us-east-1`; no hubo despliegue.
- AWS perfil `deck-reaper` autenticó como root; sin escritura ni recursos facturables.

Pendiente: autorización GNOME y pruebas físicas, Android desde una red externa, conexión Tailscale Serve, rol IAM de despliegue y proveedor IA.

## 2026-12-14 — Verificación histórica previa de tailnet y entrada HTTPS

- Ubuntu (`100.66.9.87`) y POCO F6 (`100.103.217.0`) aparecen online; `tailscale ping` respondió en 127 ms vía `192.168.1.12`. La ruta observada no acredita datos móviles.
- PostgreSQL está activo y migrado, pero sin usuarios ni dispositivos reales; no se reutilizaron los datos de pruebas de SQLite.
- Gunicorn conectado a PostgreSQL respondió 200 en `/login/` con `X-Forwarded-Proto: https`; la petición sin ese encabezado redirigió a HTTPS. El listener está limitado a `127.0.0.1:8000`.
- En ese momento Tailscale Serve no estaba habilitado y no se publicaron rutas; el registro posterior de esta bitácora documenta su habilitación.
- Docker y Docker Compose no están instalados. AWS sigue en lectura bajo la identidad root.
- Se bloqueó la reasignación de sesiones a dispositivos de otro propietario y se añadió una comprobación defensiva al encolar operaciones.
- Las URLs MJPEG ahora solo se devuelven al propietario con una sesión activa; la URL directa de control se quitó de la API/UI y el listener 8766 no se publica.
- Se añadió validación estricta de Origin al endpoint de control y redacción del token en sus logs. Los ejemplos de entorno y puertos Compose quedan seguros por defecto.
- Validación: 21 pruebas Django SQLite, 16 unitarias, regresión PostgreSQL en transacción con rollback, comprobaciones JS/Python/shell y `pip check` pasaron. La suite PostgreSQL completa sigue requiriendo `CREATEDB`.
- Recuento posterior de solo lectura: PostgreSQL tiene 8 registros de usuario y cero dispositivos. No se inspeccionaron nombres/credenciales ni se modificaron datos; el login con una cuenta existente no se ha validado.
- Diagnóstico de dashboard: petición HTTP a `/dashboard/` redirige a HTTPS en el mismo puerto de Gunicorn, que no ofrece TLS; el navegador expira antes de ejecutar JavaScript. Serve requiere aprobación administrativa.
- Se eliminó el bypass CSRF del login por la exención de DRF `APIView`, con protección explícita y prueba de regresión; la prueba en vivo sin token devuelve 403.

## 2026-12-14 — Recuperación de archivos estáticos y Serve privado

- Tailscale Serve ahora muestra la ruta HTTPS tailnet-only `/` → `http://127.0.0.1:8000`; no se habilitó Funnel ni se abrieron puertos.
- La consola del navegador confirmó 404 y errores MIME para `app.css` y los scripts. `findstatic` localizaba los archivos, pero Gunicorn no servía estáticos y no había WhiteNoise ni `STATIC_ROOT`.
- Se añadió WhiteNoise con `CompressedManifestStaticFilesStorage`, `STATIC_ROOT`, plantillas con `{% static %}`, y `collectstatic` al Dockerfile. `.dockerignore` excluye el directorio recolectado.
- `collectstatic` copió 157 archivos y postprocesó 453. El reload de Gunicorn fue verificado por el navegador real: login 200, CSS/JS con hash 200, tema oscuro aplicado y cero fallos de recurso.
- La autenticación real sigue sin probarse; no hay dispositivo registrado. Los frames/control físicos no se validan desde el teléfono. Firewall requiere root para consulta; no se modificaron reglas.

## 2026-12-14 — Modo de producción y ciclo de vida de credenciales

- Si `DJANGO_ENV` falta, `DJANGO_DEBUG=false` ahora selecciona `production` y aplica sus validaciones de arranque. Una prueba de regresión confirma que se rechazan cookies inseguras o redirect HTTPS desactivado.
- Se recargó Gunicorn de forma gradual con la nueva selección de entorno; el proceso conserva dos workers y `/login/` responde 200 por loopback proxyado y por Tailscale Serve.
- Se añadieron endpoints autenticados por propietario para rotar y revocar credenciales de agente. La rotación reemplaza el hash y devuelve el nuevo token una sola vez; ambas acciones cierran sesiones activas, marcan offline, borran URLs anunciadas y cancelan operaciones pendientes. Una operación ya reclamada puede continuar y no se presenta como cancelada.
- Validación: 27 pruebas Django con SQLite; 16 pruebas unitarias, 5 omitidas por falta del runtime GI; también `check`, `makemigrations --check`, `pip check`, comprobación sintáctica de JavaScript/Python/shell y `git diff --check`.
- El ciclo de vida de credenciales también pasó una prueba PostgreSQL dentro de una transacción revertida; no quedaron filas sintéticas persistidas.
- Login web, login por token y registro aplican límites por identificador de cliente (5/min y 3/h) con pruebas que verifican `429`. Se configura un único proxy confiable (Serve) para parsear `X-Forwarded-For`; la caché sigue siendo por proceso, no distribuida.
- `auth/token/` aplica `Cache-Control: no-store` incluso en autenticación fallida y throttling; se verificó el 400 con esa cabecera por Tailscale Serve tras recargar Gunicorn.
- Se reemplazó el almacenamiento DRF en claro por tokens SHA-256 con migración que conserva la validez de claves existentes; no había tokens legacy activos en PostgreSQL. El login token rota el bearer y los registros/devices siguen devolviéndolo una sola vez.
- Throttling se trasladó a `DatabaseCache` PostgreSQL; una prueba viva a través de Gunicorn produjo 400×5 y después 429, con `no-store` en todas las respuestas.
- Nueva cuenta `reaper` creada como usuario regular, sin correo ni permisos administrativos. Login CSRF, identidad y dashboard devolvieron 200 contra PostgreSQL; la contraseña se comunicó fuera del repositorio.
- Pruebas actuales: 28 Django API/integración y 17 unitarias (5 omitidas por falta de GI); checks, migraciones, `pip check`, compilación Python, JS, shell y `git diff --check` aprobados.
- No se encontró una unidad systemd de Gunicorn/DECK; el master activo depende del runtime de VS Code. No se configuró persistencia/reinicio automático porque no hay un archivo de entorno de servicio autorizado con los secretos requeridos.
- Se añadieron documentación canónica de arquitectura, decisiones, seguridad y limitaciones en `docs/`. Dos intentos de ScreenCast expiraron esperando consentimiento GNOME; no se inició un listener ni heartbeat. No se tocaron AWS ni GitHub.

## Continuación — servicios, cuentas y estado de validación

- Se creó `deck-backend.service` como servicio systemd de usuario, habilitado y activo con `Restart=on-failure`; PostgreSQL y Tailscale también están activos. El backend escucha en loopback `127.0.0.1:8000`; los listeners 8765/8766 siguen apagados y no hay procesos duplicados. `Linger=no` requiere autorización administrativa para garantizar inicio antes del login tras reiniciar.
- Se creó y verificó la cuenta regular `reaper` contra PostgreSQL mediante login CSRF, identidad y dashboard. La contraseña se comunicó por separado y no se guardó en los archivos del proyecto. Se registró el dispositivo Ubuntu, que sigue offline al no iniciar el agente sin consentimiento GNOME.
- Se endureció el template AWS existente: VPC explícita, hosts y orígenes HTTPS exactos, RDS cifrado y parámetro de SSL PostgreSQL. El YAML parsea localmente; no se realizó validación en AWS ni despliegue porque la sesión expiró y la identidad previamente vista era root.
- Validación actual: 29 pruebas Django, 17 unitarias con GI, comprobaciones Django, migraciones, dependencias, Python, JavaScript, scripts shell, template YAML y `git diff --check` pasaron.
- Se inspeccionaron los logs/status y listeners: Django, PostgreSQL y Tailscale responden; Serve solo enruta `/` a Django. No hay listener de vídeo/control ni prueba desde Firefox del POCO con datos móviles. Se preservaron todos los archivos personales y no se publicaron cambios.

## Continuación — proxy MJPEG same-origin y estado del agente

- Causa raíz del stream intermitente: el heartbeat de control enviaba `mjpeg_url=""` cada segundo y Django sobrescribía la URL anunciada por captura. El backend ahora conserva una URL ya anunciada cuando un heartbeat posterior la omite o la envía vacía.
- El frontend ya no recibe el bearer URL del agente. Añadido `GET /api/devices/{id}/stream/`, que exige usuario propietario, sesión activa y heartbeat reciente; el proxy retransmite MJPEG desde HTTPS en loopback `127.0.0.1:8765`, con validación estricta de host/puerto/ruta y certificado local fijado. El stream comparte el origen de Django/Serve; no existe ni se necesita ruta Serve en 8443.
- Evidencia previa a la rotación: el proceso de captura produjo 120 frames JPEG de 1280×720 a 86,5 FPS y el proxy por Gunicorn/Serve entregó 10 frames multipart reales. Esta evidencia no cubre el nuevo límite 960×540/15 FPS/quality 60 ni el estado tras la rotación.
- Se rotó la credencial del agente activo; el bearer anterior fue rechazado por Django con HTTP 401. Se revocó la credencial del registro offline sospechoso y se cerraron las sesiones asociadas. Los nuevos registros de dispositivos/sesiones que aparecieron durante actividad concurrente se conservaron y no se modificaron.
- Se eliminó del archivo privado del agente la URL pública MJPEG no enrutable. El agente anunciará solo su origen HTTPS loopback; el archivo conserva permisos `0600` y los valores secretos no se registraron.
- Los servicios de agente reiniciados expiraron esperando consentimiento ScreenCast/RemoteDesktop de GNOME. Se detuvieron para evitar reintentos y prompts repetidos; no hay listeners actuales 8765/8766 ni heartbeat con la credencial nueva. Las unidades están habilitadas para `graphical-session.target`. `Linger=yes`; el reinicio del host no se ha probado.
- `deck-backend.service`, PostgreSQL y Tailscale siguen activos; Serve publica únicamente Django. No hay Funnel ni puertos públicos.
- Validación tras el proxy: 33 pruebas API, 17 unitarias, compilación Python, `node --check`, `pip check`, `manage.py check`, `makemigrations --check` y `git diff --check` aprobados. No se probó el POCO con datos móviles, entradas físicas, reconexión del agente ni AWS.

## 2026-12-15 — Diagnóstico y corrección de stream MJPEG congelado

- **Causa raíz demostrada en producción:** los logs de Firefox Android (Firefox 162) muestran `GET /api/devices/15/stream/` con respuesta 200 y varios MB transferidos. A los 30 s, el worker Gunicorn sync por defecto registró `WORKER TIMEOUT`, terminó con `SystemExit: 1` y emitió un segundo resultado 500. La imagen quedaba visible en el navegador aunque el stream ya había muerto; reconectar abría otra solicitud y obtenía una imagen nueva.
- **Segunda causa confirmada:** `urllib.request.urlopen(timeout=8)` aplicaba el timeout tanto a la conexión como a lecturas del cuerpo. Los logs contienen `MJPEG upstream stream ended (TimeoutError)`, tras lo cual el generador finalizaba el stream. Se reemplazó con `HTTPSConnection`: timeout de 8 s para conectar/recibir cabeceras y socket sin read-timeout tras validar el estado. Se conserva `ssl.create_default_context(cafile=...)`, `CERT_REQUIRED` y el certificado local fijado.
- Gunicorn ahora ejecuta 2 workers `gthread`, 4 threads cada uno y `--timeout 90`; el servicio fue reiniciado y `/login/` volvió a responder 200. Systemd también reinició las unidades GNOME dependientes; la autorización persistió y RemoteDesktop confirmó `devices=3` (teclado y puntero).
- La captura activa generó 452 frames reales en 30,046 s (15,01 FPS); intervalos mediana 67 ms, p95 77 ms y máximo 110 ms. En una muestra de 10 s, 151 de 152 hashes JPEG fueron distintos.
- Tras el cambio de timeout, `StreamingHttpResponse` retransmitió el flujo real durante 30,001 s en una sola respuesta: 450 frames, 14,97 FPS, 2.550 fragmentos y 37.936.382 bytes; cero errores de delimitador, longitud o marcadores JPEG. Conexión upstream/header: 7,3 ms.
- El servidor produce `multipart/x-mixed-replace; boundary=deckframe`; cada parte observada contiene `Content-Type: image/jpeg`, longitud correcta y marcadores SOI/EOI. Se añadió una prueba unitaria de servidor que recibe dos partes completas por una única conexión y pruebas del proxy para lectura sostenida sin timeout y verificación TLS.
- Telemetría del proceso activo: `frame_number=2258`, 15,02 FPS, último intervalo 69,5 ms y frame age 0,2 ms. Una única conexión del proxy quedó registrada con duración 30,063 s, 451 frames, 37.993.728 bytes y cierre al abortar deliberadamente el cliente de prueba.
- El dashboard conserva `<img>`, ya no presenta el evento `load` como prueba de continuidad y programa hasta cinco reintentos con backoff solo ante error; no reasigna `src` durante el flujo normal. Se recopiló el JS actualizado.
- Validación: 33 pruebas Django API y 18 unitarias; compilación Python, `node --check`, `pip check`, `manage.py check`, `makemigrations --check` y `git diff --check` aprobados. No se creó ninguna sesión remota nueva.
- El navegador compartido quedó en la página de login. Los logs prueban el fallo anterior en Firefox Android, pero falta la prueba Android posterior a esta corrección y confirmar en pantalla que un cambio de ventana se refleja. No se crearon sesiones remotas adicionales ni se enviaron operaciones de control.
