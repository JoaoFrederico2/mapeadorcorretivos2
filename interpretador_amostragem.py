from qgis.core import QgsVectorLayer
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.PyQt.QtCore import QVariant
from .classificacao_agronomica import (
    classificar_P_boletim100,
    classificar_K_boletim100,
    classificar_Mg_boletim100,
    classificar_S_boletim100,
    classificar_V_boletim100,
)

# NOTA DE UNIDADES (ver auditoria do projeto):
# Ca, Mg, Al, H+Al e CTC são tratados internamente em cmolc/dm³ neste plugin
# (mesma convenção usada em calculadora_agronomica.necessidade_calagem(),
# que já está matematicamente correta para essa unidade). O Boletim 100
# reporta esses mesmos íons oficialmente em mmolc/dm³ (1 cmolc/dm³ = 10
# mmolc/dm³) — se a análise de solo do usuário vier nessa unidade, é
# necessário dividir por 10 antes de usar os valores aqui.
# K é tratado em mg/dm³ (convenção mais comum nos laboratórios
# brasileiros); classificar_K_boletim100() já cuida da conversão para a
# unidade oficial do Boletim 100 (mmolc/dm³) internamente.

def unidade_elemento(elemento):
    unidades = {
        "pH": "pH",
        "MO": "g/dm³",
        "P": "mg/dm³",
        "K": "mg/dm³",       # corrigido: K é reportado em mg/dm³, não cmolc/dm³
        "Ca": "cmolc/dm³",
        "Mg": "cmolc/dm³",
        "Al": "cmolc/dm³",
        "H+Al": "cmolc/dm³",
        "CTC": "cmolc/dm³",
        "V": "%",
        "S": "mg/dm³",
        "B": "mg/dm³",
        "Zn": "mg/dm³",
        "Cu": "mg/dm³",
        "Fe": "mg/dm³",
        "Mn": "mg/dm³"
    }
    return unidades.get(elemento, "desconhecido")

def interpretar_valor(elemento, valor, cultura=None):
    """
    Classifica um valor de nutriente.

    P e K seguem as tabelas oficiais do Boletim 100 (IAC, 2022), ver
    classificacao_agronomica.py:
      - P depende do grupo de cultura (Hortaliças/Anuais/Perenes/
        Florestais). Se 'cultura' não for informada, ou não estiver
        mapeada em GRUPO_CULTURA_B100, cai num limiar genérico de
        fallback (menos preciso, mantido só para não travar a
        interpretação).
      - K usa a tabela geral do Boletim 100 (mesma faixa para
        praticamente todas as culturas do boletim).

    Mg, S e V seguem as tabelas verificadas do Boletim 100/IAC 2022.
    Ca isolado não recebe classe: quando a amostra contém Ca, Mg, K e
    H+Al, interpretar_amostra() calcula e classifica V%.
    """
    if elemento == "P":
        if cultura is not None:
            try:
                return classificar_P_boletim100(valor, cultura).lower()
            except ValueError:
                pass
        # Fallback genérico (cultura não informada/não mapeada ao Boletim 100)
        return "baixo" if valor < 7 else "adequado" if valor <= 15 else "alto"

    if elemento == "K":
        return classificar_K_boletim100(valor, unidade='mg/dm3').lower()

    if elemento == "Mg":
        return classificar_Mg_boletim100(valor, unidade='cmolc/dm3').lower()

    if elemento == "S":
        return classificar_S_boletim100(valor, unidade='mg/dm3').lower()

    if elemento in ("V", "V%"):
        return classificar_V_boletim100(valor, unidade='%').lower()

    if elemento == "Ca":
        return "interpretar por V%"

    interpretacoes = {
        "pH": lambda x: "baixo" if x < 5.5 else "adequado" if x <= 6.5 else "alto",
        "MO": lambda x: "baixo" if x < 20 else "adequado" if x <= 40 else "alto",
        "CTC": lambda x: "baixo" if x < 4 else "adequado" if x <= 10 else "alto",
        "B": lambda x: "baixo" if x < 0.2 else "adequado",
    }
    func = interpretacoes.get(elemento)
    if func:
        return func(valor)

    if elemento == "Al":
        # Al isolado não tem faixa própria no Boletim 100 — ele usa a
        # saturação por alumínio (m% = 100 x Al / CTC efetiva), calculada
        # em interpretar_amostra() a partir da amostra completa (precisa
        # de Ca, Mg, K e Al juntos). Aqui, com o valor isolado, só
        # sinalizamos presença/ausência.
        return "presente" if valor > 0 else "ausente"

    return "sem interpretação"

def interpretar_amostra(amostra: dict, cultura: str = None) -> dict:
    """
    Interpreta uma amostra de solo (dict elemento -> valor).

    'cultura' é usada na classificação de P (grupo de cultura do
    Boletim 100). Se Ca, Mg, K e Al estiverem todos presentes na
    amostra, calcula também a saturação por alumínio (m%), seguindo
    a fórmula do Boletim 100: m = 100 x Al / CTC efetiva, onde
    CTC efetiva (t) = Ca + Mg + K + Al (todos em cmolc/dm³; K é
    convertido de mg/dm³ para cmolc/dm³ internamente).
    """
    resultados = {}
    valores = {}
    for elem, valor in amostra.items():
        try:
            val = float(valor)
        except (ValueError, TypeError):
            continue
        valores[elem] = val
        resultados[elem] = {
            "valor": val,
            "unidade": unidade_elemento(elem),
            "classificacao": interpretar_valor(elem, val, cultura=cultura)
        }

    if all(e in valores for e in ("Ca", "Mg", "K", "H+Al")):
        k_cmolc = valores["K"] / 391.0
        soma_bases = valores["Ca"] + valores["Mg"] + k_cmolc
        ctc_potencial = soma_bases + valores["H+Al"]
        if ctc_potencial > 0:
            v_percent = 100 * soma_bases / ctc_potencial
            resultados["V%"] = {
                "valor": round(v_percent, 1),
                "unidade": "%",
                "classificacao": classificar_V_boletim100(v_percent).lower(),
                "origem": "calculado de Ca, Mg, K e H+Al",
            }

    if all(e in valores for e in ("Ca", "Mg", "K", "Al")):
        k_cmolc = valores["K"] / 391.0  # mg/dm³ -> cmolc/dm³ (K monovalente, massa molar 39,1 g/mol)
        ctc_efetiva = valores["Ca"] + valores["Mg"] + k_cmolc + valores["Al"]
        if ctc_efetiva > 0:
            m_percent = 100 * valores["Al"] / ctc_efetiva
            resultados["m%"] = {
                "valor": round(m_percent, 1),
                "unidade": "%",
                # Boletim 100/IAC 2022, cap. 2.2: barreira química geral
                # quando a saturação por alumínio supera 40%.
                "classificacao": "crítico (avaliar correção de subsuperfície)" if m_percent > 40 else "aceitável"
            }

    return resultados

def interpretar_atributos(layer: QgsVectorLayer) -> list:
    """Retorna lista de campos numéricos válidos para interpolação."""
    campos_validos = []
    for field in layer.fields():
        if field.type() in (QVariant.Int, QVariant.Double):
            campos_validos.append(field.name())
    if not campos_validos:
        QMessageBox.warning(None, "Aviso", "Nenhum campo numérico encontrado para interpolação.")
    return campos_validos
