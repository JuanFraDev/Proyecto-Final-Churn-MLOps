# PSet #4 — Publicar FastAPI en GitHub Container Registry

## Objetivo y alcance

El workflow `.github/workflows/publicar-api-ghcr.yml` se activa solo después de que `PSet4 - CI de FastAPI` termina con éxito para un `push` a `main` del repositorio original. Publica **la API FastAPI**, no el entorno completo de Kestra, Spark, dbt o MLflow. No realiza despliegue automático a un servidor y no necesita credenciales de Snowflake. El `Dockerfile` de la API solo copia `requirements.txt`, `src/` y `api/`.

Se publica una imagen en `ghcr.io/juanfradev/proyecto-final-churn-mlops-api`, con las etiquetas `latest` y `sha-<commit completo>`. El workflow registra el digest de la imagen como evidencia. `latest` solo se actualiza si el commit de CI sigue siendo la punta de `main`.

## Archivos a copiar

Extraer en la raíz `proyecto_final/`, conservando la estructura:

- `.github/workflows/publicar-api-ghcr.yml`
- `.dockerignore`
- `docs/PASO17_GHCR.md`

No reemplazar `.github/workflows/ci-api.yml`: ambos workflows trabajan de forma encadenada. Si ya existe `.dockerignore`, revisar y fusionar en lugar de sobrescribir sin inspección.

## Validación local antes de publicar

En PowerShell, desde `proyecto_final`:

```powershell
git status --short
git add .github/workflows/publicar-api-ghcr.yml .dockerignore docs/PASO17_GHCR.md
git diff --cached --check
git diff --cached --name-only
git commit -m "Publish FastAPI image to GHCR after successful CI"
git push origin main
```

### Verificaciones en GitHub

1. Abrir `Actions` y verificar que **PSet4 - CI de FastAPI** termine con éxito para el commit nuevo.
2. Abrir **PSet4 - Publicar API en GHCR**, que se iniciará después de CI. Verificar que el job **Publicar imagen validada** finalice en verde.
3. En el perfil del usuario de GitHub, abrir **Packages**. Buscar `proyecto-final-churn-mlops-api` y verificar etiquetas y digest. Según el tipo de asociación y configuración, el paquete puede ser privado inicialmente, aunque el repositorio sea público.
4. Para que un evaluador pueda descargarla sin credenciales: abrir el paquete, ir a **Package settings** y cambiar la visibilidad a **Public**, únicamente si el contenido de la imagen es apto para publicación.

### Descarga de prueba

Cuando el paquete sea público:

```powershell
docker pull ghcr.io/juanfradev/proyecto-final-churn-mlops-api:latest
```

También se puede fijar una versión con `sha-<commit completo>`, o utilizar el digest del workflow. Si sigue privado, el `docker pull` anónimo puede fallar por permisos; no es evidencia de una compilación defectuosa.

## Seguridad y limitaciones

- Se utiliza el `GITHUB_TOKEN` efímero del workflow con `packages: write`; **no crear PAT ni agregar claves Snowflake** para publicar.
- El evento `workflow_run` descarta PRs, ramas distintas de `main`, y ejecuciones no exitosas. Solo construye un commit de un `push` validado por CI.
- `.dockerignore` impide enviar archivos sensibles al **contexto de construcción**; no reemplaza una inspección de secretos dentro de `src/`, `api/` o `requirements.txt`.
- Se distribuye la imagen de FastAPI; por sí sola no funciona como sistema completo: la inferencia del Champion necesita MLflow y la persistencia necesita Snowflake y sus credenciales configuradas en **el entorno de ejecución**, nunca dentro de la imagen.
- La configuración actual es una publicación de artefacto (CD parcial), **no** un despliegue automático ni prueba funcional integrada con MLflow/Snowflake en un entorno remoto.
- Un rollback completo de despliegue debería fijar versiones o digests, en vez de depender de `latest`.
