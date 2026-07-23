# Control de Productos de Aseo y Mantención — versión nube

Esta versión reemplaza `localStorage` por una base PostgreSQL externa, manteniendo la interfaz original.

## Arquitectura gratuita

- Render Free: aplicación FastAPI.
- Neon Free: PostgreSQL.
- GitHub: código fuente.

## Archivos principales

- `main.py`: backend, login y API.
- `static/index.html`: interfaz original adaptada para guardar en la nube.
- `render.yaml`: configuración de Render.
- `requirements.txt`: dependencias.

## Variables de entorno en Render

- `DATABASE_URL`: cadena pooled de Neon, sin comillas ni `psql`.
- `APP_PASSWORD`: contraseña de acceso a la app.
- `SECRET_KEY`: Render la genera automáticamente.
- `PYTHON_VERSION`: 3.13.5.

## Migración automática

Al abrir la nueva app desde el mismo navegador donde todavía existen datos en `localStorage`, preguntará si deseas transferirlos a PostgreSQL.

## Verificación

Visita `/health`. Debe responder:

```json
{"status":"ok","database":"postgresql"}
```
