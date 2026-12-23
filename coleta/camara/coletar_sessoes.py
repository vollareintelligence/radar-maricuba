"""Atualiza o índice de sessões do SICAM sem substituir o último CSV íntegro."""
import csv
import json
import os
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = Path(os.environ.get('LUPA_CACHE_DIR', ROOT / 'dados' / 'cache'))
OUTPUT_DIR = ROOT / 'dados' / 'brutos'
PRIMEIRO_ANO = 2025
try:
    BRASILIA = ZoneInfo('America/Sao_Paulo')
except ZoneInfoNotFoundError:
    # O Windows pode não ter a base IANA no ambiente Python. Brasília usa UTC−3.
    BRASILIA = timezone(timedelta(hours=-3), 'BRT')

SICAM = 'https://marica.sicam.app'
HEADERS = {'User-Agent': 'RadarMaricuba/0.1 (coleta de dados publicos; contato: theobarros.com.br)'}
CAMPOS = (
    'id_sessao', 'data', 'hora', 'tipo', 'numero', 'presidente',
    'tem_pauta', 'tem_ata', 'tem_presenca', 'tem_votacao',
    'url_pauta', 'url_ata', 'url_presenca', 'url_votacao',
)
CAMPOS_FONTE = ('Id', 'Data', 'Tipo', 'Numero', 'Presidente', 'Arquivo', 'Pauta', 'CaminhoAta', 'Ficha', 'Votacao')


def anos_da_coleta(agora=None):
    if agora is not None and agora.utcoffset() is None:
        raise ValueError('a referência de tempo precisa ter fuso horário')
    ano = (agora.astimezone(BRASILIA) if agora is not None else datetime.now(BRASILIA)).year
    if ano < PRIMEIRO_ANO:
        raise ValueError(f'ano corrente {ano} anterior ao início da série ({PRIMEIRO_ANO})')
    return range(PRIMEIRO_ANO, ano + 1)


def id_valido(valor):
    if type(valor) is int and valor > 0:
        return valor
    if isinstance(valor, str) and valor.isascii() and valor.isdecimal() and int(valor) > 0:
        return int(valor)
    raise ValueError('ID da sessão ausente ou inválido')


def data_e_hora(raw):
    if not isinstance(raw, str):
        raise ValueError('data da sessão ausente ou inválida')
    dia, _, hora = raw.partition(' - ')
    dt = datetime.strptime(dia.strip(), '%d/%m/%Y')
    hora = hora.strip()
    if not hora:
        return dt, ''
    # O feed já publicou "1230" em uma sessão extraordinária (12:30:00).
    if len(hora) == 4 and hora.isascii() and hora.isdecimal():
        hora = hora[:2] + ':' + hora[2:]
    partes = hora.split(':')
    if len(partes) not in (2, 3) or any(
        len(p) != 2 or not p.isascii() or not p.isdecimal() for p in partes
    ):
        raise ValueError(f'hora da sessão inválida: {hora!r}')
    hh, mm, ss = map(int, partes if len(partes) == 3 else [*partes, '00'])
    dt = dt.replace(hour=hh, minute=mm, second=ss)
    return dt, dt.strftime('%H:%M:%S')


def texto(item, chave):
    valor = item.get(chave)
    if valor is None:
        return ''
    if not isinstance(valor, str):
        raise ValueError(f'campo {chave} deveria conter texto')
    return valor.strip()


def url_absoluta(url):
    return SICAM + url if url.startswith('/') else url


def linhas_do_feed(data, ano, ids_anteriores):
    if not isinstance(data, dict) or not isinstance(data.get('Lista'), list):
        raise ValueError('resposta do SICAM sem uma lista de sessões válida')
    if 'Total' in data and (type(data['Total']) is not int or data['Total'] != len(data['Lista'])):
        raise ValueError('total do SICAM não confere com a lista de sessões')
    sessoes = {}
    for pos, item in enumerate(data['Lista'], 1):
        try:
            if not isinstance(item, dict):
                raise ValueError('registro não é um objeto')
            id_sessao = id_valido(item.get('Id'))
            dt, hora = data_e_hora(item.get('Data'))
            if dt.year != ano:
                raise ValueError(f'data de {dt.year} na resposta para {ano}')
            if id_sessao in sessoes:
                raise ValueError(f'ID {id_sessao} repetido')

            pauta = texto(item, 'Arquivo') or texto(item, 'Pauta')
            ata = texto(item, 'CaminhoAta')
            ficha = texto(item, 'Ficha')
            tem_votacao = bool(texto(item, 'Votacao'))
            sessoes[id_sessao] = dt, {
                'id_sessao': id_sessao,
                'data': dt.strftime('%d/%m/%Y'),
                'hora': hora,
                'tipo': texto(item, 'Tipo'),
                'numero': item.get('Numero', ''),
                'presidente': texto(item, 'Presidente'),
                'tem_pauta': 'sim' if pauta else 'não',
                'tem_ata': 'sim' if ata else 'não',
                'tem_presenca': 'sim' if ficha else 'não',
                'tem_votacao': 'sim' if tem_votacao else 'não',
                'url_pauta': url_absoluta(pauta),
                'url_ata': ata,
                'url_presenca': url_absoluta(ficha),
                'url_votacao': f'{SICAM}/areapublica/?votacao/{id_sessao}' if tem_votacao else '',
            }
        except ValueError as exc:
            raise ValueError(f'registro {pos}: {exc}') from exc

    ausentes = ids_anteriores - sessoes.keys()
    if ausentes:
        exemplos = ', '.join(map(str, sorted(ausentes)[:5]))
        raise ValueError(f'{len(ausentes)} sessão(ões) do CSV anterior ausente(s) (IDs: {exemplos})')
    return sessoes


def gravar_atomicamente(caminho, escrever):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=caminho.parent, prefix=f'.{caminho.name}.', suffix='.tmp',
            mode='w', encoding='utf-8', newline='', delete=False,
        ) as arquivo:
            temporario = Path(arquivo.name)
            escrever(arquivo)
        # Fechar antes de substituir também evita um bloqueio de arquivo no Windows.
        os.replace(temporario, caminho)
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)


def carregar_ano(ano, ids_anteriores):
    cache = CACHE_DIR / f'pautas_{ano}.json'
    if cache.exists() and 0 <= time.time() - cache.stat().st_mtime < 6 * 3600:
        try:
            return linhas_do_feed(json.loads(cache.read_text(encoding='utf-8')), ano, ids_anteriores)
        except (ValueError, OSError) as exc:
            print(f'Ano {ano}: cache recusado ({exc}); consultando a fonte.')

    url = f'{SICAM}/integracao/?Pautas/{ano}/Json'
    print(f'Ano {ano}: consultando {url}', flush=True)
    pedido = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(pedido, timeout=20) as resposta:
        data = json.load(resposta)
    sessoes = linhas_do_feed(data, ano, ids_anteriores)
    cache_validado = {
        'Lista': [{chave: item.get(chave) for chave in CAMPOS_FONTE} for item in data['Lista']],
        'Total': len(sessoes),
    }
    gravar_atomicamente(cache, lambda f: json.dump(cache_validado, f, ensure_ascii=False, indent=2))
    time.sleep(2.5)
    return sessoes


def ler_historico(caminho):
    historico = {}
    if caminho.exists():
        with caminho.open(encoding='utf-8', newline='') as arquivo:
            leitor = csv.DictReader(arquivo)
            if not {'id_sessao', 'data'}.issubset(leitor.fieldnames or ()):
                raise ValueError('CSV anterior sem as colunas id_sessao e data')
            for linha in leitor:
                id_sessao = id_valido(linha['id_sessao'])
                ano = datetime.strptime(linha['data'] or '', '%d/%m/%Y').year
                historico.setdefault(ano, set()).add(id_sessao)
    return historico


def escrever_csv(arquivo, sessoes):
    writer = csv.DictWriter(arquivo, fieldnames=CAMPOS)
    writer.writeheader()
    writer.writerows(linha for _, linha in sessoes)


def main(agora=None):
    destino = OUTPUT_DIR / 'sessoes.csv'
    etapa = 'leitura do CSV anterior'
    try:
        historico = ler_historico(destino)
        anos = anos_da_coleta(agora)
        if set(historico).difference(anos):
            raise ValueError('CSV anterior contém ano fora do intervalo da coleta')
        sessoes = {}
        for ano in anos:
            etapa = f'consulta de {ano}'
            lote = carregar_ano(ano, historico.get(ano, set()))
            repetidos = sessoes.keys() & lote.keys()
            if repetidos:
                raise ValueError(f'ID {min(repetidos)} repetido em anos diferentes')
            sessoes.update(lote)
            print(f'Ano {ano}: {len(lote)} sessões válidas.')
        ordem = sorted(sessoes.values(), key=lambda s: (s[0], s[1]['id_sessao']))
        etapa = 'salvamento do CSV'
        gravar_atomicamente(destino, lambda f: escrever_csv(f, ordem))
    except (OSError, ValueError, csv.Error) as exc:
        print(f'ERRO na {etapa}: {exc}. O CSV anterior não foi substituído.', file=sys.stderr)
        return 1

    print(f'Salvo {len(sessoes)} sessões em {destino}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
