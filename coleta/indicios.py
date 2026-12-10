"""Indicadores de fiscalização (Sprint 1) — a partir de dados já coletados, sem acesso a rede.

Princípio: isto produz INDÍCIOS A VERIFICAR, não conclusões. Cada indicador traz a regra usada,
o limite escrito antes de olhar o resultado e o link da fonte primária. Mesma régua para todos.

Saída: dados/consolidado/indicios.json
Uso:   python3 -I coleta/indicios.py
"""
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
B = RAIZ / 'dados' / 'brutos'
SAIDA = RAIZ / 'dados' / 'consolidado' / 'indicios.json'

# Decreto 12.343/2024 (vale em 2025) e Decreto 12.807/2025 (vale em 2026): art. 75, II da Lei 14.133/2021.
LIMITE_75_II = {2025: 62725.59, 2026: 65492.11}
VALOR_ATIPICO_MAX = 1e9    # acima de R$ 1 bi num único ato: fora do padrão, sai das somas e vai para esclarecimento
VALOR_ATIPICO_MIN = 1.0    # abaixo de R$ 1: valor de preenchimento, não é preço
FRACIONAMENTO_MIN_ATOS = 3
ENTIDADES_PUBLICAS = ('PREFEITURA', 'FUNDACAO ESTATAL', 'COMPANHIA DE ', 'EMPRESA PUBLICA', 'AUTARQUIA', 'CAMARA MUNICIPAL', 'ESTADO DO RIO', 'MUNICIPIO DE')
PALAVRAS_VAZIAS = set('de da do das dos a o e em para por com no na nos nas ao aos um uma que se sua seu objeto presente contratacao empresa especializada aquisicao servicos servico prestacao'.split())


def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s)) if not unicodedata.combining(c))


def chave_objeto(txt, n=5):
    toks = [t for t in re.findall(r'[a-z]{3,}', sem_acento(txt).lower()) if t not in PALAVRAS_VAZIAS]
    return ' '.join(toks[:n])


def brl(v):
    return round(float(v), 2)


def indicador_dispensas(d):
    d = d.copy()
    d['atipico'] = (d.valor > VALOR_ATIPICO_MAX) | (d.valor < VALOR_ATIPICO_MIN)
    ok = d[~d.atipico]
    d['fund'] = d.fundamento_legal.str.replace('Lei 14.133/2021, ', '', regex=False)
    ok = d[~d.atipico]
    por_fund = (ok.groupby('fund').valor.agg(['count', 'sum']).sort_values('sum', ascending=False).head(10))
    emerg = ok[ok.fund == 'Art. 75, VIII']
    por_ano = {}
    for ano, g in ok.groupby('ano'):
        por_ano[int(ano)] = {'atos': int(len(g)), 'valor': brl(g.valor.sum()),
                             'emergenciais_atos': int((g.fund == 'Art. 75, VIII').sum()),
                             'emergenciais_valor': brl(g[g.fund == 'Art. 75, VIII'].valor.sum()),
                             'inexigibilidade_atos': int(g.fund.str.startswith('Art. 74').sum()),
                             'inexigibilidade_valor': brl(g[g.fund.str.startswith('Art. 74')].valor.sum())}
    return {
        'regra': 'Contratações diretas (dispensa e inexigibilidade, Lei 14.133/2021) publicadas pela Prefeitura. Dispensa emergencial = art. 75, VIII. Atos com valor acima de R$ 1 bilhão ou abaixo de R$ 1 saem das somas e vão para "valores_atipicos" (a esclarecer; pode ser erro de digitação ou valor real).',
        'por_ano': por_ano,
        'por_fundamento': [{'fundamento': k, 'atos': int(r['count']), 'valor': brl(r['sum'])} for k, r in por_fund.iterrows()],
        'emergenciais_maiores': [{'ano': int(r.ano), 'numero': None if pd.isna(r.numero) else int(r.numero), 'orgao': r.orgao, 'valor': brl(r.valor), 'objeto': re.sub(r'\s+', ' ', str(r.objeto))[:200], 'fonte': r.url_fonte}
                                 for r in emerg.sort_values('valor', ascending=False).head(5).itertuples()],
        'valores_atipicos': [{'ano': int(r.ano), 'numero': None if pd.isna(r.numero) else int(r.numero), 'valor': brl(r.valor), 'fundamento': r.fund, 'objeto': re.sub(r'\s+', ' ', str(r.objeto))[:160], 'fonte': r.url_fonte}
                             for r in d[d.atipico & (d.valor > VALOR_ATIPICO_MAX)].itertuples()],
        'valores_zerados': int((d.valor < VALOR_ATIPICO_MIN).sum()),
        'sem_contratado': {'atos': int(d.contratado.isna().sum()), 'total': int(len(d)),
                           'nota': 'A lista de contratações diretas não informa QUEM foi contratado. Sem isso não dá para somar por fornecedor, que é o teste certo de fracionamento.'},
    }


def indicador_fracionamento(d):
    x = d[d.fundamento_legal.fillna('').str.contains('Art. 75, II') & (d.valor >= VALOR_ATIPICO_MIN)].copy()
    x['chave'] = x.objeto.map(chave_objeto)
    x = x[x.chave != '']
    achados = []
    for (orgao, ano, chave), g in x.groupby(['orgao', 'ano', 'chave']):
        lim = LIMITE_75_II.get(int(ano))
        if not lim or len(g) < FRACIONAMENTO_MIN_ATOS:
            continue
        if (g.valor < lim).all() and g.valor.sum() > lim:
            achados.append({'orgao': orgao, 'ano': int(ano), 'objeto_parecido': chave, 'atos': int(len(g)), 'soma': brl(g.valor.sum()), 'limite_art_75_II': lim,
                            'excesso': brl(g.valor.sum() - lim), 'numeros': [int(n) for n in g.numero.dropna()][:12]})
    achados.sort(key=lambda a: a['excesso'], reverse=True)
    return {
        'regra': f'Mesmo órgão, mesmo ano e objeto parecido (5 primeiras palavras relevantes), com {FRACIONAMENTO_MIN_ATOS}+ dispensas do art. 75, II, cada uma abaixo do limite e a soma acima dele. A lei manda somar objetos de mesma natureza no exercício (TCU, Licitações e Contratos). Padrão a verificar: objetos parecidos no texto nem sempre são da mesma natureza.',
        'limites': LIMITE_75_II,
        'total_grupos': len(achados),
        'maiores': achados[:10],
    }


def indicador_concentracao(c):
    c = c.copy()
    c['nome'] = c.contratado.fillna('').map(lambda s: sem_acento(s).upper())
    c['publico'] = c.nome.map(lambda s: any(t in s for t in ENTIDADES_PUBLICAS))
    c['atipico'] = c.valor_atualizado > VALOR_ATIPICO_MAX
    base = c[(c.ano >= 2025) & ~c.publico & ~c.atipico & (c.valor_atualizado > 0)]
    tot = base.valor_atualizado.sum()
    g = base.groupby('nome').valor_atualizado.agg(['count', 'sum']).sort_values('sum', ascending=False)
    shares = g['sum'] / tot
    return {
        'regra': 'Contratos assinados em 2025-2026 com valor maior que zero, sem entidades públicas e sem valor atípico. Valor é o CONTRATADO (muitas vezes plurianual), não o pago.',
        'contratos': int(len(base)), 'valor_total': brl(tot), 'fornecedores': int(len(g)),
        'participacao_top5': round(float(shares.head(5).sum()), 4), 'participacao_top10': round(float(shares.head(10).sum()), 4),
        'hhi': round(float((shares ** 2).sum() * 10000), 1),
        'top10': [{'contratado': k, 'contratos': int(r['count']), 'valor': brl(r['sum']), 'participacao': round(float(r['sum'] / tot), 4)} for k, r in g.head(10).iterrows()],
        'valores_atipicos': [{'ano': int(r.ano), 'contratado': r.contratado, 'valor': brl(r.valor_atualizado), 'objeto': re.sub(r'\s+', ' ', str(r.objeto))[:160], 'fonte': r.url_fonte}
                             for r in c[c.atipico].itertuples()],
        'aviso': 'A base não traz aditivos: valor_atualizado é igual a valor_inicial em todos os contratos, então o limite de 25% de acréscimos NÃO pôde ser testado.',
    }


FISC_TIPOS = {'Requerimento de Informação', 'Requerimento de instauração de CPI', 'Requerimento de Impeachment', 'Requerimento Audiência'}
RE_FISC = re.compile(r'convoca[çc][ãa]o d[oa]s? (secret|president|prefeit|diretor)|informa[çc][õo]es (sobre|ao|aos|relativ|acerca)|(c[óo]pia|documentos) (integral|d[oe])|presta[çc][ãa]o de contas|fiscaliza[çc][ãa]o e acompanhamento|auditoria', re.I)


def classe(r):
    if r.tipo in FISC_TIPOS:
        return 'fiscalizacao'
    if r.tipo == 'Requerimento' and RE_FISC.search(str(r.ementa)):
        return 'fiscalizacao'
    if r.tipo in ('Indicação', 'Indicação Legislativa'):
        return 'indicacao'
    if r.tipo.startswith('Moção de Aplausos') or r.tipo in ('Requerimento - Título de Cidadão Maricaense', 'Requerimento - Honra ao Mérito'):
        return 'honraria'
    if r.tipo in ('Projeto de Lei', 'Projeto de Lei complementar', 'Proposta de Emenda a Lei Orgânica', 'Projeto de Decreto Legislativo', 'Projeto de Resolução'):
        return 'projeto'
    return 'outros'


def indicador_vereadores(p, v):
    p = p[p.tipo != 'Justificativa Ausência'].copy()
    p['classe'] = p.apply(classe, axis=1)
    em_ex = dict(zip(v.nome_parlamentar, v.em_exercicio))
    linhas = []
    for nome in v.nome_parlamentar:
        g = p[p.autores.fillna('') == nome]
        linhas.append({'vereador': nome, 'em_exercicio': em_ex[nome] == 'sim', 'total': int(len(g)),
                       **{k: int((g.classe == k).sum()) for k in ('fiscalizacao', 'indicacao', 'honraria', 'projeto', 'outros')}})
    linhas.sort(key=lambda x: (-x['fiscalizacao'], -x['total']))
    tot = p.classe.value_counts().to_dict()
    fisc = p[p.classe == 'fiscalizacao']
    autores_fisc = fisc.autores.fillna('?').value_counts().to_dict()
    return {
        'regra': 'Proposições de 2025-2026 (sem justificativas de ausência), por autor. "Fiscalização" = requerimento de informação, de CPI, de impeachment, de audiência, ou requerimento que pede informações/documentos, convocação de secretário, auditoria ou fiscalização. "Indicação" = pedido de obra/serviço ao Executivo. "Honraria" = moção de aplausos, título, honra ao mérito.',
        'periodo': 'dados SICAM disponíveis: 2025 e 2026',
        'total_proposicoes': int(len(p)),
        'por_classe': {k: int(tot.get(k, 0)) for k in ('fiscalizacao', 'indicacao', 'honraria', 'projeto', 'outros')},
        'fiscalizacao_por_autor': autores_fisc,
        'vereadores_com_fiscalizacao': int(sum(1 for x in linhas if x['fiscalizacao'] > 0)),
        'vereadores_total': int(len(linhas)),
        'por_vereador': linhas,
        'itens_fiscalizacao': [{'tipo': r.tipo, 'data': r.data, 'autor': r.autores, 'ementa': re.sub(r'\s+', ' ', str(r.ementa))[:220], 'fonte': None if pd.isna(r.url_detalhes) else r.url_detalhes}
                               for r in fisc.itertuples()],
        'aviso': 'Contagem de proposições não mede qualidade nem resultado; a base não informa se CPIs e requerimentos foram aprovados ou respondidos.',
    }


# Conferências feitas à mão na fonte primária (registrar data e resultado; refazer ao mudar o dado).
VERIFICACOES = [{
    'item': 'Dispensa/inexigibilidade nº 276/2025, serviços jurídicos (art. 74, III, e)',
    'valor_na_base_lupa': 3079068168.08,
    'valor_na_fonte': 3079068168.08,
    'confere': True,
    'fonte': 'https://pncp.gov.br/api/consulta/v1/orgaos/29131075000193/compras/2025/268',
    'verificado_em': '2026-12-10',
    'leitura': 'O valor é o que a Prefeitura publicou no PNCP (estimado e homologado). Não é erro da Lupa. Falta esclarecer se é erro de digitação da Prefeitura ou o valor real.',
}]


def main():
    d = pd.read_csv(B / 'prefeitura' / 'dispensas_inexigibilidades.csv', low_memory=False)
    d = d[d.ano.isin([2025, 2026])]
    c = pd.read_csv(B / 'prefeitura' / 'contratos.csv', low_memory=False)
    p = pd.read_csv(B / 'proposicoes.csv', low_memory=False)
    v = pd.read_csv(B / 'vereadores.csv')
    saida = {
        'geradoEm': date.today().isoformat(),
        'natureza': 'INDÍCIOS A VERIFICAR NA FONTE PRIMÁRIA. Não são conclusão de irregularidade.',
        'dispensas': indicador_dispensas(d),
        'fracionamento': indicador_fracionamento(d),
        'concentracao': indicador_concentracao(c),
        'vereadores': indicador_vereadores(p, v),
        'verificacoes': VERIFICACOES,
    }
    SAIDA.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding='utf-8')
    print('INDICIOS: gravado', SAIDA.relative_to(RAIZ))


if __name__ == '__main__':
    main()
