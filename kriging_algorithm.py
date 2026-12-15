import numpy as np
import os
from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterDestination,
    QgsProcessingException,
    QgsProcessingContext,
    QgsMessageLog,
    QgsProcessing,
    Qgis,
)
from osgeo import gdal
from .kriging import ordinary_kriging

def to_float_safe(value):
    try:
        return float(str(value).replace(",", "."))
    except Exception:
        return None

class KrigingAlgorithm(QgsProcessingAlgorithm):
    INPUT = 'INPUT'
    Z_FIELD = 'Z_FIELD'
    AREA_LAYER = 'AREA_LAYER'
    NUGGET = 'NUGGET'
    RANGE = 'RANGE'
    SILL = 'SILL'
    CELL_SIZE = 'CELL_SIZE'
    OUTPUT = 'OUTPUT'

    # Intervalo permitido para "Tamanho do pixel" (em unidades do CRS da camada).
    CELL_SIZE_MIN = 10.0
    CELL_SIZE_MAX = 100.0

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(self.INPUT, 'Camada de pontos'))
        self.addParameter(QgsProcessingParameterField(self.Z_FIELD, 'Campo Z', parentLayerParameterName=self.INPUT))
        self.addParameter(QgsProcessingParameterFeatureSource(self.AREA_LAYER, 'Camada de área (máscara)'))
        self.addParameter(QgsProcessingParameterNumber(self.NUGGET, 'Nugget', type=QgsProcessingParameterNumber.Double, defaultValue=0.0))
        self.addParameter(QgsProcessingParameterNumber(self.RANGE, 'Range', type=QgsProcessingParameterNumber.Double, defaultValue=100.0))
        self.addParameter(QgsProcessingParameterNumber(self.SILL, 'Sill', type=QgsProcessingParameterNumber.Double, defaultValue=1.0))
        self.addParameter(QgsProcessingParameterNumber(
            self.CELL_SIZE, 'Tamanho do pixel', type=QgsProcessingParameterNumber.Double,
            defaultValue=10.0, minValue=self.CELL_SIZE_MIN, maxValue=self.CELL_SIZE_MAX
        ))
        self.addParameter(QgsProcessingParameterRasterDestination(self.OUTPUT, 'Raster de saída'))

    def processAlgorithm(self, parameters, context: QgsProcessingContext, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        z_field = self.parameterAsString(parameters, self.Z_FIELD, context)
        area_source = self.parameterAsSource(parameters, self.AREA_LAYER, context)
        nugget = self.parameterAsDouble(parameters, self.NUGGET, context)
        range_ = self.parameterAsDouble(parameters, self.RANGE, context)
        sill = self.parameterAsDouble(parameters, self.SILL, context)
        cell_size = self.parameterAsDouble(parameters, self.CELL_SIZE, context)

        feedback.pushInfo(f"[DEBUG] Campo selecionado: {z_field}")
        feedback.pushInfo(f"[DEBUG] Campos disponíveis: {[f.name() for f in source.fields()]}")

        points = []
        for feat in source.getFeatures():
            geom = feat.geometry()
            if not geom or geom.isEmpty():
                continue
            try:
                pt = geom.asPoint()
            except Exception as erro:
                feedback.pushInfo(f"Ponto ignorado (geometria inválida): {erro}")
                continue

            x, y = pt.x(), pt.y()
            z = to_float_safe(feat[z_field])
            if z is not None:
                points.append((x, y, z))

        feedback.pushInfo(f"[DEBUG] Pontos válidos encontrados: {len(points)}")
        if len(points) < 3:
            raise QgsProcessingException("Nenhum valor válido para interpolação ou pontos insuficientes.")

        X = np.array(points)

        # Remove coordenadas duplicadas antes de montar a matriz de Krigagem
        # (coordenadas repetidas tornam a matriz singular e quebram np.linalg.inv).
        _, unique_idx = np.unique(X[:, :2], axis=0, return_index=True)
        n_antes = len(X)
        X = X[np.sort(unique_idx)]
        if len(X) < n_antes:
            feedback.pushInfo(
                f"[AVISO] {n_antes - len(X)} ponto(s) com coordenadas duplicadas foram "
                f"removidos antes da Krigagem."
            )
        if len(X) < 3:
            raise QgsProcessingException(
                "Após remover coordenadas duplicadas, restaram menos de 3 pontos válidos."
            )

        crs = source.sourceCrs()
        if crs.isGeographic():
            feedback.pushInfo(
                "[AVISO] A camada está em um CRS geográfico (graus). 'Tamanho do pixel', "
                "'Range' e valores de distância serão interpretados em GRAUS, não em metros. "
                "Considere reprojetar a camada para um CRS métrico antes de interpolar."
            )

        bbox = area_source.sourceExtent()
        if cell_size < self.CELL_SIZE_MIN or cell_size > self.CELL_SIZE_MAX:
            cell_size_original = cell_size
            cell_size = min(max(cell_size, self.CELL_SIZE_MIN), self.CELL_SIZE_MAX)
            feedback.pushInfo(
                f"[AVISO] 'Tamanho do pixel' ({cell_size_original}) fora do intervalo permitido "
                f"({self.CELL_SIZE_MIN}-{self.CELL_SIZE_MAX}). Ajustado automaticamente para {cell_size}."
            )
        cols = int((bbox.xMaximum() - bbox.xMinimum()) / cell_size)
        rows = int((bbox.yMaximum() - bbox.yMinimum()) / cell_size)
        if cols <= 0 or rows <= 0:
            raise QgsProcessingException(
                f"Tamanho de grade inválido (cols={cols}, rows={rows}). "
                f"Verifique se 'Tamanho do pixel' ({cell_size}) é compatível com a extensão "
                f"e o CRS da camada de área."
            )

        # grid_y decrescente (yMax -> yMin), para casar com a origem da grade
        # no canto superior-esquerdo usada no GeoTransform abaixo.
        grid_x, grid_y = np.meshgrid(
            np.linspace(bbox.xMinimum(), bbox.xMaximum(), cols),
            np.linspace(bbox.yMaximum(), bbox.yMinimum(), rows)
        )

        try:
            grid_z = ordinary_kriging(X[:, 0], X[:, 1], X[:, 2], grid_x, grid_y, (nugget, sill, range_))
        except np.linalg.LinAlgError:
            raise QgsProcessingException(
                "Falha ao resolver o sistema de Krigagem (matriz singular). "
                "Verifique se há pontos com coordenadas muito próximas/coincidentes "
                "ou ajuste os parâmetros de nugget/range/sill."
            )

        output_path = self.parameterAsOutputLayer(parameters, self.OUTPUT, context)
        driver = gdal.GetDriverByName('GTiff')
        raster = driver.Create(output_path, cols, rows, 1, gdal.GDT_Float32)
        if raster is None:
            raise QgsProcessingException(f"Não foi possível criar o raster de saída em: {output_path}")
        raster.SetGeoTransform((bbox.xMinimum(), cell_size, 0, bbox.yMaximum(), 0, -cell_size))
        raster.SetProjection(crs.toWkt())
        band = raster.GetRasterBand(1)
        grid_z_filled = np.where(np.isnan(grid_z), -9999.0, grid_z)
        band.WriteArray(grid_z_filled)
        band.SetNoDataValue(-9999)
        band.FlushCache()
        raster = None

        feedback.pushInfo("Krigagem finalizada com sucesso.")
        return {self.OUTPUT: output_path}

    def name(self):
        return 'kriging_numpy_seguro'

    def displayName(self):
        return 'Krigagem (NumPy Seguro)'

    def group(self):
        return 'Interpolação'

    def groupId(self):
        return 'interpolacao'

    def createInstance(self):
        return KrigingAlgorithm()