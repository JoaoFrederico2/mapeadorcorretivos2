import numpy as np
import os
from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterEnum,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterDestination,
    QgsProcessingException,
    QgsProcessingContext,
    QgsFeatureRequest,
    QgsWkbTypes,
    QgsProject,
    QgsVectorLayer,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    Qgis
)
from qgis.PyQt.QtCore import QVariant
from osgeo import gdal, osr
from .kriging_smartmap import OrdinaryKriging

class KrigingSmartmapAlgorithm(QgsProcessingAlgorithm):
    INPUT = 'INPUT'
    Z_FIELD = 'Z_FIELD'
    AREA_LAYER = 'AREA_LAYER'
    MODEL = 'MODEL'
    NUGGET = 'NUGGET'
    RANGE = 'RANGE'
    SILL = 'SILL'
    CELL_SIZE = 'CELL_SIZE'
    RADIUS = 'RADIUS'
    N_CLOSEST = 'N_CLOSEST'
    OUTPUT = 'OUTPUT'

    # Intervalo permitido para "Tamanho do pixel" (em unidades do CRS da camada).
    CELL_SIZE_MIN = 10.0
    CELL_SIZE_MAX = 100.0

    VARIOGRAM_MODELS = [
        "linear", "linear-sill", "gaussian",
        "spherical", "exponential"
    ]

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(self.INPUT, 'Camada de pontos'))
        self.addParameter(QgsProcessingParameterField(self.Z_FIELD, 'Campo Z', parentLayerParameterName=self.INPUT))
        self.addParameter(QgsProcessingParameterFeatureSource(self.AREA_LAYER, 'Camada de polígono'))
        self.addParameter(QgsProcessingParameterEnum(self.MODEL, 'Modelo de Semivariograma', options=self.VARIOGRAM_MODELS, defaultValue=3))
        self.addParameter(QgsProcessingParameterNumber(self.NUGGET, 'Nugget', type=QgsProcessingParameterNumber.Double, defaultValue=0.0))
        self.addParameter(QgsProcessingParameterNumber(self.RANGE, 'Range', type=QgsProcessingParameterNumber.Double, defaultValue=100.0))
        self.addParameter(QgsProcessingParameterNumber(self.SILL, 'Sill', type=QgsProcessingParameterNumber.Double, defaultValue=1.0))
        self.addParameter(QgsProcessingParameterNumber(
            self.CELL_SIZE, 'Tamanho do pixel', type=QgsProcessingParameterNumber.Double,
            defaultValue=10.0, minValue=self.CELL_SIZE_MIN, maxValue=self.CELL_SIZE_MAX
        ))
        self.addParameter(QgsProcessingParameterNumber(self.N_CLOSEST, 'N. vizinhos', type=QgsProcessingParameterNumber.Integer, defaultValue=8))
        self.addParameter(QgsProcessingParameterNumber(self.RADIUS, 'Raio de busca (0 = sem limite)', type=QgsProcessingParameterNumber.Double, defaultValue=0.0, minValue=0.0))
        self.addParameter(QgsProcessingParameterRasterDestination(self.OUTPUT, 'Raster de saída'))

    def processAlgorithm(self, parameters, context: QgsProcessingContext, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        z_field = self.parameterAsString(parameters, self.Z_FIELD, context)
        area_source = self.parameterAsSource(parameters, self.AREA_LAYER, context)
        model_index = self.parameterAsInt(parameters, self.MODEL, context)
        model = self.VARIOGRAM_MODELS[model_index]
        nugget = self.parameterAsDouble(parameters, self.NUGGET, context)
        range_ = self.parameterAsDouble(parameters, self.RANGE, context)
        sill = self.parameterAsDouble(parameters, self.SILL, context)
        cell_size = self.parameterAsDouble(parameters, self.CELL_SIZE, context)
        n_closest = self.parameterAsInt(parameters, self.N_CLOSEST, context)
        radius = self.parameterAsDouble(parameters, self.RADIUS, context)
        output_path = self.parameterAsOutputLayer(parameters, self.OUTPUT, context)

        points = []
        ignorados = 0
        for feat in source.getFeatures():
            geom = feat.geometry()
            if geom and geom.isMultipart() is False:
                pt = geom.asPoint()
                try:
                    z = float(str(feat[z_field]).replace(",", "."))
                    points.append((pt.x(), pt.y(), z))
                except Exception:
                    ignorados += 1
                    continue

        if ignorados:
            feedback.pushInfo(f"{ignorados} ponto(s) sem valor numérico válido ignorado(s).")

        if len(points) < 3:
            raise QgsProcessingException("Pontos insuficientes para interpolação.")

        crs = source.sourceCrs()
        if crs.isGeographic():
            feedback.pushInfo(
                "[AVISO] A camada de entrada está em um CRS geográfico (graus). "
                "'Tamanho do pixel', 'Range' e 'Raio de busca' serão interpretados em GRAUS, "
                "não em metros. Considere reprojetar a camada para um CRS métrico antes de interpolar."
            )

        points_arr = np.array(points, dtype=float)
        xy = points_arr[:, :2]
        zvals = points_arr[:, 2]

        # Extrai contorno do polígono
        area_features = list(area_source.getFeatures())
        if not area_features:
            raise QgsProcessingException("Camada de área está vazia.")

        polygon_geom = area_features[0].geometry()
        if polygon_geom.isMultipart():
            polygons = polygon_geom.asMultiPolygon()
            coords = [pt for poly in polygons for ring in poly for pt in ring]
        else:
            coords = polygon_geom.asPolygon()[0]

        poly_coords = np.array([[pt.x(), pt.y()] for pt in coords], dtype=float)

        x_min, x_max = poly_coords[:, 0].min(), poly_coords[:, 0].max()
        y_min, y_max = poly_coords[:, 1].min(), poly_coords[:, 1].max()

        if cell_size < self.CELL_SIZE_MIN or cell_size > self.CELL_SIZE_MAX:
            cell_size_original = cell_size
            cell_size = min(max(cell_size, self.CELL_SIZE_MIN), self.CELL_SIZE_MAX)
            feedback.pushInfo(
                f"[AVISO] 'Tamanho do pixel' ({cell_size_original}) fora do intervalo permitido "
                f"({self.CELL_SIZE_MIN}-{self.CELL_SIZE_MAX}). Ajustado automaticamente para {cell_size}."
            )

        width = int((x_max - x_min) / cell_size)
        height = int((y_max - y_min) / cell_size)
        if width <= 0 or height <= 0:
            raise QgsProcessingException(
                f"Tamanho de grade inválido (width={width}, height={height}). "
                f"Verifique se 'Tamanho do pixel' ({cell_size}) é compatível com a extensão "
                f"e o CRS da camada de área."
            )
        if width * height > 1e7:
            raise QgsProcessingException("Área muito grande ou resolução muito fina. Aumente o tamanho do pixel ou selecione uma área menor.")

        # Krigagem suave com grid
        try:
            ok = OrdinaryKriging(xy, zvals, model, [nugget, range_, sill])
        except ValueError as e:
            raise QgsProcessingException(str(e))

        if ok.n_duplicados_removidos:
            feedback.pushInfo(
                f"[AVISO] {ok.n_duplicados_removidos} ponto(s) com coordenadas duplicadas "
                f"foram removidos antes da Krigagem."
            )

        z_grid, _ = ok.execute((x_min, x_max), (y_min, y_max), cell_size, n_closest, radius=radius if radius and radius > 0 else None)

        # A grade é calculada de y_min para y_max (sul -> norte), mas o
        # GeoTIFF é gravado com origem em y_max e altura de pixel negativa
        # (norte -> sul). Inverte as linhas para o raster não sair espelhado.
        z_grid = np.flipud(z_grid)

        rows, cols = z_grid.shape

        # Gera raster
        driver = gdal.GetDriverByName('GTiff')
        raster = driver.Create(output_path, cols, rows, 1, gdal.GDT_Float32)
        raster.SetGeoTransform((x_min, cell_size, 0, y_max, 0, -cell_size))

        crs = source.sourceCrs()
        srs = osr.SpatialReference()
        srs.ImportFromWkt(crs.toWkt())
        raster.SetProjection(srs.ExportToWkt())

        nodata_val = -9999.0
        z_grid_filled = np.where(np.isnan(z_grid), nodata_val, z_grid)

        raster.GetRasterBand(1).WriteArray(z_grid_filled)
        raster.GetRasterBand(1).SetNoDataValue(nodata_val)

        raster.FlushCache()
        raster = None

        feedback.pushInfo("Krigagem concluída com sucesso.")
        return {self.OUTPUT: output_path}

    def name(self):
        return 'kriging_smartmap'

    def displayName(self):
        return 'Krigagem (SmartMap)'

    def group(self):
        return 'Interpolação'

    def groupId(self):
        return 'interpolacao'

    def createInstance(self):
        return KrigingSmartmapAlgorithm()