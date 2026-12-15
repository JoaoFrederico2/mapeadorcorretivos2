# -*- coding: utf-8 -*-
"""
Ajuste automático do semivariograma e validação cruzada (leave-one-out)
para escolher os parâmetros de interpolação do plugin.

Mesmo método descrito no TCC (seção 3.3):
  - semivariograma experimental com classes de distância (lags) de largura
    igual à distância mediana ao vizinho mais próximo, arredondada à dezena;
    distância máxima = metade da maior distância entre pares; >= 30 pares
    por classe;
  - ajuste dos cinco modelos do plugin por mínimos quadrados ponderados pelo
    número de pares (só NumPy: busca do alcance em grade e, para cada
    alcance, solução fechada do efeito pepita e da contribuição, >= 0);
  - escolha do modelo pela menor RMSE na validação cruzada da krigagem
    ordinária com os N vizinhos mais próximos, usando as mesmas funções de
    semivariograma e o mesmo sistema de krigagem do plugin;
  - IDW com potências 1, 2 e 3 (todos os pontos), escolhendo a de menor RMSE.
"""
import numpy as np

from .variogram_models import build_variogram

MODELOS = ('linear', 'linear-sill', 'spherical', 'exponential', 'gaussian')


def _forma(modelo, h, a):
    r = h / a
    if modelo in ('linear',):
        return r
    if modelo == 'linear-sill':
        return np.minimum(r, 1.0)
    if modelo == 'spherical':
        return np.where(r < 1.0, 1.5 * r - 0.5 * r ** 3, 1.0)
    if modelo == 'exponential':
        return 1.0 - np.exp(-3.0 * r)
    if modelo == 'gaussian':
        return 1.0 - np.exp(-3.0 * r ** 2)
    raise ValueError(modelo)


def preparar_pontos(xy, z):
    xy = np.asarray(xy, float)
    z = np.asarray(z, float)
    ok = np.isfinite(xy).all(axis=1) & np.isfinite(z)
    xy, z = xy[ok], z[ok]
    _, idx = np.unique(xy, axis=0, return_index=True)
    idx = np.sort(idx)
    return xy[idx], z[idx]


def semivariograma_experimental(xy, z, min_pares=30):
    n = len(z)
    D = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))
    Dnn = D + np.diag(np.full(n, np.inf))
    lag = float(np.median(Dnn.min(axis=1)))
    lag = max(10.0, round(lag / 10.0) * 10.0)
    iu = np.triu_indices(n, 1)
    d = D[iu]
    g = 0.5 * (z[:, None] - z[None, :])[iu] ** 2
    dmax = 0.5 * float(d.max())
    hs, gs, ns = [], [], []
    k = 0
    while (k + 1) * lag <= dmax + 1e-9:
        m = (d > k * lag) & (d <= (k + 1) * lag)
        if m.sum() >= min_pares:
            hs.append(float(d[m].mean())); gs.append(float(g[m].mean())); ns.append(int(m.sum()))
        k += 1
    return lag, dmax, np.array(hs), np.array(gs), np.array(ns)


def _wls_dois_parametros(f, g, w):
    """g ~ c0 + cc * f, com c0 >= 0 e cc >= 0 (ponderado por w)."""
    W = np.sqrt(w)
    best = None
    for fix in (None, 'c0', 'cc'):
        if fix is None:
            A = np.column_stack([np.ones_like(f), f]) * W[:, None]
            sol, *_ = np.linalg.lstsq(A, g * W, rcond=None)
            c0, cc = sol
            if c0 < 0 or cc < 0:
                continue
        elif fix == 'c0':
            c0 = 0.0
            denom = float((w * f * f).sum())
            cc = max(0.0, float((w * f * g).sum()) / denom) if denom > 0 else 0.0
        else:
            cc = 0.0
            c0 = max(0.0, float((w * g).sum() / w.sum()))
        sse = float((w * (g - c0 - cc * f) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, c0, cc)
    return best


def ajustar_modelo(modelo, h, g, n, dmax, lag):
    """Retorna (C0, alcance, patamar_total) no formato do plugin."""
    w = n.astype(float)
    if modelo == 'linear':
        a = dmax
        sse, c0, cc = _wls_dois_parametros(_forma('linear', h, a), g, w)
        return c0, a, c0 + cc
    best = None
    for a in np.linspace(max(lag * 0.5, 1.0), 3.0 * dmax, 240):
        sse, c0, cc = _wls_dois_parametros(_forma(modelo, h, a), g, w)
        if best is None or sse < best[0]:
            best = (sse, c0, a, cc)
    _, c0, a, cc = best
    return c0, float(a), c0 + cc


def loocv_krigagem(xy, z, modelo, params, n_vizinhos=16):
    vf = build_variogram(modelo, *params)
    n = len(z)
    est = np.full(n, np.nan)
    for i in range(n):
        dd = np.sqrt(((xy - xy[i]) ** 2).sum(1))
        dd[i] = np.inf
        k = min(n_vizinhos, n - 1)
        idx = np.argpartition(dd, k - 1)[:k]
        P = xy[idx]
        Dm = np.sqrt(((P[:, None, :] - P[None, :, :]) ** 2).sum(-1))
        K = np.ones((k + 1, k + 1)); K[:-1, :-1] = vf(Dm); K[-1, -1] = 0
        rhs = np.ones(k + 1); rhs[:-1] = vf(dd[idx])
        try:
            wts = np.linalg.solve(K, rhs)
            est[i] = float(np.dot(wts[:-1], z[idx]))
        except np.linalg.LinAlgError:
            pass
    return est


def loocv_idw(xy, z, potencia):
    D = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(D, np.inf)
    W = 1.0 / D ** potencia
    return (W @ z) / W.sum(1)


def metricas(obs, est):
    ok = np.isfinite(est)
    e = est[ok] - obs[ok]
    r = np.corrcoef(obs[ok], est[ok])[0, 1] if ok.sum() > 2 else np.nan
    return {'ME': float(e.mean()), 'MAE': float(np.abs(e).mean()),
            'RMSE': float(np.sqrt((e ** 2).mean())), 'R2': float(r ** 2)}


def ajustar_parametros(xy, z, n_vizinhos=16):
    """Ver _ajustar_parametros; a álgebra linear roda em 1 thread (bem mais rápido)."""
    from .kriging_smartmap import uma_thread_blas
    with uma_thread_blas():
        return _ajustar_parametros(xy, z, n_vizinhos)


def _ajustar_parametros(xy, z, n_vizinhos=16):
    """
    Faz todo o ajuste e retorna um dict com:
      'krigagem': {'modelo', 'C0', 'alcance', 'patamar', 'GD', metricas...}
      'idw': {'potencia', metricas...}
      'modelos': {modelo: {'params', metricas}}  (todos os testados)
      'lag', 'dmax', 'n_classes', 'n_pontos'
    """
    xy, z = preparar_pontos(xy, z)
    if len(z) < 10:
        raise ValueError("São necessários pelo menos 10 pontos com valor para ajustar o semivariograma.")
    lag, dmax, h, g, n = semivariograma_experimental(xy, z)
    if len(h) < 3:
        raise ValueError("Poucas classes de distância com 30 ou mais pares para ajustar o semivariograma.")
    modelos = {}
    for m in MODELOS:
        params = ajustar_modelo(m, h, g, n, dmax, lag)
        if params[2] <= 0 or params[1] <= 0:
            continue
        est = loocv_krigagem(xy, z, m, params, n_vizinhos)
        # Modelo cuja krigagem não tem solução (ex.: semivariograma plano,
        # pepita = patamar) não pode ser escolhido: um RMSE "nan" nunca perde
        # a comparação e o modelo acabava selecionado, gerando raster vazio.
        if np.isfinite(est).sum() < 0.9 * len(z):
            continue
        met = metricas(z, est)
        if not np.isfinite(met['RMSE']):
            continue
        modelos[m] = dict(params=params, **met)
    if not modelos:
        raise ValueError(
            "Nenhum modelo de semivariograma permitiu a krigagem deste campo (semivariograma só com efeito "
            "pepita, sem estrutura espacial). Use o IDW para este atributo.")
    melhor = min(modelos, key=lambda m: modelos[m]['RMSE'])
    c0, a, c = modelos[melhor]['params']
    gd = None if melhor == 'linear' else (100.0 * c0 / c if c > 0 else None)
    idw = {p: metricas(z, loocv_idw(xy, z, p)) for p in (1, 2, 3)}
    p_best = min(idw, key=lambda p: idw[p]['RMSE'])
    return {
        'krigagem': dict(modelo=melhor, C0=c0, alcance=a, patamar=c, GD=gd,
                         **{k: modelos[melhor][k] for k in ('ME', 'MAE', 'RMSE', 'R2')}),
        'idw': dict(potencia=p_best, **idw[p_best]),
        'modelos': modelos, 'lag': lag, 'dmax': dmax, 'n_classes': len(h), 'n_pontos': len(z),
    }
