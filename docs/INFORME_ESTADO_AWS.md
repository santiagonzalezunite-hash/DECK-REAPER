# DECK REMOTE AI — Informe de estado de entrega

**Fecha:** 15 de diciembre de 2026  
**Equipo:** DECK REAPER  
**Reto:** Reto 5 — Productividad laboral  
**Repositorio:** https://github.com/santiagonzalezunite-hash/DECK-REAPER

## Resumen

DECK REMOTE AI es un prototipo de productividad laboral para acceder y administrar equipos propios o expresamente autorizados desde un dispositivo remoto.

El repositorio contiene prototipos experimentales de captura de pantalla, transmisión MJPEG y control de entrada para uso local/autorizado. El objetivo del trabajo de infraestructura era preparar el despliegue en Amazon Web Services (AWS), pero dicho despliegue no se ejecutó ni quedó validado.

## Trabajo realizado en la preparación de AWS

Según el resultado de la ejecución local de Copilot, se prepararon estos archivos:

- `ecs-express.yaml`: definición de despliegue ECS Express.
- `ecr.yaml`: definición de repositorio de imágenes.
- `ecs-express-passrole.json`: política asociada a PassRole.
- `health.py`: endpoint de comprobación de salud con verificación PostgreSQL.
- `tests.py`: pruebas focalizadas del endpoint.
- `AWS.md`: documentación de infraestructura, restricciones y pasos de despliegue.

**Nota de publicación:** al momento de preparar este documento, estos archivos no aparecen en la rama remota `main`; deben incluirse desde la copia local de trabajo antes de considerar completa su publicación en GitHub.

## Validaciones reportadas por Copilot

El resultado de la ejecución local indica que pasaron:

- Tres pruebas focalizadas del endpoint de salud.
- Django production check.
- Validación sintáctica de YAML y JSON.
- Aserciones de puertos, red y roles.
- Compilación de Python.
- `git diff --check`.

Estas validaciones son resultados reportados por la herramienta durante el trabajo local; no equivalen a una prueba de despliegue en AWS.

## Estado real del despliegue AWS

No se desplegó la aplicación en AWS. En particular:

- No se publicó una imagen de contenedor.
- No se creó un change set ni un stack de CloudFormation.
- No se confirmó un servicio ECS ejecutándose.
- No se generó una URL HTTPS pública.
- El agente no fue probado dentro de AWS.
- El streaming MJPEG continúa dependiendo del proxy local.

Copilot indicó que el perfil AWS `deck-reaper` se identifica como usuario root y utiliza credenciales configuradas manualmente. Por seguridad, no se ejecutaron operaciones de escritura con ese perfil. También indicó que no había una herramienta de construcción de imágenes instalada.

Para continuar se requiere un perfil temporal no-root o AWS IAM Identity Center y un entorno de construcción de imágenes aprobado. Después del despliegue se deben actualizar `ALLOWED_HOSTS` y CSRF para el hostname exacto.

## Costos y restricciones

La estimación incluida en el trabajo local fue de aproximadamente **USD 48–60 mensuales**, con un posible costo adicional de **USD 32,85 mensuales** por NAT Gateway. Son estimaciones, no cargos confirmados ni cotizaciones verificadas de la cuenta.

No fue posible confirmar créditos disponibles ni consumo actual. No se debe crear infraestructura de pago sin presupuesto aprobado y revisión de los costos.

## Limitaciones de seguridad pendientes

Copilot señaló que el registro público de cuentas continúa habilitado. Antes de publicar o utilizar el servicio en un entorno expuesto, se debe revisar el flujo de registro y restringir el acceso según el modelo de autorización del proyecto.

También quedan pendientes:
- Pruebas del agente dentro de AWS.
- Integración del proxy MJPEG con el endpoint desplegado.
- Configuración de hostname, HTTPS, hosts y CSRF.
- Pruebas funcionales de extremo a extremo y revisión de seguridad.

## Conclusión

La entrega incluye trabajo de diseño y preparación técnica para AWS, junto con validaciones locales reportadas. Sin embargo, **la aplicación no quedó desplegada en AWS y no existe una URL pública funcional verificada**. Esta limitación se deja explícita para evitar presentar como completada una infraestructura que no fue creada ni probada.

La siguiente etapa consiste en publicar los archivos de infraestructura y salud preparados localmente, habilitar un mecanismo de autenticación AWS no-root y ejecutar el despliegue únicamente cuando exista autorización presupuestaria.
