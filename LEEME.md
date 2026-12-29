# TreasuryMarket, versión corregida

## Contenido
- `index.html`: web completa, adaptable a móvil.
- `hero.png`: imagen principal.
- `datos.json`: datos iniciales, con fechas e incidencias de conexión.
- `build_site.py`: consulta el Tesoro de EE. UU. y obtiene cierres bursátiles con Yahoo Finanzas y, si falla, Stooq.
- `.github/workflows/publicar.yml`: actualiza y publica aproximadamente cada hora.

## Subirlo a tu repositorio Bonos-Americanos
1. Descomprime el ZIP. **No subas el ZIP como un único archivo**.
2. Entra en tu repositorio `Bonos-Americanos` de GitHub, en la rama que usa Pages (en tu captura: `main`).
3. Sube `index.html`, `hero.png`, `datos.json`, `build_site.py`, `LEEME.md` a la **raíz**, sustituyendo los archivos antiguos del mismo nombre.
4. Es indispensable que el archivo `publicar.yml` esté en `.github/workflows/publicar.yml` (conserva la carpeta oculta al subirlo). Si GitHub no permite subir la carpeta oculta, crea primero `.github/workflows/publicar.yml` con «Crear nuevo archivo» y pega su contenido.
5. Abre **Configuración → Pages → Origen** y selecciona **GitHub Actions** (no «Deploy from a branch»).
6. Abre **Acciones → Actualizar datos y publicar → Ejecutar flujo de trabajo**. Espera a que finalice correctamente y visita la dirección de Pages que ya tienes.

## Qué se ha corregido
- Importación y codificación de símbolos bursátiles; alternativa Stooq cuando Yahoo no responde.
- Lectura de fechas y valores de la fuente oficial; comprobación de que existan cierres reales del año.
- Conservación del último dato válido en el repositorio para evitar borrar datos cuando una fuente falla.
- Publicación con GitHub Actions y permisos para guardar `datos.json`.
- La web muestra la fecha de cada índice y nunca inventa cotizaciones ausentes.

## Limitaciones que siguen existiendo
- **No se puede garantizar** que Yahoo Finanzas o Stooq permitan el acceso automatizado en todo momento. Los proveedores gratuitos pueden bloquearlo; para un servicio profesional estable hace falta un proveedor con licencia.
- La ejecución en este entorno de creación está bloqueada por la política de acceso externo (HTTP 403); eso **no demuestra** que vaya a fallar en GitHub Actions, pero hay que probar allí la primera ejecución.
- El Tesoro no publica un rendimiento oficial de referencia a 15 años. Para ello hace falta integrar bonos individuales o una curva estimada, identificados claramente.
- La variación de los índices es de precio desde el cierre del año anterior, sin dividendos, en moneda local. No es comparable directamente con la tasa anualizada de un bono.
- Los índices se obtienen con cierres diarios, no con precios intradía. Revisar cada hora no significa que la fuente publique valores nuevos cada hora.
- Las tareas programadas de GitHub pueden demorarse y suspenderse por inactividad.

## Fuentes
- https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView
- https://finance.yahoo.com/
- https://stooq.com/
- https://brokerage.ibkr.com/es/trading/products-bonds.php?menu=A

Visual en este archivo generado con Microsoft Copilot.
