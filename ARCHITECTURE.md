# Arquitectura de DECK REMOTE AI

## 1. Objetivo arquitectónico

Diseñar una aplicación modular que permita a usuarios autorizados acceder y administrar sus propias computadoras remotamente desde otros dispositivos, especialmente teléfonos móviles.

La solución utilizará una interfaz web, un backend central, un mecanismo de comunicación remota y componentes independientes para la administración de los equipos.

La arquitectura deberá priorizar la seguridad, la separación de responsabilidades, la mantenibilidad y la posibilidad de ampliar funcionalidades.

## 2. Arquitectura general

La solución contempla los siguientes componentes:

1. Cliente web: dispositivo desde el cual accede el usuario.
2. Frontend: interfaz de interacción con la aplicación.
3. Backend: lógica principal, autenticación, autorización y coordinación.
4. Persistencia: almacenamiento de usuarios, dispositivos, sesiones y registros.
5. Agente remoto: componente que se ejecutará en la computadora administrada.
6. Infraestructura cloud: servicios necesarios para alojar la aplicación.

El diseño es conceptual y sus mecanismos de comunicación deberán validarse antes de la implementación.

## 3. Componentes

### 3.1. Frontend

Responsabilidad:

Proporcionar la interfaz mediante la cual el usuario interactuará con la aplicación.

Funciones previstas:

- Inicio y cierre de sesión.
- Visualización de dispositivos registrados.
- Administración de conexiones.
- Consulta de sesiones.
- Interacción con la terminal remota.
- Visualización de información del equipo.

Tecnologías en evaluación:

- HTML.
- CSS.
- JavaScript.

La interfaz deberá adaptarse a teléfonos móviles y computadoras.

### 3.2. Backend

Responsabilidad:

Gestionar la lógica principal y coordinar los componentes de la aplicación.

Funciones previstas:

- Autenticación de usuarios.
- Autorización y aplicación de permisos.
- Gestión de usuarios y dispositivos.
- Administración de sesiones.
- Coordinación de conexiones remotas.
- Comunicación con el agente.
- Gestión de registros y auditoría.
- Integración con servicios externos.

Tecnología en evaluación: Python con Django.

El backend deberá exponer interfaces de comunicación para el frontend y los componentes autorizados.

El mecanismo definitivo de comunicación, incluyendo el posible uso de API REST y WebSocket, está pendiente de diseño.

### 3.3. Agente remoto

Responsabilidad:

Ejecutarse en la computadora que el usuario desea administrar y proporcionar capacidades controladas de comunicación y supervisión.

Funciones previstas:

- Identificación del equipo.
- Comunicación con el sistema central.
- Consulta del estado del equipo.
- Ejecución controlada de operaciones autorizadas.
- Aplicación de restricciones de seguridad.
- Gestión de su configuración.

Tecnologías en evaluación:

- Python.
- Servicios del sistema operativo.
- OpenSSH, sujeto al diseño de comunicación.

El agente será independiente del backend.

Su mecanismo de conexión todavía no está definido. Se deberán evaluar conexiones SSH, conexiones salientes cifradas y otras alternativas compatibles con equipos detrás de NAT o CGNAT.

### 3.4. Persistencia de datos

Responsabilidad:

Conservar la información necesaria para el funcionamiento de la aplicación.

Tecnología propuesta: PostgreSQL.

Django ORM se considera para gestionar las operaciones sobre la base de datos.

Información prevista:

- Usuarios.
- Dispositivos registrados.
- Sesiones.
- Configuraciones.
- Registros de auditoría.
- Historial de actividad.

Los modelos y las migraciones deberán organizarse de acuerdo con las aplicaciones Django correspondientes.

La estructura definitiva de la capa de persistencia está pendiente de diseño.

### 3.5. Inteligencia artificial

Responsabilidad:

Incorporar capacidades complementarias de análisis y asistencia.

Funciones futuras posibles:

- Interpretación de registros.
- Análisis de errores.
- Recomendaciones técnicas.
- Asistencia para diagnóstico.

La integración tecnológica todavía no está definida.

La inteligencia artificial no debe tener acceso ilimitado a las operaciones administrativas del equipo remoto.

### 3.6. Infraestructura cloud

Responsabilidad:

Alojar los componentes necesarios para que la aplicación esté disponible desde Internet.

Plataforma prevista: Amazon Web Services (AWS).

Se deberán definir:

- Servicio de alojamiento del backend.
- Infraestructura de red.
- Persistencia y almacenamiento.
- Gestión de secretos.
- Certificados y comunicaciones cifradas.
- Despliegue y monitorización.

Los servicios específicos de AWS todavía no están seleccionados.

## 4. Comunicación entre componentes

El flujo general previsto es:

1. El usuario accede desde un teléfono o computadora mediante un navegador.
2. El frontend se comunica con el backend.
3. El backend comprueba la identidad y los permisos del usuario.
4. El backend consulta la información necesaria de los dispositivos y sesiones.
5. Se establece o utiliza el mecanismo de comunicación autorizado con el equipo remoto.
6. El agente remoto participa en las operaciones permitidas.
7. Los resultados se transmiten al usuario mediante el backend y la interfaz web.
8. Los eventos relevantes quedan registrados.

Este flujo representa el comportamiento esperado. Los protocolos, mecanismos de conexión y gestión de sesiones todavía deben definirse.

## 5. Seguridad

La seguridad deberá contemplarse en todos los componentes.

Requisitos identificados:

- Autenticación de usuarios.
- Autorización basada en permisos.
- Comunicaciones cifradas.
- Gestión segura de credenciales y secretos.
- Identificación de dispositivos autorizados.
- Protección de sesiones.
- Validación de entradas.
- Restricción de operaciones sensibles.
- Registro de eventos y auditoría.
- Protección del agente remoto.
- Gestión de errores sin exposición de información sensible.

No se deberá exponer innecesariamente SSH ni interfaces administrativas directamente a Internet.

Las operaciones remotas deberán ejecutarse únicamente en equipos autorizados y bajo controles definidos.

Las medidas concretas de seguridad deberán documentarse e implementarse antes del despliegue de producción.

## 6. Conectividad y acceso desde Internet

Uno de los desafíos técnicos principales será permitir la comunicación con computadoras que pueden encontrarse detrás de routers, NAT o CGNAT.

Se deberán investigar alternativas que permitan establecer conexiones seguras sin depender de que todos los equipos tengan una dirección IP pública accesible.

No se ha seleccionado todavía un mecanismo definitivo.

La decisión deberá considerar:

- Seguridad.
- Facilidad de configuración.
- Compatibilidad con diferentes redes.
- Rendimiento.
- Costos de infraestructura.
- Capacidad de mantener sesiones remotas.

## 7. Estructura modular prevista

La organización conceptual del repositorio contempla:

- backend/: lógica principal de la aplicación.
- frontend/: interfaz web.
- agent/: componente remoto.
- ai/: análisis y recomendaciones.
- infrastructure/: infraestructura cloud.
- tests/: pruebas.
- docs/: documentación.
- scripts/: automatizaciones.

La estructura interna de cada componente se definirá conforme se implemente.

No se crearán módulos ni capas innecesarias sin una responsabilidad técnica justificada.

## 8. Principios arquitectónicos

- Separación de responsabilidades.
- Modularidad.
- Seguridad desde el diseño.
- Mínimo privilegio.
- Código mantenible.
- Interfaces de comunicación definidas.
- Validación mediante pruebas.
- Documentación continua.
- Evolución progresiva de la arquitectura.

## 9. Estado de la arquitectura

Estado: diseño preliminar en consolidación.

Ya se han identificado los componentes principales y sus responsabilidades generales.

Todavía están pendientes:

- Definición de la comunicación entre frontend y backend.
- Definición de la comunicación entre backend y agente.
- Diseño definitivo de autenticación y autorización.
- Diseño de persistencia.
- Resolución de conectividad detrás de NAT y CGNAT.
- Selección de servicios AWS.
- Definición de la arquitectura de despliegue.
- Validación de las tecnologías propuestas.

La arquitectura se actualizará conforme se investiguen, decidan y prueben las soluciones técnicas.
