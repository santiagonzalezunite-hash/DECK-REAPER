# DECK REMOTE AI

## 1. Descripción

DECK REMOTE AI es una aplicación web orientada a la productividad laboral que busca permitir el acceso y la administración remota de computadoras desde otros dispositivos, especialmente teléfonos móviles.

El proyecto forma parte del Reto 5 — Productividad laboral del hackathon.

Su desarrollo prioriza la seguridad, la modularidad, la mantenibilidad y la documentación técnica.

## 2. Objetivo

Desarrollar una plataforma que permita a usuarios autorizados conectarse a sus propias computadoras desde cualquier lugar con acceso a Internet, mediante una interfaz web y mecanismos de comunicación seguros.

## 3. Alcance del proyecto

### 3.1. MVP — Primera versión funcional

La primera versión se centrará en:

- Autenticación de usuarios.
- Registro de computadoras autorizadas.
- Conexión remota segura.
- Acceso remoto a terminal.
- Gestión básica de sesiones.
- Interfaz web adaptable a dispositivos móviles.

### 3.2. Funcionalidades futuras

Sujetas a viabilidad técnica y tiempo disponible:

- Supervisión del estado de los equipos.
- Administración ampliada de recursos.
- Acceso gráfico remoto.
- Asistencia mediante inteligencia artificial.
- Análisis y recomendaciones sobre eventos del sistema.

## 4. Arquitectura modular

La estructura conceptual del proyecto contempla los siguientes componentes:

- **Backend:** lógica principal, usuarios, autenticación, dispositivos y sesiones.
- **Frontend:** interfaz web y experiencia de usuario.
- **Agent:** componente independiente para la comunicación y administración del equipo remoto.
- **AI:** análisis y recomendaciones mediante inteligencia artificial.
- **Infrastructure:** organización del despliegue y los servicios de AWS.
- **Tests:** pruebas funcionales, integración y seguridad.
- **Docs:** documentación técnica.
- **Scripts:** automatizaciones y herramientas auxiliares.

Esta estructura es un diseño inicial. Los directorios y módulos se crearán progresivamente conforme avance la implementación.

## 5. Tecnologías

### 5.1. Herramientas confirmadas

- Ubuntu: entorno de desarrollo.
- Visual Studio Code: editor.
- Git: control de versiones.
- GitHub: alojamiento del repositorio.

### 5.2. Tecnologías en evaluación

- Python: lenguaje para el backend y el agente remoto.
- Django: framework del backend.
- HTML, CSS y JavaScript: desarrollo del frontend.
- OpenSSH: comunicación y administración remota mediante SSH.
- PostgreSQL: sistema propuesto para la persistencia de datos.

### 5.3. Infraestructura prevista

- AWS: plataforma prevista para el despliegue.
- Los servicios específicos de infraestructura todavía están pendientes de selección.

Las decisiones tecnológicas definitivas se registrarán en DECISIONS.md.

## 6. Seguridad

La seguridad deberá contemplar:

- Autenticación y autorización.
- Comunicaciones cifradas.
- Gestión segura de credenciales.
- Control de sesiones.
- Validación de entradas.
- Restricción de operaciones sensibles.
- Registro de eventos y auditoría.

Estos requisitos deberán diseñarse, implementarse y probarse durante el desarrollo.

## 7. Principios de desarrollo

- Arquitectura modular.
- Separación de responsabilidades.
- Código legible y mantenible.
- Seguridad desde el diseño.
- Pruebas antes de integrar funcionalidades.
- Control de versiones mediante Git.
- Documentación técnica continua.
- Validación de cada componente antes de integrarlo.

## 8. Estado del proyecto

Fase actual: preparación del entorno, planificación y consolidación de la arquitectura.

El repositorio y la documentación inicial están publicados en GitHub. La implementación funcional de la aplicación todavía está pendiente.

## 9. Repositorio

Equipo: DECK REAPER.

Repositorio: https://github.com/santiagonzalezunite-hash/DECK-REAPER
