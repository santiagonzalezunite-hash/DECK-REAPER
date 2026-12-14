
## 2026-12-14 — Integración de transmisión MJPEG y control remoto

**Estado: RESUELTO — Prueba local satisfactoria.**

### Problema
La pantalla se transmitía correctamente al abrir su URL directamente, pero no aparecía integrada en el panel de control remoto.

### Causa raíz
Se utilizaba el endpoint raíz `/TOKEN/`, que devuelve una página HTML, en lugar del endpoint `/TOKEN/stream`, que entrega el flujo MJPEG.

El panel utiliza un elemento HTML `<img>`, que necesita recibir directamente el flujo de imágenes.

### Solución
Se utilizó la dirección:

`https://IP:8765/TOKEN/stream`

### Arquitectura comprobada
- Puerto 8765: transmisión de pantalla MJPEG mediante HTTPS.
- Puerto 8766: control remoto mediante HTTPS.
- Cliente: navegador Android.
- Interfaz: vídeo, ratón y teclado integrados en una misma página.

### Resultado
Se comprobó la visualización de la pantalla Ubuntu dentro del panel de control remoto.

### Pendiente
- Validación funcional completa de ratón, clics y teclado.
- Autenticación y autorización robustas.
- Gestión de sesiones y expiración de tokens.
- Acceso seguro desde redes externas.
- Integración real con AWS.
