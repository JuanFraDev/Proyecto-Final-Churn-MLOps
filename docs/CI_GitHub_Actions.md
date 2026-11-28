# PSet #4 — Integración continua de la API

## Objetivo

En cada `push` a `main`, Pull Request a `main` o ejecución manual, GitHub Actions:

1. Descarga el proyecto y verifica que existan `api/`, `src/`, `tests/`, `requirements.txt` y `api/Dockerfile`.
2. Comprueba que no haya archivos `.env`, `secrets/` o claves privadas versionadas en Git (permite `.env.example`). Este control de nombres **no sustituye un análisis de secretos del contenido de los archivos**.
3. Construye la **misma imagen de FastAPI** con `api/Dockerfile`.
4. Ejecuta `pytest` dentro de la imagen, montando los tests como solo lectura.
5. Conserva un informe JUnit en el artefacto `pset4-pytest-junit`.

**Sin secretos:** la batería existente utiliza dobles de prueba para MLflow/Snowflake, así que el workflow no necesita claves de acceso. No crear secretos de Snowflake en GitHub para esta etapa.

**Alcance:** estas son pruebas unitarias y de contrato; no son pruebas de integración real contra MLflow/Snowflake. El despliegue continuo a un servidor o registry y las pruebas extremo a extremo quedan para la siguiente etapa.

## Instrucciones

Colocar `.github/workflows/ci-api.yml` en la raíz de `proyecto_final`, no dentro de `api/` ni `docs/`.

```powershell
cd "C:\Users\Asus\Desktop\Maestria\CienciaDeDatos\proyecto_final"
git status
git add .github/workflows/ci-api.yml docs/CI_GitHub_Actions.md docs/cambios_ci_fragmento.md
git diff --cached --name-only
git commit -m "Add automatic FastAPI tests with GitHub Actions"
git push -u origin main
```

Si `proyecto_final` aún no tiene repositorio Git configurado, crear primero uno vacío en GitHub y conectarlo; no usar el remoto de `pset_3` por accidente.

Luego ir a **GitHub → repositorio → Actions → PSet4 - CI de FastAPI → última ejecución**. El job `Construir API y ejecutar pytest` debe quedar verde y mostrar las nueve pruebas aprobadas; descargar el artefacto JUnit si se necesita conservar evidencia.

Para ejecutarlo manualmente: **Actions → PSet4 - CI de FastAPI → Run workflow**.

## Limitaciones y advertencias

- La imagen usa las dependencias de `requirements.txt` más las del Dockerfile, así que la primera construcción podría tardar; se espera que trabaje desde una copia limpia, sin variables del equipo local.
- El aviso `StarletteDeprecationWarning` mostrado localmente no supone fallo del test.
- No afirmar que CI funciona hasta observar su primera ejecución exitosa en GitHub.
- No subir `.env`, `.env.snowflake`, archivos `.pem`, directorios `secrets/`, volúmenes de Docker ni credenciales en texto plano.
