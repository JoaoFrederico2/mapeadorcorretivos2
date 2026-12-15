# -*- coding: utf-8 -*-
"""
Relatório "Validação cruzada" (Aba 2, grupo do relatório em PDF).

Gerado quando o comboBox_pdf_classificado E o comboBox_valid_cruzada têm
uma camada _RecorteClassificado do MESMO atributo (em geral uma de krigagem
e outra de IDW). Páginas:
  1. cabeçalho + 1º mapa (tabela de área por classe e mapa);
  2. 2º mapa (tabela e mapa);
  3. comparação das classes entre as interpolações (área por classe lado
     a lado, concordância entre os mapas, parâmetros e diferenças entre os
     métodos);
  4. validação cruzada: como o plugin faz a conta, métricas dos dois
     métodos, a mensagem do ajuste automático (textEdit_validacao)
     explicada e as hipóteses do trabalho.

Os parâmetros de cada interpolação são gravados no raster quando ele é
gerado (propriedade 'mapeadorcorretivos2/interp'); a camada classificada
herda essa informação. Camadas geradas antes desta versão não têm os
parâmetros gravados: nesse caso o plugin refaz o ajuste automático com os
pontos e avisa no relatório.
"""
import json
import math
from datetime import datetime
from html import escape

import numpy as np
from qgis.core import (
    QgsProject, QgsPrintLayout, QgsLayoutItemPage, QgsLayoutItemLabel, QgsLayoutSize,
    QgsUnitTypes, QgsVectorLayer, QgsWkbTypes, QgsSpatialIndex, QgsRectangle,
)

from .relatorio_pdf import (
    PROP, PAGINA, MARGEM, DESCRICAO_ATRIBUTO, FONTES, TEXTO_FONTE, _fmt, _label_html, _num_br,
    resumo_por_classe, profundidade_pelo_nome, desenhar_mapa,
)
from . import ajuste_geoestatistico as ag

CHAVE_INTERP = PROP + 'interp'
NOMES_MODELO = {'linear': 'linear', 'linear-sill': 'linear com patamar', 'spherical': 'esférico',
                'exponential': 'exponencial', 'gaussian': 'gaussiano'}
NOME_METODO = {'krigagem': 'Krigagem ordinária', 'idw': 'IDW (inverso da distância ponderada)'}
CURTO_METODO = {'krigagem': 'Krigagem', 'idw': 'IDW'}


# ====================================================================== texto
def _n(valor, formato):
    """Número no padrão brasileiro (vírgula decimal, ponto de milhar)."""
    return format(valor, formato).replace(',', 'X').replace('.', ',').replace('X', '.')


def classe_gd(gd):
    if gd is None:
        return 'sem patamar'
    return 'forte' if gd <= 25 else 'moderada' if gd <= 75 else 'fraca'


def mensagem_validacao(campo, r, avisos=()):
    """Mesmo texto que o ajuste automático mostra no textEdit_validacao."""
    k, i = r['krigagem'], r['idw']
    gd = ("sem patamar" if k['GD'] is None else f"GD = {k['GD']:.0f}% ({classe_gd(k['GD'])})")
    melhor = 'krigagem' if k['RMSE'] < i['RMSE'] else 'IDW'
    msg = (
        f"'{campo}' ({r['n_pontos']} pontos; lag {_n(r['lag'], '.0f')} m, {r['n_classes']} classes até "
        f"{_n(r['dmax'], ',.0f')} m). "
        f"Krigagem: modelo {NOMES_MODELO.get(k['modelo'], k['modelo'])}, pepita {_n(k['C0'], '.4g')}, "
        f"alcance {_n(k['alcance'], ',.0f')} m, patamar {_n(k['patamar'], '.4g')}, {gd} — validação cruzada: "
        f"ME {_n(k['ME'], '.3g')}, MAE {_n(k['MAE'], '.3g')}, RMSE {_n(k['RMSE'], '.3g')}, R² {_n(k['R2'], '.2f')}. "
        f"IDW: potência {i['potencia']} — ME {_n(i['ME'], '.3g')}, MAE {_n(i['MAE'], '.3g')}, "
        f"RMSE {_n(i['RMSE'], '.3g')}, R² {_n(i['R2'], '.2f')}. Menor erro: {melhor}. "
        f"Parâmetros preenchidos na tela."
    )
    for av in avisos:
        msg += " Aviso: " + av
    return msg


# ============================================================ dados da camada
def info_interpolacao(classes):
    """Parâmetros gravados na interpolação (dict) ou {} se a camada é antiga."""
    txt = classes.customProperty(CHAVE_INTERP)
    if not txt:
        origem = classes.customProperty(PROP + 'origem') or classes.name().replace('_RecorteClassificado', '')
        for camada in QgsProject.instance().mapLayersByName(origem):
            if camada.customProperty(CHAVE_INTERP):
                txt = camada.customProperty(CHAVE_INTERP)
    try:
        return json.loads(txt) if txt else {}
    except (TypeError, ValueError):
        return {}


def metodo_da_camada(classes, info):
    if info.get('metodo') in NOME_METODO:
        return info['metodo']
    nome = (classes.customProperty(PROP + 'origem') or classes.name()).lower()
    if nome.startswith('krigagem') or 'kriging' in nome:
        return 'krigagem'
    if nome.startswith('idw'):
        return 'idw'
    return ''


def campo_da_camada(classes, info):
    if info.get('campo'):
        return info['campo']
    origem = classes.customProperty(PROP + 'origem') or classes.name().replace('_RecorteClassificado', '')
    for prefixo in ('Krigagem_', 'IDW_'):
        if origem.startswith(prefixo):
            return origem[len(prefixo):]
    return ''


def achar_pontos(campo, preferidas=()):
    """Camada de pontos com o campo: primeiro as preferidas, depois o projeto."""
    candidatas = [c for c in preferidas if c is not None] + list(QgsProject.instance().mapLayers().values())
    for c in candidatas:
        if (isinstance(c, QgsVectorLayer) and c.geometryType() == QgsWkbTypes.PointGeometry
                and c.fields().indexOf(campo) >= 0):
            return c
    return None


def ler_pontos(camada, campo):
    xy, z = [], []
    for f in camada.getFeatures():
        if not f.hasGeometry():
            continue
        try:
            v = float(f[campo])
        except (TypeError, ValueError):
            continue
        p = f.geometry().asPoint()
        xy.append((p.x(), p.y()))
        z.append(v)
    return ag.preparar_pontos(xy, z)


# ================================================================ cálculos
def concordancia(cls_a, cls_b):
    """
    Compara os dois mapas pixel a pixel (cada polígono da camada
    _RecorteClassificado é um pixel): procura, para o centro de cada pixel
    do mapa A, a classe do mapa B no mesmo lugar. As classes são comparadas
    pelo código (1, 2, 3... na ordem da legenda), o que permite contar
    quantas classes o pixel "andou".
    """
    campo_a = cls_a.renderer().classAttribute()
    campo_b = cls_b.renderer().classAttribute()
    amostra = [f.geometry().area() for _, f in zip(range(200), cls_a.getFeatures())]
    lado = math.sqrt(float(np.median(amostra))) if amostra else 10.0
    grade_b = {}
    for f in cls_b.getFeatures():
        c = f.geometry().centroid().asPoint()
        try:
            grade_b[(round(c.x() / lado), round(c.y() / lado))] = int(f[campo_b])
        except (TypeError, ValueError):
            pass
    indice, geoms_b = None, {}
    res = {'total': 0.0, 'igual': 0.0, 'uma': 0.0, 'duas': 0.0, 'fora': 0.0, 'matriz': {}}
    for f in cls_a.getFeatures():
        g = f.geometry()
        a = g.area() / 10000.0
        try:
            ca = int(f[campo_a])
        except (TypeError, ValueError):
            continue
        c = g.centroid().asPoint()
        cb = grade_b.get((round(c.x() / lado), round(c.y() / lado)))
        if cb is None:  # grades diferentes: busca espacial
            if indice is None:
                indice = QgsSpatialIndex()
                for fb in cls_b.getFeatures():
                    indice.addFeature(fb)
                    geoms_b[fb.id()] = (fb.geometry(), fb[campo_b])
            for fid in indice.intersects(QgsRectangle(c.x(), c.y(), c.x(), c.y())):
                gb, vb = geoms_b[fid]
                if gb.contains(g.centroid()):
                    try:
                        cb = int(vb)
                    except (TypeError, ValueError):
                        pass
                    break
        res['total'] += a
        if cb is None:
            res['fora'] += a
            continue
        res['matriz'][(ca, cb)] = res['matriz'].get((ca, cb), 0.0) + a
        d = abs(ca - cb)
        res['igual' if d == 0 else 'uma' if d == 1 else 'duas'] += a
    comparada = res['total'] - res['fora']
    res['pct'] = 100.0 * res['igual'] / comparada if comparada else 0.0
    res['comparada'] = comparada
    return res


def sem_classe(classes):
    """Área (ha) de polígonos cujo código não está na legenda."""
    r = classes.renderer()
    validos = set()
    for cat in r.categories():
        try:
            validos.add(int(cat.value()))
        except (TypeError, ValueError):
            pass
    fora = 0.0
    for f in classes.getFeatures():
        try:
            ok = int(f[r.classAttribute()]) in validos
        except (TypeError, ValueError):
            ok = False
        if not ok:
            fora += f.geometry().area() / 10000.0
    return fora, len(validos)


def validacao_cruzada(info_k, info_i, xy, z):
    """
    Validação cruzada (deixar-um-fora) com os parâmetros usados em cada
    interpolação. Se os parâmetros não foram gravados (camada antiga), usa
    os do ajuste automático. Retorna (krig, idw, ajuste, notas).
    """
    notas = []
    ajuste = None

    def precisa_ajuste():
        nonlocal ajuste
        if ajuste is None:
            ajuste = ag.ajustar_parametros(xy, z, int(info_k.get('vizinhos') or 16))
        return ajuste

    krig = None
    if info_k.get('modelo'):
        modelo = info_k['modelo']
        c0, a, c = float(info_k['pepita']), float(info_k['alcance']), float(info_k['patamar'])
        nviz = int(info_k.get('vizinhos') or 16)
        met = ag.metricas(z, ag.loocv_krigagem(xy, z, modelo, (c0, a, c), nviz))
        gd = None if modelo == 'linear' else (100.0 * c0 / c if c > 0 else None)
        krig = dict(modelo=modelo, C0=c0, alcance=a, patamar=c, GD=gd, vizinhos=nviz,
                    raio=float(info_k.get('raio') or 0), pixel=info_k.get('pixel'), origem='gravados', **met)
    elif info_k is not None:
        k = precisa_ajuste()['krigagem']
        krig = dict(k, vizinhos=int(info_k.get('vizinhos') or 16), raio=0.0, pixel=None, origem='ajuste')
        notas.append("Os parâmetros da krigagem não estavam gravados na camada (interpolada antes desta "
                     "versão do plugin): a validação usou os do ajuste automático.")
    idw = None
    if info_i.get('potencia'):
        p = float(info_i['potencia'])
        met = ag.metricas(z, ag.loocv_idw(xy, z, p))
        idw = dict(potencia=p, pixel=info_i.get('pixel'), origem='gravados', **met)
    elif info_i is not None:
        i = precisa_ajuste()['idw']
        idw = dict(i, pixel=None, origem='ajuste')
        notas.append("A potência do IDW não estava gravada na camada (interpolada antes desta versão do "
                     "plugin): a validação usou a do ajuste automático.")
    return krig, idw, ajuste, notas


# ================================================================== layout
TD = "border:1px solid #808080; padding:2px 6px;"
TH = TD + " background-color:#e8e8e8;"


def _tabela_classes(linhas, total):
    corpo = ''.join(
        f"<tr><td style='{TD}'>{escape(r)}</td><td style='{TD} text-align:right'>{_num_br(ha)}</td>"
        f"<td style='{TD} text-align:right'>{_num_br(pct, 1)}</td></tr>" for r, ha, pct in linhas)
    return (
        "<div style='font-family:Arial; font-size:10pt'>"
        "<div style='font-size:12pt; margin-bottom:3px'>Resumo da área por classe</div>"
        "<table style='border-collapse:collapse; width:100%'>"
        f"<tr><th style='{TD} text-align:left'>Classe</th><th style='{TD} text-align:right'>Área (ha)</th>"
        f"<th style='{TD} text-align:right'>%</th></tr>{corpo}"
        f"<tr><td style='{TD}'><b>Total</b></td><td style='{TD} text-align:right'><b>{_num_br(total)}</b></td>"
        f"<td style='{TD} text-align:right'><b>100,0</b></td></tr></table></div>"
    )


def _titulo(layout, texto, y, pagina):
    t = QgsLayoutItemLabel(layout)
    t.setText(texto)
    t.setTextFormat(_fmt(14, negrito=True))
    layout.addLayoutItem(t)
    t.attemptResize(QgsLayoutSize(PAGINA[0] - 2 * MARGEM, 8, QgsUnitTypes.LayoutMillimeters))
    from qgis.core import QgsLayoutPoint
    t.attemptMove(QgsLayoutPoint(MARGEM, y, QgsUnitTypes.LayoutMillimeters), page=pagina)


def _nova_pagina(layout):
    pagina = QgsLayoutItemPage(layout)
    pagina.setPageSize(QgsLayoutSize(PAGINA[0], PAGINA[1], QgsUnitTypes.LayoutMillimeters))
    layout.pageCollection().addPage(pagina)
    return layout.pageCollection().pageCount() - 1


def _bloco_interpolacao(layout, pagina, y, metodo, classes, area, satelite, meta, prof, crs_grade, sufixo,
                        altura=None):
    """Título 'Interpolação: ...', tabela de área por classe e mapa."""
    largura = PAGINA[0] - 2 * MARGEM
    _titulo(layout, f"Interpolação: {NOME_METODO.get(metodo, classes.name())}", y, pagina)
    y += 9
    linhas, total = resumo_por_classe(classes)
    h_tab = 9 + 5.4 * (len(linhas) + 2)
    _label_html(layout, _tabela_classes(linhas, total), MARGEM, y, largura * 0.62, h_tab, pagina=pagina)
    y += h_tab + 3 + 6
    nutriente, unidade = meta.get('nutriente') or '', meta.get('unidade') or ''
    rotulo = f"{CURTO_METODO.get(metodo, '')} de {nutriente}".strip()
    if unidade and unidade != '%':
        rotulo += f" ({unidade})"
    if prof:
        rotulo += f" ({prof})"
    mapa_x, mapa_w = MARGEM + 7, largura - 14
    # altura dada: o mapa da página 2 usa o mesmo tamanho (e, portanto, a
    # mesma escala e o mesmo enquadramento) do mapa da página 1
    mapa_h = altura if altura else max(70.0, PAGINA[1] - 20 - y)
    mapa = desenhar_mapa(layout, classes, area, satelite, meta.get('boletim') or '', rotulo,
                         mapa_x, y, mapa_w, mapa_h, crs_grade=crs_grade, pagina=pagina, sufixo_id=sufixo)
    return mapa, mapa_h


def _pagina_texto(layout, html, pagina):
    largura = PAGINA[0] - 2 * MARGEM
    item = QgsLayoutItemLabel(layout)
    item.setMode(QgsLayoutItemLabel.ModeHtml)
    item.setText(html)
    layout.addLayoutItem(item)
    item.attemptResize(QgsLayoutSize(largura, PAGINA[1] - 2 * MARGEM, QgsUnitTypes.LayoutMillimeters))
    from qgis.core import QgsLayoutPoint
    item.attemptMove(QgsLayoutPoint(MARGEM, MARGEM, QgsUnitTypes.LayoutMillimeters), page=pagina)


def montar_layout_validacao(meta_a, cls_a, meta_b, cls_b, area=None, pontos=None, satelite=None,
                            crs_grade=None, mensagem_tela=''):
    """
    Monta o layout "Validação cruzada" (4 páginas A4) e devolve
    (layout, avisos). meta_a/meta_b: metadados das camadas classificadas.
    mensagem_tela: texto atual do textEdit_validacao (usado se for do mesmo campo).
    """
    projeto = QgsProject.instance()
    gestor = projeto.layoutManager()
    base = f"Validação cruzada – {cls_a.name()} × {cls_b.name()}"
    nome, n = base, 2
    while gestor.layoutByName(nome) is not None:
        nome, n = f"{base} ({n})", n + 1
    layout = QgsPrintLayout(projeto)
    layout.initializeDefaults()
    layout.setName(nome)
    layout.pageCollection().page(0).setPageSize(
        QgsLayoutSize(PAGINA[0], PAGINA[1], QgsUnitTypes.LayoutMillimeters))
    gestor.addLayout(layout)
    avisos = []

    info_a, info_b = info_interpolacao(cls_a), info_interpolacao(cls_b)
    met_a, met_b = metodo_da_camada(cls_a, info_a), metodo_da_camada(cls_b, info_b)
    campo = campo_da_camada(cls_a, info_a) or campo_da_camada(cls_b, info_b)
    nutriente = meta_a.get('nutriente') or ''
    unidade = meta_a.get('unidade') or ''
    boletim = meta_a.get('boletim') or ''

    # camada de pontos: a gravada na interpolação, a escolhida no PDF ou
    # qualquer camada de pontos do projeto com o campo interpolado
    # Prioridade: a camada de pontos gravada na interpolação (a que gerou o
    # mapa). O combo "Camada de pontos" só vale para mapas antigos, sem esse
    # registro; se apontar outra camada, o relatório avisa e usa a gravada.
    gravada = projeto.mapLayer(info_a.get('pontos_id') or info_b.get('pontos_id') or '')
    if gravada is not None and campo and gravada.fields().indexOf(campo) >= 0:
        if pontos is not None and pontos.id() != gravada.id():
            avisos.append(f"A camada escolhida em 'Camada de pontos' ({pontos.name()}) não é a usada na "
                          f"interpolação ({gravada.name()}); a validação cruzada usou a da interpolação.")
        pontos = gravada
    else:
        if info_a.get('pontos_nome') or info_b.get('pontos_nome'):
            avisos.append("A camada de pontos usada na interpolação ("
                          f"{info_a.get('pontos_nome') or info_b.get('pontos_nome')}) não está mais no projeto; "
                          "usei a escolhida em 'Camada de pontos' ou outra com o mesmo campo.")
        if campo and pontos is not None and pontos.fields().indexOf(campo) < 0:
            avisos.append(f"A camada de pontos escolhida não tem o campo '{campo}'; procurei outra no projeto.")
            pontos = None
        pontos = achar_pontos(campo, [pontos]) if campo else pontos
    prof = profundidade_pelo_nome(pontos.name()) if pontos is not None else ''
    if not prof:
        prof = profundidade_pelo_nome(info_a.get('pontos_nome', '') or info_b.get('pontos_nome', ''))

    # ---------------------------------------------------------- página 1
    titulo = QgsLayoutItemLabel(layout)
    titulo.setText("VALIDAÇÃO CRUZADA")
    titulo.setTextFormat(_fmt(20, negrito=True))
    layout.addLayoutItem(titulo)
    from qgis.core import QgsLayoutPoint
    titulo.attemptMove(QgsLayoutPoint(MARGEM, 10, QgsUnitTypes.LayoutMillimeters))
    titulo.attemptResize(QgsLayoutSize(PAGINA[0] - 2 * MARGEM, 10, QgsUnitTypes.LayoutMillimeters))

    def linha(rotulo, valor):
        return f"<b>{escape(rotulo)}:</b> {escape(str(valor))}<br>" if valor not in (None, '') else ''

    info = (
        "<div style='font-family:Arial; font-size:10pt; line-height:125%'>"
        + linha("Data", datetime.now().strftime('%d/%m/%Y %H:%M'))
        + linha("Boletim", boletim)
        + linha("Cultura", meta_a.get('cultura'))
        + linha("Atributo", DESCRICAO_ATRIBUTO.get(nutriente, nutriente))
        + linha("Unidade", unidade)
        + linha("Profundidade", prof)
        + linha("Camada de Pontos", f"{pontos.name()} ({pontos.featureCount()} amostras)" if pontos else '')
        + linha("Shapefile da Área", area.name() if area is not None else '')
        + linha(f"Camada classificada ({CURTO_METODO.get(met_a, '1')})", cls_a.name())
        + linha(f"Camada classificada ({CURTO_METODO.get(met_b, '2')})", cls_b.name())
        + "</div>"
    )
    n_info = info.count('<br>')
    y = 22.0
    _label_html(layout, info, MARGEM, y, PAGINA[0] - 2 * MARGEM, 5.1 * n_info + 3)
    y += 5.1 * n_info + 5
    mapa_a, altura_mapa = _bloco_interpolacao(layout, 0, y, met_a, cls_a, area, satelite, meta_a, prof,
                                              crs_grade, ' 1')

    # ---------------------------------------------------------- página 2
    p2 = _nova_pagina(layout)
    mapa_b, _ = _bloco_interpolacao(layout, p2, MARGEM, met_b, cls_b, area, satelite, meta_b, prof, crs_grade,
                                    ' 2', altura=altura_mapa)

    # ------------------------------------------------- cálculos das págs. 3-4
    lin_a, tot_a = resumo_por_classe(cls_a)
    lin_b, tot_b = resumo_por_classe(cls_b)
    conc = concordancia(cls_a, cls_b)
    sc_a, n_cl = sem_classe(cls_a)
    sc_b, _ = sem_classe(cls_b)

    # info por método (para a validação cruzada a krigagem e o IDW podem
    # vir em qualquer ordem nos combos)
    por_metodo = {met_a: info_a, met_b: info_b}
    krig = idw = ajuste = None
    notas_val = []
    xy = z = None
    if pontos is not None and campo:
        xy, z = ler_pontos(pontos, campo)
        try:
            krig, idw, ajuste, notas_val = validacao_cruzada(
                por_metodo.get('krigagem', {}), por_metodo.get('idw', {}), xy, z)
        except Exception as exc:  # campo constante, poucos pontos...
            avisos.append(f"Validação cruzada não calculada: {exc}")
    else:
        avisos.append("Validação cruzada não calculada: não encontrei a camada de pontos com o campo "
                      f"'{campo or '?'}'. Escolha-a em 'Camada de pontos (opcional)'.")

    # mensagem do textEdit_validacao
    msg = info_a.get('validacao_msg') or info_b.get('validacao_msg') or ''
    origem_msg = 'registrada no momento da interpolação'
    if not msg and campo and (mensagem_tela or '').startswith(f"'{campo}'"):
        msg, origem_msg = mensagem_tela, 'copiada da caixa de validação da Aba 1'
    if not msg and xy is not None:
        try:
            if ajuste is None:
                ajuste = ag.ajustar_parametros(xy, z, int((por_metodo.get('krigagem') or {}).get('vizinhos') or 16))
            msg, origem_msg = mensagem_validacao(campo, ajuste), 'recalculada agora pelo ajuste automático'
        except Exception as exc:
            avisos.append(f"Ajuste automático não calculado: {exc}")

    # ---------------------------------------------------------- página 3
    nome_a, nome_b = CURTO_METODO.get(met_a, 'Mapa 1'), CURTO_METODO.get(met_b, 'Mapa 2')
    rot_b = {r: (ha, p) for r, ha, p in lin_b}
    linhas_comp = ''
    maior = None
    for i, (r, ha, p) in enumerate(lin_a):
        hb, pb = lin_b[i][1:] if i < len(lin_b) else rot_b.get(r, (0.0, 0.0))
        dif = hb - ha
        if maior is None or abs(dif) > abs(maior[3]):
            maior = (r, ha, hb, dif)
        linhas_comp += (f"<tr><td style='{TD}'>{escape(r)}</td>"
                        f"<td style='{TD} text-align:right'>{_num_br(ha)}</td><td style='{TD} text-align:right'>{_num_br(p, 1)}</td>"
                        f"<td style='{TD} text-align:right'>{_num_br(hb)}</td><td style='{TD} text-align:right'>{_num_br(pb, 1)}</td>"
                        f"<td style='{TD} text-align:right'>{'+' if dif > 0.005 else ''}{_num_br(dif)}</td></tr>")
    tabela_comp = (
        "<table style='border-collapse:collapse; width:100%; font-size:9.5pt'>"
        f"<tr><th style='{TH} text-align:left'>Classe</th><th style='{TH}'>{nome_a} (ha)</th><th style='{TH}'>{nome_a} (%)</th>"
        f"<th style='{TH}'>{nome_b} (ha)</th><th style='{TH}'>{nome_b} (%)</th><th style='{TH}'>Diferença (ha)<br>{nome_b} − {nome_a}</th></tr>"
        f"{linhas_comp}"
        f"<tr><td style='{TD}'><b>Total</b></td><td style='{TD} text-align:right'><b>{_num_br(tot_a)}</b></td><td style='{TD} text-align:right'>100,0</td>"
        f"<td style='{TD} text-align:right'><b>{_num_br(tot_b)}</b></td><td style='{TD} text-align:right'>100,0</td><td style='{TD}'></td></tr></table>"
    )
    comp = conc['comparada'] or 1.0
    txt_conc = (
        f"Os dois mapas foram comparados pixel a pixel ({_num_br(conc['comparada'])} ha em comum). "
        f"<b>Em {_num_br(conc['pct'], 1)}% da área ({_num_br(conc['igual'])} ha) a classe foi a mesma</b> nos dois "
        f"métodos. Em {_num_br(conc['uma'])} ha ({_num_br(100 * conc['uma'] / comp, 1)}%) o pixel ficou na classe "
        f"vizinha e em {_num_br(conc['duas'])} ha ({_num_br(100 * conc['duas'] / comp, 1)}%) a diferença foi de duas "
        f"classes ou mais."
    )
    if maior is not None and abs(maior[3]) >= 0.01:
        txt_conc += (f" A maior diferença de área ocorreu na classe <b>{escape(maior[0])}</b>: "
                     f"{_num_br(maior[1])} ha ({nome_a}) e {_num_br(maior[2])} ha ({nome_b}).")
    if len(lin_a) >= 3 and len(lin_b) >= 3 and {met_a, met_b} == {'krigagem', 'idw'}:
        ext = {met_a: lin_a[0][1] + lin_a[-1][1], met_b: lin_b[0][1] + lin_b[-1][1]}
        txt_conc += (f" As duas classes extremas (a primeira e a última da legenda) somaram "
                     f"{_num_br(ext['krigagem'])} ha na krigagem e {_num_br(ext['idw'])} ha no IDW")
        if ext['krigagem'] < ext['idw'] - 0.01:
            txt_conc += (", o que é coerente com a suavização da krigagem, que aproxima as estimativas da média "
                         "local e reduz a área dos valores extremos.")
        else:
            txt_conc += "."
    txt_conc += (" Diferenças numéricas entre os interpoladores só mudam a classe quando os valores estão "
                 "próximos dos limites das classes.")

    # parâmetros
    def linha_par(rotulo, valor):
        return f"<tr><td style='{TD}'>{escape(rotulo)}</td><td style='{TD}'>{valor}</td></tr>"

    par_k = ''
    if krig:
        par_k = (linha_par("Modelo do semivariograma", NOMES_MODELO.get(krig['modelo'], krig['modelo']))
                 + linha_par("Efeito pepita (C0)", _n(krig['C0'], '.4g'))
                 + linha_par("Patamar (C0 + C)", _n(krig['patamar'], '.4g'))
                 + linha_par("Alcance", f"{_n(krig['alcance'], ',.0f')} m")
                 + linha_par("Grau de dependência espacial", "não se aplica (modelo linear, sem patamar)" if krig['GD'] is None else
                             f"{_n(krig['GD'], '.0f')}% ({classe_gd(krig['GD'])})")
                 + linha_par("Vizinhos usados", str(krig['vizinhos']))
                 + (linha_par("Raio de busca", f"{_n(krig['raio'], ',.0f')} m") if krig.get('raio') else '')
                 + (linha_par("Tamanho do pixel", f"{_n(float(krig['pixel']), '.0f')} m") if krig.get('pixel') else '')
                 + ('' if krig['origem'] == 'gravados' else linha_par("Origem", "ajuste automático (não gravados)")))
    par_i = ''
    if idw:
        par_i = (linha_par("Potência (p)", _n(float(idw['potencia']), 'g'))
                 + linha_par("Vizinhos usados", "todos os pontos")
                 + (linha_par("Tamanho do pixel", f"{_n(float(idw['pixel']), '.0f')} m") if idw.get('pixel') else '')
                 + ('' if idw['origem'] == 'gravados' else linha_par("Origem", "ajuste automático (não gravada)")))
    tabela_par = (
        "<table style='border-collapse:collapse; width:100%; font-size:9.5pt'><tr>"
        f"<td style='vertical-align:top; width:50%; padding-right:6px'><b>Krigagem ordinária</b>"
        f"<table style='border-collapse:collapse; width:100%'>{par_k or linha_par('—', 'não disponível')}</table></td>"
        f"<td style='vertical-align:top; width:50%; padding-left:6px'><b>IDW</b>"
        f"<table style='border-collapse:collapse; width:100%'>{par_i or linha_par('—', 'não disponível')}</table></td>"
        "</tr></table>"
    )
    txt_metodos = (
        "<b>IDW (inverso da distância ponderada).</b> O valor de cada pixel é a média ponderada de todos os "
        "pontos amostrados, com peso 1/d<sup>p</sup> (d = distância ao ponto, p = potência). Não usa nenhum modelo "
        "da variabilidade espacial: quanto maior a potência, mais o peso se concentra no ponto mais próximo, o mapa "
        "reproduz melhor cada amostra e aparecem manchas circulares ao redor delas (\"olhos de boi\"). As "
        "estimativas nunca passam do menor e do maior valor medido.<br><br>"
        "<b>Krigagem ordinária.</b> Os pesos dos vizinhos são calculados a partir do semivariograma ajustado aos "
        "dados, que mede até que distância as amostras ainda se parecem (alcance), quanto da variação é aleatória "
        "ou ocorre em distâncias menores que a malha (efeito pepita) e qual a variação total (patamar). Os pesos "
        "consideram a distância até o pixel e também a posição dos vizinhos entre si (pontos agrupados dividem o "
        "peso), dão estimativas sem viés e de variância mínima e produzem uma superfície mais suave. Quanto maior "
        "o efeito pepita, mais a krigagem se aproxima da média local dos vizinhos.<br><br>"
        "<b>Grau de dependência espacial (GD)</b> = C0 / (C0 + C) × 100: até 25% forte, de 25% a 75% moderada e "
        "acima de 75% fraca (Cambardella et al., 1994)."
    )
    html3 = (
        "<div style='font-family:Arial; font-size:10pt; line-height:125%'>"
        "<div style='font-size:16pt; margin-bottom:6px'><b>Comparação entre as interpolações</b></div>"
        f"<div style='font-size:11.5pt; margin-bottom:3px'><b>Área por classe nos dois mapas</b></div>{tabela_comp}"
        f"<div style='margin-top:6px'>{txt_conc}</div>"
        "<div style='font-size:11.5pt; margin-top:10px; margin-bottom:3px'><b>Parâmetros usados</b></div>"
        f"{tabela_par}"
        "<div style='font-size:11.5pt; margin-top:10px; margin-bottom:3px'><b>Diferenças entre os métodos</b></div>"
        f"<div>{txt_metodos}</div></div>"
    )
    p3 = _nova_pagina(layout)
    _pagina_texto(layout, html3, p3)

    # ---------------------------------------------------------- página 4
    n_pts = len(z) if z is not None else 0
    txt_conta = (
        "O plugin usa a validação cruzada do tipo <b>deixar-um-fora</b> (<i>leave-one-out</i>): cada um dos "
        f"{n_pts or 'n'} pontos amostrados é retirado por vez, o seu valor é estimado pelos demais com o mesmo "
        "método e os mesmos parâmetros da interpolação, e o valor estimado (ẑ) é comparado com o medido (z). "
        "Repetida para todos os pontos, a conta gera os erros abaixo, na unidade do atributo:"
        "<ul style='margin-top:2px; margin-bottom:2px'>"
        "<li><b>ME</b> (erro médio) = Σ(ẑ − z) / n — mostra o viés: perto de zero é o ideal; positivo indica "
        "que o método superestima e negativo, que subestima.</li>"
        "<li><b>MAE</b> (erro absoluto médio) = Σ|ẑ − z| / n — o erro típico de cada estimativa.</li>"
        "<li><b>RMSE</b> (raiz do erro quadrático médio) = √[Σ(ẑ − z)² / n] — pesa mais os erros grandes; é o "
        "critério usado pelo plugin para escolher o modelo, a potência e o método de menor erro.</li>"
        "<li><b>R²</b> — quadrado da correlação entre os valores medidos e os estimados: quanto mais perto de 1, "
        "melhor o mapa reproduz as amostras.</li></ul>"
        "Na krigagem, cada ponto é estimado pelos vizinhos mais próximos com o semivariograma ajustado; no IDW, "
        "por todos os demais pontos, com o peso 1/d<sup>p</sup>."
    )
    if krig and krig.get('raio'):
        txt_conta += " A validação da krigagem não aplica o raio de busca, só o número de vizinhos."

    tab_val = ''
    veredito = ''
    if krig and idw:
        def lin(rot, k, i, fmt, menor_melhor=True, abs_=False):
            vk, vi = (abs(k), abs(i)) if abs_ else (k, i)
            mk = (vk < vi) if menor_melhor else (vk > vi)
            mi = (vi < vk) if menor_melhor else (vi > vk)
            b = lambda v, m: f"<b>{_n(v, fmt)}</b>" if m else _n(v, fmt)
            return (f"<tr><td style='{TD}'>{rot}</td><td style='{TD} text-align:right'>{b(k, mk)}</td>"
                    f"<td style='{TD} text-align:right'>{b(i, mi)}</td></tr>")
        tab_val = (
            "<table style='border-collapse:collapse; width:70%; font-size:9.5pt'>"
            f"<tr><th style='{TH} text-align:left'>Métrica</th><th style='{TH}'>Krigagem</th><th style='{TH}'>IDW</th></tr>"
            + lin("ME (erro médio)", krig['ME'], idw['ME'], '.3g', abs_=True)
            + lin("MAE (erro absoluto médio)", krig['MAE'], idw['MAE'], '.3g')
            + lin("RMSE (raiz do erro quadrático médio)", krig['RMSE'], idw['RMSE'], '.3g')
            + lin("R² (medido × estimado)", krig['R2'], idw['R2'], '.2f', menor_melhor=False)
            + "</table><div style='font-size:8.5pt; color:#444444'>Em negrito, o melhor valor de cada métrica "
              f"({n_pts} pontos; unidade dos erros: a do campo '{escape(campo)}' na camada de pontos).</div>"
        )
        melhor = 'krigagem' if krig['RMSE'] < idw['RMSE'] else 'IDW'
        dif = abs(krig['RMSE'] - idw['RMSE']) / max(krig['RMSE'], idw['RMSE']) * 100 if max(krig['RMSE'], idw['RMSE']) > 0 else 0.0
        veredito = (f"<b>Menor erro: {melhor}</b> — o RMSE {'do IDW' if melhor == 'krigagem' else 'da krigagem'} foi "
                    f"{_n(dif, '.1f')}% maior.")
        if dif < 2:
            veredito += (" Como a diferença é pequena, os dois mapas representam o atributo de forma "
                         "praticamente equivalente.")
    elif krig or idw:
        tab_val = "<div>Só foi possível calcular a validação de um dos métodos.</div>"

    # explicação da mensagem do textEdit
    exp_msg = (
        "Como ler a mensagem: <b>'campo' (n pontos)</b> é o atributo e o número de amostras válidas; <b>lag</b> é a "
        "largura das classes de distância do semivariograma experimental (distância mediana até o vizinho mais "
        "próximo, arredondada à dezena) e <b>classes até ... m</b> são as classes com pelo menos 30 pares de pontos, "
        "até a metade da maior distância entre pontos. Em <b>Krigagem</b> aparecem o modelo de menor RMSE entre os "
        "cinco testados (linear, linear com patamar, esférico, exponencial e gaussiano), o efeito pepita, o alcance, "
        "o patamar, o grau de dependência espacial (GD) e os erros da validação cruzada desse modelo. Em <b>IDW</b>, "
        "a potência de menor RMSE entre 1, 2 e 3 e os seus erros. <b>Menor erro</b> indica o método com menor RMSE, "
        "e os parâmetros são preenchidos na Aba 1 para a interpolação."
    )
    if msg and (krig and krig['origem'] == 'gravados' or idw and idw['origem'] == 'gravados'):
        exp_msg += (" Se a interpolação foi feita com parâmetros diferentes dos sugeridos, a tabela acima (que usa "
                    "os parâmetros realmente usados) pode diferir da mensagem.")
    bloco_msg = (
        "<div style='font-size:11.5pt; margin-top:10px; margin-bottom:3px'><b>Mensagem do ajuste automático "
        "(caixa de validação da Aba 1)</b></div>"
        + (f"<div style='border:1px solid #808080; padding:5px; background-color:#f4f4f4; font-size:9pt'>{escape(msg)}</div>"
           f"<div style='font-size:8.5pt; color:#444444'>Mensagem {origem_msg}.</div>"
           f"<div style='margin-top:4px; font-size:9.5pt'>{exp_msg}</div>" if msg else
           "<div>Mensagem não disponível.</div>")
    )

    # hipóteses
    h1_ok = sc_a < 0.005 and sc_b < 0.005
    h1 = (f"<b>Hipótese 1</b> — a classificação automática gera mapas só com as classes previstas, sem valores "
          f"contínuos remanescentes: <b>{'atendida' if h1_ok else 'não atendida'}</b>. "
          + (f"Toda a área dos dois mapas ({_num_br(tot_a)} ha e {_num_br(tot_b)} ha) recebeu uma das {n_cl} classes "
             "da legenda, sem pixels sem classe." if h1_ok else
             f"Ficaram sem classe {_num_br(sc_a)} ha no {nome_a} e {_num_br(sc_b)} ha no {nome_b}."))
    enunciado_h2 = ("<b>Hipótese 2</b> — o desempenho relativo do IDW e da krigagem ordinária, avaliado por validação "
                    "cruzada, varia conforme o atributo, em função da intensidade da dependência espacial de cada um "
                    "(Kravchenko, 2003)")
    nota_tcc = ("<div style='margin-top:3px; font-size:9pt; color:#444444'>A hipótese é avaliada no conjunto dos "
                "atributos, e não por um mapa isolado. No trabalho, ela foi confirmada quanto ao atributo (a krigagem "
                "teve melhor desempenho para o potássio e o IDW, para o fósforo), mas não quanto ao grau de dependência "
                "espacial, que não acompanhou a vantagem de um método sobre o outro.</div>")
    if krig and idw:
        k_melhor = krig['RMSE'] < idw['RMSE']
        quem = 'da krigagem' if k_melhor else 'do IDW'
        maior_rmse = max(krig['RMSE'], idw['RMSE'])
        dif = abs(krig['RMSE'] - idw['RMSE']) / maior_rmse * 100 if maior_rmse > 0 else 0.0
        empate = dif < 2.0
        res_val = (f"Na validação cruzada, os dois métodos empataram (RMSE {_n(dif, '.2f')}% diferente, abaixo de 2%; o menor foi "
                   f"{quem})." if empate else
                   f"Na validação cruzada, o menor RMSE foi {quem} ({_n(dif, '.1f')}% menor).")
        # alcance no teto da busca do ajuste automático (3 × a maior distância
        # do semivariograma): o patamar não foi alcançado dentro da área
        teto = ''
        if xy is not None and krig['GD'] is not None:
            try:
                dmax = ag.semivariograma_experimental(xy, z)[1]
                if krig['alcance'] >= 0.98 * 3.0 * dmax:
                    teto = (f" Atenção: o alcance ({_n(krig['alcance'], ',.0f')} m) ficou no limite da busca do ajuste "
                            f"automático (3 × {_n(dmax, ',.0f')} m, a maior distância do semivariograma). A semivariância "
                            "não estabilizou dentro da área, e o GD calculado deve ser lido com cautela, como no modelo "
                            "linear.")
            except Exception as erro:
                from qgis.core import Qgis, QgsMessageLog
                QgsMessageLog.logMessage(f"Alcance do semivariograma não verificado: {erro}", "MapeadorCorretivos", Qgis.Info)
        gd = krig['GD']
        if gd is None:
            h2 = (f"{enunciado_h2}. O melhor ajuste do semivariograma foi o modelo linear, sem patamar: a semivariância "
                  "cresce até a maior distância amostrada, o que indica variação em escala maior que a da área, "
                  "compatível com tendência nos dados (Vieira, 2000). Sem patamar, o grau de dependência espacial (GD) "
                  f"não se aplica, e não há como comparar o desempenho dos métodos com a dependência. {res_val}")
            veredito_h2 = "Hipótese 2 neste atributo: NÃO AVALIÁVEL (semivariograma sem patamar; o GD não se aplica)."
        else:
            cat = classe_gd(gd)
            forte = cat in ('forte', 'moderada')
            h2 = (f"{enunciado_h2}. Neste atributo, o GD foi de {_n(gd, '.0f')}% (dependência {cat}). {res_val} "
                  "Pela hipótese, com dependência forte ou moderada a krigagem deveria ter menor erro, e com "
                  "dependência fraca o IDW deveria ser igual ou melhor.")
            if forte and k_melhor and not empate:
                h2 += " A krigagem teve vantagem, como esperado."
                atende = True
            elif forte and empate:
                h2 += (" Mesmo com dependência espacial " + cat + ", a krigagem não teve vantagem clara sobre o IDW: "
                       "a diferença de erro ficou abaixo de 2%, o que indica que a estrutura espacial captada pelo "
                       "semivariograma não melhorou as estimativas na malha amostrada.")
                atende = False
            elif forte:
                h2 += (" Mesmo com dependência espacial " + cat + ", o IDW teve menor erro. Isso ocorre quando boa parte "
                       "da variação está em distâncias menores que o espaçamento entre os pontos, ou quando a "
                       "suavização da krigagem reduz os valores extremos, situação em que dar mais peso ao ponto mais "
                       "próximo, como faz o IDW, estima melhor (como ocorreu para o fósforo no trabalho).")
                atende = False
            elif not k_melhor or empate:
                h2 += (" Com dependência fraca, o semivariograma traz pouca informação, e a krigagem não teve vantagem, "
                       "como esperado.")
                atende = True
            else:
                h2 += (" Mesmo com dependência fraca, a krigagem teve menor erro, o que não segue o esperado: a "
                       "suavização em direção à média local compensou a falta de estrutura espacial.")
                atende = False
            h2 += teto
            veredito_h2 = f"Hipótese 2 neste atributo: {'ATENDIDA' if atende else 'NÃO ATENDIDA'}."
        h2 += f"<div style='margin-top:4px'><b>{veredito_h2}</b></div>" + nota_tcc
    else:
        h2 = (f"{enunciado_h2}: não avaliada neste relatório, porque a validação cruzada não pôde ser calculada."
              "<div style='margin-top:4px'><b>Hipótese 2 neste atributo: NÃO AVALIÁVEL (sem validação cruzada).</b></div>")

    notas = notas_val + avisos
    fonte = FONTES.get(boletim, boletim or 'o boletim selecionado')
    html4 = (
        "<div style='font-family:Arial; font-size:10pt; line-height:125%'>"
        "<div style='font-size:16pt; margin-bottom:6px'><b>Validação cruzada</b></div>"
        f"<div>{txt_conta}</div>"
        f"<div style='margin-top:6px'>{tab_val}</div>"
        + (f"<div style='margin-top:4px'>{veredito}</div>" if veredito else '')
        + bloco_msg
        + "<div style='font-size:11.5pt; margin-top:10px; margin-bottom:3px'><b>Hipóteses do trabalho</b></div>"
        f"<div>{h1}</div><div style='margin-top:4px'>{h2}</div>"
        + ''.join(f"<div style='margin-top:4px; font-size:8.5pt; color:#7a3b00'>Obs.: {escape(t)}</div>" for t in notas)
        + f"<div style='margin-top:10px; font-size:8.5pt'>{escape(TEXTO_FONTE.format(fonte=fonte))}</div>"
        "</div>"
    )
    p4 = _nova_pagina(layout)
    _pagina_texto(layout, html4, p4)

    mapa_a.refresh()
    mapa_b.refresh()
    layout.refresh()
    return layout, avisos
