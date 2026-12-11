<div align="center">

# vértice.

**A economia brasileira, em perspectiva.**

Um produto full stack de inteligência econômica: dados públicos oficiais, análise reproduzível e uma interface feita para explorar.

Python · Flask · SQLite · JavaScript · SVG · Docker · GitHub Actions

![Visão geral do Vértice com indicadores oficiais e gráfico de juros e inflação](docs/preview.png)

</div>

## A pergunta que move o projeto

**Se os preços sobem, quanto o seu dinheiro realmente passa a comprar?**

O Vértice conecta inflação, juros e câmbio a uma experiência de pesquisa. A proposta é demonstrar o ciclo completo de um produto de dados: obter evidência, validar, persistir, calcular, servir por uma API e comunicar com clareza.

O projeto usa **2.514 observações oficiais** de janeiro de 2022 a dezembro de 2025. O painel começa em 2023, usando 2022 como base para a primeira janela móvel de inflação. É um **recorte histórico**, identificado na interface; os números não são apresentados como cotações atuais.

## Explore o produto

| Área | O que funciona |
| --- | --- |
| Visão geral | Indicadores, recortes de 12/24/36 meses, gráfico com pontos acessíveis por teclado e leitura descritiva do cenário |
| Explorador | Seleção de série, filtros de datas, paginação e consulta da fonte |
| Laboratório | Experimento de poder de compra com valor personalizado e inflação mensal composta |
| Investimentos | Projeção com taxa mensal ou anual, aportes, rendimentos mensais e anuais, gráfico e exportação própria |
| Fontes e método | Procedência, códigos SGS, cobertura, data de captura, hashes e limitações |
| Análises salvas | Persistência local do nome e da janela de uma análise; restauração ao reabrir |
| Exportação | CSV das observações originais do recorte, com unidade, código da série e URL da fonte |

Sem chave de API, serviços pagos ou recursos externos na interface. Depois de instalar as dependências, a demonstração funciona offline.

## Rodar localmente

Requisito recomendado: **Python 3.12 ou 3.13**. Não precisa de Node.js.

### Windows / PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

### Linux / macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

Abra **http://127.0.0.1:8000**. Na primeira inicialização, os snapshots versionados são validados e importados automaticamente. O banco é criado em `data/vertice.sqlite` e não entra no Git.

As tarefas de início e testes também estão em [`.vscode/tasks.json`](.vscode/tasks.json). No ambiente de criação, dependências locais opcionais em `.vendor` são detectadas pelo inicializador; essa pasta é ignorada pelo Git.

## Arquitetura

```mermaid
flowchart LR
    BCB[API oficial SGS / BCB] --> CLI[Coleta manual com retry e timeout]
    CLI --> RAW[Snapshots JSON + manifesto SHA-256]
    RAW --> VALID[Datas, unicidade, valores e continuidade]
    VALID --> DB[(SQLite: ingestão transacional)]
    DB --> API[Flask: API REST]
    API --> DOMAIN[Cálculos com Decimal]
    DOMAIN --> API
    API --> UI[HTML + CSS + JavaScript + SVG]
    API --> CSV[CSV com procedência]
    UI --> SAVED[Análises locais]
    SAVED --> DB
```

| Camada | Implementação |
| --- | --- |
| Domínio | Funções puras para composição, arredondamento, poder de compra e projeções de investimento |
| Ingestão | Validação do conjunto completo antes de alterar o banco; atualização idempotente por hash |
| Persistência | Chave composta `(series, date)`, SQL parametrizado, WAL e conexões fechadas por contexto |
| API | Contratos JSON, validação de entrada, limites de payload e erros HTTP explícitos |
| Frontend | Estado de navegação, descarte de respostas antigas, estados vazios e sem dependências de CDN |
| Entrega | Contêiner com usuário sem privilégios, healthcheck e configuração de CI |

Leia as decisões e os limites em [docs/architecture.md](docs/architecture.md).

## Dados e correção matemática

| Indicador | SGS | Observações | Semântica |
| --- | --- | ---: | --- |
| IPCA | 433 | 48 | Variação mensal em %, produzida pelo IBGE e distribuída pelo BCB |
| Meta Selic | 432 | 1.461 | Meta de juros em % a.a.; registros em dias corridos |
| Dólar comercial | 1 | 1.005 | Taxa de venda em R$/US$; registros disponíveis na fonte |

Os dados brutos e as URLs exatas estão em [data/snapshots](data/snapshots/). O [manifesto](data/snapshots/manifest.json) registra quando cada resposta foi capturada e seu SHA-256. O hash detecta alterações nos arquivos; não é uma assinatura digital do Banco Central.

```text
fator = produto(1 + IPCA_mensal / 100)
inflação_acumulada = (fator - 1) × 100
poder_de_compra = valor_inicial / fator
valor_para_repor_o_poder_inicial = valor_inicial × fator
```

Por exemplo, dois meses com inflação de 10% resultam em **21%**, e R$ 1.000 passam a ter **R$ 826,45** de poder de compra, em reais do início. O valor necessário no fim para repor o poder inicial é **R$ 1.210,00**. As grandezas são diferentes.

O IPCA de 2025 resulta em **4,26%** pela composição dos valores mensais publicados, arredondado a duas casas. Revisões e arredondamentos da fonte podem gerar pequenas diferenças frente a outras séries oficiais acumuladas.

No gráfico, Selic e dólar usam a última observação de cada mês. O dólar tem gráfico próprio, pois sua unidade é diferente. Os pequenos gráficos dos cartões também são derivados dos dados oficiais. Não há interpolação nem dados sintéticos.

### Atualizar o snapshot

Pare o servidor antes de atualizar. A coleta só publica os arquivos após validar as três respostas; a publicação de vários arquivos não é atômica. Faça a atualização em um checkout separado se precisar preservar a aplicação durante a operação.

```powershell
python scripts/sync_data.py
# Opcional: escolha uma data final histórica específica, a partir de 2025-12-31.
python scripts/sync_data.py --end 2026-01-31
```

A coleta é manual e requer acesso à rede. Não existe atualização automática ou promessa de tempo real. Depois da coleta, reinicie o servidor e confira o diff dos snapshots e do manifesto antes de versionar. Os testes de regressão da janela de 2025 devem ser adaptados se a data final da base mudar.

## API

| Método | Rota | Função |
| --- | --- | --- |
| GET | `/api/health` | Estado e quantidade de observações |
| GET | `/api/overview?months=12` | Indicadores e pontos mensais; períodos aceitos: 12, 24, 36 |
| GET | `/api/series` | Catálogo e procedência |
| GET | `/api/series/ipca?start=2025-01-01&end=2025-12-31` | Observações por série e intervalo inclusivo |
| GET | `/api/export.csv?months=12` | Download do conjunto bruto no recorte |
| POST | `/api/simulate` | Corpo: `{"amount":10000,"months":12}` |
| POST | `/api/investments/simulate` | Corpo: `{"amount":10000,"monthly_contribution":500,"rate":12,"rate_period":"annual","months":60}` |
| GET | `/api/investigations` | Análises salvas no banco local |
| POST | `/api/investigations` | Corpo: `{"title":"Meu cenário","months":24}` |
| DELETE | `/api/investigations/1` | Excluir uma análise local |

Exemplo no PowerShell:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/simulate -Method Post -ContentType 'application/json' -Body '{"amount":10000,"months":12}'
```

Valores de simulação: R$ 1 a R$ 100 milhões. Títulos: 3 a 100 caracteres. Há limite de 100 análises locais. Entradas inválidas retornam 400; série inexistente retorna 404. POSTs com `Origin` explicitamente diferente são rejeitados, mas isso **não substitui autenticação**.

### Simulador de investimentos

Abra [Investimentos](http://127.0.0.1:8000/#investments) com o servidor rodando. A taxa inicial de 12% a.a. é uma hipótese editável, independente das séries históricas do BCB. O simulador usa **taxa efetiva constante e capitalização composta**, com aportes no **fim de cada mês** e juros reinvestidos.

```text
i_mensal = (1 + i_anual)^(1/12) - 1  # taxas em forma decimal
saldo[m] = saldo[m-1] × (1 + i_mensal) + aporte
rendimento_acumulado[m] = saldo[m] - (valor_inicial + m × aporte)
```

O cálculo usa `Decimal` com precisão interna de 40 dígitos; os rendimentos da tabela conciliam os saldos arredondados a centavos. Aportes não entram como rendimento. Taxa anual não é dividida por 12: 12% efetivos ao ano equivalem a aproximadamente 0,948879% ao mês.

Valores brutos, sem IR, IOF, tarifas, retiradas ou inflação. Não calcula regras de produtos como CDB, poupança ou Tesouro. Anos são blocos relativos de 12 meses; blocos incompletos são marcados como parciais. O cartão do primeiro ano mostra apenas os meses simulados quando o prazo for menor que 12.

Limites: prazo de 1 a 360 meses; valor inicial de R$ 0 a R$ 100 milhões; aporte de R$ 0 a R$ 1 milhão; taxa de 0 a 100% a.a. ou de 0 a 10% a.m. Pelo menos um dos valores de entrada deve ser positivo. Projeções acima de R$ 1 trilhão são rejeitadas para manter a precisão monetária na representação JSON e no navegador. O CSV da tela exporta todos os meses ou anos da simulação, incluindo a taxa informada e a convenção dos aportes.

Referência conceitual: [FAQ da Calculadora do Cidadão, Banco Central](https://www.bcb.gov.br/meubc/faqs/s/calculadora-do-cidadao). A calculadora de depósitos regulares do BCB usa depósitos no início do mês; esta aplicação adota explicitamente o fim do mês. Os resultados não devem ser comparados sem ajustar essa convenção.

## Validação

```powershell
python -m unittest discover -s tests -v
```

**34 testes automatizados** cobrem composição, deflação, janelas móveis, ingestão, integridade, idempotência, persistência, filtros, CSV, validação de parâmetros, cabeçalhos HTTP e projeções de investimento. Incluem equivalência de taxas, aportes no fim do mês, taxa zero, ano parcial e conciliação dos rendimentos mensais e anuais. A suíte é independente da rede e usa bancos temporários.

Também foram exercitados os fluxos principais em navegador. Detalhes da validação executada estão em [docs/verification.md](docs/verification.md). A configuração do GitHub Actions roda a suíte em Python 3.12 e 3.13 quando o repositório for publicado. Isso não significa que o CI já tenha rodado no GitHub.

## Docker e operação

```bash
docker build -t vertice .
docker run --rm -p 127.0.0.1:8000:8000 vertice
```

O contêiner usa Waitress. A imagem e o servidor de produção estão configurados, mas o build Docker não foi executado no ambiente de criação. Sem volume, as análises salvas são descartadas com o contêiner. `DATABASE_PATH` permite escolher um arquivo persistente; a pasta precisa ser gravável pelo usuário do processo.

Este é um workspace pessoal, **sem contas de usuário**. Quem acessar a API de gravação compartilha o mesmo banco. Para uma demonstração pública com escrita, coloque autenticação no proxy, limite de requisições e armazenamento persistente. Para um produto multiusuário, implemente autorização por proprietário, migrações e operação do banco antes do lançamento. O servidor de `run.py` é apenas para desenvolvimento local.

## Apresentar no currículo e no GitHub

Texto sugerido, a ajustar ao seu papel e ao que você consegue explicar:

> **Vértice — Plataforma de inteligência econômica:** desenvolvimento full stack com Python, Flask, SQLite e JavaScript; integração de 2.514 observações oficiais do Banco Central, pipeline de validação e rastreabilidade, API REST, visualização interativa, simulação de poder de compra e projeção de investimentos; 34 testes automatizados e configuração de CI e Docker.

O [guia de apresentação](docs/portfolio.md) inclui um roteiro de demonstração, perguntas técnicas e os passos para publicar. Não há alegações de usuários reais, ganhos de performance não medidos ou operação em produção.

## Licença e atribuição

Código sob [MIT](LICENSE). Dados econômicos atribuídos ao **IBGE** e ao **Banco Central do Brasil**; o código não altera as condições de uso das fontes. Produto independente, sem vínculo institucional com os produtores dos dados. Não é recomendação financeira.
