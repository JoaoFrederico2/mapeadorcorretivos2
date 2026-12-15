# -*- coding: utf-8 -*-
"""
Mapas de dose de P2O5 e K2O calculados PIXEL A PIXEL a partir dos rasters
interpolados de P (resina, mg/dm³) e K — Boletim 100 (2022).

Em vez de interpolar a dose (que mistura doses de classes diferentes),
aplica a mesma tabela do cálculo por pontos (recomendar_npk_boletim100 e
fosfatagem_boletim100, em classificacao_agronomica.py) ao teor de P e K de
cada pixel. Nenhuma tabela nova: só muda onde a tabela é aplicada.
"""
import numpy as np

# Faixa típica da mediana de K em cada unidade (para avisar unidade errada).
FAIXA_MEDIANA_K = {
    'mg/dm³': (10.0, 1000.0),
    'mmolc/dm³': (0.2, 20.0),
    'cmolc/dm³': (0.02, 2.0),
}


def unidade_K_pelo_nome(nome):
    n = (nome or '').lower()
    if 'cmolc' in n:
        return 'cmolc/dm³'
    if 'mmolc' in n:
        return 'mmolc/dm³'
    if 'mg' in n:
        return 'mg/dm³'
    return None


def k_para_mmolc(arr, unidade):
    if unidade.startswith('cmolc'):
        return arr * 10.0
    if unidade.startswith('mmolc'):
        return arr
    return arr / 39.1  # mg/dm³


def unidade_K_suspeita(mediana, unidade):
    """True quando a mediana do raster não combina com a unidade escolhida."""
    lo, hi = FAIXA_MEDIANA_K.get(unidade, (None, None))
    if lo is None or mediana is None:
        return False
    return not (lo <= mediana <= hi)


def calcular_doses(P, K_mmolc, validos, cultura, produtividade, resposta_n=None, n_foliar=None):
    """
    Aplica a tabela do Boletim 100 a cada pixel válido.
    Retorna (p2o5, k2o, fosf, n_min, n_max): arrays float com NaN onde não
    há dose (fora da área ou combinação que o boletim considera irreal);
    'fosf' é None para culturas sem fosfatagem pelo P só (soja é a única
    que dispensa a argila). n_min/n_max: dose de N (igual em toda a área).
    """
    from .classificacao_agronomica import recomendar_npk_boletim100, fosfatagem_boletim100

    p2o5 = np.full(P.shape, np.nan)
    k2o = np.full(P.shape, np.nan)
    fosf = np.full(P.shape, np.nan) if cultura == 'Soja' else None
    n_min = n_max = None
    cache = {}
    linhas, colunas = np.nonzero(validos)
    for i, j in zip(linhas, colunas):
        chave = (float(P[i, j]), float(K_mmolc[i, j]))
        r = cache.get(chave)
        if r is None:
            r = recomendar_npk_boletim100(cultura, chave[0], chave[1], produtividade,
                                          unidade_K='mmolc/dm3', resposta_n=resposta_n, n_foliar=n_foliar)
            cache[chave] = r
        n_min, n_max, dose_p, dose_k = r
        if dose_p is not None:
            p2o5[i, j] = dose_p
        if dose_k is not None:
            k2o[i, j] = dose_k
        if fosf is not None:
            fosf[i, j] = fosfatagem_boletim100(cultura, chave[0])
    return p2o5, k2o, fosf, n_min, n_max


def faixas_por_dose(doses):
    """
    Uma classe por dose (kg/ha): faixas contíguas cortadas no meio entre
    doses vizinhas, no formato (inferior, superior, rótulo) usado por
    _gerar_vetor_classificado_graduado (limite superior incluso).
    """
    doses = sorted(set(float(d) for d in doses))
    faixas = []
    for i, d in enumerate(doses):
        lo = -1e9 if i == 0 else (doses[i - 1] + d) / 2.0
        hi = 1e9 if i == len(doses) - 1 else (d + doses[i + 1]) / 2.0
        faixas.append((lo, hi, f"{d:g} kg/ha"))
    return faixas
