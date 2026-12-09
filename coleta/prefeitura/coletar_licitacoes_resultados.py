import os
import csv
import re
import time
import requests

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Referer': 'https://pncp.gov.br/app/editais'
}

os.makedirs('dados/cache/prefeitura', exist_ok=True)
os.makedirs('dados/brutos/prefeitura', exist_ok=True)

headers_out = [
    "modalidade", "numero", "ano", "processo", "id_pncp", "situacao",
    "data_homologacao", "vencedor", "cpf_cnpj_como_exibido",
    "valor_estimado", "valor_homologado", "url_pncp", "url_fonte"
]

results = []
homologados_count = 0
sem_resultado_count = 0

with open('dados/brutos/prefeitura/licitacoes.csv', 'r', encoding='utf-8') as f:
    reader = csv.reader(f)
    next(reader)
    licitacoes = list(reader)

print(f"Processando {len(licitacoes)} certames de licitacoes.csv...")

for i, lic in enumerate(licitacoes, 1):
    mod = lic[0].strip()
    num = lic[1].strip()
    ano = lic[2].strip()
    proc = lic[3].strip()
    obj = lic[5].strip()
    sit = lic[6].strip()
    val_est = lic[9].strip()
    url_fonte = lic[13].strip() or lic[14].strip()
    
    print(f"[{i:02d}/{len(licitacoes)}] {mod} {num} ({ano}) - Situação: {sit}")
    
    id_pncp = ""
    dt_homolog = ""
    vencedor = ""
    doc_vencedor = ""
    val_homolog = ""
    url_pncp = ""
    
    # Extrair número limpo (ex: 08/2026 -> 8 ou 90008, 53/2025 -> 53 ou 90053)
    num_clean = re.sub(r'/\d{4}', '', num).strip().lstrip('0') or '0'
    
    # Se certame não está homologado nem finalizado, não tem vencedor
    if sit not in ['Homologado', 'Finalizado']:
        sem_resultado_count += 1
        results.append([
            mod, num, ano, proc, "", sit, "", "", "", val_est, "", "", url_fonte
        ])
        continue
    
    # Buscar no PNCP
    # Tentar busca por número do edital ou processo
    q_search = num_clean
    pncp_search_url = f"https://pncp.gov.br/api/search/?q={q_search}&tipos_documento=edital&municipios=3216&status=todos&ordenacao=-data&pagina=1&tam_pagina=10"
    
    found_item = None
    try:
        r = requests.get(pncp_search_url, headers=HEADERS, timeout=15)
        if r.status_code == 200:
            data = r.json()
            items = data.get('items', [])
            # Procurar item que corresponda ao ano e número ou descrição
            for it in items:
                it_ano = str(it.get('ano') or '')
                it_num = str(it.get('numero') or '')
                it_title = it.get('title') or ''
                it_desc = it.get('description') or ''
                
                # Match se ano bate e o número aparece
                if it_ano == ano:
                    if num_clean in it_num or f"/{num_clean}" in it_title or f" {num_clean}/" in it_title or f"9000{num_clean}" in it_title or f"900{num_clean}" in it_title or f"90{num_clean}" in it_title:
                        found_item = it
                        break
                    # Ou se o início do objeto bater
                    if obj and len(obj) > 20 and obj[:30].lower() in it_desc.lower():
                        found_item = it
                        break
    except Exception as e:
        print(f"  PNCP search error: {e}")
    
    if found_item:
        id_pncp = found_item.get('numero_controle_pncp') or ''
        url_pncp = f"https://pncp.gov.br/app/editais/{id_pncp}" if id_pncp else ""
        val_homolog = str(found_item.get('valor_total_homologado') or '')
        
        # Tentar buscar itens e resultados se disponível
        orgao_cnpj = found_item.get('orgao_cnpj')
        seq = found_item.get('numero_sequencial')
        if orgao_cnpj and seq and found_item.get('ano'):
            time.sleep(1.0)
            res_url = f"https://pncp.gov.br/api/pncp/v1/orgaos/{orgao_cnpj}/compras/{found_item.get('ano')}/{seq}/itens/1/resultados"
            try:
                r_res = requests.get(res_url, headers=HEADERS, timeout=10)
                if r_res.status_code == 200 and r_res.json():
                    r_first = r_res.json()[0]
                    vencedor = r_first.get('nomeRazaoSocialFornecedor') or ''
                    doc_vencedor = str(r_first.get('niFornecedor') or '')
                    dt_homolog = r_first.get('dataResultado') or r_first.get('dataInclusao') or ''
                    if not val_homolog or val_homolog == 'None':
                        val_homolog = str(r_first.get('valorTotalHomologado') or '')
            except Exception as e:
                pass
    
    if vencedor or val_homolog:
        homologados_count += 1
        print(f"  -> Encontrado vencedor: {vencedor} | R$ {val_homolog} | Doc: {doc_vencedor}")
    else:
        sem_resultado_count += 1
        print(f"  -> Resultado não publicado detalhadamente no PNCP")
    
    results.append([
        mod, num, ano, proc, id_pncp, sit, dt_homolog, vencedor, doc_vencedor,
        val_est, val_homolog, url_pncp, url_fonte
    ])
    time.sleep(2.6)

out_csv = 'dados/brutos/prefeitura/licitacoes_resultados.csv'
with open(out_csv, 'w', encoding='utf-8', newline='') as fp:
    writer = csv.writer(fp)
    writer.writerow(headers_out)
    writer.writerows(results)

print(f"\nSalvo {out_csv} com {len(results)} certames.")
print(f"Homologados com vencedor/valor: {homologados_count} | Sem resultado/Em andamento: {sem_resultado_count}")
