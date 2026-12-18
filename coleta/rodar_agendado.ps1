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
# Esta copia so serve para coletar: comeca sempre igual ao GitHub. Uma coleta antiga que nao subiu
# e refeita agora, entao nao trava mais o robo (foi o que parou a coleta de 12/12 a 17/12).
git fetch -q origin Designer-Eleitoral 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { Log 'FALHA: git fetch'; exit 1 }
git reset -q --hard origin/Designer-Eleitoral 2>&1 | ForEach-Object { Log $_ }

# Camara, Prefeitura e noticias do site da Camara sao independentes: se uma falhar, a outra ainda publica.
$ok = 0
foreach ($alvo in 'atualizar_camara.py', 'atualizar_prefeitura.py', 'buscar_camara_noticias.py', 'baixar_sancoes_federais.py', 'cruzar_sancoes.py') {
  Log ">>> $alvo"
  & .\.venv\Scripts\python.exe -u "coleta\$alvo" *>&1 | ForEach-Object { Log $_ }
  if ($LASTEXITCODE -eq 0) { $ok++ } else { Log "FALHA: $alvo (dados anteriores mantidos)" }
}
if ($ok -eq 0) {
  Log 'FALHA: nenhuma coleta funcionou. Nada publicado.'
  git checkout -q -- dados site 2>&1 | Out-Null
  exit 1
}

# Mapa 3D (site/terreno): refaz os pontos das obras paralisadas. Opcional: se falhar, o resto publica.
$node = (Get-Command node -ErrorAction SilentlyContinue).Source
if (-not $node -and (Test-Path 'C:\Program Files\nodejs\node.exe')) { $node = 'C:\Program Files\nodejs\node.exe' }
if ($node) {
  Log '>>> terreno 3D'
  & $node coleta\terreno\montar_historia.mjs *>&1 | ForEach-Object { Log $_ }
  if ($LASTEXITCODE -ne 0) { Log 'FALHA: terreno 3D (versao anterior mantida)'; git checkout -q -- site/terreno 2>&1 | Out-Null }
} else { Log 'terreno 3D: node nao encontrado, pulado' }

git add dados site/dados.js site/terreno/places/marica-rj/story.json site/sitemap.xml site/vereador site/vereadores site/prefeitura site/obras site/promessas site/camara
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Log 'sem mudancas; nada a publicar'; exit 0 }

git -c user.name='Lupa Marica (auto)' -c user.email='lupa@local' commit -q -m ("chore(auto): coleta Camara+Prefeitura (" + (Get-Date -Format 'yyyy-MM-dd HH:mm') + ")")
# A rotina na nuvem pode ter publicado noticias durante a coleta: encaixa por cima antes de enviar.
git pull -q --rebase origin Designer-Eleitoral 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { git rebase --abort 2>&1 | Out-Null; Log 'FALHA: conflito com a nuvem; a proxima rodada refaz'; exit 1 }
git push -q origin Designer-Eleitoral 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { Log 'FALHA: git push'; exit 1 }
Log 'publicado'
