from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
import re
import time
import datetime
import requests
from bs4 import BeautifulSoup

HEADERS = {'User-Agent': 'RadarMaricuba/0.1 (coleta de dados publicos; contato: theobarros.com.br)'}
DATA_CONSULTA = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

os.makedirs('dados/cache/prefeitura', exist_ok=True)
os.makedirs('dados/brutos/prefeitura', exist_ok=True)

s = requests.Session()
s.headers.update(HEADERS)

# Obter CSRF token
r_init = s.get('https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos', timeout=30)
token = BeautifulSoup(r_init.text, 'html.parser').find('input', {'name': '_token'})['value']

def get_top_credores(filepath, top_n=30):
    credores = []
    with open(filepath, 'r', encoding='utf-8-sig', errors='ignore') as f:
        reader = csv.reader(f)
        next(reader)
        for r in reader:
            if len(r) >= 5:
                nome_full = r[0].strip()
                try:
                    pago = float(r[4])
                    emp = float(r[1])
                    liq = float(r[3])
                except:
                    continue
                nome_upper = nome_full.upper()
                # Excluir a própria Prefeitura, fundos, estatais, ISSM, INSS e PIS/PASEP
                excludes = [
                    'PREFEITURA', 'CAMARA', 'CODEMAR', 'SANEMAR', 'SOMAR', 'ICTIM',
                    'ISSM', 'INSS', 'PASEP', 'RECEITA FEDERAL', 'FUNDO MUNICIPAL',
                    'SECRETARIA', 'MINISTERIO', 'ESTADO DO RIO', 'TRIBUNAL', 'BANCO DO BRASIL',
                    'CAIXA ECONOMICA', 'FOLHA DE PAGAMENTO', 'MUNICIPIO DE MARICA'
                ]
                if any(ex in nome_upper for ex in excludes):
                    continue
                
                doc_match = re.search(r'(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})|(\d{3}\.\d{3}\.\d{3}-\d{2})', nome_full)
                doc = doc_match.group(0) if doc_match else ''
                clean_name = nome_full.split('<BR>')[0].split('<br>')[0].strip('\"\' ')
                credores.append({
                    'nome_completo': clean_name,
                    'documento': doc,
                    'valor_pago_agregado': pago,
                    'valor_empenhado_agregado': emp,
                    'valor_liquidado_agregado': liq
                })
    credores.sort(key=lambda x: x['valor_pago_agregado'], reverse=True)
    return credores[:top_n]

top_2026 = get_top_credores(f'dados/cache/prefeitura/despesas_credores_{ANO_ATUAL}.csv', 30)
top_2025 = get_top_credores(f'dados/cache/prefeitura/despesas_credores_{ANO_ATUAL - 1}.csv', 30)

headers_out = [
    "ano", "credor", "cpf_cnpj_como_exibido", "instituicao", "numero_empenho",
    "data_empenho", "historico_ou_objeto", "funcao", "subfuncao", "programa",
    "projeto_atividade", "elemento_despesa", "fonte_recurso", "processo_licitatorio",
    "modalidade", "valor_empenhado", "valor_anulado", "valor_liquidado",
    "valor_pago", "url_fonte", "data_consulta"
]

all_empenhos = []
conferencia_report = []

for ano, top_list in [(str(ANO_ATUAL), top_2026), (str(ANO_ATUAL - 1), top_2025)]:
    print(f"\n==========================================")
    print(f"   PESQUISANDO TOP 30 CREDORES DE {ano}")
    print(f"==========================================")
    
    for idx, c in enumerate(top_list, 1):
        nome = c['nome_completo']
        doc = c['documento']
        pago_agregado = c['valor_pago_agregado']
        
        print(f"[{idx:02d}/30] {nome[:38]:38s} | Doc: {doc:18s} | Agregado: R$ {pago_agregado:>13,.2f}")
        
        # Pesquisar primeiro pelo documento se existir, senão pelo nome
        q_doc = doc
        q_ben = nome[:25] if not doc else ''
        
        post_url = 'https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos/pesquisar'
        payload = {
            '_token': token,
            'year': ano,
            'month': '',
            'unit': '',
            'beneficiary': q_ben,
            'document': q_doc,
            'encumbrance_number': ''
        }
        
        empenhos_do_credor = []
        try:
            r_post = s.post(post_url, data=payload, timeout=30)
            # Tentar baixar CSV da consulta
            time.sleep(1.0)
            down_url = 'https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos/exportar?download=csv'
            r_down = s.get(down_url, timeout=30)
            lines = r_down.text.splitlines()
            if len(lines) > 1:
                reader = csv.reader(lines)
                h_csv = next(reader)
                # Header: Empenho, Data de Emissão, Beneficiário, CPF/CNPJ, Unidade Orçamentária, Procedimento, Nº do Procedimento, Objeto, Empenhado, Liquidado, Pago
                for row in reader:
                    if len(row) >= 11:
                        num_emp = row[0].strip()
                        dt_emp = row[1].strip()
                        benef = row[2].strip()
                        cnpj_cpf = row[3].strip()
                        unidade = row[4].strip()
                        modalidade = row[5].strip()
                        proc_lic = row[6].strip()
                        objeto = row[7].strip()
                        v_emp = row[8].replace('R$', '').replace(' ', '').strip()
                        v_liq = row[9].replace('R$', '').replace(' ', '').strip()
                        v_pago = row[10].replace('R$', '').replace(' ', '').strip()
                        
                        empenhos_do_credor.append({
                            'ano': ano,
                            'credor': benef or nome,
                            'cpf_cnpj': cnpj_cpf or doc,
                            'instituicao': unidade,
                            'numero_empenho': num_emp,
                            'data_empenho': dt_emp,
                            'objeto': objeto,
                            'processo_lic': proc_lic,
                            'modalidade': modalidade,
                            'valor_empenhado': v_emp,
                            'valor_liquidado': v_liq,
                            'valor_pago': v_pago,
                            'url_fonte': 'https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos',
                        })
        except Exception as e:
            print(f"    Erro ao consultar: {e}")
        
        # Calcular soma de valor_pago dos empenhos retornados
        soma_pago = 0.0
        for e in empenhos_do_credor:
            try:
                soma_pago += float(e['valor_pago'])
            except:
                pass
            all_empenhos.append([
                e['ano'],
                e['credor'],
                e['cpf_cnpj'],
                e['instituicao'],
                e['numero_empenho'],
                e['data_empenho'],
                e['objeto'],
                "", # funcao
                "", # subfuncao
                "", # programa
                "", # projeto_atividade
                "", # elemento_despesa
                "", # fonte_recurso
                e['processo_lic'],
                e['modalidade'],
                e['valor_empenhado'],
                "", # valor_anulado
                e['valor_liquidado'],
                e['valor_pago'],
                e['url_fonte'],
                DATA_CONSULTA
            ])
        
        dif = pago_agregado - soma_pago
        print(f"    -> Retornou {len(empenhos_do_credor)} empenhos. Soma Pago: R$ {soma_pago:>13,.2f} | Dif: R$ {dif:>13,.2f}")
        
        conferencia_report.append({
            'ano': ano,
            'posicao': idx,
            'credor': nome,
            'documento': doc,
            'valor_agregado': pago_agregado,
            'soma_empenhos': soma_pago,
            'diferenca': dif,
            'qtd_empenhos': len(empenhos_do_credor)
        })
        
        time.sleep(2.6)

# Salvar empenhos_maiores_credores.csv
out_csv = 'dados/brutos/prefeitura/empenhos_maiores_credores.csv'
with open(out_csv, 'w', encoding='utf-8', newline='') as fp:
    writer = csv.writer(fp)
    writer.writerow(headers_out)
    writer.writerows(all_empenhos)

print(f"\nSalvo {out_csv} com {len(all_empenhos)} empenhos detalhados.")

# Salvar tabela de conferência em cache/conferencia_b1.csv para alimentar o relatório
with open('dados/cache/prefeitura/conferencia_b1.csv', 'w', encoding='utf-8', newline='') as fp:
    writer = csv.DictWriter(fp, fieldnames=['ano', 'posicao', 'credor', 'documento', 'valor_agregado', 'soma_empenhos', 'diferenca', 'qtd_empenhos'])
    writer.writeheader()
    writer.writerows(conferencia_report)

print("Tabela de conferência B1 salva em dados/cache/prefeitura/conferencia_b1.csv.")
