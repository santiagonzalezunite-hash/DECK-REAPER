# Seguridad

## Alcance

Este documento registra controles observados en el código y en el runtime local. No es una certificación ni una prueba de penetración, y no acredita el acceso desde Android o Internet público.

## Controles presentes

- Django usa `IsAuthenticated` como permiso REST predeterminado; login web con sesión y CSRF.
- El endpoint de login aplica `csrf_protect`; en la prueba anterior, POST sin token devolvió 403.
- Login de sesión/token y registro aplican throttles por identificador de cliente (5 intentos/minuto y 3 registros/hora). Se configura un proxy de confianza (Tailscale Serve) para seleccionar la dirección cliente del último salto; contadores usan PostgreSQL `DatabaseCache` compartida. Prueba viva a través de Gunicorn confirmó el 429 tras cinco intentos, también con varios workers. Las respuestas del endpoint de token usan `Cache-Control: no-store`.
- Las vistas de dispositivos y sesiones limitan los querysets al propietario. La creación de operaciones comprueba propietario, dispositivo y sesión activa.
- El agente usa credenciales aleatorias individuales. Django almacena el hash SHA-256 del token, no el token en claro, y la validación exige agente activo y dispositivo asociado.
- Los tokens API de usuario también se almacenan como SHA-256 en `ApiCredential`; la migración convierte los tokens legacy y elimina sus valores en claro de `authtoken_token`. El endpoint de login token rota el único token por usuario y lo devuelve una sola vez.
- El propietario puede rotar o revocar la credencial. La rotación reemplaza el hash y muestra el token nuevo una sola vez; ambas acciones cierran sesiones y cancelan operaciones pendientes del dispositivo.
- Los payloads de control tienen lista permitida, validación de tipos/rangos y límites de tamaño. El listener de control verifica el origen del navegador y permanece en loopback por defecto.
- Los logs HTTP de captura y control redactan sus tokens de URL; pruebas unitarias verifican que el bearer no aparezca en la línea registrada.
- El proxy MJPEG exige usuario autenticado, sesión activa y heartbeat reciente. Solo acepta `https://127.0.0.1:8765/<token>/stream`, fija la conexión a loopback y verifica el certificado local fijado. El panel recibe una ruta same-origin; no se entrega el bearer del agente ni se publica el puerto 8765 en Serve.
- Los agentes no imprimen la URL MJPEG bearer ni anuncian una URL de control de acceso directo en heartbeat; el control usa la cola autenticada.
- El origen remoto del agente debe usar HTTPS. `get_bind_address()` rechaza wildcard e IPv4 pública.
- No se encontraron en la búsqueda estática realizada usos de SQL crudo, `mark_safe`, `innerHTML`, `eval` o `exec`. Los templates usan el autoescape normal de Django; JavaScript crea nodos y asigna texto con `textContent`.
- Tailscale Serve está limitado al tailnet; no se usa Funnel ni se exponen puertos del router.
- El backend corre bajo `deck-backend.service` de systemd de usuario, con `Restart=on-failure`; usa workers gthread para streams largos y está activo. `Linger=yes`. Las unidades GNOME están activas; 8765/8766 siguen en loopback.

## Configuración activa comprobada

El Gunicorn activo usa `DEBUG=false`, cookies seguras, redirect HTTPS, `ALLOWED_HOSTS` explícito, origen CSRF HTTPS y HSTS de 300 segundos. La clave de Django es aleatoria y tiene 64 caracteres; su valor no se registra aquí.

El modo de arranque ahora infiere producción cuando `DJANGO_DEBUG=false` y `DJANGO_ENV` falta. Se añadió una regresión para impedir que el modo de producción omita las comprobaciones de cookies y HTTPS. El proceso Gunicorn se recargó de forma gradual y `/login/` siguió respondiendo 200.

`manage.py check --deploy` con el entorno de producción activo informa dos recomendaciones: HSTS para subdominios y preload. Se mantienen desactivadas deliberadamente; habilitarlas requiere certeza de que todo subdominio usa HTTPS y una revisión del impacto en clientes.

## Riesgos y controles pendientes

- **Limitación de autenticación:** la creación pública de cuentas requiere revisión antes de un despliegue público; las tasas actuales son límites básicos y no sustituyen detección de abuso/WAF.
- **Credenciales de agente:** las operaciones ya reclamadas/en ejecución no pueden retirarse de forma garantizada al rotar o revocar; el agente puede haber comenzado a ejecutar una operación antes de la invalidación.
- **Backups anteriores:** una copia de la base previa a la migración podría conservar tokens legacy en claro; mantener backups protegidos y rotar tokens si alguna copia se expuso.
- **Certificado del agente:** es un certificado de desarrollo autofirmado. No debe tratarse como certificado de confianza para Android. Tailscale Serve presenta el certificado del frontend; no sustituye un diseño TLS confiable del agente para acceso público.
- **Estado del agente:** los heartbeats reales respondieron HTTP 200 y GNOME autorizó captura, teclado y puntero. No se verificó la actualización continua en Firefox Android después de los cambios; la página compartida actual está en login.
- **Consentimiento GNOME:** durante una fase anterior las solicitudes expiraron; posteriormente se aceptaron. Los listeners activos permanecen enlazados a loopback y no deben exponerse directamente.
- **Protección contra abuso:** `NUM_PROXIES=1` asume que Tailscale Serve es el único proxy y añade la IP real al final de `X-Forwarded-For`; Gunicorn debe permanecer limitado a loopback. `DatabaseCache` comparte contadores entre workers y los persiste en PostgreSQL. `pip check` verifica coherencia de dependencias, no CVEs; no se ejecutó un escáner de vulnerabilidades de dependencias.
- **Disponibilidad/logs:** Gunicorn está supervisado por una unidad systemd de usuario y reinicia ante fallo; no se ha probado una caída forzada ni reinicio del host. `Linger=yes`, pero esto no sustituye la sesión GNOME requerida por los agentes. No se configuró rotación de logs.
- **Streaming largo:** los logs previos demostraron que el worker sync por defecto moría a los 30 s y cerraba la respuesta con HTTP 500. Se cambió a gthread (2×4 threads, timeout 90 s). El upstream usa timeout de 8 s solo para conexión; después se quita el read timeout. No se desactivó la verificación de certificados.
- **Auditoría de cambios:** los archivos nuevos y no seguidos siguen sin publicarse. El escaneo encontró únicamente la clave del certificado de desarrollo local en `agent/security/certificates/server.key`; `.gitignore` la excluye, no está versionada y tiene modo `0600`. No se encontraron identificadores de claves AWS ni tokens GitHub comunes. Los secretos de configuración fuera del repositorio no forman parte de este escaneo.
- **Controles de red del host:** no se inspeccionaron UFW/nftables porque la consulta requiere privilegios no disponibles. No se cambiaron reglas.
- **AWS:** no se hicieron llamadas de escritura. La identidad previamente observada era root y la sesión expiró; el template endurecido solo pasó parseo YAML local. Se requiere una identidad de mínimo privilegio y validación de change set antes de desplegar.

## Reglas operativas

1. No compartir `DJANGO_SECRET_KEY`, contraseñas PostgreSQL ni `DECK_AGENT_TOKEN`.
2. Mantener el listener 8766 en loopback; no publicarlo directamente.
3. Mantener TLS, CSRF y autenticación activos.
4. Aceptar los diálogos de ScreenCast/RemoteDesktop únicamente en el escritorio autorizado.
5. Antes de publicar, revisar todos los archivos seguidos y no seguidos y volver a escanear secretos.
