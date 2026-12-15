# Contrato HTTP de DECK REMOTE AI

Base local: `http://127.0.0.1:8000/api/`. El acceso remoto actual usa el origen HTTPS MagicDNS de Tailscale Serve, limitado al tailnet. Serve publica Django; no hay un despliegue AWS.

## Identidad

- `POST auth/login/` — sesión web; JSON `{"username":"...","password":"..."}`. Requiere cookie y encabezado CSRF.
- `POST auth/logout/` — termina la sesión Django; requiere CSRF.
- `GET auth/me/` — devuelve el usuario autenticado.
- `POST auth/token/` — valida credenciales y rota el único token API del usuario; guardarlo localmente, se devuelve una sola vez y se almacena como hash.
- `POST auth/register/` — registra usuario para cliente API y devuelve un token. Aplicar HTTPS fuera de loopback.

Login de sesión y login de token se limitan a 5 intentos por minuto; el registro, a 3 solicitudes por hora por identificador de cliente. La extracción de IP confía en un único proxy (Tailscale Serve) y Gunicorn debe permanecer en loopback. PostgreSQL `DatabaseCache` comparte contadores entre workers.

La API acepta `Authorization: Token <token>` o una sesión Django. Los recursos de usuario se filtran por propietario.

## Dispositivos

- `GET devices/` — enumera dispositivos propios y presencia.
- `POST devices/` — JSON `{"name":"PC","platform":"linux"}`. Devuelve `agent_id` y `agent_token` una sola vez; guardar el token fuera del código.
- `GET/PATCH/DELETE devices/{id}/` — administrar un dispositivo propio.
- `GET devices/{id}/stream/` — transmite MJPEG mediante Django; exige sesión de usuario activa, dispositivo propio, agente online y heartbeat reciente. El API devuelve esta ruta relativa, nunca el bearer URL local del agente.
- `POST devices/{id}/credentials/rotate/` — solo propietario; rota la credencial y devuelve el nuevo token una sola vez con `Cache-Control: no-store`. Cierra las sesiones activas, cancela operaciones pendientes y marca el dispositivo offline.
- `POST devices/{id}/credentials/revoke/` — solo propietario; revoca la credencial, cierra sesiones activas y cancela operaciones pendientes. Una operación que ya empezó puede continuar.

## Sesiones y operaciones

- `GET/POST sessions/` — listar o iniciar sesión; POST JSON `{"device":1}`.
- `DELETE sessions/{id}/` — cierra sesión y cancela operaciones pendientes.
- Las sesiones remotas activas vencen después de una hora; se audita el vencimiento y las operaciones pendientes se marcan fallidas. Las sesiones históricas sin `started_at` no se expiran automáticamente.
- `GET/POST operations/` — consultar o crear solicitud mediante JSON `{"session":1,"action":"text","payload":{"text":"hola"}}`.
- `GET operations/{id}/` — consultar estado y resultado de una solicitud propia.

Acciones permitidas: `status`, `move` (`dx`, `dy` finitos y dentro de rango), `button` (`left`, `right`, `middle`; `state` 0/1), `key` (`keysym`, `state` 0/1), `text` (máximo 512 caracteres) y `clear`. No existe ejecución de comandos de terminal. Las acciones requieren una sesión activa y el dispositivo debe pertenecer al usuario; la sesión no puede reasignarse después de crearla.

Estados de operación: `pending`, `running`, `succeeded` y `failed`.

## Agente

El agente usa encabezados `X-Deck-Agent-ID` y `X-Deck-Agent-Token`.

- `POST agent/heartbeat/` — actualiza presencia y URLs HTTPS del agente. Las URLs vacías se tratan como campos no enviados, para que el heartbeat de control no borre el anuncio del servicio MJPEG. El proxy de vídeo acepta solo upstream HTTPS en `127.0.0.1:8765`; la URL directa no se devuelve al navegador.
- `POST agent/heartbeat/?include_operations=true` — reclama hasta 25 solicitudes pendientes; la presencia de captura no consume la cola.
- `GET agent/operations/{id}/` — consulta solicitud del dispositivo autenticado.
- `POST agent/operations/{id}/` — reporta JSON `{"status":"succeeded","result":{...}}` o `failed`.

Errores comunes: `400` entrada o relación no válida, `401` identidad/credencial inválida, `403` CSRF/permisos, `404` recurso no disponible para esa identidad, `409` conflicto como usuario duplicado o transición inválida, `413` resultado demasiado grande.
