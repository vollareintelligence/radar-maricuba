from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
import re
import datetime
import requests
from bs4 import BeautifulSoup

HEADERS = {'User-Agent': 'RadarMaricuba/0.1 (coleta de dados publicos; contato: theobarros.com.br)'}
DATA_CONSULTA = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

os.makedirs('dados/cache/prefeitura', exist_ok=True)
os.makedirs('dados/brutos/prefeitura', exist_ok=True)

s = requests.Session()
s.headers.update(HEADERS)

# === 1. Fiscais de Contratos ===
print("--- Coletando Fiscais de Contratos ---")
url_fiscais = 'https://transparencia.marica.rj.gov.br/e-cidade/contratos/fiscais-de-contratos/padrao'
r = s.get(url_fiscais, timeout=30)
soup = BeautifulSoup(r.text, 'html.parser')
token = soup.find('input', {'name': '_token'})['value']

fiscais_records = []
for ano in ANOS:
    cache_html = f"dados/cache/prefeitura/fiscais_contratos_{ano}.html"
    post_url = 'https://transparencia.marica.rj.gov.br/e-cidade/contratos/fiscais-de-contratos/padrao/pesquisar'
    print(f"Posting fiscais {ano}...")
    r_post = s.post(post_url, data={'_token': token, 'group': '', 'year': ano, 'contract_number': '', 'contractor': '', 'fiscal': ''}, timeout=60)
    with open(cache_html, "w", encoding="utf-8") as f:
        f.write(r_post.text)
    
    soup_res = BeautifulSoup(r_post.text, 'html.parser')
    table = soup_res.find('table')
    if table:
        rows = table.find_all('tr')[1:]
        print(f"Found {len(rows)} fiscais records in {ano}")
        for tr in rows:
            tds = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
            # Format: ['Ocupante', 'Cargo', 'Tipo do Ato', 'Nr [Nr Processo]', 'Início Fiscal', 'Fim Fiscal', 'Fim Vigência', 'Situação']
            if len(tds) >= 8:
                ocupante = tds[0]
                cargo = tds[1]
                tipo_ato = tds[2]
                nr_proc = tds[3] # Ex: "66 [806/2022]"
                num_contrato = ""
                num_proc = ""
                if '[' in nr_proc and ']' in nr_proc:
                    parts = nr_proc.split('[')
                    num_contrato = parts[0].strip()
                    num_proc = parts[1].replace(']', '').strip()
                else:
                    num_contrato = nr_proc
                ini_fiscal = tds[4]
                fim_fiscal = tds[5]
                fim_vig = tds[6]
                sit = tds[7]
                
                fiscais_records.append([
                    ocupante,
                    cargo,
                    tipo_ato,
                    num_contrato,
                    num_proc,
                    ini_fiscal,
                    fim_fiscal,
                    fim_vig,
                    sit,
                    ano,
                    url_fiscais,
                    DATA_CONSULTA
                ])

headers_fiscais = [
    "ocupante", "cargo", "tipo_do_ato", "numero_contrato", "numero_processo",
    "inicio_fiscal", "fim_fiscal", "fim_vigencia", "situacao", "ano_exercicio",
    "url_fonte", "data_consulta"
]

with open('dados/brutos/prefeitura/fiscais_contratos.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers_fiscais)
    writer.writerows(fiscais_records)

print(f"Generated dados/brutos/prefeitura/fiscais_contratos.csv ({len(fiscais_records)} records).")

# === 2. Contratos ===
print("--- Coletando e Consolidando Contratos ---")
# Campos: numero, ano, contratante, contratado, cpf_cnpj_como_exibido, objeto, vigencia_inicio, vigencia_fim, valor_inicial, valor_atualizado, aditivos, processo_licitatorio, url_fonte, data_consulta
headers_contratos = [
    "numero", "ano", "contratante", "contratado", "cpf_cnpj_como_exibido", "objeto",
    "vigencia_inicio", "vigencia_fim", "valor_inicial", "valor_atualizado",
    "aditivos", "processo_licitatorio", "url_fonte", "data_consulta"
]

contratos_records = []
cache_cont_da = f'dados/cache/prefeitura/contratos_dados_abertos_{ANO_ATUAL}.csv'
if os.path.exists(cache_cont_da):
    with open(cache_cont_da, 'r', encoding='utf-8-sig', errors='ignore') as f:
        reader = csv.reader(f)
        header = next(reader, None)
        # Header: Número, "Número Processo", "Data Assinatura", "Período de Vigência", CPF/CNPJ, "Nome do Beneficiário", Grupo, "Situação do Processo", "Valor do Contrato", Objeto
        for r in reader:
            if len(r) >= 10:
                num = r[0].strip()
                proc = r[1].strip()
                dt_ass = r[2].strip()
                vig = r[3].strip()
                vig_ini, vig_fim = "", ""
                if 'a' in vig:
                    parts = vig.split('a')
                    vig_ini = parts[0].strip()
                    vig_fim = parts[1].strip()
                else:
                    vig_ini = vig
                doc = r[4].strip()
                beneficiario = r[5].strip()
                grupo = r[6].strip()
                sit = r[7].strip()
                val = r[8].replace('R$', '').strip()
                obj = r[9].strip()
                ano_match = re.search(r'/(\d{4})', dt_ass) or re.search(r'/(\d{4})', vig_ini)
                ano_cont = ano_match.group(1) if ano_match else str(ANO_ATUAL)
                
                contratos_records.append([
                    num,
                    ano_cont,
                    "Prefeitura Municipal de Maricá", # contratante
                    beneficiario,
                    doc,
                    obj,
                    vig_ini,
                    vig_fim,
                    val,
                    val,
                    "", # aditivos
                    proc,
                    "https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1782828768-contratos-2026-padrao-1699e17a5c5f5637.csv",
                    DATA_CONSULTA
                ])

# Also check contracts downloaded from fiscais export (if available)
fisc_csv_path = 'dados/cache/prefeitura/contratos_ecidade_download.csv'
if not os.path.exists(fisc_csv_path):
    # Download the 6,650 lines CSV from fiscais download endpoint
    try:
        r_down = s.get('https://transparencia.marica.rj.gov.br/e-cidade/contratos/fiscais-de-contratos/padrao/download?download=csv', timeout=120)
        # só guarda resposta válida: CSV de verdade e com mais que o cabeçalho (senão o cache repete o vazio)
        if r_down.status_code == 200 and 'csv' in r_down.headers.get('content-type', '').lower() and r_down.content.count(b'\n') > 1:
            with open(fisc_csv_path, 'wb') as f:
                f.write(r_down.content)
        else:
            print(f'Download de contratos do e-Cidade inválido (status {r_down.status_code}, {len(r_down.content)} bytes): não gravado.')
    except Exception as e:
        print("Error downloading fiscais CSV:", e)

if os.path.exists(fisc_csv_path):
    with open(fisc_csv_path, 'r', encoding='utf-8-sig', errors='ignore') as f:
        reader = csv.reader(f)
        header = next(reader, None)
        seen_nums = set(r[0] for r in contratos_records)
        added_from_ecidade = 0
        for r in reader:
            if len(r) >= 10:
                num = r[0].strip()
                proc = r[1].strip()
                dt_ass = r[2].strip()
                vig = r[3].strip()
                vig_ini, vig_fim = "", ""
                if 'a' in vig:
                    parts = vig.split('a')
                    vig_ini = parts[0].strip()
                    vig_fim = parts[1].strip()
                else:
                    vig_ini = vig
                doc = r[4].strip()
                beneficiario = r[5].strip()
                val = r[8].replace('R$', '').strip()
                obj = r[9].strip()
                ano_match = re.search(r'/(\d{4})', dt_ass) or re.search(r'/(\d{4})', vig_ini)
                ano_cont = ano_match.group(1) if ano_match else ""
                
                # Filter to 2025 and 2026
                if ano_cont in ['2025', '2026'] and num not in seen_nums:
                    contratos_records.append([
                        num,
                        ano_cont,
                        "Prefeitura Municipal de Maricá",
                        beneficiario,
                        doc,
                        obj,
                        vig_ini,
                        vig_fim,
                        val,
                        val,
                        "",
                        proc,
                        "https://transparencia.marica.rj.gov.br/e-cidade/contratos/fiscais-de-contratos/padrao",
                        DATA_CONSULTA
                    ])
                    seen_nums.add(num)
                    added_from_ecidade += 1
        print(f"Added {added_from_ecidade} contracts from e-cidade for 2025/2026.")

with open('dados/brutos/prefeitura/contratos.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers_contratos)
    writer.writerows(contratos_records)

print(f"Generated dados/brutos/prefeitura/contratos.csv ({len(contratos_records)} contracts).")
