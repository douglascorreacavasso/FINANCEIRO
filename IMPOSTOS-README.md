# P02 — IMPOSTOS | complemento documental FINANCEIRO

**Review-only, não é programa fiscal, declaração ou recomendação jurídica.** Quinta vista na cópia candidata FINANCEIRO, sem acessar o ledger do usuário. O contrato `financeiro.impostos.bridge.v0` original permanece intacto (status indeterminado, origem legal não verificada, submission false). O módulo P02 acrescenta somente validação estrutural de fixtures, sem cálculo, alíquota, obrigação, isenção ou parecer fiscal.

## Caderno R3, P02 173–180
- Painel anual e documentos/regras: fixture com ano-base 2029, exercício 2030 e corte temporal. A relação ano/exercício é convenção **didática fictícia**, não regra legal. Limites e datas verificadas, sem inferir regime fiscal.
- Proveniência e versões: IDs sintéticos, hashes e vínculo fato-documento, revisão documental, vigência e disponibilidade temporal fictícias. Detecta versões duplicadas, lacuna de sequência, conflito entre regras ativas e publicação posterior ao corte.
- Integração FINANCEIRO: usa função SHA canônica nativa e shape de `financeiro.export.v1`. Teste compara exatamente `Ledger.export_preview` de ledger temporário vazio. Apenas export vazio aceito: se contém linhas, valores, resumo, revisões ou legal_rules, recusa mesmo se SHA válido. Evita duplicatas de documento/fato/periodo/origem; nenhum lançamento real é importado nem somado.
- Revisão humana: ausências e conflitos explícitos. Mesmo caso estruturalmente consistente continua `status: indeterminado`, `official_rule_verified: false`, `obligation_determined: false`, `exemption_determined: false`, `legal_calculation: false`, `submission: false`. Campos e URLs reais, credenciais, valores, CPF e regra supostamente oficial verificada são negados; código de erro sem conteúdo privado.
- Obrigatoriedade/isenção legal, legislação oficial, RAG/citações, extração OCR/PDF, campos para declarar/copy-paste, envio a autoridade, mobile e PROFDIGITAL: **não implementados**. Nenhuma lei ou alíquota presumida. Revisão real requer fontes oficiais vigentes e profissional qualificado.
- PREGÃO é laboratório financeiro/contábil e risco, NexSQL é consulta técnica; nenhum é reimplementado. FINANCEIRO já tinha `CONTRATO-IMPOSTOS.json`, sua ponte exportadora, regras históricas e ARENA. Este complemento não modifica os quatro modos anteriores, ledger, contratos ou motores; o quinto painel usa apenas fixture.

## API
`fixture(case)`, `empty_preview(month)`, `native_empty_receipt(export, year_base)`, `inspect(fixture)`, `export_review(fixture, destination)`. Entradas em memória, schema fechado, sem leitura de caminho arbitrário ou rede. Export JSON exclusivo, com fonte e SHA, somente relatório de revisão estrutural, nunca documento oficial. Não usar em declaração.

## Evidência
- 24/24 unitários novos, 158/158 regressões (148 FINANCEIRO +10 ARENA), 182 total.
- 8/8 painel Tk oculto, ledger temporário, stub que gera erro em qualquer tentativa de acesso enquanto P02 ativo, retorno ARENA/Planilha preservado.
- Quatro relatórios fictícios em `provas/P02`. Hash manifesto incremental liga preimage ARENA e overlay P02. Nenhum programa instalado/alterado nem dados reais utilizados.
