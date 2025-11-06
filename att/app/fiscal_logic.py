import logging
import time
import os
import xml.etree.ElementTree as ET
import pandas as pd
import numpy as np
import FreeSimpleGUI as sg
from pathlib import Path
from typing import List, Tuple, Any, Dict, Optional

df_itens_global: Optional[pd.DataFrame] = None

# --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
MAPA_FINNFE = {
    '1': 'Normal',
    '2': 'Complementar',
    '3': 'Ajuste',
    '4': 'Devolução'
}
# --- FIM DA MODIFICAÇÃO ---

class MultilineHandler(logging.Handler):
    """Handler do Logging para enviar logs para um elemento Multiline do PySimpleGUI."""
    def __init__(self, multiline_element: sg.Multiline):
# ... existing code ...
        super().__init__()
        self.multiline = multiline_element

    def emit(self, record: logging.LogRecord) -> None:
# ... existing code ...
        msg = self.format(record)
        try:
            if self.multiline and self.multiline.Widget:
                self.multiline.update(f'{msg}\n', append=True, text_color_for_value='white')
        except Exception as e:
            print(f"Error updating GUI log: {e}")
            pass

def setup_logging(base_path: Path, multiline_element: Optional[sg.Multiline] = None, username: Optional[str] = None) -> Optional[Path]:
# ... existing code ...
    logs_dir: Path = base_path / 'Logs_Analisador'
    log_filename_path: Optional[Path] = None
    try:
# ... existing code ...
        logs_dir.mkdir(parents=True, exist_ok=True)
        timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        log_filename = f'analise_{username or "unknown"}_{timestamp}.log'
# ... existing code ...
        log_filename_path = logs_dir / log_filename
    except OSError as e:
        sg.popup_error(f"Não foi possível criar a pasta de logs.\nVerifique as permissões da pasta.\nCaminho: {logs_dir}\nErro: {e}", title="Erro de Log")
# ... existing code ...
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    if logger.hasHandlers(): logger.handlers.clear()
# ... existing code ...
    if log_filename_path:
        try:
            file_handler = logging.FileHandler(log_filename_path, encoding='utf-8')
# ... existing code ...
            file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)
# ... existing code ...
        except IOError as e:
            sg.popup_error(f"Não foi possível escrever no arquivo de log: {e}", title="Erro de Log")
            log_filename_path = None
    if multiline_element:
# ... existing code ...
        multiline_handler = MultilineHandler(multiline_element)
        multiline_formatter = logging.Formatter('[%(asctime)s] %(message)s', '%H:%M:%S')
        multiline_handler.setFormatter(multiline_formatter)
# ... existing code ...
        logger.addHandler(multiline_handler)
    if username: logging.info(f"Usuário '{username}' iniciou a sessão no programa.")
    return log_filename_path

def extrair_dados_sped(caminho_arquivo_sped: Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
# ... existing code ...
    """
    Lê o arquivo SPED e extrai dados dos registros C100 (cabeçalho) e C170 (itens).
    Usa o N_ITEM (Campo 2) do C170 como chave.
# ... existing code ...
    Retorna:
        Tuple[pd.DataFrame, pd.DataFrame]: (df_sped_header, df_sped_itens)
    """
# ... existing code ...
    logging.info('Lendo e processando arquivo SPED (C100 e C170)...')
    dados_completos = [] # Para os C100 (Cabeçalhos)
    dados_itens_sped = [] # Para os C170 (Itens)
# ... existing code ...
    current_invoice_data: Dict[str, Any] = {}
    current_cfops: set[str] = set()
    current_chv: str = ''
# ... existing code ...
    try:
        # Tenta latin-1 primeiro
        encoding_to_try = 'latin-1'
# ... existing code ...
        try:
            f = open(caminho_arquivo_sped, 'r', encoding=encoding_to_try)
            for linha in f:
# ... existing code ...
                campos = linha.strip().split('|')
                reg_type = campos[1] if len(campos) > 1 else None
                
                if reg_type == 'C100':
# ... existing code ...
                    if current_invoice_data:
                        current_invoice_data['CFOP_SPED'] = '/'.join(sorted(list(current_cfops))) if current_cfops else ''
                        dados_completos.append(current_invoice_data)
# ... existing code ...
                    current_cfops = set(); current_chv = ''
                    if len(campos) > 27:
                        current_invoice_data = {
# ... existing code ...
                            'CHV_NFE': campos[9], 'VL_DOC_SPED': campos[12], 
                            'ICMS_SPED': campos[22], 'ICMS_ST_SPED': campos[23], 
                            'IPI_SPED': campos[25], 'PIS_SPED': campos[26], 'COFINS_SPED': campos[27], 
# ... existing code ...
                            'FCP_ST_SPED': '0,00', 'IPI_DEVOL_SPED': '0,00', 
                            'ICMS_SN_SPED': '0,00', 'ICMS_MONO_SPED': '0,00'
                        }
# ... existing code ...
                        current_chv = campos[9] 
                    else: current_invoice_data = {}
                        
                elif reg_type == 'C170' and current_invoice_data and current_chv:
# ... existing code ...
                    if len(campos) > 11 and campos[11]: current_cfops.add(campos[11])
                    if len(campos) > 11:
                        # --- INÍCIO DA MODIFICAÇÃO (Extrair IPI do C170 - Campo 29) ---
# ... existing code ...
                        vlr_ipi_item_sped = campos[29] if len(campos) > 29 else '0,00'
                        # --- FIM DA MODIFICAÇÃO ---
                        
                        dados_itens_sped.append({
# ... existing code ...
                            'CHV_NFE': current_chv, 'N_ITEM_SPED': campos[2], 
                            'COD_PROD_SPED': campos[3], 'CFOP_SPED_ITEM': campos[11],
                            'VLR_IPI_SPED_ITEM': vlr_ipi_item_sped # <--- ADICIONADO
# ... existing code ...
                        })
            f.close()
        except UnicodeDecodeError:
# ... existing code ...
            logging.warning(f"Falha ao ler SPED com {encoding_to_try}. Tentando utf-8...")
            encoding_to_try = 'utf-8'
            with open(caminho_arquivo_sped, 'r', encoding=encoding_to_try) as f:
# ... existing code ...
                # Repete a lógica de leitura
                for linha in f:
                    campos = linha.strip().split('|')
# ... existing code ...
                    reg_type = campos[1] if len(campos) > 1 else None
                    if reg_type == 'C100':
                        if current_invoice_data:
# ... existing code ...
                            current_invoice_data['CFOP_SPED'] = '/'.join(sorted(list(current_cfops))) if current_cfops else ''
                            dados_completos.append(current_invoice_data)
                        current_cfops = set(); current_chv = ''
# ... existing code ...
                        if len(campos) > 27:
                            current_invoice_data = {
                                'CHV_NFE': campos[9], 'VL_DOC_SPED': campos[12], 
# ... existing code ...
                                'ICMS_SPED': campos[22], 'ICMS_ST_SPED': campos[23], 
                                'IPI_SPED': campos[25], 'PIS_SPED': campos[26], 'COFINS_SPED': campos[27], 
                                'FCP_ST_SPED': '0,00', 'IPI_DEVOL_SPED': '0,00', 
# ... existing code ...
                                'ICMS_SN_SPED': '0,00', 'ICMS_MONO_SPED': '0,00'
                            }
                            current_chv = campos[9] 
# ... existing code ...
                        else: current_invoice_data = {}
                    elif reg_type == 'C170' and current_invoice_data and current_chv:
                        if len(campos) > 11 and campos[11]: current_cfops.add(campos[11])
# ... existing code ...
                        if len(campos) > 11:
                            # --- INÍCIO DA MODIFICAÇÃO (Extrair IPI do C170 - Bloco UTF-8) ---
                            vlr_ipi_item_sped = campos[29] if len(campos) > 29 else '0,00'
# ... existing code ...
                            # --- FIM DA MODIFICAÇÃO ---
                            
                            dados_itens_sped.append({
# ... existing code ...
                                'CHV_NFE': current_chv, 'N_ITEM_SPED': campos[2], 
                                'COD_PROD_SPED': campos[3], 'CFOP_SPED_ITEM': campos[11],
                                'VLR_IPI_SPED_ITEM': vlr_ipi_item_sped # <--- ADICIONADO
# ... existing code ...
                            })
                            
    except Exception as e: raise Exception(f"Erro inesperado ao ler o arquivo SPED ({encoding_to_try}): {e}")
# ... existing code ...
    if current_invoice_data:
        current_invoice_data['CFOP_SPED'] = '/'.join(sorted(list(current_cfops))) if current_cfops else ''
        dados_completos.append(current_invoice_data)

# ... existing code ...
    if not dados_completos: raise Exception("Nenhum registro C100 válido foi encontrado no SPED.")

    df_sped = pd.DataFrame(dados_completos)
    for col in ['VL_DOC_SPED', 'ICMS_SPED', 'ICMS_ST_SPED', 'IPI_SPED', 'PIS_SPED', 'COFINS_SPED', 'IPI_DEVOL_SPED', 'FCP_ST_SPED', 'ICMS_SN_SPED', 'ICMS_MONO_SPED']:
# ... existing code ...
        if col in df_sped.columns: 
            df_sped[col] = pd.to_numeric(df_sped[col].astype(str).str.replace(',', '.'), errors='coerce').fillna(0).round(2)
        else:
# ... existing code ...
            df_sped[col] = 0.0 
    df_sped = df_sped.fillna('')
    if 'CHV_NFE' in df_sped.columns: df_sped.drop_duplicates(subset=['CHV_NFE'], keep='first', inplace=True)

# ... existing code ...
    df_sped_itens = pd.DataFrame(dados_itens_sped)
    if not df_sped_itens.empty:
        df_sped_itens = df_sped_itens.fillna('')
# ... existing code ...
        
        # --- INÍCIO DA MODIFICAÇÃO (Converter IPI do item para numérico) ---
        for col in ['VLR_IPI_SPED_ITEM']:
# ... existing code ...
             if col in df_sped_itens.columns:
                   df_sped_itens[col] = pd.to_numeric(df_sped_itens[col].astype(str).str.replace(',', '.'), errors='coerce').fillna(0).round(2)
             else:
# ... existing code ...
                   df_sped_itens[col] = 0.0
        # --- FIM DA MODIFICAÇÃO ---
        
        df_sped_itens.drop_duplicates(subset=['CHV_NFE', 'N_ITEM_SPED'], keep='first', inplace=True)
# ... existing code ...
        logging.info(f"Encontrados {len(df_sped_itens)} registros de itens (C170) no SPED.")
    else:
        # --- MODIFICAÇÃO (Adicionar coluna ao DF vazio) ---
# ... existing code ...
        df_sped_itens = pd.DataFrame(columns=['CHV_NFE', 'N_ITEM_SPED', 'COD_PROD_SPED', 'CFOP_SPED_ITEM', 'VLR_IPI_SPED_ITEM'])
        # --- FIM DA MODIFICAÇÃO ---
        logging.warning("Nenhum registro de item (C170) foi processado no SPED.")
# ... existing code ...
        
    return df_sped, df_sped_itens

def processar_pasta_xml(pasta_xmls: Path, window: sg.Window) -> pd.DataFrame:
# ... existing code ...
    logging.info('Lendo arquivos XML...')
    dados_totais: List[Dict[str, Any]] = []
    dados_itens: List[Dict[str, Any]] = []
# ... existing code ...
    ns = {'nfe': 'http://www.portalfiscal.inf.br/nfe'}

    def get_text(element: Optional[ET.Element], path: str, default: str = '') -> str:
# ... existing code ...
        if element is None: return default
        node = element.find(path, ns)
        return node.text.strip() if node is not None and node.text is not None else default 

# ... existing code ...
    def get_float(element: Optional[ET.Element], path: str, default: float = 0.0) -> float:
        text_val = get_text(element, path, '') # Usa get_text já com strip
        if not text_val: return default
# ... existing code ...
        try:
            return float(text_val.replace(',', '.')) 
        except (ValueError, TypeError):
# ... existing code ...
            return default

    try:
        lista_arquivos_xml = list(pasta_xmls.glob('*.xml')) + list(pasta_xmls.glob('*.XML'))
# ... existing code ...
    except FileNotFoundError: raise Exception(f"A pasta de XMLs não foi encontrada: {pasta_xmls}")
    
    total_files = len(lista_arquivos_xml)
# ... existing code ...
    logging.info(f"Encontrados {total_files} arquivos .xml/.XML para processar.")
    window.write_event_value('-PROGRESS_UPDATE-', (0, total_files))
    if not lista_arquivos_xml: raise Exception(f"Nenhum arquivo .xml ou .XML encontrado na pasta '{pasta_xmls}'.")

# ... existing code ...
    chaves_processadas: set[str] = set()
    arquivos_com_erro = 0 # Contador de erros

    for i, arquivo in enumerate(lista_arquivos_xml):
# ... existing code ...
        try:
            tree = ET.parse(str(arquivo))
            root = tree.getroot()
# ... existing code ...
            inf_nfe = root.find('.//nfe:infNFe', ns)
            if inf_nfe is None:
                logging.warning(f"Tag <infNFe> não encontrada: {arquivo.name}. Pulando.")
# ... existing code ...
                arquivos_com_erro += 1
                continue
            
            chave_nfe = inf_nfe.attrib.get('Id', '').replace('NFe', '')
# ... existing code ...
            if not chave_nfe or len(chave_nfe) != 44: # Verifica chave
                logging.warning(f"Chave NFe inválida/ausente no XML: {arquivo.name}. Chave='{chave_nfe}'. Pulando.")
                arquivos_com_erro += 1
# ... existing code ...
                continue

            if chave_nfe in chaves_processadas:
# ... existing code ...
                logging.warning(f"XML DUPLICADO (mesma chave): {arquivo.name}. Pulando.")
                window.write_event_value('-PROGRESS_UPDATE-', (i + 1, total_files)) 
                continue
# ... existing code ...
            chaves_processadas.add(chave_nfe)
            
            ide = inf_nfe.find('nfe:ide', ns)
            emit = inf_nfe.find('nfe:emit', ns) # Adicionado para pegar CNPJ/CPF
# ... existing code ...
            numero_nf = get_text(ide, 'nfe:nNF')
            
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            fin_nfe_code = get_text(ide, 'nfe:finNFe', default='1') # Pega o código, '1' (Normal) se não achar
            tipo_nota_texto = MAPA_FINNFE.get(fin_nfe_code, 'Desconhecido') # Traduz o código
            # --- FIM DA MODIFICAÇÃO ---
            
            cnpj_emitente = get_text(emit, 'nfe:CNPJ', default=get_text(emit, 'nfe:CPF')) # Adicionado
# ... existing code ...
            
            icms_tot_element = root.find('.//nfe:ICMSTot', ns)
            dados_impostos: Dict[str, float] = {
# ... existing code ...
                'VL_DOC_XML': round(get_float(icms_tot_element, 'nfe:vNF'), 2),
                'ICMS_XML': round(get_float(icms_tot_element, 'nfe:vICMS'), 2),
                'ICMS_ST_XML': round(get_float(icms_tot_element, 'nfe:vST'), 2),
# ... existing code ...
                'IPI_XML': round(get_float(icms_tot_element, 'nfe:vIPI'), 2),
                'IPI_DEVOL_XML': round(get_float(icms_tot_element, 'nfe:vIPIDevol'), 2),
                'FCP_ST_XML': round(get_float(icms_tot_element, 'nfe:vFCPST'), 2),
# ... existing code ...
                'ICMS_SN_XML': 0.0,
                'ICMS_MONO_XML': 0.0
            }
# ... existing code ...
                
            cfops_set: set[str] = set()
            cest_set: set[str] = set()
            icms_sn_total_itens: float = 0.0
# ... existing code ...
            icms_mono_total_itens: float = 0.0
            
            itens_list = root.findall('.//nfe:det', ns)
            if not itens_list:
# ... existing code ...
                logging.warning(f"Nenhum item (<det>) encontrado no XML: {chave_nfe}. Pulando itens.")

            for item in itens_list:
                prod = item.find('nfe:prod', ns)
# ... existing code ...
                imposto = item.find('nfe:imposto', ns)
                if prod is None or imposto is None: continue 

                cfop_text = get_text(prod, 'nfe:CFOP'); cfops_set.add(cfop_text)
# ... existing code ...
                cest_code = get_text(prod, 'nfe:CEST'); cest_set.add(cest_code)
                
                cst_icms_xml = ''; vlr_bc_icms_xml = 0.0; p_icms_xml = 0.0
                vlr_icms_sn_item = 0.0
# ... existing code ...
                
                icms_element = imposto.find('nfe:ICMS', ns)
                if icms_element is not None:
# ... existing code ...
                    icms_type_tag = next(iter(icms_element), None) 
                    if icms_type_tag is not None:
                        cst_icms_xml = get_text(icms_type_tag, 'nfe:CST', default=get_text(icms_type_tag, 'nfe:CSOSN'))
# ... existing code ...
                        vlr_bc_icms_xml = get_float(icms_type_tag, 'nfe:vBC') 
                        p_icms_xml_raw = get_float(icms_type_tag, 'nfe:pICMS')
                        if p_icms_xml_raw > 0: p_icms_xml = round(p_icms_xml_raw / 100.0, 4)
# ... existing code ...
                        vlr_icms_sn_item = get_float(icms_type_tag, 'nfe:vCredICMSSN')
                
                icms_sn_total_itens += vlr_icms_sn_item
# ... existing code ...
                
                # --- Bloco de Cálculo ICMS Monofásico (Regra 4) ---
                vlr_icms_mono_item = 0.0
                vlr_icms_mono_item += get_float(imposto.find('.//nfe:vICMSMono', ns), '.')
# ... existing code ...
                vlr_icms_mono_item += get_float(imposto.find('.//nfe:vICMSMonoOp', ns), '.')
                vlr_icms_mono_item += get_float(imposto.find('.//nfe:vICMSMonoDifer', ns), '.')
                vlr_icms_mono_item += get_float(imposto.find('.//nfe:vICMSMonoRet', ns), '.')
# ... existing code ...
                icms_mono_total_itens += vlr_icms_mono_item
                # --- Fim do Bloco ---
                                
                vlr_unit_base = get_float(prod, 'nfe:vUnCom'); quantidade = get_float(prod, 'nfe:qCom'); vlr_frete_item = get_float(prod, 'nfe:vFrete'); vlr_seguro_item = get_float(prod, 'nfe:vSeg'); vlr_desconto_item = get_float(prod, 'nfe:vDesc'); vlr_outras_desp = get_float(prod, 'nfe:vOutro')
# ... existing code ...
                vlr_icms_item = get_float(imposto.find('.//nfe:vICMS', ns), '.'); vlr_icms_st_item = get_float(imposto.find('.//nfe:vICMSST', ns), '.'); vlr_fcp_st_item = get_float(imposto.find('.//nfe:vFCPST', ns), '.'); vlr_pis_item = get_float(imposto.find('.//nfe:vPIS', ns), '.'); vlr_cofins_item = get_float(imposto.find('.//nfe:vCOFINS', ns), '.')
                
                # --- Bloco de Cálculo IPI (Regra 1) ---
                vlr_ipi_item = get_float(imposto.find('.//nfe:vIPI', ns), '.')
# ... existing code ...
                imposto_devol = item.find('nfe:impostoDevol', ns) 
                vlr_ipi_devolvido_item = 0.0
                if imposto_devol is not None:
# ... existing code ...
                    vlr_ipi_devolvido_item = get_float(imposto_devol, 'nfe:IPI/nfe:vIPIDevol')
                vlr_ipi_item = vlr_ipi_item + vlr_ipi_devolvido_item
                # --- Fim do Bloco ---
# ... existing code ...
                
                vlr_prod_base = get_float(prod, 'nfe:vProd')

                # --- Bloco de Cálculo VLR_PROD (Regra 2) ---
# ... existing code ...
                vlr_prod_calculado = round(vlr_prod_base + vlr_ipi_item + vlr_icms_st_item + vlr_fcp_st_item + vlr_frete_item + vlr_seguro_item - vlr_desconto_item + vlr_outras_desp, 2)
                # --- Fim do Bloco ---
                
                # --- Bloco de Cálculo BC PIS/COFINS (Regra 3 + Correção Monofásico) ---
# ... existing code ...
                icms_a_deduzir = 0.0
                if vlr_icms_mono_item == 0.0:
                    # Se NÃO for monofásico, deduz ICMS normal e SN
# ... existing code ...
                    icms_a_deduzir = round(vlr_icms_item, 2) + round(vlr_icms_sn_item, 2)
                # else: (Se FOR monofásico, icms_a_deduzir permanece 0.0)
                
                bc_pis_cofins_item = round(
# ... existing code ...
                    vlr_prod_calculado - 
                    icms_a_deduzir -        # <--- Desconta ICMS (exceto monofásico)
                    round(vlr_icms_st_item, 2) - 
# ... existing code ...
                    round(vlr_fcp_st_item, 2) - 
                    round(vlr_ipi_item, 2),  # <--- Desconta o VLR_IPI (Regra 1)
                2)
# ... existing code ...
                # --- Fim do Bloco ---

                item_data: Dict[str, Any] = {
                    'CHV_NFE': chave_nfe, 'CNPJ_EMITENTE': cnpj_emitente, 'N_ITEM': item.attrib.get('nItem', ''), 
                    'TIPO_NOTA': tipo_nota_texto, # <--- INÍCIO DA MODIFICAÇÃO
                    'COD_PROD': get_text(prod, 'nfe:cProd'), 'DESC_PROD': get_text(prod, 'nfe:xProd'), 
                    'NCM': get_text(prod, 'nfe:NCM'), 
# ... existing code ...
                    'CEST': cest_code,
                    'cBenef': get_text(prod, 'nfe:cBenef'), 
                    'CFOP': cfop_text, 
# ... existing code ...
                    'QTD': quantidade, 
                    'UNID': get_text(prod, 'nfe:uCom'), 
                    'VLR_UNIT': vlr_unit_base, 
# ... existing code ...
                    'VLR_PROD': vlr_prod_calculado, # <-- (Regra 2)
                    'DESPESA_XML': round(vlr_outras_desp, 2),
                    'VLR_ICMS': round(vlr_icms_item, 2), 
# ... existing code ...
                    'VLR_ICMS_ST': round(vlr_icms_st_item, 2), 
                    'VLR_FCP_ST': round(vlr_fcp_st_item, 2), 
                    'VLR_IPI': round(vlr_ipi_item, 2), # <-- (Regra 1)
# ... existing code ...
                    'VLR_PIS': round(vlr_pis_item, 2), 
                    'VLR_COFINS': round(vlr_cofins_item, 2), 
                    'VLR_ICMS_SN': round(vlr_icms_sn_item, 2),
# ... existing code ...
                    'VLR_ICMS_MONO': round(vlr_icms_mono_item, 2), # <-- (Regra 4)
                    'BC_PIS_COFINS_CALC': bc_pis_cofins_item if bc_pis_cofins_item > 0 else 0.0, # <-- (Regra 3)
                    'VLR_TOTAL_NF': dados_impostos['VL_DOC_XML'],
# ... existing code ...
                    'CST_ICMS_XML': cst_icms_xml, 
                    'VLR_BC_ICMS_XML': round(vlr_bc_icms_xml, 2),
                    'pICMS_XML': p_icms_xml
# ... existing code ...
                }
                dados_itens.append(item_data)
                
            dados_impostos['ICMS_SN_XML'] = round(icms_sn_total_itens, 2)
# ... existing code ...
            dados_impostos['ICMS_MONO_XML'] = round(icms_mono_total_itens, 2)

            linha_completa: Dict[str, Any] = {
                'CHV_NFE': chave_nfe, 
# ... existing code ...
                'NUM_NF': numero_nf,
                'CNPJ_EMITENTE': cnpj_emitente,
                'CFOP_XML': '/'.join(sorted(list(filter(None, cfops_set)))) if cfops_set else '',
# ... existing code ...
                'CEST_XML': '/'.join(sorted(list(filter(None, cest_set)))) if cest_set else '',
                # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
                'TIPO_NOTA': tipo_nota_texto
                # --- FIM DA MODIFICAÇÃO ---
# ... existing code ...
            }
            linha_completa.update(dados_impostos)
            dados_totais.append(linha_completa)
# ... existing code ...
            
        except ET.ParseError: 
            logging.warning(f"Ignorando XML mal formatado: {arquivo.name}"); 
# ... existing code ...
            window.write_event_value('-XML_PARSE_ERROR-', arquivo.name); 
            arquivos_com_erro += 1
            continue
# ... existing code ...
        except Exception as e: 
            logging.error(f"Erro inesperado ao processar o XML {arquivo.name}: {e}"); 
            arquivos_com_erro += 1
# ... existing code ...
            continue
        
        window.write_event_value('-PROGRESS_UPDATE-', (i + 1, total_files))

# ... existing code ...
    if not dados_totais: raise Exception("Nenhum XML válido foi processado ou todos resultaram em erro.")
    if arquivos_com_erro > 0:
        logging.warning(f"{arquivos_com_erro} de {total_files} arquivos XML não puderam ser processados.")

# ... existing code ...
    logging.info("Processamento de XMLs concluído. Criando DataFrames e removendo duplicatas...")
    df_totais = pd.DataFrame(dados_totais)
    df_itens = pd.DataFrame(dados_itens) 
# ... existing code ...

    chaves_originais = df_totais.shape[0]
    df_totais.drop_duplicates(subset=['CHV_NFE'], keep='first', inplace=True)
# ... existing code ...
    if df_totais.shape[0] < chaves_originais:
        logging.warning(f"Removidas {chaves_originais - df_totais.shape[0]} notas duplicadas (mesma CHV_NFE) dos totais.")

    itens_originais = df_itens.shape[0]
# ... existing code ...
    df_itens.drop_duplicates(subset=['CHV_NFE', 'N_ITEM'], keep='first', inplace=True)
    if df_itens.shape[0] < itens_originais:
        logging.warning(f"Removidos {itens_originais - df_itens.shape[0]} itens duplicados (mesma CHV_NFE + N_ITEM).")
# ... existing code ...
    
    global df_itens_global
    df_itens_global = df_itens 
    
# ... existing code ...
    return df_totais 


def ler_regras_acumuladores(caminho_regras: Path) -> pd.DataFrame:
# ... existing code ...
    # (Esta função permanece inalterada)
    logging.info('Lendo arquivo de regras de acumuladores...')
    try:
# ... existing code ...
        dtype_map = {'CNPJ_CPF': str, 'CFOP': str, 'ACUMULADOR': str}
        # Verifica extensão (case-insensitive)
        suffix = caminho_regras.suffix.lower()
# ... existing code ...
        if suffix == '.csv':
            # Tenta com separador automático primeiro
            try:
# ... existing code ...
                df = pd.read_csv(caminho_regras, dtype=dtype_map, sep=None, engine='python', encoding='utf-8-sig')
                if len(df.columns) < 3: raise ValueError("Poucas colunas detectadas.")
            except Exception:
# ... existing code ...
                logging.warning("Detecção automática falhou. Tentando ',' e utf-8...")
                try: # Tenta vírgula (comum no Brasil)
                    df = pd.read_csv(caminho_regras, dtype=dtype_map, sep=',', encoding='utf-8-sig')
# ... existing code ...
                except Exception:
                    logging.warning("Falha com ','. Tentando ';' e latin-1...")
                    df = pd.read_csv(caminho_regras, dtype=dtype_map, sep=';', encoding='latin-1') # Fallback
# ... existing code ...
        elif suffix in ['.xlsx', '.xls']:
            try: df = pd.read_excel(caminho_regras, sheet_name='CNPJ/CFOP (SPED)', dtype=dtype_map)
            except Exception: logging.warning("'CNPJ/CFOP (SPED)' sheet not found. Reading the first sheet."); df = pd.read_excel(caminho_regras, dtype=dtype_map)
# ... existing code ...
        else: raise ValueError("Formato de arquivo de regras não suportado. Use .csv ou .xlsx/.xls")

        required_cols = ['CNPJ_CPF', 'CFOP', 'ACUMULADOR']
        df.columns = df.columns.str.strip() # Limpa nomes das colunas
# ... existing code ...
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols: raise ValueError(f"O arquivo de regras não contém as colunas obrigatórias: {', '.join(missing_cols)}. Colunas encontradas: {df.columns.tolist()}")
        
        for col in required_cols: df[col] = df[col].astype(str).str.strip() # Garante string e remove espaços
# ... existing code ...
        
        # Normaliza CNPJ/CPF (remove pontuação)
        def _normalize_cnpj_cpf(text: str) -> str:
# ... existing code ...
            if not isinstance(text, str): return ''
            return ''.join(filter(str.isdigit, text))
        df['CNPJ_CPF'] = df['CNPJ_CPF'].apply(_normalize_cnpj_cpf)
# ... existing code ...
            
        df.dropna(subset=required_cols, inplace=True) # Remove linhas onde a normalização falhou
        
        # Trata ACUMULADOR para remover ".0"
# ... existing code ...
        df['ACUMULADOR'] = df['ACUMULADOR'].apply(
            lambda x: str(int(float(x))) if isinstance(x, str) and x.replace('.', '', 1).isdigit() and float(x) == int(float(x)) else str(x)
        )
# ... existing code ...
        df['ACUMULADOR'] = df['ACUMULADOR'].str.replace(r'\.0$', '', regex=True)

        duplicates = df.duplicated(subset=['CNPJ_CPF', 'CFOP'], keep=False)
        if duplicates.any():
# ... existing code ...
            logging.warning("Regras duplicadas (mesmo CNPJ_CPF e CFOP) encontradas. Marcando como 'REVISAR'.")
            df.loc[duplicates, 'ACUMULADOR'] = 'REVISAR'
        df.drop_duplicates(subset=['CNPJ_CPF', 'CFOP'], keep='first', inplace=True)
# ... existing code ...
        
        logging.info(f"Encontradas {len(df)} regras de acumuladores únicas.")
        return df
    except FileNotFoundError: raise Exception(f"Arquivo de regras não encontrado em: {caminho_regras}")
# ... existing code ...
    except ImportError: sg.popup_error("A biblioteca 'openpyxl' (para .xlsx) ou 'xlrd' (para .xls) é necessária.\n\nInstale com:\npip install openpyxl xlrd", title="Dependência Faltando"); raise
    except Exception as e: logging.error(f"Erro ao processar o arquivo de regras: {e}"); raise

def check_cfop_status(row: pd.Series) -> str:
# ... existing code ...
    # (Esta função permanece inalterada)
    xml_cfops_str, sped_cfops_str = str(row.get('CFOP_XML', '')), str(row.get('CFOP_SPED', ''))
    xml_cfops = set(filter(None, xml_cfops_str.split('/')))
# ... existing code ...
    sped_cfops = set(filter(None, sped_cfops_str.split('/')))
    if not xml_cfops and not sped_cfops: return 'N/A'
    if not xml_cfops or not sped_cfops: return 'DIVERGENTE'
# ... existing code ...
    if len(xml_cfops) == 1 and len(sped_cfops) == 1:
        xml_cfop = list(xml_cfops)[0]; sped_cfop = list(sped_cfops)[0]
        expected_sped_cfop = xml_cfop
# ... existing code ...
        if xml_cfop.startswith('5'): expected_sped_cfop = '1' + xml_cfop[1:]
        elif xml_cfop.startswith('6'): expected_sped_cfop = '2' + xml_cfop[1:]
        elif xml_cfop.startswith('7'): expected_sped_cfop = '3' + xml_cfop[1:]
# ... existing code ...
        return 'OK' if sped_cfop == expected_sped_cfop else 'DIVERGENTE'
    expected_sped_equivalents = set()
    for cfop in xml_cfops:
# ... existing code ...
        if cfop.startswith('5'): expected_sped_equivalents.add('1' + cfop[1:])
        elif cfop.startswith('6'): expected_sped_equivalents.add('2' + cfop[1:])
        elif cfop.startswith('7'): expected_sped_equivalents.add('3' + cfop[1:])
# ... existing code ...
        else: expected_sped_equivalents.add(cfop)
    if sped_cfops == expected_sped_equivalents: return 'OK (Múltiplos)'
    else: return 'REVISAR (Múltiplos)'
# ... existing code ...


def calcular_status_geral(row: pd.Series) -> str:
    # (Esta função permanece inalterada)
# ... existing code ...
    if row['SITUACAO_NOTA'] in ['FALTA XML', 'FALTA NO SPED']: return row['SITUACAO_NOTA']
    status_cols = [col for col in row.index if col.startswith('STATUS_')]
    all_status_values = row[status_cols].values
# ... existing code ...
    if 'DIVERGENTE' in all_status_values: return 'DIVERGENTE'
    # Inclui 'REVISAR (Múltiplos)' na checagem
    if 'REVISAR' in all_status_values or 'REVISAR (Múltiplos)' in all_status_values or row['SITUACAO_NOTA'] == 'SEM CNPJ NO XML': return 'REVISAR'
# ... existing code ...
    return 'OK'


def _executar_analise_detalhada_interna(df_itens_xml: pd.DataFrame, arquivo_excel_regras: Path) -> pd.DataFrame:
# ... existing code ...
    # (Esta função permanece inalterada)
    logging.info(f"Iniciando cruzamento detalhado com: {arquivo_excel_regras.name}")
    df_regras_detalhadas: Optional[pd.DataFrame] = None
# ... existing code ...
    try:
        if not arquivo_excel_regras.exists(): raise FileNotFoundError(f"Arquivo de regras detalhadas não encontrado: {arquivo_excel_regras}")
        try: df_regras_detalhadas = pd.read_excel(arquivo_excel_regras, sheet_name='Planilha1')
# ... existing code ...
        except Exception: 
            try: df_regras_detalhadas = pd.read_excel(arquivo_excel_regras); logging.warning(f"'Planilha1' não encontrada. Lendo a primeira aba.")
            except Exception as e_inner: raise ValueError(f"Erro ao ler o arquivo de regras Excel: {e_inner}")
# ... existing code ...
        if df_regras_detalhadas is None or df_regras_detalhadas.empty: raise ValueError("Arquivo de regras detalhadas vazio ou inválido.")
        logging.info(f"[DEBUG] Colunas originais lidas das regras: {df_regras_detalhadas.columns.tolist()}")
        df_regras_detalhadas.columns = df_regras_detalhadas.columns.str.strip()
# ... existing code ...
        logging.info(f"[DEBUG] Colunas das regras após limpeza (.strip()): {df_regras_detalhadas.columns.tolist()}")
        if 'NCM' not in df_regras_detalhadas.columns: raise ValueError("Coluna 'NCM' não encontrada no arquivo de regras detalhadas.")
        df_itens_xml['NCM'] = df_itens_xml['NCM'].astype(str).str.strip() 
# ... existing code ...
        df_regras_detalhadas['NCM'] = df_regras_detalhadas['NCM'].astype(str).str.strip() 
        if df_regras_detalhadas.duplicated(subset=['NCM']).any():
            logging.warning("NCMs duplicados encontrados nas regras. Mantendo apenas a primeira ocorrência.")
# ... existing code ...
            df_regras_detalhadas.drop_duplicates(subset=['NCM'], keep='first', inplace=True)
        colunas_regras_para_usar = ['NCM', 'PRODUTO', 'ST', 'CST PIS/COFINS', 'MVA ORIGINAL']
        colunas_regras_existentes = [col for col in colunas_regras_para_usar if col in df_regras_detalhadas.columns]
# ... existing code ...
        logging.info(f"[DEBUG] Colunas selecionadas das regras para o merge: {colunas_regras_existentes}")
        df_analise = pd.merge(df_itens_xml, df_regras_detalhadas[colunas_regras_existentes], on='NCM', how='left', suffixes=('_XML', '_REGRA'))
        logging.info(f"[DEBUG] Colunas no dataframe após o merge: {df_analise.columns.tolist()}")
# ... existing code ...
        coluna_regras_pis_original = 'CST PIS/COFINS'
        if coluna_regras_pis_original in df_analise.columns:
            logging.info(f"Traduzindo a coluna '{coluna_regras_pis_original}'...")
# ... existing code ...
            df_analise[coluna_regras_pis_original] = df_analise[coluna_regras_pis_original].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
            conditions = [df_analise[coluna_regras_pis_original] == '4', df_analise[coluna_regras_pis_original] == '6', df_analise[coluna_regras_pis_original] == '-']
            choices = ['MONOFÁSICO', 'ALÍQUOTA 0', 'NORMAL']
# ... existing code ...
            # Usa np.select e garante que o default seja 'NORMAL' para outros casos não vazios/NaN
            df_analise['REGIME_PIS_COFINS'] = np.select(conditions, choices, default='NORMAL')
            # Onde a coluna original era vazia ou NaN, define como N/A
# ... existing code ...
            df_analise.loc[df_analise[coluna_regras_pis_original].isna() | (df_analise[coluna_regras_pis_original] == ''), 'REGIME_PIS_COFINS'] = 'N/A'
            df_analise['REGIME_PIS_COFINS'] = df_analise['REGIME_PIS_COFINS'].fillna('N/A') # Garante
        else:
# ... existing code ...
            logging.warning(f"Coluna '{coluna_regras_pis_original}' não encontrada nas regras. Tradução PIS/COFINS ignorada."); df_analise['REGIME_PIS_COFINS'] = 'N/A'
        logging.info("Merge detalhado (PROCV por NCM) aplicado.")
        return df_analise
# ... existing code ...
    except Exception as e:
        logging.error(f"Erro durante a análise detalhada interna: {e}")
        return df_itens_xml # Retorna original em caso de erro
# ... existing code ...


def executar_analise_completa(
    caminho_sped: Path, pasta_xmls: Path, caminho_regras: Path, window: sg.Window, username: str,
# ... existing code ...
    cfop_sem_credito_icms: List[str], cfop_sem_credito_ipi: List[str], tolerancia_valor: float,
    caminho_regras_detalhadas: Optional[Path] = None 
) -> None:
# ... existing code ...
    
    global df_itens_global
    try:
# ... existing code ...
        logging.info(f"Análise iniciada pelo usuário: {username}.")
        
        # As funções dos Passos 1 e 2 são chamadas aqui
        df_sped, df_sped_itens = extrair_dados_sped(caminho_sped)
# ... existing code ...
        df_xml = processar_pasta_xml(pasta_xmls, window) 
        
        df_regras = ler_regras_acumuladores(caminho_regras)
# ... existing code ...
        regras_map = df_regras.set_index(['CNPJ_CPF', 'CFOP'])['ACUMULADOR'].to_dict()

        # Função get_acumulador (inalterada)
        def get_acumulador(row: pd.Series, regras_map: Dict[Tuple[str, str], str]) -> str:
# ... existing code ...
            cnpj_raw = row.get('CNPJ_EMITENTE', '')
            if not cnpj_raw or pd.isna(cnpj_raw): return ''
            cnpj = ''.join(filter(str.isdigit, str(cnpj_raw)))
# ... existing code ...
            if not cnpj: return ''
            cfops_str = str(row.get('CFOP_SPED', '')) if pd.notna(row.get('CFOP_SPED')) and row.get('CFOP_SPED') else str(row.get('CFOP_XML', ''))
            cfops = set(filter(None, cfops_str.split('/')))
# ... existing code ...
            if not cfops: return ''
            found_acumuladores: set[str] = set()
            for cfop in cfops:
# ... existing code ...
                acumulador = regras_map.get((cnpj, str(cfop))) 
                if acumulador: found_acumuladores.add(acumulador)
            if not found_acumuladores: return ''
# ... existing code ...
            elif 'REVISAR' in found_acumuladores: return 'REVISAR'
            elif len(found_acumuladores) > 1:
                logging.warning(f"Múltiplos acumuladores ({found_acumuladores}) para CNPJ {cnpj}, CFOPs {cfops} na nota {row.get('CHV_NFE', '')}. Marcado REVISAR.")
# ... existing code ...
                return 'REVISAR'
            else: return found_acumuladores.pop()

        logging.info('Cruzando dados SPED x XML (Cabeçalhos)...')
# ... existing code ...
        df_recon = pd.merge(df_xml, df_sped, on='CHV_NFE', how='outer', indicator=True) 

        df_recon['SITUACAO_NOTA'] = np.select(
            [df_recon['_merge'] == 'left_only', df_recon['_merge'] == 'right_only'],
# ... existing code ...
            ['FALTA NO SPED', 'FALTA XML'],
            default='OK'
        )
# ... existing code ...
        df_recon.drop(columns=['_merge'], inplace=True)

        numeric_cols = ['VL_DOC_XML', 'VL_DOC_SPED', 'ICMS_XML', 'ICMS_SPED', 'ICMS_ST_XML', 'ICMS_ST_SPED', 'FCP_ST_XML', 'FCP_ST_SPED', 'ICMS_SN_XML', 'ICMS_SN_SPED', 'ICMS_MONO_XML', 'ICMS_MONO_SPED', 'IPI_XML', 'IPI_SPED', 'IPI_DEVOL_XML', 'IPI_DEVOL_SPED', 'PIS_SPED', 'COFINS_SPED']
# ... existing code ...
        
        # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
        string_cols = [ 'CHV_NFE', 'NUM_NF', 'CNPJ_EMITENTE', 'CFOP_XML', 'CFOP_SPED', 'CEST_XML', 'TIPO_NOTA' ] 
        # --- FIM DA MODIFICAÇÃO ---
# ... existing code ...
        
        for col in numeric_cols:
            if col not in df_recon.columns: df_recon[col] = 0.0
# ... existing code ...
        for col in string_cols:
             if col not in df_recon.columns: df_recon[col] = ''
        df_recon[numeric_cols] = df_recon[numeric_cols].fillna(0).round(2)
# ... existing code ...
        df_recon[string_cols] = df_recon[string_cols].fillna('')
        
        df_recon.loc[(df_recon['SITUACAO_NOTA'] == 'OK') & (df_recon['CNPJ_EMITENTE'] == ''), 'SITUACAO_NOTA'] = 'SEM CNPJ NO XML'

# ... existing code ...
        logging.info('Aplicando regras de acumuladores...')
        df_recon['ACUMULADOR'] = df_recon.apply(get_acumulador, axis=1, regras_map=regras_map)
        
        # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
        # Bloco de tradução do TIPO_NOTA foi removido (já vem traduzido do XML)
        # --- FIM DA MODIFICAÇÃO ---
# ... existing code ...
        
        df_recon['ICMS_TOTAL_XML'] = (df_recon['ICMS_XML'] + df_recon['ICMS_SN_XML']).round(2)
        df_recon['IPI_TOTAL_XML'] = (df_recon['IPI_XML'] + df_recon['IPI_DEVOL_XML']).round(2)

# ... existing code ...
        # Esta é a lógica de correção do IPI Devolvido (Regra 1)
        logging.info("Ajustando IPI_SPED para notas de devolução (onde IPI_XML=0 e IPI_DEVOL_XML>0)...")
        condicao_devolucao_ipi = (
# ... existing code ...
            (df_recon['IPI_XML'] == 0) & 
            (df_recon['IPI_DEVOL_XML'] > 0) & 
            (df_recon['IPI_TOTAL_XML'] == df_recon['IPI_DEVOL_XML']) 
# ... existing code ...
        )
        df_recon['IPI_SPED'] = np.where(
            condicao_devolucao_ipi,
# ... existing code ...
            df_recon['IPI_TOTAL_XML'], 
            df_recon['IPI_SPED']    
        )
# ... existing code ...
        # --- FIM DA LÓGICA DO IPI DEVOLVIDO ---

        df_recon['STATUS_CFOP'] = df_recon.apply(check_cfop_status, axis=1) 
        impostos_a_verificar = ['ICMS', 'ICMS_ST', 'IPI', 'FCP_ST', 'ICMS_MONO']
# ... existing code ...
        for imposto in impostos_a_verificar:
            sped_col, status_col = f'{imposto}_SPED', f'STATUS_{imposto}'; xml_col = f'{imposto}_XML'; xml_total_col = f'{imposto}_TOTAL_XML' if imposto in ['ICMS', 'IPI'] else xml_col
            if sped_col not in df_recon.columns: df_recon[sped_col] = 0.0
# ... existing code ...
            if xml_total_col not in df_recon.columns: df_recon[xml_total_col] = df_recon[xml_col] if xml_col in df_recon.columns else 0.0
            cond_cfop_sem_credito = pd.Series(False, index=df_recon.index)
            cfop_sped_col_exists = 'CFOP_SPED' in df_recon.columns 
# ... existing code ...
            if imposto == 'ICMS' and cfop_sem_credito_icms and cfop_sped_col_exists: 
                 cond_cfop_sem_credito = df_recon['CFOP_SPED'].apply(lambda x: isinstance(x, str) and any(cfop in x.split('/') for cfop in cfop_sem_credito_icms))
            elif imposto == 'IPI' and cfop_sem_credito_ipi and cfop_sped_col_exists: 
# ... existing code ...
                 cond_cfop_sem_credito = df_recon['CFOP_SPED'].apply(lambda x: isinstance(x, str) and any(cfop in x.split('/') for cfop in cfop_sem_credito_ipi))
            cond_valores_iguais = (df_recon[xml_total_col] - df_recon[sped_col]).abs() <= tolerancia_valor
            df_recon[status_col] = np.where(cond_valores_iguais | cond_cfop_sem_credito, 'OK', 'DIVERGENTE')
# ... existing code ...
        
        cond_valor_divergente = (df_recon['VL_DOC_XML'] - df_recon['VL_DOC_SPED']).abs() > tolerancia_valor
        df_recon['STATUS_VALOR'] = np.where(cond_valor_divergente & (df_recon['SITUACAO_NOTA'] == 'OK'), 'DIVERGENTE', 'OK')
# ... existing code ...
        
        logging.info("Somando BC_PIS_COFINS_CALC dos itens para o total da nota...")
        if df_itens_global is not None and 'BC_PIS_COFINS_CALC' in df_itens_global.columns:
# ... existing code ...
            df_itens_sum_bc = df_itens_global.groupby('CHV_NFE')['BC_PIS_COFINS_CALC'].sum().round(2).reset_index()
            df_recon = pd.merge(df_recon, df_itens_sum_bc, on='CHV_NFE', how='left')
            df_recon['BC_PIS_COFINS_CALC'] = df_recon['BC_PIS_COFINS_CALC'].fillna(0)
# ... existing code ...
        else:
            logging.warning("df_itens_global ou BC_PIS_COFINS_CALC não encontrado. BC PIS/COFINS será 0.")
            df_recon['BC_PIS_COFINS_CALC'] = 0.0
# ... existing code ...
        df_recon['BC_PIS_COFINS_CALC'] = df_recon['BC_PIS_COFINS_CALC'].apply(lambda x: max(x, 0))
        df_recon['PIS_CALC'] = (df_recon['BC_PIS_COFINS_CALC'] * 0.0165).round(2)
        df_recon['COFINS_CALC'] = (df_recon['BC_PIS_COFINS_CALC'] * 0.0760).round(2)
# ... existing code ...
        df_recon['STATUS_PIS'] = np.where((df_recon['PIS_CALC'] - df_recon['PIS_SPED']).abs() <= tolerancia_valor, 'OK', 'DIVERGENTE')
        df_recon['STATUS_COFINS'] = np.where((df_recon['COFINS_CALC'] - df_recon['COFINS_SPED']).abs() <= tolerancia_valor, 'OK', 'DIVERGENTE')
        status_cols_to_na = [col for col in df_recon.columns if col.startswith('STATUS_')]
# ... existing code ...
        df_recon.loc[df_recon['SITUACAO_NOTA'] != 'OK', status_cols_to_na] = 'N/A'
        df_recon['STATUS_GERAL'] = df_recon.apply(calcular_status_geral, axis=1)

        # --- PREPARAÇÃO DOS DADOS DOS ITENS (UNIFICADO) ---
# ... existing code ...
        df_itens_final = df_itens_global.copy() if df_itens_global is not None else pd.DataFrame()

        def check_item_cfop(row: pd.Series) -> str:
            xml_cfop = str(row.get('CFOP', '')) 
# ... existing code ...
            sped_item_cfop = str(row.get('CFOP_SPED_ITEM', '')) 
            if sped_item_cfop == 'N/A no SPED' or not sped_item_cfop: return 'REVISAR (Sem SPED)'
            if not xml_cfop: return 'REVISAR (Sem XML)'
# ... existing code ...
            expected_sped_cfop = xml_cfop
            if xml_cfop.startswith('5'): expected_sped_cfop = '1' + xml_cfop[1:]
            elif xml_cfop.startswith('6'): expected_sped_cfop = '2' + xml_cfop[1:]
# ... existing code ...
            elif xml_cfop.startswith('7'): expected_sped_cfop = '3' + xml_cfop[1:]
            return 'OK' if sped_item_cfop == expected_sped_cfop else 'DIVERGENTE'

# ... existing code ...
        if not df_itens_final.empty: 
            if not df_sped_itens.empty:
                logging.info("Cruzando itens XML x SPED (C170) usando N_ITEM...")
                df_itens_final = pd.merge(df_itens_final, df_sped_itens, 
# ... existing code ...
                                            left_on=['CHV_NFE', 'N_ITEM'], 
                                            right_on=['CHV_NFE', 'N_ITEM_SPED'], 
                                            how='left')
# ... existing code ...
                
                df_itens_final.drop(columns=['N_ITEM_SPED', 'COD_PROD_SPED'], inplace=True, errors='ignore')
                df_itens_final['CFOP_SPED_ITEM'] = df_itens_final['CFOP_SPED_ITEM'].fillna('N/A no SPED')
# ... existing code ...
                df_itens_final['VLR_IPI_SPED_ITEM'] = df_itens_final.get('VLR_IPI_SPED_ITEM', 0.0).fillna(0.0)
            else:
                logging.warning("Itens SPED (C170) não encontrados. CFOP do item ficará 'N/A'.")
# ... existing code ...
                df_itens_final['CFOP_SPED_ITEM'] = 'N/A no SPED' 
                df_itens_final['VLR_IPI_SPED_ITEM'] = 0.0 
            
            logging.info("Calculando status do CFOP a nível de item...")
# ... existing code ...
            df_itens_final['STATUS_CFOP_ITEM'] = df_itens_final.apply(check_item_cfop, axis=1)
        
        if caminho_regras_detalhadas and not df_itens_final.empty:
# ... existing code ...
            logging.info("Iniciando análise detalhada opcional (PROCV)...")
            try: df_itens_final = _executar_analise_detalhada_interna(df_itens_final, caminho_regras_detalhadas)
            except Exception as e: logging.warning(f"Falha na análise detalhada: {e}. Colunas das regras não adicionadas.")

# ... existing code ...
        # --- Bloco de Merge e Prorateio (Início) ---
        if not df_itens_final.empty and not df_recon.empty: 
            
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            recon_cols_to_merge = [
                'CHV_NFE', 'NUM_NF', 'ACUMULADOR', 'SITUACAO_NOTA', 'STATUS_GERAL',
                'TIPO_NOTA', # <-- ADICIONADO
                'STATUS_VALOR', 'VL_DOC_XML', 'VL_DOC_SPED', 
                'STATUS_CFOP', 
                
                'STATUS_ICMS', 'ICMS_SPED', 'ICMS_TOTAL_XML',
                'STATUS_ICMS_ST', 'ICMS_ST_SPED', 'ICMS_ST_XML',
                'STATUS_FCP_ST', 'FCP_ST_SPED', 'FCP_ST_XML',
                
                'STATUS_IPI', 'IPI_TOTAL_XML', 
                # 'IPI_SPED', # <-- REMOVIDO (Usando lógica C170)

                'STATUS_ICMS_MONO', 'ICMS_MONO_SPED', 'ICMS_MONO_XML',
                'STATUS_PIS', 'PIS_CALC', 'PIS_SPED', 
                'STATUS_COFINS', 'COFINS_CALC', 'COFINS_SPED',
                
                'ICMS_SN_XML' 
            ]
            # --- FIM DA MODIFICAÇÃO ---
            
            cols_existentes_em_recon = [col for col in recon_cols_to_merge if col in df_recon.columns]
            
            cols_to_drop_from_itens = [
                col for col in cols_existentes_em_recon 
                if col in df_itens_final.columns and 
                col not in ['CHV_NFE', 'BC_PIS_COFINS_CALC', 'PIS_CALC', 'COFINS_CALC']
            ]
            if cols_to_drop_from_itens:
                df_itens_final = df_itens_final.drop(columns=cols_to_drop_from_itens)
            
            df_itens_final = pd.merge(
                df_itens_final, 
                df_recon[cols_existentes_em_recon], 
                on='CHV_NFE', 
                how='left',
                suffixes=('_ITEM', '_TOTAL_NOTA') 
            )
            
            df_itens_final.rename(columns={
                'BC_PIS_COFINS_CALC_ITEM': 'BC_PIS_COFINS_CALC', 
                'PIS_CALC_ITEM': 'PIS_CALC',
                'COFINS_CALC_ITEM': 'COFINS_CALC',
                'PIS_SPED_ITEM': 'PIS_SPED', 
                'COFINS_SPED_ITEM': 'COFINS_SPED',
                'BC_PIS_COFINS_CALC_TOTAL_NOTA': 'BC_PIS_COFINS_CALC_TOTAL',
                'PIS_CALC_TOTAL_NOTA': 'PIS_CALC_TOTAL',
                'COFINS_CALC_TOTAL_NOTA': 'COFINS_CALC_TOTAL',
                'PIS_SPED_TOTAL_NOTA': 'PIS_SPED_TOTAL',
                'COFINS_SPED_TOTAL_NOTA': 'COFINS_SPED_TOTAL'
            }, inplace=True)

            cols_preencher = [col for col in cols_existentes_em_recon if col != 'CHV_NFE']
            cols_preencher.extend(['PIS_CALC_TOTAL', 'COFINS_CALC_TOTAL', 'PIS_SPED_TOTAL', 'COFINS_SPED_TOTAL'])
            for col in cols_preencher:
                if col in df_itens_final.columns: 
                    if pd.api.types.is_numeric_dtype(df_itens_final[col]):
                        df_itens_final[col] = df_itens_final[col].fillna(0)
                    else:
                        df_itens_final[col] = df_itens_final[col].fillna('')

            # --- INÍCIO DO Cálculo Proporcional de Impostos ---
            logging.info("Calculando impostos proporcionais a nível de item...")
            df_itens_final['VLR_PROD'] = pd.to_numeric(df_itens_final['VLR_PROD'], errors='coerce').fillna(0)
            df_itens_final['VL_DOC_XML'] = pd.to_numeric(df_itens_final['VL_DOC_XML'], errors='coerce').fillna(0)
            df_itens_final['TAXA_PROPORCAO_ITEM'] = np.where(
                df_itens_final['VL_DOC_XML'] > 0,
                df_itens_final['VLR_PROD'] / df_itens_final['VL_DOC_XML'],
                0 
            )
            
            # --- INÍCIO DA MODIFICAÇÃO (Lógica IPI C170) ---
            colunas_para_prorratear = [
                'ICMS_SPED', 
                # 'ICMS_TOTAL_XML', # <-- REMOVIDO 
                'ICMS_ST_SPED', 'ICMS_ST_XML',
                'FCP_ST_SPED', 'FCP_ST_XML',
                
                # 'IPI_SPED', # <-- REMOVIDO
                # 'IPI_TOTAL_XML', # <-- REMOVIDO
                
                'ICMS_MONO_SPED', 'ICMS_MONO_XML',
                
                'PIS_SPED_TOTAL', 
                'COFINS_SPED_TOTAL'
            ]
            # --- FIM DA MODIFICAÇÃO ---
            
            for col in colunas_para_prorratear:
                if col in df_itens_final.columns:
                    df_itens_final[col] = pd.to_numeric(df_itens_final[col], errors='coerce').fillna(0)
                    novo_nome_col = col.replace('_TOTAL', '')
                    df_itens_final[novo_nome_col] = (df_itens_final[col] * df_itens_final['TAXA_PROPORCAO_ITEM']).round(2)
                    if novo_nome_col != col:
                        df_itens_final.drop(columns=[col], inplace=True, errors='ignore')
            
            df_itens_final.drop(columns=['TAXA_PROPORCAO_ITEM'], inplace=True, errors='ignore')
            df_itens_final.drop(columns=['PIS_CALC_TOTAL', 'COFINS_CALC_TOTAL'], inplace=True, errors='ignore')

            if 'ICMS_TOTAL_XML' in df_itens_final.columns and 'VLR_ICMS' in df_itens_final.columns:
                df_itens_final['ICMS_TOTAL_XML'] = df_itens_final['VLR_ICMS']
            if 'BC_PIS_COFINS_CALC' in df_itens_final.columns:
                df_itens_final['PIS_CALC'] = (df_itens_final['BC_PIS_COFINS_CALC'] * 0.0165).round(2)
                df_itens_final['COFINS_CALC'] = (df_itens_final['BC_PIS_COFINS_CALC'] * 0.0760).round(2)
            else:
                df_itens_final['PIS_CALC'] = 0.0
                df_itens_final['COFINS_CALC'] = 0.0
            
            if 'MVA ORIGINAL' in df_itens_final.columns:
                df_itens_final['MVA ORIGINAL'] = pd.to_numeric(df_itens_final['MVA ORIGINAL'], errors='coerce').fillna(0)
            
            if 'VLR_ICMS' in df_itens_final.columns and 'VLR_ICMS_SN' in df_itens_final.columns and 'VLR_ICMS_MONO' in df_itens_final.columns:
                df_itens_final['VLR_ICMS'] = pd.to_numeric(df_itens_final['VLR_ICMS'], errors='coerce').fillna(0)
                df_itens_final['VLR_ICMS_SN'] = pd.to_numeric(df_itens_final['VLR_ICMS_SN'], errors='coerce').fillna(0)
                df_itens_final['VLR_ICMS_MONO'] = pd.to_numeric(df_itens_final['VLR_ICMS_MONO'], errors='coerce').fillna(0)
                df_itens_final['VLR_ICMS_TOTAL_ITEM'] = (df_itens_final['VLR_ICMS'] + df_itens_final['VLR_ICMS_SN'] + df_itens_final['VLR_ICMS_MONO']).round(2)
            else:
                df_itens_final['VLR_ICMS_TOTAL_ITEM'] = df_itens_final['VLR_ICMS'] if 'VLR_ICMS' in df_itens_final.columns else 0.0
            
            if 'VL_DOC_XML' in df_itens_final.columns and 'VL_DOC_SPED' in df_itens_final.columns:
                df_itens_final['DIF_VALOR_TOTAL'] = (df_itens_final['VL_DOC_XML'] - df_itens_final['VL_DOC_SPED']).round(2)
            else:
                df_itens_final['DIF_VALOR_TOTAL'] = 0.0
                
        # --- FIM Bloco de Merge e Prorateio ---

        # --- GERAÇÃO DO RELATÓRIO EXCEL ---
        caminho_saida = caminho_sped.parent / f'Relatorio_Conciliacao_Fiscal_{time.strftime("%Y%m%d_%H%M%S")}.xlsx' 
        logging.info(f"Gerando relatório em Excel: {caminho_saida}")
        try: writer = pd.ExcelWriter(str(caminho_saida), engine='xlsxwriter')
        except ImportError: sg.popup_error("'XlsxWriter' é necessário. Instale com: pip install XlsxWriter"); raise
        
        workbook = writer.book
        header_format = workbook.add_format({'bold': True, 'bg_color': '#2D3E50', 'font_color': '#FFFFFF', 'align': 'center', 'valign': 'vcenter', 'border': 1})
        currency_format = workbook.add_format({'num_format': 'R$ #,##0.00'})
        percent_format = workbook.add_format({'num_format': '0.00%'}) 
        number_format = workbook.add_format({'num_format': '#,##0.0000'}) 
        mva_format = workbook.add_format({'num_format': '0.00'})
        ok_format = workbook.add_format({'bg_color': '#C6EFCE', 'font_color': '#006100'})
        divergent_format_red = workbook.add_format({'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
        revisar_format = workbook.add_format({'bg_color': '#FFEB9C', 'font_color': '#9C6500'})
        multiple_cfop_format = workbook.add_format({'bg_color': '#FFFF00', 'bold': True}) 
        na_format = workbook.add_format({'font_color': '#808080', 'italic': True})


        # --- GERAÇÃO DA ABA 'Conciliacao' ---
        
        # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
        colunas_relatorio = [
            'STATUS_GERAL', 'SITUACAO_NOTA', 'CHV_NFE', 'NUM_NF', 'CNPJ_EMITENTE', 'ACUMULADOR', 
            'TIPO_NOTA', # <-- ADICIONADO
            'STATUS_VALOR', 'VL_DOC_XML', 'VL_DOC_SPED', 
            'STATUS_CFOP', 'CFOP_XML', 'CFOP_SPED', 
            'CEST_XML',
            'STATUS_ICMS', 'ICMS_TOTAL_XML', 'ICMS_SPED', 
            'STATUS_ICMS_ST', 'ICMS_ST_XML', 'ICMS_ST_SPED', 
            'STATUS_FCP_ST', 'FCP_ST_XML', 'FCP_ST_SPED', 
            'STATUS_IPI', 'IPI_TOTAL_XML', 'IPI_SPED', 
            'STATUS_ICMS_MONO', 'ICMS_MONO_XML', 'ICMS_MONO_SPED', 
            'BC_PIS_COFINS_CALC', 'STATUS_PIS', 'PIS_CALC', 'PIS_SPED', 
            'STATUS_COFINS', 'COFINS_CALC', 'COFINS_SPED',
            # 'FINNFE' # <-- REMOVIDO
        ] 
        # --- FIM DA MODIFICAÇÃO ---
        
        df_recon_relatorio = df_recon[[col for col in colunas_relatorio if col in df_recon.columns]] 
        df_recon_relatorio.to_excel(writer, sheet_name='Conciliacao', index=False, startrow=1, header=False)
        worksheet_conciliacao = writer.sheets['Conciliacao']
        for col_num, value in enumerate(df_recon_relatorio.columns.values): worksheet_conciliacao.write(0, col_num, value, header_format)
        
        # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
        status_cols_conc = [col for col in df_recon_relatorio.columns if col.startswith('STATUS_')] + ['SITUACAO_NOTA', 'TIPO_NOTA']
        # --- FIM DA MODIFICAÇÃO ---
        
        for col_name in status_cols_conc:
             try:
                col_idx = df_recon_relatorio.columns.get_loc(col_name)
                worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"OK"', 'format': ok_format})
                worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': 'containing', 'value': 'REVISAR', 'format': revisar_format})
                worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"DIVERGENTE"', 'format': divergent_format_red})
                worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"FALTA XML"', 'format': divergent_format_red})
                worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"FALTA NO SPED"', 'format': divergent_format_red})
                worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"SEM CNPJ NO XML"', 'format': revisar_format})
                worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"N/A"', 'format': na_format})
                
                # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
                if col_name == 'TIPO_NOTA':
                    worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"Complementar"', 'format': revisar_format})
                    worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"Ajuste"', 'format': revisar_format})
                    worksheet_conciliacao.conditional_format(1, col_idx, len(df_recon_relatorio), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"Devolução"', 'format': divergent_format_red})
                # --- FIM DA MODIFICAÇÃO ---
             except KeyError: pass


        cfop_xml_idx = df_recon_relatorio.columns.get_loc('CFOP_XML') if 'CFOP_XML' in df_recon_relatorio.columns else -1
        cfop_sped_idx = df_recon_relatorio.columns.get_loc('CFOP_SPED') if 'CFOP_SPED' in df_recon_relatorio.columns else -1
        status_cfop_idx = df_recon_relatorio.columns.get_loc('STATUS_CFOP') if 'STATUS_CFOP' in df_recon_relatorio.columns else -1
        for index, row in df_recon_relatorio.iterrows():
            if cfop_xml_idx != -1 and '/' in str(row.get('CFOP_XML','')): worksheet_conciliacao.write(index + 1, cfop_xml_idx, row['CFOP_XML'], multiple_cfop_format)
            if cfop_sped_idx != -1 and '/' in str(row.get('CFOP_SPED','')): worksheet_conciliacao.write(index + 1, cfop_sped_idx, row['CFOP_SPED'], multiple_cfop_format)
            if status_cfop_idx != -1 and 'Múltiplos' in str(row.get('STATUS_CFOP','')): format_to_use = revisar_format if 'REVISAR' in str(row['STATUS_CFOP']) else multiple_cfop_format; worksheet_conciliacao.write(index + 1, status_cfop_idx, row['STATUS_CFOP'], format_to_use)
        
        for i, col_name in enumerate(df_recon_relatorio.columns):
            if any(substring in col_name for substring in ['VL_', 'ICMS', 'IPI', 'PIS', 'COFINS', 'FCP', 'BC_']): worksheet_conciliacao.set_column(i, i, 18, currency_format)
            elif col_name == 'CHV_NFE': worksheet_conciliacao.set_column(i, i, 48)
            elif col_name == 'CEST_XML': worksheet_conciliacao.set_column(i, i, 25)
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            elif col_name == 'TIPO_NOTA': worksheet_conciliacao.set_column(i, i, 22)
            # --- FIM DA MODIFICAÇÃO ---
            else: 
                try: max_len = max(len(str(col_name)), df_recon_relatorio[col_name].astype(str).map(len).max(), 8) + 2
                except: max_len = len(str(col_name)) + 5 
                worksheet_conciliacao.set_column(i, i, min(max_len, 60))
                
        worksheet_conciliacao.freeze_panes(1, 0); worksheet_conciliacao.autofilter(0, 0, len(df_recon_relatorio), len(df_recon_relatorio.columns)-1)


        # --- GERAÇÃO DA ABA 'Itens_XML' ---
        if not df_itens_final.empty:
            logging.info("Gerando aba 'Itens_XML' com detalhes da conciliação...")
            
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            colunas_itens_xml = [
                'STATUS_GERAL', 
                'SITUACAO_NOTA',
                'TIPO_NOTA', # <-- ADICIONADO
                'CHV_NFE', 'NUM_NF', 'CNPJ_EMITENTE', 'ACUMULADOR', 'N_ITEM', 
                'COD_PROD', 'DESC_PROD', 'NCM', 
                'CEST', 
                'STATUS_CFOP_ITEM', 'CFOP', 'CFOP_SPED_ITEM',
                'STATUS_VALOR',
                'VL_DOC_XML',
                'VL_DOC_SPED',
                'DIF_VALOR_TOTAL',
                'cBenef', 
                'QTD', 'UNID', 'VLR_UNIT', 
                'VLR_PROD',
                'DESPESA_XML', 
                'VLR_ICMS_TOTAL_ITEM', 'VLR_BC_ICMS_XML', 'pICMS_XML', 
                'VLR_IPI', 
                'VLR_ICMS_MONO',
                'BC_PIS_COFINS_CALC',
                'STATUS_ICMS', 
                'ICMS_SPED',
                'STATUS_ICMS_ST', 'ICMS_ST_XML', 'ICMS_ST_SPED', 
                'STATUS_FCP_ST', 'FCP_ST_XML', 'FCP_ST_SPED', 
                
                'STATUS_IPI', 
                'VLR_IPI_SPED_ITEM', # <-- Correção IPI C170
                
                'STATUS_PIS', 'PIS_CALC', 'PIS_SPED', 
                'STATUS_COFINS', 'COFINS_CALC', 'COFINS_SPED',
                'PRODUTO', 'ST', 'REGIME_PIS_COFINS', 'MVA ORIGINAL'
                
                # Colunas REMOVIDAS (conforme Pedido 5):
                # 'VLR_ICMS',
                # 'VLR_ICMS_ST', 'VLR_FCP_ST', 
                # 'VLR_PIS', 'VLR_COFINS',
                # 'ICMS_TOTAL_XML',
                # 'IPI_TOTAL_XML',
                # 'STATUS_ICMS_MONO', 'ICMS_MONO_XML', 'ICMS_MONO_SPED',
            ]
            # --- FIM DA MODIFICAÇÃO ---
            
            colunas_itens_existentes = [col for col in colunas_itens_xml if col in df_itens_final.columns]
            df_itens_aba = df_itens_final[colunas_itens_existentes].copy()

            df_itens_aba.rename(columns={'VLR_IPI_SPED_ITEM': 'IPI_SPED'}, inplace=True)

            df_itens_aba.to_excel(writer, sheet_name='Itens_XML', index=False, startrow=1, header=False)
            worksheet_itens = writer.sheets['Itens_XML']
            for col_num, value in enumerate(df_itens_aba.columns.values):
                worksheet_itens.write(0, col_num, value, header_format)
            
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            status_cols_itens = [col for col in df_itens_aba.columns if col.startswith('STATUS_')] + ['SITUACAO_NOTA', 'TIPO_NOTA']
            # --- FIM DA MODIFICAÇÃO ---
            
            for col_name in status_cols_itens:
                 try:
                      col_idx = df_itens_aba.columns.get_loc(col_name)
                      worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"OK"', 'format': ok_format})
                      worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': 'containing', 'value': 'REVISAR', 'format': revisar_format})
                      worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"DIVERGENTE"', 'format': divergent_format_red})
                      worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"FALTA XML"', 'format': divergent_format_red})
                      worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"FALTA NO SPED"', 'format': divergent_format_red})
                      worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"SEM CNPJ NO XML"', 'format': revisar_format})
                      worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"N/A"', 'format': na_format})
                      
                      # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
                      if col_name == 'TIPO_NOTA':
                          worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"Complementar"', 'format': revisar_format})
                          worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"Ajuste"', 'format': revisar_format})
                          worksheet_itens.conditional_format(1, col_idx, len(df_itens_aba), col_idx, {'type': 'cell', 'criteria': '==', 'value': '"Devolução"', 'format': divergent_format_red})
                      # --- FIM DA MODIFICAÇÃO ---
                 except KeyError: pass 

            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            # Largura das colunas de status volta para 18
            for i, col_name in enumerate(df_itens_aba.columns):
                if any(substring in col_name for substring in ['VL_', '_SPED', '_CALC', '_XML', 'VLR_', 'DIF_']) and col_name not in ['CFOP_XML', 'CFOP_SPED', 'CFOP_SPED_ITEM', 'CST_ICMS_XML', 'VLR_UNIT']:
                     worksheet_itens.set_column(i, i, 16, currency_format)
                elif col_name == 'pICMS_XML': worksheet_itens.set_column(i, i, 10, percent_format)
                elif col_name == 'MVA ORIGINAL': worksheet_itens.set_column(i, i, 12, mva_format)
                elif col_name == 'QTD': worksheet_itens.set_column(i, i, 14, number_format)
                elif col_name == 'VLR_UNIT': worksheet_itens.set_column(i, i, 14, number_format)
                elif col_name == 'CHV_NFE': worksheet_itens.set_column(i, i, 48)
                elif col_name == 'CEST': worksheet_itens.set_column(i, i, 25)
                
                # Largura original (18)
                elif col_name.startswith('STATUS_') or col_name == 'SITUACAO_NOTA': worksheet_itens.set_column(i, i, 18) 
                # Largura para TIPO_NOTA
                elif col_name == 'TIPO_NOTA': worksheet_itens.set_column(i, i, 22) # <-- ADICIONADO
                
                else:
                    try: max_len = max(len(str(col_name)), df_itens_aba[col_name].astype(str).map(len).max(), 8) + 2 
                    except: max_len = len(str(col_name)) + 5
                    width = min(max_len, 40) 
                    worksheet_itens.set_column(i, i, width)
            # --- FIM DA MODIFICAÇÃO ---

            worksheet_itens.freeze_panes(1, 0)
            worksheet_itens.autofilter(0, 0, len(df_itens_aba), len(df_itens_aba.columns)-1)
        else:
             logging.warning("DataFrame de itens vazio. Aba 'Itens_XML' não será gerada.")

        # --- GERAÇÃO DA ABA 'Aliquota_XML' ---
        if not df_itens_final.empty and caminho_regras_detalhadas: 
            logging.info("Gerando aba 'Aliquota_XML'...")
            
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            colunas_aliquota_xml = [
                'NUM_NF',
                'TIPO_NOTA',
                'COD_PROD', 'DESC_PROD', 'NCM',
                'CEST', 
                'cBenef',
                'CFOP', 'CFOP_SPED_ITEM', 
                'VLR_TOTAL_NF', 'VLR_PROD',
                'CST_ICMS_XML', 'VLR_BC_ICMS_XML', 
                'VLR_ICMS',
                'VLR_ICMS_ST',
                'pICMS_XML'
            ]
            # --- FIM DA MODIFICAÇÃO ---

            regras_ncm_cols = ['PRODUTO', 'ST', 'REGIME_PIS_COFINS', 'MVA ORIGINAL']
            for col in regras_ncm_cols:
                if col in df_itens_final.columns:
                    colunas_aliquota_xml.append(col)
            
            colunas_aliq_existentes = [col for col in colunas_aliquota_xml if col in df_itens_final.columns]
            df_aliquota_aba = df_itens_final[colunas_aliq_existentes].copy() 
            
            rename_map = { 
                'VLR_ICMS_TOTAL_ITEM': 'VLR_ICMS_SOMA_SN', 
                'VLR_ICMS': 'VLR_ICMS', 
                'pICMS_XML': 'Aliquota ICMS (XML)', 
                'PRODUTO': 'Produto (Regra)', 
                'REGIME_PIS_COFINS': 'Regime PIS/COFINS (Regra)', 
                'MVA ORIGINAL': 'MVA Original (Regra)' 
            }
            actual_rename_map = {k: v for k, v in rename_map.items() if k in df_aliquota_aba.columns}
            df_aliquota_aba.rename(columns=actual_rename_map, inplace=True)
            df_aliquota_aba.drop_duplicates(inplace=True)
            
            df_aliquota_aba.to_excel(writer, sheet_name='Aliquota_XML', index=False, startrow=1, header=False)
            worksheet_aliquota = writer.sheets['Aliquota_XML']
            
            for col_num, value in enumerate(df_aliquota_aba.columns.values): worksheet_aliquota.write(0, col_num, value, header_format)
            
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            for i, col_name in enumerate(df_aliquota_aba.columns):
                if col_name == 'Aliquota ICMS (XML)': worksheet_aliquota.set_column(i, i, 18, percent_format)
                elif col_name == 'MVA Original (Regra)': worksheet_aliquota.set_column(i, i, 15, mva_format)
                elif col_name in ['VLR_BC_ICMS_XML', 'VLR_ICMS', 'VLR_ICMS_ST', 'VLR_PROD', 'VLR_TOTAL_NF']: 
                       worksheet_aliquota.set_column(i, i, 18, currency_format)
                elif col_name == 'CEST': worksheet_aliquota.set_column(i, i, 25)
                elif col_name == 'TIPO_NOTA': worksheet_aliquota.set_column(i, i, 22) # <-- ADICIONADO
                else:
                    try: max_len = max(len(str(col_name)), df_aliquota_aba[col_name].astype(str).map(len).max(), 8) + 2 
                    except: max_len = len(str(col_name)) + 5
                    worksheet_aliquota.set_column(i, i, min(max_len, 40))
            # --- FIM DA MODIFICAÇÃO ---
            
            worksheet_aliquota.freeze_panes(1, 0); worksheet_aliquota.autofilter(0, 0, len(df_aliquota_aba), len(df_aliquota_aba.columns)-1)
        elif not df_itens_final.empty:
             logging.info("Arquivo de regras detalhadas não fornecido. Aba 'Aliquota_XML' não será gerada.")

        # --- GERAÇÃO DA ABA 'Resumo_Status' ---
        if not df_recon.empty:
            logging.info("Gerando aba 'Resumo_Status'...")
            resumo_status = {}
            
            # --- INÍCIO DA MODIFICAÇÃO (TIPO DE NOTA) ---
            colunas_status_resumo = [col for col in df_recon.columns if col.startswith('STATUS_')] + ['SITUACAO_NOTA', 'TIPO_NOTA']
            
            for col in colunas_status_resumo:
                if col in df_recon.columns: resumo_status[col] = df_recon[col].value_counts().to_dict()
            df_resumo = pd.DataFrame.from_dict(resumo_status, orient='index').fillna(0).astype(int)
            df_resumo.index.name = "Verificação"
            
            status_cols_order = ['OK', 'DIVERGENTE', 'REVISAR', 'OK (Múltiplos)', 'REVISAR (Múltiplos)', 'N/A', 'FALTA XML', 'FALTA NO SPED', 'SEM CNPJ NO XML', 'Normal', 'Complementar', 'Ajuste', 'Devolução', 'Desconhecido']
            # --- FIM DA MODIFICAÇÃO ---

            cols_to_show = [col for col in status_cols_order if col in df_resumo.columns]
            df_resumo = df_resumo.reindex(columns=cols_to_show, fill_value=0)
            df_resumo.to_excel(writer, sheet_name='Resumo_Status', header=True)
            worksheet_resumo = writer.sheets['Resumo_Status']
            
            for col_num, value in enumerate(df_resumo.reset_index().columns.values): 
                worksheet_resumo.write(0, col_num, value, header_format)
            
            worksheet_resumo.set_column('A:A', 25)
            
            worksheet_resumo.set_column(1, len(cols_to_show), 15) 
            # --- FIM DA MODIFICAÇÃO ---
            worksheet_resumo.freeze_panes(1, 0)

        total_problemas = 0
        if 'STATUS_GERAL' in df_recon.columns:
            total_problemas = df_recon['STATUS_GERAL'].apply(lambda x: isinstance(x, str) and x != 'OK' and x != 'N/A').sum()

        writer.close() 
        logging.info("Relatório Excel gerado com sucesso.")
        window.write_event_value('-THREAD_DONE-', (caminho_saida, total_problemas))

    except Exception as e:
        logging.exception("Ocorreu uma falha crítica na análise.")
        try:
            if 'writer' in locals() and writer is not None and hasattr(writer, 'close') and not writer.closed:
                writer.close()
        except Exception as close_e:
            logging.error(f"Erro ao tentar fechar o ExcelWriter após falha: {close_e}")
        window.write_event_value('-THREAD_ERROR-', f"{type(e).__name__}: {e}")

 