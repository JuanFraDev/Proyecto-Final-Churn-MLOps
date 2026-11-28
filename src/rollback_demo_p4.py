"""Validadores sin dependencias externas para la demostracion de alias."""

def verificar_alias_registry(champion, challenger, demo, *, esperado_champion='1', esperado_challenger='3'):
    if str(champion.version) != esperado_champion:
        raise ValueError('Champion no coincide con la version protegida')
    if str(challenger.version) != esperado_challenger:
        raise ValueError('Challenger no coincide con la version esperada')
    if str(demo.version) != esperado_champion:
        raise ValueError('Alias demo no esta restaurado en champion v1')
    if getattr(challenger, 'tags', {}).get('decision_humana') != 'RECHAZADO':
        raise ValueError('Falta evidencia de rechazo humano de challenger')


def verificar_modelo_http(body, *, alias, version, run_id):
    if body.get('modelo_cargado') is not True:
        raise ValueError(f'Modelo no cargado para {alias}: {body}')
    if body.get('alias') != alias:
        raise ValueError(f'Alias inesperado: {body.get("alias")!r} != {alias!r}')
    if str(body.get('version')) != str(version):
        raise ValueError(f'Version no actualizada: {body.get("version")} != {version}')
    if str(body.get('run_id')) != str(run_id):
        raise ValueError('Run ID no coincide con la version registrada')
    return True
