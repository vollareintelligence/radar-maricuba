from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
import re
import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

DATA_CONSULTA = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

os.makedirs('dados/brutos/prefeitura', exist_ok=True)

CATALOGO = 'https://transparencia.marica.rj.gov.br/governo-digital/dados-abertos/links-e-arquivos'
UA = {'User-Agent': 'LupaMarica/1.0 (coleta publica; contato: https://lupamarica.com)'}
F_DA = f'dados/cache/prefeitura/contratos_dados_abertos_{ANO_ATUAL}.csv'
URL_DA = CATALOGO  # trocado pelo link real quando descoberto


def descobrir_contratos_dados_abertos():
    """Acha no catálogo o CSV de contratos ('CSV - Contratos'); o link tem hash e muda."""
    r = requests.get(CATALOGO, headers=UA, timeout=60)
    r.raise_for_status()
    cand = []
    for a in BeautifulSoup(r.text, 'html.parser').find_all('a', href=True):
        if re.search(r'CSV\s*-\s*Contratos', a.get_text(' ', strip=True), re.I) and 'storage' in a['href']:
            cand.append(urljoin(CATALOGO, a['href']))
    cand.sort(key=lambda u: str(ANO_ATUAL) not in u)   # prefere o do ano corrente
    return cand[0] if cand else None


os.makedirs('dados/cache/prefeitura', exist_ok=True)
if not os.path.exists(F_DA):
    try:
        _u = descobrir_contratos_dados_abertos()
        if _u:
            _r = requests.get(_u, headers=UA, timeout=120)
            _r.raise_for_status()
            with open(F_DA, 'wb') as _f:
                _f.write(_r.content)
            URL_DA = _u
            print(f"Contratos dados abertos baixados ({len(_r.content)} bytes): {_u}")
        else:
            print('Link de contratos não encontrado no catálogo.')
    except Exception as e:
        print(f'Falha ao baixar contratos dados abertos: {e}')
else:
    print(f'Contratos dados abertos em cache: {F_DA}')

headers_contratos = [
    "numero", "ano", "contratante", "contratado", "cpf_cnpj_como_exibido", "objeto",
    "vigencia_inicio", "vigencia_fim", "valor_inicial", "valor_atualizado",
    "aditivos", "processo_licitatorio", "url_fonte", "data_consulta"
]

seen_keys = set()
contratos_records = []

# 1. Contratos Dados Abertos 2026
f_da = F_DA
if os.path.exists(f_da):
    with open(f_da, 'r', encoding='utf-8-sig', errors='ignore') as fp:
        reader = csv.reader(fp)
        next(reader, None)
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
                val = r[8].replace('R$', '').replace(' ', '').strip()
                obj = r[9].strip()
                ano_match = re.search(r'/(\d{4})', dt_ass) or re.search(r'/(\d{4})', vig_ini)
                ano_cont = ano_match.group(1) if ano_match else str(ANO_ATUAL)
                
                key = (num, proc)
                seen_keys.add(key)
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
                    val, # valor_atualizado (mesmo valor declarado no portal)
                    "", # aditivos
                    proc,
                    URL_DA,
                    DATA_CONSULTA
                ])

print(f"Lidos {len(contratos_records)} contratos de Dados Abertos 2026.")

# 2. Contratos e-cidade completo (incluindo contratos de 2022-2024 vigentes em 2025/2026)
f_ec = 'dados/cache/prefeitura/contratos_ecidade_download.csv'
added_ec = 0

if os.path.exists(f_ec):
    with open(f_ec, 'r', encoding='utf-8-sig', errors='ignore') as fp:
        reader = csv.reader(fp)
        next(reader, None)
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
                val = r[8].replace('R$', '').replace(' ', '').strip()
                obj = r[9].strip()
                
                ano_match = re.search(r'/(\d{4})', dt_ass) or re.search(r'/(\d{4})', vig_ini)
                ano_cont = ano_match.group(1) if ano_match else ""
                
                # Checar se este contrato é vigente em 2025 ou 2026
                anos_vig = re.findall(r'/(\d{4})', vig)
                is_vigente_2025_2026 = False
                for a in anos_vig:
                    try:
                        if int(a) >= ANO_ATUAL - 1:
                            is_vigente_2025_2026 = True
                            break
                    except:
                        pass
                
                # Se foi assinado em 2025 ou 2026, também inclui
                if ano_cont in [str(ANO_ATUAL - 1), str(ANO_ATUAL)]:
                    is_vigente_2025_2026 = True
                
                key = (num, proc)
                if is_vigente_2025_2026 and key not in seen_keys:
                    seen_keys.add(key)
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
                        "https://transparencia.marica.rj.gov.br/e-cidade/contratos/padrao",
                        DATA_CONSULTA
                    ])
                    added_ec += 1

print(f"Adicionados {added_ec} contratos vigentes de 2022-2026 do e-cidade.")
print(f"Total consolidado de contratos: {len(contratos_records)}.")

# Análise de valor atualizado
com_valor = 0
sem_valor = 0
for r in contratos_records:
    val_str = r[9]
    try:
        val_f = float(val_str)
        if val_f > 0.0:
            com_valor += 1
        else:
            sem_valor += 1
    except:
        sem_valor += 1

print(f"Contratos com valor positivo: {com_valor} | Contratos sem valor (R$ 0,00 ou nulo): {sem_valor}")

out_path = 'dados/brutos/prefeitura/contratos.csv'
with open(out_path, 'w', encoding='utf-8', newline='') as fp:
    writer = csv.writer(fp)
    writer.writerow(headers_contratos)
    writer.writerows(contratos_records)

print(f"Salvo {out_path} ({len(contratos_records)} contratos).")
