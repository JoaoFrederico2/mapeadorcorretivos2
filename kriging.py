import numpy as np


def semivariogram_model(h, nugget, sill, range_):
    """
    Modelo esférico de semivariograma
    """
    h = np.abs(h)
    gamma = np.where(
        h <= range_,
        nugget + (sill - nugget) * (1.5 * (h / range_) - 0.5 * (h / range_)**3),
        sill
    )
    return gamma


def ordinary_kriging(x, y, z, grid_x, grid_y, variogram_params):
    """
    Krigagem Ordinária 2D com NumPy
    """
    nugget, sill, range_ = variogram_params
    points = np.column_stack((x, y))
    n = len(points)

    # Monta matriz de distâncias entre pontos amostrados
    dists = np.sqrt(np.sum((points[:, np.newaxis, :] - points[np.newaxis, :, :])**2, axis=2))
    gamma_matrix = semivariogram_model(dists, nugget, sill, range_)

    # Adiciona coluna/linha de uns para o sistema da Krigagem Ordinária
    K = np.ones((n + 1, n + 1))
    K[:n, :n] = gamma_matrix
    K[n, n] = 0.0

    inv_K = np.linalg.inv(K)

    # Prepara grade de predição
    rows, cols = grid_x.shape
    grid_z = np.empty((rows, cols))

    for i in range(rows):
        for j in range(cols):
            x0, y0 = grid_x[i, j], grid_y[i, j]
            dists_to_point = np.sqrt((points[:, 0] - x0)**2 + (points[:, 1] - y0)**2)
            gamma_vec = semivariogram_model(dists_to_point, nugget, sill, range_)

            # Vetor para resolver sistema com Lagrangeano
            k = np.ones(n + 1)
            k[:n] = gamma_vec

            weights = inv_K.dot(k)
            grid_z[i, j] = np.sum(weights[:n] * z)

    return grid_z
