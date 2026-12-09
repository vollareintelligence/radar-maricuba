from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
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

# === 1. Licitações ===
licitacoes_records = []

for ano in ANOS:
    print(f"--- Coletando Licitações de {ano} ---")
    page = 1
    while True:
        url = f"https://transparencia.marica.rj.gov.br/licitacoes/licitacoes?exercise={ano}&page={page}"
        cache_path = f"dados/cache/prefeitura/licitacoes_{ano}_page_{page}.html"
        print(f"Fetching {url}...")
        r = s.get(url, timeout=30)
        with open(cache_path, "w", encoding="utf-8") as f:
            f.write(r.text)
        
        soup = BeautifulSoup(r.text, 'html.parser')
        table = soup.find('table')
        if not table:
            break
        
        rows = table.find_all('tr')[1:]
        if not rows:
            break
        
        for tr in rows:
            tds = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
            # Format: ['Modalidade', 'Número do procedimento', 'Objeto', 'Processo', 'Abertura', 'Situação', 'Valor estimado', 'Tipo', 'Detalhar']
            if len(tds) >= 8:
                modalidade = tds[0]
                num_proc = tds[1]
                objeto = tds[2]
                if objeto.startswith('Ver Objeto'):
                    objeto = objeto[len('Ver Objeto'):].strip()
                processo = tds[3]
                dt_abertura = tds[4]
                situacao = tds[5]
                valor_est = tds[6]
                tipo = tds[7]
                
                # Check detail link
                a_det = tr.find('a', href=True)
                url_det = a_det['href'] if a_det else url
                
                licitacoes_records.append([
                    modalidade,
                    num_proc,
                    ano,
                    processo,
                    "Prefeitura Municipal de Maricá", # orgao
                    objeto,
                    situacao,
                    dt_abertura,
                    "", # data_homologacao
                    valor_est,
                    "", # valor_homologado
                    "", # vencedor
                    "", # cpf_cnpj_como_exibido
                    url_det, # url_edital / detalhe
                    url,
                    "" # id_pncp
                ])
        
        # Check next page
        next_page = soup.find('a', {'rel': 'next'})
        if not next_page:
            # Check pagination links
            page_links = [a.get_text(strip=True) for a in soup.find_all('a', href=True) if f'exercise={ano}' in a['href'] and a.get_text(strip=True).isdigit()]
            max_p = max([int(p) for p in page_links]) if page_links else page
            if page >= max_p:
                break
        page += 1
        time.sleep(2.6)

headers_lic = [
    "modalidade", "numero", "ano", "processo", "orgao", "objeto", "situacao",
    "data_abertura", "data_homologacao", "valor_estimado", "valor_homologado",
    "vencedor", "cpf_cnpj_como_exibido", "url_edital", "url_fonte", "id_pncp"
]

with open('dados/brutos/prefeitura/licitacoes.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers_lic)
    writer.writerows(licitacoes_records)

print(f"Generated dados/brutos/prefeitura/licitacoes.csv ({len(licitacoes_records)} licitações).")

# Contagem por modalidade e por ano para conferência
counts = {}
for r in licitacoes_records:
    key = (r[2], r[0]) # (ano, modalidade)
    counts[key] = counts.get(key, 0) + 1

print("=== Conferência Licitações por Ano e Modalidade ===")
for (ano, mod), cnt in sorted(counts.items()):
    print(f"  - {ano} | {mod}: {cnt}")

# === 2. Sanções Administrativas ===
print("--- Coletando Sanções Administrativas ---")
url_sanc = 'https://transparencia.marica.rj.gov.br/sancoes-administrativas-aplicadas-pela-prefeitura-de-marica/sancoes-administrativas-aplicadas-pela-prefeitura-de-marica/links-e-arquivos'
r_sanc = s.get(url_sanc)
with open('dados/cache/prefeitura/sancoes_page.html', 'w', encoding='utf-8') as f:
    f.write(r_sanc.text)

soup_sanc = BeautifulSoup(r_sanc.text, 'html.parser')
table_sanc = soup_sanc.find('table')
sancoes_records = []
if table_sanc:
    rows = table_sanc.find_all('tr')[1:]
    for tr in rows:
        tds = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
        # ['Nome', 'CPF/CNPJ', 'Secretaria/Entidade', 'Objeto', 'Status', 'Processo', 'Contrato', 'Tipo de Sanção', 'Período de Sanção', 'Fundamento Legal', 'Data Publicação JOM', 'Início Sanção', 'Fim Sanção', 'Registro CEIS/CNEP']
        if len(tds) >= 14:
            sancoes_records.append([
                tds[0], # nome
                tds[1], # cpf_cnpj
                tds[2], # orgao_secretaria
                tds[3], # objeto
                tds[4], # status
                tds[5], # processo
                tds[6], # contrato
                tds[7], # tipo_sancao
                tds[8], # periodo_sancao
                tds[9], # fundamento_legal
                tds[10], # publicacao_jom
                tds[11], # inicio_sancao
                tds[12], # fim_sancao
                tds[13], # registro_ceis_cnep
                url_sanc,
                DATA_CONSULTA
            ])

headers_sanc = [
    "nome", "cpf_cnpj_como_exibido", "secretaria_ou_entidade", "objeto", "status",
    "processo", "contrato", "tipo_de_sancao", "periodo_de_sancao", "fundamento_legal",
    "data_publicacao_jom", "inicio_sancao", "fim_sancao", "registro_ceis_cnep",
    "url_fonte", "data_consulta"
]

with open('dados/brutos/prefeitura/sancoes.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers_sanc)
    writer.writerows(sancoes_records)

print(f"Generated dados/brutos/prefeitura/sancoes.csv ({len(sancoes_records)} sanções).")
