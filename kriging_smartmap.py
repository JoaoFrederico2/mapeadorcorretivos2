# coding: utf-8
"""
/***************************************************************************
#Arquivo: kriging.py

                                 A QGIS plugin

                              -------------------
        begin                : 2018-08-15
        git sha              : $Format:%H$
        copyright            : (C) 2018 by Gustavo Willam Pereira
                                           Domingos Sárvio Magalhães Valente 
                                           Daniel Marçal de Queiroz
                                           Andre Luiz de Freitas Coelho
                                           Sandro Manuel Carmelino Hurtado
        email                : gustavowillam@gmail.com
 ***************************************************************************/
"""

import numpy as np
from contextlib import contextmanager


try:
    from threadpoolctl import threadpool_limits as _threadpool_limits
except ImportError:  # sem a biblioteca: usa a eliminação de Gauss abaixo
    _threadpool_limits = None


def _gauss_lote(A, b):
    """
    Resolve A[i] x[i] = b[i] para um lote de sistemas pequenos por
    eliminação de Gauss com pivotamento parcial, só com operações
    elemento a elemento do NumPy (sem OpenBLAS). Usado quando o
    threadpoolctl não está instalado. Retorna (x, ok), ok = sistema com
    solução.
    """
    A = A.astype(float).copy()
    b = b.astype(float).copy()
    m, n, _ = A.shape
    lin = np.arange(m)
    ok = np.ones(m, dtype=bool)
    escala = np.abs(A).max(axis=(1, 2)) + 1e-300
    for col in range(n):
        piv = col + np.argmax(np.abs(A[:, col:, col]), axis=1)
        trocar = piv != col
        if trocar.any():
            t = lin[trocar]
            linha_col = A[t, col, :].copy()
            A[t, col, :] = A[t, piv[trocar], :]
            A[t, piv[trocar], :] = linha_col
            bc = b[t, col].copy()
            b[t, col] = b[t, piv[trocar]]
            b[t, piv[trocar]] = bc
        d = A[:, col, col]
        ok &= np.abs(d) > 1e-12 * escala
        d = np.where(ok, d, 1.0)
        f = A[:, col + 1:, col] / d[:, None]
        A[:, col + 1:, col:] -= f[:, :, None] * A[:, None, col, col:]
        b[:, col + 1:] -= f * b[:, col][:, None]
    x = np.zeros_like(b)
    for col in range(n - 1, -1, -1):
        d = np.where(ok, A[:, col, col], 1.0)
        x[:, col] = (b[:, col] - (A[:, col, col + 1:] * x[:, col + 1:]).sum(1)) / d
    return x, ok


def resolver_lote(K, rhs):
    """x de K x = rhs para um lote; ok = False onde o sistema não tem solução."""
    if _threadpool_limits is None:
        return _gauss_lote(K, rhs)
    try:
        return np.linalg.solve(K, rhs[..., None])[..., 0], np.ones(len(K), dtype=bool)
    except np.linalg.LinAlgError:
        x = np.full(rhs.shape, np.nan)
        ok = np.zeros(len(K), dtype=bool)
        for j in range(len(K)):
            try:
                x[j] = np.linalg.solve(K[j], rhs[j])
                ok[j] = True
            except np.linalg.LinAlgError:
                pass
        return x, ok


@contextmanager
def uma_thread_blas():
    """
    Limita a 1 thread a álgebra linear (OpenBLAS) do NumPy durante a
    krigagem: para sistemas pequenos (17 × 17), usar as 24 threads do
    processador é dezenas de vezes mais lento. Sem a biblioteca
    threadpoolctl, segue sem limitar (o resultado é o mesmo, só mais lento).
    """
    if _threadpool_limits is None:
        yield
        return
    with _threadpool_limits(limits=1, user_api='blas'):
        yield
from .variogram_models import build_variogram

class OrdinaryKriging:
    def __init__(self, xy, z, model_type, variogram_params):
        xy_arr = np.array(xy, dtype=float)
        z_arr = np.array(z, dtype=float)

        # Remove coordenadas duplicadas (mantém a primeira ocorrência) antes de
        # montar qualquer sistema de Krigagem. Pontos coincidentes tornam a
        # matriz local de vizinhos singular e derrubam np.linalg.solve.
        _, unique_idx = np.unique(xy_arr, axis=0, return_index=True)
        unique_idx = np.sort(unique_idx)
        n_antes = len(xy_arr)

        self.xy = xy_arr[unique_idx]
        self.z = z_arr[unique_idx]
        self.n_duplicados_removidos = n_antes - len(self.xy)

        if len(self.xy) < 3:
            raise ValueError(
                "Pontos insuficientes para Krigagem após remover coordenadas "
                "duplicadas (restaram {} ponto(s), mínimo de 3 necessários).".format(len(self.xy))
            )

        self.model_type = model_type
        self.variogram_params = variogram_params
        self.variogram_function = build_variogram(self.model_type, *self.variogram_params)

    def _query_nearest(self, pt, k):
        """
        Retorna (distâncias, índices) dos 'k' pontos amostrais mais próximos de 'pt',
        ordenados do mais próximo para o mais distante.

        Implementado em NumPy puro (busca por força bruta), sem depender de
        scipy.spatial.cKDTree, para eliminar a dependência externa de scipy
        no caminho de Krigagem SmartMap.
        """
        diffs = self.xy - pt
        dists = np.sqrt(np.sum(diffs**2, axis=1))
        k = min(k, len(dists))
        if k >= len(dists):
            idxs = np.argsort(dists)
        else:
            part_idxs = np.argpartition(dists, k - 1)[:k]
            idxs = part_idxs[np.argsort(dists[part_idxs])]
        return dists[idxs], idxs

    def _build_kriging_matrix(self, dists):
        n = dists.shape[0]
        K = np.ones((n + 1, n + 1))
        K[:-1, :-1] = self.variogram_function(dists)
        K[-1, -1] = 0
        return K

    def _build_rhs_vector(self, dists):
        n = dists.shape[0]
        rhs = np.ones((n + 1,))
        rhs[:-1] = self.variogram_function(dists)
        return rhs

    def execute(self, x_range, y_range, cell_size, n_closest=None, radius=None, bloco=4000):
        """
        Mesma krigagem de execute_por_pixel() (mesmos vizinhos, mesmo
        semivariograma, mesmo sistema com multiplicador de Lagrange), mas
        resolvendo os sistemas em blocos de milhares de pixels de uma vez e
        com a álgebra linear em 1 thread. Antes, o OpenBLAS usava todas as
        threads do processador para cada sistema 17 × 17, e a coordenação
        entre elas custava mais que a conta: a krigagem levava minutos e o
        QGIS ficava sem responder. O resultado é o mesmo (diferença da ordem
        de 1e-14, arredondamento de ponto flutuante).
        """
        with uma_thread_blas():
            return self._execute_em_blocos(x_range, y_range, cell_size, n_closest, radius, bloco)

    def _execute_em_blocos(self, x_range, y_range, cell_size, n_closest, radius, bloco):
        x_min, x_max = x_range
        y_min, y_max = y_range
        x_coords = np.arange(x_min, x_max, cell_size)
        y_coords = np.arange(y_min, y_max, cell_size)
        grid_x, grid_y = np.meshgrid(x_coords, y_coords)
        shape = grid_x.shape
        grid_points = np.column_stack((grid_x.ravel(), grid_y.ravel()))
        z_values = np.full(grid_points.shape[0], np.nan)
        n = len(self.xy)
        k = min(n_closest or 16, n)

        for ini in range(0, len(grid_points), bloco):
            pts = grid_points[ini:ini + bloco]
            dist = np.sqrt(((pts[:, None, :] - self.xy[None, :, :]) ** 2).sum(-1))
            # k vizinhos mais próximos, em ordem de distância (como _query_nearest)
            if k >= n:
                idx = np.argsort(dist, axis=1)
            else:
                idx = np.argpartition(dist, k - 1, axis=1)[:, :k]
                ordem = np.argsort(np.take_along_axis(dist, idx, 1), axis=1)
                idx = np.take_along_axis(idx, ordem, 1)
            dviz = np.take_along_axis(dist, idx, 1)
            if radius:
                # só os vizinhos dentro do raio; menos de 3 -> pixel sem valor
                nk = (dviz <= radius).sum(1)
                grupos = [(c, np.nonzero(nk == c)[0]) for c in np.unique(nk) if c >= 3]
            else:
                grupos = [(k, np.arange(len(pts)))]
            for c, linhas in grupos:
                if len(linhas) == 0:
                    continue
                iv = idx[linhas, :c]
                dv = dviz[linhas, :c]
                viz = self.xy[iv]                                   # (m, c, 2)
                dm = np.sqrt(((viz[:, :, None, :] - viz[:, None, :, :]) ** 2).sum(-1))
                m = len(linhas)
                K = np.ones((m, c + 1, c + 1))
                K[:, :c, :c] = self.variogram_function(dm)
                K[:, c, c] = 0.0
                rhs = np.ones((m, c + 1))
                rhs[:, :c] = self.variogram_function(dv)
                # sistema sem solução (ex.: semivariograma plano): pixel sem valor, como antes
                w, ok = resolver_lote(K, rhs)
                est = (w[:, :c] * self.z[iv]).sum(1)
                z_values[ini + linhas[ok]] = est[ok]
        return z_values.reshape(shape), None

    def execute_por_pixel(self, x_range, y_range, cell_size, n_closest=None, radius=None):
        """Versão original, pixel a pixel (mantida para conferência)."""
        x_min, x_max = x_range
        y_min, y_max = y_range

        x_coords = np.arange(x_min, x_max, cell_size)
        y_coords = np.arange(y_min, y_max, cell_size)
        grid_x, grid_y = np.meshgrid(x_coords, y_coords)

        shape = grid_x.shape
        grid_points = np.column_stack((grid_x.ravel(), grid_y.ravel()))

        z_values = np.full(grid_points.shape[0], np.nan)

        for i, pt in enumerate(grid_points):
            dists, idxs = self._query_nearest(pt, n_closest or 16)
            # Raio de busca: só os vizinhos dentro do raio (0/None = sem
            # limite). Com menos de 3 vizinhos no raio, o pixel fica sem valor.
            if radius:
                dentro = dists <= radius
                if dentro.sum() < 3:
                    continue
                dists, idxs = dists[dentro], idxs[dentro]
            neighbors = self.xy[idxs]
            values = self.z[idxs]

            d_matrix = np.linalg.norm(neighbors[:, None, :] - neighbors[None, :, :], axis=2)
            K = self._build_kriging_matrix(d_matrix)

            d_vector = np.linalg.norm(neighbors - pt, axis=1)
            rhs = self._build_rhs_vector(d_vector)

            try:
                weights = np.linalg.solve(K, rhs)
                z_values[i] = np.dot(weights[:-1], values)
            except np.linalg.LinAlgError:
                z_values[i] = np.nan

        return z_values.reshape(shape), None