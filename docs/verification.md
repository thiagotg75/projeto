# Verificação executada

Data: **1 de dezembro de 2026**. Escopo: aplicação local com o snapshot histórico encerrado em dezembro de 2025 e simulador de investimentos com taxa editável.

## Backend e dados

Comando executado com Python 3.12 e Flask 3.1.3:

```text
python -m unittest discover -s tests -v
Ran 34 tests
OK
```

Resultado final: **34 aprovados**, incluindo o simulador de investimentos.

Cobertura funcional verificada:

- Composição de taxas com Decimal, moeda, deflação e janela de 12 meses.
- Datas duplicadas, lacunas mensais e valores não finitos rejeitados.
- IPCA de 2025 calculado em 4,26% a partir dos valores mensais publicados.
- 12/24/36 pontos mensais e correspondência das séries na API.
- Filtros por data, erros 400/404 e contratos JSON.
- CSV com valores originais, unidade e código SGS.
- Simulação consistente com o cartão de poder de compra.
- Tipos e limites de valores e períodos, incluindo booleanos e números fracionários indevidos.
- Bloqueio de Origin explicitamente externo em gravações.
- Análise preservada ao recriar a aplicação, exclusão e resposta para ID inexistente.
- Ingestão idempotente e snapshot adulterado rejeitado sem alterar a base anterior.
- Página estática e cabeçalhos CSP, nosniff e proteção contra enquadramento.
- Investimento a 1% ao mês: R$ 1.000 sem aportes resultam em R$ 1.126,83 após 12 meses.
- Conversão de taxa efetiva: 12% ao ano produzem R$ 1.120 em 12 meses, sem dividir a taxa anual por 12.
- Aportes no fim do mês, sem contá-los como rendimento; taxa zero e ano parcial.
- Conciliação dos rendimentos exibidos mês a mês e por ano com o saldo final.
- Prazo de 360 meses, parâmetros inválidos e rejeição de saldos superiores ao limite monetário.
- Contrato HTTP do novo endpoint e rejeição de origem externa.

O snapshot foi consultado na API oficial durante a criação. O manifesto registra **48 observações de IPCA, 1.461 de Selic e 1.005 de dólar**, totalizando **2.514**. A suíte não faz consultas externas.

## Navegador

Verificação por automação com Playwright no navegador integrado:

| Fluxo | Resultado |
| --- | --- |
| Carregar painel e indicadores | Aprovado |
| Alternar 12, 24 e 36 meses e conferir quantidade de pontos | Aprovado |
| Separar câmbio do gráfico de taxas | Aprovado |
| Focar ponto do gráfico pelo teclado e mostrar tooltip | Aprovado |
| Abrir explorador, consultar dólar e paginar | Aprovado |
| Simular R$ 25.000 com 24 meses | Aprovado |
| Mostrar as três fontes e hashes | Aprovado |
| Salvar análise pelo formulário, recarregar e conferir persistência | Aprovado |
| Excluir a análise de verificação pela interface | Aprovado |
| Overflow horizontal no fluxo final | Não observado |
| Investimento: rendimentos do primeiro mês e primeiro ano | Aprovado |
| Investimento: alternar tabela mensal e anual | Aprovado |
| Investimento: ano parcial de três meses e paginação até o mês 13 | Aprovado |
| Investimento: conteúdo do Blob CSV anual, incluindo valores de R$ 126,83 e R$ 1.126,83 | Aprovado |

Nenhum erro JavaScript foi registrado durante o conjunto de navegação, filtros, gráficos e simulação. A verificação de persistência foi feita depois e também concluiu com sucesso.

A interface foi inspecionada em uma janela estreita e em uma janela de aproximadamente 1.024 px. O navegador integrado controla suas dimensões; isso não substitui uma matriz de testes em dispositivos reais. A inspeção encontrou e levou à correção da rolagem do menu lateral em janelas baixas.

A captura em [preview.png](preview.png) mostra a aplicação real e os dados do snapshot. Ela registra a parte inicial do painel, não todas as telas.

O fluxo do simulador de investimentos também foi executado com registro de erros JavaScript: nenhum erro registrado e nenhum overflow horizontal observado. O arquivo CSV gerado foi inspecionado diretamente no navegador; a confirmação de salvamento pelo gerenciador de downloads não foi validada, porque o navegador integrado não emitiu o evento de download aguardado pela automação. A captura [investments.png](investments.png) registra a nova tela.

## Verificações não executadas

- Build e execução do Docker: Docker não disponível no ambiente.
- GitHub Actions: configuração criada localmente; depende da publicação do repositório.
- Auditoria formal de acessibilidade, leitores de tela e navegadores adicionais.
- Carga, concorrência, métricas de latência e execução em nuvem.

Esses itens permanecem explícitos para não confundir configuração existente com evidência de operação validada.
