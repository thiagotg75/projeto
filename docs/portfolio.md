# Como apresentar o Vértice

## Posicionamento

Apresente como um **produto full stack com engenharia e comunicação de dados**. O interesse está na ligação entre uma pergunta econômica, uma fonte oficial e uma resposta que o usuário consegue conferir.

Explique o código e personalize-o antes de incluí-lo no currículo. A qualidade da apresentação depende da sua capacidade de justificar os cálculos, as decisões e os limites.

## Demonstração em três minutos

1. **Contexto — 20 segundos:** “Quanto R$ 1.000 passam a comprar depois de um período de inflação? Construí uma aplicação para responder com dados oficiais.”
2. **Produto — 40 segundos:** alterne 12, 24 e 36 meses. Explique que os três primeiros cartões mostram a última referência da base e que o quarto depende do recorte. Abra o câmbio e explique a separação de unidades.
3. **Dados — 40 segundos:** no explorador, consulte o IPCA em fevereiro de 2025. Mostre a observação de 1,31%, sua unidade mensal e o link SGS. Exporte o conjunto bruto.
4. **Domínio — 40 segundos:** simule R$ 10.000 no laboratório. Diferencie perda de poder de compra e valor necessário para repor esse poder. Explique por que inflação se compõe em vez de somar.
5. **Engenharia — 40 segundos:** mostre origem, hash, testes, ingestão transacional e o diagrama. Encerre com um limite real e a evolução que ele pede.

Para demonstrar o simulador de investimentos, abra **Investimentos**, informe R$ 1.000, aporte zero, taxa de 1% ao mês e prazo de 12 meses. O primeiro mês rende R$ 10 e o primeiro ano rende R$ 126,83. Alterne entre a tabela mensal e anual, acrescente aportes e explique por que eles não são lucro. Troque para 12% ao ano e confira que a taxa mensal equivalente fica próxima de 0,948879%, não 1%. O cenário é bruto e hipotético, sem afirmar uma taxa atual de produto financeiro.

## Perguntas para preparar

| Pergunta | O que saber explicar |
| --- | --- |
| Por que não usar a API externa em cada acesso? | Disponibilidade, latência e reprodução do mesmo dataset |
| SHA-256 prova que o dado é verdadeiro? | Não; detecta alteração local relativa ao manifesto |
| Como evitar dados duplicados? | Chave composta e ingestão idempotente pelo hash |
| Como tratar inflação negativa? | O fator fica abaixo de 1 e o poder de compra aumenta |
| Selic é rendimento de um investimento? | Não; a série usada é a meta de política monetária |
| Qual a diferença entre percentual e ponto percentual? | Mudança relativa versus diferença entre taxas |
| Por que SQLite? | Escopo pessoal e implantação simples; não há multiusuário distribuído |
| O que acontece ao atualizar a base? | Ingestão do novo snapshot; análises salvas restauram uma janela relativa |
| O app está pronto para usuários públicos? | Exige autenticação para escrita e decisões de operação documentadas |

## Publicar no GitHub

O projeto foi preparado localmente; nenhum repositório remoto foi criado. No ambiente de criação, o comando Git não estava instalado no PATH.

Depois de instalar Git e criar um repositório vazio na sua conta:

```bash
git init
git add .
git commit -m "feat: introduce Vertice economic intelligence platform"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/vertice.git
git push -u origin main
```

Substitua `SEU_USUARIO` pelo seu usuário real. Confira o conteúdo de `git status` antes do commit; o banco local, ambientes virtuais e dependências não devem entrar.

Descrição sugerida do repositório:

> Brazilian economic intelligence platform with official BCB data, reproducible analytics, REST API and purchasing power simulations.

Topics sugeridos: `python`, `flask`, `sqlite`, `data-engineering`, `data-visualization`, `open-data`, `brazil`, `full-stack`.

Fixe o repositório no perfil. Quando existir uma implantação pública validada, acrescente o link no campo Website. Não anuncie um link de demonstração antes de testar a implantação.

## Evoluções com impacto

- Pesquisas imutáveis por versão do dataset e datas absolutas.
- E2E automatizado com Playwright no CI e auditoria de acessibilidade.
- PostgreSQL e autorização por proprietário quando houver usuários independentes.
- Comparação de inflação entre grupos ou regiões com dados adequados do IBGE.
- Métricas medidas de tempo de resposta, ingestão e cobertura de testes.

Evite adicionar serviços só para alongar a lista de tecnologias. Use uma pergunta ou um problema observável para justificar cada nova peça.
