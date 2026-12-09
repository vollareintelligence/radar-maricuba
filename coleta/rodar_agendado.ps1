# Coleta agendada da Camara (Lupa Marica). Roda no PC do Theo via Agendador de Tarefas.
# Fluxo: atualiza codigo -> coleta -> gate de qualidade -> commit -> push (o push dispara o deploy).
# Se a coleta falhar, nada e publicado e o log fica em logs\.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Force -Path logs | Out-Null
$log = Join-Path $root ("logs\coleta_" + (Get-Date -Format 'yyyy-MM-dd_HHmm') + ".txt")
function Log($m) { "$(Get-Date -Format 'HH:mm:ss') $m" | Tee-Object -FilePath $log -Append }

Log 'inicio'
git checkout -q -- dados site 2>&1 | Out-Null
git checkout -q Designer-Eleitoral 2>&1 | Out-Null
git pull -q --ff-only origin Designer-Eleitoral 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { Log 'FALHA: git pull'; exit 1 }

& .\.venv\Scripts\python.exe -u coleta\atualizar_camara.py *>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) {
  Log 'FALHA: coleta ou qualidade. Nada publicado.'
  git checkout -q -- dados site 2>&1 | Out-Null
  exit 1
}

git add dados site/dados.js
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Log 'sem mudancas; nada a publicar'; exit 0 }

git -c user.name='Lupa Marica (auto)' -c user.email='lupa@local' commit -q -m ("chore(auto): coleta Camara (" + (Get-Date -Format 'yyyy-MM-dd HH:mm') + ")")
git push -q origin Designer-Eleitoral 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { Log 'FALHA: git push'; exit 1 }
Log 'publicado'
