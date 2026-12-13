# Registro de decisiones técnicas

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

Estado: Provisional.

Tecnología evaluada: Python.

Uso previsto:
Desarrollo del backend y del agente remoto.

Justificación:
Permite desarrollar aplicaciones web, automatizaciones y componentes de administración de sistemas.

## DEC-006: Framework backend

Estado: Provisional.

Tecnología evaluada: Django.

Justificación:
Proporciona una estructura para desarrollar aplicaciones web y gestionar usuarios, autenticación, permisos y lógica de negocio.

## DEC-007: Tecnologías del frontend

Estado: En evaluación.

Tecnologías:
- HTML.
- CSS.
- JavaScript.

Uso previsto:
Construcción de una interfaz web adaptable a teléfonos móviles y computadoras.

## DEC-008: Persistencia de datos

Estado: En evaluación.

Tecnología candidata: PostgreSQL.

Herramienta complementaria prevista: Django ORM.

Justificación:
La aplicación necesita conservar usuarios, dispositivos registrados, sesiones, configuraciones y registros de auditoría.

La selección definitiva deberá considerar integración con Django, seguridad, mantenimiento y despliegue en AWS.

## DEC-009: Comunicación remota

Estado: En evaluación.

Tecnología considerada: OpenSSH.

Justificación:
SSH proporciona un mecanismo de administración remota mediante comunicaciones cifradas.

La arquitectura definitiva deberá determinar cómo se establecerán las conexiones entre el servidor y las computadoras, considerando NAT y CGNAT.

No se ha aprobado todavía el mecanismo de comunicación del agente remoto.

## DEC-010: Agente remoto independiente

Estado: Aprobada como enfoque arquitectónico.

Decisión:
El agente remoto será un componente independiente del backend.

Justificación:
Permitirá separar las funciones ejecutadas en la computadora administrada de la lógica central de la aplicación.

Su mecanismo de comunicación y sus responsabilidades definitivas están pendientes de diseño.

## DEC-011: Infraestructura cloud

Estado: Prevista.

Plataforma: Amazon Web Services (AWS).

Justificación:
El proyecto debe integrarse con servicios AWS para cumplir los objetivos y criterios de evaluación del hackathon.

Los servicios específicos todavía deben seleccionarse y justificarse técnicamente.

La integración de AWS representa el 35 % de los criterios de evaluación del evento.

## DEC-012: Inteligencia artificial

Estado: Futura.

Uso previsto:
- Análisis de registros.
- Interpretación de errores.
- Recomendaciones.
- Asistencia técnica.

Justificación:
Complementar las capacidades de administración remota con herramientas de análisis y asistencia.

El proveedor, los servicios y el mecanismo de integración todavía no están definidos.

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

Estado: Pendiente de definición.

Aspectos por investigar:
- Comunicación entre frontend y backend.
- Uso de API REST.
- Posible utilización de WebSocket.
- Comunicación entre backend y agente remoto.
- Conexiones salientes seguras.
- Compatibilidad con NAT y CGNAT.
- Administración de sesiones persistentes.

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
