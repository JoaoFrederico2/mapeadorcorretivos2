# -*- coding: utf-8 -*-
"""Biblioteca opcional de estilos agronômicos.

Os estilos deste módulo nunca são aplicados durante IDW/krigagem. O usuário
precisa abrir a janela, escolher uma camada e uma variante normativa e clicar
explicitamente em Aplicar.
"""

import json
import math
import os
import shutil
import tempfile

from osgeo import gdal, osr
from qgis.PyQt import QtWidgets
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor
from qgis.core import (
    QgsColorRampShader,
    QgsContrastEnhancement,
    QgsFillSymbol,
    QgsGraduatedSymbolRenderer,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsRendererRange,
    QgsSingleBandGrayRenderer,
    QgsSingleBandPseudoColorRenderer,
    QgsVectorLayer,
    QgsWkbTypes,
)

CAMPOS_NUMERICOS = (
    QVariant.Int, QVariant.LongLong, QVariant.Double,
    QVariant.UInt, QVariant.ULongLong,
)


PLUGIN_DIR = os.path.dirname(__file__)
STYLE_ROOT = os.path.join(PLUGIN_DIR, "styles", "agronomicos")
MANIFEST_PATH = os.path.join(STYLE_ROOT, "manifesto_estilos.json")

CORES = {
    "Muito baixo": "#a50026", "Baixo": "#f46d43", "Médio": "#fee08b",
    "Adequado": "#66bd63", "Alto": "#1a9850", "Muito alto": "#762a83",
    "Muito alta": "#a50026", "Alta": "#f46d43", "Média": "#fee08b",
    "Baixa": "#a6d96a", "Muito baixa": "#1a9850",
}


def _antes(valor):
    """Maior float representável abaixo de valor, para limites '<'."""
    return math.nextafter(float(valor), -math.inf)


CATALOGO = []


def _add(boletim, atributo, variante, unidade, metodo, profundidade,
         fonte, classes, pasta=None):
    texto_slug = f"{atributo}_{variante}"
    texto_slug = texto_slug.replace(">=", " maior_igual ").replace("<=", " menor_igual ")
    texto_slug = texto_slug.replace(">", " maior ").replace("<", " menor ")
    slug = "".join(
        c.lower() if c.isalnum() else "_"
        for c in texto_slug
    )
    while "__" in slug:
        slug = slug.replace("__", "_")
    slug = slug.strip("_")
    if pasta is None:
        pasta = "boletim100" if boletim.startswith("Boletim 100/IAC 2022") else "boletim_cerrado"
    CATALOGO.append({
        "id": f"{pasta}.{slug}", "boletim": boletim,
        "atributo": atributo, "variante": variante, "unidade": unidade,
        "metodo": metodo, "profundidade": profundidade, "fonte": fonte,
        "qml": os.path.join(pasta, slug + ".qml").replace("\\", "/"),
        "classes": [
            {"max": float(classe[0]), "rotulo": classe[1],
             "cor": classe[2] if len(classe) > 2 else CORES[classe[1]]}
            for classe in classes
        ],
    })


CORES_DOSE = [
    "#440154", "#482878", "#3e4a89", "#31688e", "#26828e",
    "#1f9e89", "#35b779", "#6ece58", "#90d743", "#b5de2b",
    "#d8e219", "#fde725", "#fff3a1",
]


def _add_doses(cultura, atributo, doses, contexto, fonte):
    """Adiciona classes cartográficas centradas nas doses tabeladas."""
    doses = sorted(set(float(v) for v in doses))
    classes = []
    for indice, dose in enumerate(doses):
        limite = ((dose + doses[indice + 1]) / 2.0
                  if indice + 1 < len(doses) else 1e20)
        cor_indice = round(indice * (len(CORES_DOSE) - 1) / max(1, len(doses) - 1))
        numero = f"{dose:g}".replace(".", ",")
        classes.append((limite, f"≈ {numero} kg/ha", CORES_DOSE[cor_indice]))
    pasta_cultura = cultura.lower().replace(" ", "_").replace("-", "_")
    _add(
        "Boletim 100/IAC 2022 - Recomendações por cultura",
        atributo, f"{cultura} - doses recomendadas", "kg/ha",
        "dose de nutriente da tabela da cultura; classes visuais por ponto médio",
        contexto, fonte, classes,
        pasta=f"boletim100/culturas/{pasta_cultura}",
    )


# Boletim 100/IAC, edição 2022.
_add("Boletim 100/IAC 2022", "pH", "Acidez - pH em CaCl2", "adimensional",
     "CaCl2 0,01 mol/L", "camada arável",
     "Cap. 2.2, Tabela 1, p. impressa 62 (PDF 73)",
     [(_antes(4.4), "Muito alta"), (5.0, "Alta"), (5.5, "Média"),
      (6.0, "Baixa"), (1e20, "Muito baixa")])
_add("Boletim 100/IAC 2022", "V%", "Saturação por bases", "%", "cálculo V%",
     "camada arável", "Cap. 2.2, Tabela 1, p. impressa 62 (PDF 73)",
     [(_antes(25), "Muito baixa"), (_antes(50), "Baixa"),
      (_antes(70), "Média"), (90, "Alta"), (1e20, "Muito alta")])

P_COMPLETO = {
    "Hortaliças": [(_antes(10), "Muito baixo"), (24, "Baixo"), (60, "Médio"), (120, "Alto"), (1e20, "Muito alto")],
    "Anuais": [(_antes(7), "Muito baixo"), (15, "Baixo"), (40, "Médio"), (80, "Alto"), (1e20, "Muito alto")],
    "Perenes": [(_antes(5), "Muito baixo"), (15, "Baixo"), (40, "Médio"), (60, "Alto"), (1e20, "Muito alto")],
    "Florestais": [(_antes(3), "Muito baixo"), (5, "Baixo"), (8, "Médio"), (16, "Alto"), (1e20, "Muito alto")],
}
P_SIMPLES = {
    "Hortaliças": [(_antes(25), "Baixo"), (60, "Médio"), (1e20, "Alto")],
    "Anuais": [(_antes(16), "Baixo"), (40, "Médio"), (1e20, "Alto")],
    "Perenes": [(_antes(16), "Baixo"), (40, "Médio"), (1e20, "Alto")],
    "Florestais": [(_antes(6), "Baixo"), (12, "Médio"), (1e20, "Alto")],
}
for grupo, classes in P_COMPLETO.items():
    _add("Boletim 100/IAC 2022", "P", f"Resina - {grupo} - 5 classes",
         "mg/dm³", "resina trocadora de íons", "conforme cultura",
         "Cap. 2.4, Tabela 1, p. impressa 101 (PDF 112)", classes)
for grupo, classes in P_SIMPLES.items():
    _add("Boletim 100/IAC 2022", "P", f"Resina - {grupo} - simplificada",
         "mg/dm³", "resina trocadora de íons", "conforme cultura",
         "Cap. 2.4, Tabela 2, p. impressa 102 (PDF 113)", classes)

_add("Boletim 100/IAC 2022", "K", "K trocável", "mmolc/dm³",
     "resina de troca iônica", "camada arável",
     "Cap. 2.5, Tabela 1, p. impressa 109 (PDF 120)",
     [(_antes(1.6), "Baixo"), (3.0, "Médio"), (6.0, "Alto"), (1e20, "Muito alto")])
_add("Boletim 100/IAC 2022", "Mg", "Mg trocável", "mmolc/dm³",
     "resina de troca iônica", "0-20 cm",
     "Cap. 2.6, Tabela 1, p. impressa 117 (PDF 128); aplicar errata da unidade",
     [(_antes(5), "Baixo"), (8, "Médio"), (1e20, "Alto")])
_add("Boletim 100/IAC 2022", "S-SO4", "Enxofre sulfato", "mg/dm³",
     "fosfato de cálcio", "0-20 cm",
     "Cap. 2.6, Tabela 1, p. impressa 117 (PDF 128)",
     [(_antes(5), "Baixo"), (10, "Médio"), (1e20, "Alto")])

MICRO_B100 = {
    "Anuais": {"B": (.20, .60), "Cu": (.3, .8), "Fe": (5, 12), "Mn": (1.5, 5), "Zn": (.6, 1.2)},
    "Perenes": {"B": (.60, 1.0), "Cu": (2, 5), "Fe": (5, 12), "Mn": (5, 10), "Zn": (5, 10)},
}
for grupo, nutrientes in MICRO_B100.items():
    for nutriente, (baixo, medio) in nutrientes.items():
        metodo = "água quente" if nutriente == "B" else "DTPA-TEA pH 8,5"
        _add("Boletim 100/IAC 2022", nutriente, f"{metodo} - {grupo}", "mg/dm³",
             metodo, "solo tropical/subtropical",
             "Cap. 2.7, Tabela 1, p. impressa 123 (PDF 134)",
             [(_antes(baixo), "Baixo"), (medio, "Médio"), (1e20, "Alto")])

# Cerrado: correção do solo e adubação, 2ª ed., Embrapa, 2004.
P_MEHLICH = {
    "Sequeiro - argila <=15%": [6, 12, 18, 25],
    "Sequeiro - argila 16-35%": [5, 10, 15, 20],
    "Sequeiro - argila 36-60%": [3, 5, 8, 12],
    "Sequeiro - argila >60%": [2, 3, 4, 6],
    "Irrigado - argila <=15%": [12, 18, 25, 40],
    "Irrigado - argila 16-35%": [10, 15, 20, 35],
    "Irrigado - argila 36-60%": [5, 8, 12, 18],
    "Irrigado - argila >60%": [3, 4, 6, 9],
}
for variante, limites in P_MEHLICH.items():
    a, b, c, d = limites
    tabela = "3" if variante.startswith("Sequeiro") else "4"
    _add("Boletim Cerrado/Embrapa 2004", "P", f"Mehlich-1 - {variante}",
         "mg/dm³", "Mehlich-1", "0-20 cm, culturas anuais",
         f"Adubação com fósforo, Tabela {tabela}, p. impressa 154 (PDF 156)",
         [(a, "Muito baixo"), (b, "Baixo"), (c, "Médio"),
          (d, "Adequado"), (1e20, "Alto")])
for sistema, limites in {"Sequeiro": [5, 8, 14, 20], "Irrigado": [8, 14, 20, 35]}.items():
    a, b, c, d = limites
    _add("Boletim Cerrado/Embrapa 2004", "P", f"Resina - {sistema}",
         "mg/dm³", "resina trocadora de íons", "culturas anuais",
         "Adubação com fósforo, Tabela 5, p. impressa 155 (PDF 157)",
         [(a, "Muito baixo"), (b, "Baixo"), (c, "Médio"),
          (d, "Adequado"), (1e20, "Alto")])

for variante, limites in {
    "CTC pH 7 < 4,0 cmolc/dm³": [15, 30, 40],
    "CTC pH 7 >= 4,0 cmolc/dm³": [25, 50, 80],
}.items():
    a, b, c = limites
    _add("Boletim Cerrado/Embrapa 2004", "K", variante, "mg/kg",
         "K disponível; condicionada à CTC potencial", "culturas anuais",
         "Adubação potássica, Tabela 5, p. impressa 181 (PDF 183)",
         [(a, "Baixo"), (b, "Médio"), (c, "Adequado"), (1e20, "Alto")])

for nutriente, (baixo, medio) in {"B": (.2, .5), "Cu": (.4, .8), "Mn": (1.9, 5), "Zn": (1.0, 1.6)}.items():
    metodo = "água quente" if nutriente == "B" else "Mehlich-1"
    _add("Boletim Cerrado/Embrapa 2004", nutriente, metodo, "mg/dm³", metodo,
         "solos de Cerrado", "Micronutrientes, Tabela 7, p. impressa 191 (PDF 193)",
         [(baixo, "Baixo"), (medio, "Médio"), (1e20, "Alto")])
for nutriente, (baixo, medio) in {"Cu": (.2, .8), "Fe": (4, 12), "Mn": (1.2, 5), "Zn": (.5, 1.2)}.items():
    _add("Boletim Cerrado/Embrapa 2004", nutriente, "DTPA", "mg/dm³", "DTPA",
         "solos de Cerrado; tabela paulista adotada pela obra",
         "Micronutrientes, Tabela 8, p. impressa 191 (PDF 193)",
             [(baixo, "Baixo"), (medio, "Médio"), (1e20, "Alto")])


# Recomendações específicas por cultura. Os valores das tabelas são doses
# oficiais; os pontos médios são apenas limites cartográficos para representar
# rasters interpolados, que podem conter valores entre duas doses tabeladas.
_add_doses(
    "Milho", "N_milho", [60, 90, 120, 140, 160, 200, 220],
    "milho para grãos ou silagem; produtividade esperada e classe de resposta ao N",
    "Cap. Milho, Tabela 2, p. impressa 203 (PDF 214)",
)
_add_doses(
    "Milho", "P2O5_milho", [30, 40, 60, 70, 80, 90, 100, 110, 120],
    "milho para grãos; P-resina e produtividade esperada",
    "Cap. Milho, Tabela 1, p. impressa 202 (PDF 213)",
)
_add_doses(
    "Milho", "K2O_milho", [30, 40, 50, 60, 70, 90, 100, 110, 120],
    "milho para grãos; K trocável e produtividade esperada",
    "Cap. Milho, Tabela 1, p. impressa 202 (PDF 213)",
)

_add_doses(
    "Soja", "N_soja", [0],
    "soja inoculada; a FBN normalmente supre a demanda; verificar as exceções da nota",
    "Cap. Soja, adubação mineral de semeadura, p. impressa 211 (PDF 222)",
)
_add_doses(
    "Soja", "P2O5_soja", [30, 40, 60, 80, 100, 120, 140, 160],
    "soja; P-resina e produtividade esperada",
    "Cap. Soja, adubação mineral de semeadura, p. impressa 211 (PDF 222)",
)
_add_doses(
    "Soja", "K2O_soja", [40, 60, 80, 100, 120, 140, 160],
    "soja; K trocável e produtividade esperada",
    "Cap. Soja, adubação mineral de semeadura, p. impressa 211 (PDF 222)",
)

_add_doses(
    "Cana-de-Açúcar", "N_cana_min", [60],
    "cana-planta, primeiro corte; limite inferior do total plantio + cobertura",
    "Cap. Cana-de-açúcar, Tabela 3 e nota 1, p. impressa 183 (PDF 194)",
)
_add_doses(
    "Cana-de-Açúcar", "N_cana_max", [90],
    "cana-planta, primeiro corte; limite superior do total plantio + cobertura",
    "Cap. Cana-de-açúcar, Tabela 3 e nota 1, p. impressa 183 (PDF 194)",
)
_add_doses(
    "Cana-de-Açúcar", "P2O5_cana", [40, 60, 80, 100, 120, 140, 160, 180, 200],
    "cana-planta, primeiro corte; P-resina e produtividade esperada de colmos",
    "Cap. Cana-de-açúcar, Tabela 3, p. impressa 183 (PDF 194-195)",
)
_add_doses(
    "Cana-de-Açúcar", "K2O_cana", [60, 80, 100, 120, 140, 160, 180, 200, 220],
    "cana-planta, primeiro corte; K trocável e produtividade esperada de colmos",
    "Cap. Cana-de-açúcar, Tabela 3, p. impressa 183 (PDF 194-195)",
)

_add_doses(
    "Café", "P2O5_cafe", [0, 20, 40, 60, 80, 100, 120, 140],
    "cafeeiro em produção; P-resina, produtividade de café beneficiado e nota 2",
    "Cap. Café, Tabela 5 e notas, p. impressa 170 (PDF 181)",
)
_add_doses(
    "Café", "K2O_cafe", [0, 60, 80, 100, 120, 140, 160, 180, 200, 220, 240, 280, 300, 320, 360, 400, 450],
    "cafeeiro em produção; K trocável, produtividade de café beneficiado e nota 2",
    "Cap. Café, Tabela 5 e notas, p. impressa 170 (PDF 181)",
)


def gerar_biblioteca_qml():
    """Gera todos os QMLs pelo QGIS e grava o manifesto auditável."""
    os.makedirs(STYLE_ROOT, exist_ok=True)
    fd, tif = tempfile.mkstemp(suffix=".tif", prefix="qml_base_")
    os.close(fd)
    ds = gdal.GetDriverByName("GTiff").Create(tif, 2, 2, 1, gdal.GDT_Float32)
    ds.SetGeoTransform((0, 1, 0, 2, 0, -1))
    srs = osr.SpatialReference(); srs.ImportFromEPSG(31983)
    ds.SetProjection(srs.ExportToWkt())
    ds.GetRasterBand(1).Fill(1); ds.GetRasterBand(1).SetNoDataValue(-9999)
    ds = None
    layer = QgsRasterLayer(tif, "base_estilo")
    resultados = []
    for item in CATALOGO:
        shader_fn = QgsColorRampShader()
        shader_fn.setColorRampType(QgsColorRampShader.Discrete)
        shader_fn.setColorRampItemList([
            QgsColorRampShader.ColorRampItem(c["max"], QColor(c["cor"]), c["rotulo"])
            for c in item["classes"]
        ])
        shader = QgsRasterShader(); shader.setRasterShaderFunction(shader_fn)
        layer.setRenderer(QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader))
        for chave in ("boletim", "atributo", "variante", "unidade", "metodo", "profundidade", "fonte"):
            layer.setCustomProperty("agronomia/" + chave, item[chave])
        path = os.path.join(STYLE_ROOT, item["qml"])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        retorno = layer.saveNamedStyle(path)
        # QGIS retorna (mensagem, sucesso); a leitura defensiva também aceita
        # a ordem inversa de versões/overloads diferentes.
        if isinstance(retorno[0], bool):
            ok, msg = retorno
        else:
            msg, ok = retorno
        resultados.append({"id": item["id"], "ok": bool(ok), "mensagem": str(msg)})
    with open(MANIFEST_PATH, "w", encoding="utf-8") as stream:
        json.dump({
            "schema": 1,
            "observacao": "Cores são convenção cartográfica; faixas, métodos e unidades vêm das fontes indicadas.",
            "aplicacao_automatica": False,
            "estilos": CATALOGO,
        }, stream, ensure_ascii=False, indent=2)
    try:
        os.remove(tif)
    except OSError:
        pass
    return resultados


class EstilosAgronomicosDialog(QtWidgets.QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.setWindowTitle("Estilos agronômicos oficiais (opcional)")
        self.resize(760, 430)
        layout = QtWidgets.QVBoxLayout(self)
        aviso = QtWidgets.QLabel(
            "Nenhum estilo é aplicado automaticamente. Selecione conscientemente método, unidade e variante normativa."
        )
        aviso.setWordWrap(True); layout.addWidget(aviso)
        form = QtWidgets.QFormLayout(); layout.addLayout(form)
        self.combo_layer = QtWidgets.QComboBox(); form.addRow("Camada (raster ou polígonos):", self.combo_layer)
        self.combo_campo = QtWidgets.QComboBox(); form.addRow("Campo do valor (só vetor):", self.combo_campo)
        self.combo_boletim = QtWidgets.QComboBox(); form.addRow("Fonte:", self.combo_boletim)
        self.combo_atributo = QtWidgets.QComboBox(); form.addRow("Atributo:", self.combo_atributo)
        self.combo_variante = QtWidgets.QComboBox(); form.addRow("Variante:", self.combo_variante)
        self.detalhes = QtWidgets.QPlainTextEdit(); self.detalhes.setReadOnly(True)
        layout.addWidget(self.detalhes)
        botoes = QtWidgets.QHBoxLayout(); layout.addLayout(botoes)
        for texto, slot in (("Aplicar estilo", self.aplicar), ("Restaurar banda cinza", self.restaurar_cinza),
                            ("Exportar QML", self.exportar), ("Fechar", self.close)):
            botao = QtWidgets.QPushButton(texto); botao.clicked.connect(slot); botoes.addWidget(botao)
        self.combo_layer.currentIndexChanged.connect(self._popular_campo_valor)
        self.combo_boletim.currentIndexChanged.connect(self._popular_atributos)
        self.combo_atributo.currentIndexChanged.connect(self._popular_variantes)
        self.combo_variante.currentIndexChanged.connect(self._mostrar_detalhes)
        self._popular_camadas()
        self._popular_campo_valor()
        self.combo_boletim.addItems(sorted({x["boletim"] for x in CATALOGO}))
        self._popular_atributos()

    def _popular_camadas(self):
        self.combo_layer.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsRasterLayer) and layer.bandCount() == 1:
                self.combo_layer.addItem(f"{layer.name()} (raster)", layer.id())
            elif isinstance(layer, QgsVectorLayer) and layer.geometryType() == QgsWkbTypes.PolygonGeometry:
                self.combo_layer.addItem(f"{layer.name()} (polígonos)", layer.id())

    def _popular_campo_valor(self):
        """Lista os campos numéricos da camada vetorial selecionada.

        Fica vazio/desabilitado para uma camada raster (não tem campos —
        'aplicar' ignora este combo nesse caso).
        """
        self.combo_campo.clear()
        layer = self._layer()
        eh_vetor = isinstance(layer, QgsVectorLayer)
        if eh_vetor:
            for campo in layer.fields():
                if campo.type() in CAMPOS_NUMERICOS:
                    self.combo_campo.addItem(campo.name())
        self.combo_campo.setEnabled(eh_vetor and self.combo_campo.count() > 0)

    def _filtrados(self):
        return [x for x in CATALOGO if x["boletim"] == self.combo_boletim.currentText()
                and x["atributo"] == self.combo_atributo.currentText()]

    def _popular_atributos(self):
        atual = self.combo_atributo.currentText(); self.combo_atributo.blockSignals(True)
        self.combo_atributo.clear()
        self.combo_atributo.addItems(sorted({x["atributo"] for x in CATALOGO if x["boletim"] == self.combo_boletim.currentText()}))
        idx = self.combo_atributo.findText(atual)
        if idx >= 0: self.combo_atributo.setCurrentIndex(idx)
        self.combo_atributo.blockSignals(False); self._popular_variantes()

    def _popular_variantes(self):
        self.combo_variante.clear()
        for item in self._filtrados(): self.combo_variante.addItem(item["variante"], item["id"])
        self._mostrar_detalhes()

    def _item(self):
        ident = self.combo_variante.currentData()
        return next((x for x in CATALOGO if x["id"] == ident), None)

    def _layer(self):
        return QgsProject.instance().mapLayer(self.combo_layer.currentData())

    def _mostrar_detalhes(self):
        item = self._item()
        if not item: self.detalhes.clear(); return
        faixas = "\n".join(f"  • até {c['max']:g}: {c['rotulo']}" if c['max'] < 1e19 else f"  • acima do limite anterior: {c['rotulo']}" for c in item["classes"])
        self.detalhes.setPlainText(
            f"Unidade: {item['unidade']}\nMétodo: {item['metodo']}\nProfundidade/contexto: {item['profundidade']}\n"
            f"Fonte: {item['fonte']}\n\nClasses:\n{faixas}\n\nCores: convenção cartográfica, não cores oficiais."
        )

    def aplicar(self):
        item, layer = self._item(), self._layer()
        if not item or not layer: return

        if isinstance(layer, QgsVectorLayer):
            campo = self.combo_campo.currentText()
            if not campo:
                self.iface.messageBar().pushCritical(
                    "Falha ao aplicar estilo",
                    "Selecione o campo numérico que tem o valor do nutriente na camada de polígonos."
                )
                return
            renderer = self._construir_renderer_graduado(item, campo)
            layer.setRenderer(renderer)
            layer.triggerRepaint()
            self.iface.messageBar().pushSuccess("Estilo aplicado", item["variante"])
            return

        path = os.path.join(STYLE_ROOT, item["qml"])
        # QGIS 3.40 retorna (mensagem: str, sucesso: bool).
        msg, ok = layer.loadNamedStyle(path)
        if ok:
            layer.triggerRepaint(); self.iface.messageBar().pushSuccess("Estilo aplicado", item["variante"])
        else:
            self.iface.messageBar().pushCritical("Falha ao aplicar estilo", str(msg))

    @staticmethod
    def _construir_renderer_graduado(item, campo):
        """
        Monta um QgsGraduatedSymbolRenderer a partir das mesmas classes
        oficiais do catálogo (item["classes"] — já usadas para gerar o
        QML raster), aplicado a um campo numérico de uma camada
        vetorial (ex.: o campo 'VALUE' de uma camada de "Pixels para
        Polígonos" gerada a partir de um raster interpolado).

        As classes do catálogo vêm como uma lista ordenada de limites
        superiores ("max"), no mesmo formato usado por
        QgsColorRampShader.Discrete: cada classe cobre do "max" da
        classe anterior (exclusive) até o seu próprio "max"
        (inclusive). A primeira classe cobre até -1e20 (sem limite
        inferior) e a última classe (max=1e20, ver _add() acima) cobre
        até +infinito.
        """
        classes = item["classes"]
        ranges = []
        limite_inferior = -1e20
        for indice, classe in enumerate(classes):
            limite_superior = classe["max"]
            symbol = QgsFillSymbol.createSimple({'color': classe["cor"], 'outline_style': 'no'})
            if indice == 0:
                texto = f"Até {limite_superior:.1f} = {classe['rotulo']}"
            elif indice == len(classes) - 1:
                texto = f"{limite_inferior:.1f} >= {classe['rotulo']}"
            else:
                texto = f"{limite_inferior:.1f} - {limite_superior:.1f} = {classe['rotulo']}"
            ranges.append(QgsRendererRange(limite_inferior, limite_superior, symbol, texto))
            limite_inferior = limite_superior
        return QgsGraduatedSymbolRenderer(campo, ranges)

    def restaurar_cinza(self):
        layer = self._layer()
        if not layer: return
        if not isinstance(layer, QgsRasterLayer):
            self.iface.messageBar().pushCritical(
                "Não aplicável", "'Restaurar banda cinza' só existe para camadas raster."
            )
            return
        renderer = QgsSingleBandGrayRenderer(layer.dataProvider(), 1)
        stats = layer.dataProvider().bandStatistics(1)
        ce = QgsContrastEnhancement(layer.dataProvider().dataType(1))
        ce.setMinimumValue(stats.minimumValue); ce.setMaximumValue(stats.maximumValue)
        ce.setContrastEnhancementAlgorithm(QgsContrastEnhancement.StretchToMinimumMaximum)
        renderer.setContrastEnhancement(ce); layer.setRenderer(renderer); layer.triggerRepaint()

    def exportar(self):
        item = self._item()
        if not item: return
        destino, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Exportar estilo QML", item["id"].replace(".", "_") + ".qml", "QGIS Layer Style (*.qml)")
        if destino:
            if not destino.lower().endswith(".qml"): destino += ".qml"
            shutil.copy2(os.path.join(STYLE_ROOT, item["qml"]), destino)
