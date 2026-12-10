"""Baixa as listas federais de empresas punidas (CEIS e CNEP) do Portal da Transparência.

Roda NO PC (o sandbox não alcança o portal). Tenta o arquivo do dia e volta até 7 dias.
Saída: dados/cache/federal/ceis.csv e cnep.csv (não versionados; recriados a cada rodada).
Fonte: https://portaldatransparencia.gov.br/download-de-dados/ceis  e  /cnep  (dados abertos)
"""
import io
import sys
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

DEST = Path(__file__).resolve().parent.parent / 'dados' / 'cache' / 'federal'
UA = 'LupaMarica/1.0 (+https://lupamarica.com/)'


def baixar(nome):
    for dias in range(8):
        dia = (date.today() - timedelta(days=dias)).strftime('%Y%m%d')
        url = f'https://portaldatransparencia.gov.br/download-de-dados/{nome}/{dia}'
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                bruto = r.read()
            with zipfile.ZipFile(io.BytesIO(bruto)) as z:
                arq = [n for n in z.namelist() if n.lower().endswith('.csv')][0]
                dados = z.read(arq)
            if len(dados) < 100_000:
                raise ValueError(f'arquivo pequeno demais ({len(dados)} bytes)')
            DEST.mkdir(parents=True, exist_ok=True)
            (DEST / f'{nome}.csv').write_bytes(dados)
            (DEST / f'{nome}.data.txt').write_text(dia, encoding='utf-8')
            print(f'{nome.upper()}: {dia}, {len(dados)} bytes')
            return True
        except Exception as e:  # dia sem arquivo (403), rede ou zip ruim: tenta o dia anterior
            ultimo = f'{type(e).__name__}: {e}'
    print(f'ERRO: {nome} indisponível nos últimos 8 dias ({ultimo})', file=sys.stderr)
    return False


if __name__ == '__main__':
    ok = [baixar(n) for n in ('ceis', 'cnep')]
    sys.exit(0 if all(ok) else 1)
