# Revision de licencias NuGet

El analisis incluye dependencias directas y transitivas
mediante nuget-license 3.0.0.

Se han corregido los metadatos de las siguientes versiones
en .github/license-overrides.json:

| Paquete | Version | Licencia | Fuente |
|---|---|---|---|
| Microsoft.Data.SqlClient.SNI.runtime | 5.1.0 | LicenseRef-Microsoft-SNI | LICENSE.txt incluido en el paquete NuGet |
| Ocelot | 20.0.0 | MIT | https://github.com/ThreeMammals/Ocelot/blob/20.0.0/LICENSE.md |
| BCrypt.Net-Next | 4.0.3 | MIT | https://github.com/BcryptNet/bcrypt.net/blob/4.0.3/licence.txt |
| Microsoft.OpenApi | 1.2.3 | MIT | https://github.com/microsoft/OpenAPI.NET/blob/553061a69b2d8b8b1653f172707409a16f2a9579/LICENSE |
| Validation | 2.4.18 | MS-PL | https://github.com/AArnott/Validation/blob/69e6a2c4f3/LICENSE.txt |

Las correcciones se aplican exclusivamente a las versiones
indicadas. No se excluyen paquetes del analisis.

La licencia de Microsoft es propietaria y establece
restricciones de uso y redistribucion.

xunit.abstractions 2.0.3 conserva la URL original declarada
en sus metadatos NuGet. Dicha URL contiene una licencia
Apache 2.0, aunque no se ha localizado un archivo de licencia
en la etiqueta exacta de esa version.

El pipeline mantiene el bloqueo de licencias GPL y AGPL
segun las reglas configuradas y falla ante errores de
validacion no resueltos.

Este control no constituye una auditoria legal completa.
