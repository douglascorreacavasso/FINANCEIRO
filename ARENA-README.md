# ARENA P37 — laboratório virtual integrado ao FINANCEIRO

A identidade do caderno R3 é uma capacidade do FINANCEIRO, não um programa à parte. O botão ARENA foi acrescentado à mesa nativa; Planilha viva, Regras & contas e Exportação & ponte permanecem disponíveis. Nenhuma instalação ou dependência nova.

## Uso
No FINANCEIRO, abrir ARENA; selecionar Rotina fictícia, Picos de tarefas ou Revisão de registros; definir créditos didáticos inteiros (pontos, 1–1000), corte retrospectivo (etapa, 1–64) e agentes de regras fixas. Comparar retrospectiva mostra tarefas atendidas, créditos usados/restantes, demanda não atendida, eventos com versão e disponibilidade, e SHA-256 das mesmas condições. Rolagem exibe todos os eventos. Estado inválido não substitui o último resultado válido.

A simulação congela a versão disponível no corte e repassa exatamente o mesmo conjunto a cada agente. É retrospectiva de uma história artificial revisada, não previsão sobre acontecimentos futuros. A saída não atribui “melhor estratégia”, retorno monetário, ordem, recomendação, prêmio ou aposta. Nenhum agente aprende ou se conecta a plataformas. As três regras são apenas exemplos transparentes de distribuição de pontos por tarefas didáticas.

## Separação
- ARENA é P37 dentro do FINANCEIRO: comparação sob condições comuns.
- ACASO (P42) investiga hipóteses exploratórias e controles de falsos positivos; SINERGIA (P26) trata desenho fatorial/interações; ARGOS testa mundos/cenários de outros módulos. Nenhum deles é duplicado ou chamado pelo ARENA.
- ECONOMISTA analisa séries/revisões declaradas em seu próprio escopo; aqui nenhum dado real, API, arquivo de usuário, cotação ou ledger é utilizado. FRED / CVM na nota de pesquisa R15 são somente referentes conceituais de corte e revisão, não conectores. Os dados de ensaio são inteiramente originais/sintéticos.
- A entrada normal do FINANCEIRO mantém o comportamento anterior; a vista ARENA é isolada do objeto livro-caixa. O teste nativo substitui o livro-caixa por um objeto-sentinela que rejeita qualquer acesso.

## Código e prova
financeiro/arena.py (núcleo puro), financeiro/arena_ui.py (interface Tk), alteração mínima de financeiro/ui.py (botão/rota), tests/test_arena.py (testes) e tests/capture_arena_hidden.py (captura própria). A UI anterior está preservada em provas/ARENA-ui-before.py.bak; os demais módulos e manifesto anteriores não foram alterados.

Provas: 120 combinações de cenários/cortes/orçamentos, 360 avaliações de agentes, oráculo independente pequeno, testes de contratos/versões, rejeição de entradas, restauração da vista anterior e integridade da fixture. Captura real P37-ARENA-SMOKE.png, desktop Windows privado, somente HWND da janela criada, nenhuma captura do desktop ativo.

A entrega é um laboratório educativo funcional em cenário sintético; sem dados privados, sincronização, rede, treino, integração externa, investimento, aposta, cálculo tributário, dinheiro real ou recomendação. Não é prova de capacidade em cenários reais.

