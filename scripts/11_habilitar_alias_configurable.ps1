# Patch intencionalmente minimo: deja 'champion' como valor predeterminado.
# El script falla si la version de api/modelo.py difiere del patron conocido.
$ErrorActionPreference = 'Stop'
$Ruta = Join-Path (Get-Location) 'api\modelo.py'
if (!(Test-Path $Ruta)) { throw "No existe $Ruta; ejecuta desde proyecto_final." }
$Texto = [IO.File]::ReadAllText($Ruta)
$Anterior = "ALIAS = 'champion'"
$Nuevo = "ALIAS = os.getenv('API_MODEL_ALIAS', 'champion')"
if ($Texto.Contains($Nuevo)) {
    Write-Host '[OK] API_MODEL_ALIAS ya esta habilitado. No se modifico el archivo.'
} elseif ($Texto.Contains($Anterior)) {
    if ([regex]::Matches($Texto, [regex]::Escape($Anterior)).Count -ne 1) {
        throw 'Se encontro mas de una coincidencia; no se realiza el cambio.'
    }
    $Texto = $Texto.Replace($Anterior, $Nuevo)
    [IO.File]::WriteAllText($Ruta, $Texto, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host '[OK] Alias configurable habilitado con default champion (sin cambiar alias real).'
} else {
    throw 'El archivo api/modelo.py no coincide con el original. Revisarlo manualmente; no se hicieron cambios.'
}
Select-String -Path $Ruta -Pattern '^ALIAS\s*=' | ForEach-Object { Write-Host $_.Line }
