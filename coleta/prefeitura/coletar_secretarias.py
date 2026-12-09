import os
import csv
import re
import datetime
from bs4 import BeautifulSoup
import requests

DATA_CONSULTA = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

os.makedirs('dados/brutos/prefeitura', exist_ok=True)

os.makedirs('dados/cache/prefeitura', exist_ok=True)


def baixar(url, path):
    """O parser lê HTML em cache; sem o arquivo ele produzia 0 linhas. Baixa quando falta."""
    if os.path.exists(path):
        return
    r = requests.get(url, headers={'User-Agent': 'LupaMarica/1.0 (coleta publica; contato: https://lupamarica.com)'}, timeout=40)
    r.raise_for_status()
    with open(path, 'w', encoding='utf-8') as f:
        f.write(r.text)


headers = [
    "secretaria_ou_orgao", "sigla", "titular_como_aparece", "cargo",
    "data_nomeacao_se_houver", "url_fonte", "data_consulta"
]

records = []

# 1. Parse Secretarias & Órgãos de Assessoramento
url_sec = "https://www.marica.rj.gov.br/secretarias/"
path_sec = "dados/cache/prefeitura/marica_gov_secretarias.html"

baixar(url_sec, path_sec)
if os.path.exists(path_sec):
    soup = BeautifulSoup(open(path_sec, encoding='utf-8').read(), 'html.parser')
    content = soup.find('div', class_='entry-content') or soup.body
    # Elements are typically pairs of [h3] name and [h4] titular/cargo
    current_name = None
    for elem in content.find_all(['h2', 'h3', 'h4', 'p']):
        tag = elem.name
        txt = elem.get_text(separator=' ', strip=True)
        if any(k in txt.lower() for k in ['cookie', 'redes sociais', 'privacy', 'fale conosco', 'sites', 'prefeitura']):
            continue
        
        if tag == 'h3':
            current_name = txt
        elif tag == 'h4' and current_name:
            titular_full = txt
            # Extract cargo and titular
            cargo = ""
            titular = ""
            for c_prefix in [
                'Secretário da Junta Militar', 'Secretário da Junta', 'Subsecretária',
                'Secretária', 'Secretário', 'Chefe de Gabinete', 'Procurador Geral',
                'Controladora Geral', 'Ouvidora Geral', 'Diretor', 'Bibliotecária',
                'Presidente'
            ]:
                if titular_full.lower().startswith(c_prefix.lower()):
                    cargo = c_prefix
                    titular = titular_full[len(c_prefix):].strip()
                    break
            if not cargo:
                cargo = "Titular"
                titular = titular_full
            
            # Extract sigla from current_name if present (e.g. "Direitos Humanos – SDH" or "Transportes e Postura – SEMTRANS")
            sigla = ""
            nome_limpo = current_name
            sigla_match = re.search(r'[–-]\s*([A-Z0-9]+)\s*$', current_name) or re.search(r'\(([A-Z0-9]+)\)', current_name)
            if sigla_match:
                sigla = sigla_match.group(1).strip()
                nome_limpo = re.sub(r'[–-]\s*[A-Z0-9]+\s*$', '', current_name)
                nome_limpo = re.sub(r'\([A-Z0-9]+\)', '', nome_limpo).strip()
            
            records.append([
                nome_limpo,
                sigla,
                titular,
                cargo,
                "", # data_nomeacao_se_houver
                url_sec,
                DATA_CONSULTA
            ])
            current_name = None

# 2. Parse Autarquias e Estatais
url_org = "https://www.marica.rj.gov.br/orgaos/"
path_org = "dados/cache/prefeitura/marica_gov_orgaos.html"

baixar(url_org, path_org)
if os.path.exists(path_org):
    soup = BeautifulSoup(open(path_org, encoding='utf-8').read(), 'html.parser')
    content = soup.find('div', class_='entry-content') or soup.body
    current_name = None
    for elem in content.find_all(['h2', 'h3', 'h4', 'p']):
        tag = elem.name
        txt = elem.get_text(separator=' ', strip=True)
        if any(k in txt.lower() for k in ['cookie', 'redes sociais', 'privacy', 'fale conosco', 'sites', 'prefeitura']):
            continue
        
        if tag == 'h3':
            current_name = txt
        elif tag == 'h4' and current_name:
            titular_full = txt
            cargo = "Presidente" if "presidente" in titular_full.lower() else "Titular"
            titular = re.sub(r'^presidente\s*', '', titular_full, flags=re.I).strip()
            
            sigla = ""
            nome_limpo = current_name
            sigla_match = re.search(r'[–-]\s*([A-Z0-9]+)\s*$', current_name) or re.search(r'\(([A-Z0-9]+)\)', current_name)
            if sigla_match:
                sigla = sigla_match.group(1).strip()
                nome_limpo = re.sub(r'[–-]\s*[A-Z0-9]+\s*$', '', current_name)
                nome_limpo = re.sub(r'\([A-Z0-9]+\)', '', nome_limpo).strip()
            
            records.append([
                nome_limpo,
                sigla,
                titular,
                cargo,
                "",
                url_org,
                DATA_CONSULTA
            ])
            current_name = None

with open('dados/brutos/prefeitura/secretarias.csv', 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(headers)
    writer.writerows(records)

print(f"Generated dados/brutos/prefeitura/secretarias.csv ({len(records)} secretarias/orgaos).")
for r in records[:8]:
    print(" ", r)
