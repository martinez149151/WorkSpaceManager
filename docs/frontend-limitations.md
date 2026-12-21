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
