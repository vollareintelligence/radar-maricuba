from _anos import ANOS, ANO_ATUAL, MES_ATUAL  # noqa: F401
import os
import csv
import time
import datetime
import re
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

def parse_moeda(val_str):
    if not val_str:
        return 0.0
    val_str = val_str.replace('R$', '').replace('\xa0', '').strip()
    val_str = val_str.replace('.', '').replace(',', '.')
    try:
        return float(val_str)
    except:
        return 0.0

def format_moeda_csv(val_str):
    if not val_str:
        return "0.00"
    v = parse_moeda(val_str)
    return f"{v:.2f}"

def get_token():
    r = s.get('https://transparencia.marica.rj.gov.br/e-cidade/despesas/padrao', timeout=30)
    return BeautifulSoup(r.text, 'html.parser').find('input', {'name': '_token'})['value']

def main():
    print("=== Coleta S1 — Despesa por Órgão e Unidade Orçamentária ===")
    token = get_token()
    time.sleep(2.6)

    despesas_orgaos_rows = []
    conferencia_rows = []

    for ano in ANOS:
        print(f"\n====================== ANO {ano} ======================")
        post_url = f'https://transparencia.marica.rj.gov.br/e-cidade/despesas/padrao/{ano}/0/pesquisar'
        r_post = s.post(post_url, data={'_token': token, 'year': ano, 'type': '0'}, timeout=30)
        time.sleep(2.6)

        soup_main = BeautifulSoup(r_post.text, 'html.parser')
        table_main = soup_main.find('table')
        if not table_main:
            print(f"Erro: tabela de instituições não encontrada para {ano}!")
            continue

        inst_list = []
        for tr in table_main.find_all('tr')[1:]:
            tds = tr.find_all(['td', 'th'])
            if len(tds) >= 5:
                inst_name = tds[0].text.strip()
                emp = tds[1].text.strip()
                anul = tds[2].text.strip()
                liq = tds[3].text.strip()
                pago = tds[4].text.strip()
                link = tr.find('a')
                href = link.get('href') if link else None
                inst_list.append({
                    'instituicao': inst_name,
                    'empenhado': emp,
                    'anulado': anul,
                    'liquidado': liq,
                    'pago': pago,
                    'href': href
                })

        print(f"Encontradas {len(inst_list)} instituições para {ano}.")

        for inst_item in inst_list:
            inst_name = inst_item['instituicao']
            pago_inst = parse_moeda(inst_item['pago'])
            emp_inst = parse_moeda(inst_item['empenhado'])
            anul_inst = parse_moeda(inst_item['anulado'])
            liq_inst = parse_moeda(inst_item['liquidado'])
            href = inst_item['href']

            if not href:
                print(f"  [AVISO] {inst_name} não possui link de detalhamento.")
                despesas_orgaos_rows.append({
                    'ano': ano,
                    'instituicao': inst_name,
                    'orgao': inst_name,
                    'unidade': '',
                    'empenhado': f"{emp_inst:.2f}",
                    'anulado': f"{anul_inst:.2f}",
                    'liquidado': f"{liq_inst:.2f}",
                    'pago': f"{pago_inst:.2f}",
                    'url_fonte': post_url,
                    'data_consulta': DATA_CONSULTA
                })
                conferencia_rows.append({
                    'ano': ano,
                    'instituicao': inst_name,
                    'pago_instituicao': f"{pago_inst:.2f}",
                    'soma_pago_orgaos': f"{pago_inst:.2f}",
                    'diferenca': "0.00",
                    'qtd_orgaos': 1
                })
                continue

            m = re.search(r'/itens/(\d+)/orgao', href)
            id_inst = m.group(1) if m else "unknown"

            cache_file = f'dados/cache/prefeitura/despesas_orgaos_{ano}_{id_inst}.html'
            if os.path.exists(cache_file):
                print(f"  Lendo do cache: {cache_file} ({inst_name})")
                with open(cache_file, 'r', encoding='utf-8') as f:
                    html_content = f.read()
            else:
                print(f"  Baixando detalhe de órgãos: {inst_name} (ID: {id_inst})...")
                r_orgao = s.get(href, timeout=30)
                html_content = r_orgao.text
                with open(cache_file, 'w', encoding='utf-8') as f:
                    f.write(html_content)
                time.sleep(2.6)

            soup_orgao = BeautifulSoup(html_content, 'html.parser')
            tables = soup_orgao.find_all('table')

            orgaos_encontrados = []
            if len(tables) >= 2:
                t_orgaos = tables[1]
                for tr in t_orgaos.find_all('tr')[1:]:
                    tds = tr.find_all(['td', 'th'])
                    if len(tds) >= 5:
                        orgao_nome = tds[0].text.strip().replace('\n', ' ')
                        o_emp = format_moeda_csv(tds[1].text.strip())
                        o_anul = format_moeda_csv(tds[2].text.strip())
                        o_liq = format_moeda_csv(tds[3].text.strip())
                        o_pago = format_moeda_csv(tds[4].text.strip())
                        orgaos_encontrados.append({
                            'orgao': orgao_nome,
                            'empenhado': o_emp,
                            'anulado': o_anul,
                            'liquidado': o_liq,
                            'pago': o_pago
                        })
            elif len(tables) == 1:
                orgaos_encontrados.append({
                    'orgao': inst_name,
                    'empenhado': f"{emp_inst:.2f}",
                    'anulado': f"{anul_inst:.2f}",
                    'liquidado': f"{liq_inst:.2f}",
                    'pago': f"{pago_inst:.2f}"
                })

            soma_pago_orgaos = 0.0
            for org in orgaos_encontrados:
                soma_pago_orgaos += float(org['pago'])
                despesas_orgaos_rows.append({
                    'ano': ano,
                    'instituicao': inst_name,
                    'orgao': org['orgao'],
                    'unidade': '',
                    'empenhado': org['empenhado'],
                    'anulado': org['anulado'],
                    'liquidado': org['liquidado'],
                    'pago': org['pago'],
                    'url_fonte': href,
                    'data_consulta': DATA_CONSULTA
                })

            dif = abs(soma_pago_orgaos - pago_inst)
            conferencia_rows.append({
                'ano': ano,
                'instituicao': inst_name,
                'pago_instituicao': f"{pago_inst:.2f}",
                'soma_pago_orgaos': f"{soma_pago_orgaos:.2f}",
                'diferenca': f"{dif:.2f}",
                'qtd_orgaos': len(orgaos_encontrados)
            })

            print(f"    -> {len(orgaos_encontrados)} órgãos | Pago Inst: R$ {pago_inst:,.2f} | Soma Órgãos: R$ {soma_pago_orgaos:,.2f} | Dif: R$ {dif:.2f}")

    # Gravar dados/brutos/prefeitura/despesas_por_orgao.csv
    csv_orgao_path = 'dados/brutos/prefeitura/despesas_por_orgao.csv'
    fieldnames = ['ano', 'instituicao', 'orgao', 'unidade', 'empenhado', 'anulado', 'liquidado', 'pago', 'url_fonte', 'data_consulta']
    with open(csv_orgao_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(despesas_orgaos_rows)
    print(f"\nSalvo com sucesso: {csv_orgao_path} com {len(despesas_orgaos_rows)} linhas.")

    # Gravar dados/cache/prefeitura/conferencia_m2c.csv
    conf_path = 'dados/cache/prefeitura/conferencia_m2c.csv'
    with open(conf_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['ano', 'instituicao', 'pago_instituicao', 'soma_pago_orgaos', 'diferenca', 'qtd_orgaos'])
        writer.writeheader()
        writer.writerows(conferencia_rows)
    print(f"Salva conferência: {conf_path}")

    # ==============================================================
    # S2 — Tabela de órgãos e mapeamento com secretarias do site
    # ==============================================================
    print("\n=== S2 — Mapeamento Órgãos x Secretarias ===")
    sec_site = []
    if os.path.exists('dados/brutos/prefeitura/secretarias.csv'):
        with open('dados/brutos/prefeitura/secretarias.csv', encoding='utf-8') as f:
            sec_site = list(csv.DictReader(f))

    def normalizar(txt):
        if not txt:
            return ""
        txt = txt.upper().strip()
        import unicodedata
        txt = ''.join(c for c in unicodedata.normalize('NFD', txt) if unicodedata.category(c) != 'Mn')
        txt = re.sub(r'^(SECRETARIA MUNICIPAL DE|SECRETARIA MUNICIPAL DA|SECRETARIA MUNICIPAL DO|SECRETARIA DE|SECRETARIA DA|SECRETARIA DO|SEC ESP PROM DAS COMUN E DO|SECRETARIA|INSTITUTO DE|INSTITUTO MUNICIPAL DE|COMPANHIA DE|COMPANHIA)\s+', '', txt)
        return re.sub(r'[^A-Z0-9]', '', txt)

    sec_map = {}
    for s_row in sec_site:
        s_nome = s_row.get('secretaria_ou_orgao', '')
        s_norm = normalizar(s_nome)
        sec_map[s_norm] = s_row

    orgaos_unicos = sorted(set(r['orgao'] for r in despesas_orgaos_rows))
    print(f"Total de órgãos únicos identificados no portal: {len(orgaos_unicos)}")

    mapeamento = []
    url_f = 'https://www.marica.rj.gov.br/secretarias/'

    map_conhecido = {
        'SEC ESP PROM DAS COMUN E DO MINHA CASA MINHA VIDA': ('Especial de Promoção das Comunidades e do Minha Casa, Minha Vida', 'Brunna Letícia de Oliveira Tavares - Brunna Índia'),
        'SECRETARIA DE ECON SOLIDÁRIA E EMPREEND SOCIAL': ('Economia Solidária e Empreendedorismo Social', 'Matheus Silva do Amparo - Matheus Gaúcho'),
        'SECRETARIA DE ENERGIAS RENOVÁVEIS E ILUMIN PÚBLICA': ('Energias Renováveis e Iluminação Pública', 'Veronica da Silva Costa Faria'),
        'SECRETARIA DE PLANEJAMENTO, CONT. E FINANÇAS': ('Planejamento, Contabilidade e Finanças', 'Joab Santana de Carvalho'),
        'SECRETARIA DE POL. E DEFESA DIREITOS DAS MULHERES': ('Políticas e Defesa dos Direitos das Mulheres', 'Ingrid Caldas Pereira de Almeida Bastos'),
        'SECRETARIA DE POLÍTICAS PARA A TERCEIRA IDADE': ('Políticas para Terceira Idade', 'Amarildo Ribeiro da Silva'),
        'SECRETARIA DE QUALIDADE DE VIDA, BEM ESTAR SOCIAL': ('Qualidade de Vida, Bem-Estar Social e Entretenimento', 'Reinaldo da Silva Cunha'),
        'SECRETARIA DE REPR. E ARTICULAÇÃO INSTITUCIONAL': ('Representação e Articulação Institucional', 'Ivana Cristina Melo de Moura'),
        'SECRETARIA DE TURISMO, COM, IND E MERCADO INTERNO': ('Turismo, Comércio, Indústria e Mercado Interno', 'Jose Alexandre Almeida da Silva'),
        'OUVIDORIA MUNICIPAL': ('Ouvidoria Geral do Município', 'Barbara Machado da Costa'),
        'INST MUN DE INFORMAÇÃO E PESQUISA DARCY RIBEIRO': ('Instituto Municipal de Informação e  Pesquisa Darcy Ribeiro', 'Magnun de Souza Assumpção Amado'),
        'INST. DE CIÊNCIA, TECNOLOGIA E INOVAÇÃO DE MARICÁ': ('Instituto de Ciência, Tecnologia e Inovação de Maricá', 'Cláudio de Souza Gimenez'),
        'ISSM - INSTITUTO DE SEGURIDADE SOCIAL DE MARICÁ': ('Instituto de Seguro Social de Maricá', 'Priscila França de Almeida Souza'),
        'INSTITUTO DE SEGURO SOCIAL DE MARICÁ': ('Instituto de Seguro Social de Maricá', 'Priscila França de Almeida Souza'),
        'INSTITUTO DE CIÊNCIA TEC E INOV DE MARICÁ': ('Instituto de Ciência, Tecnologia e Inovação de Maricá', 'Cláudio de Souza Gimenez'),
        'FUNDO MUNICIPAL DE SAUDE': ('Saúde', 'Marcelo Costa Velho Mendes de Azevedo'),
        'FUNDAÇÃO ESTATAL DE SAÚDE DE MARICÁ - FEMAR': ('Saúde', 'Marcelo Costa Velho Mendes de Azevedo'),
        'FUNDAÇÃO ESTATAL DE SAÚDE DE MARICÁ': ('Saúde', 'Marcelo Costa Velho Mendes de Azevedo'),
        'FUNDO MUNICIPAL DE ASSISTENCIA SOCIAL DE MARICA': ('Assistência Social e Cidadania', 'Dryene Tavares Areas Silva'),
        'FUNDO MUNICIPAL DE HABITAÇÃO': ('Habitação', 'Alessandro Magno Coutinho'),
        'FUNDO MUNICIPAL DE PROTEÇÃO E CONSERVAÇÃO AMBIENTAL': ('Meio Ambiente e Sustentabilidade', 'Helter Viana Ferreira de Almeida'),
        'FUNDO ESPECIAL DA PROCURADORIA GERAL DO MUNICÍPIO DE MARICÁ': ('Procuradoria Geral do Município', 'Thiago Santos Ferreira'),
        'FUNDO SOBERANO DA EDUCAÇÃO PUBLICA MUNICIPAL DE MARICA': ('Educação', 'Professor Rodrigo Moura'),
        'AUTARQUIA MUNICIPAL DE SERVIÇOS DE OBRAS DE MARICÁ': ('Serviços de Obras de Maricá', 'Arlen Pereira'),
        'SOMAR': ('Serviços de Obras de Maricá', 'Arlen Pereira'),
        'COMPANHIA DE DESENVOLVIMENTO DE MARICÁ': ('Companhia de Desenvolvimento de Maricá', 'Júlio Urdangarin'),
        'COMPANHIA DESENVOLVIMENTO MARICA': ('Companhia de Desenvolvimento de Maricá', 'Júlio Urdangarin'),
        'COMPANHIA DE SANEAMENTO DE MARICA - SANEMAR': ('Companhia de Saneamento de Maricá', 'Márcia da Silva Ferreira'),
        'COMPANHIA DE SANEAMENTO DE MARICA S A': ('Companhia de Saneamento de Maricá', 'Márcia da Silva Ferreira'),
        'COMPANHIA MARICA ALIMENTOS': ('Companhia Maricá Alimentos', 'Marlos Costa'),
        'EMPRESA PÚBLICA DE CULTURA E TURISMO - ICTUR': ('Cultura e das Utopias', 'Sady Bianchin'),
        'EMPRESA PÚBLICA DE CULTURA E TURISMO - CTMAR': ('CTMAR – COMPANHIA DE CULTURA E TURISMO DE MARICÁ – MARÉ', 'Antonio Grassi'),
        'COMPANHIA DE CULTURA E TURISMO DE MARICÁ': ('CTMAR – COMPANHIA DE CULTURA E TURISMO DE MARICÁ – MARÉ', 'Antonio Grassi'),
        'EMPRESA PÚBLICA DE TRANSPORTES': ('Empresa Pública de Transportes', 'Celso Haddad Lopes'),
        'EMPRESA PUBLICA DE TRANSPORTE': ('Empresa Pública de Transportes', 'Celso Haddad Lopes'),
        'MARICÁ GLOBAL INVEST S.A.': ('MARICÁ GLOBAL INVEST S.A.', 'Marcelo Batista Gomes'),
        'MARICÁ GLOBAL INVEST SA': ('MARICÁ GLOBAL INVEST S.A.', 'Marcelo Batista Gomes')
    }

    nao_secretarias = {
        'CÂMARA MUNICIPAL DE MARICÁ': 'Poder Legislativo Municipal (não é secretaria do Poder Executivo)',
        'CAMARA MUNICIPAL DE MARICA': 'Poder Legislativo Municipal (não é secretaria do Poder Executivo)',
        'ENCARGOS FINANCEIROS DO MUNICÍPIO': 'Unidade orçamentária geral de dívida pública e encargos (não possui titular de secretaria)',
        'FUNDO SOBERANO DE MARICÁ': 'Fundo financeiro especial de poupança pública (não é secretaria)'
    }

    for org in orgaos_unicos:
        match_sec = ""
        match_titular = ""

        if org in nao_secretarias:
            match_sec = ""
            match_titular = ""
        elif org in map_conhecido:
            match_sec, match_titular = map_conhecido[org]
        else:
            org_norm = normalizar(org)
            if org_norm in sec_map:
                match_sec = sec_map[org_norm].get('secretaria_ou_orgao', '')
                match_titular = sec_map[org_norm].get('titular_como_aparece', '')
            else:
                for s_norm, s_row in sec_map.items():
                    if org_norm and s_norm and (org_norm in s_norm or s_norm in org_norm):
                        match_sec = s_row.get('secretaria_ou_orgao', '')
                        match_titular = s_row.get('titular_como_aparece', '')
                        break

        mapeamento.append({
            'orgao_portal': org,
            'secretaria_site': match_sec,
            'titular_declarado': match_titular,
            'url_fonte': url_f
        })

    sec_out_path = 'dados/brutos/prefeitura/orgaos_secretarias.csv'
    with open(sec_out_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['orgao_portal', 'secretaria_site', 'titular_declarado', 'url_fonte'])
        writer.writeheader()
        writer.writerows(mapeamento)
    print(f"Salvo: {sec_out_path} com {len(mapeamento)} correspondências.")

    com_match = sum(1 for r in mapeamento if r['secretaria_site'])
    sem_match = sum(1 for r in mapeamento if not r['secretaria_site'])
    print(f"Total com secretaria mapeada: {com_match}")
    print(f"Total sem secretaria mapeada: {sem_match}")

if __name__ == '__main__':
    main()
