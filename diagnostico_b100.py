# -*- coding: utf-8 -*-
"""
Página 2 do relatório em PDF: "Diagnóstico – <cultura>".

Para cada cultura e atributo classificado, as linhas da tabela
(Atributo | Unidade | Condição | Diagnóstico | Fonte) e as observações do
rodapé. Só entram as linhas que fazem sentido para o atributo do PDF.

Fontes:
  ¹ Sousa et al. (1992), citados por Vitti et al. (2008): critério de
    gessagem para grãos (soja e milho), o mesmo que o plugin usa no cálculo
    da NG — o Boletim 100 não traz critério próprio para essas culturas.
  Demais linhas: Boletim 100/IAC (2022), com a página IMPRESSA.
"""

VITTI = '¹'
FONTE_VITTI = ("¹ Sousa et al. (1992), citados por Vitti et al. (2008): critério de gessagem para "
               "grãos usado pelo plugin no cálculo da NG (o Boletim 100 não traz critério próprio "
               "para soja e milho).")
FONTE_B100 = "Demais linhas: Boletim 100/IAC (2022) — página impressa indicada."


def _b(p):
    return f"B100, p. {p}"


# ------------------------------------------------------------------ linhas
_CA_GRAOS = ('Cálcio (Ca²⁺)', 'mmolc/dm³', 'Menor que 5,0 (< 0,5 cmolc/dm³) em 20–40 cm',
             'Crítico/deficiente: as raízes não se aprofundam por falta de cálcio.', VITTI)
_AL_GRAOS = ('Alumínio (Al³⁺)', 'mmolc/dm³', 'Maior que 5,0 (> 0,5 cmolc/dm³) em 20–40 cm',
             'Tóxico: queima e deformação das pontas das raízes.', VITTI)
_M_GRAOS = ('Saturação por alumínio (m%)', '%', 'Maior que 20% em 20–40 cm',
            'Gatilho de gessagem: restringe o acesso das raízes à água em veranicos.', VITTI)
_M_GERAL = ('Saturação por alumínio (m%)', '%', 'Maior que 40%',
            'Barreira química ao crescimento de raízes (critério geral do boletim).', _b(65))
_V_GRAOS = ('Saturação por bases (V%)', '%', 'Menor que 35% em 20–40 cm',
            'Subsolo quimicamente pobre (lixiviado, sem bases): gessagem indicada.', VITTI)
_CA_B100 = ('Cálcio (Ca²⁺)', 'mmolc/dm³', 'Sem limite próprio no boletim',
            'O boletim interpreta o Ca pela V%; Ca < 4,0 mmolc/dm³ aparece só como referência '
            'de barreira química.', _b(65))

LINHAS = {
    'Soja': {
        'Ca': [_CA_GRAOS, _AL_GRAOS],
        'm%': [_M_GRAOS, _AL_GRAOS, _M_GERAL],
        'V%': [_V_GRAOS,
               ('Saturação por bases (V%)', '%', 'Abaixo de 40% em 20–40 cm',
                'Para produtividades elevadas, corrigir a acidez dessa camada até V ≥ 40%.', _b(210))],
        'NG': [_CA_GRAOS, _AL_GRAOS, _M_GRAOS, _V_GRAOS],
        'S': [('Enxofre (S-SO₄²⁻)', 'mg/dm³', 'Menor que 15 em 20–40 cm',
               'Baixo: aplicar 15 kg/ha de S (sulfato) por tonelada de grãos esperada; gesso a '
               'lanço em pré-plantio é uma forma econômica.', _b(212))],
        'Mg': [('Magnésio (Mg²⁺)', 'mmolc/dm³', 'Abaixo de 8 em 0–20 cm',
                'A calagem deve elevar V a 70% e o Mg a no mínimo 8 mmolc/dm³.', _b(210))],
        'P': [('Fósforo (P resina)', 'mg/dm³', 'Até 6',
               'Fosfatagem: 100 kg/ha de P2O5 incorporado, além da dose da tabela.', _b(211)),
              ('Fósforo (P resina)', 'mg/dm³', 'Acima de 80',
               'Aplicar só 20 kg/ha de P2O5 como arranque.', _b(212))],
        'K': [('Potássio (K⁺)', 'mmolc/dm³', 'Acima de 6,0',
               'A adubação potássica pode ser suprimida.', _b(212)),
              ('Potássio (K⁺)', 'kg/ha de K2O', 'Qualquer teor',
               'Não aplicar mais de 50 kg/ha de K2O no sulco (efeito salino).', _b(211))],
        'Mn': [('Manganês (Mn)', 'mg/dm³', 'Até 1,3',
                'Aplicar 5 kg/ha de Mn (cultivares RR com Mn > 1,3: 2,5 kg/ha).', _b(212))],
    },
    'Milho': {
        'Ca': [_CA_GRAOS, _AL_GRAOS],
        'm%': [_M_GRAOS, _AL_GRAOS, _M_GERAL],
        'V%': [_V_GRAOS],
        'NG': [_CA_GRAOS, _AL_GRAOS, _M_GRAOS, _V_GRAOS],
        'S': [('Enxofre (S-SO₄²⁻)', 'mg/dm³', 'Sem critério de solo',
               'Aplicar 20 kg/ha de S para até 8 t/ha de grãos e 40 kg/ha acima disso.', _b(204))],
        'Mg': [('Magnésio (Mg²⁺)', 'mmolc/dm³', 'Abaixo de 8 em 0–20 cm',
                'A calagem deve elevar V a 70% e o Mg a no mínimo 8 mmolc/dm³.', _b(201))],
        'P': [('Fósforo (P resina)', 'mg/dm³', 'Acima de 80',
               'Aplicar só 20 a 40 kg/ha de P2O5 como arranque.', _b(202))],
        'K': [('Potássio (K⁺)', 'mmolc/dm³', 'Acima de 6,0',
               'A adubação potássica pode ser suprimida.', _b(202))],
        'Zn': [('Zinco (Zn)', 'mg/dm³', 'Menor que 0,6', 'Aplicar 4 kg/ha de Zn.', _b(204)),
               ('Zinco (Zn)', 'mg/dm³', 'De 0,6 a 1,2', 'Aplicar 2 kg/ha de Zn.', _b(204))],
    },
    'Café': {
        'Ca': [_CA_B100],
        'm%': [('Saturação por alumínio (m%)', '%', 'Acima de 50% em 20–40 cm',
                'Aplicar gesso localizado na faixa de adubação (dose pela textura do solo).', _b(169)),
               _M_GERAL],
        'V%': [('Saturação por bases (V%)', '%', 'Abaixo de 25% em 20–40 cm',
                'Aumentar em 50% a dose de calcário da camada arável e aplicar gesso.', _b(169))],
        'NG': [('Saturação por alumínio (m%)', '%', 'Acima de 50% em 20–40 cm',
                'Gessagem indicada.', _b(169)),
               ('Saturação por bases (V%)', '%', 'Abaixo de 25% em 20–40 cm',
                'Gessagem indicada.', _b(169))],
        'S': [('Enxofre (S-SO₄²⁻)', 'mg/dm³', 'Acima de 20 em 20–40 cm',
               'A adubação com S (cerca de 1 kg de S para 8 kg de N) pode ser dispensada.', _b(171))],
        'Mg': [('Magnésio (Mg²⁺)', 'mmolc/dm³', 'Abaixo de 8 na camada arável',
                'A calagem deve elevar V a 70% e o Mg a no mínimo 8 mmolc/dm³.', _b(168))],
        'P': [('Fósforo (P resina)', 'mg/dm³', 'Acima de 80',
               'Não aplicar P (evita desequilíbrio entre nutrientes).', _b(170))],
        'K': [('Potássio (K⁺)', 'mmolc/dm³', 'Acima de 6,0', 'Não aplicar K.', _b(170))],
        'B': [('Boro (B)', 'mg/dm³', '< 0,60 | 0,60–1,00 | > 1,00',
               'B via solo: 4/3, 3/2 e 2/1 kg/ha (cultivar de porte baixo/alto).', _b(172))],
        'Zn': [('Zinco (Zn)', 'mg/dm³', '< 5 | 5–10',
                'Zn via folha: 4/3 e 2/2 kg/ha (cultivar de porte baixo/alto).', _b(172))],
    },
    'Cana-de-Açúcar': {
        'Ca': [_CA_B100],
        'm%': [('Saturação por alumínio (m%)', '%', 'Acima de 30% em 25–50 cm',
                'Gessagem (argila em g/kg × 6 = kg/ha de gesso) e calagem também da camada '
                '25–50 cm (dose para V = 70%, somada).', f"{_b(180)}–181"),
               _M_GERAL],
        'V%': [('Saturação por bases (V%)', '%', 'Abaixo de 40% em 25–50 cm',
                'Gessagem: argila (g/kg) × 6 = kg/ha de gesso.', _b(181)),
               ('Saturação por bases (V%)', '%', 'Abaixo de 50% em 25–50 cm',
                'Corrigir a acidez em profundidade: somar a dose de calcário para V = 70% nessa '
                'camada.', _b(180))],
        'NG': [('Saturação por bases (V%)', '%', 'Abaixo de 40% em 25–50 cm',
                'Gessagem indicada.', _b(181)),
               ('Saturação por alumínio (m%)', '%', 'Acima de 30% em 25–50 cm',
                'Gessagem indicada.', _b(181))],
        'S': [('Enxofre (S-SO₄²⁻)', 'mg/dm³', 'Abaixo de 15 em 25–50 cm',
               'Sem indicação de gessagem: 1 t/ha de gesso como fonte de S (ou 50 kg/ha de S).',
               f"{_b(181)} e 184")],
        'Mg': [('Magnésio (Mg²⁺)', 'mmolc/dm³', 'Teor baixo em 0–25 cm',
                'Usar calcário com pelo menos 12% de MgO para manter o Mg acima de 8 mmolc/dm³.',
                _b(180))],
        'P': [('Fósforo (P resina)', 'mg/dm³', 'Abaixo de 7',
               'Fosfatagem: 120 kg/ha de P2O5 (argila ≤ 25%) ou 150 kg/ha (demais solos).', _b(184))],
        'K': [('Potássio (K⁺)', 'mmolc/dm³', 'Acima de 6,0', 'Dispensar a adubação potássica.', _b(184))],
        'B': [('Boro (B)', 'mg/dm³', '< 0,2 | 0,2–0,6', 'Aplicar 2 e 1 kg/ha de B.', _b(184))],
        'Cu': [('Cobre (Cu)', 'mg/dm³', 'Menor que 0,3', 'Aplicar 5 kg/ha de Cu.', _b(184))],
        'Mn': [('Manganês (Mn)', 'mg/dm³', 'Menor que 1,2', 'Aplicar 5 kg/ha de Mn.', _b(184))],
        'Zn': [('Zinco (Zn)', 'mg/dm³', '< 0,6 | 0,6–1,2 | > 1,2',
                'Aplicar 10, 5 e 2 kg/ha de Zn.', _b(184))],
    },
}

# ------------------------------------------------------------------ calagem (NC)
_NC_FORMULA = ('Necessidade de calagem (NC)', 't/ha', 'NC = CTC × (V2 − V1) / (10 × PRNT)',
               'Método da saturação por bases (CTC em mmolc/dm³, V em %, PRNT em %).', _b(68))
_NC_PRNT = ('PRNT do calcário', '%', 'Não determinado',
            'Para calcários moídos, pode-se adotar PRNT médio de 80%.', _b(71))
LINHAS['Soja']['NC'] = [_NC_FORMULA,
                        ('V2 (meta)', '%', '70% na camada de 0–20 cm',
                         'Elevar V a 70% e o Mg a no mínimo 8 mmolc/dm³.', _b(210)), _NC_PRNT]
LINHAS['Milho']['NC'] = [_NC_FORMULA,
                         ('V2 (meta)', '%', '70% na camada de 0–20 cm',
                          'Elevar V a 70% e o Mg a no mínimo 8 mmolc/dm³.', _b(201)), _NC_PRNT]
LINHAS['Café']['NC'] = [_NC_FORMULA,
                        ('V2 (meta)', '%', '70% na camada arável',
                         'Elevar V a 70% e o Mg a no mínimo 8 mmolc/dm³.', _b(168)),
                        ('V% em 20–40 cm', '%', 'Abaixo de 25%',
                         'Aumentar em 50% a dose calculada para a camada arável.', _b(169)), _NC_PRNT]
LINHAS['Cana-de-Açúcar']['NC'] = [_NC_FORMULA,
                                  ('V2 (meta)', '%', '70% na camada de 0–25 cm',
                                   'Aplicar no mínimo 1,5 t/ha de calcário (PRNT = 100%).', _b(180)),
                                  ('V% ou m% em 25–50 cm', '%', 'V < 50% ou m > 30%',
                                   'Calcular também a dose para V = 70% nessa camada e somar.', _b(180)),
                                  _NC_PRNT]

# ------------------------------------------------------------------ rodapé
_CAMG = [('Relação Ca/Mg', '—', 'Entre 0,5 e 30',
          'Em geral não afeta a produção, desde que nem o Ca nem o Mg estejam deficientes.', _b(118)),
         ('Relação Ca/Mg', '—', 'Menor que 0,5 ou maior que 30',
          'Fora da faixa citada pelo boletim: conferir se o Ca ou o Mg está deficiente.', _b(118))]
_RODAPE_CAMG = ("O boletim considera mais importante a relação Mg:K: quando a participação do K na CTC "
                "se aproxima ou supera a do Mg, pode haver deficiência de Mg (Boletim 100, p. 118).")


def _gatilho_graos(cultura_txt):
    return (f"Se a análise de 20–40 cm apresentar <b>Ca menor que 5</b> OU <b>Al maior que 5 "
            f"mmolc/dm³</b> (OU <b>m% &gt; 20%</b>, OU <b>V% &lt; 35%</b>), a resposta da adubação "
            f"da {cultura_txt} é disparar o cálculo da necessidade de gesso agrícola (*). ¹")


RODAPES = {
    'Soja': {
        'S': ["<b>Enxofre no subsolo:</b> o enxofre costuma se acumular naturalmente na camada de "
              "20–40 cm por lixiviação. Se mesmo no subsolo o S estiver abaixo de 15 mg/dm³, a soja "
              "tende a sofrer restrição de enxofre (Boletim 100, p. 212)."],
        'Ca/Mg': [_RODAPE_CAMG],
    },
    'Milho': {'Ca/Mg': [_RODAPE_CAMG]},
    'Café': {'Ca/Mg': [_RODAPE_CAMG]},
    'Cana-de-Açúcar': {'Ca/Mg': [_RODAPE_CAMG]},
}
for _c in LINHAS:
    LINHAS[_c]['Ca/Mg'] = _CAMG
for _c, _txt in (('Soja', 'soja'), ('Milho', 'cultura do milho')):
    for _n in ('Ca', 'm%', 'V%', 'NG'):
        RODAPES[_c].setdefault(_n, []).append(_gatilho_graos(_txt))

# atributos cujo rodapé mostra o resumo da calagem calculada
COM_NC = ('NC',)
# atributos cujo rodapé mostra a NG calculada (*)
COM_NG = ('Ca', 'm%', 'V%', 'NG')


def cultura_base(cultura):
    c = cultura or ''
    if c.startswith('Milho'):
        return 'Milho'
    if c.startswith('Cana'):
        return 'Cana-de-Açúcar'
    if c.startswith('Café'):
        return 'Café'
    if c.startswith('Soja'):
        return 'Soja'
    return None


def conteudo(cultura, nutriente):
    """(cultura_base, linhas, rodapés) ou None quando não há diagnóstico."""
    base = cultura_base(cultura)
    if base is None:
        return None
    linhas = LINHAS.get(base, {}).get(nutriente)
    if not linhas:
        return None
    return base, linhas, list(RODAPES.get(base, {}).get(nutriente, []))


def _profundidade(nome):
    import re
    m = re.search(r'(?<!\d)(\d{2})\s*(?:a|-)\s*(\d{2})(?!\d)', nome or '')
    return (int(m.group(1)), int(m.group(2)), m.start()) if m else None


def _camada_da_area(pontos, campo, subsolo):
    """Camada de pontos da MESMA área (mesmo prefixo antes da profundidade) com
    o campo pedido, na camada certa (subsolo: >= 20 cm; senão: 0-20 cm)."""
    from qgis.core import QgsProject, QgsVectorLayer
    from difflib import SequenceMatcher
    prof = _profundidade(pontos.name())
    ok = (lambda p: p and p[0] >= 20) if subsolo else (lambda p: p and p[0] < 20)
    if prof is None:
        return pontos if pontos.fields().indexOf(campo) >= 0 else None
    if ok(prof) and pontos.fields().indexOf(campo) >= 0:
        return pontos
    prefixo = pontos.name()[:prof[2]]
    cands = []
    for lyr in QgsProject.instance().mapLayers().values():
        if isinstance(lyr, QgsVectorLayer) and lyr.fields().indexOf(campo) >= 0:
            p = _profundidade(lyr.name())
            if ok(p) and lyr.name()[:p[2]] == prefixo:
                cands.append(lyr)
    if not cands:
        return None
    cands.sort(key=lambda c: SequenceMatcher(None, c.name(), pontos.name()).ratio())
    return cands[-1]


def _valores(camada, campo):
    idx = camada.fields().indexOf(campo)
    out = []
    for f in camada.getFeatures():
        try:
            out.append(float(f[idx]))
        except (TypeError, ValueError):
            pass
    return out


def _br(x, casas=2):
    s = f"{x:,.{casas}f}"
    return s.replace(',', '§').replace('.', ',').replace('§', '.')


def resumo_nc(pontos, classificada, origem):
    """
    Resumo da calagem para o rodapé do PDF de NC:
      - nos pontos (campo NC_t_ha da camada de 0-20 cm): quantos com calagem,
        mínimo, máximo e média;
      - no mapa: área, dose média dos pixels do raster interpolado (camada de
        origem) e total de calcário, comparado com a dose única pela média dos pontos.
    """
    textos = []
    media_pontos = None
    camada = _camada_da_area(pontos, 'NC_t_ha', subsolo=False) if pontos is not None else None
    if camada is None:
        textos.append("Escolha em 'Relatório em PDF' a camada de pontos de 0–20 cm com o campo "
                      "NC_t_ha (Aba 3) para mostrar aqui o resumo da calagem nos pontos.")
    else:
        v = _valores(camada, 'NC_t_ha')
        if v:
            com = [x for x in v if x > 0]
            media_pontos = sum(v) / len(v)
            t = (f"<b>Nos pontos</b> ('{camada.name()}'): calagem indicada em {len(com)} de {len(v)} "
                 f"pontos; NC de {_br(min(v))} a {_br(max(v))} t/ha, média de {_br(media_pontos)} t/ha")
            if com and len(com) < len(v):
                t += f" (média de {_br(sum(com) / len(com))} t/ha nos pontos com calagem)"
            textos.append(t + ".")
            neg = [x for x in _valores(camada, 'NC_calc') if x < 0] if camada.fields().indexOf('NC_calc') >= 0 else []
            if neg:
                textos.append(f"Em {len(neg)} pontos a V% atual já supera a V2 (NC calculada negativa): "
                              f"a dose a aplicar foi gravada como 0.")
    # mapa
    area_ha = None
    if classificada is not None and classificada.fields().indexOf('AREA_HA') >= 0:
        area_ha = sum(_valores(classificada, 'AREA_HA'))
    media_mapa = None
    try:
        from qgis.core import QgsProject, QgsRasterLayer
        from osgeo import gdal
        import numpy as np
        rasters = [r for r in QgsProject.instance().mapLayersByName(origem or '') if isinstance(r, QgsRasterLayer)]
        if rasters:
            ds = gdal.Open(rasters[-1].source())
            b = ds.GetRasterBand(1)
            a = b.ReadAsArray().astype(float)
            nd = b.GetNoDataValue()
            ds = None
            ok = np.isfinite(a) & ((a != nd) if nd is not None else True)
            if ok.any():
                media_mapa = float(np.clip(a[ok], 0, None).mean())
    except Exception:
        media_mapa = None
    if area_ha:
        t = f"<b>No mapa</b> ({_br(area_ha, 1)} ha)"
        if media_mapa is not None:
            t += (f": dose média de {_br(media_mapa)} t/ha, total de cerca de "
                  f"{_br(media_mapa * area_ha, 0)} t de calcário")
            if media_pontos is not None:
                t += (f"; uma dose única igual à média dos pontos ({_br(media_pontos)} t/ha) somaria "
                      f"{_br(media_pontos * area_ha, 0)} t")
        textos.append(t + ". A área de cada classe de dose está na tabela da página 1.")
    return textos


def _camada_ng_subsolo(pontos):
    """
    A NG é calculada na camada de 20-40 cm (25-50 cm na cana). Se a camada de
    pontos escolhida no PDF for a de 0-20 cm, procura no projeto a camada de
    subsolo da MESMA área (mesmo prefixo antes da profundidade, ex.:
    'Area54_Noroeste_') que tenha o campo NG_t_ha. Retorna (camada, aviso).
    """
    from qgis.core import QgsProject, QgsVectorLayer
    if pontos is None:
        return None, None
    prof = _profundidade(pontos.name())
    if prof and prof[0] >= 20 and pontos.fields().indexOf('NG_t_ha') >= 0:
        return pontos, None
    if not prof:
        return (pontos, None) if pontos.fields().indexOf('NG_t_ha') >= 0 else (None, None)
    prefixo = pontos.name()[:prof[2]]
    candidatas = []
    for lyr in QgsProject.instance().mapLayers().values():
        if not isinstance(lyr, QgsVectorLayer) or lyr.fields().indexOf('NG_t_ha') < 0:
            continue
        p = _profundidade(lyr.name())
        if p and p[0] >= 20 and lyr.name()[:p[2]] == prefixo:
            candidatas.append(lyr)
    if candidatas:
        # várias camadas de 20-40 cm da área: a de nome mais parecido com a escolhida
        from difflib import SequenceMatcher
        candidatas.sort(key=lambda c: SequenceMatcher(None, c.name(), pontos.name()).ratio())
        return candidatas[-1], None
    return None, (f"(*) A NG é calculada na camada de 20–40 cm. A camada '{pontos.name()}' é de "
                  f"{prof[0]:02d}–{prof[1]} cm e não há no projeto uma camada de 20–40 cm desta área "
                  f"com o campo NG_t_ha. Calcule a NG na Aba 3 com os pontos de 20–40 cm.")


def resumo_ng(pontos):
    """Texto do (*) a partir do campo NG_t_ha da camada de pontos de SUBSOLO."""
    if pontos is None:
        return ("(*) Calcule a NG na Aba 3 com os pontos de 20–40 cm e escolha essa camada em "
                "'Relatório em PDF' para mostrar aqui os valores de gesso.")
    escolhida = pontos
    pontos, aviso = _camada_ng_subsolo(pontos)
    if aviso:
        return aviso
    if pontos is None:
        return (f"(*) A camada de pontos '{escolhida.name()}' não tem o campo NG_t_ha. Calcule a NG "
                f"na Aba 3 com os pontos de 20–40 cm.")
    idx = pontos.fields().indexOf('NG_t_ha')
    if idx < 0:
        return (f"(*) A camada de pontos '{pontos.name()}' não tem o campo NG_t_ha. Calcule a NG "
                f"na Aba 3 e escolha a camada gerada em 'Relatório em PDF'.")
    valores = []
    for f in pontos.getFeatures():
        try:
            valores.append(float(f[idx]))
        except (TypeError, ValueError):
            pass
    if not valores:
        return f"(*) O campo NG_t_ha da camada '{pontos.name()}' está vazio."
    com_gesso = [v for v in valores if v > 0]
    txt = (f"(*) NG calculada pelo plugin na camada '{pontos.name()}': gesso indicado em "
           f"{len(com_gesso)} de {len(valores)} pontos")
    if com_gesso:
        media = sum(com_gesso) / len(com_gesso)
        txt += (f", com NG de {min(com_gesso):.2f} a {max(com_gesso):.2f} t/ha "
                f"(média de {media:.2f} t/ha nesses pontos)").replace('.', ',')
    return txt + "."


# ------------------------------------------------------------------ fontes (P2O5, K2O)
COM_FONTES = ('P2O5', 'K2O')
UNID_PROD = {'Milho': 't/ha de grãos', 'Soja': 't/ha de grãos', 'Milho (silagem)': 't/ha de massa fresca',
             'Cana-de-Açúcar': 't/ha de colmos', 'Cana-de-Açúcar (soca)': 't/ha de colmos',
             'Café': 'kg/ha de café beneficiado', 'Café (formação)': 'anos de idade'}


def _camada_com_fontes(pontos):
    """Camada de pontos do NPK (propriedade 'mapeadorcorretivos2/fontes'): a escolhida ou, se
    ela não tiver, uma da mesma área no projeto."""
    from qgis.core import QgsProject, QgsVectorLayer
    if pontos is not None and pontos.customProperty('mapeadorcorretivos2/fontes'):
        return pontos
    if pontos is None:
        return None
    prof = _profundidade(pontos.name())
    prefixo = pontos.name()[:prof[2]] if prof else pontos.name().split(' - ')[0]
    for lyr in QgsProject.instance().mapLayers().values():
        if (isinstance(lyr, QgsVectorLayer) and lyr.customProperty('mapeadorcorretivos2/fontes')
                and lyr.name().startswith(prefixo)):
            return lyr
    return None


def _stats(camada, nome):
    if not nome or camada.fields().indexOf(nome) < 0:
        return None
    v = _valores(camada, nome)
    if not v:
        return None
    return min(v), sum(v) / len(v), max(v), len(v)


def resumo_fontes(pontos, nutriente, classificada=None):
    """
    Página 2 dos PDFs de P2O5 e K2O: da dose do Boletim 100 ao produto, com as
    contas feitas sobre a MÉDIA dos pontos (faixa mín.–máx. ao lado), o que veio
    junto nas fontes, o desconto do N e o formulado comercial mais próximo.
    """
    import json
    from .fontes_fertilizantes import (FONTES, FONTE_LEGAL, garantia_texto,
                                       formulado_mais_proximo)
    camada = _camada_com_fontes(pontos)
    if camada is None:
        return [("Para ver as doses em produto comercial, calcule a Necessidade de N, P e K na Aba 3 "
                 "com as fontes escolhidas e selecione a camada de pontos gerada em 'Relatório em PDF'.")]
    info = json.loads(camada.customProperty('mapeadorcorretivos2/fontes'))
    fontes, campos = info.get('fontes', {}), info.get('campos', {})
    area = sum(_valores(classificada, 'AREA_HA')) if (classificada is not None and
                                                     classificada.fields().indexOf('AREA_HA') >= 0) else None
    sP = _stats(camada, info.get('campo_P2O5'))
    sK = _stats(camada, info.get('campo_K2O'))
    campo_n = info.get('campo_N')
    sN = _stats(camada, campo_n if isinstance(campo_n, str) else (campo_n or [None])[0])
    sNfp = _stats(camada, campos.get('N_fonteP'))

    def faixa(s):
        return f"{_br(s[0], 0)} – {_br(s[1], 0)} – {_br(s[2], 0)}"

    def total(s):
        return f"{_br(s[1] * area / 1000.0, 1)} t" if (s and area) else "—"

    td = "border:1px solid #808080; padding:3px 5px; vertical-align:top;"
    th = td + " background-color:#e8e8e8; text-align:left;"
    linhas = []
    if fontes.get('P') and sP:
        f = FONTES[fontes['P']]; s = _stats(camada, campos.get('prod_P'))
        conta = f"{_br(sP[1], 1)} kg/ha de P2O5 ÷ {_br(f['P2O5'] / 100, 2)} = {_br(sP[1] / (f['P2O5'] / 100), 0)} kg/ha"
        linhas.append((f['nome'], garantia_texto(fontes['P']), conta, faixa(s) if s else '—', total(s)))
    if fontes.get('K') and sK:
        f = FONTES[fontes['K']]; s = _stats(camada, campos.get('prod_K'))
        conta = f"{_br(sK[1], 1)} kg/ha de K2O ÷ {_br(f['K2O'] / 100, 2)} = {_br(sK[1] / (f['K2O'] / 100), 0)} kg/ha"
        linhas.append((f['nome'], garantia_texto(fontes['K']), conta, faixa(s) if s else '—', total(s)))
    if fontes.get('N') and sN:
        f = FONTES[fontes['N']]
        s = _stats(camada, campos.get('prod_N') or campos.get('prod_N_min'))
        n_fp = sNfp[1] if sNfp else 0.0
        resto = max(0.0, sN[1] - n_fp)
        conta = (f"N {_br(sN[1], 1)} − {_br(n_fp, 1)} (fonte de P) = {_br(resto, 1)} kg/ha; "
                 f"÷ {_br(f['N'] / 100, 2)} = {_br(resto / (f['N'] / 100), 0)} kg/ha")
        nome_n = f['nome'] + (" (mínimo da faixa de N)" if campos.get('prod_N_min') else "")
        linhas.append((nome_n, garantia_texto(fontes['N']), conta, faixa(s) if s else '—', total(s)))

    textos = []
    cab = (f"<b>Da dose do Boletim 100 ao produto</b> — camada '{escape_(camada.name())}', "
           f"{escape_(info.get('cultura', ''))}, produtividade de {_br(info.get('produtividade', 0), 1)} "
           f"{UNID_PROD.get(info.get('cultura', ''), '')}. "
           "Contas sobre a média dos pontos; ao lado, o produto em cada ponto (mínimo – média – máximo).")
    tabela = ("<table style='border-collapse:collapse; width:100%; font-size:9pt'>"
              f"<tr><th style='{th}'>Fonte</th><th style='{th}'>Garantia</th><th style='{th}'>Cálculo (média)</th>"
              f"<th style='{th}'>Produto (kg/ha)<br>mín – média – máx</th><th style='{th}'>Total na área</th></tr>"
              + "".join(f"<tr>{''.join(f'<td style={chr(39)}{td}{chr(39)}>{escape_(c)}</td>' for c in l)}</tr>"
                        for l in linhas)
              + "</table>")
    textos.append(cab + tabela)

    # o que veio junto
    junto = []
    if sNfp and fontes.get('P'):
        junto.append(f"N que veio no {FONTES[fontes['P']]['nome'].split(' ')[0]}: média de {_br(sNfp[1], 1)} kg/ha, "
                     f"descontado da fonte de N")
    sS = _stats(camada, campos.get('S_fontes'))
    if sS:
        junto.append(f"S que veio nas fontes: média de {_br(sS[1], 1)} kg/ha")
    if fontes.get('P') in ('SFS', 'SFT'):
        sp = _stats(camada, campos.get('prod_P'))
        if sp:
            ca = FONTES[fontes['P']]['Ca']
            junto.append(f"Ca que veio no superfosfato: {_br(sp[1], 0)} × {_br(ca / 100, 2)} = "
                         f"{_br(sp[1] * ca / 100, 1)} kg/ha")
    if fontes.get('N') == 'SAm' or fontes.get('K') == 'SK' or fontes.get('P') == 'SFS':
        pass
    if junto:
        textos.append("<b>O que veio junto:</b> " + "; ".join(junto) + ".")

    # formulado mais próximo
    n_med = sN[1] if sN else 0.0
    p_med = sP[1] if sP else 0.0
    k_med = sK[1] if sK else 0.0
    melhores = formulado_mais_proximo(n_med, p_med, k_med)
    if melhores:
        f, dose, n_ent, k_ent, _erro, uso = melhores[0]
        t = (f"<b>Formulado comercial mais próximo</b> da relação média N : P2O5 : K2O = "
             f"{_br(n_med, 0)} : {_br(p_med, 0)} : {_br(k_med, 0)} kg/ha → <b>{f}</b> ({uso.lower()}): "
             f"{_br(p_med, 0)} ÷ {_br(float(f.split('-')[1]) / 100, 2)} = {_br(dose, 0)} kg/ha, que entregam "
             f"{_br(n_ent, 0)} de N, {_br(p_med, 0)} de P2O5 e {_br(k_ent, 0)} de K2O")
        dif_k = k_ent - k_med
        if abs(dif_k) >= 1:
            t += f" ({'+' if dif_k > 0 else '−'}{_br(abs(dif_k), 0)} kg/ha de K2O em relação à dose)"
        if n_med - n_ent >= 1:
            t += f"; os {_br(n_med - n_ent, 0)} kg/ha de N restantes vão em cobertura"
        t += "."
        if len(melhores) > 1:
            t += " Outras opções: " + "; ".join(
                f"{m[0]} ({_br(m[1], 0)} kg/ha)" for m in melhores[1:]) + "."
        textos.append(t)
    textos.append(f"Teores das fontes: garantias mínimas do {escape_(FONTE_LEGAL)}; KCl com 60% de K2O "
                  "(teor comercial; mínimo legal de 50%). Total na área = média dos pontos × área do mapa. "
                  "Lista de formulados: formulados_comerciais.csv (editável), na pasta do plugin.")
    return textos


def escape_(t):
    from html import escape
    return escape(str(t))
