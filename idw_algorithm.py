import numpy as np
from qgis.core import (
    QgsProcessingAlgorithm,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
    QgsProcessingParameterNumber,
    QgsProcessingParameterRasterDestination,
    QgsProcessingException,
    QgsProcessingContext,
    QgsProcessingUtils,
    QgsMessageLog,
    Qgis
)
from osgeo import gdal

class IDWAlgorithm(QgsProcessingAlgorithm):
    INPUT = 'INPUT'
    Z_FIELD = 'Z_FIELD'
    CELL_SIZE = 'CELL_SIZE'
    POWER = 'POWER'
    OUTPUT = 'OUTPUT'

    # Intervalo permitido para "Tamanho do pixel" (em unidades do CRS da camada).
    CELL_SIZE_MIN = 10.0
    CELL_SIZE_MAX = 100.0

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(self.INPUT, 'Camada de pontos'))
        self.addParameter(QgsProcessingParameterField(self.Z_FIELD, 'Campo Z', parentLayerParameterName=self.INPUT))
        self.addParameter(QgsProcessingParameterNumber(
            self.CELL_SIZE, 'Tamanho do pixel', type=QgsProcessingParameterNumber.Double,
            defaultValue=10.0, minValue=self.CELL_SIZE_MIN, maxValue=self.CELL_SIZE_MAX
        ))
        self.addParameter(QgsProcessingParameterNumber(self.POWER, 'Potência', type=QgsProcessingParameterNumber.Double, defaultValue=2.0))
        self.addParameter(QgsProcessingParameterRasterDestination(self.OUTPUT, 'Raster de saída'))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        z_field = self.parameterAsString(parameters, self.Z_FIELD, context)
        cell_size = self.parameterAsDouble(parameters, self.CELL_SIZE, context)
        power = self.parameterAsDouble(parameters, self.POWER, context)
        output_path = self.parameterAsOutputLayer(parameters, self.OUTPUT, context)

        points = []
        for feat in source.getFeatures():
            geom = feat.geometry()
            if geom.isMultipart():
                continue
            pt = geom.asPoint()
            try:
                z = float(feat[z_field])
                points.append((pt.x(), pt.y(), z))
            except Exception:
                QgsMessageLog.logMessage(f"Valor inválido descartado (ID {feat.id()})", "IDW", Qgis.Warning)
                continue

        if not points:
            raise QgsProcessingException("Nenhum valor válido para interpolação.")

        X = np.array(points)
        crs = source.sourceCrs()
        if crs.isGeographic():
            feedback.pushInfo(
                "[AVISO] A camada de entrada está em um CRS geográfico (graus). "
                "'Tamanho do pixel' e 'Potência' serão interpretados em GRAUS, não em metros. "
                "Considere reprojetar a camada para um CRS métrico antes de interpolar."
            )

        extent = source.sourceExtent()
        if cell_size < self.CELL_SIZE_MIN or cell_size > self.CELL_SIZE_MAX:
            cell_size_original = cell_size
            cell_size = min(max(cell_size, self.CELL_SIZE_MIN), self.CELL_SIZE_MAX)
            feedback.pushInfo(
                f"[AVISO] 'Tamanho do pixel' ({cell_size_original}) fora do intervalo permitido "
                f"({self.CELL_SIZE_MIN}-{self.CELL_SIZE_MAX}). Ajustado automaticamente para {cell_size}."
            )
        cols = int((extent.xMaximum() - extent.xMinimum()) / cell_size)
        rows = int((extent.yMaximum() - extent.yMinimum()) / cell_size)
        if cols <= 0 or rows <= 0:
            raise QgsProcessingException(
                f"Tamanho de grade inválido (cols={cols}, rows={rows}). "
                f"Verifique se 'Tamanho do pixel' ({cell_size}) é compatível com a extensão "
                f"e o CRS da camada."
            )

        grid_x, grid_y = np.meshgrid(
            np.linspace(extent.xMinimum(), extent.xMaximum(), cols),
            np.linspace(extent.yMaximum(), extent.yMinimum(), rows)
        )

        grid_z = np.zeros_like(grid_x)

        for i in range(grid_x.shape[0]):
            for j in range(grid_x.shape[1]):
                dx = X[:, 0] - grid_x[i, j]
                dy = X[:, 1] - grid_y[i, j]
                dist = np.sqrt(dx**2 + dy**2)
                with np.errstate(divide='ignore'):
                    weights = 1 / dist**power
                weights[dist == 0] = 1e12
                grid_z[i, j] = np.sum(weights * X[:, 2]) / np.sum(weights)

        driver = gdal.GetDriverByName('GTiff')
        raster = driver.Create(output_path, cols, rows, 1, gdal.GDT_Float32)
        if raster is None:
            raise QgsProcessingException(f"Não foi possível criar o raster de saída em: {output_path}")
        raster.SetGeoTransform((extent.xMinimum(), cell_size, 0, extent.yMaximum(), 0, -cell_size))
        raster.SetProjection(crs.toWkt())

        band = raster.GetRasterBand(1)
        band.WriteArray(grid_z)
        band.SetNoDataValue(-9999)
        band.FlushCache()
        raster = None

        return {self.OUTPUT: output_path}

    def name(self):
        return 'idw_numpy_seguro'

    def displayName(self):
        return 'IDW (NumPy Seguro)'

    def group(self):
        return 'Interpolação'

    def groupId(self):
        return 'interpolacao'

    def createInstance(self):
        return IDWAlgorithm()