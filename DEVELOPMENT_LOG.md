# Registro de desarrollo

Este documento registra cronológicamente los avances técnicos, cambios y etapas de DECK REMOTE AI.

## 2026-12-12

### Fase 1 — Preparación del entorno y repositorio

Estado: Completada.

Actividades:
- Preparación del entorno de desarrollo en Ubuntu.
- Instalación y configuración de Visual Studio Code.
- Instalación y configuración de Git.
- Creación del directorio DECK-REAPER.
- Inicialización del repositorio Git.
- Configuración de la rama principal main.
- Creación de la documentación inicial.

### Fase 1.2 — Documentación inicial

Estado: Completada inicialmente.

Archivos creados:
- README.md
- ARCHITECTURE.md
- DECISIONS.md
- DEVELOPMENT_LOG.md
- .gitignore

## 2026-12-13

### Fase 1.3 — Publicación del repositorio

Estado: Completada.

Actividades:
- Creación del repositorio privado DECK-REAPER en GitHub.
- Configuración del repositorio remoto origin.
- Creación del primer commit.
- Publicación de la rama main en GitHub.
- Configuración del seguimiento entre main y origin/main.

Primer commit:
883a993 — Initial commit: DECK REMOTE AI documentation.

### Fase 1.4 — Consolidación documental

Estado: Completada.

Actividades:
- Actualización del README.md para definir el objetivo, el MVP y las funcionalidades futuras.
- Ampliación del ARCHITECTURE.md para documentar los componentes, la comunicación, la persistencia y los requisitos de seguridad.
- Ampliación del DECISIONS.md para registrar decisiones, tecnologías propuestas y aspectos pendientes de investigación.
- Incorporación de los requisitos de entrega y evaluación del hackathon.
- Auditoría y actualización de .gitignore.
- Validación conjunta de los cinco documentos.
- Comprobación de formato mediante git diff --check.
- Publicación de los cambios en GitHub.

Commit de consolidación:
d9318b7 — docs: consolidate project architecture and documentation.

Observaciones:
- La arquitectura continúa siendo preliminar.
- Python, Django y PostgreSQL todavía requieren validación o aprobación definitiva.
- Los servicios específicos de AWS están pendientes de selección.
- El mecanismo de comunicación entre el backend y el agente remoto está pendiente de investigación.
- La conectividad detrás de NAT y CGNAT requiere pruebas.
- Todavía no existe código funcional de la aplicación.

## Próximos pasos (estado al 2026-12-13)

## 2026-12-14 — Integración local Django, PostgreSQL, frontend y agente

Estado: MVP local integrado; pruebas automatizadas aprobadas con pendientes físicos y cloud.

Actividades:
- Implementación de API Django REST para autenticación, dispositivos, sesiones, operaciones, resultados y auditoría.
- Autenticación web mediante sesión Django/CSRF; token endpoint separado para clientes API.
- Persistencia verificada en PostgreSQL 18 local y compatibilidad SQLite para desarrollo.
- Frontend browser probado contra PostgreSQL: login, panel, dispositivo persistido, inicio/cierre de sesión y solicitud de operación.
- Cliente del agente usa heartbeat saliente autenticado; heartbeat de presencia no consume la cola.
- Agente de control reclama operaciones con estado `running` y envía resultados; la integración HTTP se prueba con `LiveServerTestCase`.
- Validación de payloads para movimiento, botones, teclas y texto; los comandos arbitrarios no están habilitados.
- Pruebas unitarias del mapeo de control con llamadas GNOME simuladas, sin enviar entradas al escritorio.
- Contexto TLS mínimo 1.2 cargado; certificado actual tiene SAN de IP y clave privada con permisos 0600.
- CloudFormation para App Runner/RDS/VPC/Secrets Manager validada en `us-east-1` sin crear recursos.
- Perfil AWS verificado como root; script de despliegue rechaza root.
- Docker no disponible; PostgreSQL nativo instalado y Compose queda como alternativa.

Validación:
- 16 pruebas Django API/integración aprobadas en PostgreSQL y 16 en SQLite.
- 9 pruebas unitarias de agente/cliente/IA y comprobaciones de sintaxis JavaScript aprobadas.
- Persistencia confirmada después de reiniciar Django.
- Playwright verificó login, dashboard, sesión, operación encolada y cierre que cancela solicitudes pendientes.
- Handshake HTTPS local completado con TLS 1.3; contexto de servidor exige TLS 1.2 como mínimo.
- `check --deploy` reporta solo que HSTS `includeSubDomains` y `preload` no están activos; se mantienen pendientes de decisión de dominio.

Pendiente:
- Consentimiento de los portales GNOME para una ejecución manual nueva de captura y control.
- Pruebas físicas de ratón/teclado y móvil Android.
- Relay de pantalla y compatibilidad de control detrás de NAT/CGNAT.
- Rol IAM de despliegue no-root y autorización para cualquier creación de recursos con coste.
- Proveedor IA y credenciales aprobados.

### Auditoría de integración y presencia del agente

- Se añadió una prueba HTTP autenticada que usa `BackendClient` contra el servidor Django de prueba y verifica que el dispositivo cambia de `offline` a `online` y que la API devuelve esa presencia.
- El panel actualiza el estado de dispositivos cada 15 segundos mientras la pestaña está visible.
- Los servicios del agente ahora usan loopback por defecto, aceptan una IPv4 privada configurada y rechazan direcciones wildcard/públicas.
- En esta auditoría el backend no estaba ejecutándose en el puerto 8000, la base PostgreSQL no tenía usuarios ni dispositivos y no había un agente corriendo. El fetch desde la página compartida devolvió `ERR_CONNECTION_REFUSED`; esa página era una vista anterior, no evidencia de conexión actual.
- Se confirmó que los portales GNOME y los plugins GStreamer están disponibles. ScreenCast autorizó una sesión temporal en loopback y levantó el pipeline; no se confirmó un frame MJPEG, y RemoteDesktop/entradas físicas no se iniciaron.
- Se añadieron y ejecutaron 17 pruebas Django API/integración en PostgreSQL y 17 en SQLite, más 12 unitarias de agente/IA/red.
- El frontend pasó comprobación de sintaxis; el servidor Django estaba detenido, así que el fetch de la página compartida fue rechazado y no se atribuyó ese DOM antiguo a una integración activa.
- El agente ahora se documenta como módulo Python (`PYTHONPATH=. python3 -m ...`); ejecutar el archivo directamente no encontraba el paquete raíz.

### Verificación posterior de tailnet, seguridad y backend en ejecución

- Ubuntu (`100.66.9.87`) y POCO F6 (`100.103.217.0`) figuran online. `tailscale ping` respondió en 127 ms vía `192.168.1.12`; esto valida Tailscale, pero no acceso desde datos móviles.
- Tailscale Serve no está habilitado para el tailnet y su consola exige autenticación administrativa. No se añadieron rutas ni se usó Funnel.
- Gunicorn/Django queda escuchando solo en `127.0.0.1:8000`, conectado a PostgreSQL y con redirección/cookies HTTPS seguras. Login devolvió 200 detrás del proxy HTTPS y la solicitud HTTP redirigió a HTTPS.
- PostgreSQL está migrado. La verificación posterior de solo lectura encontró 8 registros de usuario y cero dispositivos; no se inspeccionaron credenciales ni se modificaron datos. El SQLite existente conserva datos de pruebas y no se reutiliza para login ni agente real.
- Hallazgo alto corregido: una sesión ya no puede reasignarse a un dispositivo distinto; las operaciones también verifican que sesión y dispositivo pertenezcan al usuario.
- Hallazgos medios corregidos: valores seguros por defecto en `.env.example` y publicación Compose limitada a loopback; URL directa de control retirada de la API/dashboard, verificación de Origin y redacción del token en logs.
- El acceso a MJPEG se devuelve únicamente al propietario con sesión activa; el frontend detiene el stream al cerrar/cambiar sesión.
- Validación: 21 pruebas Django con SQLite y 16 unitarias aprobaron; regresión específica en PostgreSQL confirmó las restricciones de acceso con rollback de todos los datos de prueba. `pip check`, JavaScript, compilación Python, shell y `git diff --check` pasaron.
- La suite completa de PostgreSQL no se pudo repetir: el rol `reaper` carece de `CREATEDB`; el prompt seguro de sudo no estuvo disponible. El rol no se modificó.
- Los agentes siguen detenidos por falta de un dispositivo/credenciales de agente y autorización GNOME. No se verificaron las credenciales de las cuentas existentes; tampoco se validaron frames ni entrada física.
- Se reprodujo `Failed to fetch`: navegador en HTTP recibió 301 a HTTPS en el listener HTTP de Gunicorn y agotó el tiempo de espera antes de cargar el dashboard. La solución requiere Tailscale Serve, no relajar HTTPS.
- Se corrigió un bypass CSRF en el login DRF y se añadió una prueba. La suite ahora contiene 21 pruebas Django; prueba viva sin CSRF devuelve 403, y CSRF+Referer HTTPS permite llegar a autenticación.
- Diagnóstico de frontend (2026-12-14): la plantilla referenciaba CSS/JS existentes, pero Gunicorn devolvía 404 porque faltaban `STATIC_ROOT`, `collectstatic` y un servidor estático de producción. No hay assets frontend anteriores en el historial Git; se conservó el CSS actual.
- Se añadió WhiteNoise, almacenamiento manifest comprimido, referencias `{% static %}` en las plantillas y `collectstatic` al flujo Docker. Tras recopilar 157 archivos/453 postprocesados, el navegador obtuvo CSS/JS por Tailscale Serve con 200 y aplicó los colores/layout del CSS.
- `tailscale serve status` confirma que `/` apunta a Django en loopback y es tailnet-only; la ruta externa desde el POCO/datos móviles no se ha probado. Los listeners 8765/8766 siguen apagados y no se publicó control.
