# Revision de la baseline de Gitleaks

El analisis inicial del historial identifico 43 coincidencias:

- 30 contraseñas de conexion SQL.
- 4 contraseñas SA en CI.
- 3 cabeceras de autenticacion curl.
- 2 credenciales curl.
- 2 posibles claves API.
- 2 secretos JWT.

Los hallazgos pertenecen al historial heredado del repositorio.
Se han identificado sus archivos, lineas y reglas de deteccion.

La baseline permite diferenciar los hallazgos historicos
de los nuevos introducidos durante la POC.

La contraseña SA utilizada en los despliegues de la POC
se gestiona mediante GitHub Secrets.

No se ha verificado la validez ni la revocacion de todas
las credenciales historicas. Su revision individual queda
pendiente. La baseline no constituye una remediacion de
los secretos previamente publicados.
