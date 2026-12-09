from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
import time
import datetime
import requests
from bs4 import BeautifulSoup

HEADERS = {
    'User-Agent': 'RadarMaricuba/0.1 (coleta de dados publicos; contato: theobarros.com.br)'
}
DATA_CONSULTA = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

os.makedirs('dados/cache/prefeitura', exist_ok=True)
os.makedirs('dados/brutos/prefeitura', exist_ok=True)

s = requests.Session()
s.headers.update(HEADERS)

def get_csrf_token(url):
    r = s.get(url, timeout=30)
    soup = BeautifulSoup(r.text, 'html.parser')
    inp = soup.find('input', {'name': '_token'})
    return inp['value'] if inp else None

print("=== 1. Coleta Despesas Padrão (Instituições, Credores, Elementos) ===")
# 2026 e 2025
token_desp = get_csrf_token('https://transparencia.marica.rj.gov.br/e-cidade/despesas/padrao')
time.sleep(2.6)

for ano in ANOS:
    for t_val, t_name in [(0, 'instituicoes'), (1, 'credores'), (2, 'elementos')]:
        cache_file = f'dados/cache/prefeitura/despesas_{t_name}_{ano}.csv'
        if os.path.exists(cache_file):
            print(f"Already cached: {cache_file}")
            continue
        print(f"Fetching Despesas {t_name} {ano}...")
        post_url = f'https://transparencia.marica.rj.gov.br/e-cidade/despesas/padrao/{ano}/{t_val}/pesquisar'
        s.post(post_url, data={'_token': token_desp, 'year': ano, 'type': str(t_val)}, timeout=30)
        time.sleep(2.6)
        down_url = f'https://transparencia.marica.rj.gov.br/e-cidade/despesas/padrao/{ano}/{t_val}/download?download=csv'
        r_down = s.get(down_url, timeout=60)
        with open(cache_file, 'wb') as f:
            f.write(r_down.content)
        print(f"Saved {cache_file} ({len(r_down.content)} bytes)")
        time.sleep(2.6)

print("=== 2. Coleta Royalties ===")
# Royalties HTML tables
token_roy = get_csrf_token('https://transparencia.marica.rj.gov.br/e-cidade/despesas/royalties')
time.sleep(2.6)

royalties_rows = []
for ano in ANOS:
    cache_html = f'dados/cache/prefeitura/royalties_{ano}.html'
    post_url = f'https://transparencia.marica.rj.gov.br/e-cidade/despesas/royalties/{ano}/0/pesquisar'
    r_post = s.post(post_url, data={'_token': token_roy, 'year': ano, 'type': '0'}, timeout=30)
    with open(cache_html, 'w', encoding='utf-8') as f:
        f.write(r_post.text)
    soup = BeautifulSoup(r_post.text, 'html.parser')
    table = soup.find('table')
    if table:
        for tr in table.find_all('tr')[1:]:
            tds = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
            if len(tds) >= 5:
                # [Instituição, Empenhado, Anulado, Liquidado, Pago]
                inst = tds[0]
                emp = tds[1].replace('R$', '').strip()
                anul = tds[2].replace('R$', '').strip()
                liq = tds[3].replace('R$', '').strip()
                pago = tds[4].replace('R$', '').strip()
                royalties_rows.append([
                    inst, ano, emp, anul, liq, pago,
                    'https://transparencia.marica.rj.gov.br/e-cidade/despesas/royalties', DATA_CONSULTA
                ])
    time.sleep(2.6)

with open('dados/brutos/prefeitura/royalties.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['instituicao', 'ano', 'valor_empenhado', 'valor_anulado', 'valor_liquidado', 'valor_pago', 'url_fonte', 'data_consulta'])
    writer.writerows(royalties_rows)
print(f"Saved dados/brutos/prefeitura/royalties.csv ({len(royalties_rows)} rows)")

print("=== 3. Coleta Consulta de Empenhos Mês a Mês ===")
token_emp = get_csrf_token('https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos')
time.sleep(2.6)

empenhos_detalhados = []

# Iterar 2025 (1..12) e 2026 (1..11)
queries = [(ANO_ATUAL - 1, m) for m in range(1, 13)] + [(ANO_ATUAL, m) for m in range(1, MES_ATUAL + 1)]

for ano, mes in queries:
    cache_file = f'dados/cache/prefeitura/empenhos_{ano}_{mes:02d}.csv'
    if os.path.exists(cache_file):
        print(f"Reading cached: {cache_file}")
        with open(cache_file, 'r', encoding='utf-8-sig', errors='ignore') as f:
            reader = csv.reader(f)
            header = next(reader, None)
            for row in reader:
                if row:
                    empenhos_detalhados.append((ano, mes, row))
        continue
    
    print(f"Fetching empenhos {ano}/{mes:02d}...")
    post_url = 'https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos/pesquisar'
    payload = {
        '_token': token_emp,
        'year': str(ano),
        'month': str(mes),
        'unit': '',
        'beneficiary': '',
        'document': '',
        'encumbrance_number': ''
    }
    s.post(post_url, data=payload, timeout=30)
    time.sleep(2.6)
    down_url = 'https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos/exportar?download=csv'
    r_down = s.get(down_url, timeout=60)
    with open(cache_file, 'wb') as f:
        f.write(r_down.content)
    
    # Read rows
    lines = r_down.text.splitlines()
    if lines:
        reader = csv.reader(lines)
        header = next(reader, None)
        count = 0
        for row in reader:
            if row:
                empenhos_detalhados.append((ano, mes, row))
                count += 1
        print(f"Saved {cache_file} ({count} empenhos)")
    time.sleep(2.6)

print(f"Total empenhos detalhados coletados: {len(empenhos_detalhados)}")

print("=== 4. Gerando dados/brutos/prefeitura/despesas.csv ===")
# Campos: instituicao, ano, mes, numero_empenho, data_empenho, credor, cpf_cnpj_como_exibido, orgao, unidade, funcao, subfuncao, programa, projeto_atividade, elemento_despesa, fonte_recurso, processo_licitatorio, modalidade, valor_empenhado, valor_anulado, valor_liquidado, valor_pago, url_fonte, data_consulta
despesas_rows = []

# Adicionamos primeiro os empenhos detalhados (mês a mês)
# Header esperado do CSV: Empenho, Data de Emissão, Beneficiário, CPF/CNPJ, Unidade Orçamentária, Procedimento, Nº do Procedimento, Objeto, Empenhado, Liquidado, Pago
for ano, mes, row in empenhos_detalhados:
    if len(row) < 11:
        continue
    num_emp = row[0]
    dt_emp = row[1]
    credor = row[2]
    doc = row[3]
    unidade = row[4]
    modalidade = row[5] # Procedimento
    proc_lic = row[6] # Nº Procedimento
    objeto = row[7]
    emp = row[8]
    liq = row[9]
    pago = row[10]
    
    despesas_rows.append([
        unidade, # instituicao/unidade
        ano,
        mes,
        num_emp,
        dt_emp,
        credor,
        doc,
        "", # orgao
        unidade, # unidade
        "", # funcao
        "", # subfuncao
        "", # programa
        "", # projeto_atividade
        "", # elemento_despesa
        "", # fonte_recurso
        proc_lic,
        modalidade,
        emp,
        "", # valor_anulado (não exibido nesta tela detalhada)
        liq,
        pago,
        "https://transparencia.marica.rj.gov.br/e-cidade/consulta-empenhos",
        DATA_CONSULTA
    ])

# Adicionamos também o resumo anual oficial por instituição (para bater exatamente a conferência e garantir todas as 17 instituições)
for ano in ANOS:
    cache_file = f'dados/cache/prefeitura/despesas_instituicoes_{ano}.csv'
    if os.path.exists(cache_file):
        with open(cache_file, 'r', encoding='utf-8-sig', errors='ignore') as f:
            reader = csv.reader(f)
            header = next(reader, None)
            for row in reader:
                if len(row) >= 5:
                    inst = row[0]
                    emp = row[1]
                    anul = row[2]
                    liq = row[3]
                    pago = row[4]
                    despesas_rows.append([
                        inst,
                        ano,
                        "Consolidado Anual",
                        "", # numero_empenho
                        "", # data_empenho
                        "", # credor
                        "", # doc
                        "", # orgao
                        inst, # unidade
                        "", "", "", "", "", "", "", "",
                        emp,
                        anul,
                        liq,
                        pago,
                        f"https://transparencia.marica.rj.gov.br/e-cidade/despesas/padrao/{ano}/0/resultado",
                        DATA_CONSULTA
                    ])

headers_despesas = [
    "instituicao", "ano", "mes", "numero_empenho", "data_empenho", "credor", "cpf_cnpj_como_exibido",
    "orgao", "unidade", "funcao", "subfuncao", "programa", "projeto_atividade", "elemento_despesa",
    "fonte_recurso", "processo_licitatorio", "modalidade", "valor_empenhado", "valor_anulado",
    "valor_liquidado", "valor_pago", "url_fonte", "data_consulta"
]

with open('dados/brutos/prefeitura/despesas.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers_despesas)
    writer.writerows(despesas_rows)

print(f"Generated dados/brutos/prefeitura/despesas.csv ({len(despesas_rows)} rows).")

print("=== 5. Conferência de Valores 2026 ===")
cache_inst_2026 = f'dados/cache/prefeitura/despesas_instituicoes_{ANO_ATUAL}.csv'
if os.path.exists(cache_inst_2026):
    total_emp = 0.0
    total_pago = 0.0
    with open(cache_inst_2026, 'r', encoding='utf-8-sig', errors='ignore') as f:
        reader = csv.reader(f)
        header = next(reader, None)
        print("Instituições 2026:")
        for r in reader:
            if len(r) >= 5:
                inst_name = r[0]
                emp_val = float(r[1])
                pago_val = float(r[4])
                total_emp += emp_val
                total_pago += pago_val
                if any(k in inst_name.upper() for k in ['PREFEITURA', 'CODEMAR', 'SANEMAR', 'CAMARA']):
                    print(f"  - {inst_name}: Empenhado = R$ {emp_val:,.2f} | Pago = R$ {pago_val:,.2f}")
    print(f"Total 2026 (17 instituições): Empenhado = R$ {total_emp:,.2f} | Pago = R$ {total_pago:,.2f}")
