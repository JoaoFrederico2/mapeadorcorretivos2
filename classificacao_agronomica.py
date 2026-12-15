"""
ATENÇÃO — Auditoria de compatibilidade (ver conversa do projeto):

O dicionário CLASSIFICACOES_LEGADO_NAO_VERIFICADO abaixo foi conferido
contra o PDF real do Boletim 100 (IAC, edição 2022) e os valores/número
de classes/unidades NÃO correspondem ao documento oficial (checado
explicitamente contra o capítulo de Milho, Tabela 1, página 202).
Origem real desses números não identificada.

A partir desta seção, adicionamos CLASSIFICACAO_B100 (mais abaixo),
com dados extraídos e conferidos diretamente do Boletim 100 (2022):
Tabela 2 (P, simplificada, por grupo de cultura) e Tabela 1 de Potássio
(seção Potássio, geral, válida para praticamente todas as culturas do
boletim). Use classificar_P_boletim100() e classificar_K_boletim100()
para novas telas. O dicionário antigo é mantido apenas para não quebrar
código existente que ainda o referencie.
"""

import math

CLASSIFICACOES_LEGADO_NAO_VERIFICADO = {
    'Boletim 100': {
        'Milho': {
            'P':  [(0, 4, 'Muito Baixo'), (4, 8, 'Baixo'), (8, 12, 'Médio'), (12, 18, 'Alto'), (18, float('inf'), 'Muito Alto')],
            'K':  [(0, 40, 'Muito Baixo'), (40, 80, 'Baixo'), (80, 120, 'Médio'), (120, 160, 'Alto'), (160, float('inf'), 'Muito Alto')],
            'Ca': [(0, 12, 'Muito Baixo'), (12, 24, 'Baixo'), (24, 36, 'Médio'), (36, 60, 'Alto'), (60, float('inf'), 'Muito Alto')],
            'Mg': [(0, 4, 'Muito Baixo'), (4, 8, 'Baixo'), (8, 12, 'Médio'), (12, 18, 'Alto'), (18, float('inf'), 'Muito Alto')],
            'pH': [(0, 4.8, 'Muito Ácido'), (4.8, 5.5, 'Ácido'), (5.5, 6.5, 'Ideal'), (6.5, float('inf'), 'Básico')],
            'V%': [(0, 30, 'Muito Baixo'), (30, 50, 'Baixo'), (50, 70, 'Médio'), (70, 80, 'Alto'), (80, float('inf'), 'Muito Alto')],
            'N':  [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'S':  [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 12.0, 'Médio'), (12.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'B':  [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.6, 'Médio'), (0.6, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Cl': [(0, 1.0, 'Muito Baixo'), (1.0, 2.0, 'Baixo'), (2.0, 5.0, 'Médio'), (5.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Cu': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.8, 'Médio'), (0.8, 1.5, 'Alto'), (1.5, float('inf'), 'Muito Alto')],
            'Fe': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 15.0, 'Médio'), (15.0, 25.0, 'Alto'), (25.0, float('inf'), 'Muito Alto')],
            'Mn': [(0, 1.0, 'Muito Baixo'), (1.0, 3.0, 'Baixo'), (3.0, 6.0, 'Médio'), (6.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Mo': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'Ni': [(0, 0.1, 'Muito Baixo'), (0.1, 0.2, 'Baixo'), (0.2, 0.5, 'Médio'), (0.5, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Zn': [(0, 0.5, 'Muito Baixo'), (0.5, 1.0, 'Baixo'), (1.0, 1.5, 'Médio'), (1.5, 3.0, 'Alto'), (3.0, float('inf'), 'Muito Alto')]
        },
        'Soja': {
            'P':  [(0, 6, 'Muito Baixo'), (6, 10, 'Baixo'), (10, 14, 'Médio'), (14, 20, 'Alto'), (20, float('inf'), 'Muito Alto')],
            'K':  [(0, 45, 'Muito Baixo'), (45, 90, 'Baixo'), (90, 130, 'Médio'), (130, 170, 'Alto'), (170, float('inf'), 'Muito Alto')],
            'Ca': [(0, 14, 'Muito Baixo'), (14, 26, 'Baixo'), (26, 38, 'Médio'), (38, 65, 'Alto'), (65, float('inf'), 'Muito Alto')],
            'Mg': [(0, 5, 'Muito Baixo'), (5, 9, 'Baixo'), (9, 13, 'Médio'), (13, 20, 'Alto'), (20, float('inf'), 'Muito Alto')],
            'pH': [(0, 4.8, 'Muito Ácido'), (4.8, 5.6, 'Ácido'), (5.6, 6.2, 'Ideal'), (6.2, float('inf'), 'Básico')],
            'V%': [(0, 35, 'Muito Baixo'), (35, 55, 'Baixo'), (55, 70, 'Médio'), (70, 80, 'Alto'), (80, float('inf'), 'Muito Alto')],
            'N':  [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'S':  [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 12.0, 'Médio'), (12.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'B':  [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.6, 'Médio'), (0.6, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Cl': [(0, 1.0, 'Muito Baixo'), (1.0, 2.0, 'Baixo'), (2.0, 5.0, 'Médio'), (5.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Cu': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.8, 'Médio'), (0.8, 1.5, 'Alto'), (1.5, float('inf'), 'Muito Alto')],
            'Fe': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 15.0, 'Médio'), (15.0, 25.0, 'Alto'), (25.0, float('inf'), 'Muito Alto')],
            'Mn': [(0, 1.0, 'Muito Baixo'), (1.0, 3.0, 'Baixo'), (3.0, 6.0, 'Médio'), (6.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Mo': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'Ni': [(0, 0.1, 'Muito Baixo'), (0.1, 0.2, 'Baixo'), (0.2, 0.5, 'Médio'), (0.5, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Zn': [(0, 0.5, 'Muito Baixo'), (0.5, 1.0, 'Baixo'), (1.0, 1.5, 'Médio'), (1.5, 3.0, 'Alto'), (3.0, float('inf'), 'Muito Alto')]
        },
        'Cana-de-Açúcar': {
            'P':  [(0, 5, 'Muito Baixo'), (5, 9, 'Baixo'), (9, 13, 'Médio'), (13, 19, 'Alto'), (19, float('inf'), 'Muito Alto')],
            'K':  [(0, 50, 'Muito Baixo'), (50, 100, 'Baixo'), (100, 140, 'Médio'), (140, 180, 'Alto'), (180, float('inf'), 'Muito Alto')],
            'Ca': [(0, 15, 'Muito Baixo'), (15, 28, 'Baixo'), (28, 40, 'Médio'), (40, 65, 'Alto'), (65, float('inf'), 'Muito Alto')],
            'Mg': [(0, 4.5, 'Muito Baixo'), (4.5, 9, 'Baixo'), (9, 13.5, 'Médio'), (13.5, 20, 'Alto'), (20, float('inf'), 'Muito Alto')],
            'pH': [(0, 4.7, 'Muito Ácido'), (4.7, 5.4, 'Ácido'), (5.4, 6.2, 'Ideal'), (6.2, float('inf'), 'Básico')],
            'V%': [(0, 30, 'Muito Baixo'), (30, 50, 'Baixo'), (50, 65, 'Médio'), (65, 80, 'Alto'), (80, float('inf'), 'Muito Alto')],
            'N':  [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'S':  [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 12.0, 'Médio'), (12.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'B':  [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.6, 'Médio'), (0.6, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Cl': [(0, 1.0, 'Muito Baixo'), (1.0, 2.0, 'Baixo'), (2.0, 5.0, 'Médio'), (5.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Cu': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.8, 'Médio'), (0.8, 1.5, 'Alto'), (1.5, float('inf'), 'Muito Alto')],
            'Fe': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 15.0, 'Médio'), (15.0, 25.0, 'Alto'), (25.0, float('inf'), 'Muito Alto')],
            'Mn': [(0, 1.0, 'Muito Baixo'), (1.0, 3.0, 'Baixo'), (3.0, 6.0, 'Médio'), (6.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Mo': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'Ni': [(0, 0.1, 'Muito Baixo'), (0.1, 0.2, 'Baixo'), (0.2, 0.5, 'Médio'), (0.5, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Zn': [(0, 0.5, 'Muito Baixo'), (0.5, 1.0, 'Baixo'), (1.0, 1.5, 'Médio'), (1.5, 3.0, 'Alto'), (3.0, float('inf'), 'Muito Alto')]
        }
    },

    'Boletim Cerrado': {
        'Milho': {
            'P': [(0, 3.5, 'Muito Baixo'), (3.5, 7.0, 'Baixo'), (7.0, 14.0, 'Médio'), (14.0, 21.0, 'Alto'), (21.0, float('inf'), 'Muito Alto')],
            'K': [(0, 30, 'Muito Baixo'), (30, 60, 'Baixo'), (60, 90, 'Médio'), (90, 120, 'Alto'), (120, float('inf'), 'Muito Alto')],
            'Ca': [(0, 10, 'Muito Baixo'), (10, 20, 'Baixo'), (20, 30, 'Médio'), (30, 50, 'Alto'), (50, float('inf'), 'Muito Alto')],
            'Mg': [(0, 3, 'Muito Baixo'), (3, 6, 'Baixo'), (6, 9, 'Médio'), (9, 12, 'Alto'), (12, float('inf'), 'Muito Alto')],
            'pH': [(0, 4.5, 'Muito Ácido'), (4.5, 5.2, 'Ácido'), (5.2, 6.0, 'Ideal'), (6.0, float('inf'), 'Básico')],
            'V%': [(0, 30, 'Muito Baixo'), (30, 50, 'Baixo'), (50, 70, 'Médio'), (70, 80, 'Alto'), (80, float('inf'), 'Muito Alto')],
            'N':  [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],  # Raij et al.
            'S':  [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 12.0, 'Médio'), (12.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],      # Embrapa Solos
            'B':  [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.6, 'Médio'), (0.6, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],          # Raij et al.
            'Cl': [(0, 1.0, 'Muito Baixo'), (1.0, 2.0, 'Baixo'), (2.0, 5.0, 'Médio'), (5.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],       # Adaptado
            'Cu': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.8, 'Médio'), (0.8, 1.5, 'Alto'), (1.5, float('inf'), 'Muito Alto')],         # IAC
            'Fe': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 15.0, 'Médio'), (15.0, 25.0, 'Alto'), (25.0, float('inf'), 'Muito Alto')],     # IAC
            'Mn': [(0, 1.0, 'Muito Baixo'), (1.0, 3.0, 'Baixo'), (3.0, 6.0, 'Médio'), (6.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],       # IAC
            'Mo': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')], # Embrapa
            'Ni': [(0, 0.1, 'Muito Baixo'), (0.1, 0.2, 'Baixo'), (0.2, 0.5, 'Médio'), (0.5, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],         # Adaptado
            'Zn': [(0, 0.5, 'Muito Baixo'), (0.5, 1.0, 'Baixo'), (1.0, 1.5, 'Médio'), (1.5, 3.0, 'Alto'), (3.0, float('inf'), 'Muito Alto')]          # IAC
        },
        'Soja': {
            'P': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 14.0, 'Médio'), (14.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'K': [(0, 40, 'Muito Baixo'), (40, 80, 'Baixo'), (80, 120, 'Médio'), (120, 160, 'Alto'), (160, float('inf'), 'Muito Alto')],
            'Ca': [(0, 12, 'Muito Baixo'), (12, 24, 'Baixo'), (24, 36, 'Médio'), (36, 60, 'Alto'), (60, float('inf'), 'Muito Alto')],
            'Mg': [(0, 4, 'Muito Baixo'), (4, 8, 'Baixo'), (8, 12, 'Médio'), (12, 18, 'Alto'), (18, float('inf'), 'Muito Alto')],
            'pH': [(0, 4.8, 'Muito Ácido'), (4.8, 5.6, 'Ácido'), (5.6, 6.2, 'Ideal'), (6.2, float('inf'), 'Básico')],
            'V%': [(0, 35, 'Muito Baixo'), (35, 55, 'Baixo'), (55, 70, 'Médio'), (70, 80, 'Alto'), (80, float('inf'), 'Muito Alto')],
            'N': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'S': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 12.0, 'Médio'), (12.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'B': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.6, 'Médio'), (0.6, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Cl': [(0, 1.0, 'Muito Baixo'), (1.0, 2.0, 'Baixo'), (2.0, 5.0, 'Médio'), (5.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Cu': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.8, 'Médio'), (0.8, 1.5, 'Alto'), (1.5, float('inf'), 'Muito Alto')],
            'Fe': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 15.0, 'Médio'), (15.0, 25.0, 'Alto'), (25.0, float('inf'), 'Muito Alto')],
            'Mn': [(0, 1.0, 'Muito Baixo'), (1.0, 3.0, 'Baixo'), (3.0, 6.0, 'Médio'), (6.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Mo': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'Ni': [(0, 0.1, 'Muito Baixo'), (0.1, 0.2, 'Baixo'), (0.2, 0.5, 'Médio'), (0.5, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Zn': [(0, 0.5, 'Muito Baixo'), (0.5, 1.0, 'Baixo'), (1.0, 1.5, 'Médio'), (1.5, 3.0, 'Alto'), (3.0, float('inf'), 'Muito Alto')]
        },
        'Cana-de-Açúcar': {
            'P': [(0, 3.5, 'Muito Baixo'), (3.5, 7.0, 'Baixo'), (7.0, 12.0, 'Médio'), (12.0, 18.0, 'Alto'), (18.0, float('inf'), 'Muito Alto')],
            'K': [(0, 50, 'Muito Baixo'), (50, 100, 'Baixo'), (100, 140, 'Médio'), (140, 180, 'Alto'), (180, float('inf'), 'Muito Alto')],
            'Ca': [(0, 14, 'Muito Baixo'), (14, 28, 'Baixo'), (28, 40, 'Médio'), (40, 65, 'Alto'), (65, float('inf'), 'Muito Alto')],
            'Mg': [(0, 4.5, 'Muito Baixo'), (4.5, 9, 'Baixo'), (9, 13.5, 'Médio'), (13.5, 20, 'Alto'), (20, float('inf'), 'Muito Alto')],
            'pH': [(0, 4.7, 'Muito Ácido'), (4.7, 5.4, 'Ácido'), (5.4, 6.2, 'Ideal'), (6.2, float('inf'), 'Básico')],
            'V%': [(0, 30, 'Muito Baixo'), (30, 50, 'Baixo'), (50, 65, 'Médio'), (65, 80, 'Alto'), (80, float('inf'), 'Muito Alto')],
            'N': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'S': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 12.0, 'Médio'), (12.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'B': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.6, 'Médio'), (0.6, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Cl': [(0, 1.0, 'Muito Baixo'), (1.0, 2.0, 'Baixo'), (2.0, 5.0, 'Médio'), (5.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Cu': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.8, 'Médio'), (0.8, 1.5, 'Alto'), (1.5, float('inf'), 'Muito Alto')],
            'Fe': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 15.0, 'Médio'), (15.0, 25.0, 'Alto'), (25.0, float('inf'), 'Muito Alto')],
            'Mn': [(0, 1.0, 'Muito Baixo'), (1.0, 3.0, 'Baixo'), (3.0, 6.0, 'Médio'), (6.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Mo': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'Ni': [(0, 0.1, 'Muito Baixo'), (0.1, 0.2, 'Baixo'), (0.2, 0.5, 'Médio'), (0.5, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Zn': [(0, 0.5, 'Muito Baixo'), (0.5, 1.0, 'Baixo'), (1.0, 1.5, 'Médio'), (1.5, 3.0, 'Alto'), (3.0, float('inf'), 'Muito Alto')]
        },
        'Abacaxi': {
            'P': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 14.0, 'Médio'), (14.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'K': [(0, 60, 'Muito Baixo'), (60, 110, 'Baixo'), (110, 160, 'Médio'), (160, 210, 'Alto'), (210, float('inf'), 'Muito Alto')],
            'Ca': [(0, 10, 'Muito Baixo'), (10, 20, 'Baixo'), (20, 35, 'Médio'), (35, 50, 'Alto'), (50, float('inf'), 'Muito Alto')],
            'Mg': [(0, 3, 'Muito Baixo'), (3, 6, 'Baixo'), (6, 10, 'Médio'), (10, 15, 'Alto'), (15, float('inf'), 'Muito Alto')],
            'pH': [(0, 4.6, 'Muito Ácido'), (4.6, 5.2, 'Ácido'), (5.2, 6.0, 'Ideal'), (6.0, float('inf'), 'Básico')],
            'V%': [(0, 25, 'Muito Baixo'), (25, 45, 'Baixo'), (45, 60, 'Médio'), (60, 75, 'Alto'), (75, float('inf'), 'Muito Alto')],
            'N': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'S': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 12.0, 'Médio'), (12.0, 20.0, 'Alto'), (20.0, float('inf'), 'Muito Alto')],
            'B': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.6, 'Médio'), (0.6, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Cl': [(0, 1.0, 'Muito Baixo'), (1.0, 2.0, 'Baixo'), (2.0, 5.0, 'Médio'), (5.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Cu': [(0, 0.2, 'Muito Baixo'), (0.2, 0.4, 'Baixo'), (0.4, 0.8, 'Médio'), (0.8, 1.5, 'Alto'), (1.5, float('inf'), 'Muito Alto')],
            'Fe': [(0, 4.0, 'Muito Baixo'), (4.0, 8.0, 'Baixo'), (8.0, 15.0, 'Médio'), (15.0, 25.0, 'Alto'), (25.0, float('inf'), 'Muito Alto')],
            'Mn': [(0, 1.0, 'Muito Baixo'), (1.0, 3.0, 'Baixo'), (3.0, 6.0, 'Médio'), (6.0, 10.0, 'Alto'), (10.0, float('inf'), 'Muito Alto')],
            'Mo': [(0, 0.05, 'Muito Baixo'), (0.05, 0.10, 'Baixo'), (0.10, 0.20, 'Médio'), (0.20, 0.30, 'Alto'), (0.30, float('inf'), 'Muito Alto')],
            'Ni': [(0, 0.1, 'Muito Baixo'), (0.1, 0.2, 'Baixo'), (0.2, 0.5, 'Médio'), (0.5, 1.0, 'Alto'), (1.0, float('inf'), 'Muito Alto')],
            'Zn': [(0, 0.5, 'Muito Baixo'), (0.5, 1.0, 'Baixo'), (1.0, 1.5, 'Médio'), (1.5, 3.0, 'Alto'), (3.0, float('inf'), 'Muito Alto')]
        }
    }
}

# Alias — mantém código antigo funcionando (ex.: calculadora_agronomica.classificar_nutriente).
# NÃO usar em telas novas: ver aviso no topo do arquivo e usar classificar_P_boletim100()/
# classificar_K_boletim100() abaixo, que são conferidos contra o PDF real do Boletim 100 (2022).
CLASSIFICACOES = CLASSIFICACOES_LEGADO_NAO_VERIFICADO


# ============================================================================
# Boletim 100 (IAC, 2022) — dados conferidos diretamente contra o PDF oficial
# fornecido no projeto ("Boletim_100.pdf").
#
# Fontes:
#   - P: Tabela 2 (capítulo Fósforo), "Classes de interpretação de resultados
#     de análises de solo simplificadas para fósforo de acordo os grupos de
#     culturas". Método: resina trocadora de íons. Unidade: mg/dm³.
#   - K: Tabela 1 (capítulo Potássio), "Orientações para o manejo da
#     adubação com potássio de acordo com as classes de teores do
#     nutriente no solo". Tabela geral, válida para praticamente todas as
#     culturas do boletim (conferida também contra a Tabela 1 específica
#     de Milho, que reproduz os mesmos limites). Unidade oficial: mmolc/dm³.
#
# ATENÇÃO — método de extração: o Boletim 100 usa o método da RESINA
# trocadora de íons para P (não Mehlich-1). Se a análise de solo do
# usuário vier de um laboratório que usa Mehlich-1 (comum em Minas
# Gerais/Cerrado, ex. CFSEMG), os valores de P NÃO são diretamente
# comparáveis aos limites abaixo — métodos diferentes dão números
# diferentes para o mesmo solo. Isso não foi resolvido nesta versão;
# assumimos, por ora, que a análise segue o método do Boletim 100.
# ============================================================================

# Mapeia cada cultura já cadastrada no plugin ao grupo de cultura do B-100
# usado na Tabela 2 de fósforo (Hortaliças / Anuais / Perenes / Florestais).
# Culturas não listadas aqui não podem ser classificadas por
# classificar_P_boletim100() (levanta ValueError) até serem mapeadas.
#
# ATENÇÃO — escopo do plugin (ver RECLASSIFICAÇÃO.pdf do projeto): o
# Boletim 100 só foi conferido, cultura a cultura, para Soja, Café,
# Milho e Cana-de-Açúcar. As CHAVES deste dicionário também definem a
# lista de culturas oferecida na tela de classificação (Boletim 100)
# — ver atualizar_combo_cultura_classificacao() em
# mapeadorcorretivos2_dialog.py, que usa sorted(GRUPO_CULTURA_B100.keys()).
# Não adicionar cultura aqui sem antes conferir os números contra o PDF.
GRUPO_CULTURA_B100 = {
    'Milho': 'Anuais',
    'Soja': 'Anuais',
    'Cana-de-Açúcar': 'Anuais',   # só usado p/ micronutrientes B/Cu/Zn (P e Mn da cana têm tabela própria abaixo)
    'Café': 'Perenes',            # números de 'Perenes' já batem exatamente com a tabela de Café do PDF
}

# Tabela 2 (B-100, 2022) simplificada — limites em mg/dm³ (P-resina).
# baixo: valor < baixo_max | médio: baixo_max <= valor <= medio_max | alto: valor > medio_max
TABELA_P_GRUPOS_B100 = {
    'Hortaliças': {'baixo_max': 25, 'medio_max': 60},
    'Anuais':     {'baixo_max': 16, 'medio_max': 40},
    'Perenes':    {'baixo_max': 16, 'medio_max': 40},
    'Florestais': {'baixo_max': 6,  'medio_max': 12},
}

# P-resina da Cana-de-Açúcar tem tabela PRÓPRIA de 4 classes (com "Muito
# baixo"), diferente da tabela de 3 classes de Café/Milho/Soja — B-100
# (2022), p. 102 e tabelas das pp. 183/186 (ver RECLASSIFICAÇÃO.pdf).
# Ao contrário do K e do Mn da cana (ver TABELA_MN_CANA_B100 e
# classificar_K_boletim100 abaixo), esta tabela vem com rótulos de
# classe explícitos no boletim (não é uma matriz de dose sem nome).
TABELA_P_CANA_B100 = {'muito_baixo_max': 7, 'baixo_max': 15, 'medio_max': 40}


def classificar_P_boletim100(valor_mgdm3, cultura):
    """
    Classifica o teor de P (mg/dm³, método resina) em Baixo/Médio/Alto
    (Muito baixo/Baixo/Médio/Alto para Cana-de-Açúcar), de acordo com o
    grupo de cultura, seguindo a Tabela 2 (simplificada, 2022) do
    Boletim 100.
    """
    if cultura == 'Cana-de-Açúcar':
        faixas = TABELA_P_CANA_B100
        if valor_mgdm3 < faixas['muito_baixo_max']:
            return 'Muito baixo'
        elif valor_mgdm3 <= faixas['baixo_max']:
            return 'Baixo'
        elif valor_mgdm3 <= faixas['medio_max']:
            return 'Médio'
        else:
            return 'Alto'

    grupo = GRUPO_CULTURA_B100.get(cultura)
    if grupo is None:
        raise ValueError(
            f"Cultura '{cultura}' não está mapeada a um grupo do Boletim 100. "
            f"Culturas conhecidas: {sorted(GRUPO_CULTURA_B100)}"
        )
    faixas = TABELA_P_GRUPOS_B100[grupo]
    if valor_mgdm3 < faixas['baixo_max']:
        return 'Baixo'
    elif valor_mgdm3 <= faixas['medio_max']:
        return 'Médio'
    else:
        return 'Alto'


# K trocável da Cana-de-Açúcar: números da MATRIZ DE ADUBAÇÃO (não uma
# tabela de classificação de solo nomeada no boletim) — B-100 (2022),
# pp. 183-186 (ver RECLASSIFICAÇÃO.pdf). O próprio boletim observa que,
# "para um mapa de interpretação, a classificação geral da p. 109
# permite distingui-los" (referindo-se à tabela geral de Café/Milho/
# Soja abaixo) — ou seja, usar esta tabela para classificar/mapear é
# uma escolha de implementação deste plugin, não uma recomendação
# direta do boletim. Os rótulos (Baixo/Médio/Alto/Muito alto) também
# são nossos, por consistência com a tabela geral — o boletim só
# numera "Classe 1..4" aqui, sem nomear.
TABELA_K_CANA_B100 = {'baixo_max': 0.8, 'medio_max': 1.5, 'alto_max': 3.0}


def classificar_K_boletim100(valor, unidade='mg/dm3', cultura=None):
    """
    Classifica o teor de K trocável em Baixo/Médio/Alto/Muito alto,
    seguindo a Tabela 1 (capítulo Potássio) do Boletim 100 (2022):
    Baixo <1,6 | Médio 1,6-3,0 | Alto 3,1-6,0 | Muito alto >6,0 mmolc/dm³.
    Válida para Café, Milho e Soja (e usada como padrão quando
    'cultura' não é informada).

    Para Cana-de-Açúcar, usa em vez disso TABELA_K_CANA_B100 (ver
    aviso acima sobre a origem desses números).

    'unidade' aceita 'mmolc/dm3' (unidade oficial do Boletim 100) ou
    'mg/dm3' (convenção mais comum nos laboratórios brasileiros, ex.
    CFSEMG/Cerrado). A conversão usa a massa molar do K (39,1 g/mol,
    K é monovalente, então 1 mmolc = 1 mmol = 39,1 mg).
    """
    if unidade == 'mg/dm3':
        valor_mmolc = valor / 39.1
    elif unidade == 'mmolc/dm3':
        valor_mmolc = valor
    else:
        raise ValueError("unidade deve ser 'mg/dm3' ou 'mmolc/dm3'")

    if cultura == 'Cana-de-Açúcar':
        faixas = TABELA_K_CANA_B100
        if valor_mmolc < faixas['baixo_max']:
            return 'Baixo'
        elif valor_mmolc <= faixas['medio_max']:
            return 'Médio'
        elif valor_mmolc <= faixas['alto_max']:
            return 'Alto'
        else:
            return 'Muito alto'

    if valor_mmolc < 1.6:
        return 'Baixo'
    elif valor_mmolc <= 3.0:
        return 'Médio'
    elif valor_mmolc <= 6.0:
        return 'Alto'
    else:
        return 'Muito alto'


def _validar_teor_nao_negativo(valor, nome):
    """Converte um teor para float e rejeita nulos, infinitos e negativos."""
    try:
        valor = float(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{nome} deve ser um número válido.") from exc
    if not math.isfinite(valor) or valor < 0:
        raise ValueError(f"{nome} deve ser finito e maior ou igual a zero.")
    return valor


def _normalizar_unidade(unidade):
    return str(unidade).strip().lower().replace('³', '3').replace(' ', '')


def classificar_Mg_boletim100(valor, unidade='mmolc/dm3'):
    """Classifica Mg trocável na camada de 0-20 cm.

    Boletim 100/IAC (2022), capítulo 2.6, Tabela 1, p. 117:
    Baixo < 5,0; Médio de 5,0 a 8,0; Alto > 8,0 mmolc/dm³.
    """
    valor = _validar_teor_nao_negativo(valor, 'Mg')
    unidade = _normalizar_unidade(unidade)
    if unidade == 'cmolc/dm3':
        valor *= 10.0
    elif unidade != 'mmolc/dm3':
        raise ValueError("Mg deve estar em 'mmolc/dm3' ou 'cmolc/dm3'.")

    if valor < 5.0:
        return 'Baixo'
    if valor <= 8.0:
        return 'Médio'
    return 'Alto'


def classificar_S_boletim100(valor, unidade='mg/dm3'):
    """Classifica S-SO4 na camada de 0-20 cm.

    Boletim 100/IAC (2022), capítulo 2.6, Tabela 1, p. 117:
    Baixo < 5,0; Médio de 5,0 a 10,0; Alto > 10,0 mg/dm³.
    """
    valor = _validar_teor_nao_negativo(valor, 'S-SO4')
    if _normalizar_unidade(unidade) != 'mg/dm3':
        raise ValueError("S-SO4 deve estar em 'mg/dm3'.")
    if valor < 5.0:
        return 'Baixo'
    if valor <= 10.0:
        return 'Médio'
    return 'Alto'


def classificar_V_boletim100(valor, unidade='%'):
    """Classifica a saturação por bases da camada arável.

    Boletim 100/IAC (2022), capítulo 2.2, Tabela 1, p. 62:
    Muito baixa < 25; Baixa 25-<50; Média 50-<70;
    Alta 70-90; Muito alta > 90%.
    """
    valor = _validar_teor_nao_negativo(valor, 'V%')
    if _normalizar_unidade(unidade) not in ('%', 'percentual'):
        raise ValueError("V deve estar em porcentagem ('%').")
    if valor > 100:
        raise ValueError("V% não pode ser maior que 100.")
    if valor < 25:
        return 'Muito baixa'
    if valor < 50:
        return 'Baixa'
    if valor < 70:
        return 'Média'
    if valor <= 90:
        return 'Alta'
    return 'Muito alta'


# Classes de acidez do solo (pH em CaCl2) — Tabela 1, Capítulo 2
# ("Manejo da acidez do solo") do Boletim 100 (2022). Conferida
# diretamente contra o PDF oficial.
#
# ATENÇÃO: são classes de ACIDEZ, não de "teor" — 'Muito alta' aqui
# significa acidez muito alta (pH BAIXO, solo problemático), o
# oposto semântico de uma classificação tipo 'Muito alto' de teor de
# nutriente (que seria bom/abundante). Não confundir as duas escalas.
TABELA_PH_B100 = [
    (4.4, 'Muito alta'),   # pH < 4,4
    (5.1, 'Alta'),         # 4,4 - 5,0
    (5.6, 'Média'),        # 5,1 - 5,5
    (6.1, 'Baixa'),        # 5,6 - 6,0
    (None, 'Muito baixa'), # > 6,0
]


def classificar_pH_boletim100(pH_valor):
    """
    Classifica o pH do solo (medido em CaCl2 0,01 mol/L) em classe de
    ACIDEZ, seguindo a Tabela 1 (Capítulo 2) do Boletim 100 (2022):
    Muito alta (<4,4) | Alta (4,4-5,0) | Média (5,1-5,5) |
    Baixa (5,6-6,0) | Muito baixa (>6,0).

    Atenção: pH medido em água (não em CaCl2) tende a ser cerca de
    0,5 a 0,8 unidades MAIOR que o pH em CaCl2 — não usar valores de
    pH em água diretamente aqui sem converter, ou a classificação sai
    errada.
    """
    for limite, rotulo in TABELA_PH_B100:
        if limite is None or pH_valor < limite:
            return rotulo
    return TABELA_PH_B100[-1][1]


# Classes de disponibilidade de B/Cu/Fe/Mn/Zn em solos tropicais e
# subtropicais — Tabela 1, capítulo Micronutrientes, do Boletim 100
# (2022). Conferida diretamente contra o PDF oficial.
#
# B: água quente, mg/dm³. Cu/Fe/Mn/Zn: DTPA-TEA, mg/dm³.
# As faixas são DIFERENTES para culturas anuais e perenes.
#
# Cl, Mo e Ni NÃO têm tabela de classificação no Boletim 100: o
# próprio texto do boletim explica que Cl e Ni são "micronutrientes
# de menor importância agronômica" (sem tabela dedicada), e que "a
# análise de Mo não é rotineiramente realizada devido à dificuldade
# analítica" — por isso não há classe de solo pra esses três aqui.
TABELA_MICRONUTRIENTES_B100 = {
    'Anuais': {
        'B':  {'baixo_max': 0.20, 'medio_max': 0.60},
        'Cu': {'baixo_max': 0.3,  'medio_max': 0.8},
        'Fe': {'baixo_max': 5.0,  'medio_max': 12.0},
        'Mn': {'baixo_max': 1.5,  'medio_max': 5.0},
        'Zn': {'baixo_max': 0.6,  'medio_max': 1.2},
    },
    'Perenes': {
        'B':  {'baixo_max': 0.60, 'medio_max': 1.00},
        'Cu': {'baixo_max': 2.0,  'medio_max': 5.0},
        'Fe': {'baixo_max': 5.0,  'medio_max': 12.0},
        'Mn': {'baixo_max': 5.0,  'medio_max': 10.0},
        'Zn': {'baixo_max': 5.0,  'medio_max': 10.0},
    },
}

# Override específico de Mn para Cana-de-Açúcar: número da MATRIZ
# ESPECÍFICA da cana (B-100 2022, p. 184), diferente do limite geral de
# anuais (1,5) usado para B/Cu/Zn da cana (que coincidem com 'Anuais'
# e por isso não precisam de override). O próprio boletim tem uma nota
# ("Diferenças que precisam permanecer registradas", ver
# RECLASSIFICAÇÃO.pdf) avisando que este número vem de uma tabela de
# dose específica da cana, não de uma classificação de solo geral
# confirmada — usado aqui por decisão deste plugin (ver
# TABELA_K_CANA_B100 acima para a mesma ressalva sobre K da cana).
TABELA_MN_CANA_B100 = {'baixo_max': 1.2, 'medio_max': 5.0}


def classificar_micronutriente_boletim100(nutriente, valor_mgdm3, cultura):
    """
    Classifica B, Cu, Fe, Mn ou Zn (mg/dm³) em Baixo/Médio/Alto,
    seguindo a Tabela 1 (capítulo Micronutrientes) do Boletim 100
    (2022) — faixas diferentes para culturas anuais e perenes,
    determinadas automaticamente a partir de GRUPO_CULTURA_B100. Mn de
    Cana-de-Açúcar usa TABELA_MN_CANA_B100 em vez do grupo 'Anuais'
    (ver aviso acima).

    Levanta ValueError se 'nutriente' não for um dos 5 cobertos (B,
    Cu, Fe, Mn, Zn) — Cl/Mo/Ni não têm tabela no Boletim 100.
    """
    if nutriente not in ('B', 'Cu', 'Fe', 'Mn', 'Zn'):
        raise ValueError(
            f"'{nutriente}' não tem classificação de solo no Boletim 100 "
            f"(só B, Cu, Fe, Mn, Zn têm tabela — ver TABELA_MICRONUTRIENTES_B100)."
        )

    if nutriente == 'Mn' and cultura == 'Cana-de-Açúcar':
        faixas = TABELA_MN_CANA_B100
        if valor_mgdm3 < faixas['baixo_max']:
            return 'Baixo'
        elif valor_mgdm3 <= faixas['medio_max']:
            return 'Médio'
        else:
            return 'Alto'

    grupo = GRUPO_CULTURA_B100.get(cultura)
    if grupo is None:
        raise ValueError(
            f"Cultura '{cultura}' não está mapeada a um grupo do Boletim 100. "
            f"Culturas conhecidas: {sorted(GRUPO_CULTURA_B100)}"
        )
    faixas = TABELA_MICRONUTRIENTES_B100[grupo][nutriente]
    if valor_mgdm3 < faixas['baixo_max']:
        return 'Baixo'
    elif valor_mgdm3 <= faixas['medio_max']:
        return 'Médio'
    else:
        return 'Alto'


def classificar_K_cerrado(K_mgkg, CTC_cmolc):
    """
    Classifica K trocável em Baixo/Médio/Adequado/Alto, seguindo a
    Tabela 5 (Boletim Cerrado — Sousa & Lobato, 1996), a partir da
    imagem da página 183 do PDF original.

    ATENÇÃO DE UNIDADE: a tabela reporta K em mg/KG de solo (não
    mg/dm³ nem mmolc/dm³, as unidades usadas em outras partes deste
    plugin). mg/kg só é numericamente igual a mg/dm³ se a densidade
    do solo for exatamente 1,0 g/cm³, o que raramente é o caso —
    confirme a unidade real do seu laudo antes de usar esta função.

    ATENÇÃO — CTC (T), NÃO CTCe (t): a tabela pede literalmente "CTC
    a pH 7,0" — a CTC POTENCIAL (também chamada de "T"), calculada
    como SB + (H+Al). NÃO é a CTC efetiva (CTCe, "t" = SB + Al³⁺) que
    o método 'ctce' da gessagem usa (Caires & Guimarães, 2018) — são
    dois valores diferentes, e usar o errado aqui muda a classe.
    Na maioria dos laudos de laboratório, a coluna chamada simplesmente
    "CTC" (sem "efetiva"/"t") já é a T — normalmente pode ser usada
    direto, sem recalcular.

    A classificação depende da CTC (T): duas sub-tabelas diferentes
    conforme CTC < 4,0 ou >= 4,0 cmolc/dm³.
    """
    if CTC_cmolc < 4.0:
        if K_mgkg <= 15:
            return 'Baixo'
        elif K_mgkg <= 30:
            return 'Médio'
        elif K_mgkg <= 40:
            return 'Adequado'
        else:
            return 'Alto'
    else:
        if K_mgkg <= 25:
            return 'Baixo'
        elif K_mgkg <= 50:
            return 'Médio'
        elif K_mgkg <= 80:
            return 'Adequado'
        else:
            return 'Alto'

# ============================================================================
# Recomendação de N/P2O5/K2O — Boletim 100 (IAC, 2022)
#
# Fontes (conferidas diretamente contra o PDF oficial):
#   - Milho: Tabela 1 (capítulo Milho, pág. 202), "grãos e silagem".
#     Não traz recomendação de N nesta tabela (fica None/não coberto).
#   - Soja: tabela sem numeração (capítulo Soja), "Adubação mineral de
#     semeadura". N sempre 0 kg/ha na tabela — a soja fixa N via
#     Bradyrhizobium (inoculação); o próprio boletim descreve exceções
#     pontuais fora da tabela (replantio após milho/gramíneas), não
#     implementadas aqui.
#   - Cana-de-Açúcar: Tabela 3 (capítulo Cana-de-Açúcar), "cana planta"
#     (primeiro corte — NÃO usar para soqueira, que tem a Tabela 5,
#     ainda não conferida). N fixo em 30 kg/ha (mais complemento em
#     cobertura, não coberto aqui). Produtividade em t/ha de COLMOS,
#     não de grãos — atenção ao interpretar o valor digitado pelo
#     usuário.
#
# ATENÇÃO GERAL: Abacaxi e as demais culturas do plugin ainda não têm
# tabela de NPK conferida — recomendar_npk_boletim100() levanta
# ValueError se a cultura não estiver em TABELAS_NPK_B100.
# ============================================================================

# Código curto por cultura, usado para diferenciar os campos gravados
# no cálculo em lote de NPK (ex.: 'P2O5_mi' para Milho, 'P2O5_sj' para
# Soja) sem ultrapassar o limite de 10 caracteres do Shapefile/.dbf.
CODIGO_CULTURA_NPK = {
    'Milho': 'mi',
    'Soja': 'sj',
    'Cana-de-Açúcar': 'cn',
}

TABELAS_NPK_B100 = {
    'Milho': {
        'unidade_produtividade': 't/ha (grãos)',
        'N_fixo': None,  # N não vem de teor de solo — ver 'N_por_resposta'
        # Tabela 2 (capítulo Milho): dose de N (semeadura + cobertura)
        # por produtividade esperada e "classe de resposta a
        # nitrogênio" — um julgamento sobre o HISTÓRICO DE MANEJO da
        # área (rotação de cultura, anos de plantio contínuo de milho,
        # uso de adubo verde/orgânico etc.), não uma medição de
        # laboratório. Por isso não vem de um campo de atributo por
        # ponto, e sim de uma escolha única pra toda a camada.
        'N_por_resposta': {
            '<6':    {'Alta': 90,  'Média e baixa': 60},
            '6-8':   {'Alta': 120, 'Média e baixa': 90},
            '8-10':  {'Alta': 160, 'Média e baixa': 120},
            '10-12': {'Alta': 200, 'Média e baixa': 140},
            '>12':   {'Alta': 220, 'Média e baixa': 160},
        },
        'classes_P': ['<16', '16-40', '>40'],
        'classes_K': ['<1,6', '1,6-3,0', '>3,0'],
        'P2O5': {
            '<6':    {'<16': 90,   '16-40': 60,  '>40': 30},
            '6-8':   {'<16': 100,  '16-40': 70,  '>40': 40},
            '8-10':  {'<16': 120,  '16-40': 90,  '>40': 60},
            '10-12': {'<16': None, '16-40': 110, '>40': 70},
            '>12':   {'<16': None, '16-40': 120, '>40': 80},
        },
        'K2O': {
            '<6':    {'<1,6': 70,  '1,6-3,0': 40,  '>3,0': 30},
            '6-8':   {'<1,6': 90,  '1,6-3,0': 50,  '>3,0': 30},
            '8-10':  {'<1,6': 100, '1,6-3,0': 70,  '>3,0': 40},
            '10-12': {'<1,6': 110, '1,6-3,0': 90,  '>3,0': 50},
            '>12':   {'<1,6': 120, '1,6-3,0': 100, '>3,0': 60},
        },
    },
    'Soja': {
        'unidade_produtividade': 't/ha (grãos)',
        'N_fixo': 0,  # fixação biológica (Bradyrhizobium) supre a demanda de N
        'classes_P': ['<16', '16-40', '>40'],
        'classes_K': ['<1,6', '1,6-3,0', '>3,0'],
        'P2O5': {
            '<3,0':    {'<16': 120,  '16-40': 80,  '>40': 30},
            '3,0-4,0': {'<16': 140,  '16-40': 100, '>40': 40},
            '4,0-5,0': {'<16': 160,  '16-40': 120, '>40': 60},
            '>5,0':    {'<16': None, '16-40': 140, '>40': 80},
        },
        'K2O': {
            '<3,0':    {'<1,6': 100, '1,6-3,0': 60,  '>3,0': 40},
            '3,0-4,0': {'<1,6': 120, '1,6-3,0': 80,  '>3,0': 60},
            '4,0-5,0': {'<1,6': 140, '1,6-3,0': 100, '>3,0': 80},
            '>5,0':    {'<1,6': 160, '1,6-3,0': 120, '>3,0': 100},
        },
    },
    'Cana-de-Açúcar': {
        'unidade_produtividade': 't/ha (colmos, cana planta — 1º corte)',
        # N: a Tabela 3 mostra "30" (fixo) para TODAS as linhas, mas é
        # só a dose de PLANTIO. A nota de rodapé (1) da própria tabela
        # diz: "Complementar a adubação de plantio com 30 a 60 kg/ha
        # de N em cobertura, maiores doses para áreas com solos mais
        # argilosos ou preparo reduzido/plantio direto, ou com maiores
        # expectativas de produtividade" — ou seja, o N TOTAL real é
        # uma FAIXA: 30 (plantio) + 30 a 60 (cobertura) = 60 a 90 kg/ha.
        # Como a nota não dá uma fórmula exata pra escolher um ponto
        # dentro dessa faixa (depende de julgamento agronômico sobre
        # argila/sistema de preparo/expectativa de produtividade),
        # reportamos a faixa completa em vez de inventar um valor único.
        'N_faixa': (60, 90),  # (mínimo, máximo) kg/ha, plantio+cobertura
        'classes_P': ['<7', '7-15', '16-40', '>40'],
        'classes_K': ['<0,8', '0,8-1,5', '1,6-3,0', '>3,0'],
        'P2O5': {
            '<100':    {'<7': 180, '7-15': 140, '16-40': 80,  '>40': 40},
            '100-130': {'<7': 180, '7-15': 160, '16-40': 100, '>40': 60},
            '130-150': {'<7': 200, '7-15': 180, '16-40': 120, '>40': 80},
            '150-170': {'<7': 200, '7-15': 180, '16-40': 140, '>40': 100},
            '>170':    {'<7': 200, '7-15': 200, '16-40': 140, '>40': 100},
        },
        'K2O': {
            '<100':    {'<0,8': 140, '0,8-1,5': 120, '1,6-3,0': 100, '>3,0': 60},
            '100-130': {'<0,8': 160, '0,8-1,5': 140, '1,6-3,0': 120, '>3,0': 80},
            '130-150': {'<0,8': 180, '0,8-1,5': 160, '1,6-3,0': 140, '>3,0': 100},
            '150-170': {'<0,8': 200, '0,8-1,5': 180, '1,6-3,0': 160, '>3,0': 120},
            '>170':    {'<0,8': 220, '0,8-1,5': 200, '1,6-3,0': 180, '>3,0': 120},
        },
    },
    'Café': {
        # Tabela 5 (capítulo Café), "cafeeiro em produção" — NÃO usar para
        # cafeeiro em formação (0-3 anos), que tem sua própria Tabela 4
        # (por idade da planta), ainda não conferida aqui.
        #
        # N depende do teor de N foliar (análise de folha), não do solo
        # — como o plugin não tem esse campo de entrada, N_fixo fica
        # None (mesma situação do Milho: não coberto nesta versão).
        #
        # 'produtividade' aqui é em kg/ha de CAFÉ BENEFICIADO (não t/ha!),
        # e as faixas vão de <1200 até >4800 — bem diferente da escala
        # de Milho/Soja (t/ha de grãos) ou Cana (t/ha de colmos).
        'unidade_produtividade': 'kg/ha (café beneficiado, cafeeiro em produção)',
        'N_fixo': None,  # depende de N foliar, não coberto nesta versão
        'classes_P': ['<16', '16-40', '>40'],
        'classes_K': ['<1,6', '1,6-3,0', '>3,0'],
        'P2O5': {
            '<1200':     {'<16': 20,  '16-40': 20,  '>40': 20},
            '1200-1800': {'<16': 40,  '16-40': 20,  '>40': 20},
            '1800-2400': {'<16': 60,  '16-40': 40,  '>40': 20},
            '2400-3000': {'<16': 80,  '16-40': 60,  '>40': 40},
            '3000-3600': {'<16': 80,  '16-40': 60,  '>40': 40},
            '3600-4200': {'<16': 100, '16-40': 80,  '>40': 60},
            '4200-4800': {'<16': 120, '16-40': 80,  '>40': 60},
            '>4800':     {'<16': 140, '16-40': 100, '>40': 60},
        },
        'K2O': {
            '<1200':     {'<1,6': 160, '1,6-3,0': 100, '>3,0': 60},
            '1200-1800': {'<1,6': 180, '1,6-3,0': 120, '>3,0': 80},
            '1800-2400': {'<1,6': 200, '1,6-3,0': 140, '>3,0': 100},
            '2400-3000': {'<1,6': 240, '1,6-3,0': 180, '>3,0': 120},
            '3000-3600': {'<1,6': 280, '1,6-3,0': 200, '>3,0': 160},
            '3600-4200': {'<1,6': 360, '1,6-3,0': 280, '>3,0': 180},
            '4200-4800': {'<1,6': 400, '1,6-3,0': 300, '>3,0': 200},
            '>4800':     {'<1,6': 450, '1,6-3,0': 320, '>3,0': 220},
        },
    },
}


# ----------------------------------------------------------------------------
# Tabelas adicionais do Boletim 100 (2022), conferidas contra o PDF:
#   - Cana-de-Açúcar (soca): Tabela 5, p. 186 (N, P2O5 e K2O por
#     produtividade esperada, t/ha de colmos).
#   - Café (formação): Tabela 4, p. 170 (N, P2O5 e K2O pela idade da
#     lavoura, 0-1, 1-2 e 2-3 anos).
#   - Milho (silagem): Tabelas 1 e 2, pp. 202-203 — mesmas doses do milho
#     grão, com a linha escolhida pela produtividade de silagem (t/ha de
#     massa fresca com 35% de umidade). A nota (4) manda compensar o K
#     exportado na cultura seguinte: 30 kg/ha de K2O para cada 10 t de MF.
# ----------------------------------------------------------------------------
TABELAS_NPK_B100['Cana-de-Açúcar (soca)'] = {
    'unidade_produtividade': 't/ha (colmos, soqueira)',
    'N_por_produtividade': {'<80': 80, '80-100': 100, '100-120': 120, '120-140': 140, '>140': 160},
    'classes_P': ['<7', '7-15', '16-40', '>40'],
    'classes_K': ['<0,8', '0,8-1,5', '1,6-3,0', '>3,0'],
    'P2O5': {
        '<80':     {'<7': 40, '7-15': 20, '16-40': 0,  '>40': 0},
        '80-100':  {'<7': 40, '7-15': 20, '16-40': 0,  '>40': 0},
        '100-120': {'<7': 60, '7-15': 40, '16-40': 30, '>40': 0},
        '120-140': {'<7': 60, '7-15': 40, '16-40': 30, '>40': 0},
        '>140':    {'<7': 60, '7-15': 40, '16-40': 30, '>40': 0},
    },
    'K2O': {
        '<80':     {'<0,8': 100, '0,8-1,5': 80,  '1,6-3,0': 60,  '>3,0': 40},
        '80-100':  {'<0,8': 140, '0,8-1,5': 100, '1,6-3,0': 80,  '>3,0': 60},
        '100-120': {'<0,8': 160, '0,8-1,5': 120, '1,6-3,0': 100, '>3,0': 80},
        '120-140': {'<0,8': 180, '0,8-1,5': 140, '1,6-3,0': 120, '>3,0': 100},
        '>140':    {'<0,8': 200, '0,8-1,5': 160, '1,6-3,0': 140, '>3,0': 100},
    },
}
TABELAS_NPK_B100['Café (formação)'] = {
    'unidade_produtividade': 'idade da lavoura (anos, até 3)',
    'N_por_produtividade': {'0-1': 90, '1-2': 140, '2-3': 160},
    'classes_P': ['<16', '16-40', '>40'],
    'classes_K': ['<1,6', '1,6-3,0', '>3,0'],
    'P2O5': {
        '0-1': {'<16': 30, '16-40': 20, '>40': 0},
        '1-2': {'<16': 60, '16-40': 40, '>40': 20},
        '2-3': {'<16': 90, '16-40': 60, '>40': 40},
    },
    'K2O': {
        '0-1': {'<1,6': 30,  '1,6-3,0': 20, '>3,0': 0},
        '1-2': {'<1,6': 90,  '1,6-3,0': 60, '>3,0': 30},
        '2-3': {'<1,6': 120, '1,6-3,0': 90, '>3,0': 60},
    },
}
_LINHAS_SILAGEM = {'<45': '<6', '45-55': '6-8', '55-60': '8-10', '60-65': '10-12', '>65': '>12'}
TABELAS_NPK_B100['Milho (silagem)'] = {
    'unidade_produtividade': 't/ha (silagem, massa fresca com 35% de umidade)',
    'N_fixo': None,
    'N_por_resposta': {s: dict(TABELAS_NPK_B100['Milho']['N_por_resposta'][g]) for s, g in _LINHAS_SILAGEM.items()},
    'classes_P': ['<16', '16-40', '>40'],
    'classes_K': ['<1,6', '1,6-3,0', '>3,0'],
    'P2O5': {s: dict(TABELAS_NPK_B100['Milho']['P2O5'][g]) for s, g in _LINHAS_SILAGEM.items()},
    'K2O': {s: dict(TABELAS_NPK_B100['Milho']['K2O'][g]) for s, g in _LINHAS_SILAGEM.items()},
}
CODIGO_CULTURA_NPK.update({'Café': 'cf', 'Cana-de-Açúcar (soca)': 'cs', 'Café (formação)': 'cfo', 'Milho (silagem)': 'ms'})


def fosfatagem_boletim100(cultura, P_mgdm3, argila_pct=None):
    """
    Dose de P2O5 (kg/ha) para FOSFATAGEM, aplicada a lanço e incorporada,
    além da adubação de plantio/semeadura — Boletim 100 (2022):
      Soja (p. 211): P resina <= 6 mg/dm³ -> 100 kg/ha de P2O5.
      Cana-planta (Tabela 3, nota 2, p. 184): P < 7 mg/dm³ -> 120 kg/ha
        de P2O5 em solos com até 25% de argila e 150 kg/ha nos demais.
    Retorna 0 quando não há indicação e None quando a cana exige o teor
    de argila e ele não foi informado.
    """
    if cultura == 'Soja':
        return 100 if P_mgdm3 <= 6 else 0
    if cultura == 'Cana-de-Açúcar':
        if P_mgdm3 >= 7:
            return 0
        if argila_pct is None:
            return None
        return 120 if float(argila_pct) <= 25 else 150
    return 0


def enxofre_milho_boletim100(cultura, produtividade):
    """
    S (kg/ha) para milho — Boletim 100 (2022), p. 204: 20 kg/ha de S para
    produtividades até 8 t/ha de grãos e 40 kg/ha para produtividades
    maiores. Para silagem, usa a linha equivalente da Tabela 1 (até 55
    t/ha de massa fresca equivale a até 8 t/ha de grãos).
    """
    if cultura == 'Milho':
        return 20 if produtividade <= 8 else 40
    if cultura == 'Milho (silagem)':
        return 20 if produtividade <= 55 else 40
    return None


def k2o_cultura_subsequente_silagem(massa_fresca_tha):
    """K2O (kg/ha) a repor na cultura seguinte ao milho para silagem:
    30 kg/ha para cada 10 t/ha de massa fresca (B-100, 2022, p. 202, nota 4)."""
    return round(3.0 * float(massa_fresca_tha), 1)


# N do café em produção pelo teor de N foliar — Tabela 5 (p. 170). Não faz
# parte da análise de solo: é uma informação opcional do usuário (classe
# do N foliar da área: '<25', '25-30' ou '>30' g/kg).
TABELAS_NPK_B100['Café']['N_por_foliar'] = {
    '<1200':     {'<25': 160, '25-30': 140, '>30': 120},
    '1200-1800': {'<25': 180, '25-30': 160, '>30': 140},
    '1800-2400': {'<25': 220, '25-30': 200, '>30': 160},
    '2400-3000': {'<25': 260, '25-30': 220, '>30': 180},
    '3000-3600': {'<25': 300, '25-30': 240, '>30': 200},
    '3600-4200': {'<25': 350, '25-30': 260, '>30': 220},
    '4200-4800': {'<25': 400, '25-30': 300, '>30': 240},
    '>4800':     {'<25': 450, '25-30': 350, '>30': 240},
}


def normalizar_classe_n_foliar(texto):
    """Converte o texto do combobox de N foliar em '<25', '25-30', '>30' ou None."""
    if texto is None:
        return None
    t = str(texto).replace(' ', '').replace('–', '-').lower()
    if not t or 'informado' in t or 'nenhum' in t:
        return None
    if t.startswith('<'):
        return '<25'
    if t.startswith('>'):
        return '>30'
    if '25' in t and '30' in t:
        return '25-30'
    return None


def micronutrientes_boletim100(cultura, zn=None, b=None, mn=None, cu=None):
    """
    Doses de micronutrientes (kg/ha) a partir da análise de solo da camada
    de 0-20 cm — Boletim 100 (2022). Retorna um dict {campo: dose}; só
    inclui o nutriente cujo teor foi informado.

      Soja (p. 212): Mn (DTPA) <= 1,3 mg/dm³ -> 5 kg/ha de Mn (qualquer
        cultivar); cultivares RR com Mn > 1,3 -> 2,5 kg/ha. Gera dois campos:
        'Mn_soja' (cultivar convencional) e 'Mn_sojaRR' (cultivar RR).
      Milho grão e silagem (p. 204): Zn (DTPA) < 0,6 -> 4 kg/ha;
        0,6 a 1,2 -> 2 kg/ha.
      Cana-planta (Tabela 4, p. 184): B (água quente) <0,2 -> 2,0;
        0,2-0,6 -> 1,0 | Cu <0,3 -> 5,0 | Mn <1,2 -> 5 | Zn <0,6 -> 10;
        0,6-1,2 -> 5; >1,2 -> 2.
      Café em produção (Tabela 6, p. 172), por porte da cultivar
        (baixo / alto): B via solo <0,6 -> 4,0/3,0; 0,6-1,0 -> 3,0/2,0;
        >1,0 -> 2,0/1,0 | Zn via folha (total anual, dividir em 3 ou mais
        aplicações) <5,0 -> 4,0/3,0; 5,0-10,0 -> 2,0/2,0; >10,0 -> 1,0/1,0.
    """
    r = {}
    if cultura == 'Soja' and mn is not None:
        r['Mn_soja'] = 5.0 if mn <= 1.3 else 0.0
        r['Mn_sojaRR'] = 5.0 if mn <= 1.3 else 2.5
    elif cultura in ('Milho', 'Milho (silagem)') and zn is not None:
        r['Zn_milho' if cultura == 'Milho' else 'Zn_msil'] = 4.0 if zn < 0.6 else (2.0 if zn <= 1.2 else 0.0)
    elif cultura == 'Cana-de-Açúcar':
        if b is not None:
            r['B_cana'] = 2.0 if b < 0.2 else (1.0 if b <= 0.6 else 0.0)
        if cu is not None:
            r['Cu_cana'] = 5.0 if cu < 0.3 else 0.0
        if mn is not None:
            r['Mn_cana'] = 5.0 if mn < 1.2 else 0.0
        if zn is not None:
            r['Zn_cana'] = 10.0 if zn < 0.6 else (5.0 if zn <= 1.2 else 2.0)
    elif cultura == 'Café':
        if b is not None:
            if b < 0.6:
                r['B_cfbaixo'], r['B_cfalto'] = 4.0, 3.0
            elif b <= 1.0:
                r['B_cfbaixo'], r['B_cfalto'] = 3.0, 2.0
            else:
                r['B_cfbaixo'], r['B_cfalto'] = 2.0, 1.0
        if zn is not None:
            if zn < 5.0:
                r['Zn_cfbaixo'], r['Zn_cfalto'] = 4.0, 3.0
            elif zn <= 10.0:
                r['Zn_cfbaixo'], r['Zn_cfalto'] = 2.0, 2.0
            else:
                r['Zn_cfbaixo'], r['Zn_cfalto'] = 1.0, 1.0
    return r


def enxofre_subsolo_boletim100(cultura, s_subsolo, produtividade=None, n_kg_ha=None):
    """
    S (kg/ha) a partir do S-SO4 da camada subsuperficial (20-40 cm; para a
    cana, a amostra de 25-50 cm) — Boletim 100 (2022):
      Soja (p. 212): S < 15 mg/dm³ -> 15 kg de S por t de grãos esperada.
      Cana-planta (p. 184): S < 15 mg/dm³ -> 50 kg/ha de S, quando não for
        feita a gessagem.
      Café (p. 171): S = N/8 (1 kg de S para 8 kg de N); dispensado se o S
        do subsolo for maior que 20 mg/dm³.
    Retorna None quando falta informação.
    """
    if s_subsolo is None:
        return None
    s_subsolo = float(s_subsolo)
    if cultura == 'Soja':
        return round(15.0 * float(produtividade), 1) if s_subsolo < 15 else 0.0
    if cultura == 'Cana-de-Açúcar':
        return 50.0 if s_subsolo < 15 else 0.0
    if cultura == 'Café':
        if n_kg_ha is None:
            return None
        return 0.0 if s_subsolo > 20 else round(float(n_kg_ha) / 8.0, 1)
    return None


_DOSES_NOTAS_B100 = {
    'Café':           {'P2O5': {0},  'K2O': {0}},
    'Soja':           {'P2O5': {20}, 'K2O': {0}},
    'Milho':          {'P2O5': {20}, 'K2O': {0}},
    'Cana-de-Açúcar': {'P2O5': {150}, 'K2O': {0}},
    'Cana-de-Açúcar (soca)': {'K2O': {0}},
    'Milho (silagem)': {'P2O5': {20}, 'K2O': {0}},
}


def obter_doses_tabeladas(cultura, nutriente_dose):
    """
    Lista as doses (kg/ha) de P2O5 ou K2O que TABELAS_NPK_B100
    realmente pode produzir para 'cultura' — os valores distintos (sem
    None) espalhados pelas células de TABELAS_NPK_B100[cultura]
    [nutriente_dose], deduplicados e ordenados.

    Usada para classificar/estilizar um raster de dose JÁ CALCULADA
    (ex.: interpolação do campo 'P2O5_milho' gerado por
    calcular_npk_lote()) pela dose tabelada mais próxima — ver
    classificar_por_dose_tabelada() abaixo. Deriva a lista direto da
    MESMA tabela usada para calcular a dose originalmente, em vez de
    manter uma segunda lista copiada à mão (que pode dessincronizar —
    ver aviso no projeto sobre TABELAS_NPK_B100 x listas antigas de
    estilos_agronomicos.py, que tinham um "0" a mais para Café que não
    existe em TABELAS_NPK_B100).

    Levanta ValueError se 'cultura' não estiver em TABELAS_NPK_B100 ou
    'nutriente_dose' não for 'P2O5'/'K2O'.
    """
    if nutriente_dose not in ('P2O5', 'K2O'):
        raise ValueError("nutriente_dose deve ser 'P2O5' ou 'K2O'.")
    tabela = TABELAS_NPK_B100.get(cultura)
    if tabela is None:
        raise ValueError(
            f"Cultura '{cultura}' não tem tabela de NPK no Boletim 100. "
            f"Culturas conhecidas: {sorted(TABELAS_NPK_B100)}"
        )
    linhas = tabela.get(nutriente_dose, {})
    doses = {dose for linha in linhas.values() for dose in linha.values() if dose is not None}
    # Doses que vêm das notas de rodapé (teores muito altos de P ou K) e
    # não aparecem nas células da tabela — ver recomendar_npk_boletim100().
    doses |= _DOSES_NOTAS_B100.get(cultura, {}).get(nutriente_dose, set())
    doses = sorted(doses)
    if not doses:
        raise ValueError(f"Nenhuma dose de {nutriente_dose} tabelada para '{cultura}'.")
    return doses


def classificar_por_dose_tabelada(valor, doses_tabeladas):
    """
    Classifica um valor CONTÍNUO de dose (kg/ha, ex.: vindo de um
    raster interpolado a partir de pontos com dose já calculada) pela
    dose TABELADA mais próxima, usando o ponto médio entre duas doses
    consecutivas como limite de classe — mesma lógica cartográfica de
    _add_doses() em estilos_agronomicos.py.

    Ao contrário de classificar_nutriente() (que classifica TEOR em
    Baixo/Médio/Alto por uma tabela oficial de faixas), aqui não há
    "faixa de suficiência": a dose já é o resultado de um cálculo
    (recomendar_npk_boletim100()), e o que se quer é agrupar valores
    interpolados próximos em torno da dose tabelada mais próxima, para
    um mapa legível.

    Retorna um rótulo como "≈ 30 kg/ha".
    """
    doses = sorted(set(float(d) for d in doses_tabeladas))
    for i, dose in enumerate(doses):
        limite_superior = (dose + doses[i + 1]) / 2.0 if i + 1 < len(doses) else float('inf')
        if valor <= limite_superior:
            numero = f"{dose:g}".replace('.', ',')
            return f"≈ {numero} kg/ha"
    numero = f"{doses[-1]:g}".replace('.', ',')
    return f"≈ {numero} kg/ha"


def _classificar_por_faixas(valor, limites_rotulos):
    """
    Classifica 'valor' segundo uma lista ordenada de (limite_superior,
    rótulo). O último item deve ter limite_superior=None (sem teto).
    Cada faixa é do tipo 'valor < limite' (limite não incluído na
    faixa anterior), replicando a convenção usada nas tabelas do
    Boletim 100 (ex.: exatamente 16 mg/dm³ de P cai em '16-40', não em '<16').
    """
    for limite, rotulo in limites_rotulos:
        if limite is None or valor < limite:
            return rotulo
    return limites_rotulos[-1][1]


def _classificar_teor_tabela(valor, limites_rotulos):
    """
    Localiza a COLUNA de teor (P ou K) nas tabelas de adubação do
    Boletim 100, que trazem as classes como "<16 | 16-40 | >40" ou
    "<1,6 | 1,6-3,0 | >3,0": a primeira classe é estrita (valor < limite)
    e as seguintes INCLUEM o limite superior (16-40 contém o 40; 1,6-3,0
    contém o 3,0; 7-15 contém o 15). É a mesma convenção de
    classificar_P_boletim100() e classificar_K_boletim100(), para que a
    classe do mapa e a coluna da dose sejam sempre as mesmas.
    """
    for i, (limite, rotulo) in enumerate(limites_rotulos):
        if limite is None:
            return rotulo
        if (i == 0 and valor < limite) or (i > 0 and valor <= limite):
            return rotulo
    return limites_rotulos[-1][1]


def _normalizar_resposta_n(resposta_n):
    """
    Normaliza o texto de 'classe de resposta a nitrogênio' pra uma das
    duas chaves reais da Tabela 2 do Milho: 'Alta' ou 'Média e baixa'.

    A tabela oficial só tem essas DUAS colunas — não existe uma 3ª
    coluna separada pra 'Baixa'. Por isso, qualquer texto que não
    contenha "alta" (ex.: 'Média', 'Baixa', 'Média e baixa', 'media',
    'baixa resposta' etc.) cai na classe 'Média e baixa', tolerando
    variações de como o combo foi montado no Qt Designer.
    """
    if resposta_n is None:
        return None
    texto = resposta_n.strip().lower()
    if 'alta' in texto:
        return 'Alta'
    return 'Média e baixa'


_FAIXAS_PRODUTIVIDADE = {
    'Milho':          [(6, '<6'), (8, '6-8'), (10, '8-10'), (12, '10-12'), (None, '>12')],
    'Soja':           [(3.0, '<3,0'), (4.0, '3,0-4,0'), (5.0, '4,0-5,0'), (None, '>5,0')],
    'Cana-de-Açúcar': [(100, '<100'), (130, '100-130'), (150, '130-150'), (170, '150-170'), (None, '>170')],
    'Café':           [(1200, '<1200'), (1800, '1200-1800'), (2400, '1800-2400'), (3000, '2400-3000'),
                        (3600, '3000-3600'), (4200, '3600-4200'), (4800, '4200-4800'), (None, '>4800')],
    'Cana-de-Açúcar (soca)': [(80, '<80'), (100, '80-100'), (120, '100-120'), (140, '120-140'), (None, '>140')],
    'Café (formação)':       [(1, '0-1'), (2, '1-2'), (None, '2-3')],
    'Milho (silagem)':       [(45, '<45'), (55, '45-55'), (60, '55-60'), (65, '60-65'), (None, '>65')],
}

_FAIXAS_P = {
    'Milho':          [(16, '<16'), (40, '16-40'), (None, '>40')],
    'Soja':           [(16, '<16'), (40, '16-40'), (None, '>40')],
    'Cana-de-Açúcar': [(7, '<7'), (15, '7-15'), (40, '16-40'), (None, '>40')],
    'Café':           [(16, '<16'), (40, '16-40'), (None, '>40')],
}
_FAIXAS_P['Cana-de-Açúcar (soca)'] = _FAIXAS_P['Cana-de-Açúcar']
_FAIXAS_P['Café (formação)'] = _FAIXAS_P['Café']
_FAIXAS_P['Milho (silagem)'] = _FAIXAS_P['Milho']

_FAIXAS_K = {
    'Milho':          [(1.6, '<1,6'), (3.0, '1,6-3,0'), (None, '>3,0')],
    'Soja':           [(1.6, '<1,6'), (3.0, '1,6-3,0'), (None, '>3,0')],
    'Cana-de-Açúcar': [(0.8, '<0,8'), (1.5, '0,8-1,5'), (3.0, '1,6-3,0'), (None, '>3,0')],
    'Café':           [(1.6, '<1,6'), (3.0, '1,6-3,0'), (None, '>3,0')],
}


_FAIXAS_K['Cana-de-Açúcar (soca)'] = _FAIXAS_K['Cana-de-Açúcar']
_FAIXAS_K['Café (formação)'] = _FAIXAS_K['Café']
_FAIXAS_K['Milho (silagem)'] = _FAIXAS_K['Milho']


def _classificar_produtividade(valor, limites_rotulos):
    """
    Localiza a LINHA de produtividade nas tabelas de adubação do Boletim
    100. Uma linha "< 3,0" é estrita (3,0 não entra nela); as demais
    ("3,0 a 4,0", "4,0 a 5,0", "0-1"...) INCLUEM o limite superior — o
    5,0 está escrito em "4,0 a 5,0", e não em "> 5,0". Antes o plugin
    usava "valor < limite" em todas, e 5,0 t/ha de soja caía na linha
    "> 5,0" (sem dose de P2O5 para P baixo).
    """
    for limite, rotulo in limites_rotulos:
        if limite is None:
            return rotulo
        if rotulo.startswith('<'):
            if valor < limite:
                return rotulo
        elif valor <= limite:
            return rotulo
    return limites_rotulos[-1][1]


def classificar_produtividade_milho(produtividade_tha):
    """Mantido por compatibilidade — equivale a _classificar_produtividade(v, _FAIXAS_PRODUTIVIDADE['Milho'])."""
    return _classificar_produtividade(produtividade_tha, _FAIXAS_PRODUTIVIDADE['Milho'])


def recomendar_npk_boletim100(cultura, P_mgdm3, K_valor, produtividade, unidade_K='mg/dm3', resposta_n=None, n_foliar=None):
    """
    Retorna (N_min_kg_ha, N_max_kg_ha, P2O5_kg_ha, K2O_kg_ha) segundo a
    tabela do Boletim 100 (2022) para a cultura informada.

    N_min e N_max são iguais (um valor único) para a maioria das
    culturas — só ficam diferentes para Cana-de-Açúcar, que tem uma
    FAIXA real de N (ver abaixo), não um valor único.

    'cultura' deve ser uma chave de TABELAS_NPK_B100 ('Milho', 'Soja',
    'Cana-de-Açúcar' ou 'Café' nesta versão) — levanta ValueError caso
    contrário, para nunca aplicar silenciosamente a tabela errada.

    'produtividade' é interpretada na unidade própria de cada cultura
    (ver TABELAS_NPK_B100[cultura]['unidade_produtividade']) — para
    Cana-de-Açúcar é t/ha de COLMOS (não de grãos), e para Café é
    kg/ha de CAFÉ BENEFICIADO (não t/ha).

    'unidade_K' aceita 'mg/dm3' (padrão) ou 'mmolc/dm3' (oficial do
    Boletim 100); a conversão usa a massa molar do K (39,1 g/mol).

    'resposta_n' só é usado para Milho — deve ser 'Alta' ou
    'Média e baixa' (ver Tabela 2, capítulo Milho). É um julgamento
    sobre o HISTÓRICO DE MANEJO da área (rotação de cultura, anos de
    plantio contínuo, adubo verde/orgânico etc.), não uma medição de
    solo — por isso é um parâmetro escolhido pelo usuário pra área
    toda, não um campo de atributo por ponto. Se omitido, N do Milho
    fica de fora do resultado (None), como antes.

    Cana-de-Açúcar: N_min=60, N_max=90 sempre (30 de plantio, fixo na
    Tabela 3, + 30 a 60 de cobertura, conforme a nota de rodapé (1) da
    própria tabela). A nota não dá uma fórmula exata pra escolher um
    ponto dentro da faixa de cobertura (depende de julgamento sobre
    argila/sistema de preparo/expectativa de produtividade), então
    reportamos a faixa completa em vez de inventar um valor único.

    P2O5_kg_ha pode vir None quando a combinação produtividade x
    classe de P não consta na tabela — o próprio Boletim 100 considera
    essa meta de produtividade irreal para esse solo sem antes elevar
    o P por outras vias (ver notas de rodapé das tabelas de Milho/Soja).

    Café tem uma regra adicional (nota 2 da Tabela 5): em solos com P
    acima de 80 mg/dm³ ou K acima de 6,0 mmolc/dm³, o Boletim 100 manda
    NÃO aplicar o nutriente correspondente (para evitar desequilíbrio
    entre nutrientes), mesmo que a classe caia na faixa "alta" normal
    da tabela — aplicado automaticamente aqui. Café não tem N coberto
    (a Tabela 5 usa teor de N foliar — análise de tecido foliar, não
    de solo — que este plugin ainda não coleta como entrada).
    """
    tabela = TABELAS_NPK_B100.get(cultura)
    if tabela is None:
        raise ValueError(
            f"Cultura '{cultura}' não tem tabela de NPK conferida contra o Boletim 100 "
            f"nesta versão do plugin. Culturas disponíveis: {sorted(TABELAS_NPK_B100)}"
        )

    if unidade_K == 'mg/dm3':
        K_mmolc = K_valor / 39.1
    elif unidade_K == 'mmolc/dm3':
        K_mmolc = K_valor
    else:
        raise ValueError("unidade_K deve ser 'mg/dm3' ou 'mmolc/dm3'")

    if cultura == 'Café (formação)' and not 0 <= produtividade <= 3:
        raise ValueError("Café (formação): informe a idade da lavoura entre 0 e 3 anos; "
                         "a partir do 3º ano use 'Café' (em produção).")
    classe_prod = _classificar_produtividade(produtividade, _FAIXAS_PRODUTIVIDADE[cultura])
    classe_P = _classificar_teor_tabela(P_mgdm3, _FAIXAS_P[cultura])
    classe_K = _classificar_teor_tabela(K_mmolc, _FAIXAS_K[cultura])

    n_faixa = tabela.get('N_faixa')
    n_fixo = tabela.get('N_fixo')

    if n_faixa is not None:
        n_min, n_max = n_faixa
    elif n_fixo is not None:
        n_min = n_max = n_fixo
    elif 'N_por_foliar' in tabela and normalizar_classe_n_foliar(n_foliar) is not None:
        n_min = n_max = tabela['N_por_foliar'][classe_prod][normalizar_classe_n_foliar(n_foliar)]
    elif 'N_por_produtividade' in tabela:
        n_min = n_max = tabela['N_por_produtividade'][classe_prod]
    elif 'N_por_resposta' in tabela and resposta_n is not None:
        n_min = n_max = tabela['N_por_resposta'][classe_prod][_normalizar_resposta_n(resposta_n)]
    else:
        n_min = n_max = None

    p2o5 = tabela['P2O5'][classe_prod][classe_P]
    k2o = tabela['K2O'][classe_prod][classe_K]

    # Notas de rodapé do Boletim 100 (2022) para teores muito altos:
    #   Café (Tabela 5, nota 2, p. 170): P > 80 ou K > 6,0 -> não aplicar.
    #   Soja (p. 212): P > 80 -> somente 20 kg/ha de P2O5 (arranque);
    #                  K > 6,0 -> adubação potássica pode ser suprimida.
    #   Milho (Tabela 1, notas 3 e 5, p. 202): P > 80 -> 20 a 40 kg/ha de
    #                  P2O5 de arranque (usado o limite inferior, 20);
    #                  K > 6,0 -> adubação potássica pode ser suprimida.
    #   Cana-planta (Tabela 3, nota 3, p. 184): K > 6,0 -> dispensável.
    if cultura == 'Café':
        if P_mgdm3 > 80:
            p2o5 = 0
        if K_mmolc > 6.0:
            k2o = 0
    elif cultura in ('Soja', 'Milho', 'Milho (silagem)'):
        if P_mgdm3 > 80:
            p2o5 = 20
        if K_mmolc > 6.0:
            k2o = 0
    elif cultura == 'Cana-de-Açúcar':
        # Tabela 3, nota 2 (p. 184): com P < 7 mg/dm³ faz-se a fosfatagem
        # (ver fosfatagem_boletim100) e completa-se o sulco com 150 kg/ha
        # de P2O5, independentemente da produtividade esperada.
        if P_mgdm3 < 7:
            p2o5 = 150
        if K_mmolc > 6.0:
            k2o = 0
    elif cultura == 'Cana-de-Açúcar (soca)':
        # Tabela 5, nota 3 (p. 186): não aplicar K com teor > 6,0 mmolc/dm³.
        if K_mmolc > 6.0:
            k2o = 0
    return n_min, n_max, p2o5, k2o


def recomendar_npk_milho_boletim100(P_mgdm3, K_valor, produtividade_tha, unidade_K='mg/dm3'):
    """Mantido por compatibilidade — equivale a recomendar_npk_boletim100('Milho', ...) sem o N."""
    _, _, p2o5, k2o = recomendar_npk_boletim100('Milho', P_mgdm3, K_valor, produtividade_tha, unidade_K)
    return p2o5, k2o


# ============================================================================
# Indicação de calagem — Boletim 100 (2022). Dados conferidos diretamente
# contra o PDF oficial (ver RECLASSIFICAÇÃO.pdf / "corretivo do solo para
# entendimento da ia.pdf" do projeto).
#
# Diferente de necessidade_calagem() (que calcula a DOSE contínua, em
# t/ha), estas duas funções classificam o CRITÉRIO em si — "o alvo de V%
# foi atingido ou não" — num código 1/2. O Boletim 100 não define classes
# de necessidade "baixa/média/alta"; só define se o critério de cada
# camada foi atingido. Por isso a saída chama-se "indicação", não "dose".
# ============================================================================

def classificar_indicacao_calagem_superficial(V_atual, V_desejado):
    """
    Indicação de calagem pela camada SUPERFICIAL (arável) — critério
    geral do Boletim 100 (2022), comum às quatro culturas do plugin
    (Soja, Cana-de-Açúcar, Milho, Café): meta de V% (70% para as
    quatro — ver V_DESEJADO_POR_CULTURA em calculadora_agronomica.py).

    Convenção do boletim: mínimo <= valor < máximo.
    Retorna 1 (V% atingiu ou superou a meta) ou 2 (V% abaixo da meta;
    calcular necessidade de calagem pela fórmula de Quaggio).
    """
    return 2 if V_atual < V_desejado else 1


def classificar_indicacao_calagem_subsuperficial(cultura, V_sub, m_sub=None):
    """
    Indicação de correção SUBSUPERFICIAL de calagem — critério
    específico de cada capítulo do Boletim 100 (2022); camada e limiar
    diferentes por cultura:

      Soja (20-40 cm, meta 40% de V — p. 210):
          1 = V% >= 40 (meta subsuperficial atingida)
          2 = V% < 40 (avaliar correção subsuperficial)
      Café (20-40 cm, gatilho do acréscimo de 50% na dose — p. 169):
          1 = V% >= 25 (não aciona o acréscimo)
          2 = V% < 25 (aciona o acréscimo de 50% na dose da camada arável)
      Cana-de-Açúcar (25-50 cm — p. 180): combina V% (meta 50%) e m%
      (saturação por alumínio, limite 30%) — exige 'm_sub':
          2 = V% < 50 OU m% > 30 (pelo menos um critério indica correção)
          1 = V% >= 50 E m% <= 30 (os dois critérios atendidos)

    Milho: o capítulo específico não traz um critério subsuperficial
    equivalente para montar uma tabela própria — levanta ValueError em
    vez de reaproveitar o critério de outra cultura (o próprio material
    de referência do projeto avisa: "não devemos copiar automaticamente
    o critério da cana ou do café").

    Retorna 1 ou 2 (código de indicação — não é dose).
    """
    if cultura == 'Soja':
        return 2 if V_sub < 40 else 1
    if cultura == 'Café':
        return 2 if V_sub < 25 else 1
    if cultura == 'Cana-de-Açúcar':
        if m_sub is None:
            raise ValueError(
                "Indicação subsuperficial de calagem da Cana-de-Açúcar exige também 'm%' "
                "(saturação por alumínio) da camada de 25-50 cm, além de V%."
            )
        codigo_V = 2 if V_sub < 50 else 1
        codigo_m = 2 if m_sub > 30 else 1
        return 2 if (codigo_V == 2 or codigo_m == 2) else 1
    if cultura == 'Milho':
        raise ValueError(
            "O Boletim 100 não traz um critério de indicação subsuperficial de calagem "
            "para Milho — não deve ser aproximado pelo critério de outra cultura."
        )
    raise ValueError(f"Cultura '{cultura}' não reconhecida para indicação subsuperficial de calagem.")


def classificar_indicacao_gessagem(cultura, V_sub, m_sub=None, ca_sub_cmolc=None, al_sub_cmolc=None):
    """
    Indicação de GESSAGEM a partir da análise da camada subsuperficial.
    Responde se o gesso é indicado (não calcula a dose).

      Cana-de-Açúcar — Boletim 100 (2022), capítulo da cana, amostra de
      25-50 cm: gessagem necessária quando V% < 40 OU m% > 30.

      Café — Boletim 100 (2022), capítulo do café, amostra de 20-40 cm:
      aplicar gesso quando V% < 25 OU m% > 50.

      Soja e Milho — o Boletim 100 não traz critério de gessagem para
      grãos; usa-se Vitti et al. (2008), amostra de 20-40 cm: resposta
      provável quando V% < 35, OU Ca < 0,5 cmolc/dm³, OU Al > 0,5
      cmolc/dm³, OU m% > 20 (Sousa et al., 1992, citados por Vitti et
      al., 2008).

    Cada critério só é avaliado quando o dado existe (m% e Al dependem do
    campo de Al). Retorna 2 = gessagem indicada; 1 = não indicada.
    """
    v = float(V_sub)
    if cultura == 'Cana-de-Açúcar':
        criterios = [v < 40]
        if m_sub is not None:
            criterios.append(float(m_sub) > 30)
    elif cultura == 'Café':
        criterios = [v < 25]
        if m_sub is not None:
            criterios.append(float(m_sub) > 50)
    elif cultura in ('Soja', 'Milho'):
        criterios = [v < 35]
        if ca_sub_cmolc is not None:
            criterios.append(float(ca_sub_cmolc) < 0.5)
        if al_sub_cmolc is not None:
            criterios.append(float(al_sub_cmolc) > 0.5)
        if m_sub is not None:
            criterios.append(float(m_sub) > 20)
    else:
        raise ValueError(f"Cultura '{cultura}' sem critério de indicação de gessagem.")
    return 2 if any(criterios) else 1
