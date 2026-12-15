# -*- coding: utf-8 -*-
"""
Relatório em PDF da classificação agronômica (botão "Gerar Relatório PDF",
Aba 2).

Monta um layout A4 retrato com:
  - cabeçalho (boletim, cultura, atributo, unidade, camadas usadas);
  - tabela de área por classe (ha e %), em ordem agronômica;
  - mapa com, de cima para baixo: a camada "_RecorteClassificado", a área
    usada como máscara de recorte na Aba 1 e, se existir no projeto, a
    imagem de satélite (camada WMS/XYZ). A camada de pontos (opcional) só
    é citada no cabeçalho — não é desenhada;
  - legenda com a "_RecorteClassificado", a área e, se houver, o nome da
    imagem de satélite (nessa ordem), com a
    barra de escala logo abaixo, mesma largura e alinhada (2 mm entre elas);
  - seta norte e grade (moldura zebra + coordenadas nos 4 lados) no SRC
    reconhecido na Aba 1;
  - rodapé com a fonte.

O layout fica salvo no projeto ("Relatório – <camada>", com "(2)", "(3)"...
se o nome já existir — nunca substitui um layout) e é exportado em PDF.
"""
import math
import re
from datetime import datetime
from html import escape

from qgis.PyQt.QtGui import QColor, QFont
from qgis.core import (
    QgsProject, QgsPrintLayout, QgsLayoutItemMap, QgsLayoutItemMapGrid,
    QgsLayoutItemLegend, QgsLayoutItemScaleBar, QgsLayoutItemPicture,
    QgsLayoutItemLabel, QgsLayoutPoint, QgsLayoutSize, QgsUnitTypes,
    QgsRectangle, QgsCoordinateTransform, QgsLegendStyle, QgsLegendRenderer,
    QgsMapLayerLegendUtils, QgsTextFormat, QgsBasicNumericFormat,
    QgsLayoutExporter, QgsWkbTypes, QgsVectorLayer, QgsRasterLayer,
)

# Chaves gravadas na camada _RecorteClassificado quando o plugin a cria.
PROP = 'mapeadorcorretivos2/'

PAGINA = (210.0, 297.0)  # A4 retrato (mm)
MARGEM = 15.0
TEXTO_FONTE = (
    "Fonte: Recomendação agronômica visual criada via dados do usuário, cálculos "
    "agronômicos e interpolações via plugin seguindo {fonte}. O resultado é apoio à "
    "interpretação e não substitui validação agronômica de campo."
)
SIGLAS = {'Boletim 100': 'B100'}
DESCRICAO_ATRIBUTO = {
    'NC': 'NC (necessidade de calagem)',
    'NG': 'NG (necessidade de gessagem)',
    'P2O5': 'P2O5 (dose recomendada)',
    'K2O': 'K2O (dose recomendada)',
    'P2O5_fosf': 'P2O5 de fosfatagem (dose recomendada)',
    'pH': 'pH (CaCl2) — classes de acidez',
    'P': 'P (resina)',
    'K': 'K trocável',
    'Ca': 'Ca trocável',
    'm%': 'm% (saturação por alumínio)',
    'Ca/Mg': 'Relação Ca/Mg',
    'Mg': 'Mg trocável',
    'S': 'S-SO4',
    'B': 'B (água quente)',
    'Cu': 'Cu (DTPA)', 'Fe': 'Fe (DTPA)', 'Mn': 'Mn (DTPA)', 'Zn': 'Zn (DTPA)',
    'MO': 'MO (matéria orgânica) — indicação de textura',
}
# Atributos cujo mapa mostra CLASSES (Boletim 100 / classes fixas), e não doses.
ATRIBUTOS_COM_CLASSES = ('pH', 'V%', 'm%', 'P', 'K', 'Ca', 'Mg', 'Ca/Mg', 'S', 'B', 'Cu', 'Fe', 'Mn', 'Zn', 'MO')
# Página 2 "Diagnóstico" (diagnostico_b100.py): desativada temporariamente em
# 11/11/2026; o código continua aqui. Para reativar, mude para True.
PAGINA_DIAGNOSTICO_ATIVA = False

# Observações do Boletim 100 que acompanham os mapas de dose de P2O5/K2O,
# por cultura (aparecem acima do rodapé do PDF). Mesmas regras usadas no
# cálculo (classificacao_agronomica.py: TABELAS_NPK_B100,
# fosfatagem_boletim100 e enxofre_subsolo_boletim100).
ATRIBUTOS_DOSE_NPK = ('P2O5', 'K2O', 'P2O5_fosf')
NOTAS_NPK = {
    'Soja': [
        "<b>N = 0 kg/ha:</b> a soja recebe o nitrogênio pela fixação biológica.",
        "<b>Fosfatagem:</b> se P (resina) ≤ 6 mg/dm³, somam-se +100 kg/ha de P<sub>2</sub>O<sub>5</sub> "
        "(a lanço e incorporados), além da adubação de semeadura (B100, p. 211).",
        "<b>Enxofre:</b> se S-SO<sub>4</sub> &lt; 15 mg/dm³ na camada de 20–40 cm, recomendam-se "
        "15 kg/ha de S por tonelada de grãos esperada (B100, p. 212).",
    ],
}


def notas_recomendacao(meta):
    """Lista de observações (HTML) para o mapa, ou [] se não houver."""
    if (meta.get('nutriente') or '') not in ATRIBUTOS_DOSE_NPK:
        return []
    cultura = (meta.get('cultura') or '').strip()
    for nome, notas in NOTAS_NPK.items():
        if cultura.lower().startswith(nome.lower()):
            return list(notas)
    return []


ESPACO_LEGENDA_ESCALA = 2.0  # mm entre a legenda e a barra de escala
FONTES = {
    'Boletim 100': 'Boletim 100/IAC, edição 2022',
    'Boletim Cerrado': 'Sousa & Lobato (Embrapa Cerrados)',
}


def _fmt(tamanho, negrito=False):
    f = QgsTextFormat()
    fonte = QFont('Arial')
    fonte.setBold(negrito)
    f.setFont(fonte)
    f.setSize(tamanho)
    f.setSizeUnit(QgsUnitTypes.RenderPoints)
    f.setColor(QColor('black'))
    return f


def _passo_bonito(valor):
    if valor <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(valor))
    return min((m * exp for m in (1, 2, 5, 10)), key=lambda c: abs(math.log(c / valor)))


def _rotulo_br(texto):
    """'Baixo (até 0.2)' -> 'Baixo (até 0,2)'; '>=' vira '>'."""
    return re.sub(r'(?<=\d)\.(?=\d)', ',', texto).replace('>=', '>')


def _num_br(valor, casas=2):
    s = f"{valor:,.{casas}f}"
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')


def profundidade_pelo_nome(nome):
    """'..._00a20_...' -> '00 a 20 cm'; '..._20a40_...' -> '20 a 40 cm'."""
    m = re.search(r'(?<!\d)(\d{2})\s*(?:a|-)\s*(\d{2})(?!\d)', nome or '')
    if not m:
        return ''
    return f"{int(m.group(1)):02d} a {int(m.group(2))} cm"


def metodo_pelo_nome(nome):
    n = (nome or '').lower()
    if ' + ' in n:  # dose calculada pixel a pixel sobre os rasters de P e K
        partes = [metodo_pelo_nome(p.strip()) for p in nome.split(' + ')]
        partes = [p for p in partes if p]
        if partes:
            base = partes[0] if len(set(partes)) == 1 else ' / '.join(partes)
            return base + " (P e K; dose calculada pixel a pixel)"
    if n.startswith('krigagem') or 'kriging' in n:
        return 'Krigagem ordinária'
    if n.startswith('idw'):
        return 'IDW (inverso da distância ponderada)'
    return ''


def camada_satelite(projeto):
    """Primeira camada de imagem online (WMS/XYZ) do projeto, ou None."""
    for camada in projeto.mapLayers().values():
        if isinstance(camada, QgsRasterLayer) and camada.providerType() in ('wms', 'xyz'):
            return camada
    return None


def resumo_por_classe(classes):
    """
    [(rótulo da legenda, área ha, %)] na ordem das categorias da simbologia
    (que já é a ordem agronômica: Baixo -> Muito alto). Área pela geometria.
    """
    renderer = classes.renderer()
    campo = renderer.classAttribute() if hasattr(renderer, 'classAttribute') else 'CLASSE'
    areas = {}
    for f in classes.getFeatures():
        try:
            chave = int(f[campo])
        except (TypeError, ValueError):
            continue
        areas[chave] = areas.get(chave, 0.0) + f.geometry().area() / 10000.0
    total = sum(areas.values())
    linhas = []
    if hasattr(renderer, 'categories'):
        for cat in renderer.categories():
            try:
                chave = int(cat.value())
            except (TypeError, ValueError):
                continue
            ha = areas.get(chave, 0.0)
            linhas.append((_rotulo_br(cat.label()), ha, 100.0 * ha / total if total else 0.0))
    return linhas, total


def _label_html(layout, html, x, y, w, h, pagina=0):
    item = QgsLayoutItemLabel(layout)
    item.setMode(QgsLayoutItemLabel.ModeHtml)
    item.setText(html)
    layout.addLayoutItem(item)
    item.attemptResize(QgsLayoutSize(w, h, QgsUnitTypes.LayoutMillimeters))
    item.attemptMove(QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters), page=pagina)
    return item



def rotulo_legenda(nutriente, unidade, prof):
    """Título da camada classificada na legenda."""
    if nutriente in ATRIBUTOS_COM_CLASSES:
        # teor/índice classificado pelas classes do Boletim 100:
        # "Classes de P em mg/dm³", "Classes de V%" (sem "em %")
        rotulo_classes = f"Classes de {nutriente}"
        if unidade and unidade != '%':
            rotulo_classes += f" em {unidade}"
    else:
        # doses (P2O5, K2O, NC, NG): "P2O5 em kg/ha"
        rotulo_classes = f"{nutriente} em {unidade}" if unidade else nutriente
    if prof:
        rotulo_classes += f" na camada {prof}"
    return rotulo_classes


def desenhar_mapa(layout, classes, area, satelite, boletim, rotulo_classes, mapa_x, mapa_y, mapa_w, mapa_h,
                  crs_grade=None, pagina=0, sufixo_id=''):
    """
    Mapa da camada classificada (+ área e satélite) com legenda, barra de
    escala, seta norte e grade, no retângulo (mm) dado, na página 'pagina'.
    Usado pelo relatório comum e pelo de validação cruzada.
    """
    projeto = QgsProject.instance()
    crs = classes.crs()
    if crs_grade is None or not crs_grade.isValid():
        crs_grade = crs
    camadas = [classes] + ([area] if area is not None else []) \
        + ([satelite] if satelite is not None else [])
    mapa = QgsLayoutItemMap(layout)
    mapa.setId('Mapa' + sufixo_id)
    mapa.attemptMove(QgsLayoutPoint(mapa_x, mapa_y, QgsUnitTypes.LayoutMillimeters), page=pagina)
    mapa.attemptResize(QgsLayoutSize(mapa_w, mapa_h, QgsUnitTypes.LayoutMillimeters))
    mapa.setCrs(crs)
    mapa.setLayers(camadas)
    mapa.setKeepLayerSet(True)
    mapa.setFrameEnabled(True)
    layout.addLayoutItem(mapa)

    # legenda (montada antes de fixar a extensão, para saber o tamanho)
    leg = QgsLayoutItemLegend(layout)
    leg.setId('Legenda' + sufixo_id)
    sigla = SIGLAS.get(boletim, boletim)
    leg.setTitle(f"Recomendação segundo {sigla}" if sigla else "Recomendação")
    leg.setLinkedMap(mapa)
    leg.setAutoUpdateModel(False)
    leg.setBackgroundEnabled(True)
    leg.setBackgroundColor(QColor('white'))
    leg.setFrameEnabled(False)
    leg.setSymbolWidth(6.0)
    leg.setSymbolHeight(3.5)
    leg.rstyle(QgsLegendStyle.Title).setTextFormat(_fmt(9.5))
    leg.rstyle(QgsLegendStyle.Subgroup).setTextFormat(_fmt(8.5))
    leg.rstyle(QgsLegendStyle.SymbolLabel).setTextFormat(_fmt(8.5))
    raiz = leg.model().rootGroup()
    raiz.removeAllChildren()
    no_classes = raiz.addLayer(classes)
    no_classes.setCustomProperty('legend/title-label', rotulo_classes)
    QgsLegendRenderer.setNodeLegendStyle(no_classes, QgsLegendStyle.Subgroup)
    renderer = classes.renderer()
    if hasattr(renderer, 'categories'):
        for i, cat in enumerate(renderer.categories()):
            QgsMapLayerLegendUtils.setLegendNodeUserLabel(no_classes, i, _rotulo_br(cat.label()))
    leg.model().refreshLayerLegend(no_classes)
    if area is not None:
        no_area = raiz.addLayer(area)
        no_area.setCustomProperty('legend/title-label', 'Área')
        QgsLegendRenderer.setNodeLegendStyle(no_area, QgsLegendStyle.Hidden)
        QgsMapLayerLegendUtils.setLegendNodeUserLabel(no_area, 0, 'Área')
        leg.model().refreshLayerLegend(no_area)
    if satelite is not None:
        # imagem de fundo: só o nome, abaixo da "Área" (sem símbolo)
        no_sat = raiz.addLayer(satelite)
        no_sat.setCustomProperty('legend/title-label', satelite.name())
        QgsLegendRenderer.setNodeLegendStyle(no_sat, QgsLegendStyle.Subgroup)
        QgsMapLayerLegendUtils.setLegendNodeOrder(no_sat, [])
        leg.model().refreshLayerLegend(no_sat)
    layout.addLayoutItem(leg)
    # Tamanho do conteúdo da legenda. O QGIS mede o texto um pouco diferente
    # na tela e na exportação (300 dpi); com "Redimensionar para ajustar ao
    # conteúdo" ligado a legenda mudaria de largura ao exportar e sairia do
    # alinhamento com a escala. Por isso a caixa recebe o MAIOR dos dois
    # tamanhos e fica fixa (o conteúdo sempre cabe).
    from qgis.core import Qgis, QgsLayoutUtils, QgsMessageLog
    leg_w, leg_h = 0.0, 0.0
    for dpi in (88, 300):
        try:
            ctx = QgsLayoutUtils.createRenderContextForLayout(layout, None, dpi)
            tam = QgsLegendRenderer(leg.model(), leg.legendSettings()).minimumSize(ctx)
            leg_w, leg_h = max(leg_w, tam.width()), max(leg_h, tam.height())
        except Exception as erro:
            QgsMessageLog.logMessage(f"Legenda do PDF com tamanho padrão: {erro}", "MapeadorCorretivos", Qgis.Info)
    if leg_w <= 0 or leg_h <= 0:
        leg_w, leg_h = 70.0, 45.0
    leg_w = max(leg_w, 45.0)  # largura mínima para a escala caber
    leg.setResizeToContents(False)
    esc_h = 11.0
    bloco_w, bloco_h = leg_w, leg_h + ESPACO_LEGENDA_ESCALA + esc_h

    # extensão: a área inteira, sem ficar embaixo da legenda
    alvo = area if area is not None else classes
    ext = QgsRectangle(alvo.extent())
    if alvo.crs() != crs:
        ext = QgsCoordinateTransform(alvo.crs(), crs, projeto).transformBoundingBox(ext)
    # opção A: legenda à direita (reserva uma faixa vertical)
    m_a = max(ext.width() * 1.08 / (mapa_w - bloco_w - 4), ext.height() * 1.10 / mapa_h)
    # opção B: legenda embaixo (reserva uma faixa horizontal)
    m_b = max(ext.width() * 1.08 / mapa_w, ext.height() * 1.10 / (mapa_h - bloco_h - 4))
    m_mm = min(m_a, m_b)
    larg_m, alt_m = mapa_w * m_mm, mapa_h * m_mm
    cx, cy = ext.center().x(), ext.center().y()
    if m_a <= m_b:
        cx += (bloco_w + 4) / 2 * m_mm
    else:
        cy -= (bloco_h + 4) / 2 * m_mm
    mapa.zoomToExtent(QgsRectangle(cx - larg_m / 2, cy - alt_m / 2, cx + larg_m / 2, cy + alt_m / 2))

    # grade: só moldura e anotações, no SRC reconhecido na Aba 1
    # (moldura zebra 2 mm, linha 0,30 mm, branco/preto, divisões em todos
    # os lados; coordenadas decimais, 3 casas, fora do quadro, a 1 mm).
    grade = QgsLayoutItemMapGrid('Grade', mapa)
    mapa.grids().addGrid(grade)
    passo = _passo_bonito(larg_m / 6)
    grade.setCrs(crs_grade)
    grade.setUnits(QgsLayoutItemMapGrid.MapUnit)
    grade.setIntervalX(passo)
    grade.setIntervalY(passo)
    grade.setOffsetX(0)
    grade.setOffsetY(0)
    grade.setStyle(QgsLayoutItemMapGrid.FrameAnnotationsOnly)
    grade.setFrameStyle(QgsLayoutItemMapGrid.Zebra)
    grade.setFrameWidth(2.0)
    grade.setFrameMargin(0.0)
    grade.setFramePenSize(0.30)
    grade.setFramePenColor(QColor('black'))
    grade.setFrameFillColor1(QColor('white'))
    grade.setFrameFillColor2(QColor('black'))
    grade.setFrameSideFlags(QgsLayoutItemMapGrid.FrameLeft | QgsLayoutItemMapGrid.FrameRight
                            | QgsLayoutItemMapGrid.FrameTop | QgsLayoutItemMapGrid.FrameBottom)
    grade.setAnnotationEnabled(True)
    grade.setAnnotationFormat(QgsLayoutItemMapGrid.Decimal)
    grade.setAnnotationPrecision(3)
    grade.setAnnotationFrameDistance(1.0)
    grade.setAnnotationTextFormat(_fmt(6.5))
    for lado, direcao in ((QgsLayoutItemMapGrid.Left, QgsLayoutItemMapGrid.Vertical),
                          (QgsLayoutItemMapGrid.Right, QgsLayoutItemMapGrid.VerticalDescending),
                          (QgsLayoutItemMapGrid.Top, QgsLayoutItemMapGrid.Horizontal),
                          (QgsLayoutItemMapGrid.Bottom, QgsLayoutItemMapGrid.Horizontal)):
        grade.setFrameDivisions(QgsLayoutItemMapGrid.ShowAll, lado)
        grade.setAnnotationPosition(QgsLayoutItemMapGrid.OutsideMapFrame, lado)
        grade.setAnnotationDirection(direcao, lado)
        grade.setAnnotationDisplay(QgsLayoutItemMapGrid.ShowAll, lado)
    mapa.updateBoundingRect()

    # legenda e barra de escala: mesmo X, mesma largura, 2 mm entre elas,
    # no canto inferior direito do mapa
    bx = mapa_x + mapa_w - bloco_w - 2
    leg_y = mapa_y + mapa_h - 2 - bloco_h
    leg.attemptMove(QgsLayoutPoint(bx, leg_y, QgsUnitTypes.LayoutMillimeters), page=pagina)
    leg.attemptResize(QgsLayoutSize(leg_w, leg_h, QgsUnitTypes.LayoutMillimeters))
    esc = QgsLayoutItemScaleBar(layout)
    esc.setId('Escala' + sufixo_id)
    esc.setStyle('Single Box')
    esc.setLinkedMap(mapa)
    esc.setUnits(QgsUnitTypes.DistanceMeters)
    esc.setUnitLabel('m')
    esc.setNumberOfSegmentsLeft(0)
    esc.setNumberOfSegments(2)
    segmento = _passo_bonito(passo)
    while 2 * segmento / m_mm > bloco_w - 16 and segmento > 1:
        segmento = _passo_bonito(segmento / 2.2)
    esc.setUnitsPerSegment(segmento)
    esc.setHeight(2.5)
    esc.setTextFormat(_fmt(8))
    fmt_num = QgsBasicNumericFormat()
    fmt_num.setShowThousandsSeparator(True)
    fmt_num.setThousandsSeparator('.')
    fmt_num.setDecimalSeparator(',')
    fmt_num.setNumberDecimalPlaces(0)
    esc.setNumericFormat(fmt_num)
    esc.setBackgroundEnabled(True)
    esc.setBackgroundColor(QColor('white'))
    layout.addLayoutItem(esc)
    esc.update()
    esc.attemptMove(QgsLayoutPoint(bx, leg_y + leg_h + ESPACO_LEGENDA_ESCALA, QgsUnitTypes.LayoutMillimeters), page=pagina)
    esc.attemptResize(QgsLayoutSize(bloco_w, esc_h, QgsUnitTypes.LayoutMillimeters))

    # seta norte no canto superior direito, dentro do mapa
    seta = QgsLayoutItemPicture(layout)
    seta.setId('Seta Norte' + sufixo_id)
    seta.setPicturePath(':/images/north_arrows/layout_default_north_arrow.svg')
    seta.setLinkedMap(mapa)
    seta.attemptMove(QgsLayoutPoint(mapa_x + mapa_w - 15, mapa_y + 3, QgsUnitTypes.LayoutMillimeters), page=pagina)
    seta.attemptResize(QgsLayoutSize(11, 14, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(seta)
    return mapa


def montar_layout(meta, classes, area=None, pontos=None, satelite=None, nome_layout=None, crs_grade=None):
    """
    Cria (substituindo, se já existir) o layout do relatório e devolve-o.
    'meta' = dict com boletim, cultura, nutriente, unidade, origem e data.
    """
    projeto = QgsProject.instance()
    gestor = projeto.layoutManager()
    # Nunca substitui um layout existente (ele pode ter sido ajustado à
    # mão): se o nome já existe, cria "(2)", "(3)"...
    base_nome = nome_layout or f"Relatório – {classes.name()}"
    nome_layout, n = base_nome, 2
    while gestor.layoutByName(nome_layout) is not None:
        nome_layout = f"{base_nome} ({n})"
        n += 1
    layout = QgsPrintLayout(projeto)
    layout.initializeDefaults()
    layout.setName(nome_layout)
    layout.pageCollection().page(0).setPageSize(
        QgsLayoutSize(PAGINA[0], PAGINA[1], QgsUnitTypes.LayoutMillimeters))
    gestor.addLayout(layout)

    boletim = meta.get('boletim') or ''
    nutriente = meta.get('nutriente') or ''
    unidade = meta.get('unidade') or ''
    prof = profundidade_pelo_nome(pontos.name()) if pontos is not None else ''
    if not prof:
        prof = profundidade_pelo_nome(meta.get('origem_pontos', ''))
    metodo = metodo_pelo_nome(meta.get('origem') or classes.name())
    largura = PAGINA[0] - 2 * MARGEM

    # ------------------------------------------------------ cabeçalho
    titulo = QgsLayoutItemLabel(layout)
    titulo.setText("Classificação agronômica")
    titulo.setTextFormat(_fmt(20))
    titulo.attemptMove(QgsLayoutPoint(MARGEM, 10, QgsUnitTypes.LayoutMillimeters))
    titulo.attemptResize(QgsLayoutSize(largura, 10, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(titulo)

    def linha(rotulo, valor):
        return f"<b>{escape(rotulo)}:</b> {escape(str(valor))}<br>" if valor not in (None, '') else ''

    texto_pontos = ''
    if pontos is not None:
        texto_pontos = f"{pontos.name()} ({pontos.featureCount()} amostras)"
    info = (
        "<div style='font-family:Arial; font-size:10pt; line-height:125%'>"
        + linha("Data", meta.get('data') or datetime.now().strftime('%d/%m/%Y %H:%M'))
        + linha("Boletim", boletim)
        + linha("Cultura", meta.get('cultura'))
        + linha("Produtividade esperada", meta.get('produtividade'))
        + linha("Atributo", DESCRICAO_ATRIBUTO.get(nutriente, nutriente))
        + linha("Unidade", unidade)
        + linha("Profundidade", prof)
        + linha("Camada de Pontos", texto_pontos)
        + linha("Shapefile da Área", area.name() if area is not None else '')
        + linha("Interpolação", metodo)
        + linha("Camada classificada", classes.name())
        + "</div>"
    )
    n_info = info.count('<br>')
    y = 22.0
    ALTURA_LINHA = 5.1  # mm por linha do cabeçalho (10 pt, entrelinha 125%)
    _label_html(layout, info, MARGEM, y, largura, ALTURA_LINHA * n_info + 3)
    y += ALTURA_LINHA * n_info + 5

    # ------------------------------------------------------ tabela
    linhas, total = resumo_por_classe(classes)
    estilo_td = "border:1px solid #808080; padding:2px 6px;"
    corpo = ''.join(
        f"<tr><td style='{estilo_td}'>{escape(r)}</td>"
        f"<td style='{estilo_td} text-align:right'>{_num_br(ha)}</td>"
        f"<td style='{estilo_td} text-align:right'>{_num_br(pct, 1)}</td></tr>"
        for r, ha, pct in linhas
    )
    tabela = (
        "<div style='font-family:Arial; font-size:10pt'>"
        "<div style='font-size:12pt; margin-bottom:3px'>Resumo da área por classe</div>"
        "<table style='border-collapse:collapse; width:100%'>"
        f"<tr><th style='{estilo_td} text-align:left'>Classe</th>"
        f"<th style='{estilo_td} text-align:right'>Área (ha)</th>"
        f"<th style='{estilo_td} text-align:right'>%</th></tr>"
        f"{corpo}"
        f"<tr><td style='{estilo_td}'><b>Total</b></td>"
        f"<td style='{estilo_td} text-align:right'><b>{_num_br(total)}</b></td>"
        f"<td style='{estilo_td} text-align:right'><b>100,0</b></td></tr>"
        "</table></div>"
    )
    h_tab = 9 + 5.4 * (len(linhas) + 2)
    _label_html(layout, tabela, MARGEM, y, largura, h_tab)
    y += h_tab + 3

    y += 6  # espaço para as coordenadas do topo da grade

    # ------------------------------------------------------ mapa
    rodape_y = PAGINA[1] - 22
    # observações do Boletim (mapas de dose de P2O5/K2O): entre o mapa e o rodapé
    notas = notas_recomendacao(meta)
    h_notas = (7 + 4.6 * len(notas) * 1.6) if notas else 0.0
    notas_y = rodape_y - h_notas
    mapa_x, mapa_w = MARGEM + 7, largura - 14
    mapa_y, mapa_h = y, max(60.0, notas_y - 8 - y)
    rotulo_classes = rotulo_legenda(nutriente, unidade, prof)
    mapa = desenhar_mapa(layout, classes, area, satelite, boletim, rotulo_classes,
                         mapa_x, mapa_y, mapa_w, mapa_h, crs_grade=crs_grade)

    if notas:
        _label_html(
            layout,
            "<div style='font-family:Arial; font-size:9pt; line-height:120%'>"
            "<div style='font-size:10pt; margin-bottom:2px'><b>Observações da recomendação</b></div>"
            + ''.join(f"<div style='margin-top:2px'>• {n}</div>" for n in notas)
            + "</div>",
            MARGEM, notas_y, largura, h_notas,
        )

    # ------------------------------------------------------ rodapé
    fonte = FONTES.get(boletim, boletim or 'o boletim selecionado')
    _label_html(
        layout,
        "<div style='font-family:Arial; font-size:9pt'>" + escape(TEXTO_FONTE.format(fonte=fonte)) + "</div>",
        MARGEM, rodape_y, largura, 14,
    )

    # ------------------------------------------------------ página 2: diagnóstico
    # Desativada temporariamente: o relatório volta a ter só a página do mapa.
    if PAGINA_DIAGNOSTICO_ATIVA:
        _pagina_diagnostico(layout, meta, pontos, prof, classes)

    mapa.refresh()
    layout.refresh()
    return layout


def _pagina_diagnostico(layout, meta, pontos, prof, classificada=None):
    """
    Página 2 "Diagnóstico – <cultura>" (só quando há diagnóstico para a
    cultura e o atributo do PDF): tabela Atributo | Unidade | Condição |
    Diagnóstico | Fonte e observações no rodapé. A página 1 (mapa) não muda.
    """
    from qgis.core import QgsLayoutItemPage
    from .diagnostico_b100 import (conteudo, resumo_ng, resumo_nc, resumo_fontes, cultura_base,
                                  COM_NG, COM_NC, COM_FONTES, FONTE_VITTI, VITTI)
    nutriente = meta.get('nutriente') or ''
    dados = conteudo(meta.get('cultura'), nutriente)
    if dados is None and nutriente in COM_FONTES:
        dados = (cultura_base(meta.get('cultura')) or (meta.get('cultura') or ''), [], [])
    if dados is None:
        return
    cultura, linhas, rodapes = dados
    if nutriente in COM_NG and cultura in ('Soja', 'Milho'):
        rodapes.append(resumo_ng(pontos))
    if nutriente in COM_NC:
        rodapes.extend(resumo_nc(pontos, classificada, meta.get('origem')))
    if nutriente in COM_FONTES:
        rodapes.extend(resumo_fontes(pontos, nutriente, classificada))

    pagina = QgsLayoutItemPage(layout)
    pagina.setPageSize(QgsLayoutSize(PAGINA[0], PAGINA[1], QgsUnitTypes.LayoutMillimeters))
    layout.pageCollection().addPage(pagina)
    n_pag = layout.pageCollection().pageCount() - 1
    largura = PAGINA[0] - 2 * MARGEM

    td = "border:1px solid #808080; padding:3px 5px; vertical-align:top;"
    th = td + " background-color:#e8e8e8; text-align:left;"
    corpo = ''.join(
        f"<tr><td style='{td}'><b>{escape(a)}</b></td><td style='{td}'>{escape(u)}</td>"
        f"<td style='{td}'>{escape(c)}</td><td style='{td}'>{escape(d)}</td>"
        f"<td style='{td} white-space:nowrap'>{escape(f)}</td></tr>"
        for a, u, c, d, f in linhas
    )
    fontes = [FONTE_VITTI] if any(f == VITTI for *_x, f in linhas) else []
    origem = escape(meta.get('origem') or '')
    sub = f"Atributo do mapa: {escape(DESCRICAO_ATRIBUTO.get(nutriente, nutriente))}"
    if prof:
        sub += f" — profundidade do mapa: {escape(prof)}"
    html = (
        "<div style='font-family:Arial; font-size:10pt; line-height:125%'>"
        f"<div style='font-size:18pt; margin-bottom:4px'>Diagnóstico – {escape(cultura)}</div>"
        f"<div style='margin-bottom:2px'>{sub}</div>"
        + (f"<div style='margin-bottom:8px; color:#555555'>Camada de origem: {origem}</div>" if origem else "")
        + (("<div style='margin-bottom:8px'>Cada linha indica a camada de solo a que o critério se refere.</div>"
            "<table style='border-collapse:collapse; width:100%; font-size:9.5pt'>"
            f"<tr><th style='{th}'>Atributo</th><th style='{th}'>Unidade</th><th style='{th}'>Condição</th>"
            f"<th style='{th}'>Diagnóstico</th><th style='{th}'>Fonte</th></tr>"
            f"{corpo}</table>") if linhas else "")
        + ''.join(f"<div style='margin-top:9px'>• {r}</div>" for r in rodapes)
        + ("<div style='margin-top:14px; font-size:8.5pt; color:#444444'>"
           + "<br>".join(escape(f) for f in fontes) + "</div>" if fontes else "")
        + "</div>"
    )
    item = QgsLayoutItemLabel(layout)
    item.setMode(QgsLayoutItemLabel.ModeHtml)
    item.setText(html)
    layout.addLayoutItem(item)
    item.attemptResize(QgsLayoutSize(largura, PAGINA[1] - 2 * MARGEM, QgsUnitTypes.LayoutMillimeters))
    item.attemptMove(QgsLayoutPoint(MARGEM, MARGEM, QgsUnitTypes.LayoutMillimeters), page=n_pag)


def exportar_pdf(layout, caminho, dpi=300):
    exportador = QgsLayoutExporter(layout)
    config = QgsLayoutExporter.PdfExportSettings()
    config.dpi = dpi
    config.rasterizeWholeImage = False
    return exportador.exportToPdf(caminho, config)
