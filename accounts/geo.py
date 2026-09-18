"""
Utilitários de georreferenciamento (GEO-B1).

Cálculo de distância entre coordenadas pela fórmula de Haversine — sem
dependências externas. Usado para ordenar unidades por proximidade (GEO-B2).
"""

from math import asin, cos, radians, sin, sqrt

RAIO_TERRA_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Distância em km entre dois pontos (lat/lon em graus decimais)."""
    lat1, lon1, lat2, lon2 = map(float, (lat1, lon1, lat2, lon2))
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    )
    return round(2 * RAIO_TERRA_KM * asin(sqrt(a)), 2)


def tem_coordenadas(unidade):
    """True se a unidade tem latitude e longitude preenchidas."""
    return unidade.latitude is not None and unidade.longitude is not None
