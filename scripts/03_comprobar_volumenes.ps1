# Solo muestra nombres, no monta, borra ni copia volúmenes.
$required = @('pset_2_postgres_data','pset_2_kestra_data','pset_2_kestra_tmp','pset_3_mlflow_state')
$all = @(docker volume ls --format '{{.Name}}')
foreach($v in $required) {
  if ($all -contains $v) { Write-Host "[OK] $v" }
  else { Write-Warning "[NO ENCONTRADO] $v" }
}
