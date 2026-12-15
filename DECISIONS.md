# Registro de decisiones técnicas

Este archivo conserva el registro histórico. Las decisiones vigentes están en [docs/DECISIONS.md](docs/DECISIONS.md); el estado real está en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Este documento registra las decisiones, propuestas y criterios técnicos de DECK REMOTE AI.

Cada entrada identifica su estado para diferenciar las decisiones aprobadas de las tecnologías que todavía requieren investigación.

## Estados utilizados

- Aprobada: decisión aceptada por el equipo.
- Confirmada: configuración o herramienta ya establecida.
- Provisional: decisión temporal pendiente de validación.
- En evaluación: alternativa que requiere investigación.
- Pendiente: decisión todavía no tomada.
- Prevista: implementación planificada, todavía no ejecutada.
- Futura: funcionalidad contemplada para una etapa posterior.
- Requisito externo: condición establecida por el hackathon.

---

## DEC-001: Categoría del hackathon

Estado: Aprobada.

Decisión:
Participar en el Reto 5 — Productividad laboral.

Justificación:
DECK REMOTE AI busca facilitar el acceso y la administración remota de computadoras, resolviendo una necesidad relacionada con la productividad laboral y tecnológica.

## DEC-002: Control de versiones

Estado: Aprobada.

Tecnologías:
- Git.
- GitHub.

Justificación:
Permiten mantener el historial de cambios, controlar versiones, colaborar y recuperar versiones anteriores del proyecto.

## DEC-003: Entorno de desarrollo

Estado: Confirmada.

Herramientas:
- Ubuntu.
- Visual Studio Code.

Justificación:
Constituyen el entorno principal de desarrollo y administración del proyecto.

## DEC-004: Arquitectura modular

Estado: Aprobada como enfoque arquitectónico.

Decisión:
Separar la aplicación en componentes independientes con responsabilidades específicas.

Componentes previstos:
- Backend.
- Frontend.
- Agente remoto.
- Inteligencia artificial.
- Infraestructura.
- Pruebas.
- Documentación.
- Automatizaciones.

Justificación:
Facilitar la mantenibilidad, las pruebas, la separación de responsabilidades y la ampliación progresiva del sistema.

## DEC-005: Lenguaje principal

Estado: Confirmada para el MVP.

Tecnología evaluada: Python.

Uso previsto:
Desarrollo del backend y del agente remoto.

Justificación:
Python se usa en el backend Django y en el agente remoto.

## DEC-006: Framework backend

Estado: Implementada.

Tecnología evaluada: Django.

Justificación:
Proporciona una estructura para desarrollar aplicaciones web y gestionar usuarios, autenticación, permisos y lógica de negocio.

## DEC-007: Tecnologías del frontend

Estado: Implementada para el panel web.

Tecnologías:
- HTML.
- CSS.
- JavaScript.

Uso previsto:
Construcción de una interfaz web adaptable a teléfonos móviles y computadoras.

## DEC-008: Persistencia de datos

Estado: PostgreSQL implementado y probado localmente; SQLite disponible para desarrollo.

Tecnología candidata: PostgreSQL.

Herramienta complementaria prevista: Django ORM.

Justificación:
La aplicación necesita conservar usuarios, dispositivos registrados, sesiones, configuraciones y registros de auditoría.

Las migraciones Django se aplicaron en PostgreSQL 18 local y las pruebas API pasaron contra PostgreSQL. Docker Compose se conserva como alternativa reproducible, pero Docker no está instalado.

## DEC-009: Comunicación remota

Estado: Parcialmente implementada.

Tecnologías:
- HTTPS REST saliente entre agente y backend remoto.
- MJPEG HTTPS y control HTTPS local, respectivamente en los puertos 8765 y 8766.

Justificación:
SSH proporciona un mecanismo de administración remota mediante comunicaciones cifradas.

El agente anuncia estado y consulta operaciones autorizadas mediante polling autenticado. La pantalla se sirve directamente desde el agente; todavía no hay relay remoto y no se garantiza acceso detrás de NAT/CGNAT.

La ruta remota seleccionada para el MVP es Tailscale Serve en HTTPS privado, sin depender de la misma LAN. El dashboard entrega ratón/teclado/texto por operaciones Django asociadas a sesiones autenticadas; el endpoint HTTP de control permanece en loopback y no se publica.

## DEC-010: Agente remoto independiente

Estado: Aprobada como enfoque arquitectónico.

Decisión:
El agente remoto será un componente independiente del backend.

Justificación:
Permitirá separar las funciones ejecutadas en la computadora administrada de la lógica central de la aplicación.

El agente mantiene captura y control como procesos independientes. Su integración backend está implementada mediante un cliente REST saliente.

## DEC-011: Infraestructura cloud

Estado: La plantilla inicial App Runner fue validada, pero el servicio no está habilitado para la cuenta actual (`SubscriptionRequiredException`); AWS permanece en lectura porque STS corresponde a root.

Plataforma: Amazon Web Services (AWS).

Justificación:
El proyecto debe integrarse con servicios AWS para cumplir los objetivos y criterios de evaluación del hackathon.

La plantilla inicial selecciona App Runner, RDS PostgreSQL, VPC Connector, IAM y Secrets Manager. `validate-template` pasó, pero `list-services` devuelve `SubscriptionRequiredException`. El tipo de CloudFormation `AWS::ECS::ExpressGatewayService` está disponible para evaluar una migración; no hay ECS ni RDS desplegados y no se escribieron recursos.

Para acceso remoto inmediato se selecciona Tailscale Serve privado, no una publicación AWS ni Funnel. La comparación de WSS/WebRTC y AWS IoT Secure Tunneling está en `docs/REMOTE_ACCESS.md`.

La integración de AWS representa el 35 % de los criterios de evaluación del evento.

## DEC-012: Inteligencia artificial

Estado: Interfaz desacoplada implementada; proveedor real futuro.

Uso previsto:
- Análisis de registros.
- Interpretación de errores.
- Recomendaciones.
- Asistencia técnica.

Justificación:
Complementar las capacidades de administración remota con herramientas de análisis y asistencia.

`DisabledProvider` indica explícitamente que no hay proveedor configurado y no simula resultados generativos. No hay clave API disponible.

## DEC-013: Desarrollo de un MVP

Estado: Estrategia de desarrollo acordada.

Decisión:
Priorizar una primera versión funcional antes de implementar todas las funcionalidades previstas.

Alcance inicial propuesto:
- Autenticación.
- Registro de computadoras autorizadas.
- Conexión remota segura.
- Acceso a terminal.
- Gestión básica de sesiones.
- Interfaz web adaptable a dispositivos móviles.

Justificación:
El hackathon evalúa el producto funcional y recomienda priorizar un MVP que resuelva correctamente el problema principal.

El alcance definitivo dependerá de las pruebas técnicas y del tiempo disponible.

## DEC-014: Entregables del hackathon

Estado: Requisito externo.

Entregables identificados:
- Título del proyecto.
- Descripción.
- Identificación del reto.
- Repositorio público en GitHub con código y README.
- Enlace a una demo web funcional.
- Vídeo de presentación de máximo cinco minutos.

Justificación:
Cumplir las condiciones oficiales de entrega del hackathon.

El repositorio permanecerá privado durante el desarrollo y deberá revisarse antes de hacerlo público.

## DEC-015: Comunicación entre componentes

Estado: API REST implementada para el MVP.

Decisión:
- Frontend/backend: same-origin REST con sesión Django y CSRF; token endpoint separado para clientes móviles.
- Agente/backend: heartbeat y polling REST autenticado, HTTPS si el backend es remoto.
- No se usa WebSocket en el MVP.

Para el MVP, la comunicación permanece en HTTPS REST polling sobre el tailnet; no hay WSS. Pendiente: verificar Tailscale Serve desde Android y diseñar un relay WebRTC/WSS solo si se elimina la dependencia de Tailscale.

Justificación:
Definir un mecanismo seguro, confiable y viable para administrar computadoras desde Internet.

## DEC-016: Acceso gráfico remoto

Estado: En evaluación.

Alternativa considerada:
Apache Guacamole.

Justificación:
Investigar la viabilidad de incorporar acceso gráfico remoto sin desarrollar desde cero todos los mecanismos de transmisión de pantalla y entrada.

No forma parte del alcance inicial confirmado del MVP.

---

## Tecnologías formalmente descartadas

Hasta la fecha no se ha registrado ninguna tecnología como formalmente descartada.

## Criterio de actualización

Toda decisión técnica importante deberá registrarse con su estado, justificación y posibles consecuencias arquitectónicas.

Las propuestas no deberán presentarse como decisiones aprobadas hasta que hayan sido evaluadas y aceptadas por el equipo.
