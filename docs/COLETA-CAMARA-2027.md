# Sessões da Câmara e orçamento inicial de 2027

## Como o coletor trata a virada

O índice consulta o SICAM desde 2025 até o ano corrente em Brasília. Uma lista vazia é aceita para um ano que ainda não tinha sessões salvas. Ausência do campo Lista, IDs repetidos, dados incompletos e erros de consulta interrompem a etapa. Se a fonte deixar de devolver um ID que já estava no CSV, a coleta para antes da substituição. Verifique a fonte antes de aceitar uma retirada histórica; não apague o CSV para forçar a atualização.

O CSV só é substituído após a validação de todos os anos. Os relatórios de presença e votação continuam vinculados ao **ID da sessão**, inclusive quando existem duas no mesmo dia. O índice interpreta a hora compacta do SICAM (por exemplo, 1230 como 12:30:00). A mudança não altera a agenda de execução.

Teste offline, a partir da raiz:

    python -B -m unittest discover -s coleta/tests -v

## Recuperação dos registros de 15/12/2026

A lista anual do SICAM continha os IDs 511 e 512, ausentes no snapshot anterior do Lupa. Os [relatórios da sessão ordinária](https://marica.sicam.app/areapublica/votacao/511) e da [sessão extraordinária](https://marica.sicam.app/areapublica/votacao/512) confirmam 17 presenças registradas em cada sessão. Foram adicionados dois registros de sessão, 34 presenças, nove resultados de votação e 153 votos nominais, sem alterar as linhas históricas. O processo 3164/2026 aparece nas duas sessões, em primeiro e segundo turnos, respectivamente. O identificador do item é o mesmo, mas os registros são distintos pelo ID da sessão.

Os documentos legislativos e as sessões têm datas de cobertura próprias. Recuperar as sessões de 15/12 não significa que as proposições protocoladas ou as despesas também foram atualizadas.

## Orçamento inicial

O cartão em **Prefeitura → Orçamento inicial de 2027** cita a [Lei municipal nº 3.832/2026, arts. 2º, 5º e 7º](https://www.marica.rj.gov.br/wp-content/uploads/2026/12/DOM_EXT_022_18-12-2026__.pdf#page=3). A receita é estimada. A despesa fixada e os valores por função são dotações iniciais da LOA, não pagamentos. O cartão não é somado ao Gastômetro.
