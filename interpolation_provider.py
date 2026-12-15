from qgis.core import QgsProcessingProvider
from .idw_algorithm import IDWAlgorithm
from .kriging_algorithm import KrigingAlgorithm
from .KrigingSmartmapAlgorithm import KrigingSmartmapAlgorithm

class InterpolationProvider(QgsProcessingProvider):
    def loadAlgorithms(self):
        self.addAlgorithm(IDWAlgorithm())         # IDW com máscara manual e estatísticas corrigidas
        self.addAlgorithm(KrigingAlgorithm())     # Krigagem (caso já esteja funcionando)
        self.addAlgorithm(KrigingSmartmapAlgorithm())
        
    def id(self):
        return 'mapeadorcorretivos2'

    def name(self):
        return 'Mapeador de Corretivos'

    def longName(self):
        return 'Plugin Mapeador de Corretivos com Interpolação'
