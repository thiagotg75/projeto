# Arquitetura e decisões

## Fronteiras

O módulo `domain` não conhece HTTP nem SQLite. O módulo `db` valida e persiste observações. A fábrica `create_app` recebe um caminho de banco, permitindo executar a mesma aplicação com bancos temporários em testes. A interface consome exclusivamente a API da aplicação.

O fluxo de leitura não faz chamadas ao Banco Central. Isso desacopla a disponibilidade da demonstração da fonte e torna os cálculos reproduzíveis com os snapshots do commit.

## Por que Flask, SQLite e JavaScript nativo?

**Flask:** contratos HTTP explícitos, testes sem servidor e dependência pequena. As regras financeiras ficam fora dos handlers. As duas dependências diretas são Flask e Waitress.

**SQLite:** implantação simples e transações reais para um produto pessoal. O modo WAL permite leitores enquanto há gravação. Cada contexto encerra a conexão, inclusive em falhas. O banco pode ser reconstruído a partir dos dados versionados; análises salvas pertencem ao arquivo local. Uma infraestrutura com várias réplicas exige outra estratégia de persistência.

**JavaScript nativo e SVG:** a complexidade das telas atuais não exige uma framework. Evita build e CDN, permitindo entender o fluxo inteiro pelo código. O frontend não tem verificação estática de tipos; uma migração para TypeScript se torna útil quando contratos, equipe ou número de telas aumentarem.

Não há cache distribuído, fila ou modelo de IA. Esses componentes não resolveriam uma necessidade medida desta versão.

## Ingestão e integridade

1. O comando de coleta consulta três séries pré-definidas por HTTPS, com timeout e até três tentativas.
2. Datas são normalizadas para ISO e ordenadas; datas repetidas e números não finitos são rejeitados.
3. IPCA deve ter meses consecutivos. Selic e câmbio devem ter valores positivos. Isso valida a estrutura, sem prometer detectar todos os possíveis erros econômicos da fonte.
4. O manifesto guarda URL, instante UTC, cobertura, contagem e hash dos bytes originais.
5. A inicialização verifica os três arquivos antes de alterar observações no banco.
6. Séries cujo hash mudou são substituídas dentro de uma única transação. Hash igual não gera inserções duplicadas.

O manifesto não é uma âncora criptográfica externa: modificar arquivo e manifesto juntos passa pela verificação. Revisão de código e histórico Git continuam necessários.

A publicação dos snapshots pelo CLI não é uma troca atômica de diretório. Não execute coleta e inicialização em paralelo; para operação contínua, publique versões imutáveis e altere um ponteiro de versão atomicamente.

## Modelagem

```sql
observations(series TEXT, date TEXT, value REAL, PRIMARY KEY(series, date))
ingestion(series TEXT PRIMARY KEY, source_url TEXT, fetched_at TEXT, sha256 TEXT, count INTEGER)
investigations(id INTEGER PRIMARY KEY, title TEXT, period INTEGER, created_at TEXT)
```

Observações originais são armazenadas como `REAL`; os cálculos compostos convertem os valores publicados para `Decimal` pela representação decimal. A precisão de entrada acompanha os valores publicados pelo SGS. O arredondamento para moeda acontece na saída, com `ROUND_HALF_UP`.

Análises salvas guardam a janela, não uma cópia dos dados ou o commit do snapshot. Se a base for atualizada, a mesma janela passará a terminar no novo mês final. Para pesquisas imutáveis, a próxima evolução é guardar data inicial, data final e identificador do dataset.

## API e frontend

Rotas de leitura usam catálogo fixo e SQL parametrizado. A entrada JSON é validada em tipo, intervalo e tamanho. Não há parâmetros que permitam escolher URLs externas para o servidor consultar.

O navegador exibe títulos salvos com `textContent`. O conteúdo textual montado por templates passa por escape HTML. A CSP restringe scripts, estilos e conexões ao próprio domínio; scripts de CDN e handlers inline não são usados.

Requisições de recorte e exploração têm contadores de sequência: respostas de seleções antigas são descartadas. Navegação usa hash, preservando links diretos sem configuração de rewrite. Filtros não recarregam a página inteira.

Os gráficos têm rótulos e pontos focáveis por teclado. O conteúdo tabular oferece uma forma adicional de consultar os valores. Isso não equivale a uma certificação de acessibilidade: contraste, leitores de tela e dispositivos reais ainda precisam de auditoria dedicada.

## Limites de operação

O módulo `investments` calcula projeções independentes dos snapshots: taxa efetiva constante fornecida pelo usuário, aporte no fim do mês e juros reinvestidos. A rota é `/api/investments/simulate`; as tabelas mensal e anual são agregações do mesmo saldo decimal, sem cálculos financeiros duplicados no frontend. Taxas equivalentes são calculadas por potência, não divisão. Anos incompletos são identificados. Resultados são brutos e não incorporam tributação ou regras de produtos específicos. Há limite de saldo projetado de R$ 1 trilhão para preservar a representação monetária na API e no navegador.

- Produto pessoal; não existe isolamento entre usuários.
- Verificação de Origin ajuda o navegador, mas um cliente HTTP pode omitir o cabeçalho.
- Não há autenticação, rate limiting distribuído, telemetria ou backup automatizado.
- Não há suíte E2E de navegador configurada no CI; a verificação de UI foi feita no ambiente de desenvolvimento.
- Docker é configuração de entrega, ainda sem build validado neste ambiente.
- Não foram medidos throughput, disponibilidade, desempenho sob concorrência nem custo em produção.

As próximas mudanças devem responder a uma necessidade concreta: publicar uma demo protegida, tornar pesquisas imutáveis, automatizar ingestão com versionamento ou suportar usuários independentes.
