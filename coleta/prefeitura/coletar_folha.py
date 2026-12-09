import os
import csv
import time
import datetime
import requests
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup

HEADERS = {
    'User-Agent': 'RadarMaricuba/0.1 (coleta de dados publicos; contato: theobarros.com.br)'
}
DATA_CONSULTA = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

os.makedirs('dados/cache/prefeitura', exist_ok=True)
os.makedirs('dados/brutos/prefeitura', exist_ok=True)

SERVIDORES_URLS = [
    # 2026
    (2026, 8, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1789059309-servidores-3664dbcf29fa708d.csv'),
    (2026, 7, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1786536892-servidores-1-c4c0f393d39c78cb.csv'),
    (2026, 6, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1786536781-servidores-a68d4d12d0607751.csv'),
    (2026, 5, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1782829273-servidores-8-658adf4cc09f7498.csv'),
    (2026, 4, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1782829232-servidores-7-0533ce334b877d06.csv'),
    (2026, 3, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1782829195-servidores-6-fdad8ed68b54a8d6.csv'),
    (2026, 2, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1782829147-servidores-5-3b1275ac07806dbe.csv'),
    (2026, 1, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1771504131-servidores.csv'),
    # 2025
    (2025, 12, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1768928107-servidoresdez.csv'),
    (2025, 11, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1768928094-servidoresnov.csv'),
    (2025, 10, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1768928026-servidoresout.csv'),
    (2025, 9, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1760366407-servidoressetembro.csv'),
    (2025, 8, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1757505622-servidores.csv'),
    (2025, 7, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1757362077-csv-servidores-jul2025.csv'),
    (2025, 6, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1752776547-servidores-5.csv'),
    (2025, 5, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1752776429-servidores-4.csv'),
    (2025, 4, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1752776302-servidores-3.csv'),
    (2025, 3, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1752776259-servidores-2.csv'),
    (2025, 2, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1752776210-servidores-1.csv'),
    (2025, 1, 'https://transparencia.marica.rj.gov.br/storage/files/subcategory-attachment/1752775881-servidores.csv'),
]

session = requests.Session()
session.headers.update(HEADERS)

CATALOGO = 'https://transparencia.marica.rj.gov.br/governo-digital/dados-abertos/links-e-arquivos'
MESES = {'jan': 1, 'fev': 2, 'mar': 3, 'abr': 4, 'mai': 5, 'jun': 6,
         'jul': 7, 'ago': 8, 'set': 9, 'out': 10, 'nov': 11, 'dez': 12}


def descobrir_servidores():
    """Lê o catálogo de dados abertos e acha os CSVs mensais ('CSV - Servidores Mar/2026').
    Os links têm hash e mudam; o texto do link é o que se mantém."""
    r = session.get(CATALOGO, timeout=60)
    r.raise_for_status()
    achados = {}
    for a in BeautifulSoup(r.text, 'html.parser').find_all('a', href=True):
        m = re.search(r'Servidores\s+([A-Za-zçÇ]{3})[a-z]*/(\d{4})', a.get_text(' ', strip=True))
        if m and m.group(1).lower() in MESES and 'storage' in a['href']:
            achados[(int(m.group(2)), MESES[m.group(1).lower()])] = urljoin(CATALOGO, a['href'])
    return achados


try:
    _achados = descobrir_servidores()
except Exception as e:
    print(f"Descoberta de links falhou ({e}); usando a lista fixa.")
    _achados = {}
_mapa = {(a, m): u for a, m, u in SERVIDORES_URLS}
_novos = sorted(k for k in _achados if k not in _mapa)
print(f"Catálogo: {len(_achados)} meses de folha; novos: {_novos or 'nenhum'}")
_mapa.update(_achados)
SERVIDORES_URLS = sorted(((a, m, u) for (a, m), u in _mapa.items()), reverse=True)

def parse_currency(val_str):
    if not val_str:
        return 0.0, ""
    cleaned = val_str.replace("R$", "").replace(" ", "").strip()
    # Format typically: 12.321,18
    num_str = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(num_str), cleaned
    except ValueError:
        return 0.0, cleaned

# Baixar e salvar em cache
cached_files = []
for ano, mes, url in SERVIDORES_URLS:
    cache_name = f"servidores_{ano}_{mes:02d}.csv"
    cache_path = os.path.join("dados/cache/prefeitura", cache_name)
    if not os.path.exists(cache_path):
        print(f"Downloading {cache_name} from {url}...")
        try:
            r = session.get(url, timeout=60)
            if r.status_code == 200:
                with open(cache_path, "wb") as f:
                    f.write(r.content)
                print(f"Saved {cache_path} ({len(r.content)} bytes)")
            else:
                print(f"Failed {url}: status {r.status_code}")
        except Exception as e:
            print(f"Error {url}: {e}")
        time.sleep(2.6)
    else:
        print(f"Already cached: {cache_path}")
    cached_files.append((ano, mes, url, cache_path))

# Processar e unificar em folha.csv
headers_folha = [
    "instituicao", "ano", "mes", "nome", "matricula", "cargo", "lotacao",
    "vinculo", "situacao", "admissao", "desligamento", "bruto", "descontos",
    "liquido", "url_fonte", "data_consulta"
]

out_folha_path = "dados/brutos/prefeitura/folha.csv"
total_records = 0

with open(out_folha_path, "w", encoding="utf-8", newline="") as f_out:
    writer = csv.writer(f_out)
    writer.writerow(headers_folha)
    
    for ano, mes, url, path in cached_files:
        if not os.path.exists(path):
            continue
        # Ler com utf-8-sig ou latin-1
        try:
            with open(path, "r", encoding="utf-8-sig", errors="replace") as f_in:
                lines = f_in.readlines()
        except Exception:
            with open(path, "r", encoding="latin-1", errors="replace") as f_in:
                lines = f_in.readlines()
        
        if not lines:
            continue
        
        reader = csv.reader(lines)
        raw_header = next(reader, None)
        if not raw_header:
            continue
        
        # Mapear posições de colunas dinamicamente
        h_lower = [col.lower().strip() for col in raw_header]
        idx_mat = next((i for i, h in enumerate(h_lower) if 'matr' in h), 0)
        idx_nome = next((i for i, h in enumerate(h_lower) if 'nome' in h), 1)
        idx_cargo = next((i for i, h in enumerate(h_lower) if 'cargo' in h), 2)
        idx_lot = next((i for i, h in enumerate(h_lower) if 'lota' in h), 3)
        idx_adm = next((i for i, h in enumerate(h_lower) if 'admiss' in h), 4)
        idx_exo = next((i for i, h in enumerate(h_lower) if 'exonera' in h or 'deslig' in h or 'inativa' in h), 5)
        idx_venc = next((i for i, h in enumerate(h_lower) if 'venc' in h or 'bruto' in h or 'remun' in h), 8)
        idx_desc = next((i for i, h in enumerate(h_lower) if 'desc' in h), 9)
        idx_vinc = next((i for i, h in enumerate(h_lower) if 'vinc' in h), None)
        idx_sit = next((i for i, h in enumerate(h_lower) if 'situa' in h), None)

        month_count = 0
        for row in reader:
            if not row or len(row) < 4:
                continue
            mat = row[idx_mat].strip() if idx_mat < len(row) else ""
            nome = row[idx_nome].strip() if idx_nome < len(row) else ""
            cargo = row[idx_cargo].strip() if idx_cargo < len(row) else ""
            lotacao = row[idx_lot].strip() if idx_lot < len(row) else ""
            admissao = row[idx_adm].strip() if idx_adm < len(row) else ""
            desligamento = row[idx_exo].strip() if idx_exo < len(row) else ""
            if desligamento.upper() in ["N/A", "NA", "-", "NONE"]:
                desligamento = ""
            
            raw_bruto = row[idx_venc].strip() if idx_venc < len(row) else ""
            raw_desc = row[idx_desc].strip() if idx_desc < len(row) else ""
            
            f_bruto, str_bruto = parse_currency(raw_bruto)
            f_desc, str_desc = parse_currency(raw_desc)
            f_liq = f_bruto - f_desc
            str_liq = f"{f_liq:.2f}"
            
            vinculo = row[idx_vinc].strip() if (idx_vinc is not None and idx_vinc < len(row)) else ""
            situacao = row[idx_sit].strip() if (idx_sit is not None and idx_sit < len(row)) else ("Exonerado/Inativo" if desligamento else "Ativo")
            
            writer.writerow([
                "Prefeitura Municipal de Maricá",
                ano,
                mes,
                nome,
                mat,
                cargo,
                lotacao,
                vinculo,
                situacao,
                admissao,
                desligamento,
                str_bruto,
                str_desc,
                str_liq,
                url,
                DATA_CONSULTA
            ])
            month_count += 1
            total_records += 1
        print(f"Processed {ano}/{mes:02d}: {month_count} records.")

print(f"Finalizado folha.csv com {total_records} registros em {out_folha_path}.")
