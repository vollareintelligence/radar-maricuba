import os
import csv
import datetime
import re
import openpyxl

URL_FONTE_PARALISADAS = "https://transparencia.marica.rj.gov.br/obras/obras-paralisadas/links-e-arquivos"
URL_FONTE_DIRETAS = "https://transparencia.marica.rj.gov.br/obras/acompanhamento-de-obras-diretas/links-e-arquivos"
URL_FONTE_INDIRETAS = "https://transparencia.marica.rj.gov.br/obras/acompanhamento-de-obras-indiretas/links-e-arquivos"
URL_FONTE_INDIRETAS_PJ = "https://transparencia.marica.rj.gov.br/obras/acompanhamento-de-obras-indiretas-parques-e-jardins/links-e-arquivos"
DATA_ATUALIZACAO_DECLARADA = datetime.date.today().strftime("%d/%m/%Y")  # trocada pela data do rodapé da planilha

os.makedirs("dados/brutos/prefeitura", exist_ok=True)

def _declarada(wb):
    """Data que o portal declara no rodapé da planilha ('DADOS ATUALIZADOS EM dd/mm/aaaa'); senão, hoje."""
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            for c in row:
                m = re.search(r"ATUALIZAD\w*\s+EM\s*:?\s*(\d{2}/\d{2}/\d{4})", str(c or ""), re.I)
                if m:
                    return m.group(1)
    return DATA_ATUALIZACAO_DECLARADA


def fmt_val(v):
    if v is None:
        return ""
    if isinstance(v, datetime.datetime) or isinstance(v, datetime.date):
        return v.strftime("%d/%m/%Y")
    s = str(v).strip()
    return s

def split_lat_lon(coord_str):
    if not coord_str:
        return "", ""
    s = coord_str.strip()
    # Check if standard comma-separated decimal degrees: -22.xxx, -42.xxx
    if "," in s and any(c.isdigit() for c in s):
        parts = s.split(",")
        if len(parts) == 2:
            return parts[0].strip(), parts[1].strip()
    return s, ""

# 1. obras_paralisadas.csv
wb_paral = openpyxl.load_workbook("dados/cache/prefeitura/obras_paralisadas.xlsx", data_only=True)
DATA_ATUALIZACAO_DECLARADA = _declarada(wb_paral)
ws_paral = wb_paral["Paralisada"]
rows_paral = list(ws_paral.iter_rows(values_only=True))

headers_paral = [
    "ordem_de_servico", "local", "bairro", "localizacao_coordenadas", "latitude", "longitude",
    "objeto_da_intervencao", "inicio", "previsao_termino", "motivacao",
    "responsavel_temporario_pela_inexecucao", "data_prevista_para_reinicio",
    "url_fonte", "data_atualizacao_declarada_pelo_portal"
]

paralisadas_records = []
for r in rows_paral[2:]:
    # Stop if footer or empty
    if not r[1] or str(r[1]).startswith("DADOS ATUALIZADOS"):
        continue
    os_num = fmt_val(r[1])
    local = fmt_val(r[2])
    bairro = fmt_val(r[3])
    coord = fmt_val(r[4])
    lat, lon = split_lat_lon(coord)
    objeto = fmt_val(r[5])
    inicio = fmt_val(r[6])
    previsao = fmt_val(r[7])
    motivacao = fmt_val(r[8])
    resp = fmt_val(r[9])
    reinicio = fmt_val(r[10])
    
    paralisadas_records.append([
        os_num, local, bairro, coord, lat, lon, objeto, inicio, previsao,
        motivacao, resp, reinicio, URL_FONTE_PARALISADAS, DATA_ATUALIZACAO_DECLARADA
    ])

with open("dados/brutos/prefeitura/obras_paralisadas.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(headers_paral)
    writer.writerows(paralisadas_records)

print(f"Generated obras_paralisadas.csv with {len(paralisadas_records)} records.")

# 2. obras_acompanhamento.csv
headers_acomp = [
    "tipo_execucao", "situacao", "id_ou_contrato", "processo_administrativo", "local", "bairro",
    "geolocalizacao", "latitude", "longitude", "objeto", "inicio", "previsao_ou_conclusao",
    "percentual_executado", "empresa_executora", "valor_contrato", "acumulado_pago",
    "url_fonte"
]

acomp_records = []

# Diretas em andamento
wb_dir_and = openpyxl.load_workbook("dados/cache/prefeitura/obras_diretas_andamento.xlsx", data_only=True)
ws_dir_and = wb_dir_and["Em Andamento"]
for r in list(ws_dir_and.iter_rows(values_only=True))[2:]:
    if not r[1] or str(r[1]).startswith("DADOS ATUALIZADOS"): continue
    coord = fmt_val(r[4])
    lat, lon = split_lat_lon(coord)
    acomp_records.append([
        "Direta", "Em Andamento", fmt_val(r[1]), "", fmt_val(r[2]), fmt_val(r[3]),
        coord, lat, lon, fmt_val(r[5]), fmt_val(r[6]), fmt_val(r[7]),
        fmt_val(r[8]), "SOMAR (Execução Direta)", "", "", URL_FONTE_DIRETAS
    ])

# Diretas concluídas
wb_dir_concl = openpyxl.load_workbook("dados/cache/prefeitura/obras_diretas_concluidas.xlsx", data_only=True)
ws_dir_concl = wb_dir_concl["Concluídas"]
for r in list(ws_dir_concl.iter_rows(values_only=True))[2:]:
    if not r[1] or str(r[1]).startswith("DADOS ATUALIZADOS"): continue
    coord = fmt_val(r[4])
    lat, lon = split_lat_lon(coord)
    acomp_records.append([
        "Direta", "Concluída", fmt_val(r[1]), "", fmt_val(r[2]), fmt_val(r[3]),
        coord, lat, lon, fmt_val(r[5]), fmt_val(r[6]), fmt_val(r[7]),
        fmt_val(r[8]), "SOMAR (Execução Direta)", "", "", URL_FONTE_DIRETAS
    ])

# Indiretas DOIB
wb_ind_doib = openpyxl.load_workbook("dados/cache/prefeitura/obras_indiretas_doib.xlsx", data_only=True)
ws_ind_doib = wb_ind_doib["Enviada pelo Gilson"]
for r in list(ws_ind_doib.iter_rows(values_only=True))[2:]:
    if not r[0] or str(r[0]).startswith("DADOS"): continue
    coord = fmt_val(r[5])
    lat, lon = split_lat_lon(coord)
    acomp_records.append([
        "Indireta", fmt_val(r[14]), fmt_val(r[0]), fmt_val(r[1]), fmt_val(r[3]), fmt_val(r[4]),
        coord, lat, lon, fmt_val(r[2]), fmt_val(r[9]), fmt_val(r[11]),
        fmt_val(r[13]), fmt_val(r[6]), fmt_val(r[7]), fmt_val(r[8]), URL_FONTE_INDIRETAS
    ])

# Indiretas DPJ
wb_ind_dpj = openpyxl.load_workbook("dados/cache/prefeitura/obras_indiretas_dpj.xlsx", data_only=True)
ws_ind_dpj = wb_ind_dpj["Planilha1"]
for r in list(ws_ind_dpj.iter_rows(values_only=True))[2:]:
    if not r[0] or str(r[0]).startswith("DADOS"): continue
    coord = fmt_val(r[5])
    lat, lon = split_lat_lon(coord)
    acomp_records.append([
        "Indireta (Parques e Jardins)", fmt_val(r[14]), fmt_val(r[0]), fmt_val(r[1]), fmt_val(r[3]), fmt_val(r[4]),
        coord, lat, lon, fmt_val(r[2]), fmt_val(r[9]), fmt_val(r[11]),
        fmt_val(r[13]), fmt_val(r[6]), fmt_val(r[7]), fmt_val(r[8]), URL_FONTE_INDIRETAS_PJ
    ])

with open("dados/brutos/prefeitura/obras_acompanhamento.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(headers_acomp)
    writer.writerows(acomp_records)

print(f"Generated obras_acompanhamento.csv with {len(acomp_records)} records.")

# 3. obras_localizacao.csv
headers_loc = [
    "origem", "tipo_execucao", "situacao", "id_identificacao", "local", "bairro",
    "coordenadas_brutas", "latitude", "longitude", "tem_coordenadas", "objeto", "url_fonte"
]

loc_records = []

# From paralisadas
for r in paralisadas_records:
    has_coord = "sim" if (r[4] and r[5]) else "não"
    loc_records.append([
        "obras_paralisadas", "Direta", "Paralisada", r[0], r[1], r[2],
        r[3], r[4], r[5], has_coord, r[6], r[12]
    ])

# From acompanhamento
for r in acomp_records:
    has_coord = "sim" if (r[7] and r[8]) else ("sim" if (r[6] and any(c.isdigit() for c in r[6])) else "não")
    loc_records.append([
        "obras_acompanhamento", r[0], r[1], r[2], r[4], r[5],
        r[6], r[7], r[8], has_coord, r[9], r[16]
    ])

with open("dados/brutos/prefeitura/obras_localizacao.csv", "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(headers_loc)
    writer.writerows(loc_records)

print(f"Generated obras_localizacao.csv with {len(loc_records)} records.")

# Summary statistics
with_c = sum(1 for r in loc_records if r[9] == "sim")
without_c = sum(1 for r in loc_records if r[9] == "não")
print(f"Total Obras in obras_localizacao.csv: {len(loc_records)} (With coordinates: {with_c}, Without coordinates: {without_c})")
