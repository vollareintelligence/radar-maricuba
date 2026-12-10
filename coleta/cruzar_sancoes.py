"""Cruza os CNPJs contratados pela Prefeitura com as listas federais de punidas (CEIS e CNEP).

Resultado = INDÍCIO A VERIFICAR, não irregularidade. Motivos:
  - o alcance da sanção varia: inidoneidade vale para todos os entes; impedimento/suspensão
    valem, em regra, só para o ente que sancionou (Lei 14.133, art. 156);
  - multa (CNEP) não impede de contratar;
  - o cadastro federal pode ter atraso.
Só CNPJ (pessoa jurídica). CPF fica de fora de propósito (LGPD).

Entrada: dados/brutos/prefeitura/contratos.csv e dados/cache/federal/{ceis,cnep}.csv
Saída:   dados/consolidado/sancoes_cruzamento.json
Uso:     python3 -I coleta/cruzar_sancoes.py
"""
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
FED = RAIZ / 'dados' / 'cache' / 'federal'
SAIDA = RAIZ / 'dados' / 'consolidado' / 'sancoes_cruzamento.json'
IMPEDITIVAS = ('inidoneidade', 'impedimento', 'suspens', 'proibi')  # categorias que podem impedir contratar


def so_digitos(s):
    return re.sub(r'\D', '', str(s or ''))


def dt(s):
    try:
        return datetime.strptime(str(s).strip(), '%d/%m/%Y').date()
    except ValueError:
        return None


def alcance(cat, orgao):
    """Devolve (texto, vincula_marica). Lei 14.133, art. 156: inidoneidade vale para todos os entes;
    impedimento vale no ente que sancionou. Aqui só 'sim' quando a regra é clara; o resto é 'a verificar'."""
    c, o = cat.lower(), str(orgao).lower()
    if 'inidoneidade' in c:
        return 'todos os entes (inidoneidade)', 'sim'
    if 'impedimento' in c or 'suspens' in c or 'proibi' in c:
        if 'maric' in o:
            return 'sancionada pelo próprio município', 'sim'
        return 'em regra vale só para o ente que sancionou; não vincula Maricá (conferir com o jurídico)', 'em regra não'
    return 'não impede contratar (ex.: multa)', 'não'


def carregar():
    partes = []
    for nome in ('ceis', 'cnep'):
        d = pd.read_csv(FED / f'{nome}.csv', sep=';', encoding='latin-1', dtype=str)
        d['cnpj'] = d['CPF OU CNPJ DO SANCIONADO'].map(so_digitos)
        partes.append(d[d.cnpj.str.len() == 14])
    return pd.concat(partes, ignore_index=True)


def main():
    if not (FED / 'ceis.csv').exists() or not (FED / 'cnep.csv').exists():
        print('ERRO: rode antes coleta/baixar_sancoes_federais.py', file=sys.stderr)
        sys.exit(1)
    s = carregar()
    c = pd.read_csv(RAIZ / 'dados' / 'brutos' / 'prefeitura' / 'contratos.csv', low_memory=False)
    c['cnpj'] = c.cpf_cnpj_como_exibido.map(so_digitos)
    c = c[c.cnpj.str.len() == 14].copy()
    c['ini'] = c.vigencia_inicio.map(dt)
    achados = []
    for cnpj, g in c.groupby('cnpj'):
        ss = s[s.cnpj == cnpj]
        if ss.empty:
            continue
        sancoes = []
        for r in ss.itertuples():
            cat = ss.loc[r.Index, 'CATEGORIA DA SANÇÃO']
            ini, fim = dt(ss.loc[r.Index, 'DATA INÍCIO SANÇÃO']), dt(ss.loc[r.Index, 'DATA FINAL SANÇÃO'])
            imped = any(t in str(cat).lower() for t in IMPEDITIVAS)
            contratos_na_vigencia = [
                {'ano': int(x.ano), 'numero': x.numero, 'valor': 0.0 if pd.isna(x.valor_atualizado) else float(x.valor_atualizado)}
                for x in g.itertuples()
                if imped and ini and x.ini and ini <= x.ini and (fim is None or x.ini <= fim)]
            texto, vincula = alcance(str(cat), ss.loc[r.Index, 'ÓRGÃO SANCIONADOR'])
            sancoes.append({'cadastro': ss.loc[r.Index, 'CADASTRO'], 'categoria': None if pd.isna(cat) else cat, 'alcance': texto, 'vincula_marica': vincula,
                            'inicio': None if pd.isna(ss.loc[r.Index, 'DATA INÍCIO SANÇÃO']) else ss.loc[r.Index, 'DATA INÍCIO SANÇÃO'], 'fim': None if pd.isna(ss.loc[r.Index, 'DATA FINAL SANÇÃO']) else ss.loc[r.Index, 'DATA FINAL SANÇÃO'],
                            'orgao_sancionador': None if pd.isna(ss.loc[r.Index, 'ÓRGÃO SANCIONADOR']) else ss.loc[r.Index, 'ÓRGÃO SANCIONADOR'], 'esfera': None if pd.isna(ss.loc[r.Index, 'ESFERA ÓRGÃO SANCIONADOR']) else ss.loc[r.Index, 'ESFERA ÓRGÃO SANCIONADOR'], 'uf': None if pd.isna(ss.loc[r.Index, 'UF ÓRGÃO SANCIONADOR']) else ss.loc[r.Index, 'UF ÓRGÃO SANCIONADOR'],
                            'contratos_assinados_durante_a_sancao': contratos_na_vigencia})
        achados.append({'cnpj': cnpj, 'contratado': None if pd.isna(g.contratado.iloc[0]) else g.contratado.iloc[0], 'contratos': int(len(g)), 'valor_contratado': float(g.valor_atualizado.fillna(0).sum()),
                        'sancoes': sancoes,
                        'indicio_forte': any(x['contratos_assinados_durante_a_sancao'] and x['vincula_marica'] == 'sim' for x in sancoes),
                        'alerta_outros_entes': any(x['contratos_assinados_durante_a_sancao'] and x['vincula_marica'] != 'sim' for x in sancoes),
                        'fonte': f'https://portaldatransparencia.gov.br/sancoes/consulta?cpfCnpj={cnpj}'})
    achados.sort(key=lambda a: (not a['indicio_forte'], not a['alerta_outros_entes'], -a['valor_contratado']))
    saida = {
        'geradoEm': date.today().isoformat(),
        'natureza': 'INDÍCIOS A VERIFICAR NA FONTE PRIMÁRIA. Estar na lista não prova irregularidade: o alcance da sanção varia.',
        'listas_federais_em': {n: (FED / f'{n}.data.txt').read_text(encoding='utf-8') if (FED / f'{n}.data.txt').exists() else None for n in ('ceis', 'cnep')},
        'cnpjs_contratados': int(c.cnpj.nunique()),
        'cnpjs_em_alguma_lista': len(achados),
        'indicios_fortes': sum(a['indicio_forte'] for a in achados),
        'alertas_outros_entes': sum(a['alerta_outros_entes'] and not a['indicio_forte'] for a in achados),
        'regra': 'CNPJ contratado em contratos.csv que consta no CEIS/CNEP. "Indício forte" = o contrato começou dentro do período de uma sanção que, pela regra, vale para Maricá (inidoneidade, que vale para todos os entes, ou sanção aplicada pelo próprio município). "Alerta outros entes" = impedimento/suspensão aplicado por outro ente, que em regra não vincula Maricá; fica como informação.',
        'achados': achados,
    }
    SAIDA.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"SANCOES: {saida['cnpjs_contratados']} CNPJs contratados; {len(achados)} em alguma lista; {saida['indicios_fortes']} indícios fortes; {saida['alertas_outros_entes']} alertas de outros entes")


if __name__ == '__main__':
    main()
