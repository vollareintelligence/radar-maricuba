from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
import json
import time
import requests

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Referer': 'https://pncp.gov.br/app/editais'
}

os.makedirs('dados/cache/prefeitura', exist_ok=True)
os.makedirs('dados/brutos/prefeitura', exist_ok=True)

headers_disp = [
    "tipo", "numero", "ano", "processo", "orgao", "objeto", "fundamento_legal",
    "contratado", "cpf_cnpj_como_exibido", "valor", "data", "situacao",
    "url_documento", "url_fonte"
]

records = []

def collect_modalidade(mod_id, mod_label):
    page = 1
    total_mod = 0
    while True:
        url = f"https://pncp.gov.br/api/search/?q=&tipos_documento=edital&municipios=3216&status=todos&modalidades={mod_id}&ordenacao=-data&pagina={page}&tam_pagina=50"
        print(f"Fetching {mod_label} page {page}...")
        cache_json = f"dados/cache/prefeitura/pncp_{mod_label}_p{page}.json"
        
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            if r.status_code != 200:
                print(f"Error {r.status_code} on page {page}: {r.text[:100]}")
                break
            with open(cache_json, 'w', encoding='utf-8') as fp:
                fp.write(r.text)
            data = r.json()
        except Exception as e:
            print(f"Exception on page {page}: {e}")
            break
        
        items = data.get('items', [])
        if not items:
            break
        
        reached_older = False
        for it in items:
            ano = it.get('ano')
            dt_pub = it.get('data_publicacao_pncp') or ''
            # Check year from dt_pub or ano
            item_ano = str(ano) if ano else (dt_pub[:4] if dt_pub else '')
            
            # We want 2025 and 2026
            if item_ano and int(item_ano) < ANO_ATUAL - 1:
                reached_older = True
                continue
            
            tipo = it.get('tipo_nome') or it.get('modalidade_licitacao_nome') or mod_label
            numero = str(it.get('numero') or '')
            processo = it.get('informacao_complementar') or it.get('link_processo_eletronico') or ''
            orgao = it.get('unidade_nome') or it.get('orgao_nome') or "Prefeitura Municipal de Maricá"
            objeto = it.get('description') or ''
            
            amp = it.get('amparo_legal_nome')
            fundamento = ", ".join(amp) if isinstance(amp, list) else (str(amp) if amp else '')
            
            contratado = it.get('fornecedor_nome') or ''
            doc = it.get('fornecedor_ni') or ''
            
            val = it.get('valor_total_homologado') or it.get('valor_total_estimado') or ''
            situacao = it.get('situacao_nome') or ''
            
            url_doc = it.get('link_sistema_origem') or ''
            item_url = it.get('item_url') or ''
            url_fonte = f"https://pncp.gov.br/app/editais{item_url}" if item_url else "https://pncp.gov.br/app/editais"
            
            records.append([
                tipo,
                numero,
                item_ano,
                processo,
                orgao,
                objeto,
                fundamento,
                contratado,
                doc,
                str(val),
                dt_pub[:10] if dt_pub else '',
                situacao,
                url_doc,
                url_fonte
            ])
            total_mod += 1
        
        if reached_older or len(items) < 50:
            break
        
        page += 1
        time.sleep(2.6)
    print(f"Total {mod_label} coletados ({ANO_ATUAL - 1}-{ANO_ATUAL}): {total_mod}")

print("=== 1. Coletando Dispensas (modalidade 8) ===")
collect_modalidade(8, 'dispensas')

print("=== 2. Coletando Inexigibilidades (modalidade 9) ===")
collect_modalidade(9, 'inexigibilidades')

out_csv = 'dados/brutos/prefeitura/dispensas_inexigibilidades.csv'
with open(out_csv, 'w', encoding='utf-8', newline='') as fp:
    writer = csv.writer(fp)
    writer.writerow(headers_disp)
    writer.writerows(records)

print(f"Salvo {out_csv} com {len(records)} registros.")
