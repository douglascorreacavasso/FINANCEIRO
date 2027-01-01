# FINANCEIRO

**Candidato de desenvolvimento R2 — P01, P02 e P37.** Programa local de organização financeira educativa. Inclui os módulos IMPOSTOS e ARENA, não repositórios separados.

## Objetivos e arquitetura

- Planilha viva: livro-caixa local, categorizações, regras editáveis e revisões.
- Regras e contas: modelo versionado de transações, controles de consistência e trilha de auditoria.
- Exportação e ponte: exportação didática XLSX/JSON e validação estrutural; contraparte IMPOSTOS review-only.
- ARENA: laboratório retrospectivo em pontos fictícios, comparação sob condições comuns.
- Núcleo Python/Tkinter, SQLite, Decimal; openpyxl para interoperabilidade de planilhas.

## Uso do candidato

Em ambiente de desenvolvimento com Python e as dependências de `requirements.txt`, abrir o launcher `ABRIR-FINANCEIRO-DEMO.bat` ou executar `python -B -m financeiro --demo`. Só dados fictícios em banco temporário. Consulte os detalhes nos três READMEs de módulos.

## Evidências e limites

O inventário técnico R3 v6 registrou 200 verificações de regressão e 12 verificações de UI na suíte original R2. A publicação é uma seleção de fonte e testes, não uma instalação ou nova homologação. Não há aconselhamento financeiro, operação real, cálculo legal/fiscal, ordem, aposta ou submissão. O estado de obrigação fiscal permanece indeterminado.

A fonte original privada e suas provas permanecem preservadas. Capturas, executáveis, ZIPs, trilhas privadas e material pessoal não integram este recorte público. Nenhuma licença de redistribuição adicional foi presumida.

## R3 — saldo escritural consultivo por conta
Na planilha viva, **Saldo escritural por conta** consulta um snapshot somente leitura
da cadeia do livro-caixa. Mostra abertura (soma de lançamentos anteriores desde zero),
entradas, saídas, estornos na data registrada, movimento do mês e fechamento
escritural. Contas e totais permanecem separados por moeda; não há conversão nem
saldo bancário confirmado. Não é recomendação de decisão financeira. A cadeia de
eventos, revisão e recibo SHA-256 são verificados; alteração posterior exige nova
consulta. A operação não modifica registros e não exporta/compartilha dados. Uma
conta sem lançamentos aparece com zero escritural, não afirma inexistência de dinheiro.
O rótulo lateral distingue movimento mensal de saldo acumulado. A distribuição
pública também abre sem o ícone não incluído.
Testes: `python -m unittest discover -s tests -q`; smoke Tk oculto:
`PYTHONPATH=. python tests/smoke_book_balance_r3.py` (somente fixture).
