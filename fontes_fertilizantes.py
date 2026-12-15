# -*- coding: utf-8 -*-
"""
Da dose do Boletim 100 (kg/ha de N, P2O5 e K2O) ao produto comercial.

Garantias mínimas: MAPA, IN SDA nº 39/2018, Anexo I — "Especificações dos
Fertilizantes Minerais Simples" (DOU de 10/08/2018; mesmos valores na
atualização de 21/11/2024). Exceção pedida pelo usuário: cloreto de potássio
com 60% de K2O (teor comercial usual, usado nas aulas); a garantia mínima
da lei é 50%.

Ordem do cálculo em cada ponto:
  1. fonte de P: produto = P2O5 / teor; grava o N que veio junto (MAP, DAP);
  2. fonte de K: produto = K2O / teor;
  3. fonte de N: N restante = N do B100 - N da fonte de P (nunca < 0);
     produto = N restante / teor.
S e Ca que vêm nas fontes são somados (S) ou descritos no PDF (Ca).
"""
import csv
import os

# Desativado temporariamente (11/11/2026): a Aba 3 não converte as doses em produto
# e o PDF não mostra a página "Da dose ao produto". Para reativar, mude para True.
FONTES_PRODUTO_ATIVAS = False

FONTE_LEGAL = ("MAPA, IN SDA nº 39/2018, Anexo I (garantias mínimas dos fertilizantes minerais simples)")

# código (vai no nome do campo, até 3 letras) -> dados
FONTES = {
    'Ure': {'nome': 'Ureia', 'nutriente': 'N', 'N': 45.0},
    'SAm': {'nome': 'Sulfato de amônio', 'nutriente': 'N', 'N': 20.0, 'S': 22.0},
    'NAm': {'nome': 'Nitrato de amônio', 'nutriente': 'N', 'N': 32.0},
    'MAP': {'nome': 'MAP (fosfato monoamônico)', 'nutriente': 'P', 'N': 9.0, 'P2O5': 48.0},
    'DAP': {'nome': 'DAP (fosfato diamônico)', 'nutriente': 'P', 'N': 17.0, 'P2O5': 45.0},
    'SFS': {'nome': 'Superfosfato simples', 'nutriente': 'P', 'P2O5': 18.0, 'Ca': 16.0, 'S': 10.0},
    'SFT': {'nome': 'Superfosfato triplo', 'nutriente': 'P', 'P2O5': 41.0, 'Ca': 10.0},
    'KCl': {'nome': 'Cloreto de potássio (KCl)', 'nutriente': 'K', 'K2O': 60.0,
            'obs': 'teor comercial; a garantia mínima do MAPA é 50%'},
    'SK':  {'nome': 'Sulfato de potássio', 'nutriente': 'K', 'K2O': 48.0, 'S': 15.0},
}
ORDEM = {'N': ['Ure', 'SAm', 'NAm'], 'P': ['MAP', 'DAP', 'SFS', 'SFT'], 'K': ['KCl', 'SK']}
OXIDO = {'N': 'N', 'P': 'P2O5', 'K': 'K2O'}

# Teor de S do gesso agrícola (sulfato de cálcio), MAPA: 13% de S, 16% de Ca.
S_GESSO_PCT = 13.0


def garantia_texto(cod):
    f = FONTES[cod]
    partes = [f"{f[k]:g}% de {k}" for k in ('N', 'P2O5', 'K2O', 'Ca', 'S') if k in f]
    txt = ", ".join(partes)
    if f.get('obs'):
        txt += f" ({f['obs']})"
    return txt


def campo(cod, sufixo):
    """Nome do campo de produto (cabe nos 10 caracteres do Shapefile)."""
    return f"{cod}_{sufixo}"[:10]


def calcular_produtos(n, p2o5, k2o, cod_n, cod_p, cod_k):
    """
    Produtos (kg/ha) para UM ponto. n, p2o5, k2o: doses do B100 (None = sem dose).
    Retorna dict: prod_P, prod_K, prod_N, N_fonteP, N_restante, S_fontes, Ca_fontes.
    """
    r = {'prod_P': None, 'prod_K': None, 'prod_N': None, 'N_fonteP': 0.0,
         'N_restante': None, 'S_fontes': 0.0, 'Ca_fontes': 0.0}
    if cod_p and p2o5 is not None:
        fp = FONTES[cod_p]
        r['prod_P'] = p2o5 / (fp['P2O5'] / 100.0)
        r['N_fonteP'] = r['prod_P'] * fp.get('N', 0.0) / 100.0
        r['S_fontes'] += r['prod_P'] * fp.get('S', 0.0) / 100.0
        r['Ca_fontes'] += r['prod_P'] * fp.get('Ca', 0.0) / 100.0
    if cod_k and k2o is not None:
        fk = FONTES[cod_k]
        r['prod_K'] = k2o / (fk['K2O'] / 100.0)
        r['S_fontes'] += r['prod_K'] * fk.get('S', 0.0) / 100.0
    if cod_n and n is not None:
        fn = FONTES[cod_n]
        r['N_restante'] = max(0.0, n - r['N_fonteP'])
        r['prod_N'] = r['N_restante'] / (fn['N'] / 100.0)
        r['S_fontes'] += r['prod_N'] * fn.get('S', 0.0) / 100.0
    return r


# ---------------------------------------------------------------- formulados
ARQUIVO_FORMULADOS = os.path.join(os.path.dirname(__file__), 'formulados_comerciais.csv')


def ler_formulados(caminho=ARQUIVO_FORMULADOS):
    """[(formula, n, p, k, uso)] do CSV editável (colunas: formula;uso;fonte)."""
    saida = []
    try:
        with open(caminho, encoding='utf-8-sig', newline='') as fh:
            for linha in csv.DictReader(fh, delimiter=';'):
                f = (linha.get('formula') or '').strip()
                try:
                    n, p, k = (float(x) for x in f.split('-'))
                except ValueError:
                    continue
                saida.append((f, n, p, k, (linha.get('uso') or '').strip()))
    except OSError:
        pass
    return saida


def formulado_mais_proximo(n, p2o5, k2o, formulados=None, quantos=3):
    """
    Formulados com a relação N:P2O5:K2O mais parecida com a das doses.
    Para cada fórmula com P2O5, a dose é a que atende o P2O5; compara-se o
    K2O entregue com o pedido e o N que passa do pedido (o N que faltar é
    completado em cobertura pela fonte de N); erro relativo à dose total.
    Retorna [(formula, dose_kg_ha, N_entregue, K2O_entregue, erro, uso)].
    """
    formulados = formulados if formulados is not None else ler_formulados()
    n, p2o5, k2o = n or 0.0, p2o5 or 0.0, k2o or 0.0
    if p2o5 <= 0:
        return []
    total = n + p2o5 + k2o
    res = []
    for f, fn, fp, fk, uso in formulados:
        if fp <= 0:
            continue
        dose = p2o5 / (fp / 100.0)
        n_ent = dose * fn / 100.0
        k_ent = dose * fk / 100.0
        # N acima do pedido é erro; N abaixo vai para a cobertura (fonte de N).
        erro = (max(0.0, n_ent - n) + abs(k_ent - k2o)) / total
        res.append((f, dose, n_ent, k_ent, erro, uso))
    res.sort(key=lambda x: (round(x[4], 4), x[1]))  # empate: a mais concentrada
    return res[:quantos]
