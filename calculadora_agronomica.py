import os
from qgis.PyQt.QtWidgets import QFileDialog, QMessageBox
from qgis.PyQt.QtPrintSupport import QPrinter
from qgis.PyQt.QtGui import QTextDocument
from qgis.core import (
    QgsProject, QgsMapLayer, QgsRasterLayer, QgsWkbTypes,
)
from .classificacao_agronomica import (
    CLASSIFICACOES, classificar_P_boletim100, classificar_K_boletim100,
    classificar_pH_boletim100, classificar_micronutriente_boletim100,
    classificar_K_cerrado, classificar_Mg_boletim100,
    classificar_S_boletim100, classificar_V_boletim100,
)
import processing

def aplicar_formula_raster(expressao, camada_entrada, output_path):
    processing.run("native:rastercalculator", {
        'EXPRESSION': expressao,
        'LAYERS': [camada_entrada],
        'CELLSIZE': camada_entrada.rasterUnitsPerPixelX(),
        'EXTENT': camada_entrada.extent(),
        'CRS': camada_entrada.crs(),
        'OUTPUT': output_path
    })

def necessidade_calagem(V_atual, V_desejado, CTC, PRNT=0.8):
    """
    Calcula a necessidade de calagem pelo método da saturação por bases
    (Boletim 100, IAC 2022 — fórmula de Quaggio, 1983):
    NC (t/ha) = CTC x (V2 - V1) / (10 x PRNT%)

    Aqui CTC é esperado em cmolc/dm³ e PRNT como fração (0,8 = 80%);
    com essas unidades, a fórmula acima se reduz exatamente a:
    NC = CTC x (V_desejado - V_atual) / (100 x PRNT)

    PRNT (Poder Relativo de Neutralização Total) varia por produto —
    calcário calcítico/dolomítico/calcinado têm PRNT tipicamente entre
    60% e 100%. Antes era fixo em 0,8 (80%); agora é parâmetro, mas
    mantém 0,8 como padrão para não quebrar chamadas existentes.
    """
    necessidade = ((V_desejado - V_atual) * CTC) / (100 * PRNT)
    return round(necessidade, 2)

def necessidade_gessagem_legado_nao_verificado(argila_teor, Ca_subsolo, S_subsolo):
    """
    NÃO USAR — ver auditoria do projeto. Esta implementação não
    corresponde a nenhuma das referências oficiais fornecidas (Boletim
    Cerrado, Boletim 100). Mantida apenas para não quebrar código
    antigo que ainda a chame. Use necessita_gessagem() e
    necessidade_gessagem() abaixo.
    """
    if argila_teor >= 60:
        if Ca_subsolo < 0.5:
            return 2.0  # t/ha
        elif S_subsolo < 5:
            return 1.5  # t/ha
    elif argila_teor >= 35:
        if Ca_subsolo < 0.3:
            return 1.5
        elif S_subsolo < 3:
            return 1.0
    return 0.0


# ============================================================================
# Gessagem — Boletim Cerrado (Embrapa Cerrados, Sousa & Lobato / Sousa et
# al., 1995). Dados conferidos diretamente contra o PDF oficial
# ("BoletimCerrado.pdf"), Tabela 4 e fórmulas da seção de gesso agrícola.
# ============================================================================

def necessita_gessagem(Ca_subsolo, sat_al_subsolo_pct=None):
    """
    Critério oficial (Boletim Cerrado) para decidir SE há necessidade de
    gesso, a partir de amostra de SUBSOLO (20-40cm e 40-60cm; ou 30-50cm
    se não for possível amostrar separadamente):

    Há necessidade de gesso se a saturação por alumínio do subsolo for
    maior que 20% OU o teor de cálcio do subsolo for menor que
    0,5 cmolc/dm³.

    'sat_al_subsolo_pct' é opcional; se não informado, o critério
    considera apenas o teor de Ca (ainda válido, mas incompleto).
    """
    if Ca_subsolo < 0.5:
        return True
    if sat_al_subsolo_pct is not None and sat_al_subsolo_pct > 20:
        return True
    return False


# Tabela 4 (Boletim Cerrado, Sousa et al. 1995) — kg/ha de gesso agrícola
# (15% de S), por classe textural do solo.
TABELA_GESSO_TEXTURA_CERRADO = {
    'arenosa':        {'anual': 700,  'perene': 1050},
    'media':          {'anual': 1200, 'perene': 1800},
    'argilosa':       {'anual': 2200, 'perene': 3300},
    'muito_argilosa': {'anual': 3200, 'perene': 4800},
}


def converter_argila_para_pct(valor, unidade):
    """Normaliza o teor de argila para porcentagem (% m/m).

    A relação usada é 10 g/kg = 1%. A unidade é obrigatória para não
    inferir silenciosamente valores ambíguos (por exemplo, 80 pode ser
    80% ou 80 g/kg).
    """
    try:
        argila = float(valor)
    except (TypeError, ValueError):
        raise ValueError("O teor de argila deve ser numérico.")

    if unidade == 'g/kg':
        argila /= 10.0
    elif unidade != '%':
        raise ValueError("A unidade da argila deve ser '%' ou 'g/kg'.")

    if not 0 <= argila <= 100:
        raise ValueError(
            f"Teor de argila fora do intervalo físico após conversão: {argila:g}%."
        )
    return argila


V2_SUBSOLO_VITTI_2008 = 50.0  # V% esperada no subsolo (Vitti et al., 2008)


def calcular_ng_gesso(metodo, argila_pct=None, v1_pct=None, v2_pct=None,
                      ctc_cmolc_dm3=None, tipo_cultura='Anual'):
    """Calcula a necessidade de gesso (NG) e retorna t/ha.

    ``argila_6`` — Boletim 100 (Cantarella et al., 2022)
        NG (kg/ha) = Argila (g/kg) x 6.
        No Boletim 100 a fórmula aparece para cana-de-açúcar (amostra de
        25-50 cm) e forrageiras (amostra de 20-40 cm).

    ``sousa_lobato_2004`` — Sousa e Lobato (2004)
        Culturas anuais:  NG (kg/ha) = 50 x Argila (%)  (= 5,0 x Argila g/kg)
        Culturas perenes: NG (kg/ha) = 75 x Argila (%)  (= 7,5 x Argila g/kg)
        'tipo_cultura' ('Anual' ou 'Perene') escolhe o fator.

    ``vitti_2008`` — Vitti et al. (2008)
        NG (t/ha) = ((V2 - V1) x T) / 500, com T em mmolc/dm³, ou
        NG (t/ha) = ((V2 - V1) x T) / 50,  com T em cmolc/dm³ (usado aqui),
        com V2 = 50% FIXO (saturação por bases esperada no subsolo) e V1 e T
        da camada de 20-40 cm (ou 25-50 cm). O argumento 'v2_pct' é ignorado
        neste método e mantido só por compatibilidade.

    Teor de argila deve chegar normalizado em porcentagem. Valores de V
    devem estar entre 0 e 100 e a CTC em cmolc/dm³. Resultados negativos
    de NG são limitados a zero.
    """
    if metodo in ('argila_6', 'sousa_lobato_2004'):
        if argila_pct is None:
            raise ValueError("O método selecionado exige o teor de argila.")
        argila_pct = float(argila_pct)
        if not 0 <= argila_pct <= 100:
            raise ValueError("O teor de argila deve estar entre 0 e 100%.")

        if metodo == 'argila_6':
            argila_g_kg = argila_pct * 10.0
            ng_t_ha = (argila_g_kg * 6.0) / 1000.0
        else:
            perene = str(tipo_cultura or '').strip().lower().startswith('peren')
            fator_kg_ha = 75.0 if perene else 50.0
            ng_t_ha = (fator_kg_ha * argila_pct) / 1000.0

    elif metodo == 'vitti_2008':
        faltando = [
            nome for nome, valor in (('V1', v1_pct), ('CTC', ctc_cmolc_dm3))
            if valor is None
        ]
        if faltando:
            raise ValueError(
                "O método Vitti et al. (2008) exige: " + ", ".join(faltando)
            )
        v1_pct = float(v1_pct)
        ctc_cmolc_dm3 = float(ctc_cmolc_dm3)
        if not 0 <= v1_pct <= 100:
            raise ValueError("V1 deve estar entre 0 e 100%.")
        if ctc_cmolc_dm3 < 0:
            raise ValueError("A CTC não pode ser negativa.")
        ng_t_ha = ((V2_SUBSOLO_VITTI_2008 - v1_pct) * ctc_cmolc_dm3) / 50.0

    else:
        raise ValueError(
            "metodo deve ser 'argila_6', 'sousa_lobato_2004' ou 'vitti_2008'."
        )

    return round(max(ng_t_ha, 0.0), 3)


def classificar_textura_por_argila(argila_pct):
    """
    Classifica a textura do solo a partir do teor de argila (%),
    usando as mesmas faixas do Boletim Cerrado/CFSEMG:
    Arenosa <15% | Média 15-35% | Argilosa 35-60% | Muito argilosa >60%.
    """
    if argila_pct < 15:
        return 'arenosa'
    elif argila_pct < 35:
        return 'media'
    elif argila_pct < 60:
        return 'argilosa'
    else:
        return 'muito_argilosa'


def necessidade_gessagem(tipo_cultura='anual', metodo='formula', argila_pct=None, textura=None,
                          Ca_subsolo=None, Mg_subsolo=None, K_subsolo=None, Al_subsolo=None):
    """
    Calcula a DOSE de gesso agrícola (t/ha).

    Esta função só calcula a dose — chame necessita_gessagem() antes,
    com os dados do subsolo, para decidir SE o gesso é necessário.

    tipo_cultura : 'anual' ou 'perene'
        Usado apenas pelos métodos 'formula' e 'tabela' (o método
        'ctce' não diferencia anual/perene).

    metodo : 'formula', 'tabela' ou 'ctce'
        'formula' (Boletim Cerrado, requer 'argila_pct'):
            D.G.(kg/ha) = 50 x argila(%)  [anuais]
            D.G.(kg/ha) = 75 x argila(%)  [perenes]
        'tabela' (Boletim Cerrado, Tabela 4): requer 'textura'
        ('arenosa'/'media'/'argilosa'/'muito_argilosa') OU
        'argila_pct' (textura inferida automaticamente).
        'ctce' — Elevação da saturação por Ca na CTC efetiva do
        subsolo (Caires & Guimarães, 2018 — Agronomy Journal),
        amostra de 20-40cm. Correlação empírica com a dose ótima
        muito superior aos métodos por textura (r=0,86 contra
        r≈0,42-0,43, segundo os autores). Requer 'Ca_subsolo',
        'Mg_subsolo', 'K_subsolo' e 'Al_subsolo' (cmolc/dm³):
            CTCe = Ca + Mg + K + Al
            NG (t/ha) = (0,6 x CTCe - Ca) x 6,4

    Retorna a dose em t/ha de gesso agrícola com 15% de enxofre
    (métodos 'formula'/'tabela') ou de gesso genérico (método 'ctce').
    """
    if metodo == 'ctce':
        faltando = [n for n, v in [('Ca_subsolo', Ca_subsolo), ('Mg_subsolo', Mg_subsolo),
                                    ('K_subsolo', K_subsolo), ('Al_subsolo', Al_subsolo)] if v is None]
        if faltando:
            raise ValueError(f"Para o método 'ctce', informe: {', '.join(faltando)} (cmolc/dm³).")
        ctce = Ca_subsolo + Mg_subsolo + K_subsolo + Al_subsolo
        ng_t_ha = (0.6 * ctce - Ca_subsolo) * 6.4
        return round(max(ng_t_ha, 0.0), 2)

    tipo_cultura = tipo_cultura.lower()
    if tipo_cultura not in ('anual', 'perene'):
        raise ValueError("tipo_cultura deve ser 'anual' ou 'perene'")

    if metodo == 'formula':
        if argila_pct is None:
            raise ValueError("Informe 'argila_pct' para o método 'formula'.")
        fator = 50 if tipo_cultura == 'anual' else 75
        dose_kg_ha = fator * argila_pct

    elif metodo == 'tabela':
        if textura is None:
            if argila_pct is None:
                raise ValueError(
                    "Para o método 'tabela', informe 'textura' ou 'argila_pct' "
                    "(a textura será inferida automaticamente)."
                )
            textura = classificar_textura_por_argila(argila_pct)
        if textura not in TABELA_GESSO_TEXTURA_CERRADO:
            raise ValueError(f"textura deve ser uma de {list(TABELA_GESSO_TEXTURA_CERRADO)}")
        dose_kg_ha = TABELA_GESSO_TEXTURA_CERRADO[textura][tipo_cultura]

    else:
        raise ValueError("metodo deve ser 'formula', 'tabela' ou 'ctce'")

    return round(dose_kg_ha / 1000, 2)

# V% (saturação por bases) desejado por cultura — Boletim 100 (2022),
# conforme reproduzido no material "Calagem e Gessagem" (Prof. Vinicius
# A. Filla, FCAV/Unesp). Forrageiras tem faixa 50-80%; usamos o meio
# (65) como valor de referência — ajustável pelo usuário depois.
V_DESEJADO_POR_CULTURA = {
    'Milho': 70, 'Sorgo': 70, 'Trigo': 70, 'Arroz': 60,
    'Soja': 70, 'Feijão': 70, 'Citros': 70, 'Café': 70,
    'Algodão': 80, 'Cana-de-Açúcar': 70, 'Forrageiras': 65,
}


# Densidade aparente TÍPICA do solo por classe textural (g/cm³) —
# valores fornecidos diretamente pelo usuário do plugin (não extraídos
# do Boletim 100 nem do Boletim Cerrado), usados como ponto médio de
# cada faixa informada:
#   Solo argiloso:                   1,20 a 1,40 g/cm³ -> ponto médio 1,30
#   Solos de textura mista (médios): 1,40 a 1,50 g/cm³ -> ponto médio 1,45
#   Solos arenosos:                  1,50 a 1,70 g/cm³ -> ponto médio 1,60
#
# ATENÇÃO: são valores TÍPICOS/aproximados por classe, não uma medição
# real da densidade do solo da amostra. Servem para permitir a
# conversão mg/dm³ -> mg/kg exigida pela Tabela 5 do Boletim Cerrado
# quando a densidade real não foi medida — introduzem uma margem de
# erro (a densidade real pode variar dentro da faixa, ou fora dela em
# casos atípicos). Para precisão total, meça a densidade real da
# amostra em laboratório.
DENSIDADE_TIPICA_POR_TEXTURA = {
    'Solo argiloso': 1.30,
    'Solos de textura mista (médios)': 1.45,
    'Solos arenosos': 1.60,
}


def converter_mgdm3_para_mgkg(valor_mgdm3, textura):
    """
    Converte um valor de mg/dm³ para mg/kg, usando a densidade
    aparente TÍPICA da classe textural informada (ver
    DENSIDADE_TIPICA_POR_TEXTURA) — uma aproximação, não a densidade
    real medida da amostra.

    Fórmula: mg/kg = mg/dm³ / densidade (g/cm³, equivalente a kg/dm³)

    'textura' deve ser uma chave de DENSIDADE_TIPICA_POR_TEXTURA —
    levanta ValueError caso contrário.
    """
    densidade = DENSIDADE_TIPICA_POR_TEXTURA.get(textura)
    if densidade is None:
        raise ValueError(
            f"Textura '{textura}' desconhecida. Opções: {sorted(DENSIDADE_TIPICA_POR_TEXTURA)}"
        )
    return valor_mgdm3 / densidade


def converter_K_para_mmolc(K_valor, unidade_K='mg/dm3'):
    """
    Converte um valor de K trocável para mmolc/dm³ — a unidade oficial
    usada nas tabelas do Boletim 100 (2022) — a partir da unidade de
    origem informada pelo usuário.

    unidade_K:
      - 'mg/dm3'   (mais comum nos laboratórios brasileiros):
                    mmolc/dm³ = mg/dm³ / 39,1
                    (K é monovalente, massa molar 39,1 g/mol, então
                    1 mmolc = 1 mmol = 39,1 mg)
      - 'cmolc/dm3' (convenção histórica "meq/100cm³", ainda usada por
                    alguns laboratórios/regiões):
                    mmolc/dm³ = cmolc/dm³ x 10
                    (1 cmolc = 10 mmolc, por definição das unidades)
    """
    if unidade_K == 'mg/dm3':
        return K_valor / 39.1
    elif unidade_K == 'cmolc/dm3':
        return K_valor * 10.0
    else:
        raise ValueError("unidade_K deve ser 'mg/dm3' ou 'cmolc/dm3'")


def converter_para_mmolc(valor, unidade='cmolc/dm3'):
    """
    Converte um valor de Ca, Mg ou H+Al para mmolc/dm³ — a unidade
    oficial usada nas tabelas do Boletim 100 (2022) — a partir da
    unidade de origem informada.

    unidade:
      - 'cmolc/dm3' (mais comum na prática, apesar de o Boletim 100
                     usar mmolc/dm³ nas tabelas oficiais):
                     mmolc/dm³ = cmolc/dm³ x 10
      - 'mmolc/dm3' (já na unidade oficial — retorna sem alteração)

    Diferentes laboratórios/regiões reportam em unidades diferentes,
    independentemente do que o Boletim 100 usa oficialmente — por
    isso é importante informar a unidade de origem real dos seus
    dados, não presumir que bate com o boletim.
    """
    if unidade == 'cmolc/dm3':
        return valor * 10.0
    elif unidade == 'mmolc/dm3':
        return valor
    else:
        raise ValueError("unidade deve ser 'cmolc/dm3' ou 'mmolc/dm3'")


def ctc_potencial(Ca, Mg, K, HAl):
    """Calcula a CTC potencial, também denominada T.

    Todos os argumentos devem estar na mesma unidade, preferencialmente
    cmolc/dm³:

        T = Ca + Mg + K + (H+Al)
    """
    try:
        valores = [float(valor) for valor in (Ca, Mg, K, HAl)]
    except (TypeError, ValueError):
        raise ValueError("Ca, Mg, K e H+Al devem ser valores numéricos.")
    if any(valor < 0 for valor in valores):
        raise ValueError("Ca, Mg, K e H+Al não podem ser negativos.")
    return sum(valores)


def saturacao_por_bases(Ca, Mg, K, HAl):
    """
    Calcula a saturação por bases V%:
    V% = 100 * (Ca + Mg + K) / (Ca + Mg + K + H+Al)
    """
    soma_bases = Ca + Mg + K
    V = 100 * soma_bases / (soma_bases + HAl)
    return round(V, 2)

def calculo_fertilizante(N_desejado, P_desejado, K_desejado, eficiencia_P=0.7, eficiencia_K=0.8):
    """
    Cálculo básico para recomendação de fertilizantes NPK.
    """
    P2O5 = round(P_desejado / eficiencia_P, 2)
    K2O = round(K_desejado / eficiencia_K, 2)
    return {"N": N_desejado, "P2O5": P2O5, "K2O": K2O}

def calculo_herbicida(area_ha, dose_l_ha):
    """
    Calcula a quantidade total de herbicida a aplicar.
    """
    return round(area_ha * dose_l_ha, 2)

def taxa_variavel_por_zona(zonas, doses):
    """
    Recebe listas de zonas de manejo e suas respectivas doses para aplicação variável.
    Retorna um dicionário com as zonas e doses associadas.
    """
    return dict(zip(zonas, doses))

def aplicacao_por_maquina(area_ha, dose_l_ha, capacidade_maquina_l):
    """
    Calcula o número de reabastecimentos necessários para uma aplicação.
    """
    total_aplicado = area_ha * dose_l_ha
    abastecimentos = total_aplicado / capacidade_maquina_l
    return round(abastecimentos, 2)

def classificar_nutriente(
    boletim, cultura, nutriente, valor_mgdm3, CTC=None,
    unidade_K='mg/dm3', unidade_valor=None,
):
    """
    Classifica um valor de nutriente conforme as faixas do boletim e cultura.

    Para P, K, pH e os micronutrientes B/Cu/Fe/Mn/Zn, quando 'boletim'
    for 'Boletim 100', usa as tabelas conferidas contra o PDF oficial
    (classificar_P_boletim100 / classificar_K_boletim100 /
    classificar_pH_boletim100 / classificar_micronutriente_boletim100
    em classificacao_agronomica.py); ignora 'cultura' no caso do pH (a
    tabela do B-100 é geral, não por cultura). P, K e Mn (este último
    só para Cana-de-Açúcar) TÊM tabela própria por cultura — ver
    GRUPO_CULTURA_B100, TABELA_P_CANA_B100, TABELA_K_CANA_B100 e
    TABELA_MN_CANA_B100 em classificacao_agronomica.py. O plugin só
    cobre Soja, Café, Milho e Cana-de-Açúcar (ver RECLASSIFICAÇÃO.pdf
    do projeto).

    'unidade_K' só importa quando nutriente=='K' e boletim=='Boletim
    100' — aceita 'mg/dm3' (padrão) ou 'mmolc/dm3', repassado direto
    pra classificar_K_boletim100(). Se o campo de origem estiver em
    cmolc/dm³, converta pra mmolc/dm³ (x10) ANTES de chamar esta
    função — ela não faz essa conversão sozinha.

    Para K quando 'boletim' for 'Boletim Cerrado', usa
    classificar_K_cerrado() (Tabela 5, Sousa & Lobato 1996), que
    precisa também da CTC do solo (cmolc/dm³) — passe em 'CTC'. Essa
    tabela exige o valor de K em mg/kg especificamente (não mg/dm³
    nem mmolc/dm³) — 'unidade_K' é ignorado nesse caso, o valor já
    deve vir em mg/kg. Se 'CTC' vier None, cai no dicionário legado
    (como antes) em vez de travar com erro.

    Mg, S e V% usam as tabelas gerais verificadas do Boletim 100 e
    exigem unidade explícita. Ca não é classificado isoladamente: o
    Boletim 100 orienta interpretar sua disponibilidade por V%.

    Para os demais nutrientes (e para as demais combinações), usa o
    dicionário CLASSIFICACOES legado — ver aviso no topo de
    classificacao_agronomica.py: esses valores NÃO foram confirmados
    contra os PDFs oficiais fornecidos ao projeto.
    """
    if boletim == 'Boletim 100' and nutriente == 'P':
        try:
            return classificar_P_boletim100(valor_mgdm3, cultura)
        except ValueError:
            return "Fora da faixa"

    if boletim == 'Boletim 100' and nutriente == 'K':
        return classificar_K_boletim100(valor_mgdm3, unidade=unidade_K, cultura=cultura)

    if boletim == 'Boletim Cerrado' and nutriente == 'K' and CTC is not None:
        return classificar_K_cerrado(valor_mgdm3, CTC)

    if boletim == 'Boletim 100' and nutriente == 'pH':
        return classificar_pH_boletim100(valor_mgdm3)

    if boletim == 'Boletim 100' and nutriente in ('B', 'Cu', 'Fe', 'Mn', 'Zn'):
        try:
            return classificar_micronutriente_boletim100(nutriente, valor_mgdm3, cultura)
        except ValueError:
            return "Fora da faixa"

    unidade = unidade_valor or unidade_K
    if nutriente == 'Ca':
        raise ValueError(
            "Ca não deve ser classificado por teor isolado. Calcule e classifique V% "
            "a partir de Ca, Mg, K e H+Al (Boletim 100/IAC 2022, cap. 2.6)."
        )
    if nutriente in ('Mg', 'S', 'V%') and boletim != 'Boletim 100':
        raise ValueError(
            f"{nutriente} não possui regra verificada implementada para '{boletim}'."
        )
    if boletim == 'Boletim 100' and nutriente == 'Mg':
        return classificar_Mg_boletim100(valor_mgdm3, unidade)
    if boletim == 'Boletim 100' and nutriente == 'S':
        return classificar_S_boletim100(valor_mgdm3, unidade)
    if boletim == 'Boletim 100' and nutriente == 'V%':
        return classificar_V_boletim100(valor_mgdm3, unidade)

    faixas = CLASSIFICACOES.get(boletim, {}).get(cultura, {}).get(nutriente, [])
    for min_val, max_val, classe in faixas:
        if min_val <= valor_mgdm3 < max_val:
            return classe
    return "Fora da faixa"


def descobrir_faixas_por_amostragem(classificar_fn, valor_min, valor_max, n_amostras=500, tolerancia=1e-6):
    """
    Descobre os pontos de transição de uma função de classificação
    "em degraus" (que recebe um valor numérico e devolve um rótulo de
    texto), amostrando 'classificar_fn' ao longo de [valor_min,
    valor_max] e refinando cada transição por busca binária.

    Não pressupõe nenhum limiar fixo (ex.: 1,6/3,0/6,0 do K no
    Boletim 100) — descobre-os na prática chamando a própria função de
    classificação já usada em todo o resto do plugin. Isso permite
    montar uma legenda numérica (renderer "Graduado") sem duplicar
    limiares em outro lugar do código, o que já causou pelo menos um
    bug de dessincronização no projeto (ver aviso em
    conversor_unidades.py).

    Assume que 'classificar_fn' é (aproximadamente) monotônica em
    relação ao rótulo dentro do intervalo — válido para as tabelas de
    teor de nutriente do Boletim 100/Cerrado usadas aqui. Rótulos que
    reaparecem depois de mudarem geram faixas separadas (não são
    fundidos com a primeira ocorrência).

    Retorna uma lista de tuplas (limite_inferior, limite_superior,
    rotulo) cobrindo todo o intervalo [valor_min, valor_max], ordenada
    do menor para o maior valor.
    """
    if valor_max <= valor_min:
        return [(valor_min, valor_max, classificar_fn(valor_min))]

    passo = (valor_max - valor_min) / n_amostras
    pontos = [valor_min + i * passo for i in range(n_amostras + 1)]
    rotulos = [classificar_fn(v) for v in pontos]

    faixas = []
    inicio = valor_min
    rotulo_atual = rotulos[0]
    for i in range(1, len(pontos)):
        if rotulos[i] != rotulo_atual:
            lo, hi = pontos[i - 1], pontos[i]
            rotulo_lo = rotulo_atual
            while hi - lo > tolerancia:
                meio = (lo + hi) / 2
                if classificar_fn(meio) == rotulo_lo:
                    lo = meio
                else:
                    hi = meio
            faixas.append((inicio, hi, rotulo_atual))
            inicio = hi
            rotulo_atual = rotulos[i]
    faixas.append((inicio, valor_max, rotulo_atual))

    # Funde faixas adjacentes que acabaram com o mesmo rótulo (pode
    # acontecer se a classificação não for estritamente monotônica).
    fundidas = []
    for lo, hi, rotulo in faixas:
        if fundidas and fundidas[-1][2] == rotulo:
            lo_ant, _, _ = fundidas[-1]
            fundidas[-1] = (lo_ant, hi, rotulo)
        else:
            fundidas.append((lo, hi, rotulo))
    return fundidas


def descobrir_faixas_completas(classificar_fn, valor_min_dados, valor_max_dados, chao=0.0, max_expansoes=40):
    """
    Como descobrir_faixas_por_amostragem(), mas descobre TODAS as
    classes que 'classificar_fn' é capaz de produzir — não só as que
    aparecem no intervalo real dos dados [valor_min_dados,
    valor_max_dados]. Existe para a legenda: se nenhum polígono da
    safra atual for "Baixo", a classe "Baixo" ainda deve aparecer,
    porque ela existe no boletim independente da amostra.

    Estende a busca:
    - pra baixo, até 'chao' (0.0 por padrão — teor de nutriente não é
      negativo); se 'classificar_fn(chao)' for inválido, cai de volta
      para valor_min_dados.
    - pra cima, dobrando o teto a partir de valor_max_dados enquanto o
      rótulo continuar mudando (sinal de que ainda há classe nova
      adiante). Para assim que o rótulo se repete duas vezes seguidas
      (a última classe, sem limite superior, foi alcançada) ou quando
      um teto testado é inválido para 'classificar_fn' (ex.: V% > 100)
      — nesse caso, busca binária pelo maior valor ainda válido, para
      explorar até o teto real do domínio em vez de parar cedo demais.

    Retorna uma lista de tuplas (limite_inferior, limite_superior,
    rótulo) no mesmo formato de descobrir_faixas_por_amostragem().
    """
    limite_inferior = min(chao, valor_min_dados)
    try:
        classificar_fn(limite_inferior)
    except ValueError:
        limite_inferior = valor_min_dados

    limite_superior = max(valor_max_dados, valor_max_dados + 1.0, limite_inferior + 1.0)
    rotulo_anterior = classificar_fn(limite_superior)
    for _ in range(max_expansoes):
        novo_teto = limite_superior * 2
        try:
            rotulo_novo = classificar_fn(novo_teto)
        except ValueError:
            # novo_teto é inválido pra essa função (ex.: V% > 100) — busca
            # binária pelo maior valor ainda válido entre limite_superior
            # (válido) e novo_teto (inválido), em vez de parar em
            # limite_superior e arriscar não ter explorado até o teto
            # real do domínio.
            lo, hi = limite_superior, novo_teto
            for _ in range(30):
                meio = (lo + hi) / 2
                try:
                    classificar_fn(meio)
                    lo = meio
                except ValueError:
                    hi = meio
            limite_superior = lo
            break
        limite_superior = novo_teto
        if rotulo_novo == rotulo_anterior:
            break
        rotulo_anterior = rotulo_novo

    return descobrir_faixas_por_amostragem(classificar_fn, limite_inferior, limite_superior)


# === Conversão entre mg/dm³ e kg/ha ===
def converter_valor(valor, unidade_origem, camada):
    """
    Converte valor de nutriente entre mg/dm³ e kg/ha conforme camada do solo.
    """
    if camada == "0–20 cm":
        fator = 2.0
    elif camada == "20–40 cm":
        fator = 2.0
    else:
        raise ValueError("Camada inválida")

    if unidade_origem == "mg/dm³":
        return valor * fator
    elif unidade_origem == "kg/ha":
        return valor / fator
    else:
        raise ValueError("Unidade inválida")

if __name__ == "__main__":
    # Exemplo de uso
    print("Necessidade de calagem:", necessidade_calagem(V_atual=35, V_desejado=60, CTC=10))
    print("Precisa de gesso? (Ca subsolo=0.2):", necessita_gessagem(Ca_subsolo=0.2))
    print("Necessidade de gessagem (fórmula, 45% argila, anual):",
          necessidade_gessagem(tipo_cultura='anual', metodo='formula', argila_pct=45))
    print("Necessidade de gessagem (tabela, textura argilosa, perene):",
          necessidade_gessagem(tipo_cultura='perene', metodo='tabela', textura='argilosa'))
    print("Saturação por bases:", saturacao_por_bases(Ca=3, Mg=1, K=0.5, HAl=5))
    print("Cálculo de fertilizantes:", calculo_fertilizante(N_desejado=80, P_desejado=60, K_desejado=50))
    print("Uso de herbicida:", calculo_herbicida(area_ha=10, dose_l_ha=2))
    print("Taxa variável por zona:", taxa_variavel_por_zona(['Zona 1', 'Zona 2'], [120, 90]))
    print("Aplicação por máquina:", aplicacao_por_maquina(area_ha=20, dose_l_ha=2, capacidade_maquina_l=200))
