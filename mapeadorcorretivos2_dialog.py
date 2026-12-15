# -*- coding: utf-8 -*-
import os
from qgis.PyQt import uic, QtWidgets
from qgis.core import QgsProject, QgsProcessingFeedback, QgsRasterLayer, QgsVectorLayer
import processing
from qgis.core import QgsProcessingFeatureSourceDefinition
from qgis.core import QgsWkbTypes
from qgis.core import QgsMessageLog, Qgis
from .interpretador_amostragem import interpretar_atributos


FORM_CLASS, _ = uic.loadUiType(os.path.join(
    os.path.dirname(__file__), 'mapeadorcorretivos2_dialog_base.ui'))


class mapeadorcorretivos2Dialog(QtWidgets.QDialog, FORM_CLASS):
    # Intervalo permitido para "Tamanho do pixel da grade" (Krigagem e IDW).
    # Configurado em código (não no .ui) para garantir que o usuário nunca
    # consiga enviar 0 (ou um valor absurdamente grande) para os algoritmos
    # de interpolação, mesmo que a caixa de texto mostre 0 por padrão.
    CELL_SIZE_MIN = 10.0
    CELL_SIZE_MAX = 100.0

    def __init__(self, iface, parent=None):
        super(mapeadorcorretivos2Dialog, self).__init__(parent)
        self.iface = iface
        self.setupUi(self)
        self._ultima_classificacao = None

        # Trava o intervalo de "Tamanho do pixel" nos dois spinboxes (Krigagem e IDW).
        # setMinimum/setMaximum já ajustam automaticamente o valor atual do
        # widget se ele estiver fora do novo intervalo (ex.: 0 -> vira 10).
        for spin in (self.spinBox_cellsize, self.spinBox_cellsize_2):
            spin.setMinimum(self.CELL_SIZE_MIN)
            spin.setMaximum(self.CELL_SIZE_MAX)
            if spin.value() < self.CELL_SIZE_MIN:
                spin.setValue(self.CELL_SIZE_MIN)

        self.btn_execute_idw.clicked.connect(self.interpolar_idw)
        self.btn_execute_kriging.clicked.connect(self.run_kriging)
        self.populate_layer_comboboxes()
        self.comboBox_layer_points.currentIndexChanged.connect(self.update_src_label)
        # Listas de camadas atualizadas sozinhas quando uma camada entra, sai
        # ou é renomeada no projeto, e pelo botão pushButton_atualizar.
        self._ligar_atualizacao_automatica()
        self.comboBox_layer_points.currentIndexChanged.connect(self.refresh_campos_interpolacao)

        # Aba 2 — Calculadora Agronômica
        self.setup_calculadora_agronomica()
        self.populate_classificacao_comboboxes()
        self.comboCamadaEntrada.currentIndexChanged.connect(self.popular_campo_ctc_classificacao)
        self.comboCamadaEntrada.currentIndexChanged.connect(self.popular_campo_valor_classificacao)
        self.comboCamadaEntrada.currentIndexChanged.connect(self._sugerir_nutriente_pela_camada)

        # Aba 3 — Processamento em Lote (Calagem)
        self.pushButton_calagem_lote.clicked.connect(self.calcular_calagem_lote)
        self.comboBox_layer_calagem.currentIndexChanged.connect(self.popular_campos_calagem_lote)
        self.doubleSpinBox_Vdesejado_lote.setMaximum(100.0)
        if self.doubleSpinBox_Vdesejado_lote.value() <= 0:
            self.doubleSpinBox_Vdesejado_lote.setValue(70.0)
        self.populate_calagem_lote_comboboxes()

        # Widget opcional: auto-preenche V% desejado por cultura
        # (Boletim 100, 2022 — ver V_DESEJADO_POR_CULTURA).
        if hasattr(self, 'comboBox_cultura_vdesejado'):
            from .calculadora_agronomica import V_DESEJADO_POR_CULTURA
            self.comboBox_cultura_vdesejado.clear()
            self.comboBox_cultura_vdesejado.addItem("(nenhuma — definir manualmente)")
            # Somente as culturas contempladas no trabalho (Boletim 100).
            self.comboBox_cultura_vdesejado.addItems(
                [c for c in ('Café', 'Cana-de-Açúcar', 'Milho', 'Soja') if c in V_DESEJADO_POR_CULTURA]
            )
            self.comboBox_cultura_vdesejado.currentIndexChanged.connect(self.atualizar_vdesejado_por_cultura)

        # Aba 3 — Processamento em Lote (NPK, Milho/Soja/Cana/Café) —
        # widgets opcionais: só ativa se groupBox_npk_lote já tiver
        # sido adicionado no .ui.
        if hasattr(self, 'pushButton_npk_lote'):
            self.pushButton_npk_lote.clicked.connect(self.calcular_npk_lote)
            self.comboBox_layer_npk_lote.currentIndexChanged.connect(self.popular_campos_npk_lote)
            # Máximo alto o suficiente pra cobrir a escala do Café (kg/ha
            # de café beneficiado, até >4800) — bem diferente da escala de
            # Milho/Soja (t/ha de grãos) ou Cana (t/ha de colmos).
            self.doubleSpinBox_produtividade_npk.setMaximum(10000.0)
            if self.doubleSpinBox_produtividade_npk.value() <= 0:
                self.doubleSpinBox_produtividade_npk.setValue(8.0)
            self.populate_npk_lote_comboboxes()
            combo_cult_npk = getattr(self, 'comboBox_cultura_npk', None)
            if combo_cult_npk is not None:
                combo_cult_npk.currentTextChanged.connect(self.atualizar_rotulo_produtividade_npk)
                self.atualizar_rotulo_produtividade_npk()
            self.popular_fontes_npk()

        if hasattr(self, 'comboBox_metodo_gesso_lote'):
            textos_ng = (
                "Boletim 100 – Argila (g/kg) × 6",
                "Sousa e Lobato (2004)",
                "Vitti et al. (2008)",
            )
            for indice, texto_ng in enumerate(textos_ng):
                if indice < self.comboBox_metodo_gesso_lote.count():
                    self.comboBox_metodo_gesso_lote.setItemText(indice, texto_ng)
            self.comboBox_metodo_gesso_lote.setToolTip(
                "1: Boletim 100 — NG(kg/ha)=Argila(g/kg)×6 (cana: amostra 25–50 cm; forrageiras: 20–40 cm) | "
                "2: Sousa e Lobato (2004) — NG(kg/ha)=50×Argila(%) anuais ou 75×Argila(%) perenes | "
                "3: Vitti et al. (2008) — NG(t/ha)=((50−V1)×CTC)/50, CTC em cmolc/dm³, V1 e CTC da camada de 20–40 cm"
            )
            self.comboBox_metodo_gesso_lote.currentIndexChanged.connect(
                self.atualizar_controles_gesso_lote
            )
            self.atualizar_controles_gesso_lote()

        combo_tipo_gesso = getattr(self, 'comboBox_tipocultura_gesso_lote', None)
        if combo_tipo_gesso is not None:
            combo_tipo_gesso.setToolTip(
                "Usado no método Sousa e Lobato (2004): Anual = 50 × Argila (%) e "
                "Perene = 75 × Argila (%), em kg/ha. Os outros métodos não usam este campo."
            )
        combo_al_gesso = getattr(self, 'comboBox_campo_Al_calagem', None)
        if combo_al_gesso is not None:
            combo_al_gesso.setToolTip(
                "Campo opcional de Al (cmolc/dm³). Quando selecionado, o plugin calcula "
                "m% como diagnóstico complementar; Al não altera as três fórmulas de NG."
            )

        # Aba 2 — Cálculo de H+Al (CTC − SB) e conversão de unidades —
        # widgets do groupBox_hal.
        if hasattr(self, 'pushButton_calcular_hal'):
            self.pushButton_calcular_hal.clicked.connect(self.calcular_hal)
            self.comboBox_layer_hal.currentIndexChanged.connect(self.popular_campos_hal)
            self.comboBox_unidade_hal.setToolTip(
                "Unidade de origem de Ca, Mg, K, Al e CTC na camada. Laudos no padrão "
                "do Boletim 100 (IAC) usam mmolc/dm³."
            )
            self.populate_hal_comboboxes()

        # Aba 3 — Limpar Campos de Teste — widget opcional.
        if hasattr(self, 'pushButton_limpar_campos'):
            self.pushButton_limpar_campos.clicked.connect(self.limpar_campos_teste)
            self.populate_limpar_campos_combobox()

        # Aba 1 — limites dos parâmetros da krigagem. O patamar e o efeito
        # pepita podem passar de 100 (ex.: V% tem patamar ~150) e o alcance
        # pode passar de 2.000 m; os limites do .ui impediam esses valores.
        for nome_spin, maximo, casas in (('spinBox_nugget', 1e6, 4), ('spinBox_sill', 1e6, 4),
                                         ('spinBox_range', 1e6, 1), ('spinBox_radius', 1e6, 0)):
            spin = getattr(self, nome_spin, None)
            if spin is not None:
                if hasattr(spin, 'setDecimals'):
                    spin.setDecimals(casas)
                    spin.setMaximum(float(maximo))
                else:
                    spin.setMaximum(int(maximo))  # QSpinBox só aceita inteiro
        if hasattr(self, 'spinBox_radius'):
            self.spinBox_radius.setToolTip(
                "Distância máxima dos vizinhos usados em cada pixel. 0 = sem limite "
                "(usa só o número de vizinhos). Pixels sem pelo menos 3 vizinhos dentro "
                "do raio ficam sem valor."
            )

        # Aba 1 — ajuste automático do semivariograma + validação cruzada (widget opcional).
        if hasattr(self, 'pushButton_ajustar_parametros'):
            self.pushButton_ajustar_parametros.clicked.connect(self.ajustar_parametros_interpolacao)

        # PRNT do calcário no processamento em lote (widget opcional).
        spin_prnt = getattr(self, 'doubleSpinBox_PRNT_calagem', None)
        if spin_prnt is not None:
            spin_prnt.setRange(1.0, 200.0)
            if spin_prnt.value() <= 1.0:
                spin_prnt.setValue(80.0)

    def populate_layer_comboboxes(self):
        # Guarda a seleção atual (e a do projeto) para restaurar depois de
        # recarregar a lista — antes, a área voltava para o 1º polígono.
        projeto = QgsProject.instance()
        id_pontos = self.comboBox_layer_points.currentData()
        id_area = self.comboBox_layer_area.currentData() or projeto.readEntry('mapeadorcorretivos2', 'area_id', '')[0]
        self.comboBox_layer_points.clear()
        self.comboBox_layer_area.clear()
        self.comboBox_field_z.clear()
        self.comboBox_field_z_2.clear()

        campos_ordenados = []

        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsVectorLayer):
                if layer.geometryType() == QgsWkbTypes.PointGeometry:
                    self.comboBox_layer_points.addItem(layer.name(), layer.id())

                    campos = interpretar_atributos(layer)
                    campos_ordenados = sorted(set(campos))
                    self.comboBox_field_z.addItems(campos_ordenados)
                    self.comboBox_field_z_2.addItems(campos_ordenados)

                elif layer.geometryType() == QgsWkbTypes.PolygonGeometry:
                    # Camadas classificadas pelo plugin não servem de máscara.
                    if (layer.customProperty('mapeadorcorretivos2/nutriente')
                            or layer.name().endswith('_RecorteClassificado')):
                        continue
                    self.comboBox_layer_area.addItem(layer.name(), layer.id())

        for combo, lid in ((self.comboBox_layer_points, id_pontos), (self.comboBox_layer_area, id_area)):
            i = combo.findData(lid) if lid else -1
            if i >= 0:
                combo.setCurrentIndex(i)
        if not getattr(self, '_area_conectada', False):
            self.comboBox_layer_area.currentIndexChanged.connect(self._lembrar_area)
            self._area_conectada = True

        if campos_ordenados:
            QgsMessageLog.logMessage(f"Campos carregados: {campos_ordenados}", "MapeadorCorretivos", Qgis.Info)
        else:
            QgsMessageLog.logMessage("Nenhum campo numérico foi carregado para a interpolação.", "MapeadorCorretivos", Qgis.Warning)

    def _lembrar_area(self, *args):
        """Grava no projeto a área escolhida na Aba 1 (restaurada ao recarregar)."""
        lid = self.comboBox_layer_area.currentData()
        if lid:
            QgsProject.instance().writeEntry('mapeadorcorretivos2', 'area_id', lid)

    def _gravar_info_interpolacao(self, layer, info):
        """
        Grava no raster interpolado o método, os parâmetros, o campo e a camada
        de pontos (propriedade 'mapeadorcorretivos2/interp'), mais a mensagem
        do ajuste automático se ela for do mesmo campo e da mesma camada. O
        relatório de validação cruzada lê daqui.
        """
        import json
        from datetime import datetime
        info = dict(info, data=datetime.now().strftime('%d/%m/%Y %H:%M'))
        ult = getattr(self, '_ultima_validacao', None) or {}
        if ult.get('campo') == info.get('campo') and ult.get('pontos_id') == info.get('pontos_id'):
            info['validacao_msg'] = ult.get('msg', '')
        try:
            layer.setCustomProperty('mapeadorcorretivos2/interp', json.dumps(info, ensure_ascii=False))
        except Exception as exc:
            self.log_message(f"[AVISO] Parâmetros da interpolação não gravados: {exc}")

    def _executar_sem_clique_duplo(self, funcao, mensagem):
        """
        Roda uma interpolação com os botões de executar desativados e o cursor
        de espera, para que um clique a mais não dispare outra execução nem
        derrube o QGIS enquanto a conta roda.
        """
        from qgis.PyQt.QtWidgets import QApplication
        from qgis.PyQt.QtCore import Qt
        if getattr(self, '_interpolando', False):
            return None
        self._interpolando = True
        botoes = [getattr(self, n, None) for n in ('btn_execute_kriging', 'btn_execute_idw',
                                                  'pushButton_ajustar_parametros')]
        botoes = [b for b in botoes if b is not None and b.isEnabled()]
        for b in botoes:
            b.setEnabled(False)
        self.iface.messageBar().pushInfo("mapeadorcorretivos2", mensagem)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            return funcao()
        finally:
            QApplication.restoreOverrideCursor()
            for b in botoes:
                b.setEnabled(True)
            self._interpolando = False

    def interpolar_idw(self, *args):
        return self._executar_sem_clique_duplo(self._interpolar_idw, "Interpolando por IDW...")

    def run_kriging(self, *args):
        return self._executar_sem_clique_duplo(self._run_kriging, "Interpolando por krigagem...")

    def _interpolar_idw(self):
        import tempfile
        import os
        import numpy as np
        from qgis.core import QgsProject, QgsMessageLog, Qgis
        from .interpoladores_numpy import executar_idw_numpy
        from .interpretador_amostragem import interpretar_atributos

        nome_pontos = self.comboBox_layer_points.currentText()
        nome_area = self.comboBox_layer_area.currentText()
        campo = self.comboBox_field_z_2.currentText()

        if not nome_pontos or not nome_area or not campo:
            QgsMessageLog.logMessage("Selecione pontos, área e campo.", "MapeadorCorretivos", Qgis.Warning)
            return

        pontos_layer = QgsProject.instance().mapLayersByName(nome_pontos)[0]
        area_layer = QgsProject.instance().mapLayersByName(nome_area)[0]

        campos_validos = interpretar_atributos(pontos_layer)
        if campo not in campos_validos:
            QgsMessageLog.logMessage(f"Campo '{campo}' não é válido para interpolação.", "MapeadorCorretivos", Qgis.Critical)
            return

        dados = []
        ignorados = 0
        for f in pontos_layer.getFeatures():
            geom = f.geometry()
            raw_val = f[campo]
            if not geom or geom.isEmpty() or raw_val is None:
                continue
            try:
                val = float(raw_val)
                pt = geom.asPoint()
                dados.append((pt.x(), pt.y(), val))
            except Exception:
                ignorados += 1
                continue

        if ignorados:
            QgsMessageLog.logMessage(f"{ignorados} ponto(s) sem valor numérico válido em '{campo}' ignorado(s) na interpolação.", "MapeadorCorretivos", Qgis.Warning)

        if not dados:
            QgsMessageLog.logMessage("Nenhum valor válido encontrado para interpolação.", "MapeadorCorretivos", Qgis.Critical)
            return

        erro_src, avisos_src = self._verificar_src(pontos_layer, area_layer)
        if erro_src:
            self.iface.messageBar().pushCritical("Sistema de coordenadas", erro_src)
            return
        for av in avisos_src:
            if 'geográficas' not in av:
                self.iface.messageBar().pushWarning("Sistema de coordenadas", av)
                QgsMessageLog.logMessage(av, "MapeadorCorretivos", Qgis.Warning)

        if area_layer.crs().isGeographic():
            self.iface.messageBar().pushWarning(
                "Aviso",
                "A camada de área está em um CRS geográfico (graus). "
                "'Tamanho do pixel' e 'Potência' serão interpretados em GRAUS, não em metros. "
                "Considere reprojetar a camada para um CRS métrico antes de interpolar."
            )

        extent = area_layer.extent()
        if area_layer.featureCount() == 0 or extent.isNull() or extent.isEmpty():
            self.iface.messageBar().pushCritical(
                "Erro",
                "A camada de área selecionada está vazia ou sem geometria válida. "
                "Selecione uma camada de polígono com pelo menos uma feição válida."
            )
            return

        extent_tuple = (extent.xMinimum(), extent.xMaximum(), extent.yMinimum(), extent.yMaximum())
        crs = area_layer.crs().authid()

        # Nome de arquivo único a cada execução: um nome fixo (ex.: sempre
        # "idw_numpy_P.tif") colide com o raster gerado numa execução
        # anterior, que pode continuar aberto/travado pelo QGIS (comum no
        # Windows) — o GDAL falha ao tentar apagar/sobrescrever esse
        # arquivo travado ("Permission denied").
        campo_seguro = "".join(c if c.isalnum() else "_" for c in campo)
        fd, path_saida = tempfile.mkstemp(suffix=".tif", prefix=f"idw_numpy_{campo_seguro}_")
        os.close(fd)  # libera o handle imediatamente; o GDAL vai sobrescrever este arquivo com o raster real

        # 'pixel_size' já vem garantidamente dentro de [CELL_SIZE_MIN, CELL_SIZE_MAX]
        # porque o próprio spinBox_cellsize_2 foi travado nesse intervalo no __init__.
        pixel_size = self.spinBox_cellsize_2.value()
        power = self.spinBox_power.value()
        if power <= 0:
            power = 2.0

        try:
            raster_path = executar_idw_numpy(
                np.array(dados),
                campo,
                extent_tuple,
                pixel_size=pixel_size,
                crs=crs,
                power=power,
                output_path=path_saida
            )
        except (ValueError, IOError) as e:
            self.iface.messageBar().pushCritical("Erro ao executar IDW", str(e))
            QgsMessageLog.logMessage(f"[DEBUG] Erro no IDW: {e}", "MapeadorCorretivos", Qgis.Critical)
            return

        from qgis.core import QgsRasterLayer
        layer = QgsRasterLayer(raster_path, f"IDW_{campo}")
        if not layer.isValid():
            QgsMessageLog.logMessage("Falha ao carregar o raster.", "MapeadorCorretivos", Qgis.Critical)
            return

        # Recorta o raster de saída pelo contorno real da camada de Área
        # (a mesma usada como extensão da interpolação) — sem isso, o
        # raster cobre o retângulo inteiro da extensão, não o talhão.
        try:
            recortado = self._clipar_raster_por_mascara(layer, area_layer)
            if recortado is not None:
                layer = recortado
                layer.setName(f"IDW_{campo}")
            else:
                self.iface.messageBar().pushWarning(
                    "Recorte não aplicado",
                    "A camada de 'Área' não é um polígono válido; o raster de IDW ficou sem "
                    "recorte (cobre o retângulo inteiro da extensão da interpolação)."
                )
        except Exception as exc:
            self.iface.messageBar().pushWarning(
                "Recorte não aplicado", f"Falha em 'Recortar raster pela camada de máscara': {exc}"
            )

        self._gravar_info_interpolacao(layer, {
            'metodo': 'idw', 'campo': campo, 'potencia': float(power), 'pixel': float(pixel_size),
            'pontos_id': pontos_layer.id(), 'pontos_nome': pontos_layer.name(), 'n_pontos': len(dados),
            'area_nome': area_layer.name(),
        })
        self._aplicar_estilo_por_campo(layer, campo)
        QgsProject.instance().addMapLayer(layer)
        QgsMessageLog.logMessage(f"Raster '{campo}' gerado com sucesso.", "MapeadorCorretivos", Qgis.Success)

    def _run_kriging(self):
        self.log_message("Executando krigagem...")

        layer_id = self.comboBox_layer_points.currentData()
        layer_points = QgsProject.instance().mapLayer(layer_id)
        area_id = self.comboBox_layer_area.currentData()
        layer_area = QgsProject.instance().mapLayer(area_id)
        z_field = self.comboBox_field_z.currentText()
        modelo_index = self.comboBox_modelo.currentIndex()

        if not layer_points or not layer_area or not z_field:
            self.iface.messageBar().pushCritical("Erro", "Todas as camadas e o campo Z devem ser selecionados.")
            return

        erro_src, avisos_src = self._verificar_src(layer_points, layer_area)
        if erro_src:
            self.iface.messageBar().pushCritical("Sistema de coordenadas", erro_src)
            return
        for av in avisos_src:
            if 'geográficas' not in av:
                self.iface.messageBar().pushWarning("Sistema de coordenadas", av)
                self.log_message(av)

        if layer_points.crs().isGeographic():
            self.iface.messageBar().pushWarning(
                "Aviso",
                "A camada de pontos está em um CRS geográfico (graus). 'Tamanho do pixel', "
                "'Range' e 'Raio de busca' serão interpretados em GRAUS, não em metros. "
                "Considere reprojetar a camada para um CRS métrico antes de interpolar."
            )

        # 'cell_size' já vem garantidamente dentro de [CELL_SIZE_MIN, CELL_SIZE_MAX]
        # porque o próprio spinBox_cellsize foi travado nesse intervalo no __init__.
        cell_size = self.spinBox_cellsize.value()

        params = {
            'INPUT': layer_points,
            'Z_FIELD': z_field,
            'AREA_LAYER': layer_area,
            'NUGGET': self.spinBox_nugget.value(),
            'RANGE': self.spinBox_range.value(),
            'SILL': self.spinBox_sill.value(),
            'CELL_SIZE': cell_size,
            'N_CLOSEST': self.spinBox_neighbors.value(),
            'RADIUS': self.spinBox_radius.value(),
            'MODEL': modelo_index,
            'OUTPUT': 'TEMPORARY_OUTPUT'
        }

        try:
            result = processing.run("mapeadorcorretivos2:kriging_smartmap", params)
            if not result or 'OUTPUT' not in result:
                raise RuntimeError("Resultado inválido do processamento.")

            output_raster = result['OUTPUT']
            self.log_message(f"Arquivo raster criado com sucesso: {output_raster}")

            from qgis.core import QgsRasterLayer
            layer_saida = QgsRasterLayer(output_raster, f"Krigagem_{z_field}")
            if not layer_saida.isValid():
                raise RuntimeError("Falha ao carregar o raster gerado pela krigagem.")

            # Recorta o raster de saída pelo contorno real da camada de
            # Área — sem isso, o raster cobre o retângulo inteiro da
            # extensão, não o talhão.
            try:
                recortado = self._clipar_raster_por_mascara(layer_saida, layer_area)
                if recortado is not None:
                    layer_saida = recortado
                    layer_saida.setName(f"Krigagem_{z_field}")
                else:
                    self.iface.messageBar().pushWarning(
                        "Recorte não aplicado",
                        "A camada de 'Área' não é um polígono válido; o raster de krigagem "
                        "ficou sem recorte (cobre o retângulo inteiro da extensão)."
                    )
            except Exception as exc:
                self.iface.messageBar().pushWarning(
                    "Recorte não aplicado", f"Falha em 'Recortar raster pela camada de máscara': {exc}"
                )

            modelos = ["linear", "linear-sill", "gaussian", "spherical", "exponential"]
            self._gravar_info_interpolacao(layer_saida, {
                'metodo': 'krigagem', 'campo': z_field,
                'modelo': modelos[modelo_index] if 0 <= modelo_index < len(modelos) else self.comboBox_modelo.currentText(),
                'pepita': params['NUGGET'], 'alcance': params['RANGE'], 'patamar': params['SILL'],
                'vizinhos': params['N_CLOSEST'], 'raio': params['RADIUS'], 'pixel': cell_size,
                'pontos_id': layer_points.id(), 'pontos_nome': layer_points.name(),
                'n_pontos': layer_points.featureCount(), 'area_nome': layer_area.name(),
            })
            self._aplicar_estilo_por_campo(layer_saida, z_field)
            QgsProject.instance().addMapLayer(layer_saida)
        except Exception as e:
            self.iface.messageBar().pushCritical("Erro ao executar krigagem", str(e))
            self.log_message(f"[DEBUG] Erro no processamento: {e}")

    def log_message(self, message):
        QgsMessageLog.logMessage(message, 'mapeadorcorretivos2', Qgis.Info)

    def _criar_qgsfield(self, nome, tipo_qvariant):
        """
        Cria um QgsField usando QMetaType.Type, a API atual do QGIS
        (recomendada desde a 3.38) — evita o aviso de depreciação de
        QgsField(nome, QVariant.Tipo). Se QMetaType não estiver
        disponível (QGIS bem mais antigo), cai de volta no construtor
        antigo baseado em QVariant.

        'tipo_qvariant' é um valor de QVariant.Type (ex.: QVariant.Double,
        QVariant.String), para manter as chamadas existentes sem mudança.
        """
        from qgis.core import QgsField
        from qgis.PyQt.QtCore import QVariant
        try:
            from qgis.PyQt.QtCore import QMetaType
            mapa_tipos = {
                QVariant.Double: QMetaType.Type.Double,
                QVariant.String: QMetaType.Type.QString,
                QVariant.Int: QMetaType.Type.Int,
                QVariant.LongLong: QMetaType.Type.LongLong,
            }
            tipo_metatype = mapa_tipos.get(tipo_qvariant)
            if tipo_metatype is not None:
                return QgsField(nome, tipo_metatype)
        except (ImportError, AttributeError):
            pass
        return QgsField(nome, tipo_qvariant)

    # Nomes de campo que os cálculos em lote deste plugin podem criar.
    # Usado tanto pra nomear a cópia em memória quanto pelo botão
    # "Limpar campos de teste". 'classe_' é tratado à parte (prefixo,
    # nome dinâmico conforme o nutriente escolhido em classificar_raster).
    CAMPOS_CRIADOS_PELO_PLUGIN = {
        "SB", "CTC", "V1_pct", "V2_pct", "V_at_lote", "NC_t_ha",
        "K_mmolc", "Argila_pct", "NG_t_ha", "metodo_NG", "per_m",
        # Nomes legados, mantidos para o botão de limpeza:
        "NC_calagem", "m_pct", "nec_gesso", "DG_metodo", "DG_gesso",
        "Argila_conv", "met_gesso",
        "N_milho", "P2O5_milho", "K2O_milho",
        "N_soja", "P2O5_soja", "K2O_soja",
        "N_cana", "P2O5_cana", "K2O_cana",
        "N_cafe", "P2O5_cafe", "K2O_cafe",
    }

    def _criar_copia_memoria(self, layer, sufixo_nome):
        """
        Cria e adiciona ao projeto uma cópia em memória de 'layer'
        (mesmos campos, geometria, CRS e feições), para que os
        cálculos em lote nunca escrevam diretamente no arquivo
        original do usuário (Shapefile/GeoPackage/etc.) — só na
        cópia. A cópia fica disponível para seleção/interpolação na
        Aba 1 normalmente, mas não sobrevive ao fechar o QGIS (ela é
        "memory", não fica salva em disco) a menos que o usuário a
        exporte manualmente depois.
        """
        # QgsWkbTypes.displayString() espera o tipo QgsWkbTypes.Type
        # "puro" em algumas versões do QGIS, e um int em outras — a API
        # mudou entre versões. Tenta as duas formas pra funcionar em
        # qualquer QGIS 3.x.
        try:
            tipo_geom = QgsWkbTypes.displayString(layer.wkbType())
        except TypeError:
            tipo_geom = QgsWkbTypes.displayString(int(layer.wkbType()))
        crs_str = layer.crs().authid() or layer.crs().toWkt()
        uri = f"{tipo_geom}?crs={crs_str}"
        nome_copia = f"{layer.name()} - {sufixo_nome}"

        copia = QgsVectorLayer(uri, nome_copia, "memory")
        provider = copia.dataProvider()
        provider.addAttributes(list(layer.fields()))
        copia.updateFields()
        provider.addFeatures(list(layer.getFeatures()))
        copia.updateExtents()
        copia.setCrs(layer.crs())

        QgsProject.instance().addMapLayer(copia)
        return copia

    def _resolver_indices_campos(self, layer, nomes_campos):
        """
        Resolve o índice de cada campo em 'nomes_campos' na camada,
        tolerando truncamento de nome feito pelo provedor (o caso mais
        comum é o Shapefile/.dbf, que corta nomes de campo para no
        máximo 10 caracteres ao gravar, mesmo que addAttributes() tenha
        retornado sucesso).

        Estratégia, para cada nome pedido:
          1. Tenta o nome exato.
          2. Tenta o nome truncado em 10 caracteres (regra do .dbf).
          3. Tenta por prefixo: primeiro campo cujo nome comece com os
             10 primeiros caracteres do nome pedido (cobre truncamentos
             com sufixo numérico de desambiguação, ex. 'V_at_lot_1').

        Retorna um dict {nome_pedido: indice_real}, ou None se algum
        campo não puder ser localizado por nenhuma dessas estratégias.
        """
        campos = layer.fields()
        resultado = {}
        for nome in nomes_campos:
            idx = campos.indexFromName(nome)
            if idx < 0:
                nome_truncado = nome[:10]
                idx = campos.indexFromName(nome_truncado)
            if idx < 0:
                prefixo = nome[:10]
                for i, campo in enumerate(campos):
                    if campo.name().startswith(prefixo):
                        idx = i
                        break
            if idx < 0:
                return None
            resultado[nome] = idx
        return resultado

    def refresh_campos_interpolacao(self):
        """
        Repopula comboBox_field_z / comboBox_field_z_2 (Aba 1) com os
        campos atuais da camada de pontos selecionada ali, preservando
        a seleção em curso quando o campo ainda existir.

        Necessário porque esses combos só são populados uma vez, em
        populate_layer_comboboxes() (chamado no __init__ do diálogo) —
        como o diálogo é reaproveitado entre uma abertura e outra, eles
        não se atualizam sozinhos quando campos novos são criados
        depois (ex.: pelos cálculos em lote da Aba 3). Chame este
        método ao final de qualquer operação que crie campos na camada
        de pontos.
        """
        layer_id = self.comboBox_layer_points.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(layer, QgsVectorLayer):
            return

        campo_z_atual = self.comboBox_field_z.currentText()
        campo_z2_atual = self.comboBox_field_z_2.currentText()

        campos_ordenados = sorted(set(interpretar_atributos(layer)))

        self.comboBox_field_z.clear()
        self.comboBox_field_z_2.clear()
        self.comboBox_field_z.addItems(campos_ordenados)
        self.comboBox_field_z_2.addItems(campos_ordenados)

        idx = self.comboBox_field_z.findText(campo_z_atual)
        if idx >= 0:
            self.comboBox_field_z.setCurrentIndex(idx)
        idx2 = self.comboBox_field_z_2.findText(campo_z2_atual)
        if idx2 >= 0:
            self.comboBox_field_z_2.setCurrentIndex(idx2)

    def _atualizar_aba1_para_layer(self, layer):
        """
        Repopula a lista de camadas de pontos da Aba 1
        (comboBox_layer_points), garantindo que 'layer' apareça como
        opção mesmo que tenha acabado de ser criada nesta sessão (ex.:
        uma cópia em memória gerada por um cálculo em lote), seleciona
        essa camada automaticamente, e atualiza os combos de campo
        para ela.
        """
        self.comboBox_layer_points.clear()
        for proj_layer in QgsProject.instance().mapLayers().values():
            if isinstance(proj_layer, QgsVectorLayer) and proj_layer.geometryType() == QgsWkbTypes.PointGeometry:
                self.comboBox_layer_points.addItem(proj_layer.name(), proj_layer.id())

        idx = self.comboBox_layer_points.findData(layer.id())
        if idx >= 0:
            self.comboBox_layer_points.setCurrentIndex(idx)

        self.refresh_campos_interpolacao()

    def _aplicar_estilo_por_campo(self, layer, campo):
        """
        Decide e aplica o estilo mais apropriado para o raster
        interpolado, de acordo com o campo/nutriente:
          - 'P' ou 'K' (nomes exatos): carrega o QML com as classes
            reais do Boletim 100 (styles/p_boletim100.qml ou
            k_boletim100.qml).
          - Qualquer outro campo: mantém o estilo padrão de banda cinza
            do QGIS. A simbologia pseudocor não é aplicada automaticamente
            aos rasters IDW de doses e necessidades calculadas.
        """
        qml_por_campo = {
            'P': 'p_boletim100.qml',
            'K': 'k_boletim100.qml',
        }
        nome_qml = qml_por_campo.get(campo)
        if nome_qml is not None:
            qml_path = os.path.join(os.path.dirname(__file__), 'styles', nome_qml)
            if os.path.exists(qml_path):
                mensagem, sucesso = layer.loadNamedStyle(qml_path)
                if sucesso:
                    layer.triggerRepaint()
                    return
                self.log_message(f"[AVISO] Falha ao carregar {nome_qml} ({mensagem}); usando estilo padrão.")

    def _aplicar_estilo_semaforo_continuo(self, layer):
        """
        Aplica um gradiente de cor (verde -> amarelo -> vermelho) a um
        raster de valor contínuo — pensado para campos de dose/
        necessidade calculada (ex.: NC_t_ha, NG_t_ha), que o
        Boletim 100 não classifica em faixas (não é um teor de
        nutriente, é uma dose derivada). Verde = pouca correção
        necessária, vermelho = correção intensa necessária.

        Os limites do gradiente são calculados a partir do mínimo e
        máximo reais dos dados da própria camada, então a cor sempre
        cobre toda a variação existente no raster gerado.
        """
        from qgis.core import QgsColorRampShader, QgsRasterShader, QgsSingleBandPseudoColorRenderer
        from qgis.PyQt.QtGui import QColor

        provider = layer.dataProvider()
        stats = provider.bandStatistics(1)
        vmin, vmax = stats.minimumValue, stats.maximumValue
        if vmin is None or vmax is None:
            return  # dados insuficientes (ex.: raster todo nodata) — mantém o estilo padrão

        if vmax <= vmin:
            # Raster com valor CONSTANTE em todo pixel (ex.: N_soja é
            # sempre 0, N_cana é sempre 30 — não variam ponto a ponto,
            # então a interpolação produz uma superfície totalmente
            # plana). Um gradiente não faz sentido aqui (não há faixa
            # pra colorir), mas o renderer padrão do QGIS quebra
            # silenciosamente nesse caso (estica contraste numa faixa
            # de largura zero) e a camada fica invisível. Aplica uma
            # cor sólida única em vez disso, com uma margem mínima
            # (epsilon) pra evitar problemas de arredondamento de
            # ponto flutuante bem no limite exato do valor.
            epsilon = max(abs(vmin) * 1e-6, 1e-6)
            cor_unica = QColor(255, 221, 130)  # amarelo suave, neutro
            ramp_items = [
                QgsColorRampShader.ColorRampItem(vmin - epsilon, cor_unica, f"{vmin:.2f} (valor constante)"),
                QgsColorRampShader.ColorRampItem(vmin + epsilon, cor_unica, f"{vmin:.2f} (valor constante)"),
            ]
            shader = QgsColorRampShader()
            shader.setColorRampType(QgsColorRampShader.Interpolated)
            shader.setColorRampItemList(ramp_items)
            raster_shader = QgsRasterShader()
            raster_shader.setRasterShaderFunction(shader)
            renderer = QgsSingleBandPseudoColorRenderer(provider, 1, raster_shader)
            layer.setRenderer(renderer)
            layer.triggerRepaint()
            return

        passos_cores = [
            (0.00, QColor(26, 152, 80)),    # verde   - correção mínima/nenhuma
            (0.25, QColor(166, 217, 106)),  # verde-claro
            (0.50, QColor(255, 255, 191)),  # amarelo
            (0.75, QColor(253, 174, 97)),   # laranja
            (1.00, QColor(215, 48, 39)),    # vermelho - correção intensa
        ]
        ramp_items = [
            QgsColorRampShader.ColorRampItem(vmin + passo * (vmax - vmin), cor, f"{vmin + passo * (vmax - vmin):.2f}")
            for passo, cor in passos_cores
        ]

        shader = QgsColorRampShader()
        shader.setColorRampType(QgsColorRampShader.Interpolated)
        shader.setColorRampItemList(ramp_items)

        raster_shader = QgsRasterShader()
        raster_shader.setRasterShaderFunction(shader)

        renderer = QgsSingleBandPseudoColorRenderer(provider, 1, raster_shader)
        layer.setRenderer(renderer)
        layer.triggerRepaint()

    def _aplicar_estilo_classes_discretas(self, layer, cinco_classes=False):
        """
        Aplica o estilo de classificação (Baixo/Médio/Alto -> vermelho/
        amarelo/verde) a um raster classificado com códigos inteiros
        1/2/3 — o formato gerado por classificar_raster() a partir das
        classes reais do Boletim 100/Boletim Cerrado para um nutriente.

        Carrega o QML em styles/classificacao_boletim100.qml (editável
        no próprio QGIS: Propriedades da camada > Simbologia > Estilo >
        Salvar Estilo, sobrescrevendo esse arquivo, sem precisar mexer
        no código). Se o QML não existir ou falhar ao carregar, monta
        o mesmo estilo por código como reserva.
        """
        qml_path = os.path.join(os.path.dirname(__file__), 'styles', 'classificacao_boletim100.qml')
        if not cinco_classes and os.path.exists(qml_path):
            mensagem, sucesso = layer.loadNamedStyle(qml_path)
            if sucesso:
                layer.triggerRepaint()
                return
            self.log_message(f"[AVISO] Falha ao carregar QML de classificação ({mensagem}); usando estilo padrão.")

        # Reserva: monta o mesmo estilo por código, caso o QML não esteja
        # disponível (ex.: instalação manual sem a pasta styles/) ou falhe.
        from qgis.core import QgsPalettedRasterRenderer
        from qgis.PyQt.QtGui import QColor

        if cinco_classes:
            classes = [
                QgsPalettedRasterRenderer.Class(1, QColor(165, 0, 38), "Muito baixa"),
                QgsPalettedRasterRenderer.Class(2, QColor(244, 109, 67), "Baixa"),
                QgsPalettedRasterRenderer.Class(3, QColor(255, 255, 191), "Média"),
                QgsPalettedRasterRenderer.Class(4, QColor(166, 217, 106), "Alta"),
                QgsPalettedRasterRenderer.Class(5, QColor(0, 104, 55), "Muito alta"),
            ]
        else:
            classes = [
                QgsPalettedRasterRenderer.Class(1, QColor(215, 48, 39), "Baixo"),
                QgsPalettedRasterRenderer.Class(2, QColor(255, 255, 191), "Médio"),
                QgsPalettedRasterRenderer.Class(3, QColor(26, 152, 80), "Alto"),
            ]
        renderer = QgsPalettedRasterRenderer(layer.dataProvider(), 1, classes)
        layer.setRenderer(renderer)
        layer.triggerRepaint()

    def update_src_label(self):
        layer_id = self.comboBox_layer_points.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)
    
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            self.label_src_display.setText("SRC: (camada inválida ou não encontrada)")
            return
    
        crs = layer.crs().authid()
        self.label_src_display.setText(f"SRC: {crs}")

    # ------------------------------------------------------------------
    # Aba 2 — Calculadora Agronômica
    # ------------------------------------------------------------------

    def setup_calculadora_agronomica(self):
        """Conecta os botões da Aba 2 (Calculadora Agronômica) e a seção
        de classificação/recomendação (Boletim 100 / Boletim Cerrado)."""
        # Calculadora manual (calagem, gessagem, CTC potencial, NPK,
        # herbicida, taxa variável, aplicação por máquina e conversão de
        # unidades): widgets retirados da Aba 2, porque esses cálculos
        # foram automatizados no processamento em lote (Aba 3). As
        # conexões só são feitas se o widget existir no .ui; os métodos
        # continuam no código caso a calculadora manual volte a ser usada.
        conexoes_opcionais = (
            ('pushButton_calculocalagem', self.calcular_calagem),
            ('pushButton_calculogessagem', self.calcular_gessagem),
            ('pushButton_calcularsb', self.calcular_sb),
            ('pushButton_calculonpk', self.calcular_npk),
            ('pushButton', self.calcular_herbicida),
            ('pushButton_calctaxavariavel', self.calcular_taxa_variavel),
            ('pushButton_calcaplicacaomaquinas', self.calcular_aplicacao_maquina),
            ('btnConverterUnidade', self.converter_unidade),
        )
        for nome_widget, metodo in conexoes_opcionais:
            botao = getattr(self, nome_widget, None)
            if botao is not None:
                botao.clicked.connect(metodo)
        if hasattr(self, 'groupBox_3'):
            self.groupBox_3.setTitle("CTC potencial (T)")
        if hasattr(self, 'pushButton_calcularsb'):
            self.pushButton_calcularsb.setText("Calcular T")
        if hasattr(self, 'SB_Resultado'):
            self.SB_Resultado.setToolTip(
                "CTC potencial (T) = Ca + Mg + K + (H+Al), em cmolc/dm³."
            )
        self.btnClassificarRaster.clicked.connect(self.classificar_raster)
        # Relatório em PDF (4º passo): usa o grupo 'Relatório em PDF' do .ui
        # quando ele existe; sem esses widgets, mantém o PDF simples antigo.
        if hasattr(self, 'comboBox_pdf_classificado'):
            self.btnGerarPDF.clicked.connect(self.gerar_relatorio_pdf)
            self.popular_combos_relatorio_pdf()
            if hasattr(self, 'mapeador_corretivos'):
                self.mapeador_corretivos.currentChanged.connect(self.popular_combos_relatorio_pdf)
        else:
            self.btnGerarPDF.clicked.connect(self.gerar_pdf_classificacao)

        # Page — "Dose interpolada": doses de P2O5/K2O pixel a pixel a partir
        # dos rasters de P e K (grupo groupBox_doses_interpoladas do .ui).
        if hasattr(self, 'pushButton_npk_raster'):
            self.pushButton_npk_raster.clicked.connect(self.gerar_doses_por_raster)
            self.comboBox_raster_K_npk.currentIndexChanged.connect(self._auto_unidade_K_raster)
            self.popular_combos_dose_raster()
            if hasattr(self, 'mapeador_corretivos'):
                self.mapeador_corretivos.currentChanged.connect(self.popular_combos_dose_raster)
        self.comboBoletim.currentIndexChanged.connect(self.atualizar_combo_cultura_classificacao)
        self.comboBoletim.currentIndexChanged.connect(self.atualizar_unidade_classificacao)
        self.comboNutriente.currentIndexChanged.connect(self.atualizar_unidade_classificacao)
        # CTC (valor único ou campo) e Solo (textura) só são usados pelo K
        # do Boletim Cerrado: ficam bloqueados nos demais boletins.
        self.comboBoletim.currentIndexChanged.connect(self.atualizar_bloqueio_ctc_classificacao)
        self.atualizar_bloqueio_ctc_classificacao()
        if self.comboBox_unidade_valor_classificacao.findText('%') < 0:
            self.comboBox_unidade_valor_classificacao.addItem('%')
        self.atualizar_unidade_classificacao()

        # Desconectado da UI (ver conversa do projeto): a classificação por
        # teor de nutriente (Baixo/Médio/Alto) que este catálogo cobria já
        # está automatizada em classificar_raster(). O botão fica oculto
        # em vez de removido — estilos_agronomicos.py continua intacto,
        # inclusive a parte de mapas de DOSE recomendada (_add_doses()),
        # que não tem equivalente automatizado ainda e pode voltar a ser
        # usada reativando estas duas linhas.
        if hasattr(self, 'btn_estilos_agronomicos'):
            self.btn_estilos_agronomicos.setVisible(False)
        # self.btn_estilos_agronomicos.clicked.connect(self.abrir_estilos_agronomicos)

    def abrir_estilos_agronomicos(self):
        from .estilos_agronomicos import EstilosAgronomicosDialog
        dialogo = EstilosAgronomicosDialog(self.iface, self)
        dialogo.exec()

    def calcular_calagem(self):
        from .calculadora_agronomica import necessidade_calagem
        V_atual = self.doubleSpinBox_Vatual.value()
        V_desejado = self.doubleSpinBox_Vdesejado.value()
        CTC = self.doubleSpinBox_CTC.value()
        resultado = necessidade_calagem(V_atual, V_desejado, CTC)
        self.Calagem_Resultado.setPlainText(f"{resultado} t/ha")

    def calcular_gessagem(self):
        """
        Usa os 3 campos existentes no groupBox_2 (Teor de Argila, Ca
        Subsolo, S Subsolo), seguindo a metodologia do Boletim Cerrado:
          - necessidade: Ca subsolo < 0,5 cmolc/dm³ (o groupBox não tem
            campo de saturação por Al do subsolo; se você quiser esse
            critério também, adicione um doubleSpinBox_satalsubsolo)
          - dose: fórmula linear por %argila (50 x argila para anuais)
        'S Subsolo' fica disponível para uso futuro (critério de enxofre
        específico de cana-de-açúcar do Boletim 100), não usado ainda
        nesta função.

        Se você adicionar um QComboBox 'comboBox_tipo_cultura_gesso'
        (itens: Anual/Perene) no groupBox_2, esta função passa a
        respeitá-lo automaticamente; caso contrário assume 'anual'.
        """
        from .calculadora_agronomica import necessita_gessagem, necessidade_gessagem

        argila = self.doubleSpinBox_teorargila.value()
        Ca_sub = self.doubleSpinBox_casubsolo.value()

        tipo_cultura = 'anual'
        combo_tipo = getattr(self, 'comboBox_tipo_cultura_gesso', None)
        if combo_tipo is not None:
            tipo_cultura = 'perene' if combo_tipo.currentText() == 'Perene' else 'anual'

        if not necessita_gessagem(Ca_sub):
            self.Gessagem_Resultado.setPlainText("0.0 t/ha (Ca subsolo >= 0,5 cmolc/dm³: gesso não necessário)")
            return

        resultado = necessidade_gessagem(tipo_cultura=tipo_cultura, metodo='formula', argila_pct=argila)
        self.Gessagem_Resultado.setPlainText(f"{resultado} t/ha ({tipo_cultura})")

    def calcular_sb(self):
        """
        Calcula a CTC potencial (T): Ca + Mg + K + (H+Al).

        Normaliza Ca, Mg, K e H+Al para cmolc/dm³ antes da soma.

        Se você adicionar um QComboBox 'comboBox_unidade_K_sb' (itens:
        'mg/dm³' e 'cmolc/dm³') no groupBox_3, o valor de K é
        convertido de acordo. Sem o combo, assume 'mg/dm³' (mais comum
        nos laboratórios brasileiros).

        Se você adicionar um QComboBox 'comboBox_unidade_CaMgHAl_sb'
        (itens: 'cmolc/dm³' e 'mmolc/dm³') no groupBox_3, Ca/Mg/H+Al
        também são convertidos de acordo. Sem o combo, assume
        'cmolc/dm³'.
        """
        from .calculadora_agronomica import (
            ctc_potencial, converter_K_para_mmolc, converter_para_mmolc,
        )

        Ca = self.doubleSpinBox_Ca.value()
        Mg = self.doubleSpinBox_Mg.value()
        K = self.doubleSpinBox_K.value()
        HAl = self.doubleSpinBox_HAl.value()

        combo_unidade_K = getattr(self, 'comboBox_unidade_K_sb', None)
        unidade_K = combo_unidade_K.currentText() if combo_unidade_K is not None else 'mg/dm³'
        unidade_K_norm = 'mg/dm3' if unidade_K == 'mg/dm³' else 'cmolc/dm3'

        combo_unidade_camghal = getattr(self, 'comboBox_unidade_CaMgHAl_sb', None)
        unidade_camghal = combo_unidade_camghal.currentText() if combo_unidade_camghal is not None else 'cmolc/dm³'
        unidade_camghal_norm = 'mmolc/dm3' if unidade_camghal == 'mmolc/dm³' else 'cmolc/dm3'

        K_mmolc = converter_K_para_mmolc(K, unidade_K_norm)
        Ca_mmolc = converter_para_mmolc(Ca, unidade_camghal_norm)
        Mg_mmolc = converter_para_mmolc(Mg, unidade_camghal_norm)
        HAl_mmolc = converter_para_mmolc(HAl, unidade_camghal_norm)

        resultado = ctc_potencial(
            Ca_mmolc / 10.0,
            Mg_mmolc / 10.0,
            K_mmolc / 10.0,
            HAl_mmolc / 10.0,
        )
        self.SB_Resultado.setPlainText(
            f"T = {resultado:.3f} cmolc/dm³"
        )

    def calcular_npk(self):
        from .calculadora_agronomica import calculo_fertilizante
        N = self.doubleSpinBox_ndesejado.value()
        P = self.doubleSpinBox_pdesejado.value()
        K = self.doubleSpinBox_kdesejado.value()
        resultado = calculo_fertilizante(N, P, K)
        self.NPK_Resultado.setPlainText(str(resultado))

    def calcular_herbicida(self):
        from .calculadora_agronomica import calculo_herbicida
        area = self.doubleSpinBox_area.value()
        dose = self.doubleSpinBox_dose.value()
        resultado = calculo_herbicida(area, dose)
        self.Herbefung_Resultado.setPlainText(f"{resultado} L")

    def calcular_taxa_variavel(self):
        from .calculadora_agronomica import taxa_variavel_por_zona
        zonas_texto = self.lineEdit_zonas.text().strip()
        doses_texto = self.lineEdit_doses.text().strip()
        if not zonas_texto or not doses_texto:
            self.Taxavariavel_Resultado.setPlainText("Preencha zonas e doses.")
            return
        zonas = [z.strip() for z in zonas_texto.split(",")]
        try:
            doses = [float(d.strip()) for d in doses_texto.split(",")]
        except ValueError:
            self.Taxavariavel_Resultado.setPlainText("Doses inválidas — use números separados por vírgula.")
            return
        if len(zonas) != len(doses):
            self.Taxavariavel_Resultado.setPlainText(
                f"Número de zonas ({len(zonas)}) e de doses ({len(doses)}) não bate."
            )
            return
        resultado = taxa_variavel_por_zona(zonas, doses)
        self.Taxavariavel_Resultado.setPlainText(str(resultado))

    def calcular_aplicacao_maquina(self):
        from .calculadora_agronomica import aplicacao_por_maquina
        area = self.doubleSpinBox_area2.value()
        dose = self.doubleSpinBox_dose2.value()
        capacidade = self.doubleSpinBox_litragem.value()
        if capacidade <= 0:
            self.aplicmaquinas_Resultado.setPlainText("Informe a capacidade da máquina (> 0).")
            return
        resultado = aplicacao_por_maquina(area, dose, capacidade)
        self.aplicmaquinas_Resultado.setPlainText(f"{resultado} reabastecimentos")

    def converter_unidade(self):
        """
        Converte um valor entre mg/dm³ e kg/ha.

        Se você adicionar um QDoubleSpinBox 'doubleSpinBox_valorconverter'
        no groupBoxConversao, o valor de entrada vem dele. Caso
        contrário, esta função lê o próprio 'lineEditValorConvertido'
        como entrada (digite o valor ali antes de clicar em "Converter
        Unidade") e sobrescreve com o resultado.
        """
        from .calculadora_agronomica import converter_valor

        spin_valor = getattr(self, 'doubleSpinBox_valorconverter', None)
        if spin_valor is not None:
            valor = spin_valor.value()
        else:
            texto = self.lineEditValorConvertido.toPlainText().strip()
            try:
                valor = float(texto.replace(",", "."))
            except ValueError:
                self.lineEditValorConvertido.setPlainText("Digite um número válido antes de converter.")
                return

        unidade = self.comboUnidadeEntrada.currentText().rstrip(")")  # tolera o item "kg/ha)" (typo no .ui)
        camada = self.comboCamadaSolo.currentText()

        try:
            resultado = converter_valor(valor, unidade, camada)
        except ValueError as e:
            self.lineEditValorConvertido.setPlainText(str(e))
            return

        unidade_saida = "kg/ha" if unidade == "mg/dm³" else "mg/dm³"
        self.lineEditValorConvertido.setPlainText(f"{round(resultado, 2)} {unidade_saida}")

    # ------------------------------------------------------------------
    # Aba 2 — Recomendação e Classificação (Boletim 100 / Boletim Cerrado)
    # ------------------------------------------------------------------

    def populate_classificacao_comboboxes(self):
        """Popula comboCamadaEntrada com as camadas do projeto (pontos ou raster)."""
        from qgis.core import QgsRasterLayer as _QgsRasterLayer
        self.comboCamadaEntrada.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.geometryType() == QgsWkbTypes.PointGeometry:
                self.comboCamadaEntrada.addItem(layer.name(), layer.id())
            elif isinstance(layer, _QgsRasterLayer):
                self.comboCamadaEntrada.addItem(layer.name(), layer.id())

        # Repopula comboNutriente excluindo Cl, Ni, Mo e N — nenhum dos
        # dois boletins (100/Cerrado) tem tabela de classificação de
        # solo pra esses 4 (o próprio Boletim 100 explica: Cl e Ni são
        # "micronutrientes de menor importância agronômica" sem tabela
        # dedicada; Mo "não é rotineiramente" analisado no solo pela
        # dificuldade analítica; N não é classificado por teor de solo
        # em nenhum dos dois). Mantê-los no combo levaria a uma
        # classificação fabricada, não rastreável a nenhuma fonte.
        nutriente_atual = self.comboNutriente.currentText()
        nutrientes_sem_classificacao = {'Cl', 'Ni', 'Mo', 'N'}
        todos_os_itens = [self.comboNutriente.itemText(i) for i in range(self.comboNutriente.count())]
        if not todos_os_itens:
            todos_os_itens = ['P', 'K', 'Ca', 'Mg', 'pH', 'V%', 'S', 'B', 'Cu', 'Fe', 'Mn', 'Zn']
        itens_filtrados = [n for n in todos_os_itens if n not in nutrientes_sem_classificacao]
        # 'P2O5'/'K2O' não são teor de nutriente — são DOSE recomendada já
        # calculada (campos P2O5_<cultura>/K2O_<cultura> gerados por
        # calcular_npk_lote(), depois interpolados). classificar_raster()
        # detecta esses dois nomes e usa classificar_por_dose_tabelada()
        # em vez de classificar_nutriente(). Não vêm do .ui — adicionados
        # aqui incondicionalmente porque não fazem sentido como item fixo
        # do Designer (só existem para o raster de dose, não de teor).
        # m% (saturação por Al) e MO (indicação de textura) não vêm do .ui.
        if 'm%' not in itens_filtrados:
            pos = itens_filtrados.index('V%') + 1 if 'V%' in itens_filtrados else len(itens_filtrados)
            itens_filtrados.insert(pos, 'm%')
        if 'Ca/Mg' not in itens_filtrados:
            pos = itens_filtrados.index('Mg') + 1 if 'Mg' in itens_filtrados else len(itens_filtrados)
            itens_filtrados.insert(pos, 'Ca/Mg')
        if 'MO' not in itens_filtrados:
            itens_filtrados.append('MO')
        for item_dose in ('P2O5', 'K2O', 'NC', 'NG'):
            if item_dose not in itens_filtrados:
                itens_filtrados.append(item_dose)
        self.comboNutriente.clear()
        self.comboNutriente.addItems(itens_filtrados)
        self.comboNutriente.setToolTip(
            "Ca: classes em mmolc/dm³ definidas para o mapa (o Boletim 100 interpreta o Ca pela V%). "
            "MO: só indicação de textura (Boletim 100, pp. 6-7)."
        )
        idx = self.comboNutriente.findText(nutriente_atual)
        if idx >= 0:
            self.comboNutriente.setCurrentIndex(idx)

        self.popular_campo_ctc_classificacao()
        self.popular_campo_valor_classificacao()

    def atualizar_unidade_classificacao(self):
        """Seleciona a unidade normativa do atributo sem alterar o .ui."""
        combo = getattr(self, 'comboBox_unidade_valor_classificacao', None)
        nutriente_combo = getattr(self, 'comboNutriente', None)
        if combo is None or nutriente_combo is None:
            return
        nutriente = nutriente_combo.currentText()
        if nutriente in self.CLASSES_DOSE_CORRETIVOS:
            # NC/NG: sempre t/ha (saída da Aba 3) — seleciona e trava.
            indice = combo.findText('t/ha')
            if indice >= 0:
                combo.setCurrentIndex(indice)
            combo.setEnabled(False)
            combo.setToolTip("NC e NG já estão em t/ha (calculados na Aba 3).")
            return
        combo.setToolTip("")
        if combo.currentText() == 't/ha':
            # 't/ha' só vale para NC/NG: ao trocar de atributo, volta ao primeiro item.
            combo.setCurrentIndex(0)
        unidade_preferida = {
            'Ca': 'mmolc/dm³',
            'Mg': 'mmolc/dm³',
            'V%': '%',
            'm%': '%',
            'S': 'mg/dm³',
            'P': 'mg/dm³',
            'B': 'mg/dm³',
            'Cu': 'mg/dm³',
            'Fe': 'mg/dm³',
            'Mn': 'mg/dm³',
            'Zn': 'mg/dm³',
            'MO': 'g/dm³',
        }.get(nutriente)
        if unidade_preferida:
            indice = combo.findText(unidade_preferida)
            if indice >= 0:
                combo.setCurrentIndex(indice)
        # pH não tem unidade; V% é sempre % (não depende do combo).
        combo.setEnabled(nutriente not in ('pH', 'V%', 'm%', 'Ca/Mg'))

    def atualizar_bloqueio_ctc_classificacao(self, *args):
        """
        Libera os controles de CTC e de Solo (textura) da Aba 2 somente
        quando o Boletim Cerrado está selecionado (é o único que os usa,
        na interpretação do K). Nos outros boletins ficam desabilitados.
        """
        usa_ctc = self.comboBoletim.currentText() == 'Boletim Cerrado'
        dica = ("" if usa_ctc else
                "Disponível apenas com o 'Boletim Cerrado' selecionado "
                "(CTC e textura do solo só são usadas na interpretação do K desse boletim).")
        # (label_61 agora é o rótulo "Camada de pontos (opcional)" do
        # relatório em PDF, por isso não entra mais nesta lista.)
        for nome in ('doubleSpinBox_CTC_classificacao', 'label_ctc_cerrado',
                     'comboBox_campo_CTC_classificacao',
                     'comboBox_textura_solo_classificacao'):
            widget = getattr(self, nome, None)
            if widget is not None:
                widget.setEnabled(usa_ctc)
                widget.setToolTip(dica)

    def popular_campo_ctc_classificacao(self):
        """
        Popula comboBox_campo_CTC_classificacao (widget opcional) com
        os campos numéricos da camada atualmente selecionada em
        comboCamadaEntrada — só faz sentido quando essa camada é de
        pontos (uma camada raster não tem "feições" com campo de CTC
        por pixel). Para raster, o combo fica vazio e o cálculo cai de
        volta no valor único de doubleSpinBox_CTC_classificacao.
        """
        combo_campo_ctc = getattr(self, 'comboBox_campo_CTC_classificacao', None)
        if combo_campo_ctc is None:
            return

        combo_campo_ctc.clear()
        layer_id = self.comboCamadaEntrada.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)
        if isinstance(layer, QgsVectorLayer):
            campos_ordenados = sorted(set(interpretar_atributos(layer)))
            combo_campo_ctc.addItem("(nenhum — usar valor único abaixo)")
            combo_campo_ctc.addItems(campos_ordenados)

    def popular_campo_valor_classificacao(self):
        """
        Popula comboBox_campo_valor_classificacao (widget opcional) com
        os campos numéricos da camada de pontos selecionada em
        comboCamadaEntrada, permitindo mapear qualquer campo como
        origem do valor do nutriente — em vez de exigir um campo com o
        MESMO nome exato do nutriente escolhido em comboNutriente (ex.:
        usar 'K_mmolc' para o nutriente 'K'). Sem esse widget, ou com
        ele em "(usar nome do nutriente)", mantém o comportamento
        anterior (nome do campo == nome do nutriente).
        """
        combo_campo_valor = getattr(self, 'comboBox_campo_valor_classificacao', None)
        if combo_campo_valor is None:
            return

        combo_campo_valor.clear()
        layer_id = self.comboCamadaEntrada.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)
        if isinstance(layer, QgsVectorLayer):
            campos_ordenados = sorted(set(interpretar_atributos(layer)))
            combo_campo_valor.addItem("(usar nome do nutriente)")
            combo_campo_valor.addItems(campos_ordenados)


    def atualizar_combo_cultura_classificacao(self):
        """
        Restringe comboCultura às culturas realmente mapeadas no Boletim
        100 (GRUPO_CULTURA_B100) quando 'Boletim 100' está selecionado,
        já que a classificação de P/K depende do grupo de cultura.
        Para 'Boletim Cerrado', mantém a lista original do .ui.
        """
        from .classificacao_agronomica import GRUPO_CULTURA_B100
        if self.comboBoletim.currentText() == 'Boletim 100':
            atual = self.comboCultura.currentText()
            self.comboCultura.clear()
            self.comboCultura.addItems(sorted(GRUPO_CULTURA_B100.keys()))
            idx = self.comboCultura.findText(atual)
            if idx >= 0:
                self.comboCultura.setCurrentIndex(idx)

    def _clipar_raster_por_mascara(self, raster_layer, mask_layer):
        """
        Roda 'Recortar raster pela camada de máscara' (gdal:cliprasterbymasklayer)
        recortando 'raster_layer' pelo contorno de 'mask_layer', com
        CROP_TO_CUTLINE=True (pixels fora do polígono viram nodata E a
        extensão do raster de saída é cortada no contorno, não só os
        valores). Retorna a QgsRasterLayer recortada, ou None se
        'mask_layer' não for uma camada de polígono válida.
        """
        import tempfile
        from qgis.core import QgsRasterLayer, QgsVectorLayer, QgsWkbTypes

        if not isinstance(mask_layer, QgsVectorLayer) or mask_layer.geometryType() != QgsWkbTypes.PolygonGeometry:
            return None

        fd, path_saida = tempfile.mkstemp(suffix=".tif", prefix="recorte_mascara_")
        os.close(fd)

        resultado = processing.run("gdal:cliprasterbymasklayer", {
            'INPUT': raster_layer,
            'MASK': mask_layer,
            'CROP_TO_CUTLINE': True,
            'KEEP_RESOLUTION': True,
            'OUTPUT': path_saida,
        })

        layer_recortada = QgsRasterLayer(resultado['OUTPUT'], f"{raster_layer.name()}_recortado")
        if not layer_recortada.isValid():
            raise RuntimeError("Falha ao carregar o raster recortado pela máscara.")
        return layer_recortada

    def _reclassificar_por_tabela(self, raster_layer, faixas, limite_superior_incluso=False):
        """
        Roda 'Reclassificar por tabela' (native:reclassifybytable) de
        verdade, convertendo o raster contínuo em um raster de códigos
        inteiros (1, 2, 3...), um código por faixa de 'faixas' — lista
        de (limite_inferior, limite_superior, rótulo) já CONTÍGUA e SEM
        LACUNAS, vinda de descobrir_faixas_por_amostragem().

        Isso evita o problema visto no teste manual: copiar à mão os
        limites impressos do boletim (ex.: "4,4 a 5,0" e "5,1 a 5,5")
        deixa um buraco entre 5,0 e 5,1, e qualquer pixel caindo nesse
        buraco passa direto sem ser reclassificado (com "Use NoData
        when no range matches value" desligado, que é o padrão),
        contaminando a legenda final com valores contínuos originais
        misturados aos códigos de classe. Como nossas faixas vêm de
        descobrir_faixas_por_amostragem() (que localiza a transição
        real por busca binária), elas são sempre contíguas — a faixa
        seguinte sempre começa exatamente onde a anterior termina — e
        RANGE_BOUNDARIES=1 ("min <= valor < max") casa com essa
        convenção. NODATA_FOR_MISSING=True é uma segunda trava: mesmo
        sem lacunas, qualquer valor fora do [mínimo, máximo] amostrado
        vira nodata em vez de vazar sem reclassificar.
        """
        import tempfile

        tabela = []
        n = len(faixas)
        for i, (lo, hi, _rotulo) in enumerate(faixas):
            limite_superior = hi
            if limite_superior_incluso:
                tabela.extend([lo, hi, i + 1])
                continue
            if i == n - 1:
                # RANGE_BOUNDARIES=1 exclui o limite superior (valor < max);
                # sem essa margem, o próprio valor máximo dos dados ficaria
                # de fora da última faixa e viraria nodata.
                limite_superior = hi + max(abs(hi) * 1e-6, 1e-6)
            tabela.extend([lo, limite_superior, i + 1])

        fd, path_saida = tempfile.mkstemp(suffix=".tif", prefix="reclassificado_")
        os.close(fd)

        resultado = processing.run("native:reclassifybytable", {
            'INPUT_RASTER': raster_layer,
            'RASTER_BAND': 1,
            'TABLE': tabela,
            'NO_DATA': -9999,
            # 1 = "min <= valor < max" (faixas do boletim); 0 = "min < valor
            # <= max" (classes fixas de NC/NG, igual ao "Valor <=" do QGIS).
            'RANGE_BOUNDARIES': 0 if limite_superior_incluso else 1,
            'NODATA_FOR_MISSING': True,
            'OUTPUT': path_saida,
        })

        from qgis.core import QgsRasterLayer
        layer_reclassificado = QgsRasterLayer(resultado['OUTPUT'], f"{raster_layer.name()}_reclassificado")
        if not layer_reclassificado.isValid():
            raise RuntimeError("Falha ao carregar o raster reclassificado.")
        return layer_reclassificado

    def _gerar_vetor_classificado_graduado(
        self, raster_layer_original, arr, mask_validos,
        classificar_valor_raw, nome_campo,
        faixas_fixas=None, cores_fixas=None, unidade_rotulo=None,
    ):
        """
        Automatiza, a partir do raster interpolado de entrada, a mesma
        cadeia de ferramentas do QGIS Processing usada manualmente para
        chegar num mapa de classes:

            Recortar pela máscara -> Reclassificar por tabela ->
            Pixels para Polígonos -> estilizar (Categorizado)

        'classificar_valor_raw' é uma função de UM argumento (o valor
        bruto do pixel) que devolve o rótulo de classe (string) — quem
        chama decide a origem: classificar_nutriente() para teor de
        nutriente (Baixo/Médio/Alto por boletim/cultura), ou
        classificar_por_dose_tabelada() para um raster de dose já
        calculada (P2O5_*/K2O_*, pela dose tabelada mais próxima). Este
        método não sabe nem precisa saber qual das duas está por trás.
        'nome_campo' é só para nomear arquivos/camadas temporários.

        As faixas da tabela de reclassificação vêm de
        descobrir_faixas_completas() (amostragem de
        'classificar_valor_raw', sem duplicar limiares do boletim em
        outro lugar do código) e são sempre contíguas — ver
        _reclassificar_por_tabela() para o motivo disso importar.

        O campo do polígono final ('CLASSE') guarda o CÓDIGO inteiro da
        faixa (1, 2, 3...), não mais o valor contínuo original — por
        isso o estilo aplicado é Categorizado (uma categoria exata por
        código), não Graduado.

        Gerada como camada ADICIONAL: não substitui o raster paletted
        (código 1/2/3) que classificar_raster() já produzia antes,
        quando este for gerado (não se aplica ao caminho de dose).
        """
        import tempfile
        import numpy as np
        from qgis.core import (
            QgsVectorLayer, QgsProject, QgsCategorizedSymbolRenderer,
            QgsRendererCategory, QgsFillSymbol, QgsStyle, QgsGradientColorRamp,
        )
        from qgis.PyQt.QtGui import QColor
        from .calculadora_agronomica import descobrir_faixas_completas

        mask_layer_id = self.comboBox_layer_area.currentData()
        mask_layer = QgsProject.instance().mapLayer(mask_layer_id)
        raster_para_reclassificar = raster_layer_original
        try:
            recortado = self._clipar_raster_por_mascara(raster_layer_original, mask_layer)
            if recortado is not None:
                raster_para_reclassificar = recortado
            else:
                self.iface.messageBar().pushWarning(
                    "Recorte não aplicado",
                    "Selecione uma camada de polígono em 'Área' (Aba 1) para recortar o "
                    "resultado pelo contorno real do talhão; sem ela, os polígonos cobrem "
                    "toda a extensão retangular da interpolação."
                )
        except Exception as exc:
            self.iface.messageBar().pushCritical(
                "Erro ao recortar pela máscara", f"Falha em 'Recortar raster pela camada de máscara': {exc}"
            )
            return None

        valores_validos = arr[mask_validos]
        if valores_validos.size == 0:
            return None
        valor_min_raw = float(np.min(valores_validos))
        valor_max_raw = float(np.max(valores_validos))

        try:
            if faixas_fixas is not None:
                faixas = list(faixas_fixas)  # classes padronizadas (NC/NG)
            else:
                faixas = descobrir_faixas_completas(classificar_valor_raw, valor_min_raw, valor_max_raw)
        except ValueError as exc:
            self.iface.messageBar().pushWarning(
                "Reclassificação não gerada",
                f"Não foi possível descobrir as faixas de classificação: {exc}"
            )
            return None

        try:
            raster_reclassificado = self._reclassificar_por_tabela(
                raster_para_reclassificar, faixas, limite_superior_incluso=faixas_fixas is not None)
        except Exception as exc:
            self.iface.messageBar().pushCritical(
                "Erro ao reclassificar", f"Falha em 'Reclassificar por tabela': {exc}"
            )
            return None

        nome_campo_seguro = "".join(c if c.isalnum() else "_" for c in nome_campo)
        fd, path_saida = tempfile.mkstemp(suffix=".gpkg", prefix=f"poligonos_{nome_campo_seguro}_")
        os.close(fd)
        os.remove(path_saida)  # native:pixelstopolygons recusa sobrescrever um GPKG (mesmo vazio) já existente

        try:
            resultado = processing.run("native:pixelstopolygons", {
                'INPUT_RASTER': raster_reclassificado,
                'RASTER_BAND': 1,
                'FIELD_NAME': 'CLASSE',
                'OUTPUT': path_saida,
            })
        except Exception as exc:
            self.iface.messageBar().pushCritical(
                "Erro ao gerar polígonos", f"Falha em 'Pixels para Polígonos': {exc}"
            )
            return None

        sufixo_nome = "_RecorteClassificado" if raster_para_reclassificar is not raster_layer_original else "_Classificado"
        poly_layer = QgsVectorLayer(resultado['OUTPUT'], f"{raster_layer_original.name()}{sufixo_nome}", "ogr")
        if not poly_layer.isValid():
            self.iface.messageBar().pushCritical(
                "Erro", "Não foi possível carregar a camada de polígonos gerada."
            )
            return None

        style = QgsStyle.defaultStyle()
        ramp = style.colorRamp('RdYlGn')
        if ramp is None:
            ramp = QgsGradientColorRamp(QColor(215, 48, 39), QColor(26, 152, 80))

        n = len(faixas)
        categorias = []
        for i, (lo, hi, rotulo) in enumerate(faixas):
            cor = ramp.color(i / (n - 1) if n > 1 else 0.5)
            if cores_fixas is not None and i < len(cores_fixas):
                cor = QColor(cores_fixas[i])
            symbol = QgsFillSymbol.createSimple({'color': cor.name(), 'outline_style': 'no'})
            if faixas_fixas is not None:
                texto = rotulo  # rótulo já pronto (ex.: "1.00 - 2.00 t/ha")
            elif n == 1:
                texto = rotulo  # uma classe só: o limite calculado não diz nada
            elif i == 0:
                texto = f"{rotulo} (até {hi:.1f})"
            elif i == n - 1:
                texto = f"{rotulo} (>= {lo:.1f})"
            else:
                texto = f"{rotulo} ({lo:.1f} - {hi:.1f})"
            categorias.append(QgsRendererCategory(i + 1, symbol, texto))

        renderer = QgsCategorizedSymbolRenderer('CLASSE', categorias)
        poly_layer.setRenderer(renderer)

        # Tabela de área por classe (ha e %): grava ROTULO e AREA_HA nos
        # polígonos e mostra o resumo na mensagem e no log.
        try:
            rotulos = {i + 1: rotulo for i, (_lo, _hi, rotulo) in enumerate(faixas)}
            _linhas, total_ha, texto = self._resumo_areas_classes(poly_layer, rotulos)
            msg_area = f"Área por classe ({nome_campo}, total {total_ha:.2f} ha): {texto}."
            self.iface.messageBar().pushInfo("Área por classe", msg_area)
            self.log_message(msg_area)
        except Exception as exc:
            self.log_message(f"Não foi possível calcular a área por classe: {exc}")

        # Guarda na própria camada o que foi usado para gerá-la: o
        # relatório em PDF lê daqui (boletim, cultura, máscara de recorte...).
        try:
            from datetime import datetime
            from .relatorio_pdf import PROP
            combo_un = getattr(self, 'comboBox_unidade_valor_classificacao', None)
            if unidade_rotulo is not None:
                unidade_meta = unidade_rotulo
            elif nome_campo in ('P2O5', 'K2O'):
                unidade_meta = 'kg/ha'
            elif nome_campo in self.CLASSES_DOSE_CORRETIVOS:
                unidade_meta = 't/ha'
            elif nome_campo == 'pH':
                unidade_meta = ''
            elif nome_campo == 'V%':
                unidade_meta = '%'
            else:
                unidade_meta = combo_un.currentText() if combo_un is not None else ''
            meta = {
                'boletim': self.comboBoletim.currentText(),
                'cultura': self.comboCultura.currentText(),
                'nutriente': nome_campo,
                'unidade': unidade_meta,
                'origem': raster_layer_original.name(),
                'interp': raster_layer_original.customProperty(PROP + 'interp') or '',
                'mascara_id': mask_layer.id() if mask_layer is not None else '',
                'mascara_nome': mask_layer.name() if mask_layer is not None else '',
                'src': self._src_aba1(),
                'data': datetime.now().strftime('%d/%m/%Y %H:%M'),
            }
            for chave, valor in meta.items():
                poly_layer.setCustomProperty(PROP + chave, valor)
        except Exception as exc:
            self.log_message(f"[AVISO] Não foi possível gravar os metadados do relatório: {exc}")

        QgsProject.instance().addMapLayer(poly_layer)
        poly_layer.triggerRepaint()
        if hasattr(self, 'comboBox_pdf_classificado'):
            self.popular_combos_relatorio_pdf(selecionar_id=poly_layer.id())
        return poly_layer

    # Classes padronizadas dos mapas de dose de corretivos (t/ha), iguais à
    # simbologia "Discreto / Valor <=" usada manualmente no QGIS.
    # (limites superiores das classes; a última é "> último limite")
    CLASSES_DOSE_CORRETIVOS = {
        'NC': {
            'limites': (1.0, 2.0, 3.0, 4.0, 5.0, 6.0),
            'cores': ('#ef7948', '#fdbd73', '#fee9a6', '#e7f5a9', '#b7e07a', '#74c15c', '#1a9641'),
            'campo': 'NC_t_ha',
            'nome': 'necessidade de calagem',
        },
        'NG': {
            'limites': (0.5, 1.0, 1.5, 2.0, 2.5),
            'cores': ('#f07949', '#fec67d', '#fffaba', '#cbe98e', '#86ca61', '#1a9641'),
            'campo': 'NG_t_ha',
            'nome': 'necessidade de gessagem',
        },
    }

    def _sugerir_nutriente_pela_camada(self, *args):
        """Raster com 'NC_t_ha' ou 'NG_t_ha' no nome -> seleciona NC/NG."""
        camada = QgsProject.instance().mapLayer(self.comboCamadaEntrada.currentData())
        if camada is None:
            return
        nome = camada.name().lower()
        for chave, cfg in self.CLASSES_DOSE_CORRETIVOS.items():
            if cfg['campo'].lower() in nome:
                i = self.comboNutriente.findText(chave)
                if i >= 0:
                    self.comboNutriente.setCurrentIndex(i)
                return

    def _classificar_raster_corretivo(self, nutriente, layer):
        """
        Classifica um raster de dose de corretivo (NC ou NG, em t/ha,
        interpolado a partir de NC_t_ha/NG_t_ha da Aba 3) nas classes
        padronizadas de CLASSES_DOSE_CORRETIVOS e gera a camada
        _RecorteClassificado (recorte pela área da Aba 1 -> reclassificar
        -> pixels para polígonos -> Categorizado), que também serve para o
        relatório em PDF.
        """
        import numpy as np
        from osgeo import gdal
        from qgis.core import QgsRasterLayer

        cfg = self.CLASSES_DOSE_CORRETIVOS[nutriente]
        if not isinstance(layer, QgsRasterLayer):
            self.iface.messageBar().pushCritical(
                "Erro",
                f"Para {nutriente}, selecione o raster interpolado na Aba 1 a partir do campo "
                f"'{cfg['campo']}' (gerado em 'Calcular Diagnóstico Completo', Aba 3)."
            )
            return False
        ds = gdal.Open(layer.source())
        if ds is None:
            self.iface.messageBar().pushCritical("Erro", "Não foi possível abrir o raster selecionado.")
            return False
        band = ds.GetRasterBand(1)
        nodata = band.GetNoDataValue()
        arr = band.ReadAsArray().astype(float)
        mask_validos = (arr != nodata) if nodata is not None else np.ones_like(arr, dtype=bool)
        mask_validos &= np.isfinite(arr)
        ds = None
        if not mask_validos.any():
            self.iface.messageBar().pushCritical("Erro", "O raster selecionado não tem valores válidos.")
            return False

        limites = cfg['limites']
        n = len(limites) + 1
        rotulos = (
            [f"< {limites[0]:.2f} t/ha"]
            + [f"{limites[i - 1]:.2f} - {limites[i]:.2f} t/ha" for i in range(1, n - 1)]
            + [f"> {limites[-1]:.2f} t/ha"]
        )
        bordas = [-1e9] + list(limites) + [1e9]
        faixas = [(bordas[i], bordas[i + 1], rotulos[i]) for i in range(n)]
        def classificar_valor_raw(v_raw):
            for limite, rotulo in zip(limites, rotulos):
                if v_raw <= limite:
                    return rotulo
            return rotulos[-1]

        resultado = self._gerar_vetor_classificado_graduado(
            layer, arr, mask_validos, classificar_valor_raw, nutriente,
            faixas_fixas=faixas, cores_fixas=cfg['cores'], unidade_rotulo='t/ha',
        )
        if resultado is None:
            return False
        valores = arr[mask_validos]
        self._ultima_classificacao = {
            'boletim': self.comboBoletim.currentText(), 'cultura': self.comboCultura.currentText(),
            'nutriente': nutriente, 'unidade': 't/ha', 'camada': layer.name(),
            'saida': resultado.name(), 'tipo': 'Dose de corretivo (raster)', 'contagens': {},
        }
        self.iface.messageBar().pushSuccess(
            "Classificação concluída",
            f"Mapa de {cfg['nome']} ({nutriente}) gerado com as classes padronizadas "
            f"(dose de {float(valores.min()):.2f} a {float(valores.max()):.2f} t/ha)."
        )
        return True

    def _classificar_tabela_b100(self, nutriente, cultura, layer):
        """
        Classes fixas do Boletim 100 (simbologia_b100.py) para pH, P, K, Ca,
        Mg, S, B, Cu, Fe, Mn, Zn e MO, com rótulos "Classe (faixa unidade)" e
        cores fixas. Raster -> camada _RecorteClassificado (recorte pela área
        da Aba 1 -> reclassificar -> pixels para polígonos -> Categorizado).
        Pontos -> cópia em memória com o campo classe_<atributo>, já
        simbolizada com as mesmas cores.
        """
        import numpy as np
        from osgeo import gdal
        from qgis.core import (
            QgsRasterLayer, QgsCategorizedSymbolRenderer, QgsRendererCategory,
            QgsSymbol, QgsMarkerSymbol,
        )
        from qgis.PyQt.QtGui import QColor
        from . import simbologia_b100 as sb

        tab = sb.tabela(nutriente, cultura)
        combo_un = getattr(self, 'comboBox_unidade_valor_classificacao', None)
        unidade_escolhida = combo_un.currentText() if combo_un is not None else ''
        try:
            fator = sb.fator_unidade(nutriente, unidade_escolhida)
        except ValueError as exc:
            self.iface.messageBar().pushCritical("Unidade incompatível", str(exc))
            return False
        unidade_boletim = sb.UNIDADE_PADRAO.get(nutriente, '')
        if layer is None:
            self.iface.messageBar().pushCritical("Erro", "Selecione uma camada de entrada válida.")
            return False
        faixas = sb.faixas(nutriente, tab)
        textos = [r for (_lo, _hi, r) in faixas]

        def conferir_unidade(valores):
            """
            K, Ca e Mg: confere a unidade escolhida pela mediana dos dados e
            pelo nome da camada (ex.: '..._K_mmolc'). Se não combinar, pergunta
            se deve usar a unidade provável. False = usuário cancelou.
            """
            nonlocal fator, unidade_escolhida
            if nutriente not in sb.FAIXA_MEDIANA_MMOLC or len(valores) == 0:
                return True
            from qgis.PyQt.QtWidgets import QMessageBox
            mediana = float(np.median(valores))
            lo, hi = sb.FAIXA_MEDIANA_MMOLC[nutriente]
            pista = sb.unidade_pelo_nome(layer.name())
            atual_ok = lo <= mediana * fator <= hi
            if atual_ok and (pista is None or pista == unidade_escolhida):
                return True
            candidatas = ([pista] if pista else []) + ['mmolc/dm³', 'cmolc/dm³', 'mg/dm³']
            sugerida = next((u for u in candidatas
                             if lo <= mediana * sb.fator_unidade(nutriente, u) <= hi), None)
            if sugerida is None or sugerida == unidade_escolhida:
                if not atual_ok:
                    self.iface.messageBar().pushWarning(
                        "Confira a unidade",
                        f"A mediana de {nutriente} ({mediana:.2f} {unidade_escolhida}) está fora do "
                        f"esperado para solos ({lo:g} a {hi:g} mmolc/dm³).")
                return True
            motivo = " O nome da camada também indica essa unidade." if sugerida == pista else ""
            resp = QMessageBox.question(
                self, f"Unidade de {nutriente}",
                f"A mediana de {nutriente} na camada é {mediana:.2f}. Com a unidade selecionada "
                f"({unidade_escolhida}) isso equivale a {mediana * fator:.3g} mmolc/dm³, e os dados "
                f"parecem estar em {sugerida}.{motivo}\n\nUsar {sugerida}?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
            if resp == QMessageBox.Cancel:
                return False
            if resp == QMessageBox.Yes:
                unidade_escolhida = sugerida
                fator = sb.fator_unidade(nutriente, sugerida)
                if combo_un is not None:
                    i = combo_un.findText(sugerida)
                    if i >= 0:
                        combo_un.setCurrentIndex(i)
            return True

        def avisar_mo(mediana):
            if nutriente != 'MO':
                return
            u = sb._norm(unidade_escolhida)
            if u in ('%', 'dag/kg'):
                self.log_message("MO: valores em % (dag/kg) convertidos para g/dm³ (x10).")
            elif mediana is not None and mediana < 8:
                self.iface.messageBar().pushWarning(
                    "Unidade da MO",
                    f"A mediana da MO ({mediana:.2f}) parece estar em % (dag/kg), não em g/dm³. "
                    "Confira o laudo: 1 % = 10 g/dm³."
                )

        if isinstance(layer, QgsRasterLayer):
            ds = gdal.Open(layer.source())
            if ds is None:
                self.iface.messageBar().pushCritical("Erro", "Não foi possível abrir o raster selecionado.")
                return False
            band = ds.GetRasterBand(1)
            nodata = band.GetNoDataValue()
            arr = band.ReadAsArray().astype(float)
            gt, proj = ds.GetGeoTransform(), ds.GetProjection()
            ds = None
            mask_validos = (arr != nodata) if nodata is not None else np.ones_like(arr, dtype=bool)
            mask_validos &= np.isfinite(arr)
            if not mask_validos.any():
                self.iface.messageBar().pushCritical("Erro", "O raster selecionado não tem valores válidos.")
                return False
            avisar_mo(float(np.median(arr[mask_validos])))
            if not conferir_unidade(arr[mask_validos]):
                return False

            raster_entrada = layer
            if fator != 1.0:
                # converte a unidade antes de reclassificar (raster temporário)
                arr = np.where(mask_validos, arr * fator, np.nan)
                caminho = self._gravar_raster(arr, gt, proj, f"conv_{nutriente}_")
                raster_entrada = QgsRasterLayer(caminho, layer.name())
                raster_entrada.setCustomProperty('mapeadorcorretivos2/interp',
                                                 layer.customProperty('mapeadorcorretivos2/interp') or '')
                if not raster_entrada.isValid():
                    self.iface.messageBar().pushCritical("Erro", "Falha ao converter a unidade do raster.")
                    return False

            def classificar_valor_raw(v_raw):
                return textos[sb.classe_do_valor(tab, v_raw)]

            resultado = self._gerar_vetor_classificado_graduado(
                raster_entrada, arr, mask_validos, classificar_valor_raw, nutriente,
                faixas_fixas=faixas, cores_fixas=tab['cores'], unidade_rotulo=unidade_boletim,
            )
            if resultado is None:
                return False
            valores = arr[mask_validos]
            self._ultima_classificacao = {
                'boletim': self.comboBoletim.currentText(), 'cultura': cultura,
                'nutriente': nutriente, 'unidade': unidade_boletim, 'camada': layer.name(),
                'saida': resultado.name(), 'tipo': 'Raster (classes do Boletim 100)', 'contagens': {},
            }
            self.iface.messageBar().pushSuccess(
                "Classificação concluída",
                f"{nutriente}: {len(textos)} classes do Boletim 100 "
                f"(valores de {float(valores.min()):.2f} a {float(valores.max()):.2f} {unidade_boletim})."
            )
            return True

        if not isinstance(layer, QgsVectorLayer):
            self.iface.messageBar().pushCritical("Erro", "Tipo de camada não suportado para classificação.")
            return False

        # ---------------------------------------------------------- pontos
        from qgis.PyQt.QtCore import QVariant
        campo_valor = nutriente
        combo_campo = getattr(self, 'comboBox_campo_valor_classificacao', None)
        if combo_campo is not None:
            texto = combo_campo.currentText()
            if texto and not texto.startswith("(usar nome do nutriente"):
                campo_valor = texto
        if campo_valor not in [f.name() for f in layer.fields()]:
            self.iface.messageBar().pushCritical(
                "Erro", f"A camada de pontos selecionada não tem um campo chamado '{campo_valor}'."
            )
            return False
        valores_brutos = []
        for f in layer.getFeatures():
            try:
                valores_brutos.append(float(f[campo_valor]))
            except (TypeError, ValueError):
                pass
        avisar_mo(float(np.median(valores_brutos)) if valores_brutos else None)
        if not conferir_unidade(np.array(valores_brutos)):
            return False

        layer = self._criar_copia_memoria(layer, "classificacao")
        campo_saida = "classe_" + nutriente.replace("/", "_")
        layer.startEditing()
        if layer.fields().indexFromName(campo_saida) < 0:
            layer.dataProvider().addAttributes([self._criar_qgsfield(campo_saida, QVariant.String)])
            layer.updateFields()
        idx = layer.fields().indexFromName(campo_saida)
        if idx < 0:
            layer.rollBack()
            self.iface.messageBar().pushCritical("Erro", f"Não foi possível criar o campo '{campo_saida}'.")
            return False
        nomes = [n if n else t for n, t in zip(tab['classes'], textos)]
        contagens, invalidos = {}, 0
        for feat in layer.getFeatures():
            try:
                valor = float(feat[campo_valor]) * fator
            except (TypeError, ValueError):
                invalidos += 1
                continue
            classe = nomes[sb.classe_do_valor(tab, valor)]
            layer.changeAttributeValue(feat.id(), idx, classe)
            contagens[classe] = contagens.get(classe, 0) + 1
        if not layer.commitChanges():
            self.iface.messageBar().pushCritical("Erro", "Não foi possível gravar a classificação na cópia em memória.")
            return False

        categorias = []
        for nome, texto, cor in zip(nomes, textos, tab['cores']):
            simbolo = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': cor, 'size': '2.6',
                                                    'outline_color': '#333333', 'outline_width': '0.2'})
            categorias.append(QgsRendererCategory(nome, simbolo, texto))
        layer.setRenderer(QgsCategorizedSymbolRenderer(campo_saida, categorias))
        layer.triggerRepaint()
        if invalidos:
            contagens['Ignorados (nulos/inválidos)'] = invalidos
        self._ultima_classificacao = {
            'boletim': self.comboBoletim.currentText(), 'cultura': cultura, 'nutriente': nutriente,
            'unidade': unidade_boletim, 'camada': layer.name(), 'saida': layer.name(),
            'tipo': 'Pontos (feições)', 'contagens': contagens,
        }
        self.iface.messageBar().pushSuccess(
            "Classificação concluída",
            f"Campo '{campo_saida}' gravado em uma cópia em memória da camada de pontos "
            f"({len(textos)} classes do Boletim 100)."
        )
        self._atualizar_aba1_para_layer(layer)
        return True

    @staticmethod
    def _doses_dos_pontos_interpolados(layer):
        """
        ([doses distintas do campo de origem nos pontos], campo) para um
        raster interpolado pelo plugin, ou None se não der para saber
        (raster antigo, camada de pontos removida, campo sem valores).
        """
        import json
        try:
            info = json.loads(layer.customProperty('mapeadorcorretivos2/interp') or '{}')
        except (TypeError, ValueError):
            return None
        campo = info.get('campo') or ''
        pontos = QgsProject.instance().mapLayer(info.get('pontos_id') or '')
        if not campo or not isinstance(pontos, QgsVectorLayer) or pontos.fields().indexOf(campo) < 0:
            return None
        doses = set()
        for f in pontos.getFeatures():
            try:
                doses.add(round(float(f[campo]), 1))
            except (TypeError, ValueError):
                continue
        if not doses or len(doses) > 12:
            return None
        return sorted(doses), campo

    def _classificar_raster_dose(self, boletim, cultura, nutriente, layer):
        """
        Caminho de classificação para 'P2O5'/'K2O' — DOSE recomendada
        já calculada (não teor de nutriente). Espera um raster
        interpolado a partir de um campo P2O5_<cultura>/K2O_<cultura>
        gerado por calcular_npk_lote(); classifica pela dose tabelada
        mais próxima (classificar_por_dose_tabelada(), com as doses de
        TABELAS_NPK_B100 — ver obter_doses_tabeladas()) e gera só a
        camada vetorial (recorte -> reclassificar -> pixels para
        polígonos -> Categorizado) — não existe um "raster de códigos
        1/2/3" pra dose, então não há caminho de raster paletted aqui
        como há para teor de nutriente.
        """
        import numpy as np
        from osgeo import gdal
        from qgis.core import QgsRasterLayer
        from .classificacao_agronomica import obter_doses_tabeladas, classificar_por_dose_tabelada

        if boletim != 'Boletim 100':
            self.iface.messageBar().pushCritical(
                "Erro", f"Classificação de dose de {nutriente} só está implementada para o Boletim 100."
            )
            return False
        if not isinstance(layer, QgsRasterLayer):
            self.iface.messageBar().pushCritical(
                "Erro",
                f"Selecione um raster interpolado a partir de um campo '{nutriente}_<cultura>' "
                f"(gerado em 'Necessidade de N, P e K') para classificar dose."
            )
            return False

        try:
            doses = obter_doses_tabeladas(cultura, nutriente)
        except ValueError as exc:
            self.iface.messageBar().pushCritical("Erro", str(exc))
            return False

        ds = gdal.Open(layer.source())
        if ds is None:
            self.iface.messageBar().pushCritical("Erro", "Não foi possível abrir o raster selecionado.")
            return False
        band = ds.GetRasterBand(1)
        nodata = band.GetNoDataValue()
        arr = band.ReadAsArray().astype(float)
        mask_validos = (arr != nodata) if nodata is not None else np.ones_like(arr, dtype=bool)
        ds = None

        # As doses de TODAS as linhas de produtividade da tabela poluem a
        # legenda e criam classes de doses que não existem na linha usada
        # (ex.: ≈ 40 kg/ha num mapa calculado para 5 t/ha). Quando o raster
        # traz a camada de pontos e o campo de origem (gravados na
        # interpolação), as classes passam a ser só as doses calculadas
        # nesses pontos — as mesmas do 'Calcular NPK'.
        campo_origem = ''
        doses_pontos = self._doses_dos_pontos_interpolados(layer)
        if doses_pontos:
            doses, campo_origem = doses_pontos
            # O sufixo do campo (P2O5_soja, K2O_milho...) diz para qual
            # cultura o 'Calcular NPK' fez a conta; ele vale mais que a
            # cultura escolhida agora na Aba 2 (o PDF usa a cultura).
            culturas_sufixo = {'milho': 'Milho', 'soja': 'Soja', 'cana': 'Cana-de-Açúcar', 'cafe': 'Café',
                               'soca': 'Cana-de-Açúcar (soca)', 'cform': 'Café (formação)',
                               'msil': 'Milho (silagem)'}
            cultura_campo = culturas_sufixo.get(campo_origem.split('_', 1)[-1].lower())
            if campo_origem == 'P2O5_fosf':
                # sem sufixo: usa a cultura do P2O5_<cultura> da mesma camada
                # de pontos, se houver uma só
                import json
                try:
                    _info = json.loads(layer.customProperty('mapeadorcorretivos2/interp') or '{}')
                except (TypeError, ValueError):
                    _info = {}
                _pts = QgsProject.instance().mapLayer(_info.get('pontos_id') or '')
                if isinstance(_pts, QgsVectorLayer):
                    _achadas = {culturas_sufixo.get(n.split('_', 1)[-1].lower())
                                for n in _pts.fields().names() if n.startswith('P2O5_')} - {None}
                    if len(_achadas) == 1:
                        cultura_campo = _achadas.pop()
            if cultura_campo and cultura_campo != cultura:
                self.iface.messageBar().pushWarning(
                    "Cultura", f"O campo '{campo_origem}' foi calculado para {cultura_campo}; "
                               f"usei {cultura_campo} em vez de {cultura} (Aba 2).")
                cultura = cultura_campo

        def classificar_valor_raw(v_raw, _doses=doses):
            return classificar_por_dose_tabelada(v_raw, _doses)

        resultado = self._gerar_vetor_classificado_graduado(layer, arr, mask_validos, classificar_valor_raw, nutriente)
        if resultado is None:
            return False
        from .relatorio_pdf import PROP
        resultado.setCustomProperty(PROP + 'cultura', cultura)
        if campo_origem == 'P2O5_fosf':
            # fosfatagem: mesmo caminho do P2O5, mas o PDF precisa saber
            resultado.setCustomProperty(PROP + 'nutriente', 'P2O5_fosf')

        self._ultima_classificacao = {
            'boletim': boletim, 'cultura': cultura, 'nutriente': nutriente,
            'unidade': 'kg/ha', 'camada': layer.name(),
            'saida': resultado.name(), 'tipo': 'Dose (raster)',
            'contagens': {},
        }
        self.iface.messageBar().pushSuccess(
            "Classificação concluída", f"Mapa de dose de {nutriente} ({cultura}) gerado."
        )
        return True

    def classificar_raster(self):
        """
        Gera um raster classificado (Baixo/Médio/Alto, codificado como
        1/2/3) a partir de um raster de nutriente já interpolado (ex.:
        saída do IDW/Krigagem da Aba 1) ou, se a camada selecionada for
        de pontos, classifica o campo do nutriente diretamente (sem
        gerar raster).
        """
        import numpy as np
        import tempfile
        from osgeo import gdal
        from qgis.core import QgsRasterLayer, QgsProject
        from .calculadora_agronomica import classificar_nutriente, DENSIDADE_TIPICA_POR_TEXTURA

        boletim = self.comboBoletim.currentText()
        cultura = self.comboCultura.currentText()
        nutriente = self.comboNutriente.currentText()
        layer_id = self.comboCamadaEntrada.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)

        if nutriente in ('P2O5', 'K2O'):
            return self._classificar_raster_dose(boletim, cultura, nutriente, layer)
        if nutriente in self.CLASSES_DOSE_CORRETIVOS:
            return self._classificar_raster_corretivo(nutriente, layer)
        combo_un_check = getattr(self, 'comboBox_unidade_valor_classificacao', None)
        if combo_un_check is not None and combo_un_check.isEnabled() and combo_un_check.currentText() == 't/ha':
            self.iface.messageBar().pushCritical(
                "Unidade incompatível",
                f"'t/ha' é só para NC e NG. Escolha a unidade de {nutriente} "
                "(mg/dm³, cmolc/dm³ ou mmolc/dm³)."
            )
            return False
        # Classes fixas do Boletim 100 (simbologia_b100.py): pH, P, K, Ca, Mg,
        # S, micronutrientes e MO — raster e pontos.
        from . import simbologia_b100 as _sb
        if boletim == 'Boletim 100' and nutriente in _sb.NUTRIENTES:
            return self._classificar_tabela_b100(nutriente, cultura, layer)

        # CTC (cmolc/dm³) — widget opcional, só usado quando
        # nutriente=='K' e boletim=='Boletim Cerrado' (Tabela 5 exige
        # CTC além do teor de K). Um único valor aplicado a toda a
        # camada/raster — se seus pontos têm CTC bem variável entre
        # si, isso é uma aproximação; para precisão total por ponto
        # seria necessário mapear um campo de CTC por feição, ainda
        # não implementado nesta tela.
        combo_ctc = getattr(self, 'doubleSpinBox_CTC_classificacao', None)
        CTC_valor_unico = combo_ctc.value() if combo_ctc is not None else None

        # Campo de CTC por feição (widget opcional) — só relevante pra
        # camada de PONTOS; um raster não tem "feições" com campo de
        # CTC por pixel, então nesse caso sempre usa o valor único
        # (doubleSpinBox_CTC_classificacao) como aproximação.
        combo_campo_ctc = getattr(self, 'comboBox_campo_CTC_classificacao', None)
        campo_CTC = ""
        if combo_campo_ctc is not None:
            texto = combo_campo_ctc.currentText()
            if texto and not texto.startswith("(nenhum"):
                campo_CTC = texto
        usa_ctc_por_feicao = bool(campo_CTC)

        if (
            boletim == 'Boletim Cerrado' and nutriente == 'K'
            and not usa_ctc_por_feicao
            and (CTC_valor_unico is None or CTC_valor_unico <= 0)
        ):
            self.iface.messageBar().pushCritical(
                "Erro",
                "Classificar K pelo Boletim Cerrado exige a CTC POTENCIAL do solo (T = SB + H+Al, "
                "cmolc/dm³ — geralmente a coluna chamada só 'CTC' no seu laudo, NÃO a CTC efetiva/"
                "'t' usada na gessagem): mapeie um campo de CTC por feição, ou informe um valor "
                "único maior que zero (Tabela 5 do Cerrado depende dela, além do teor de K)."
            )
            return

        # Campo que contém o valor do nutriente (widget opcional) — sem
        # ele, continua exigindo um campo com o MESMO nome do nutriente
        # (comportamento anterior). Com ele, você pode mapear qualquer
        # campo (ex.: 'K_mmolc' em vez de precisar se chamar 'K').
        combo_campo_valor = getattr(self, 'comboBox_campo_valor_classificacao', None)
        campo_valor = nutriente
        if combo_campo_valor is not None:
            texto = combo_campo_valor.currentText()
            if texto and not texto.startswith("(usar nome do nutriente"):
                campo_valor = texto

        # Unidade do campo de valor escolhido — só relevante pro K, que
        # é o único nutriente cuja unidade varia de verdade entre os
        # laudos (mg/dm³, cmolc/dm³ ou mmolc/dm³). Sem o widget, assume
        # 'mg/dm3' (comportamento anterior).
        combo_unidade_valor = getattr(self, 'comboBox_unidade_valor_classificacao', None)
        unidade_valor = combo_unidade_valor.currentText() if combo_unidade_valor is not None else 'mg/dm³'
        if nutriente == 'V%':
            unidade_valor = '%'  # V% é sempre porcentagem (o combo não tem mais '%')

        if nutriente == 'Ca':
            self.iface.messageBar().pushCritical(
                "Classificação indisponível",
                "Ca não pode ser classificado por teor isolado. Calcule e classifique V% "
                "usando Ca, Mg, K e H+Al."
            )
            return False
        if nutriente in ('Mg', 'S', 'V%') and boletim != 'Boletim 100':
            self.iface.messageBar().pushCritical(
                "Classificação indisponível",
                f"{nutriente} ainda não possui regra verificada implementada para {boletim}."
            )
            return False
        unidades_permitidas = {
            'Mg': ('mmolc/dm³', 'cmolc/dm³'),
            'S': ('mg/dm³',),
            'V%': ('%',),
        }
        if nutriente in unidades_permitidas and unidade_valor not in unidades_permitidas[nutriente]:
            permitidas = ' ou '.join(unidades_permitidas[nutriente])
            self.iface.messageBar().pushCritical(
                "Unidade incompatível",
                f"{nutriente} deve estar em {permitidas}; foi selecionado {unidade_valor}."
            )
            return False

        # Textura do solo (widget opcional) — usada só quando K precisa
        # ser convertido de mg/dm³/cmolc/dm³/mmolc/dm³ para mg/kg pro
        # Boletim Cerrado, via densidade aparente TÍPICA da classe
        # textural (ver DENSIDADE_TIPICA_POR_TEXTURA). É uma
        # aproximação (não a densidade real medida da amostra).
        combo_textura = getattr(self, 'comboBox_textura_solo_classificacao', None)
        textura_solo = combo_textura.currentText() if combo_textura is not None else ""
        textura_valida = textura_solo in DENSIDADE_TIPICA_POR_TEXTURA

        precisa_converter_via_textura = (
            nutriente == 'K' and boletim == 'Boletim Cerrado' and unidade_valor != 'mg/kg'
        )
        if precisa_converter_via_textura and not textura_valida:
            self.iface.messageBar().pushCritical(
                "Erro",
                f"A Tabela 5 do Boletim Cerrado exige K em mg/kg — o campo selecionado está em "
                f"'{unidade_valor}'. Selecione a textura do solo (widget 'Textura do solo') para "
                f"converter usando a densidade aparente típica da classe, ou informe o campo já "
                f"em mg/kg, ou use o Boletim 100 (que aceita mg/dm³ e mmolc/dm³ diretamente)."
            )
            return

        if nutriente == 'K' and boletim == 'Boletim 100' and unidade_valor == 'mg/kg':
            self.iface.messageBar().pushCritical(
                "Erro",
                "A tabela de K do Boletim 100 não tem faixas em mg/kg — só mg/dm³ ou mmolc/dm³. "
                "Troque a unidade selecionada, ou use o Boletim Cerrado com a textura do solo "
                "(que sabe converter mg/kg)."
            )
            return

        # Trava de segurança: se o NOME do campo escolhido sugerir uma
        # unidade diferente da selecionada em comboBox_unidade_valor_
        # classificacao (ex.: campo chamado "K mg/dm 3" com unidade
        # 'mg/kg' selecionada), avisa e cancela em vez de deixar passar
        # um erro de unidade silencioso — já aconteceu na prática.
        if nutriente == 'K':
            campo_lower = campo_valor.lower().replace(" ", "")
            sugestoes = {
                'mg/dm3': 'mg/dm³', 'mgdm3': 'mg/dm³', 'mg/dm³': 'mg/dm³',
                'mmolc': 'mmolc/dm³', 'cmolc': 'cmolc/dm³', 'mg/kg': 'mg/kg',
            }
            unidade_sugerida_pelo_nome = None
            for pista, unidade_correspondente in sugestoes.items():
                if pista.replace("/", "").replace("³", "3") in campo_lower.replace("/", "").replace("³", "3"):
                    unidade_sugerida_pelo_nome = unidade_correspondente
                    break
            if unidade_sugerida_pelo_nome is not None and unidade_sugerida_pelo_nome != unidade_valor:
                self.iface.messageBar().pushCritical(
                    "Erro",
                    f"O nome do campo '{campo_valor}' sugere que os valores estão em "
                    f"'{unidade_sugerida_pelo_nome}', mas você selecionou '{unidade_valor}' como "
                    f"unidade. Confira antes de continuar — usar a unidade errada gera uma "
                    f"classificação incorreta sem aviso. Se o nome do campo não corresponder ao "
                    f"conteúdo real, ignore esta mensagem e ajuste o código."
                )
                return

        if layer is None:
            self.iface.messageBar().pushCritical("Erro", "Selecione uma camada de entrada válida.")
            return

        # Fator de conversão a aplicar no valor bruto do campo, e
        # unidade a repassar pra classificar_nutriente() — só relevante
        # quando nutriente=='K'; pros demais, fator=1 (sem efeito).
        #
        # Dois caminhos possíveis pro K:
        #   - Boletim 100: aceita mg/dm3 OU mmolc/dm3 diretamente
        #     (cmolc/dm³ vira mmolc/dm³, x10, antes de classificar).
        #   - Boletim Cerrado: só aceita mg/kg. Se o campo já estiver
        #     em mg/kg, usa direto. Senão, converte mg/dm³/cmolc/dm³/
        #     mmolc/dm³ -> mg/dm³ -> mg/kg (dividindo pela densidade
        #     típica da textura escolhida) num fator só.
        fator_conversao_K = 1.0
        unidade_K_para_funcao = 'mg/dm3'
        if nutriente == 'K' and precisa_converter_via_textura:
            densidade = DENSIDADE_TIPICA_POR_TEXTURA[textura_solo]
            if unidade_valor == 'mg/dm³':
                fator_conversao_K = 1.0 / densidade
            elif unidade_valor == 'mmolc/dm³':
                fator_conversao_K = 39.1 / densidade
            elif unidade_valor == 'cmolc/dm³':
                fator_conversao_K = 391.0 / densidade
            unidade_K_para_funcao = 'mg/kg'
        elif nutriente == 'K':
            if unidade_valor == 'mmolc/dm³':
                unidade_K_para_funcao = 'mmolc/dm3'
            elif unidade_valor == 'cmolc/dm³':
                fator_conversao_K, unidade_K_para_funcao = 10.0, 'mmolc/dm3'
            elif unidade_valor == 'mg/kg':
                unidade_K_para_funcao = 'mg/kg'  # usado só no ramo Cerrado, já validado acima

        MAPA_CLASSE = {
            "Muito Baixo": 1, "Baixo": 1, "Médio": 2, "Médio (B-100)": 2,
            "Muito baixa": 1, "Baixa": 1, "Média": 2,
            "Bom": 2, "Alta": 3, "Muito alta": 3,
            "Alto": 3, "Muito Alto": 3, "Muito alto": 3, "Fora da faixa": 0,
        }
        if nutriente == 'V%':
            MAPA_CLASSE.update({
                'Muito baixa': 1, 'Baixa': 2, 'Média': 3,
                'Alta': 4, 'Muito alta': 5,
            })

        if isinstance(layer, QgsRasterLayer):
            path = layer.source()
            ds = gdal.Open(path)
            if ds is None:
                self.iface.messageBar().pushCritical("Erro", "Não foi possível abrir o raster selecionado.")
                return
            band = ds.GetRasterBand(1)
            nodata = band.GetNoDataValue()
            arr = band.ReadAsArray().astype(float)

            classes = np.zeros_like(arr, dtype=np.int16)
            valores_unicos = np.unique(arr[arr != nodata]) if nodata is not None else np.unique(arr)
            cache = {}
            try:
                for v in valores_unicos:
                    classe_txt = classificar_nutriente(
                        boletim, cultura, nutriente, float(v) * fator_conversao_K,
                        CTC=CTC_valor_unico, unidade_K=unidade_K_para_funcao,
                        unidade_valor=unidade_valor,
                    )
                    cache[v] = MAPA_CLASSE.get(classe_txt, 0)
            except ValueError as exc:
                self.iface.messageBar().pushCritical("Valor inválido", str(exc))
                return False

            mask_validos = (arr != nodata) if nodata is not None else np.ones_like(arr, dtype=bool)
            for v, cod in cache.items():
                classes[(arr == v) & mask_validos] = cod

            out_path_dir = tempfile.gettempdir()
            nutriente_seguro = "".join(c if c.isalnum() else "_" for c in nutriente)
            fd, out_path = tempfile.mkstemp(suffix=".tif", prefix=f"classificado_{nutriente_seguro}_", dir=out_path_dir)
            os.close(fd)  # libera o handle imediatamente; o GDAL vai sobrescrever este arquivo com o raster real
            driver = gdal.GetDriverByName('GTiff')
            out_ds = driver.Create(out_path, ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Int16)
            out_ds.SetGeoTransform(ds.GetGeoTransform())
            out_ds.SetProjection(ds.GetProjection())
            out_band = out_ds.GetRasterBand(1)
            out_band.WriteArray(classes)
            out_band.SetNoDataValue(0)
            out_band.FlushCache()
            out_ds = None
            ds = None

            out_layer = QgsRasterLayer(out_path, f"Classificado_{nutriente}")
            if out_layer.isValid():
                self._aplicar_estilo_classes_discretas(out_layer, cinco_classes=(nutriente == 'V%'))
                QgsProject.instance().addMapLayer(out_layer)
                codigos, quantidades = np.unique(classes[mask_validos], return_counts=True)
                nomes_codigo = (
                    {0: 'Não classificado', 1: 'Muito baixa', 2: 'Baixa', 3: 'Média', 4: 'Alta', 5: 'Muito alta'}
                    if nutriente == 'V%'
                    else {0: 'Não classificado', 1: 'Baixo', 2: 'Médio', 3: 'Alto'}
                )
                contagens = {
                    nomes_codigo.get(int(codigo), str(int(codigo))): int(quantidade)
                    for codigo, quantidade in zip(codigos, quantidades)
                }
                self._ultima_classificacao = {
                    'boletim': boletim, 'cultura': cultura, 'nutriente': nutriente,
                    'unidade': unidade_valor, 'camada': layer.name(),
                    'saida': out_layer.name(), 'tipo': 'Raster (pixels)',
                    'contagens': contagens,
                }

                # Camada adicional: polígono por pixel com legenda numérica
                # (Graduado) baseada nas faixas reais do boletim. Não deve
                # derrubar a classificação acima (já concluída com sucesso)
                # se algo falhar aqui.
                try:
                    def classificar_valor_raw(v_raw, _fator=fator_conversao_K, _CTC=CTC_valor_unico,
                                               _unidade_K=unidade_K_para_funcao, _unidade_valor=unidade_valor):
                        return classificar_nutriente(
                            boletim, cultura, nutriente, v_raw * _fator,
                            CTC=_CTC, unidade_K=_unidade_K, unidade_valor=_unidade_valor,
                        )
                    self._gerar_vetor_classificado_graduado(layer, arr, mask_validos, classificar_valor_raw, nutriente)
                except Exception as exc:
                    self.log_message(f"[AVISO] Falha ao gerar camada vetorial com legenda numérica: {exc}")

                self.iface.messageBar().pushSuccess("Classificação concluída", f"Raster classificado de {nutriente} gerado.")
                return True
            else:
                self.iface.messageBar().pushCritical("Erro", "Falha ao carregar o raster classificado.")
                return False

        elif isinstance(layer, QgsVectorLayer):
            from qgis.PyQt.QtCore import QVariant

            if campo_valor not in [f.name() for f in layer.fields()]:
                self.iface.messageBar().pushCritical(
                    "Erro", f"A camada de pontos selecionada não tem um campo chamado '{campo_valor}'."
                )
                return

            # Nunca grava no arquivo original — trabalha numa cópia em memória.
            layer = self._criar_copia_memoria(layer, "classificacao")

            campo_saida = f"classe_{nutriente}"
            if campo_saida not in [f.name() for f in layer.fields()]:
                layer.startEditing()
                sucesso = layer.dataProvider().addAttributes([self._criar_qgsfield(campo_saida, QVariant.String)])
                layer.updateFields()
                if not sucesso or layer.fields().indexFromName(campo_saida) < 0:
                    self.iface.messageBar().pushCritical(
                        "Erro", f"O provedor da camada recusou a criação do campo '{campo_saida}'."
                    )
                    layer.rollBack()
                    return
            elif not layer.isEditable():
                layer.startEditing()

            idx = layer.fields().indexFromName(campo_saida)
            contagens = {}
            invalidos = 0
            for feat in layer.getFeatures():
                try:
                    valor = float(feat[campo_valor]) * fator_conversao_K
                except (TypeError, ValueError):
                    invalidos += 1
                    continue

                CTC_ponto = CTC_valor_unico
                if usa_ctc_por_feicao:
                    try:
                        CTC_ponto = float(feat[campo_CTC])
                    except (TypeError, ValueError):
                        invalidos += 1
                        continue  # sem CTC nesse ponto -> não dá pra classificar K/Cerrado com precisão, pula

                try:
                    classe_txt = classificar_nutriente(
                        boletim, cultura, nutriente, valor, CTC=CTC_ponto,
                        unidade_K=unidade_K_para_funcao, unidade_valor=unidade_valor,
                    )
                except ValueError:
                    invalidos += 1
                    continue
                layer.changeAttributeValue(feat.id(), idx, classe_txt)
                contagens[classe_txt] = contagens.get(classe_txt, 0) + 1

            if not layer.commitChanges():
                self.iface.messageBar().pushCritical(
                    "Erro", "Não foi possível confirmar a classificação na camada em memória."
                )
                return False
            layer.triggerRepaint()
            if invalidos:
                contagens['Ignorados (nulos/inválidos)'] = invalidos
            self._ultima_classificacao = {
                'boletim': boletim, 'cultura': cultura, 'nutriente': nutriente,
                'unidade': unidade_valor, 'camada': layer.name(),
                'saida': layer.name(), 'tipo': 'Pontos (feições)',
                'contagens': contagens,
            }
            self.iface.messageBar().pushSuccess(
                "Classificação concluída", f"Campo '{campo_saida}' gravado em uma cópia em memória da camada de pontos."
            )
            self._atualizar_aba1_para_layer(layer)
            return True
        else:
            self.iface.messageBar().pushCritical("Erro", "Tipo de camada não suportado para classificação.")
            return False

    def showEvent(self, event):
        super().showEvent(event)
        # ao reabrir a janela, relê camadas e campos do projeto
        self.atualizar_listas()

    # ------------------------------------------------------------------
    # Atualização das listas de camadas e campos (sem fechar a janela)
    # ------------------------------------------------------------------
    def _ligar_atualizacao_automatica(self):
        """
        Conecta os avisos do projeto (camada adicionada, removida ou
        renomeada) a uma atualização das listas, com 0,3 s de espera para
        juntar várias camadas criadas de uma vez. Liga também o botão
        pushButton_atualizar (se existir no .ui), com o ícone de atualizar
        do QGIS.
        """
        from qgis.PyQt.QtCore import QTimer, QSize
        from qgis.core import QgsApplication
        self._timer_atualizar = QTimer(self)
        self._timer_atualizar.setSingleShot(True)
        self._timer_atualizar.setInterval(300)
        self._timer_atualizar.timeout.connect(self.atualizar_listas)
        self._conexoes_atualizar = []
        projeto = QgsProject.instance()
        for sinal in (projeto.layersAdded, projeto.layersRemoved):
            sinal.connect(self._agendar_atualizacao)
            self._conexoes_atualizar.append((sinal, self._agendar_atualizacao))
        projeto.layersAdded.connect(self._observar_nomes)
        self._conexoes_atualizar.append((projeto.layersAdded, self._observar_nomes))
        self._observar_nomes(list(projeto.mapLayers().values()))
        botao = getattr(self, 'pushButton_atualizar', None)
        if botao is not None:
            botao.setText('')
            botao.setIcon(QgsApplication.getThemeIcon('/mActionRefresh.svg'))
            botao.setIconSize(QSize(26, 26))
            botao.setToolTip("Atualizar camadas e campos do plugin (sem fechar a janela). As listas também "
                             "se atualizam sozinhas quando uma camada entra, sai ou é renomeada no projeto; "
                             "use o botão depois de criar ou editar campos numa camada que já existe.")
            botao.clicked.connect(lambda *_: self.atualizar_listas(aviso=True))

    def _observar_nomes(self, camadas):
        """Atualiza as listas também quando uma camada é renomeada."""
        for camada in camadas:
            try:
                camada.nameChanged.connect(self._agendar_atualizacao)
                self._conexoes_atualizar.append((camada.nameChanged, self._agendar_atualizacao))
            except Exception as erro:
                QgsMessageLog.logMessage(f"Aviso de renomeação não conectado: {erro}", "MapeadorCorretivos", Qgis.Info)

    def _agendar_atualizacao(self, *args):
        try:
            from qgis.PyQt import sip
            if sip.isdeleted(self):
                return
            self._timer_atualizar.start()
        except Exception as erro:
            QgsMessageLog.logMessage(f"Atualização automática das listas não agendada: {erro}", "MapeadorCorretivos", Qgis.Info)

    def desligar_atualizacao(self):
        """Desconecta os avisos do projeto (chamado ao descarregar o plugin)."""
        for sinal, slot in getattr(self, '_conexoes_atualizar', []):
            try:
                sinal.disconnect(slot)
            except Exception as erro:
                QgsMessageLog.logMessage(f"Aviso do projeto já estava desconectado: {erro}", "MapeadorCorretivos", Qgis.Info)
        self._conexoes_atualizar = []
        timer = getattr(self, '_timer_atualizar', None)
        if timer is not None:
            timer.stop()

    def atualizar_listas(self, *args, aviso=False):
        """
        Relê as camadas do projeto e os campos de todas as abas, mantendo a
        camada, o campo e as opções que estavam escolhidos em cada lista
        (quando ainda existem).
        """
        from qgis.PyQt.QtWidgets import QComboBox
        if getattr(self, '_atualizando_listas', False):
            return
        self._atualizando_listas = True
        try:
            combos = self.findChildren(QComboBox)
            estado = [(c, c.currentData(), c.currentText()) for c in combos]
            for nome in ('populate_layer_comboboxes', 'populate_classificacao_comboboxes',
                         'populate_hal_comboboxes', 'populate_calagem_lote_comboboxes',
                         'populate_npk_lote_comboboxes', 'popular_combos_relatorio_pdf',
                         'popular_combos_dose_raster'):
                metodo = getattr(self, nome, None)
                if metodo is None:
                    continue
                try:
                    metodo()
                except Exception as exc:
                    self.log_message(f"[AVISO] Atualização das listas ({nome}): {exc}")

            def restaurar():
                for combo, dado, texto in estado:
                    if combo.currentText() == texto and (dado is None or combo.currentData() == dado):
                        continue
                    i = combo.findData(dado) if dado is not None else -1
                    if i < 0 and texto:
                        i = combo.findText(texto)
                    if i >= 0:
                        combo.setCurrentIndex(i)
            # duas passadas: trocar a camada repopula os campos dependentes
            restaurar()
            restaurar()
        finally:
            self._atualizando_listas = False
        if aviso:
            self.iface.messageBar().pushInfo("mapeadorcorretivos2", "Camadas e campos atualizados.")

    # ------------------------------------------------------------------
    # Page — Dose interpolada (P2O5/K2O pixel a pixel pelo Boletim 100)
    # ------------------------------------------------------------------
    def popular_combos_dose_raster(self, *args):
        """Lista os rasters do projeto nos combos de P e K (sugere pelo nome)."""
        from qgis.core import QgsRasterLayer
        rasters = [c for c in QgsProject.instance().mapLayers().values()
                   if isinstance(c, QgsRasterLayer) and c.providerType() == 'gdal']

        def candidato(c):
            n = c.name().lower()
            # não sugerir mapas de dose/classificados (ex.: '_k' casaria com 'K2O')
            return not any(x in n for x in ('recorte', 'classificado', 'dose_', 'k2o', 'p2o5',
                                            'fosf', 'nc_t_ha', 'ng_t_ha'))

        for nome_combo, pistas in (('comboBox_raster_P_npk', ('p_resina', 'presina', '_p')),
                                   ('comboBox_raster_K_npk', ('k_cmolc', 'k_mmolc', '_k'))):
            combo = getattr(self, nome_combo, None)
            if combo is None:
                continue
            atual = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for c in rasters:
                combo.addItem(c.name(), c.id())
            i = combo.findData(atual) if atual else -1
            if i < 0:
                for pista in pistas:
                    i = next((k for k, c in enumerate(rasters)
                              if pista in c.name().lower() and candidato(c)), -1)
                    if i >= 0:
                        break
            combo.setCurrentIndex(i if i >= 0 else (0 if combo.count() else -1))
            combo.blockSignals(False)
        self._auto_unidade_K_raster()

    def _auto_unidade_K_raster(self, *args):
        """Raster de K com 'cmolc'/'mmolc'/'mg' no nome -> seleciona a unidade."""
        from .dose_raster import unidade_K_pelo_nome
        combo_k = getattr(self, 'comboBox_raster_K_npk', None)
        combo_u = getattr(self, 'comboBox_unidade_K_npk', None)
        if combo_k is None or combo_u is None:
            return
        unidade = unidade_K_pelo_nome(combo_k.currentText())
        if unidade:
            i = combo_u.findText(unidade)
            if i >= 0:
                combo_u.setCurrentIndex(i)

    @staticmethod
    def _ler_raster(camada, grade_ref=None):
        """(array float com NaN no nodata, geotransform, projeção); reamostra para grade_ref."""
        import numpy as np
        from osgeo import gdal
        ds = gdal.Open(camada.source())
        if ds is None:
            raise RuntimeError(f"Não foi possível abrir o raster '{camada.name()}'.")
        if grade_ref is not None:
            gt, proj, nx, ny = grade_ref
            if ds.GetGeoTransform() != gt or ds.RasterXSize != nx or ds.RasterYSize != ny:
                xmin, ymax = gt[0], gt[3]
                xmax, ymin = xmin + nx * gt[1], ymax + ny * gt[5]
                ds = gdal.Warp('', ds, format='MEM', outputBounds=(xmin, ymin, xmax, ymax),
                               width=nx, height=ny, dstSRS=proj, resampleAlg='bilinear',
                               dstNodata=-9999)
        banda = ds.GetRasterBand(1)
        nodata = banda.GetNoDataValue()
        arr = banda.ReadAsArray().astype(float)
        if nodata is not None:
            arr[arr == nodata] = np.nan
        return arr, ds.GetGeoTransform(), ds.GetProjection()

    @staticmethod
    def _gravar_raster(arr, gt, proj, prefixo):
        import tempfile
        import numpy as np
        from osgeo import gdal
        fd, caminho = tempfile.mkstemp(suffix='.tif', prefix=prefixo)
        os.close(fd)
        ny, nx = arr.shape
        ds = gdal.GetDriverByName('GTiff').Create(caminho, nx, ny, 1, gdal.GDT_Float32)
        ds.SetGeoTransform(gt)
        ds.SetProjection(proj)
        banda = ds.GetRasterBand(1)
        banda.WriteArray(np.where(np.isfinite(arr), arr, -9999).astype('float32'))
        banda.SetNoDataValue(-9999)
        banda.FlushCache()
        ds = None
        return caminho

    def gerar_doses_por_raster(self):
        """
        Botão "Gerar dose" (grupo Dose interpolada): aplica a tabela de NPK
        do Boletim 100 a cada pixel dos rasters de P e K e gera os mapas
        Dose_P2O5_<cultura>, Dose_K2O_<cultura> e (soja) Dose_P2O5fosf_<cultura>,
        cada um com sua camada _RecorteClassificado (uma classe por dose).
        Cultura, produtividade, unidade de K, resposta a N e N foliar vêm
        do grupo "Necessidade de N, P e K". Não altera o cálculo por pontos.
        """
        import numpy as np
        from qgis.core import QgsRasterLayer
        from qgis.PyQt.QtWidgets import QMessageBox
        from .classificacao_agronomica import TABELAS_NPK_B100, normalizar_classe_n_foliar
        from .dose_raster import k_para_mmolc, unidade_K_suspeita, calcular_doses, faixas_por_dose
        from .relatorio_pdf import PROP

        saida = getattr(self, 'Dose_resultado', None)
        projeto = QgsProject.instance()
        cam_P = projeto.mapLayer(self.comboBox_raster_P_npk.currentData())
        cam_K = projeto.mapLayer(self.comboBox_raster_K_npk.currentData())
        if not isinstance(cam_P, QgsRasterLayer) or not isinstance(cam_K, QgsRasterLayer):
            self.iface.messageBar().pushCritical(
                "Dose interpolada", "Escolha o raster de P e o raster de K (interpolados no Passo 1).")
            return
        cultura = self.comboBox_cultura_npk.currentText()
        if cultura not in TABELAS_NPK_B100:
            self.iface.messageBar().pushCritical("Dose interpolada", f"Cultura '{cultura}' sem tabela de NPK.")
            return
        produtividade = self.doubleSpinBox_produtividade_npk.value()
        if produtividade <= 0:
            self.iface.messageBar().pushCritical(
                "Dose interpolada", "Informe a produtividade esperada no grupo 'Necessidade de N, P e K'.")
            return
        resposta_n = None
        combo_resp = getattr(self, 'comboBox_resposta_n_milho', None)
        if cultura in ('Milho', 'Milho (silagem)') and combo_resp is not None:
            resposta_n = combo_resp.currentText()
        n_foliar = None
        combo_nf = getattr(self, 'comboBox_Nfoliar_cafe', None)
        if cultura == 'Café' and combo_nf is not None:
            n_foliar = normalizar_classe_n_foliar(combo_nf.currentText())
        unidade_K = self.comboBox_unidade_K_npk.currentText().strip() or 'mg/dm³'

        try:
            P, gt, proj = self._ler_raster(cam_P)
            K, _gt, _proj = self._ler_raster(cam_K, grade_ref=(gt, proj, P.shape[1], P.shape[0]))
        except Exception as exc:
            self.iface.messageBar().pushCritical("Dose interpolada", str(exc))
            return
        validos = np.isfinite(P) & np.isfinite(K)
        if not validos.any():
            self.iface.messageBar().pushCritical(
                "Dose interpolada", "Os rasters de P e K não se sobrepõem (confira se são da mesma área e SRC).")
            return

        mediana_K = float(np.median(K[validos]))
        if unidade_K_suspeita(mediana_K, unidade_K):
            resp = QMessageBox.question(
                self, "Confira a unidade de K",
                f"A mediana do raster de K é {mediana_K:.3g}, o que não combina com '{unidade_K}'.\n"
                "Valores típicos: cmolc/dm³ entre 0,02 e 2; mmolc/dm³ entre 0,2 e 20; mg/dm³ acima de 10.\n\n"
                "Continuar mesmo assim?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if resp != QMessageBox.Yes:
                return
        mediana_P = float(np.median(P[validos]))

        K_mmolc = k_para_mmolc(K, unidade_K)
        try:
            p2o5, k2o, fosf, n_min, n_max = calcular_doses(
                P, K_mmolc, validos, cultura, produtividade, resposta_n=resposta_n, n_foliar=n_foliar)
        except ValueError as exc:
            self.iface.messageBar().pushCritical("Dose interpolada", str(exc))
            return

        sufixo = {'Milho': 'milho', 'Soja': 'soja', 'Cana-de-Açúcar': 'cana', 'Café': 'cafe',
                  'Cana-de-Açúcar (soca)': 'soca', 'Café (formação)': 'cform',
                  'Milho (silagem)': 'msil'}.get(cultura, 'npk')
        area_pixel_ha = abs(gt[1] * gt[5]) / 10000.0
        mapas = [('P2O5', f"Dose_P2O5_{sufixo}", p2o5), ('K2O', f"Dose_K2O_{sufixo}", k2o)]
        if fosf is not None:
            mapas.append(('P2O5_fosf', f"Dose_P2O5fosf_{sufixo}", fosf))

        linhas_msg = [
            f"Doses pixel a pixel — Boletim 100, {cultura}, produtividade {produtividade:g} "
            f"({TABELAS_NPK_B100[cultura].get('unidade_produtividade', '')}).",
            f"P: '{cam_P.name()}' (mediana {mediana_P:.1f} mg/dm³). K: '{cam_K.name()}' em {unidade_K} "
            f"(mediana {mediana_K:.3g}; convertido para mmolc/dm³ para a tabela).",
        ]
        if n_min is not None:
            n_txt = f"{n_min:g}" if n_min == n_max else f"{n_min:g} a {n_max:g}"
            linhas_msg.append(f"N: {n_txt} kg/ha em toda a área (não depende do teor no solo; sem mapa).")
        gerados = 0
        for nutriente, nome, arr in mapas:
            com_dose = validos & np.isfinite(arr)
            sem_dose_ha = float((validos & ~np.isfinite(arr)).sum()) * area_pixel_ha
            if not com_dose.any():
                linhas_msg.append(f"{nome}: sem dose em nenhum pixel "
                                  f"(o Boletim 100 considera a produtividade irreal para esse P).")
                continue
            arr_dose = np.where(com_dose, arr, np.nan)
            caminho = self._gravar_raster(arr_dose, gt, proj, f"{nome}_")
            camada = QgsRasterLayer(caminho, nome)
            if not camada.isValid():
                linhas_msg.append(f"{nome}: falha ao gravar o raster.")
                continue
            projeto.addMapLayer(camada)
            doses = sorted(set(float(v) for v in np.unique(arr[com_dose])))
            faixas = faixas_por_dose(doses)

            def classificar(v, _doses=doses):
                return f"{min(_doses, key=lambda d: abs(d - v)):g} kg/ha"
            poligonos = self._gerar_vetor_classificado_graduado(
                camada, arr_dose, com_dose, classificar, nutriente,
                faixas_fixas=faixas, cores_fixas=None, unidade_rotulo='kg/ha')
            if poligonos is not None:
                poligonos.setCustomProperty(PROP + 'cultura', cultura)
                poligonos.setCustomProperty(PROP + 'unidade', 'kg/ha')
                poligonos.setCustomProperty(PROP + 'nutriente', nutriente)
                poligonos.setCustomProperty(PROP + 'origem', f"{cam_P.name()} + {cam_K.name()}")
                poligonos.setCustomProperty(
                    PROP + 'produtividade',
                    (f"{produtividade:g}".replace('.', ',') + " "
                     + TABELAS_NPK_B100[cultura].get('unidade_produtividade', '')).strip())
            area_por_dose = ", ".join(
                f"{d:g} kg/ha = {float((com_dose & (arr == d)).sum()) * area_pixel_ha:.1f} ha" for d in doses)
            texto = f"{nome}: {area_por_dose}."
            if sem_dose_ha > 0:
                texto += (f" ATENÇÃO: {sem_dose_ha:.1f} ha sem dose (produtividade irreal para o P desses "
                          f"pixels no Boletim 100) — revise a produtividade.")
            linhas_msg.append(texto)
            gerados += 1

        msg = "\n".join(linhas_msg)
        if saida is not None:
            saida.setPlainText(msg)
        self.log_message(msg.replace("\n", " "))
        if gerados:
            if hasattr(self, 'comboBox_pdf_classificado'):
                self.popular_combos_relatorio_pdf()
            self.iface.messageBar().pushSuccess(
                "Dose interpolada", f"{gerados} mapa(s) de dose gerado(s) a partir dos rasters de P e K.")

    def _src_aba1(self):
        """authid do SRC reconhecido na Aba 1 (camada de pontos), ou ''."""
        combo = getattr(self, 'comboBox_layer_points', None)
        camada = QgsProject.instance().mapLayer(combo.currentData()) if combo is not None else None
        return camada.crs().authid() if isinstance(camada, QgsVectorLayer) and camada.isValid() else ''

    def popular_combos_relatorio_pdf(self, *args, selecionar_id=None):
        """
        comboBox_pdf_classificado: só camadas com '_RecorteClassificado'
        no nome (a mais recente fica selecionada).
        comboBox_pdf_pontos: '(nenhuma)' + camadas de pontos.
        """
        from qgis.core import QgsWkbTypes
        combo_cls = getattr(self, 'comboBox_pdf_classificado', None)
        combo_pts = getattr(self, 'comboBox_pdf_pontos', None)
        camadas = list(QgsProject.instance().mapLayers().values())
        if combo_cls is not None:
            atual = selecionar_id or combo_cls.currentData()
            combo_cls.blockSignals(True)
            combo_cls.clear()
            classificadas = [c for c in camadas
                             if isinstance(c, QgsVectorLayer) and '_RecorteClassificado' in c.name()]
            for c in classificadas:
                combo_cls.addItem(c.name(), c.id())
            i = combo_cls.findData(atual) if atual else -1
            combo_cls.setCurrentIndex(i if i >= 0 else combo_cls.count() - 1)
            combo_cls.blockSignals(False)
            combo_cls.setToolTip("Camadas geradas pelo botão 'Gerar raster classificado' "
                                 "(nome terminando em _RecorteClassificado).")
        if combo_pts is not None:
            atual = combo_pts.currentData()
            combo_pts.blockSignals(True)
            combo_pts.clear()
            combo_pts.addItem("(nenhuma)", None)
            for c in camadas:
                if isinstance(c, QgsVectorLayer) and c.geometryType() == QgsWkbTypes.PointGeometry:
                    combo_pts.addItem(c.name(), c.id())
            i = combo_pts.findData(atual) if atual else -1
            combo_pts.setCurrentIndex(i if i >= 0 else 0)
            combo_pts.blockSignals(False)
        if combo_cls is not None and getattr(self, 'comboBox_valid_cruzada', None) is not None:
            if not getattr(self, '_valid_conectado', False):
                combo_cls.currentIndexChanged.connect(self._popular_combo_validacao)
                self._valid_conectado = True
            self._popular_combo_validacao()

    def _popular_combo_validacao(self, *args):
        """
        comboBox_valid_cruzada: '(nenhuma)' + as outras camadas classificadas do
        MESMO atributo e cultura da camada escolhida no comboBox_pdf_classificado
        (ex.: a de IDW quando a escolhida é a de krigagem). Com uma camada aqui,
        o botão gera o relatório de validação cruzada.
        """
        from .relatorio_pdf import PROP
        combo = getattr(self, 'comboBox_valid_cruzada', None)
        combo_cls = getattr(self, 'comboBox_pdf_classificado', None)
        if combo is None or combo_cls is None:
            return
        projeto = QgsProject.instance()
        base = projeto.mapLayer(combo_cls.currentData() or '')
        atual = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("(nenhuma)", None)
        if isinstance(base, QgsVectorLayer):
            chave = (base.customProperty(PROP + 'nutriente'), base.customProperty(PROP + 'cultura'))
            for c in projeto.mapLayers().values():
                if (isinstance(c, QgsVectorLayer) and c.id() != base.id() and '_RecorteClassificado' in c.name()
                        and (c.customProperty(PROP + 'nutriente'), c.customProperty(PROP + 'cultura')) == chave):
                    combo.addItem(c.name(), c.id())
        i = combo.findData(atual) if atual else -1
        combo.setCurrentIndex(i if i >= 0 else 0)
        combo.blockSignals(False)
        combo.setToolTip("Opcional: outra camada classificada do mesmo atributo e cultura (ex.: IDW × krigagem). "
                         "Com uma camada aqui, o PDF compara as duas interpolações e explica a validação cruzada.")

    def gerar_relatorio_pdf(self):
        """
        Gera o relatório A4 (cabeçalho, área por classe, mapa com legenda,
        norte, escala e grade) a partir da camada _RecorteClassificado
        escolhida, e exporta em PDF. O layout também fica no projeto.
        """
        import os
        from qgis.PyQt.QtWidgets import QFileDialog
        from .relatorio_pdf import PROP, montar_layout, exportar_pdf, camada_satelite

        projeto = QgsProject.instance()
        classes = projeto.mapLayer(self.comboBox_pdf_classificado.currentData())
        if not isinstance(classes, QgsVectorLayer) or not classes.isValid():
            self.iface.messageBar().pushCritical(
                "Relatório PDF",
                "Escolha a camada classificada (_RecorteClassificado). Gere uma antes com "
                "'Gerar raster classificado'."
            )
            return
        combo_pts = getattr(self, 'comboBox_pdf_pontos', None)
        pontos = projeto.mapLayer(combo_pts.currentData()) if (combo_pts is not None and combo_pts.currentData()) else None

        combo_vc = getattr(self, 'comboBox_valid_cruzada', None)
        if combo_vc is not None and combo_vc.currentData():
            outra = projeto.mapLayer(combo_vc.currentData())
            if isinstance(outra, QgsVectorLayer) and outra.isValid():
                self.gerar_relatorio_validacao(classes, outra, pontos)
                return

        # Metadados gravados na camada; camadas antigas usam a tela atual.
        meta = {k: classes.customProperty(PROP + k) for k in
                ('boletim', 'cultura', 'nutriente', 'unidade', 'origem', 'mascara_id', 'mascara_nome',
                 'data', 'src', 'produtividade')}
        aviso_meta = False
        if not meta.get('boletim'):
            aviso_meta = True
            combo_un = getattr(self, 'comboBox_unidade_valor_classificacao', None)
            meta.update({
                'boletim': self.comboBoletim.currentText(),
                'cultura': self.comboCultura.currentText(),
                'nutriente': self.comboNutriente.currentText(),
                'unidade': combo_un.currentText() if (combo_un is not None and combo_un.isEnabled()) else '',
                'origem': classes.name().replace('_RecorteClassificado', ''),
                'data': '',
            })
        area = projeto.mapLayer(meta.get('mascara_id') or '')
        if area is None:
            area = projeto.mapLayer(self.comboBox_layer_area.currentData()) if hasattr(self, 'comboBox_layer_area') else None
            if meta.get('mascara_nome') and area is not None and area.name() != meta.get('mascara_nome'):
                self.log_message(f"[AVISO] A máscara original ('{meta.get('mascara_nome')}') não está mais no "
                                 f"projeto; usei a área da Aba 1 ('{area.name()}').")
        satelite = camada_satelite(projeto)
        from qgis.core import QgsCoordinateReferenceSystem
        crs_grade = QgsCoordinateReferenceSystem(meta.get('src') or self._src_aba1() or classes.crs().authid())

        pasta = projeto.homePath() or os.path.expanduser('~')
        nome_sugerido = f"Relatorio_{meta.get('nutriente') or 'classificacao'}_{meta.get('cultura') or ''}.pdf"
        nome_sugerido = "".join(c if (c.isalnum() or c in '._-') else '_' for c in nome_sugerido)
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar relatório em PDF", os.path.join(pasta, nome_sugerido), "Arquivos PDF (*.pdf)"
        )
        if not caminho:
            return
        if not caminho.lower().endswith('.pdf'):
            caminho += '.pdf'

        try:
            layout = montar_layout(meta, classes, area=area, pontos=pontos, satelite=satelite,
                                   crs_grade=crs_grade)
            resultado = exportar_pdf(layout, caminho)
        except Exception as exc:
            self.iface.messageBar().pushCritical("Relatório PDF", f"Falha ao montar ou exportar o layout: {exc}")
            self.log_message(f"[ERRO] Relatório PDF: {exc}")
            return
        from qgis.core import QgsLayoutExporter
        if resultado != QgsLayoutExporter.Success:
            self.iface.messageBar().pushCritical(
                "Relatório PDF", f"O QGIS não conseguiu gravar o arquivo (código {resultado}). "
                                 "Verifique se o PDF não está aberto em outro programa."
            )
            return
        msg = f"Relatório salvo em {caminho}. O layout '{layout.name()}' ficou no projeto para ajustes."
        if aviso_meta:
            msg += (" Esta camada foi gerada antes da atualização do plugin: boletim, cultura, atributo e "
                    "unidade foram lidos da Aba 2 como estão agora — confira no PDF.")
        if satelite is None:
            msg += " Sem imagem de satélite no projeto: mapa sem fundo."
        self.iface.messageBar().pushSuccess("Relatório PDF", msg)
        self.log_message(msg)

    def gerar_relatorio_validacao(self, cls_a, cls_b, pontos=None):
        """
        Relatório "Validação cruzada" (relatorio_validacao.py): os dois mapas
        classificados do mesmo atributo, a comparação das classes entre as
        interpolações e a explicação da validação cruzada.
        """
        import os
        from qgis.PyQt.QtWidgets import QFileDialog, QApplication
        from qgis.PyQt.QtCore import Qt
        from qgis.core import QgsLayoutExporter, QgsCoordinateReferenceSystem
        from .relatorio_pdf import PROP, exportar_pdf, camada_satelite
        from .relatorio_validacao import montar_layout_validacao

        projeto = QgsProject.instance()
        chaves = ('boletim', 'cultura', 'nutriente', 'unidade', 'origem', 'mascara_id', 'mascara_nome', 'data', 'src')
        meta_a = {k: cls_a.customProperty(PROP + k) for k in chaves}
        meta_b = {k: cls_b.customProperty(PROP + k) for k in chaves}
        if not meta_a.get('nutriente') or meta_a.get('nutriente') != meta_b.get('nutriente'):
            self.iface.messageBar().pushCritical(
                "Validação cruzada",
                "As duas camadas precisam ser do mesmo atributo, classificadas pela Aba 2 desta versão do plugin "
                f"('{cls_a.name()}': {meta_a.get('nutriente') or '?'}; '{cls_b.name()}': {meta_b.get('nutriente') or '?'})."
            )
            return
        if meta_a.get('cultura') != meta_b.get('cultura') or meta_a.get('unidade') != meta_b.get('unidade'):
            self.iface.messageBar().pushWarning(
                "Validação cruzada", "As duas camadas foram classificadas com cultura ou unidade diferentes; "
                                     "confira as classes no PDF.")
        area = projeto.mapLayer(meta_a.get('mascara_id') or '') or projeto.mapLayer(meta_b.get('mascara_id') or '')
        if area is None and hasattr(self, 'comboBox_layer_area'):
            area = projeto.mapLayer(self.comboBox_layer_area.currentData())
        satelite = camada_satelite(projeto)
        crs_grade = QgsCoordinateReferenceSystem(meta_a.get('src') or self._src_aba1() or cls_a.crs().authid())

        pasta = projeto.homePath() or os.path.expanduser('~')
        nome = f"Relatorio_ValidacaoCruzada_{meta_a.get('nutriente') or ''}_{meta_a.get('cultura') or ''}.pdf"
        nome = "".join(c if (c.isalnum() or c in '._-') else '_' for c in nome)
        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar relatório de validação cruzada", os.path.join(pasta, nome), "Arquivos PDF (*.pdf)")
        if not caminho:
            return
        if not caminho.lower().endswith('.pdf'):
            caminho += '.pdf'
        caixa = getattr(self, 'textEdit_validacao', None)
        texto_tela = caixa.toPlainText() if caixa is not None else ''
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            layout, avisos = montar_layout_validacao(meta_a, cls_a, meta_b, cls_b, area=area, pontos=pontos,
                                                     satelite=satelite, crs_grade=crs_grade,
                                                     mensagem_tela=texto_tela)
            resultado = exportar_pdf(layout, caminho)
        except Exception as exc:
            self.iface.messageBar().pushCritical("Validação cruzada", f"Falha ao montar ou exportar o layout: {exc}")
            self.log_message(f"[ERRO] Relatório de validação cruzada: {exc}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        if resultado != QgsLayoutExporter.Success:
            self.iface.messageBar().pushCritical(
                "Validação cruzada", f"O QGIS não conseguiu gravar o arquivo (código {resultado}). "
                                     "Verifique se o PDF não está aberto em outro programa.")
            return
        msg = f"Relatório de validação cruzada salvo em {caminho}. O layout '{layout.name()}' ficou no projeto."
        if avisos:
            msg += " " + " ".join(avisos)
        self.iface.messageBar().pushSuccess("Validação cruzada", msg)
        self.log_message(msg)

    def gerar_pdf_classificacao(self):
        """Classifica a camada atual e exporta um resumo pelo btnGerarPDF."""
        from datetime import datetime
        from html import escape
        from qgis.PyQt.QtGui import QTextDocument
        from qgis.PyQt.QtPrintSupport import QPrinter
        from qgis.PyQt.QtWidgets import QFileDialog

        caminho, _ = QFileDialog.getSaveFileName(
            self, "Salvar classificação em PDF", "classificacao_agronomica.pdf",
            "Arquivos PDF (*.pdf)"
        )
        if not caminho:
            return
        if not caminho.lower().endswith('.pdf'):
            caminho += '.pdf'

        self._ultima_classificacao = None
        if not self.classificar_raster() or not self._ultima_classificacao:
            return

        resumo = self._ultima_classificacao
        linhas = ''.join(
            f"<tr><td>{escape(str(classe))}</td><td style='text-align:right'>{quantidade}</td></tr>"
            for classe, quantidade in sorted(resumo['contagens'].items())
        )
        observacao = {
            'Mg': 'Mg trocável; unidade normativa mmolc/dm³; camada de 0-20 cm.',
            'S': 'S-SO4; unidade normativa mg/dm³; camada de 0-20 cm. Avaliar também 20-40 cm para diagnóstico mais preciso.',
            'V%': 'Saturação por bases da camada arável, expressa em porcentagem.',
        }.get(resumo['nutriente'], '')
        html = f"""
        <html><body style="font-family:Arial; font-size:10pt">
          <h1>Classificação agronômica</h1>
          <p><b>Data:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}</p>
          <p><b>Boletim:</b> {escape(resumo['boletim'])}<br>
             <b>Cultura:</b> {escape(resumo['cultura'])}<br>
             <b>Atributo:</b> {escape(resumo['nutriente'])}<br>
             <b>Unidade:</b> {escape(resumo['unidade'])}<br>
             <b>Entrada:</b> {escape(resumo['camada'])}<br>
             <b>Saída:</b> {escape(resumo['saida'])}</p>
          <h2>Resumo ({escape(resumo['tipo'])})</h2>
          <table width="100%" cellspacing="0" cellpadding="5" border="1">
            <tr><th>Classe</th><th>Quantidade</th></tr>{linhas}
          </table>
          <p>{escape(observacao)}</p>
          <p><b>Fonte:</b> Boletim 100/IAC, edição 2022. O resultado é apoio à interpretação e não substitui validação agronômica de campo.</p>
        </body></html>
        """
        documento = QTextDocument(self)
        documento.setHtml(html)
        impressora = QPrinter(QPrinter.HighResolution)
        impressora.setOutputFormat(QPrinter.PdfFormat)
        impressora.setOutputFileName(caminho)
        try:
            documento.print_(impressora)
        except Exception as exc:
            self.iface.messageBar().pushCritical("Erro ao gerar PDF", str(exc))
            return
        if not os.path.isfile(caminho) or os.path.getsize(caminho) == 0:
            self.iface.messageBar().pushCritical("Erro ao gerar PDF", "O arquivo PDF não foi criado.")
            return
        self.iface.messageBar().pushSuccess("PDF gerado", caminho)

    # ------------------------------------------------------------------
    # Aba 3 — Processamento em Lote (Calagem)
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Aba 2 — Cálculo de H+Al (CTC − SB) e conversão de unidades
    # ------------------------------------------------------------------

    def populate_hal_comboboxes(self):
        """Popula a camada de pontos do groupBox_hal com as camadas de pontos do projeto."""
        self.comboBox_layer_hal.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.geometryType() == QgsWkbTypes.PointGeometry:
                self.comboBox_layer_hal.addItem(layer.name(), layer.id())
        self.popular_campos_hal()

    def popular_campos_hal(self):
        """
        Popula os combos de Ca, Mg, K, CTC e Al (opcional) com os campos
        da camada escolhida e pré-seleciona os campos cujo nome coincide
        com o atributo (ex.: 'ca', 'mg', 'k', 'ctc', 'al').
        """
        obrigatorios = {
            'ca': self.comboBox_campo_Ca_hal,
            'mg': self.comboBox_campo_Mg_hal,
            'k': self.comboBox_campo_K_hal,
            'ctc': self.comboBox_campo_CTC_hal,
        }
        combo_al = self.comboBox_campo_Al_hal
        for combo in list(obrigatorios.values()) + [combo_al]:
            combo.clear()

        layer = QgsProject.instance().mapLayer(self.comboBox_layer_hal.currentData())
        if not isinstance(layer, QgsVectorLayer):
            return

        campos_ordenados = sorted(set(interpretar_atributos(layer)))
        for nome, combo in obrigatorios.items():
            combo.addItems(campos_ordenados)
            for i, campo in enumerate(campos_ordenados):
                if campo.lower() == nome:
                    combo.setCurrentIndex(i)
                    break
        combo_al.addItem("")
        combo_al.addItems(campos_ordenados)
        for i, campo in enumerate(campos_ordenados):
            if campo.lower() == 'al':
                combo_al.setCurrentIndex(i + 1)
                break

    def calcular_hal(self):
        """
        Calcula a acidez potencial pela diferença entre a CTC a pH 7 e a
        soma de bases, H+Al = CTC − (Ca + Mg + K), com todos os atributos
        na unidade de origem escolhida em comboBox_unidade_hal, e grava os
        resultados numa cópia em memória da camada (o arquivo original não
        é alterado):

          - HAl_calc  : H+Al na unidade de origem
          - Ca_cmolc, Mg_cmolc, K_cmolc, HAl_cmolc : valores em cmolc/dm³
          - Al_cmolc  : Al em cmolc/dm³, quando houver campo de Al
          - per_m     : saturação por alumínio, m% = Al / (SB + Al) × 100,
                        com SB = Ca + Mg + K (quando houver campo de Al)

        Os campos *_cmolc podem ser usados diretamente no processamento em
        lote (Aba 3), que trabalha em cmolc/dm³ (unidade do K: cmolc/dm³).
        Pontos com H+Al calculado <= 0 são ignorados.
        """
        from qgis.PyQt.QtCore import QVariant

        layer_original = QgsProject.instance().mapLayer(self.comboBox_layer_hal.currentData())
        if not isinstance(layer_original, QgsVectorLayer) or not layer_original.isValid():
            self.iface.messageBar().pushCritical("Erro", "Selecione uma camada de pontos válida.")
            return

        campo_Ca = self.comboBox_campo_Ca_hal.currentText()
        campo_Mg = self.comboBox_campo_Mg_hal.currentText()
        campo_K = self.comboBox_campo_K_hal.currentText()
        campo_CTC = self.comboBox_campo_CTC_hal.currentText()
        campo_Al = self.comboBox_campo_Al_hal.currentText()
        if not all((campo_Ca, campo_Mg, campo_K, campo_CTC)):
            self.iface.messageBar().pushCritical(
                "Erro", "Selecione os campos de Ca, Mg, K e CTC antes de calcular."
            )
            return

        unidade = self.comboBox_unidade_hal.currentText()
        fator = 0.1 if unidade == 'mmolc/dm³' else 1.0

        layer = self._criar_copia_memoria(layer_original, "H+Al")

        novos_campos = ["HAl_calc", "Ca_cmolc", "Mg_cmolc", "K_cmolc", "HAl_cmolc"]
        if campo_Al:
            novos_campos += ["Al_cmolc", "per_m"]
        existentes = [f.name() for f in layer.fields()]
        para_adicionar = [
            self._criar_qgsfield(nome, QVariant.Double) for nome in novos_campos if nome not in existentes
        ]
        if para_adicionar:
            layer.dataProvider().addAttributes(para_adicionar)
            layer.updateFields()
        idx = self._resolver_indices_campos(layer, novos_campos)
        if idx is None:
            self.iface.messageBar().pushCritical("Erro", "Não foi possível criar os campos na cópia em memória.")
            return

        layer.startEditing()
        processados = 0
        erros = 0
        hal_invalido = 0
        erros_al = 0
        ctcs_hal = []
        for feat in layer.getFeatures():
            try:
                Ca = float(feat[campo_Ca])
                Mg = float(feat[campo_Mg])
                K = float(feat[campo_K])
                CTC = float(feat[campo_CTC])
            except (TypeError, ValueError):
                erros += 1
                continue

            fid = feat.id()
            # m% = Al / (SB + Al) × 100 (Ca, Mg, K e Al na mesma unidade; a
            # razão não depende da unidade). Gravado mesmo que o H+Al saia <= 0.
            if campo_Al:
                try:
                    Al = float(feat[campo_Al])
                    SB = Ca + Mg + K
                    if SB + Al > 0:
                        layer.changeAttributeValue(fid, idx["per_m"], round(Al / (SB + Al) * 100.0, 2))
                except (TypeError, ValueError):
                    pass

            HAl = CTC - (Ca + Mg + K)
            ctcs_hal.append(CTC)
            if HAl <= 0:
                hal_invalido += 1
                continue

            layer.changeAttributeValue(fid, idx["HAl_calc"], round(HAl, 2))
            layer.changeAttributeValue(fid, idx["Ca_cmolc"], round(Ca * fator, 3))
            layer.changeAttributeValue(fid, idx["Mg_cmolc"], round(Mg * fator, 3))
            layer.changeAttributeValue(fid, idx["K_cmolc"], round(K * fator, 3))
            layer.changeAttributeValue(fid, idx["HAl_cmolc"], round(HAl * fator, 3))
            if campo_Al:
                try:
                    layer.changeAttributeValue(fid, idx["Al_cmolc"], round(float(feat[campo_Al]) * fator, 3))
                except (TypeError, ValueError):
                    erros_al += 1
            processados += 1

        if not layer.commitChanges():
            self.iface.messageBar().pushCritical("Erro", "Falha ao gravar os cálculos na camada.")
            layer.rollBack()
            return
        layer.triggerRepaint()

        msg = (
            f"H+Al = CTC − (Ca + Mg + K) calculado em {processados} ponto(s), com os dados em {unidade}, "
            f"na cópia '{layer.name()}'. Campos gravados: {', '.join(novos_campos)}."
        )
        if erros:
            msg += f" {erros} ponto(s) ignorado(s) por Ca, Mg, K ou CTC ausentes."
        if hal_invalido:
            msg += f" {hal_invalido} ponto(s) ignorado(s) porque a CTC não superou a soma de bases (H+Al ≤ 0)."
        if erros_al:
            msg += f" {erros_al} valor(es) de Al ausentes."
        msg += (
            " Na Aba 3, use os campos *_cmolc e escolha cmolc/dm³ como unidade do K."
        )
        # Conferência da unidade pela CTC típica de solos agrícolas
        # (cerca de 3 a 25 cmolc/dm³ = 30 a 250 mmolc/dm³).
        if ctcs_hal:
            import statistics
            ctc_med = statistics.median(ctcs_hal)
            aviso_u = None
            if fator == 1.0 and ctc_med > 25:
                aviso_u = (f"A CTC mediana é {ctc_med:.1f}: valor típico de mmolc/dm³, mas a unidade escolhida foi "
                           f"cmolc/dm³. Se os dados estiverem em mmolc/dm³, rode de novo com essa opção — "
                           f"senão as doses de calcário e gesso saem 10 vezes maiores.")
            elif fator != 1.0 and ctc_med < 2.5:
                aviso_u = (f"A CTC mediana é {ctc_med:.2f}: valor típico de cmolc/dm³, mas a unidade escolhida foi "
                           f"mmolc/dm³. Confira a unidade dos dados.")
            if aviso_u:
                msg += " ATENÇÃO À UNIDADE: " + aviso_u
                self.iface.messageBar().pushWarning("Verifique a unidade", aviso_u)
        self.hal_resultado.setPlainText(msg)
        self.iface.messageBar().pushSuccess("Cálculo de H+Al concluído", msg)
        self.log_message(msg)

        # Disponibiliza a cópia na Aba 3 (já selecionada) e na Aba 1.
        self.populate_calagem_lote_comboboxes()
        i = self.comboBox_layer_calagem.findData(layer.id())
        if i >= 0:
            self.comboBox_layer_calagem.setCurrentIndex(i)
        self._atualizar_aba1_para_layer(layer)

    def populate_calagem_lote_comboboxes(self):
        """Popula a camada de pontos da Aba 3 com as camadas de pontos do projeto."""
        self.comboBox_layer_calagem.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.geometryType() == QgsWkbTypes.PointGeometry:
                self.comboBox_layer_calagem.addItem(layer.name(), layer.id())
        self.popular_campos_calagem_lote()

    def atualizar_vdesejado_por_cultura(self):
        """
        Preenche doubleSpinBox_Vdesejado_lote com o V% recomendado pelo
        Boletim 100 (2022) para a cultura escolhida em
        comboBox_cultura_vdesejado (widget opcional). O usuário pode
        ajustar o valor manualmente depois — isso só define um ponto
        de partida.
        """
        from .calculadora_agronomica import V_DESEJADO_POR_CULTURA
        cultura = self.comboBox_cultura_vdesejado.currentText()
        if cultura in V_DESEJADO_POR_CULTURA:
            self.doubleSpinBox_Vdesejado_lote.setValue(V_DESEJADO_POR_CULTURA[cultura])

    def popular_campos_calagem_lote(self):
        """Popula os campos da calagem/gessagem a partir da camada selecionada."""
        combos_obrigatorios = (
            self.comboBox_campo_Ca_calagem, self.comboBox_campo_Mg_calagem,
            self.comboBox_campo_K_calagem, self.comboBox_campo_HAl_calagem,
        )
        combos_opcionais = tuple(
            combo for combo in (
                getattr(self, 'comboBox_campo_Al_calagem', None),
                getattr(self, 'comboBox_campo_argila_calagem', None),
            ) if combo is not None
        )
        for combo in combos_obrigatorios + combos_opcionais:
            combo.clear()

        layer_id = self.comboBox_layer_calagem.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(layer, QgsVectorLayer):
            return

        campos_ordenados = sorted(set(interpretar_atributos(layer)))
        for combo in combos_obrigatorios:
            combo.addItems(campos_ordenados)
        for combo in combos_opcionais:
            combo.addItem("")
            combo.addItems(campos_ordenados)

    def atualizar_controles_gesso_lote(self):
        """Habilita argila/unidade somente nos dois métodos por argila."""
        combo_metodo = getattr(self, 'comboBox_metodo_gesso_lote', None)
        if combo_metodo is None:
            return
        usa_argila = combo_metodo.currentIndex() in (0, 1)
        for nome in ('comboBox_campo_argila_calagem', 'comboBox_unidade_argila_calagem'):
            widget = getattr(self, nome, None)
            if widget is not None:
                widget.setEnabled(usa_argila)
        # Anual/Perene só altera o método Sousa e Lobato (2004).
        combo_tipo = getattr(self, 'comboBox_tipocultura_gesso_lote', None)
        if combo_tipo is not None:
            combo_tipo.setEnabled(combo_metodo.currentIndex() == 1)

    def calcular_calagem_lote(self):
        """
        Calcula, para TODOS os pontos da camada selecionada, um
        diagnóstico agronômico completo a partir dos campos de Ca, Mg,
        K e H+Al mapeados pelo usuário, gravando os resultados como
        novos campos na cópia em memória:

          - SB          : soma de bases (cmolc/dm³)
          - CTC         : CTC total (cmolc/dm³)
          - V1_pct      : saturação por bases atual (%)
          - V2_pct      : saturação por bases desejada (%)
          - NC_t_ha     : necessidade de calagem (t/ha) para aplicar; nunca
                          negativa (0 quando V1 >= V2) — use este campo no mapa
          - NC_calc     : resultado puro da fórmula, inclusive negativo
                          (quanto a V% passou da meta), só para consulta
          - K_mmolc     : K normalizado para mmolc/dm³
          - Argila_pct  : argila normalizada para %, nos métodos 1 e 2
          - m_pct       : saturação por alumínio, quando houver campo Al
          - NG_t_ha     : necessidade de gesso (t/ha); 0 quando Indic_Gesso = 1
          - Indic_Gesso : indicação de gessagem pela cultura (camada
                          subsuperficial): 1 = não indicada, 2 = indicada
          - metodo_NG   : método usado para calcular NG

        Métodos de NG:
          1. NG(kg/ha) = Argila(g/kg) x 6 — Boletim 100 (Cantarella et al., 2022)
          2. NG(kg/ha) = 50 x Argila(%) anuais ou 75 x Argila(%) perenes
             — Sousa e Lobato (2004), conforme comboBox_tipocultura_gesso_lote
          3. NG(t/ha) = ((50 - V1) x CTC) / 50, CTC em cmolc/dm³, V1 e CTC da
             camada de 20-40 cm — Vitti et al. (2008)

        Depois de rodar, os campos numéricos gerados ficam disponíveis
        na Aba 1 para interpolar e gerar mapas de recomendação.
        """
        from qgis.core import QgsField
        from qgis.PyQt.QtCore import QVariant
        from .calculadora_agronomica import (
            necessidade_calagem, saturacao_por_bases,
            converter_K_para_mmolc, converter_argila_para_pct,
            calcular_ng_gesso,
        )
        from .classificacao_agronomica import (
            classificar_indicacao_calagem_superficial,
            classificar_indicacao_calagem_subsuperficial,
            classificar_indicacao_gessagem,
        )

        layer_id = self.comboBox_layer_calagem.currentData()
        layer_original = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(layer_original, QgsVectorLayer) or not layer_original.isValid():
            self.iface.messageBar().pushCritical("Erro", "Selecione uma camada de pontos válida.")
            return

        # Nunca grava no arquivo original — trabalha numa cópia em
        # memória, adicionada ao projeto (ver _criar_copia_memoria).
        layer = self._criar_copia_memoria(layer_original, "calagem")

        # Se o usuário selecionar como entrada uma saída de versão
        # anterior, remove somente da nova cópia os campos redundantes
        # de gessagem. A camada original permanece intocada.
        campos_gesso_legados = {
            "V_at_lote", "NC_calagem", "m_pct", "nec_gesso", "DG_metodo",
            "DG_gesso", "Argila_conv", "met_gesso",
        }
        indices_legados = [
            i for i, campo in enumerate(layer.fields())
            if campo.name() in campos_gesso_legados
        ]
        if indices_legados:
            if not layer.isEditable():
                layer.startEditing()
            if not layer.dataProvider().deleteAttributes(indices_legados):
                self.iface.messageBar().pushCritical(
                    "Erro", "Não foi possível remover campos redundantes da cópia em memória."
                )
                layer.rollBack()
                return
            layer.updateFields()

        campo_Ca = self.comboBox_campo_Ca_calagem.currentText()
        campo_Mg = self.comboBox_campo_Mg_calagem.currentText()
        campo_K = self.comboBox_campo_K_calagem.currentText()
        campo_HAl = self.comboBox_campo_HAl_calagem.currentText()

        if not all((campo_Ca, campo_Mg, campo_K, campo_HAl)):
            self.iface.messageBar().pushCritical(
                "Erro", "Selecione os campos de Ca, Mg, K e H+Al antes de calcular."
            )
            return

        v_desejado = self.doubleSpinBox_Vdesejado_lote.value()
        if v_desejado <= 0:
            self.iface.messageBar().pushCritical(
                "Erro", "Informe um 'V% desejado' maior que zero."
            )
            return

        # Fator de correção opcional (widget opcional). Estudos de campo
        # citados no material "Calagem e Gessagem" (Prof. Vinicius Filla,
        # FCAV/Unesp) mostram que a fórmula clássica de saturação por
        # bases costuma SUBESTIMAR a dose real necessária, sobretudo em
        # áreas de abertura (Fundação MS; Zancanaro, 2019), sugerindo
        # multiplicar o resultado por 1,8 a 2,0x nesses casos. Fica a
        # critério do usuário: padrão 1,0 (fórmula pura, sem ajuste).
        combo_fator = getattr(self, 'doubleSpinBox_fator_correcao_calagem', None)
        fator_correcao = combo_fator.value() if combo_fator is not None else 1.0
        if fator_correcao <= 0:
            fator_correcao = 1.0

        # --- Método de NG, argila e unidades ---
        combo_al = getattr(self, 'comboBox_campo_Al_calagem', None)
        combo_argila = getattr(self, 'comboBox_campo_argila_calagem', None)
        combo_metodo_gesso = getattr(self, 'comboBox_metodo_gesso_lote', None)
        combo_unidade_K = getattr(self, 'comboBox_unidade_K_calagem', None)
        combo_unidade_argila = getattr(self, 'comboBox_unidade_argila_calagem', None)

        # Unidade de origem do campo de K selecionado pelo usuário —
        # widget opcional. Sem ele, assume 'mg/dm3' (convenção mais
        # comum nos laboratórios brasileiros), como já era antes.
        unidade_K = 'mg/dm3'
        if combo_unidade_K is not None and combo_unidade_K.currentText() == 'cmolc/dm³':
            unidade_K = 'cmolc/dm3'

        # Unidade de origem do campo de Argila — widget opcional. Sem
        # ele, assume '%' (comportamento anterior). Muitos laudos de
        # laboratório reportam argila em g/kg (ex.: 385 g/kg = 38,5%) —
        # usar esse valor cru como se fosse "%" faz a fórmula/tabela de
        # gesso dar uma dose absurdamente alta.
        unidade_argila = '%'
        if combo_unidade_argila is not None and combo_unidade_argila.currentText() == 'g/kg':
            unidade_argila = 'g/kg'

        campo_Al = combo_al.currentText() if combo_al is not None else ""
        campo_argila = combo_argila.currentText() if combo_argila is not None else ""
        tem_al = bool(campo_Al)
        tem_argila = bool(campo_argila)

        # Profundidade da amostra (widget opcional — comboBox_profundidade_calagem,
        # itens "Superficial"/"Subsuperficial") e cultura (widget opcional já
        # existente, comboBox_cultura_vdesejado) — juntas decidem qual critério de
        # INDICAÇÃO de calagem do Boletim 100 aplicar ao V% (e m%, se disponível)
        # já calculado. Sem o combo de profundidade, mantém o comportamento
        # anterior (sempre "Superficial"), sem quebrar quem ainda não o adicionou
        # no .ui.
        combo_profundidade = getattr(self, 'comboBox_profundidade_calagem', None)
        # .strip(): o item "Subsuperficial" no .ui tem um espaço sobrando no
        # final ("Subsuperficial "), que faria a comparação exata abaixo
        # falhar silenciosamente e cair no caminho "Superficial" errado.
        profundidade_calagem = combo_profundidade.currentText().strip() if combo_profundidade is not None else 'Superficial'
        combo_cultura_indicacao = getattr(self, 'comboBox_cultura_vdesejado', None)
        cultura_indicacao = combo_cultura_indicacao.currentText() if combo_cultura_indicacao is not None else None

        metodo_ng = 'argila_6'
        if combo_metodo_gesso is not None:
            idx_metodo = combo_metodo_gesso.currentIndex()
            if idx_metodo == 1:
                metodo_ng = 'sousa_lobato_2004'
            elif idx_metodo == 2:
                metodo_ng = 'vitti_2008'
        combo_tipo_gesso = getattr(self, 'comboBox_tipocultura_gesso_lote', None)
        tipo_cultura_gesso = combo_tipo_gesso.currentText().strip() if combo_tipo_gesso is not None else 'Anual'
        rotulo_metodo_ng = {
            'argila_6': 'Boletim 100 - Argila (g/kg) x 6',
            'sousa_lobato_2004': f'Sousa e Lobato (2004) - {tipo_cultura_gesso}',
            'vitti_2008': 'Vitti et al. (2008) - V2 = 50%',
        }[metodo_ng]
        if metodo_ng == 'vitti_2008' and profundidade_calagem != 'Subsuperficial':
            self.iface.messageBar().pushWarning(
                "Gessagem — Vitti et al. (2008)",
                "Este método usa V1 e CTC da camada de 20–40 cm (ou 25–50 cm). "
                "A camada selecionada está marcada como 'Superficial'; nela, considere "
                "apenas o NC. O NG deve ser considerado somente no cálculo da camada "
                "de 20–40 cm."
            )

        if metodo_ng in ('argila_6', 'sousa_lobato_2004') and not tem_argila:
            self.iface.messageBar().pushCritical(
                "Erro",
                "O método de NG selecionado exige um campo de argila. "
                "Selecione o atributo e sua unidade (% ou g/kg), ou use "
                "'Vitti et al. (2008)'. Se estiver calculando a camada de 0–20 cm, "
                "considere apenas o NC; o NG deve ser considerado somente no cálculo "
                "da camada de 20–40 cm (ou 25–50 cm)."
            )
            return

        novos_campos = [
            ("SB", QVariant.Double),
            ("CTC", QVariant.Double),
            ("V1_pct", QVariant.Double),
            ("V2_pct", QVariant.Double),
            ("NC_t_ha", QVariant.Double),
            ("NC_calc", QVariant.Double),
            ("K_mmolc", QVariant.Double),
            ("NG_t_ha", QVariant.Double),
            ("metodo_NG", QVariant.String),
            ("Indic_Cal", QVariant.Int),
            ("Indic_Gesso", QVariant.Int),
        ]
        if tem_argila:
            novos_campos.append(("Argila_pct", QVariant.Double))
        if tem_al:
            novos_campos.append(("m_pct", QVariant.Double))

        # Ajustes da calagem pelo subsolo (Boletim 100, 2022) — só na camada
        # superficial de Café e Cana-de-Açúcar. A camada do subsolo (20-40 cm,
        # que para a cana vale como a de 25-50 cm) é reconhecida
        # automaticamente: mesmo local dos pontos e '20-40'/'25-50' no nome,
        # com os mesmos campos de Ca, Mg, K e H+Al escolhidos acima.
        #   Café (p. 169): V% do subsolo < 25 -> dose da camada arável x 1,5.
        #   Cana (p. 180): V% do subsolo < 50 ou m% > 30 -> somar a dose para
        #   elevar o subsolo a 70% de V%.
        ajuste_subsolo = (profundidade_calagem != 'Subsuperficial'
                          and cultura_indicacao in ('Café', 'Cana-de-Açúcar'))
        camada_sub, pares_sub = (None, {})
        if ajuste_subsolo:
            campos_sub = [campo_Ca, campo_Mg, campo_K, campo_HAl] + ([campo_Al] if tem_al else [])
            camada_sub, pares_sub = self._detectar_camada_subsolo(layer, campos_sub)
            nomes_sub = [f.name() for f in camada_sub.fields()] if camada_sub is not None else []
            if camada_sub is None or not all(c in nomes_sub for c in (campo_Ca, campo_Mg, campo_K, campo_HAl)):
                ajuste_subsolo = False
            else:
                novos_campos.append(("V_sub", QVariant.Double))
                if cultura_indicacao == 'Cana-de-Açúcar':
                    novos_campos.append(("NC_sub", QVariant.Double))
        n_ajuste_cafe = 0
        n_ajuste_cana = 0

        # PRNT do calcário (widget opcional doubleSpinBox_PRNT_calagem, em %);
        # sem ele, mantém 80%.
        spin_prnt = getattr(self, 'doubleSpinBox_PRNT_calagem', None)
        prnt_pct = spin_prnt.value() if (spin_prnt is not None and spin_prnt.value() > 0) else 80.0
        prnt_fracao = prnt_pct / 100.0
        ctcs_lote, ks_lote = [], []

        campos_existentes = [f.name() for f in layer.fields()]
        campos_para_adicionar = [
            self._criar_qgsfield(nome, tipo) for nome, tipo in novos_campos if nome not in campos_existentes
        ]

        if not layer.isEditable():
            layer.startEditing()

        if campos_para_adicionar:
            sucesso = layer.dataProvider().addAttributes(campos_para_adicionar)
            layer.updateFields()
            if not sucesso:
                erro_provider = layer.dataProvider().error().message() if layer.dataProvider().hasErrors() else ""
                nomes_campos = "/".join(f"'{n}'" for n, _ in novos_campos)
                self.iface.messageBar().pushCritical(
                    "Erro",
                    f"O provedor da camada recusou a criação dos campos {nomes_campos}. "
                    f"{erro_provider or 'Verifique se a camada permite edição de esquema (ex.: shapefile bloqueado, camada somente leitura).'}"
                )
                layer.rollBack()
                return

        idx = self._resolver_indices_campos(layer, [nome for nome, _ in novos_campos])
        if idx is None:
            self.iface.messageBar().pushCritical(
                "Erro",
                "Os campos foram aceitos pelo provedor, mas não foi possível localizá-los na "
                "camada mesmo tentando nomes truncados (limite de 10 caracteres em Shapefile). "
                "Tente fechar e reabrir a camada e rodar de novo, ou converta a camada para "
                "GeoPackage (.gpkg), que não tem esse limite de tamanho de nome."
            )
            layer.rollBack()
            return

        processados = 0
        erros = 0
        erros_ng = 0
        erros_al = 0
        erros_indicacao = 0
        erros_ind_gesso = 0
        n_gesso_indicado = 0
        n_gesso_nao_indicado = 0
        avalia_gesso = profundidade_calagem == 'Subsuperficial'

        for feat in layer.getFeatures():
            try:
                Ca = float(feat[campo_Ca])
                Mg = float(feat[campo_Mg])
                K = float(feat[campo_K])
                HAl = float(feat[campo_HAl])
            except (TypeError, ValueError):
                erros += 1
                continue

            # Normaliza K para mmolc/dm³ (unidade oficial do Boletim 100),
            # a partir da unidade de origem indicada pelo usuário
            # (comboBox_unidade_K_calagem, se existir; senão assume
            # mg/dm³). O valor em cmolc/dm³ usado nas somas internas
            # (V%, CTC, m%) é derivado diretamente do mmolc/dm³
            # (1 cmolc = 10 mmolc), garantindo que os dois caminhos de
            # conversão (mg/dm³ ou cmolc/dm³ de origem) cheguem sempre
            # no mesmo valor real de K.
            k_mmolc = converter_K_para_mmolc(K, unidade_K)
            k_cmolc = k_mmolc / 10.0
            sb = Ca + Mg + k_cmolc
            V_atual = saturacao_por_bases(Ca, Mg, k_cmolc, HAl)
            ctc_total = sb + HAl
            # NC_calc guarda o resultado puro da fórmula (negativo quando
            # V1 > V2); NC_t_ha é a dose a aplicar, nunca negativa — um valor
            # negativo, se interpolado, reduziria a dose dos pixels vizinhos.
            NC_calc = round(necessidade_calagem(V_atual, v_desejado, ctc_total, PRNT=prnt_fracao) * fator_correcao, 2)
            ctcs_lote.append(ctc_total); ks_lote.append(k_mmolc)
            NC = max(0.0, NC_calc)
            if ajuste_subsolo and feat.id() in pares_sub:
                fsub = pares_sub[feat.id()]
                try:
                    Ca_s = float(fsub[campo_Ca]); Mg_s = float(fsub[campo_Mg])
                    k_s = converter_K_para_mmolc(float(fsub[campo_K]), unidade_K) / 10.0
                    HAl_s = float(fsub[campo_HAl])
                    sb_s = Ca_s + Mg_s + k_s
                    V_sub = saturacao_por_bases(Ca_s, Mg_s, k_s, HAl_s)
                    ctc_s = sb_s + HAl_s
                    m_sub = None
                    if tem_al and campo_Al in fsub.fields().names():
                        Al_s = float(fsub[campo_Al])
                        m_sub = 100.0 * Al_s / (sb_s + Al_s) if (sb_s + Al_s) > 0 else 0.0
                    layer.changeAttributeValue(feat.id(), idx["V_sub"], round(V_sub, 3))
                    if cultura_indicacao == 'Café' and V_sub < 25:
                        NC = round(NC * 1.5, 2)
                        n_ajuste_cafe += 1
                    elif cultura_indicacao == 'Cana-de-Açúcar':
                        NC_sub = 0.0
                        if V_sub < 50 or (m_sub is not None and m_sub > 30):
                            NC_sub = round(max(0.0, necessidade_calagem(V_sub, 70.0, ctc_s, PRNT=prnt_fracao) * fator_correcao), 2)
                            NC = round(NC + NC_sub, 2)
                            n_ajuste_cana += 1
                        layer.changeAttributeValue(feat.id(), idx["NC_sub"], NC_sub)
                except (TypeError, ValueError):
                    pass
            # Cana-de-Açúcar (B-100, 2022, p. 180): elevar V% a 70%, "porém,
            # não menos que 1,5 t/ha do corretivo (PRNT = 100%)" — aplicado
            # em todos os pontos da camada superficial; com o PRNT de 80%
            # usado no cálculo, o mínimo equivale a 1,5 / 0,8 = 1,875 t/ha.
            if cultura_indicacao == 'Cana-de-Açúcar' and profundidade_calagem != 'Subsuperficial':
                NC = round(max(NC, 1.5 / prnt_fracao), 2)

            layer.changeAttributeValue(feat.id(), idx["SB"], round(sb, 3))
            layer.changeAttributeValue(feat.id(), idx["CTC"], round(ctc_total, 3))
            layer.changeAttributeValue(feat.id(), idx["V1_pct"], round(V_atual, 3))
            layer.changeAttributeValue(feat.id(), idx["V2_pct"], round(v_desejado, 3))
            layer.changeAttributeValue(feat.id(), idx["NC_t_ha"], NC)
            layer.changeAttributeValue(feat.id(), idx["NC_calc"], NC_calc)
            layer.changeAttributeValue(feat.id(), idx["K_mmolc"], round(k_mmolc, 3))
            layer.changeAttributeValue(feat.id(), idx["metodo_NG"], rotulo_metodo_ng)

            argila_pct = None
            if tem_argila:
                try:
                    argila_pct = converter_argila_para_pct(
                        feat[campo_argila], unidade_argila
                    )
                    layer.changeAttributeValue(
                        feat.id(), idx["Argila_pct"], round(argila_pct, 3)
                    )
                except (TypeError, ValueError):
                    erros_ng += 1

            m_pct = None
            Al = None
            if tem_al:
                try:
                    Al = float(feat[campo_Al])
                    ctc_efetiva = sb + Al
                    m_pct = 100.0 * Al / ctc_efetiva if ctc_efetiva > 0 else 0.0
                    layer.changeAttributeValue(feat.id(), idx["m_pct"], round(m_pct, 3))
                except (TypeError, ValueError):
                    erros_al += 1
                    m_pct = None
                    Al = None

            try:
                if profundidade_calagem == 'Subsuperficial':
                    if not cultura_indicacao:
                        raise ValueError("Selecione a cultura para a indicação subsuperficial.")
                    codigo_indicacao = classificar_indicacao_calagem_subsuperficial(
                        cultura_indicacao, V_atual, m_pct
                    )
                else:
                    codigo_indicacao = classificar_indicacao_calagem_superficial(V_atual, v_desejado)
                layer.changeAttributeValue(feat.id(), idx["Indic_Cal"], codigo_indicacao)
            except ValueError:
                erros_indicacao += 1

            try:
                ng_t_ha = calcular_ng_gesso(
                    metodo=metodo_ng,
                    argila_pct=argila_pct,
                    v1_pct=V_atual,
                    ctc_cmolc_dm3=ctc_total,
                    tipo_cultura=tipo_cultura_gesso,
                )
                # Indicação de gessagem pela cultura (só na camada
                # subsuperficial). Onde não há indicação, a dose é zero.
                if avalia_gesso:
                    try:
                        codigo_gesso = classificar_indicacao_gessagem(
                            cultura_indicacao, V_atual, m_sub=m_pct,
                            ca_sub_cmolc=Ca, al_sub_cmolc=Al,
                        )
                        layer.changeAttributeValue(feat.id(), idx["Indic_Gesso"], codigo_gesso)
                        if codigo_gesso == 1:
                            ng_t_ha = 0.0
                            n_gesso_nao_indicado += 1
                        else:
                            n_gesso_indicado += 1
                    except (TypeError, ValueError):
                        erros_ind_gesso += 1
                layer.changeAttributeValue(feat.id(), idx["NG_t_ha"], ng_t_ha)
            except (TypeError, ValueError):
                erros_ng += 1

            processados += 1

        if not layer.commitChanges():
            self.iface.messageBar().pushCritical("Erro", "Falha ao gravar os cálculos na camada.")
            layer.rollBack()
            return

        layer.triggerRepaint()

        campos_gravados = [
            "SB", "CTC", "V1_pct", "V2_pct", "NC_t_ha", "NC_calc", "K_mmolc",
            "NG_t_ha", "metodo_NG", "Indic_Cal", "Indic_Gesso",
        ]
        if tem_argila:
            campos_gravados.append("Argila_pct")
        if tem_al:
            campos_gravados.append("m_pct")
        msg = (
            f"{processados} ponto(s) processado(s) em uma cópia em memória ('{layer.name()}'). "
            f"Campos gravados: {', '.join(campos_gravados)}. "
            f"Indic_Cal = indicação de calagem ({profundidade_calagem}): "
            f"1 = meta atingida, 2 = calagem indicada."
        )
        if ajuste_subsolo:
            if cultura_indicacao == 'Café':
                msg += (
                    f" Subsolo reconhecido: '{camada_sub.name()}' ({len(pares_sub)} pontos pareados). "
                    f"{n_ajuste_cafe} ponto(s) com V% < 25 no subsolo tiveram a dose aumentada em 50% (V_sub = V% do subsolo)."
                )
            else:
                msg += (
                    f" Subsolo reconhecido: '{camada_sub.name()}' ({len(pares_sub)} pontos pareados), usado como a camada "
                    f"de 25–50 cm. {n_ajuste_cana} ponto(s) com V% < 50 ou m% > 30 no subsolo receberam a dose para "
                    f"elevar o subsolo a 70% (NC_sub), já somada em NC_t_ha."
                )
        elif profundidade_calagem != 'Subsuperficial' and cultura_indicacao in ('Café', 'Cana-de-Açúcar'):
            msg += (
                " Não encontrei a camada do subsolo (20–40 cm) com os mesmos campos de Ca, Mg, K e H+Al; "
                "os ajustes da calagem pelo subsolo não foram aplicados. Rode o cálculo de H+Al também na "
                "camada de 20–40 cm e deixe '20-40' no nome dela."
            )
        if cultura_indicacao == 'Cana-de-Açúcar' and profundidade_calagem != 'Subsuperficial':
            msg += (
                f" Cana-de-açúcar: NC_t_ha tem dose mínima de {1.5 / prnt_fracao:.2f} t/ha em todos os pontos "
                f"(1,5 t/ha de corretivo com PRNT 100%, Boletim 100, convertida para PRNT {prnt_pct:g}%)."
            )
        msg += f" NC calculada com PRNT de {prnt_pct:g}%."
        if ctcs_lote:
            import statistics
            ctc_med = statistics.median(ctcs_lote)
            if ctc_med > 25:
                aviso_u = (f" ATENÇÃO À UNIDADE: a CTC mediana ficou em {ctc_med:.1f} cmolc/dm³, valor muito alto "
                           f"para solos agrícolas — os campos provavelmente estão em mmolc/dm³, o que deixa as doses "
                           f"cerca de 10 vezes maiores. Rode o cálculo de H+Al com a opção mmolc/dm³ e use os campos *_cmolc.")
                msg += aviso_u
                self.iface.messageBar().pushWarning("Verifique as unidades", aviso_u.strip())
            k_med = statistics.median(ks_lote)
            if k_med > 15:
                aviso_k = (f" ATENÇÃO À UNIDADE DO K: o K mediano ficou em {k_med:.1f} mmolc/dm³ (acima de 15 é raro); "
                           f"confira a unidade escolhida para o campo de K.")
                msg += aviso_k
                self.iface.messageBar().pushWarning("Verifique a unidade do K", aviso_k.strip())
        if avalia_gesso:
            criterio_gesso = {
                'Cana-de-Açúcar': "Boletim 100: V% < 40 ou m% > 30 (amostra de 25–50 cm)",
                'Café': "Boletim 100: V% < 25 ou m% > 50 (amostra de 20–40 cm)",
                'Soja': "Vitti et al. (2008): V% < 35, Ca < 0,5, Al > 0,5 cmolc/dm³ ou m% > 20 (20–40 cm)",
                'Milho': "Vitti et al. (2008): V% < 35, Ca < 0,5, Al > 0,5 cmolc/dm³ ou m% > 20 (20–40 cm)",
            }.get(cultura_indicacao, "sem critério para a cultura selecionada")
            msg += (
                f" Indic_Gesso ({criterio_gesso}): 1 = não indicada (NG gravada como 0), "
                f"2 = indicada — {n_gesso_indicado} ponto(s) com gessagem indicada e "
                f"{n_gesso_nao_indicado} sem indicação."
            )
            if not tem_al:
                msg += " Sem campo de Al, os critérios de m% e Al não foram avaliados."
            if erros_ind_gesso:
                msg += f" {erros_ind_gesso} ponto(s) ficaram sem Indic_Gesso."
        else:
            msg += (
                " Indic_Gesso só é avaliada com a profundidade 'Subsuperficial' "
                "(a indicação de gessagem usa a análise do subsolo); nesta camada a NG não foi filtrada."
            )
        if erros:
            msg += f" {erros} ponto(s) ignorado(s) por dados ausentes/inválidos."
        if erros_ng:
            msg += f" {erros_ng} valor(es) de NG ficaram sem resultado por entrada inválida."
        if erros_al:
            msg += f" {erros_al} valor(es) de m% ficaram sem resultado por Al inválido."
        if erros_indicacao:
            msg += (
                f" {erros_indicacao} ponto(s) ficaram sem Indic_Cal (ex.: Milho sem critério "
                f"subsuperficial no Boletim 100, ou cultura/profundidade não selecionada)."
            )
        msg += " Já selecionei essa cópia na Aba 1 — escolha 'NC_t_ha' ou 'NG_t_ha' para gerar o mapa de recomendação."

        self.iface.messageBar().pushSuccess("Diagnóstico em lote concluído", msg)
        self.Calagem_lote_Resultado.setPlainText(msg)
        self.log_message(msg)
        self._atualizar_aba1_para_layer(layer)

    # ------------------------------------------------------------------
    # Aba 3 — Processamento em Lote (NPK, Milho — Boletim 100)
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Verificação do sistema de coordenadas (Aba 1)
    # ------------------------------------------------------------------
    def _verificar_src(self, camada_pontos, camada_area=None):
        """
        Confere o SRC antes de interpolar. Retorna (erro, avisos):
          - erro: texto quando não dá para interpolar (pontos e área em SRC
            diferentes: os interpoladores usam as coordenadas como estão);
          - avisos: SRC geográfico (graus) ou fuso UTM diferente do fuso
            em que a área está (distâncias ampliadas).
        """
        import re
        import math
        from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsPointXY
        avisos = []
        if camada_pontos is None:
            return None, avisos
        crs = camada_pontos.crs()
        if camada_area is not None and camada_area.crs() != crs:
            return (f"A camada de pontos ({crs.authid()}) e a de área ({camada_area.crs().authid()}) estão em "
                    f"sistemas de coordenadas diferentes. Reprojete as duas para o mesmo SRC métrico "
                    f"(ex.: SIRGAS 2000 / UTM) antes de interpolar."), avisos
        if crs.isGeographic():
            avisos.append(f"A camada de pontos está em coordenadas geográficas ({crs.authid()}, graus): "
                          f"distâncias, pixel e alcance ficam em graus. Reprojete para SIRGAS 2000 / UTM.")
            return None, avisos
        m = re.search(r'UTM zone (\d+)\s*([NS])', crs.description(), re.IGNORECASE)
        if m:
            fuso = int(m.group(1)); hemis = m.group(2).upper()
            ext = camada_pontos.extent()
            xf = QgsCoordinateTransform(crs, QgsCoordinateReferenceSystem('EPSG:4326'), QgsProject.instance())
            c = xf.transform(QgsPointXY(ext.center()))
            fuso_certo = int((c.x() + 180) // 6) + 1
            if fuso_certo != fuso:
                meridiano = -183 + 6 * fuso
                dlon = abs(c.x() - meridiano)
                ampl = 100.0 * ((math.radians(dlon) * math.cos(math.radians(c.y()))) ** 2) / 2.0
                epsg = f" (SIRGAS 2000: EPSG:{31960 + fuso_certo})" if hemis == 'S' and 17 <= fuso_certo <= 25 else ""
                avisos.append(
                    f"A área fica no fuso UTM {fuso_certo}{hemis}, mas a camada está no fuso {fuso}{hemis} "
                    f"({crs.authid()}): a {dlon:.1f}° do meridiano central, as distâncias ficam cerca de "
                    f"{ampl:.1f}% maiores. Para mais exatidão, use o fuso {fuso_certo}{hemis}{epsg}.".replace('.', ',', 2)
                )
        return None, avisos

    # ------------------------------------------------------------------
    # Aba 1 — ajuste automático do semivariograma e validação cruzada
    # ------------------------------------------------------------------
    def ajustar_parametros_interpolacao(self, *args):
        return self._executar_sem_clique_duplo(self._ajustar_parametros_interpolacao,
                                               "Ajustando o semivariograma e fazendo a validação cruzada...")

    def _ajustar_parametros_interpolacao(self):
        """
        Calcula o semivariograma experimental do campo escolhido na krigagem,
        ajusta os cinco modelos, escolhe o de menor erro na validação cruzada
        e preenche modelo, pepita, alcance e patamar; testa o IDW com potências
        1, 2 e 3 e preenche a potência de menor erro (ver ajuste_geoestatistico.py).
        """
        from qgis.PyQt.QtWidgets import QApplication
        from qgis.PyQt.QtCore import Qt
        from .ajuste_geoestatistico import ajustar_parametros

        layer = QgsProject.instance().mapLayer(self.comboBox_layer_points.currentData())
        campo = self.comboBox_field_z.currentText() or self.comboBox_field_z_2.currentText()
        if not isinstance(layer, QgsVectorLayer) or not campo:
            self.iface.messageBar().pushCritical("Erro", "Selecione a camada de pontos e o campo a interpolar.")
            return None
        area = QgsProject.instance().mapLayer(self.comboBox_layer_area.currentData()) if hasattr(self, 'comboBox_layer_area') else None
        erro, avisos = self._verificar_src(layer, area)
        if erro:
            self.iface.messageBar().pushCritical("Sistema de coordenadas", erro)
            return None
        if layer.crs().isGeographic():
            self.iface.messageBar().pushCritical("Sistema de coordenadas", avisos[0])
            return None
        xy, z = [], []
        for f in layer.getFeatures():
            if not f.hasGeometry():
                continue
            try:
                val = float(f[campo])
            except (TypeError, ValueError):
                continue
            p = f.geometry().asPoint()
            xy.append((p.x(), p.y())); z.append(val)
        n_viz = self.spinBox_neighbors.value() if self.spinBox_neighbors.value() > 0 else 16
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r = ajustar_parametros(xy, z, n_viz)
        except Exception as exc:
            self.iface.messageBar().pushCritical("Ajuste do semivariograma", str(exc))
            return None
        finally:
            QApplication.restoreOverrideCursor()

        k, i = r['krigagem'], r['idw']
        idx_modelo = self.comboBox_modelo.findText(k['modelo'])
        if idx_modelo >= 0:
            self.comboBox_modelo.setCurrentIndex(idx_modelo)
        self.spinBox_nugget.setValue(k['C0'])
        self.spinBox_range.setValue(k['alcance'])
        self.spinBox_sill.setValue(k['patamar'])
        if self.spinBox_neighbors.value() <= 0:
            self.spinBox_neighbors.setValue(16)
        self.spinBox_power.setValue(float(i['potencia']))
        j = self.comboBox_field_z_2.findText(campo)
        if j >= 0:
            self.comboBox_field_z_2.setCurrentIndex(j)

        from .relatorio_validacao import mensagem_validacao
        msg = mensagem_validacao(campo, r, avisos)
        self._ultima_validacao = {'campo': campo, 'pontos_id': layer.id(), 'msg': msg}
        self.iface.messageBar().pushSuccess("Ajuste automático concluído", msg)
        self.log_message(msg)
        caixa = getattr(self, 'textEdit_validacao', None)
        if caixa is not None:
            caixa.setPlainText(msg)
        return r

    # ------------------------------------------------------------------
    # Tabela de áreas por classe
    # ------------------------------------------------------------------
    def _area_ha(self, geom, crs):
        from qgis.core import QgsDistanceArea
        if crs.isGeographic():
            da = QgsDistanceArea()
            da.setSourceCrs(crs, QgsProject.instance().transformContext())
            da.setEllipsoid(QgsProject.instance().ellipsoid() or 'EPSG:7019')
            return da.measureArea(geom) / 10000.0
        return geom.area() / 10000.0

    def _resumo_areas_classes(self, poly_layer, rotulos):
        """Grava ROTULO e AREA_HA nos polígonos classificados e devolve o resumo por classe."""
        from qgis.core import QgsField
        from qgis.PyQt.QtCore import QVariant
        prov = poly_layer.dataProvider()
        novos = [QgsField(n, t) for n, t in (('ROTULO', QVariant.String), ('AREA_HA', QVariant.Double))
                 if poly_layer.fields().indexOf(n) < 0]
        if novos:
            prov.addAttributes(novos); poly_layer.updateFields()
        i_rot = poly_layer.fields().indexOf('ROTULO'); i_area = poly_layer.fields().indexOf('AREA_HA')
        soma = {}
        mudancas = {}
        for f in poly_layer.getFeatures():
            a = self._area_ha(f.geometry(), poly_layer.crs())
            c = f['CLASSE']
            soma[c] = soma.get(c, 0.0) + a
            mudancas[f.id()] = {i_rot: str(rotulos.get(c, c)), i_area: round(a, 4)}
        prov.changeAttributeValues(mudancas)
        total = sum(soma.values()) or 1.0
        linhas = [(c, str(rotulos.get(c, c)), soma[c], 100.0 * soma[c] / total) for c in sorted(soma)]
        texto = "; ".join(f"{r}: {a:.2f} ha ({p:.1f}%)" for _, r, a, p in linhas)
        return linhas, total, texto

    # ------------------------------------------------------------------
    # Reconhecimento automático de atributos e da camada do subsolo
    # ------------------------------------------------------------------
    _ALIASES_ATRIBUTOS = {
        'Zn': ('zn', 'zinco', 'zndtpa'),
        'B': ('b', 'boro', 'baguaquente', 'bagua'),
        'Mn': ('mn', 'manganes', 'mndtpa'),
        'Cu': ('cu', 'cobre', 'cudtpa'),
        'S': ('s', 'sso4', 'so4', 'enxofre', 'ss04'),
        'argila': ('argila', 'clay'),
    }

    @staticmethod
    def _normalizar_nome_campo(nome):
        import unicodedata
        n = unicodedata.normalize('NFKD', str(nome)).encode('ascii', 'ignore').decode().lower()
        return ''.join(c for c in n if c.isalnum())

    def _detectar_campo(self, layer, chave):
        """Procura na camada um atributo numérico pelo nome (ex.: 'zn', 'Zn_DTPA', 'zinco').
        Primeiro busca o nome exato; depois um nome que comece pelo apelido seguido de '_'."""
        from qgis.PyQt.QtCore import QVariant
        if layer is None:
            return ''
        aliases = self._ALIASES_ATRIBUTOS.get(chave, (chave.lower(),))
        numericos = [f.name() for f in layer.fields()
                     if f.type() in (QVariant.Int, QVariant.LongLong, QVariant.Double, QVariant.UInt, QVariant.ULongLong)]
        for f in numericos:
            if self._normalizar_nome_campo(f) in aliases:
                return f
        for f in numericos:
            base = str(f).lower().split('_')[0]
            if self._normalizar_nome_campo(base) in aliases and len(aliases[0]) > 1:
                return f
        return ''

    def _detectar_camada_subsolo(self, layer_sup, campos_necessarios=()):
        """
        Procura, entre as camadas de pontos do projeto, a camada do subsolo
        (20-40 cm; para a cana, vale como a de 25-50 cm) que corresponde à
        camada superficial: nome com '20-40', '20a40', '25-50' etc. e pontos
        nas mesmas coordenadas. Prefere a camada que tem os campos pedidos.
        Retorna (camada, {id do ponto superficial: feição do subsolo}).
        """
        import re
        import difflib
        from qgis.core import (QgsCoordinateTransform, QgsSpatialIndex, QgsGeometry,
                               QgsFeatureRequest)
        if layer_sup is None:
            return None, {}
        padrao = re.compile(r'(20\s*[-a_ ]?\s*40|25\s*[-a_ ]?\s*50)', re.IGNORECASE)
        feicoes_sup = [(f.id(), f.geometry()) for f in layer_sup.getFeatures() if f.hasGeometry()]
        if not feicoes_sup:
            return None, {}
        tol = 0.0001 if layer_sup.crs().isGeographic() else 10.0
        melhor = None
        for cand in QgsProject.instance().mapLayers().values():
            if cand is layer_sup or not isinstance(cand, QgsVectorLayer):
                continue
            if cand.geometryType() != QgsWkbTypes.PointGeometry or not padrao.search(cand.name()):
                continue
            nomes = [f.name() for f in cand.fields()]
            n_campos = sum(1 for c in campos_necessarios if c and c in nomes)
            xform = QgsCoordinateTransform(cand.crs(), layer_sup.crs(), QgsProject.instance())
            idx = QgsSpatialIndex()
            geoms = {}
            for f in cand.getFeatures():
                if not f.hasGeometry():
                    continue
                g = QgsGeometry(f.geometry())
                try:
                    g.transform(xform)
                except Exception as erro:
                    QgsMessageLog.logMessage(f"Ponto do subsolo ignorado (falha na reprojeção): {erro}", "MapeadorCorretivos", Qgis.Warning)
                    continue
                f.setGeometry(g)
                idx.addFeature(f)
                geoms[f.id()] = f
            pares = {}
            for fid, g in feicoes_sup:
                pt = g.asPoint()
                viz = idx.nearestNeighbor(pt, 1)
                if viz:
                    fs = geoms[viz[0]]
                    if fs.geometry().asPoint().distance(pt) <= tol:
                        pares[fid] = fs
            frac = len(pares) / len(feicoes_sup)
            if frac < 0.5:
                continue
            # Desempate: nome mais parecido com o da camada superficial
            # trocando a profundidade (ex.: 'Area y_Camada 0-20 ... - H+Al' ->
            # 'Area y_Camada 20-40 ... - H+Al'), depois o nome mais curto.
            nome_sup = re.sub(r'0\s*[-a_ ]?\s*(20|25)', 'XX', layer_sup.name())
            nome_cand = padrao.sub('XX', cand.name())
            semelhanca = difflib.SequenceMatcher(None, nome_sup, nome_cand).ratio()
            chave = (n_campos, round(frac, 2), round(semelhanca, 3), -len(cand.name()))
            if melhor is None or chave > melhor[0]:
                melhor = (chave, cand, pares)
        if melhor is None:
            return None, {}
        return melhor[1], melhor[2]

    def atualizar_rotulo_produtividade_npk(self, *args):
        """Ajusta o rótulo do campo de produtividade à unidade da cultura do NPK."""
        combo = getattr(self, 'comboBox_cultura_npk', None)
        rotulo = getattr(self, 'label_49', None)
        if combo is None or rotulo is None:
            return
        textos = {
            'Milho': 'Produtividade esperada (t/ha de grãos)',
            'Soja': 'Produtividade esperada (t/ha de grãos)',
            'Milho (silagem)': 'Produtividade de silagem (t/ha de massa fresca)',
            'Cana-de-Açúcar': 'Produtividade esperada (t/ha de colmos)',
            'Cana-de-Açúcar (soca)': 'Produtividade esperada (t/ha de colmos)',
            'Café': 'Produtividade (kg/ha de café beneficiado)',
            'Café (formação)': 'Idade da lavoura (anos, 0 a 3)',
        }
        rotulo.setText(textos.get(combo.currentText(), 'Produtividade esperada'))
        # A classe de N foliar só vale para o café em produção.
        combo_nf = getattr(self, 'comboBox_Nfoliar_cafe', None)
        if combo_nf is not None:
            combo_nf.setEnabled(combo.currentText() == 'Café')
        # A classe de resposta a nitrogênio só vale para o milho (grão e silagem);
        # nas outras culturas o N vem de outra regra e o combo fica cinza.
        eh_milho = combo.currentText() in ('Milho', 'Milho (silagem)')
        for nome in ('comboBox_resposta_n_milho', 'label_59'):
            widget = getattr(self, nome, None)
            if widget is not None:
                widget.setEnabled(eh_milho)
                widget.setToolTip("" if eh_milho else
                                  "Só para milho. Soja: N = 0 (inoculação); cana: faixa fixa ou "
                                  "produtividade; café: N foliar.")

    def popular_fontes_npk(self):
        """
        Preenche os combos de fonte de N, P e K (comboBox_fonte_N/P/K_npk, se
        existirem no .ui) com as fontes de fontes_fertilizantes.py. O teor usado
        é a garantia mínima do MAPA (KCl: 60%), mostrada na dica do combo.
        """
        from qgis.PyQt.QtCore import Qt
        from .fontes_fertilizantes import FONTES, ORDEM, garantia_texto, FONTES_PRODUTO_ATIVAS
        padrao = {'N': 'Ure', 'P': 'MAP', 'K': 'KCl'}
        for nut in ('N', 'P', 'K'):
            combo = getattr(self, f'comboBox_fonte_{nut}_npk', None)
            if combo is None:
                continue
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("(não converter em produto)", None)
            for cod in ORDEM[nut]:
                combo.addItem(FONTES[cod]['nome'], cod)
                combo.setItemData(combo.count() - 1, garantia_texto(cod), Qt.ToolTipRole)
            combo.setCurrentIndex(max(0, combo.findData(padrao[nut])))
            combo.blockSignals(False)
            combo.setToolTip("Fonte comercial; teor = garantia mínima do MAPA (IN SDA nº 39/2018), "
                             "exceto KCl com 60% de K2O.")
            if not FONTES_PRODUTO_ATIVAS:
                combo.setEnabled(False)
                combo.setToolTip("Conversão em produto desativada temporariamente.")

    def populate_npk_lote_comboboxes(self):
        """Popula a camada de pontos e a lista de culturas com tabela NPK conferida."""
        from .classificacao_agronomica import TABELAS_NPK_B100

        self.comboBox_layer_npk_lote.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.geometryType() == QgsWkbTypes.PointGeometry:
                self.comboBox_layer_npk_lote.addItem(layer.name(), layer.id())

        combo_cultura = getattr(self, 'comboBox_cultura_npk', None)
        if combo_cultura is not None:
            combo_cultura.clear()
            combo_cultura.addItems(sorted(TABELAS_NPK_B100.keys()))

        self.popular_campos_npk_lote()

    def popular_campos_npk_lote(self):
        """Popula os combos de campo (P, K) com os campos numéricos da camada selecionada."""
        combos = (self.comboBox_campo_P_npk, self.comboBox_campo_K_npk)
        for combo in combos:
            combo.clear()

        layer_id = self.comboBox_layer_npk_lote.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(layer, QgsVectorLayer):
            return

        campos_ordenados = sorted(set(interpretar_atributos(layer)))
        for combo in combos:
            combo.addItems(campos_ordenados)

    def calcular_npk_lote(self):
        """
        Calcula a recomendação de N, P2O5 e K2O (kg/ha) para TODOS os
        pontos da camada selecionada, seguindo as tabelas do Boletim
        100 (2022) da cultura escolhida em 'comboBox_cultura_npk' (se
        esse widget existir; caso contrário assume Milho) — teor de P
        e K do solo cruzados com a produtividade esperada informada.

        IMPORTANTE: só Milho, Soja, Cana-de-Açúcar e Café (cafeeiro em
        produção) têm tabela conferida contra o Boletim 100 nesta
        versão do plugin (ver TABELAS_NPK_B100 em
        classificacao_agronomica.py). Atenção às unidades da
        'produtividade esperada', que mudam por cultura:
          - Milho/Soja: t/ha de GRÃOS
          - Cana-de-Açúcar: t/ha de COLMOS
          - Café: kg/ha de CAFÉ BENEFICIADO (escala bem maior — até
            milhares; NÃO é t/ha)
        Café tem uma regra adicional: em solos com P > 80 mg/dm³ ou
        K > 6,0 mmolc/dm³, o Boletim 100 manda não aplicar o nutriente
        correspondente (aplicado automaticamente).

        Os nomes dos campos gravados levam o nome da cultura como
        sufixo (ver SUFIXO_CULTURA_NPK: milho/soja/cana/cafe), para permitir
        rodar o cálculo de mais de uma cultura na mesma camada sem uma
        sobrescrever os resultados da outra:
          - N_milho / N_soja : valor único de N (kg/ha), quando a
            cultura tem N fixo ou por classe de resposta na tabela.
          - N_cana_min / N_cana_max : Cana-de-Açúcar tem uma FAIXA real
            de N (30 kg/ha de plantio, fixo, + 30 a 60 kg/ha de
            cobertura, conforme argila/sistema de preparo/expectativa
            de produtividade — nota de rodapé da Tabela 3). Como não
            há uma fórmula exata pra escolher um ponto dentro dessa
            faixa, gravamos os dois limites em campos separados
            (60 e 90 kg/ha) em vez de um valor único.
          - N_cafe : não gravado (Café não tem N coberto nesta versão).
          - P2O5_milho / P2O5_soja / P2O5_cana / P2O5_cafe : recomendação
            de P2O5 (kg/ha). Fica vazio (nulo) quando a combinação
            produtividade x classe de P não consta na tabela (o
            próprio boletim considera essa meta de produtividade
            irreal para esse solo).
          - K2O_milho / K2O_soja / K2O_cana / K2O_cafe : recomendação de K2O (kg/ha).

        (A unidade, kg/ha, não entra no nome do campo para caber no
        limite de 10 caracteres do Shapefile/.dbf junto com o nome da
        cultura — 'P2O5_milho' e 'N_cana_min'/'N_cana_max' já usam os
        10 caracteres cheios. Fica documentada aqui e na mensagem de
        resultado.)
        """
        from qgis.core import QgsField
        from qgis.PyQt.QtCore import QVariant
        from .classificacao_agronomica import (
            recomendar_npk_boletim100, TABELAS_NPK_B100, fosfatagem_boletim100,
            enxofre_milho_boletim100, k2o_cultura_subsequente_silagem,
            micronutrientes_boletim100, enxofre_subsolo_boletim100, normalizar_classe_n_foliar,
        )
        from .calculadora_agronomica import converter_argila_para_pct

        SUFIXO_CULTURA_NPK = {
            'Milho': 'milho',
            'Soja': 'soja',
            'Cana-de-Açúcar': 'cana',
            'Café': 'cafe',
            'Cana-de-Açúcar (soca)': 'soca',
            'Café (formação)': 'cform',
            'Milho (silagem)': 'msil',
        }

        layer_id = self.comboBox_layer_npk_lote.currentData()
        layer_original = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(layer_original, QgsVectorLayer) or not layer_original.isValid():
            self.iface.messageBar().pushCritical("Erro", "Selecione uma camada de pontos válida.")
            return

        combo_cultura = getattr(self, 'comboBox_cultura_npk', None)
        cultura = combo_cultura.currentText() if combo_cultura is not None else 'Milho'
        if cultura not in TABELAS_NPK_B100:
            self.iface.messageBar().pushCritical(
                "Erro",
                f"Cultura '{cultura}' não tem tabela de NPK conferida contra o Boletim 100. "
                f"Culturas disponíveis: {', '.join(sorted(TABELAS_NPK_B100))}."
            )
            return

        # Nunca grava no arquivo original — trabalha numa cópia em memória.
        layer = self._criar_copia_memoria(layer_original, f"npk_{cultura}")

        campo_P = self.comboBox_campo_P_npk.currentText()
        campo_K = self.comboBox_campo_K_npk.currentText()
        if not campo_P or not campo_K:
            self.iface.messageBar().pushCritical("Erro", "Selecione os campos de P e K antes de calcular.")
            return

        # Unidade do campo de K (widget opcional comboBox_unidade_K_npk).
        # As tabelas do Boletim 100 usam K em mmolc/dm³; o valor é
        # convertido antes da consulta. Sem o widget, mantém mg/dm³.
        combo_unidade_K_npk = getattr(self, 'comboBox_unidade_K_npk', None)
        texto_unidade_K_npk = combo_unidade_K_npk.currentText().strip() if combo_unidade_K_npk is not None else 'mg/dm³'
        texto_unidade_K_npk = texto_unidade_K_npk or 'mg/dm³'
        if texto_unidade_K_npk.startswith('mmolc'):
            unidade_K_npk, fator_K_npk = 'mmolc/dm3', 1.0
        elif texto_unidade_K_npk.startswith('cmolc'):
            unidade_K_npk, fator_K_npk = 'mmolc/dm3', 10.0
        else:
            unidade_K_npk, fator_K_npk = 'mg/dm3', 1.0

        produtividade = self.doubleSpinBox_produtividade_npk.value()
        if produtividade <= 0:
            self.iface.messageBar().pushCritical("Erro", "Informe uma 'Produtividade esperada' maior que zero.")
            return

        sufixo = SUFIXO_CULTURA_NPK[cultura]
        campo_P2O5_nome = f"P2O5_{sufixo}"
        campo_K2O_nome = f"K2O_{sufixo}"

        # 'resposta_n' só se aplica ao Milho (Tabela 2: N por
        # produtividade x "classe de resposta a nitrogênio", um
        # julgamento de manejo da área, não uma medição de solo — ver
        # docstring de recomendar_npk_boletim100). Widget opcional.
        resposta_n = None
        combo_resposta_n = getattr(self, 'comboBox_resposta_n_milho', None)
        if cultura in ('Milho', 'Milho (silagem)') and combo_resposta_n is not None:
            resposta_n = combo_resposta_n.currentText()

        tabela_cultura = TABELAS_NPK_B100[cultura]
        tem_n_faixa = 'N_faixa' in tabela_cultura  # só Cana, por enquanto
        tem_n_fixo = tabela_cultura.get('N_fixo') is not None
        tem_n_por_resposta = 'N_por_resposta' in tabela_cultura
        tem_n_por_produtividade = 'N_por_produtividade' in tabela_cultura
        gravar_n_faixa = tem_n_faixa
        # N do café em produção pela classe de N foliar (widget opcional
        # comboBox_Nfoliar_cafe). Sem ele, ou em "Não informado", o N do café
        # não é calculado: o N foliar não faz parte da análise de solo.
        n_foliar = None
        if cultura == 'Café':
            combo_nf = getattr(self, 'comboBox_Nfoliar_cafe', None)
            n_foliar = normalizar_classe_n_foliar(combo_nf.currentText()) if combo_nf is not None else None
        gravar_n_unico = (tem_n_fixo or tem_n_por_produtividade or (tem_n_por_resposta and resposta_n is not None)
                          or n_foliar is not None)

        if cultura == 'Café (formação)' and not 0 <= produtividade <= 3:
            self.iface.messageBar().pushCritical(
                "Erro",
                "Café (formação): informe a idade da lavoura (0 a 3 anos) no campo de produtividade. "
                "A partir do 3º ano, use 'Café' (em produção)."
            )
            return

        # Campos extras do Boletim 100 (2022):
        #   P2O5_fosf : fosfatagem (soja P <= 6; cana-planta P < 7, pela argila)
        #   S_<cult>  : enxofre do milho (20 ou 40 kg/ha de S)
        #   K2O_subs  : K2O a repor na cultura seguinte ao milho para silagem
        gravar_fosfatagem = cultura in ('Soja', 'Cana-de-Açúcar')
        gravar_s_milho = cultura in ('Milho', 'Milho (silagem)')
        gravar_k_subsequente = cultura == 'Milho (silagem)'
        campo_S_nome = f"S_{sufixo}"
        campo_argila_npk = ''
        unidade_argila_npk = '%'
        if cultura == 'Cana-de-Açúcar':
            combo_argila_npk = getattr(self, 'comboBox_campo_argila_npk', None)
            campo_argila_npk = combo_argila_npk.currentText() if combo_argila_npk is not None else ''
            combo_un_arg_npk = getattr(self, 'comboBox_unidade_argila_npk', None)
            if combo_un_arg_npk is not None and combo_un_arg_npk.currentText().strip().startswith('g'):
                unidade_argila_npk = 'g/kg'
        fosfatagem_sem_argila = 0

        campo_N_min_nome = f"N_{sufixo}_min"
        campo_N_max_nome = f"N_{sufixo}_max"
        campo_N_nome = f"N_{sufixo}"

        novos_campos = [
            (campo_P2O5_nome, QVariant.Double),
            (campo_K2O_nome, QVariant.Double),
        ]
        if gravar_n_faixa:
            novos_campos = [(campo_N_min_nome, QVariant.Double), (campo_N_max_nome, QVariant.Double)] + novos_campos
        elif gravar_n_unico:
            novos_campos.insert(0, (campo_N_nome, QVariant.Double))
        if gravar_fosfatagem:
            novos_campos.append(("P2O5_fosf", QVariant.Double))
        if gravar_s_milho:
            novos_campos.append((campo_S_nome, QVariant.Double))
        if gravar_k_subsequente:
            novos_campos.append(("K2O_subs", QVariant.Double))

        # Micronutrientes (camada de 0-20 cm) e enxofre do subsolo — atributos
        # reconhecidos automaticamente pelo nome (zn, b, mn, cu; s na camada
        # de 20-40 cm, reconhecida pelo local dos pontos e pelo nome).
        campos_micro = {ch: self._detectar_campo(layer, ch) for ch in ('Zn', 'B', 'Mn', 'Cu')}
        campos_micro_saida = {
            'Soja': ['Mn_soja', 'Mn_sojaRR'],
            'Milho': ['Zn_milho'],
            'Milho (silagem)': ['Zn_msil'],
            'Cana-de-Açúcar': ['B_cana', 'Cu_cana', 'Mn_cana', 'Zn_cana'],
            'Café': ['B_cfbaixo', 'B_cfalto', 'Zn_cfbaixo', 'Zn_cfalto'],
        }.get(cultura, [])
        dependencia_micro = {'Mn_soja': 'Mn', 'Mn_sojaRR': 'Mn', 'Zn_milho': 'Zn', 'Zn_msil': 'Zn',
                             'B_cana': 'B', 'Cu_cana': 'Cu', 'Mn_cana': 'Mn', 'Zn_cana': 'Zn',
                             'B_cfbaixo': 'B', 'B_cfalto': 'B', 'Zn_cfbaixo': 'Zn', 'Zn_cfalto': 'Zn'}
        campos_micro_saida = [c for c in campos_micro_saida if campos_micro.get(dependencia_micro[c])]
        for c in campos_micro_saida:
            novos_campos.append((c, QVariant.Double))

        gravar_s_subsolo = False
        camada_sub_npk, pares_sub_npk, campo_S_sub = None, {}, ''
        if cultura in ('Soja', 'Cana-de-Açúcar', 'Café'):
            camada_sub_npk, pares_sub_npk = self._detectar_camada_subsolo(layer)
            campo_S_sub = self._detectar_campo(camada_sub_npk, 'S') if camada_sub_npk is not None else ''
            gravar_s_subsolo = bool(campo_S_sub) and (cultura != 'Café' or n_foliar is not None)
            if gravar_s_subsolo:
                novos_campos.append((campo_S_nome, QVariant.Double))

        # Fontes comerciais (combos opcionais da Aba 3): dose do B100 -> produto.
        from .fontes_fertilizantes import campo as campo_fonte, calcular_produtos, FONTES_PRODUTO_ATIVAS
        cod_fonte = {}
        for nut in ('N', 'P', 'K'):
            combo_f = getattr(self, f'comboBox_fonte_{nut}_npk', None)
            cod_fonte[nut] = (combo_f.currentData() if (combo_f is not None and FONTES_PRODUTO_ATIVAS)
                              else None)
        campos_fonte = {}
        if cod_fonte['P']:
            campos_fonte['prod_P'] = campo_fonte(cod_fonte['P'], sufixo)
        if cod_fonte['K']:
            campos_fonte['prod_K'] = campo_fonte(cod_fonte['K'], sufixo)
        if cod_fonte['N'] and (gravar_n_unico or gravar_n_faixa):
            if gravar_n_faixa:
                campos_fonte['prod_N_min'] = f"{cod_fonte['N']}mn_{sufixo}"[:10]
                campos_fonte['prod_N_max'] = f"{cod_fonte['N']}mx_{sufixo}"[:10]
            else:
                campos_fonte['prod_N'] = campo_fonte(cod_fonte['N'], sufixo)
        if cod_fonte['P'] in ('MAP', 'DAP'):
            campos_fonte['N_fonteP'] = f"N_fP_{sufixo}"[:10]
        if any(c in ('SFS', 'SK', 'SAm') for c in cod_fonte.values() if c):
            campos_fonte['S_fontes'] = f"S_ft_{sufixo}"[:10]
        for nome_cf in campos_fonte.values():
            novos_campos.append((nome_cf, QVariant.Double))

        campos_existentes = [f.name() for f in layer.fields()]
        campos_para_adicionar = [
            self._criar_qgsfield(nome, tipo) for nome, tipo in novos_campos if nome not in campos_existentes
        ]

        if not layer.isEditable():
            layer.startEditing()

        if campos_para_adicionar:
            sucesso = layer.dataProvider().addAttributes(campos_para_adicionar)
            layer.updateFields()
            if not sucesso:
                erro_provider = layer.dataProvider().error().message() if layer.dataProvider().hasErrors() else ""
                nomes_campos = "/".join(f"'{n}'" for n, _ in novos_campos)
                self.iface.messageBar().pushCritical(
                    "Erro",
                    f"O provedor da camada recusou a criação dos campos {nomes_campos}. "
                    f"{erro_provider or 'Verifique se a camada permite edição de esquema.'}"
                )
                layer.rollBack()
                return

        idx = self._resolver_indices_campos(layer, [nome for nome, _ in novos_campos])
        if idx is None:
            self.iface.messageBar().pushCritical(
                "Erro",
                "Os campos foram aceitos pelo provedor, mas não foi possível localizá-los na "
                "camada. Tente fechar e reabrir a camada e rodar de novo, ou converta a camada "
                "para GeoPackage (.gpkg)."
            )
            layer.rollBack()
            return

        processados = 0
        erros = 0
        combinacoes_fora_da_tabela = 0
        ks_brutos, ps_brutos = [], []

        for feat in layer.getFeatures():
            try:
                P = float(feat[campo_P])
                K = float(feat[campo_K])
            except (TypeError, ValueError):
                erros += 1
                continue
            ks_brutos.append(K); ps_brutos.append(P)

            n_min, n_max, p2o5, k2o = recomendar_npk_boletim100(
                cultura, P, K * fator_K_npk, produtividade, unidade_K=unidade_K_npk, resposta_n=resposta_n,
                n_foliar=n_foliar,
            )

            if gravar_n_faixa:
                layer.changeAttributeValue(feat.id(), idx[campo_N_min_nome], n_min)
                layer.changeAttributeValue(feat.id(), idx[campo_N_max_nome], n_max)
            elif gravar_n_unico:
                layer.changeAttributeValue(feat.id(), idx[campo_N_nome], n_min)  # n_min == n_max aqui
            if p2o5 is None:
                combinacoes_fora_da_tabela += 1
            else:
                layer.changeAttributeValue(feat.id(), idx[campo_P2O5_nome], p2o5)
            layer.changeAttributeValue(feat.id(), idx[campo_K2O_nome], k2o)
            if campos_fonte:
                n_ref = n_min if (gravar_n_unico or gravar_n_faixa) else None
                r = calcular_produtos(n_ref, p2o5, k2o, cod_fonte['N'], cod_fonte['P'], cod_fonte['K'])
                if gravar_n_faixa and 'prod_N_min' in campos_fonte:
                    r_max = calcular_produtos(n_max, p2o5, k2o, cod_fonte['N'], cod_fonte['P'], cod_fonte['K'])
                    layer.changeAttributeValue(feat.id(), idx[campos_fonte['prod_N_min']], r['prod_N'])
                    layer.changeAttributeValue(feat.id(), idx[campos_fonte['prod_N_max']], r_max['prod_N'])
                for chave in ('prod_P', 'prod_K', 'prod_N', 'N_fonteP', 'S_fontes'):
                    if chave in campos_fonte and r[chave] is not None:
                        layer.changeAttributeValue(feat.id(), idx[campos_fonte[chave]], round(r[chave], 1))
            if gravar_fosfatagem:
                argila_pct_npk = None
                if campo_argila_npk:
                    try:
                        argila_pct_npk = converter_argila_para_pct(feat[campo_argila_npk], unidade_argila_npk)
                    except (TypeError, ValueError):
                        argila_pct_npk = None
                dose_fosf = fosfatagem_boletim100(cultura, P, argila_pct_npk)
                if dose_fosf is None:
                    fosfatagem_sem_argila += 1
                else:
                    layer.changeAttributeValue(feat.id(), idx["P2O5_fosf"], dose_fosf)
            if gravar_s_milho:
                layer.changeAttributeValue(feat.id(), idx[campo_S_nome], enxofre_milho_boletim100(cultura, produtividade))
            if gravar_k_subsequente:
                layer.changeAttributeValue(feat.id(), idx["K2O_subs"], k2o_cultura_subsequente_silagem(produtividade))
            if campos_micro_saida:
                teores = {}
                for ch, campo in campos_micro.items():
                    if campo:
                        try:
                            teores[ch.lower()] = float(feat[campo])
                        except (TypeError, ValueError):
                            pass
                doses_micro = micronutrientes_boletim100(cultura, **teores)
                for c in campos_micro_saida:
                    if c in doses_micro:
                        layer.changeAttributeValue(feat.id(), idx[c], doses_micro[c])
            if gravar_s_subsolo and feat.id() in pares_sub_npk:
                try:
                    s_sub = float(pares_sub_npk[feat.id()][campo_S_sub])
                    dose_s = enxofre_subsolo_boletim100(cultura, s_sub, produtividade, n_min)
                    if dose_s is not None:
                        layer.changeAttributeValue(feat.id(), idx[campo_S_nome], dose_s)
                except (TypeError, ValueError):
                    pass
            processados += 1

        if not layer.commitChanges():
            self.iface.messageBar().pushCritical("Erro", "Falha ao gravar os cálculos na camada.")
            layer.rollBack()
            return

        layer.triggerRepaint()
        if campos_fonte:
            import json
            layer.setCustomProperty('mapeadorcorretivos2/fontes', json.dumps({
                'cultura': cultura, 'sufixo': sufixo, 'produtividade': produtividade,
                'fontes': cod_fonte, 'campos': campos_fonte,
                'campo_N': (campo_N_nome if gravar_n_unico else
                            [campo_N_min_nome, campo_N_max_nome] if gravar_n_faixa else None),
                'campo_P2O5': campo_P2O5_nome, 'campo_K2O': campo_K2O_nome,
            }, ensure_ascii=False))

        campos_gravados = [n for n, _ in novos_campos]
        msg = (
            f"{processados} ponto(s) processado(s) ({cultura}) em uma cópia em memória "
            f"('{layer.name()}'). Campos gravados (kg/ha): {', '.join(campos_gravados)}. "
            f"K lido em {texto_unidade_K_npk} e P em mg/dm³ (resina)."
        )
        if erros:
            msg += f" {erros} ponto(s) ignorado(s) por dados ausentes/inválidos."
        if gravar_fosfatagem:
            msg += (
                " P2O5_fosf = fosfatagem a lanço e incorporada, além da adubação de plantio "
                "(soja: 100 kg/ha com P ≤ 6 mg/dm³; cana: 120 ou 150 kg/ha com P < 7 mg/dm³, pela argila)."
            )
        if fosfatagem_sem_argila:
            msg += (
                f" {fosfatagem_sem_argila} ponto(s) de cana com P < 7 ficaram sem P2O5_fosf: "
                "a dose depende da argila (120 kg/ha até 25%, 150 kg/ha acima) — selecione o campo de argila."
            )
        if campos_micro_saida:
            usados = ', '.join(f"{ch} = '{c}'" for ch, c in campos_micro.items() if c)
            msg += f" Micronutrientes (kg/ha) pelos atributos reconhecidos: {usados}."
            if cultura == 'Soja':
                msg += " Mn_soja = cultivar convencional; Mn_sojaRR = cultivar RR — mapeie o da sua cultivar."
            if cultura == 'Café':
                msg += (" B_cf* = boro via solo e Zn_cf* = zinco via folha (dividir em 3 ou mais aplicações), "
                        "para cultivar de porte baixo (…baixo) ou alto (…alto) — mapeie o da sua cultivar.")
            if cultura == 'Cana-de-Açúcar':
                msg += " Aplicar também 0,6 kg/ha de Mo no sulco de plantio (dose fixa do Boletim 100)."
        if cultura in ('Soja', 'Cana-de-Açúcar', 'Café'):
            if gravar_s_subsolo:
                regra_s = {'Soja': '15 kg de S por t de grãos quando S < 15 mg/dm³',
                           'Cana-de-Açúcar': '50 kg/ha de S quando S < 15 mg/dm³ e não houver gessagem',
                           'Café': 'S = N/8, dispensado quando S > 20 mg/dm³'}[cultura]
                msg += (f" {campo_S_nome}: {regra_s}, pelo atributo '{campo_S_sub}' da camada do subsolo "
                        f"'{camada_sub_npk.name()}' ({len(pares_sub_npk)} pontos pareados).")
            elif cultura == 'Café' and n_foliar is None:
                pass
            else:
                msg += (" S não calculado: não encontrei a camada do subsolo (20–40 cm, mesmo local dos pontos "
                        "e '20-40' no nome) com um atributo de S.")
        if cultura == 'Café':
            if n_foliar is None:
                msg += (" N do café não calculado: depende do teor de N nas folhas, que não faz parte da análise "
                        "de solo — escolha a classe de N foliar para uma estimativa.")
            else:
                msg += f" N_cafe estimado pela classe de N foliar {n_foliar} g/kg (Tabela 5)."
        if gravar_k_subsequente:
            msg += " K2O_subs = K2O a repor na cultura seguinte (30 kg/ha por 10 t/ha de massa fresca de silagem)."
        if campos_fonte:
            from .fontes_fertilizantes import FONTES
            nomes_f = ", ".join(f"{FONTES[c]['nome']} -> {campos_fonte.get(k)}"
                                for nut, c in cod_fonte.items() if c
                                for k in ({'P': 'prod_P', 'K': 'prod_K', 'N': 'prod_N'}[nut],)
                                if campos_fonte.get(k))
            msg += (f" Produtos (kg/ha de produto, pela garantia mínima do MAPA; KCl 60%): {nomes_f}."
                    + (f" {campos_fonte['N_fonteP']} = N que veio na fonte de P, descontado da fonte de N."
                       if 'N_fonteP' in campos_fonte else "")
                    + (f" {campos_fonte['S_fontes']} = S que veio nas fontes." if 'S_fontes' in campos_fonte else "")
                    + (" Cana: produto de N para o mínimo e o máximo da faixa de N." if gravar_n_faixa and
                       'prod_N_min' in campos_fonte else ""))
        if combinacoes_fora_da_tabela:
            msg += (
                f" {combinacoes_fora_da_tabela} ponto(s) ficaram sem {campo_P2O5_nome} (produtividade de "
                f"{produtividade} considerada irreal pelo Boletim 100 para o P desses pontos)."
            )
        if ks_brutos:
            import statistics
            k_med = statistics.median(ks_brutos); p_med = statistics.median(ps_brutos)
            avisos_u = []
            if unidade_K_npk == 'mg/dm3' and k_med < 10:
                avisos_u.append(f"o K mediano é {k_med:.2f}, valor típico de mmolc/dm³ (em mg/dm³ costuma passar de 20) — "
                                f"confira a unidade do K escolhida")
            elif unidade_K_npk == 'mmolc/dm3' and k_med * fator_K_npk > 15:
                avisos_u.append(f"o K mediano é {k_med * fator_K_npk:.1f} mmolc/dm³ (acima de 15 é raro) — "
                                f"o campo pode estar em mg/dm³")
            if p_med > 150:
                avisos_u.append(f"o P mediano é {p_med:.0f} mg/dm³, muito alto para P resina — confira o campo de P")
            if avisos_u:
                aviso = "ATENÇÃO À UNIDADE: " + "; ".join(avisos_u) + "."
                msg += " " + aviso
                self.iface.messageBar().pushWarning("Verifique as unidades", aviso)
        msg += " Já selecionei essa cópia na Aba 1 — escolha um desses campos para gerar o mapa de recomendação."

        self.iface.messageBar().pushSuccess(f"NPK ({cultura}) em lote concluído", msg)
        self.NPK_lote_Resultado.setPlainText(msg)
        self.log_message(msg)
        self._atualizar_aba1_para_layer(layer)

    # ------------------------------------------------------------------
    # Aba 3 — Limpar Campos de Teste
    # ------------------------------------------------------------------

    def populate_limpar_campos_combobox(self):
        """Popula a camada do groupBox_limpar_campos com todas as camadas de pontos do projeto."""
        self.comboBox_layer_limpar.clear()
        for layer in QgsProject.instance().mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.geometryType() == QgsWkbTypes.PointGeometry:
                self.comboBox_layer_limpar.addItem(layer.name(), layer.id())

    def limpar_campos_teste(self):
        """
        Remove da camada selecionada todos os campos que este plugin
        pode ter criado (ver CAMPOS_CRIADOS_PELO_PLUGIN + prefixo
        'classe_'), tanto os nomes fixos (V_at_lote, NC_t_ha, m_pct,
        NG_t_ha, metodo_NG, campos legados de gesso e N_/P2O5_/K2O_
        por cultura) quanto os
        dinâmicos (classe_<nutriente>, criados por classificar_raster
        no ramo de camada de pontos).

        Útil sobretudo para limpar um arquivo ORIGINAL que já tenha
        sido gravado diretamente por uma versão anterior deste plugin
        (antes dos cálculos passarem a rodar só em cópias em memória).
        Em cópias criadas pela versão atual, normalmente nem é
        necessário — basta remover a camada do projeto.
        """
        layer_id = self.comboBox_layer_limpar.currentData()
        layer = QgsProject.instance().mapLayer(layer_id)
        if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
            self.iface.messageBar().pushCritical("Erro", "Selecione uma camada de pontos válida.")
            return

        campos_para_remover = [
            f.name() for f in layer.fields()
            if f.name() in self.CAMPOS_CRIADOS_PELO_PLUGIN or f.name().startswith("classe_")
        ]

        if not campos_para_remover:
            msg = "Nenhum campo criado pelo plugin foi encontrado nesta camada."
            self.iface.messageBar().pushInfo("Nada a limpar", msg)
            self.Limpar_Resultado.setPlainText(msg)
            return

        if not layer.isEditable():
            layer.startEditing()

        indices = [layer.fields().indexFromName(nome) for nome in campos_para_remover]
        indices = [i for i in indices if i >= 0]

        sucesso = layer.dataProvider().deleteAttributes(indices)
        layer.updateFields()

        if not sucesso:
            erro_provider = layer.dataProvider().error().message() if layer.dataProvider().hasErrors() else ""
            self.iface.messageBar().pushCritical(
                "Erro",
                f"O provedor da camada recusou a remoção dos campos. "
                f"{erro_provider or 'Verifique se a camada permite edição de esquema.'}"
            )
            layer.rollBack()
            return

        if not layer.commitChanges():
            self.iface.messageBar().pushCritical("Erro", "Falha ao gravar a remoção dos campos.")
            layer.rollBack()
            return

        layer.triggerRepaint()

        msg = f"{len(campos_para_remover)} campo(s) removido(s): {', '.join(campos_para_remover)}."
        self.iface.messageBar().pushSuccess("Campos removidos", msg)
        self.Limpar_Resultado.setPlainText(msg)
        self.log_message(msg)
        self.refresh_campos_interpolacao()
