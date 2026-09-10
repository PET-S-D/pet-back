"""
Cache dos relatórios com invalidação por versão (S10-05).

As respostas de dashboard são cacheadas por 5 min. Qualquer mudança em um caso
incrementa uma "versão" global; como a versão faz parte da chave, todo o cache
de relatórios é invalidado de uma vez, sem precisar apagar chave a chave.
"""

from django.core.cache import cache

VERSION_KEY = "relatorios:versao"
TTL = 300  # segundos


def _versao():
    versao = cache.get(VERSION_KEY)
    if versao is None:
        cache.set(VERSION_KEY, 1, None)
        return 1
    return versao


def invalidar():
    """Invalida todo o cache de relatórios (chamado em mutações de caso)."""
    try:
        cache.incr(VERSION_KEY)
    except ValueError:
        cache.set(VERSION_KEY, 1, None)


def get_or_set(nome, params, calcular):
    chave = f"relatorios:{nome}:v{_versao()}:{params.urlencode()}"
    dado = cache.get(chave)
    if dado is None:
        dado = calcular()
        cache.set(chave, dado, TTL)
    return dado
