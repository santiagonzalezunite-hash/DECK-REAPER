# Arquitectura de DECK REMOTE AI

## 1. Objetivo arquitectónico

Construir una solución modular que permita administrar equipos remotos mediante conexiones autenticadas y cifradas.

## 2. Componentes previstos

### 2.1 Frontend
Responsable de la interfaz de usuario y de la interacción con el sistema.

Tecnologías en evaluación:
- HTML
- CSS
- JavaScript

### 2.2 Backend
Responsable de:
- Autenticación.
- Autorización.
- Gestión de usuarios.
- Administración de sesiones.
- Coordinación de conexiones remotas.

Tecnología en evaluación: Django.

### 2.3 Equipo remoto
Componente que se ejecutará en el equipo autorizado y permitirá establecer las capacidades de administración remota.

Tecnologías en evaluación:
- Python.
- OpenSSH.
- Servicios del sistema operativo.

### 2.4 Infraestructura cloud
Responsable de alojar los componentes web y los servicios necesarios para la solución.

Plataforma prevista: AWS.

## 3. Seguridad

La arquitectura deberá contemplar:

- Autenticación robusta.
- Autorización por usuario.
- Comunicaciones cifradas.
- Gestión segura de credenciales.
- Registro de eventos.
- Validación de entradas.
- Restricción de operaciones sensibles.

## 4. Estado arquitectónico

Esta arquitectura es preliminar. Se actualizará conforme se validen las decisiones técnicas.
