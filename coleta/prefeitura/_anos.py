"""Anos e mês correntes para os coletores da Prefeitura (nada de ano fixo no código)."""
import datetime as _dt

_hoje = _dt.date.today()
ANO_ATUAL = _hoje.year
MES_ATUAL = _hoje.month
ANOS = [str(ANO_ATUAL), str(ANO_ATUAL - 1)]
