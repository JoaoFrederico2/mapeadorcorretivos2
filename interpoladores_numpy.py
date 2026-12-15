import numpy as np
from osgeo import gdal, osr
import os

# Intervalo permitido para 'pixel_size' (em unidades do CRS da camada de área).
CELL_SIZE_MIN = 10.0
CELL_SIZE_MAX = 100.0

def executar_idw_numpy(dados, campo_nome, extent, pixel_size=10.0, crs="EPSG:31983", power=2, output_path=None):
    """
    Interpolação IDW via NumPy, com escrita do GeoTIFF via GDAL
    (biblioteca já incluída no ambiente do QGIS).

    Usa a definição clássica de IDW: cada célula da grade é uma média
    ponderada de TODOS os pontos amostrais (peso = 1/distância^power),
    sem limitar a um número fixo de vizinhos mais próximos. É o mesmo
    comportamento padrão do GDAL (gdal_grid, algoritmo invdist com
    max_points=0 = sem limite) e, por consequência, da maioria das
    ferramentas de interpolação "nativas" do QGIS — garantindo que o
    resultado bata com uma interpolação feita manualmente no QGIS com
    os parâmetros padrão.

    NOTA: 'pixel_size' deve estar na MESMA unidade do CRS da camada de
    área. Se a camada estiver em um CRS geográfico (graus, ex.:
    EPSG:4326), esse valor deve ser interpretado em graus, não em
    metros.
    """
    xmin, xmax, ymin, ymax = extent

    if any(v is None or not np.isfinite(v) for v in (xmin, xmax, ymin, ymax)):
        raise ValueError(
            "Extensão da camada de área inválida (contém valores não numéricos/infinitos: "
            f"xmin={xmin}, xmax={xmax}, ymin={ymin}, ymax={ymax}). "
            "Verifique se a camada de área selecionada possui feições com geometria válida."
        )

    if xmax <= xmin or ymax <= ymin:
        raise ValueError(
            f"Extensão da camada de área inválida (xmin={xmin}, xmax={xmax}, ymin={ymin}, ymax={ymax}). "
            "Verifique se a camada de área selecionada não está vazia."
        )

    if pixel_size < CELL_SIZE_MIN or pixel_size > CELL_SIZE_MAX:
        pixel_size = min(max(pixel_size, CELL_SIZE_MIN), CELL_SIZE_MAX)

    width = int((xmax - xmin) / pixel_size)
    height = int((ymax - ymin) / pixel_size)

    if width <= 0 or height <= 0:
        raise ValueError(
            "Tamanho de grade inválido (width={}, height={}). "
            "Verifique se 'pixel_size' é compatível com a extensão/CRS da camada "
            "(ex.: usar valor em graus para camadas em CRS geográfico).".format(width, height)
        )

    xi = np.linspace(xmin + pixel_size / 2, xmax - pixel_size / 2, width)
    yi = np.linspace(ymax - pixel_size / 2, ymin + pixel_size / 2, height)

    coords = dados[:, :2].astype(np.float64)
    values = dados[:, 2].astype(np.float64)
    n_pontos = len(coords)

    raster_data = np.full((height, width), np.nan, dtype=np.float64)

    # Processa em blocos de linhas para limitar o uso de memória (evita
    # montar uma matriz de distâncias do tamanho width*height*n_pontos
    # de uma vez só, o que poderia consumir memória demais em rasters
    # grandes ou com muitos pontos amostrais).
    linhas_por_bloco = max(1, min(height, 200000 // max(1, width * n_pontos // 1000 + 1)))

    for linha_inicio in range(0, height, linhas_por_bloco):
        linha_fim = min(linha_inicio + linhas_por_bloco, height)
        y_bloco = yi[linha_inicio:linha_fim]

        grid_x, grid_y = np.meshgrid(xi, y_bloco)  # shape (n_linhas_bloco, width)
        n_linhas_bloco = grid_x.shape[0]
        pontos_bloco = np.column_stack([grid_x.ravel(), grid_y.ravel()])  # (n_celulas, 2)

        # Distância euclidiana de cada célula do bloco a CADA ponto amostral.
        diffs = pontos_bloco[:, None, :] - coords[None, :, :]  # (n_celulas, n_pontos, 2)
        dists = np.sqrt(np.sum(diffs**2, axis=2))  # (n_celulas, n_pontos)

        with np.errstate(divide='ignore'):
            pesos = 1.0 / dists**power  # dist=0 -> peso=inf (tratado abaixo)

        celula_exata = np.isinf(pesos)  # células cuja posição coincide exatamente com uma amostra
        pesos_seguros = np.where(celula_exata, 0.0, pesos)

        soma_pesos = pesos_seguros.sum(axis=1)
        soma_ponderada = pesos_seguros @ values

        with np.errstate(invalid='ignore', divide='ignore'):
            z_bloco = soma_ponderada / soma_pesos

        linhas_com_exato = np.any(celula_exata, axis=1)
        if np.any(linhas_com_exato):
            idx_ponto_exato = np.argmax(celula_exata[linhas_com_exato], axis=1)
            z_bloco[linhas_com_exato] = values[idx_ponto_exato]

        raster_data[linha_inicio:linha_fim, :] = z_bloco.reshape(n_linhas_bloco, width)

    raster_data = raster_data.astype(np.float32)
    nodata_val = -9999.0
    raster_data_filled = np.where(np.isnan(raster_data), nodata_val, raster_data)

    if not output_path.lower().endswith(".tif"):
        output_path = output_path + ".tif"

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    srs = osr.SpatialReference()
    if srs.SetFromUserInput(crs) != 0:
        raise ValueError(f"CRS inválido ou não reconhecido pelo GDAL: {crs}")

    driver = gdal.GetDriverByName('GTiff')
    raster = driver.Create(output_path, width, height, 1, gdal.GDT_Float32)
    if raster is None:
        raise IOError(f"Não foi possível criar o raster de saída em: {output_path}")

    # Origem no canto superior-esquerdo (xmin, ymax), altura de pixel negativa
    # (linha 0 = topo/yMax), consistente com a orientação de 'yi' (decrescente).
    raster.SetGeoTransform((xmin, pixel_size, 0, ymax, 0, -pixel_size))
    raster.SetProjection(srs.ExportToWkt())

    band = raster.GetRasterBand(1)
    band.WriteArray(raster_data_filled)
    band.SetNoDataValue(nodata_val)
    band.FlushCache()
    raster = None

    return output_path