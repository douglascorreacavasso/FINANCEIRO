# FINANCEIRO R2 - conciliação educativa isolada

P01/P02/P37 preservados no mesmo projeto. Candidato privado, não instalado, sem publicação. Abra `ABRIR-FINANCEIRO-DEMO.bat` (Python e dependências existentes conforme requirements.txt). Apenas banco temporário e dados fictícios; nenhum banco real é aceito pelo launcher. O botão Conferir relatório fictício exige confirmação e não altera o diário.

O anterior aceitava resumo visível adulterado porque validava apenas o snapshot oculto. R2 reconcilia snapshot, valores/inteiros por moeda, revisão associada, registro/seq, hashes e cadeia nos segmentos contíguos do mês; exportação e leitura XLSX com limites de tamanho, abas, coordenadas, tipos e conteúdo exatos. Valores que excedem precisão de 15 dígitos no Excel são texto decimal. Rejeita fórmulas, metadados inconsistentes, abas/linhas/colunas ocultas, formatos numéricos incompatíveis, XML de células excedentes, ZIP inseguro.

Limites: consistência estrutural, não assinatura/autenticidade contra edição privilegiada do banco, nem cadeia global entre períodos. Sem aconselhamento financeiro, previsão, compra/venda, cálculo jurídico/fiscal, cobrança ou submissão. A ponte P02 de revisão continua indeterminada e sem regras fiscais. ARENA P37 permanece educativa. Nenhum dado real lido ou exportado.

QA: 182 regressões anteriores + 18 novas = 200 testes; P02 8 verificações UI e R2 4 verificações reais Tk ocultas; três capturas de desktop privado do próprio programa em fixture. Prova antes/depois e exemplo fictício no diretório proof. Rollback simples: abandonar candidatura, base original permanece intacta. Não substituir arquivos ou bases reais.
