from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
import datetime
import requests
from bs4 import BeautifulSoup
import time

HEADERS = {'User-Agent': 'RadarMaricuba/0.1 (coleta de dados publicos; contato: theobarros.com.br)'}
DATA_CONSULTA = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

os.makedirs('dados/cache/prefeitura', exist_ok=True)
os.makedirs('dados/brutos/prefeitura', exist_ok=True)

s = requests.Session()
s.headers.update(HEADERS)

r = s.get('https://transparencia.marica.rj.gov.br/e-cidade/despesas/diarias', timeout=30)
token = BeautifulSoup(r.text, 'html.parser').find('input', {'name': '_token'})['value']

headers_diarias = [
    "beneficiario", "cargo", "destino", "motivo", "periodo", "inicio_afastamento",
    "fim_afastamento", "numero_diarias", "valor", "instituicao", "empenho", "ano", "url_fonte", "data_consulta"
]

all_diarias = []

for ano in ANOS:
    print(f"Coletando Diárias de {ano}...")
    cache_html = f"dados/cache/prefeitura/diarias_pesquisa_{ano}.html"
    post_url = 'https://transparencia.marica.rj.gov.br/e-cidade/despesas/diarias/pesquisar'
    p = {'_token': token, 'year': ano, 'institution': '', 'month': '', 'beneficiary': ''}
    r_post = s.post(post_url, data=p, timeout=60)
    with open(cache_html, 'w', encoding='utf-8') as f:
        f.write(r_post.text)
    
    soup = BeautifulSoup(r_post.text, 'html.parser')
    table = soup.find('table')
    if table:
        rows = table.find_all('tr')[1:] # skip header
        print(f"Total diárias em {ano}: {len(rows)}")
        for tr in rows:
            tds = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
            # Header: ['Emissão', 'Nome completo', 'Lotação', 'Cargo ou função', 'Número de diárias', 'Valor total recebido', 'Início', 'Fim', 'Motivo do afastamento', 'Local de destino', 'Detalhar']
            if len(tds) >= 10:
                emissao = tds[0]
                nome = tds[1]
                lotacao = tds[2]
                cargo = tds[3]
                num_diarias = tds[4]
                valor = tds[5].replace('R$', '').replace(' ', '').strip()
                ini = tds[6] if tds[6] != '-' else ''
                fim = tds[7] if tds[7] != '-' else ''
                periodo = f"{ini} a {fim}" if (ini or fim) else ""
                motivo = tds[8]
                destino = tds[9] if tds[9] != '-' else ''
                
                # Check detail link for empenho if available
                a_det = tr.find('a', href=True)
                url_fonte = a_det['href'] if a_det else post_url
                
                all_diarias.append([
                    nome,
                    cargo,
                    destino,
                    motivo,
                    periodo,
                    ini,
                    fim,
                    num_diarias,
                    valor,
                    lotacao,
                    "", # empenho
                    ano,
                    post_url,
                    DATA_CONSULTA
                ])
    time.sleep(2.6)

with open('dados/brutos/prefeitura/diarias.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers_diarias)
    writer.writerows(all_diarias)

print(f"Substituído dados/brutos/prefeitura/diarias.csv com {len(all_diarias)} registros completos.")
