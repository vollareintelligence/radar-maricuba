# Indícios de fiscalização — Sprint 1 (para revisão, não publicado)

Gerado por `coleta/indicios.py` → `dados/consolidado/indicios.json`. Posição: **indícios a verificar na fonte primária, não conclusão de irregularidade.** Mesma régua para Executivo e Legislativo; limites escritos antes de olhar o resultado.

## 1. Quem fiscaliza na Câmara (2025–2026)
- 6.887 proposições (sem justificativas de ausência): **23 fiscalizatórias (0,3%)**, 5.302 indicações (77%), 801 honrarias, 581 projetos.
- Só **4 dos 33** vereadores apresentaram alguma: Netuno 16, Chiquinho 4, Kelly Bernardos 2, Igor Corrêa 1. Os outros 29 têm zero.
- Inclui 4 pedidos de CPI (Chiquinho 1, Netuno 3) e 1 de impeachment (Netuno). O pedido do Igor Corrêa fiscaliza a própria Mesa da Câmara.
- Limites: a base não diz se CPIs foram instaladas nem se requerimentos foram respondidos; fiscalização por discurso, voto ou comissão não aparece em proposição.

## 2. Contratação direta (dispensa e inexigibilidade, PNCP/Prefeitura)
- 2025: 289 atos, R$ 392 mi. 2026 (até 09/12): 511 atos, R$ 1,18 bi. Atenção: 2025 pode estar incompleto na base.
- **Emergenciais (art. 75, VIII): 8 atos/R$ 334 mi em 2025; 37 atos/R$ 121 mi em 2026.** Maior: contratação emergencial de OS para saúde, R$ 280,7 mi (2025).
- Maior fundamento por valor: art. 75, IX, R$ 554 mi em 42 atos, vários por adesão a ata de registro de preços de consórcios. Enquadramento a conferir com jurídico; não afirmo irregularidade.
- **Verificado na fonte (PNCP):** inexigibilidade nº 276/2025, serviços jurídicos, **R$ 3.079.068.168,08**. O valor é o publicado pela Prefeitura (estimado e homologado). Falta esclarecer se é erro de digitação ou valor real.
- A lista **não informa quem foi contratado** (0 de 828 atos). Impede o teste certo de fracionamento por fornecedor.

## 3. Fracionamento (art. 75, II)
- Teste conservador (mesmo órgão, ano e objeto parecido, 3+ atos abaixo do limite somando acima dele): **0 grupos**. Com regra mais frouxa (3 palavras), 1 grupo: 3 dispensas de uniformes em 2026, soma R$ 106 mil, R$ 40,6 mil acima do limite. **Não há sinal robusto**, e o método é limitado pela falta do contratado.

## 4. Concentração de fornecedores (contratos 2025–2026, sem entes públicos)
- 1.819 contratos, R$ 7,85 bi contratados (valor contratado, **não pago**), 1.132 fornecedores. Top 5 = 32%, top 10 = 44%, HHI 279 (baixo).
- Maiores: CEMPES (8,1%), Instituto Jurídico P. e Cidadania e Saúde (7,2%), Fundação Educacional Severino Sombra (6,1%), Consórcio Saneando Maricá (6,0%). Um pedido de CPI de 2026 (Chiquinho, PL) tem a CEMPES como alvo.
- Limite: a base não traz aditivos (valor atualizado = valor inicial em todos). **O teste de 25% de acréscimo não pôde ser feito.**

## Próximos passos sugeridos
1. Cruzar contratados com CEIS/CNEP (base federal) — Sprint 2.
2. Pedir pela LAI: nome dos contratados das dispensas e os aditivos.
3. Esclarecer o valor de R$ 3,08 bi com a Prefeitura antes de qualquer publicação.
4. Decidir linguagem e formato no site (indício + metodologia + canal de resposta).

## Sprint 2 — Contratados × listas federais de punidas (CEIS/CNEP, de 09/12/2026)
- 1.345 CNPJs contratados pela Prefeitura; **85 constam em alguma lista**. A maioria é impedimento ou suspensão aplicado por outros entes (em regra não vincula Maricá): 19 "alertas de outros entes", só informativos.
- **5 indícios fortes** (contrato com início de vigência dentro de sanção que, pela regra, vale para Maricá: declaração de inidoneidade, que alcança todos os entes): Monsaras (BA, 2 contratos, R$ 347 mil, 2024), Comodoro (BA, 1 contrato, R$ 26,6 mil, 2026), Vedasul (SC, R$ 6,6 mil, 2025), Soul (AM, R$ 779, 2026), Márcia Adriana de Sousa Supr. de Informática (Justiça Federal/SE, R$ 2.100, 2026). Soma de R$ 383 mil contratados.
- **Leitura honesta:** valores pequenos, e o início da vigência do contrato não é necessariamente a data da assinatura. Pode não haver irregularidade (consulta prévia pode ter ocorrido, sanção pode ter sido registrada depois). O passo seguinte é o pedido LAI (`docs/lai/pedido-001-contratacoes.md`), não publicação.
- Só CNPJ; CPF fica fora (LGPD). A rotina baixa as listas no PC a cada rodada (`baixar_sancoes_federais.py`) e refaz o cruzamento (`cruzar_sancoes.py`).
