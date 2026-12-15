# -*- coding: utf-8 -*-
"""
Classes e simbologia fixas do Boletim 100 (IAC, 2022) para os mapas da
Aba 2 (camada _RecorteClassificado) e para a classificação de pontos.

Cada tabela traz, na ordem agronômica:
  - classes: nome de cada classe ('' quando o rótulo é só a faixa, como no Ca);
  - textos:  a faixa como aparece no boletim (rótulo da legenda);
  - cortes:  (valor, inclui) entre classes vizinhas. inclui=True -> um valor
             IGUAL ao corte fica na classe de baixo ("5,0-8,0" e "> 8,0":
             8,0 é Médio); inclui=False -> fica na de cima ("< 7" e "7-15":
             7 é Baixo). Quando o boletim pula de 15 para 16 (dados inteiros
             do laudo), o corte é o meio do intervalo (15,5), para um raster
             interpolado (valores contínuos) não cair num "buraco";
  - cores:   uma cor por classe.

Páginas (numeração impressa do Boletim 100, 2022):
  pH: p. 62 | P: p. 101 | K: p. 109 | Mg e S: p. 117 | micronutrientes: p. 123
  MO: pp. 6-7 | Ca: classes definidas pelo usuário (o boletim interpreta o Ca
  pela V%; barreira química no subsolo: p. 65).
"""

EPS = 1e-6

# Cores da simbologia feita à mão no QGIS (P): vermelho, laranja, verde-claro, verde.
VERMELHO, LARANJA, AMARELO, VERDE_CLARO, VERDE = '#e44b33', '#fdb569', '#fee9a6', '#6bbd59', '#1a9641'

_TRES = (VERMELHO, LARANJA, VERDE)            # Baixo, Médio, Alto
_NOMES_3 = ('Baixo', 'Médio', 'Alto')


def _tres_classes(baixo, alto, casas=2):
    """'< baixo' | 'baixo - alto' | '> alto' (Mg, S e micronutrientes)."""
    return {
        'classes': _NOMES_3,
        'textos': (f"< {baixo:.{casas}f}", f"{baixo:.{casas}f} - {alto:.{casas}f}", f"> {alto:.{casas}f}"),
        'cortes': ((baixo, False), (alto, True)),
        'cores': _TRES,
    }


# Micronutrientes (mg/dm³) — B água quente; Cu, Fe, Mn, Zn DTPA-TEA. p. 123
MICRO = {
    'Anuais': {'B': (0.20, 0.60), 'Cu': (0.3, 0.8), 'Fe': (5.0, 12.0), 'Mn': (1.5, 5.0), 'Zn': (0.6, 1.2)},
    'Perenes': {'B': (0.60, 1.00), 'Cu': (2.0, 5.0), 'Fe': (5.0, 12.0), 'Mn': (5.0, 10.0), 'Zn': (5.0, 10.0)},
}
# Mn da cana: matriz própria do capítulo da cana (já usada antes no plugin).
MN_CANA = (1.2, 5.0)

UNIDADE_PADRAO = {
    'pH': '', 'P': 'mg/dm³', 'K': 'mmolc/dm³', 'Ca': 'mmolc/dm³', 'Mg': 'mmolc/dm³',
    'S': 'mg/dm³', 'B': 'mg/dm³', 'Cu': 'mg/dm³', 'Fe': 'mg/dm³', 'Mn': 'mg/dm³',
    'Zn': 'mg/dm³', 'MO': 'g/dm³', 'm%': '%', 'Ca/Mg': '',
}
# No rótulo do Ca fica "mmolc/dm3", igual à legenda feita à mão.
UNIDADE_ROTULO = dict(UNIDADE_PADRAO, Ca='mmolc/dm3')

NUTRIENTES = tuple(UNIDADE_PADRAO)


def grupo_da_cultura(cultura):
    if cultura == 'Café':
        return 'Perenes'
    if cultura == 'Cana-de-Açúcar':
        return 'Cana'
    return 'Anuais'


def tabela(nutriente, cultura):
    """Tabela de classes do atributo para a cultura (dict), ou None."""
    grupo = grupo_da_cultura(cultura)
    if nutriente == 'pH':  # classes de ACIDEZ (pH em CaCl2) — p. 62
        return {
            'classes': ('Acidez Muito Alta', 'Acidez Alta', 'Acidez Média', 'Acidez Baixa', 'Acidez Muito Baixa'),
            'textos': ('< 4.40', '4.40 - 5.00', '5.10 - 5.50', '5.60 - 6.00', '> 6.00'),
            'cortes': ((4.4, False), (5.05, True), (5.55, True), (6.0, True)),
            'cores': (VERMELHO, LARANJA, AMARELO, VERDE_CLARO, VERDE),
        }
    if nutriente == 'P':  # P resina — p. 101 (Tabela 1, cinco classes)
        if grupo == 'Cana':  # tabela própria da cana: < 7, 7-15, 16-40, > 40
            return {
                'classes': ('Muito Baixo', 'Baixo', 'Médio', 'Alto'),
                'textos': ('< 7.00', '7.00 - 15.00', '16.00 - 40.00', '> 40.00'),
                'cortes': ((7.0, False), (15.5, True), (40.0, True)),
                'cores': (VERMELHO, LARANJA, VERDE_CLARO, VERDE),
            }
        lim_alto = 60.0 if grupo == 'Perenes' else 80.0
        lim_mb = 5.0 if grupo == 'Perenes' else 7.0
        return {
            'classes': ('Muito Baixo', 'Baixo', 'Médio', 'Alto', 'Muito Alto'),
            'textos': (f'< {lim_mb:.2f}', f'{lim_mb:.2f} - 15.00', '16.00 - 40.00',
                       f'41.00 - {lim_alto:.2f}', f'> {lim_alto:.2f}'),
            'cortes': ((lim_mb, False), (15.5, True), (40.5, True), (lim_alto, True)),
            'cores': (VERMELHO, LARANJA, VERDE_CLARO, VERDE, VERDE),
        }
    if nutriente == 'K':  # K trocável — p. 109 (tabela geral, todas as culturas)
        return {
            'classes': ('Baixo', 'Médio', 'Alto', 'Muito Alto'),
            'textos': ('< 1.6', '1.6 - 3.0', '3.0 - 6.0', '> 6.0'),
            'cortes': ((1.6, False), (3.0, True), (6.0, True)),
            # cores da simbologia feita à mão (Krigagem_K_mmolc2)
            'cores': ('#d7191c', '#fdae61', '#a6d96a', '#1a9641'),
        }
    if nutriente == 'Ca':  # classes do usuário (mmolc/dm³), "Valor <=" do QGIS
        return {
            'classes': ('Muito Baixo', 'Baixo', 'Médio', 'Alto'),
            'textos': ('<= 0.5', '0.5 - 7.0', '7.0 - 15.0', '> 15.0'),
            'cortes': ((0.5, True), (7.0, True), (15.0, True)),
            'cores': ('#ff0a00', '#ee851b', '#ff9000', '#1a9641'),
        }
    if nutriente == 'Ca/Mg':  # relação Ca:Mg — p. 118: de 0,5 a 30 não afeta a produção
        return {
            'classes': ('Mg em Excesso', 'Adequada', 'Ca em Excesso'),
            'textos': ('< 0.5', '0.5 - 30.0', '> 30.0'),
            'cortes': ((0.5, False), (30.0, True)),
            'cores': (LARANJA, VERDE, VERMELHO),
        }
    if nutriente == 'Mg':  # p. 117
        return _tres_classes(5.0, 8.0)
    if nutriente == 'S':  # p. 117
        return _tres_classes(5.0, 10.0)
    if nutriente in ('B', 'Cu', 'Fe', 'Mn', 'Zn'):  # p. 123
        if nutriente == 'Mn' and grupo == 'Cana':
            return _tres_classes(*MN_CANA)
        grupo_micro = 'Perenes' if grupo == 'Perenes' else 'Anuais'
        return _tres_classes(*MICRO[grupo_micro][nutriente])
    if nutriente == 'm%':  # saturação por Al: > 40% = barreira química (p. 65)
        limites = (5, 10, 20, 30, 40)
        textos = ([f'<= {limites[0]:.1f}']
                  + [f'{limites[i - 1]:.1f} - {limites[i]:.1f}' for i in range(1, len(limites))]
                  + [f'> {limites[-1]:.1f}'])
        return {
            'classes': ('',) * len(textos),
            'textos': tuple(textos),
            'cortes': tuple((float(v), True) for v in limites),
            # gradiente invertido (verde -> vermelho): m% alto é ruim
            'cores': ('#9fd668', '#cce98f', '#fee09b', '#f07b49', '#d7191c', '#d7191c'),
        }
    if nutriente == 'MO':  # indicação de textura — pp. 6-7
        return {
            'classes': ('Solo Arenoso', 'Textura Média', 'Solo Argiloso', 'Acúmulo de MO'),
            'textos': ('<= 15.00', '16.00 - 30.00', '31.00 - 60.00', '> 60.00'),
            'cortes': ((15.5, True), (30.5, True), (60.0, True)),
            'cores': ('#f6e8c3', '#dfc27d', '#a6611a', '#543005'),
        }
    return None


def rotulos(nutriente, tab):
    """Rótulos da legenda: 'Muito Baixo (< 7.00 mg/dm³)' ou '<= 4.00 mmolc/dm3' (Ca)."""
    un = UNIDADE_ROTULO.get(nutriente, '')
    saida = []
    for nome, faixa in zip(tab['classes'], tab['textos']):
        faixa_un = f"{faixa} {un}".strip()
        saida.append(f"{nome} ({faixa_un})" if nome else faixa_un)
    return saida


def faixas(nutriente, tab):
    """
    [(inferior, superior, rótulo)] para _reclassificar_por_tabela com
    limite_superior_incluso=True (inferior < valor <= superior).
    """
    textos = rotulos(nutriente, tab)
    bordas = [-1e9]
    for valor, inclui in tab['cortes']:
        bordas.append(valor if inclui else valor - EPS)
    bordas.append(1e9)
    return [(bordas[i], bordas[i + 1], textos[i]) for i in range(len(textos))]


def classe_do_valor(tab, valor):
    """Índice da classe (0, 1, 2...) de um valor já na unidade do boletim."""
    for i, (corte, inclui) in enumerate(tab['cortes']):
        if valor < corte or (inclui and valor == corte):
            return i
    return len(tab['cortes'])


# ---------------------------------------------------------------- unidades
_MASSA_EQ = {'K': 39.1, 'Ca': 20.04, 'Mg': 12.15}  # mg por mmolc


# Faixa plausível da MEDIANA em mmolc/dm³ (para detectar unidade trocada).
FAIXA_MEDIANA_MMOLC = {'K': (0.2, 20.0), 'Ca': (2.0, 200.0), 'Mg': (0.5, 60.0)}


def unidade_pelo_nome(nome):
    """'Krigagem_K_mmolc' -> 'mmolc/dm³'; 'IDW_ca_cmolc' -> 'cmolc/dm³'; sem pista -> None."""
    n = (nome or '').lower().replace(' ', '').replace('³', '3')
    if 'mmolc' in n:
        return 'mmolc/dm³'
    if 'cmolc' in n:
        return 'cmolc/dm³'
    if 'mgdm3' in n or 'mg/dm3' in n or 'mg_dm3' in n:
        return 'mg/dm³'
    return None


def _norm(unidade):
    return (unidade or '').strip().lower().replace('³', '3').replace(' ', '')


def fator_unidade(nutriente, unidade):
    """
    Fator que leva o valor da unidade escolhida para a unidade do boletim.
    Levanta ValueError se a unidade não servir para o atributo.
    """
    u = _norm(unidade)
    if nutriente in ('pH', 'm%', 'Ca/Mg'):
        return 1.0
    if nutriente in _MASSA_EQ:
        if u.startswith('mmolc'):
            return 1.0
        if u.startswith('cmolc'):
            return 10.0
        if u == 'mg/dm3':
            return 1.0 / _MASSA_EQ[nutriente]
        raise ValueError(f"{nutriente} deve estar em mmolc/dm³, cmolc/dm³ ou mg/dm³.")
    if nutriente == 'MO':
        if u in ('%', 'dag/kg'):
            return 10.0           # 1 % (dag/kg) = 10 g/dm³ (aprox., densidade ~1)
        if u in ('g/dm3', 'g/kg'):
            return 1.0
        raise ValueError("MO deve estar em g/dm³ (unidade do Boletim 100).")
    if u != 'mg/dm3':
        raise ValueError(f"{nutriente} deve estar em mg/dm³ (o Boletim 100 interpreta em mg/dm³).")
    return 1.0
