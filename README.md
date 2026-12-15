# Mapeador de Corretivos

Plugin para o QGIS que transforma análises de solo georreferenciadas em mapas de fertilidade classificados e em mapas de dose de calcário, gesso e NPK.

*QGIS plugin that turns georeferenced soil analysis data into classified soil fertility maps and lime, gypsum and NPK rate maps, following Brazilian guidelines. The interface is in Portuguese.*

> **Versão experimental.** Os resultados apoiam, mas não substituem, a recomendação de um engenheiro agrônomo.

## O que o plugin faz

- **Interpolação** por IDW e krigagem ordinária, com recorte pelo limite da área.
- **Ajuste automático** do semivariograma e da potência do IDW por validação cruzada *leave-one-out*.
- **Classificação da fertilidade** segundo o Boletim 100 (IAC, 2022) para soja, milho, café e cana-de-açúcar, sem digitar os limites das classes à mão.
- **Cálculo de H+Al** pela CTC e soma de bases.
- **Processamento em lote** de calagem, gessagem e adubação NPK, gravado em uma cópia da camada. Os dados originais não são alterados.
- **Relatórios em PDF** dos mapas classificados.

## Requisitos

- QGIS 3.40 ou superior, da linha 3.x. Ainda não é compatível com o QGIS 4.
- NumPy e GDAL, que já acompanham o QGIS.

### Recomendado: threadpoolctl

Esta biblioteca deixa a krigagem mais rápida. Ela é opcional: sem ela, o plugin funciona normalmente, só que mais devagar.

Para instalar no Windows, feche o QGIS, abra o **OSGeo4W Shell** (no menu Iniciar) e execute:

```
python -m pip install threadpoolctl
```

Depois, abra o QGIS de novo.

## Instalação

1. Baixe o arquivo `.zip` do plugin.
2. No QGIS, abra **Complementos → Gerenciar e Instalar Complementos → Instalar a partir do ZIP**.
3. Selecione o arquivo e clique em **Instalar complemento**.

## Como usar

Você precisa de uma camada de **pontos** com os resultados da análise de solo e de uma camada de **polígono** com o limite da área. As duas devem estar em um sistema de coordenadas projetado, em metros (por exemplo, SIRGAS 2000 / UTM).

1. **Aba 1 – Interpolação.** Escolha as camadas e o atributo, clique em *Ajustar Parametros* e execute o IDW ou a krigagem.
2. **Aba 2 – Classificação.** Escolha o boletim, a cultura e o nutriente e gere o raster classificado. Esta aba também calcula H+Al e gera o relatório em PDF.
3. **Aba 3 – Processamento em lote.** Associe os campos da camada e calcule calagem, gessagem e NPK em cada ponto. Para obter o mapa de dose, interpole o resultado na Aba 1.

### Atenção às unidades

O resultado depende da unidade informada. Confira se os dados estão em mg/dm³, mmolc/dm³ ou cmolc/dm³ antes de calcular: uma escolha errada pode multiplicar a dose por dez.

## Limitações

- Os limites do Boletim 100 foram definidos para o estado de São Paulo e para métodos de laboratório específicos, como a resina trocadora de íons para P e K. Verifique se eles se aplicam à sua região e ao seu laudo.
- A recomendação de NPK e a opção Boletim Cerrado estão implementadas, mas ainda não passaram por conferência independente.
- As fórmulas foram conferidas por cálculo, e não por experimentos de campo.

## Referências

- CANTARELLA, H. et al. (ed.). **Boletim 100**: recomendações de adubação e calagem para o estado de São Paulo. 3. ed. Campinas: Instituto Agronômico, 2022.
- SOUSA, D. M. G. de; LOBATO, E. (ed.). **Cerrado**: correção do solo e adubação. 2. ed. Brasília, DF: Embrapa, 2004.
- VITTI, G. C. et al. **Uso do gesso em sistemas de produção agrícola**. Piracicaba: GAPE, 2008.
- PEREIRA, G. W. et al. Smart-Map: an open-source QGIS plugin for digital mapping using machine learning techniques and ordinary kriging. **Agronomy**, v. 12, n. 6, 1350, 2022.

## Créditos

Desenvolvido por **João Frederico Martineli Dalmaso** como Trabalho de Conclusão de Curso em Agronomia nas Faculdades Associadas de Uberaba (FAZU), 2026.
Orientador: Prof. Me. Matheus Alves. Coorientador: Prof. Me. Janderson Ferreira Cardoso.

A krigagem ordinária foi adaptada do plugin [Smart-Map](https://github.com/gustavowillam/SmartMapPlugin), de Gustavo Willam Pereira e colaboradores.

## Licença

GNU General Public License, versão 3. Veja o arquivo [LICENSE](LICENSE).
