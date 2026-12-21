# Limitaciones del frontend

Durante la preparación de la POC se han identificado las
siguientes limitaciones en WebApp:

- Incompatibilidad entre react-scripts 5.0.1 y TypeScript 5.
- Ausencia de un fichero de bloqueo de dependencias.
- Dependencias obsoletas.
- Ausencia de public/index.html y src/index.tsx.
- Ausencia de tsconfig.json.
- No se han encontrado pruebas automatizadas.

Se ha corregido la resolución de dependencias utilizando
TypeScript 4.9.5 y se ha generado package-lock.json.

El pipeline utiliza npm ci --ignore-scripts para realizar
instalaciones reproducibles sin ejecutar scripts de instalación.

La instalación de dependencias se ha validado correctamente.
La compilación permanece bloqueada por la ausencia de
public/index.html.

La reconstrucción del frontend queda fuera del alcance
de la POC, centrada en BookingService.

## Separacion del alcance de la POC

Los cambios experimentales del frontend se conservan en la rama
fix/frontend-dependencies, a partir del commit b64d8fb.

Durante su validacion, Dependency Review y Grype detectaron
vulnerabilidades en las dependencias npm resueltas.

Se restaura WebApp a su estado original para mantener la POC
centrada en BookingService. Las vulnerabilidades detectadas
y los problemas de compilacion quedan pendientes de resolucion.

El workflow mantiene la deteccion de cambios de WebApp y exige
un lockfile para futuras modificaciones. No se desactivan los
controles de seguridad.
