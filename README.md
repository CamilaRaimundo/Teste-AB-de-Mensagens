# Teste A/B de Mensagens

[![CI](https://github.com/CamilaRaimundo/Teste-AB-de-Mensagens/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/CamilaRaimundo/Teste-AB-de-Mensagens/actions/workflows/ci.yml)

Parte do [Portfólio de Ciência de Dados](https://github.com/CamilaRaimundo/Portfolio-Ciencia-de-Dados) de Camila Pereira Raimundo. Site do projeto: [teste-ab-de-mensagens.vercel.app](https://teste-ab-de-mensagens.vercel.app).

Experimento com três mensagens no primeiro acionamento do mês, analisado na
ordem em que um experimento precisa ser lido:

1. tamanho planejado antes;
2. divisão conferida (SRM) antes de olhar o resultado;
3. efeito com intervalo e correção para comparações múltiplas;
4. CUPED para reduzir variância;
5. métrica de proteção por não inferioridade;
6. decisão escrita.

> **Dados simulados, com efeito verdadeiro conhecido.** O gerador sabe quanto
> cada mensagem muda o pagamento em cada faixa de atraso. É isso que permite
> ao teste conferir se a análise acha o que existe e não acha o que não
> existe. Nenhum número aqui descreve uma operação real.

![Olhar o resultado todo dia multiplica o falso positivo por 4,9.](docs/resultado.png)

## Por que este projeto existe

Teste A/B aparece em quase toda vaga de cientista de dados pleno: "desenho e
análise de experimentos", "tamanho de amostra", "poder estatístico". O erro
comum não é de conta. É de processo: parar quando deu diferença, olhar oito
segmentos e contar o que ganhou, ou ignorar que um grupo chegou menor. Este
projeto mostra o processo certo e prova, com simulação, o custo de cada erro.

## As mensagens

| Mensagem | O que diz | Efeito verdadeiro no gerador |
| --- | --- | --- |
| `controle` | a mensagem de hoje | zero |
| `valor_e_link` | o valor da parcela e o link de pagamento | +3,5 pp até 30 dias de atraso, +2,0 de 31 a 60, +1,0 de 61 a 90, zero acima |
| `lembrete_curto` | só lembra que há pendência | zero |

Efeito médio de `valor_e_link` na carteira: **+1,88 pp**.

## O que está medido

60.000 pessoas sorteadas em três grupos, semente 20261016. Os números saem
de `resultados/resultados.json`.

**Planejamento.** Taxa base de 11%, menor ganho que interessa de 1 ponto,
alfa de 5% dividido por duas comparações e poder de 80%: **19.347 pessoas por
grupo**, ou 21 dias com 3.000 entradas por dia. Com o tamanho real, o menor
efeito detectável ficou em 0,98 ponto.

**Divisão.** 19.895, 20.061 e 20.044 pessoas. SRM com p = 0,66: a divisão bate
com o sorteio, então a análise segue.

**Métrica principal: pagou em 7 dias.**

| Mensagem | Controle | Tratamento | Diferença | IC 95% | p (Holm) | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `valor_e_link` | 10,77% | 13,31% | **+2,55 pp** | +1,91 a +3,19 | < 0,0001 | vence |
| `lembrete_curto` | 10,77% | 11,06% | +0,29 pp | -0,32 a +0,91 | 0,35 | não vence |

Decisão gravada pela análise: *adotar valor_e_link: +2,55 pontos de pagamento
em 7 dias (IC 95% de 1,91 a 3,19), sem aumento de descadastro acima da
margem.*

**Um detalhe honesto.** O efeito verdadeiro (+1,88) ficou **fora** do
intervalo desta semente. Um intervalo de 95% erra uma vez em vinte, e esta é
uma dessas vezes. A decisão continua certa, mas o tamanho do ganho está
superestimado. Por isso o teste automatizado não confere uma semente só:
roda 40 experimentos e exige média sem viés e cobertura de pelo menos 35 em
40. Em 60 sementes, a média deu +1,83 e a cobertura, 98%.

**Valor recuperado em 7 dias, com CUPED.** A variável de antes do sorteio é
o valor pago nos 90 dias anteriores.

| Mensagem | Diferença sem CUPED | Com CUPED | Variância reduzida |
| --- | ---: | ---: | ---: |
| `valor_e_link` | +R$ 15,82 (5,60 a 26,03) | +R$ 13,55 (4,22 a 22,87) | 16,7% |
| `lembrete_curto` | +R$ 6,11 (-3,85 a 16,08) | +R$ 6,49 (-2,63 a 15,62) | 16,2% |

O intervalo fica cerca de 9% mais estreito, o que equivale a rodar o
experimento com 17% menos gente para a mesma precisão.

**Proteção: descadastro.** A pergunta não é "piorou?", e sim "dá para afirmar
que não piorou mais de 0,5 ponto?". Para `valor_e_link`, o aumento foi de
0,10 ponto, com limite superior de 0,27: aprovado.

**Segmentos, com Benjamini-Hochberg.**

| Faixa | `valor_e_link` | p ajustado | Efeito verdadeiro |
| --- | ---: | ---: | ---: |
| 1-30 | +4,55 pp | < 0,0001 | +3,5 |
| 31-60 | +1,92 pp | 0,008 | +2,0 |
| 61-90 | +1,18 pp | 0,12 | +1,0 |
| 90+ | **+0,98 pp** | **0,004** | **zero** |

A faixa 90+ é a lição. Ela "ganhou" sem efeito verdadeiro, e o
`lembrete_curto`, que também não tem efeito, ganhou na mesma faixa (p = 0,03).
Os dois comparam contra o mesmo controle, e foi o controle dessa faixa que
saiu baixo por acaso. A correção não protege contra isso. Por isso a leitura
por segmento serve para gerar a hipótese do próximo teste, e nunca para
decidir.

## O custo de espiar

4.000 experimentos A/A (as duas mensagens iguais), 20 dias, olhando o p-valor
de formas diferentes:

| Forma de olhar | Falso positivo |
| --- | ---: |
| Uma vez, no dia planejado | 5,2% |
| Todo dia, parando no primeiro p < 0,05 | **25,3%** |
| Todo dia, com Bonferroni pelos 20 dias | 2,0% |

Deixar o painel aberto e parar "quando deu" quintuplica o falso positivo.

## O SRM em ação

O mesmo experimento, com parte do grupo `valor_e_link` perdida entre o
sorteio e o registro:

| Perda | p do SRM | Resultado |
| --- | ---: | --- |
| 5% | 2,3 × 10⁻⁷ | análise bloqueada antes de qualquer número |
| 1% | 0,60 | passa sem ser notada |

A perda de 1% escapa. O SRM não substitui a conferência do funil de registro;
ele pega o defeito grosso, que é o que mais aparece.

## Como funciona

```mermaid
flowchart TD
    P[planejar<br/>amostra e duração] --> G[gerar o experimento<br/>dados simulados]
    G --> S{SRM<br/>p < 0,001?}
    S -- sim --> X[para: investigar o registro]
    S -- não --> M[principal: pagou em 7 dias<br/>z de duas proporções + Holm]
    M --> V[secundária: valor<br/>Welch + CUPED]
    V --> N[proteção: descadastro<br/>não inferioridade]
    N --> SG[segmentos<br/>Benjamini-Hochberg]
    SG --> D[decisão escrita]
```

## Como rodar

```bash
uv sync --all-groups

uv run python -m teste_ab planejar --taxa-base 0.11 --efeito-minimo 0.01
uv run python -m teste_ab analisar          # grava resultados/resultados.json
uv run python -m teste_ab espiar            # experimentos A/A
```

## Como testar

```bash
uv run pytest
```

53 testes, cobertura de 98,6%:

| Grupo | O que prova |
| --- | --- |
| Fórmulas à mão | amostra de 10% para 12% dá 3.841; z, intervalo, Holm, BH e theta do CUPED conferidos contra conta no papel |
| CUPED | sem viés em 200 simulações e redução de variância igual ao quadrado da correlação |
| Experimento | estimativa sem viés e cobertura do intervalo em 40 sementes; a mensagem sem efeito não vence; mensagem que piora não é adotada |
| Processo | perda no registro bloqueia a análise; espiada diária infla o falso positivo; descadastro dentro da margem |

## LGPD e ética

- A base é simulada e não tem nome, documento nem telefone.
- Num experimento real com mensagem de cobrança, o conteúdo das mensagens
  precisa respeitar o Código de Defesa do Consumidor (art. 42: sem
  constrangimento nem ameaça). Nenhuma variante pode ser testada se uma delas
  for proibida.
- O descadastro é métrica de proteção porque ganhar pagamento à custa de
  irritar quem recebe a mensagem não é ganho.

## Limites

- A espiada com Bonferroni é conservadora. Para olhar todo dia sem perder
  poder, o caminho é um teste sequencial próprio (alpha spending ou mSPRT).
- O efeito é aditivo e constante no tempo. Na prática, mensagem nova pode ter
  efeito de novidade que some depois de algumas semanas.
- O uplift por segmento é só leitura. Um modelo de uplift (T-learner ou
  floresta causal) seria o passo seguinte para escolher a mensagem por pessoa.

## Autora

Camila Pereira Raimundo. [LinkedIn](https://www.linkedin.com/in/camila-pereira-raimundo)
