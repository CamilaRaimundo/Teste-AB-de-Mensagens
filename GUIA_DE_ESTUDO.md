# Guia de estudo do Teste A/B de Mensagens

Teste A/B é o assunto em que entrevista de ciência de dados mais pega gente
boa de modelo. As perguntas são de processo: "quanto tempo você deixa
rodando?", "e se um grupo vier menor?", "achei ganho em um segmento, adoto?".
Este guia tem as respostas e o número do projeto que prova cada uma.

## Ordem de leitura

1. `src/teste_ab/domain/planejamento.py`: tamanho de amostra.
2. `src/teste_ab/domain/srm.py`: a primeira coisa que se olha.
3. `src/teste_ab/domain/inferencia.py`: z de duas proporções, Welch e não inferioridade.
4. `src/teste_ab/domain/multiplas.py`: Holm e Benjamini-Hochberg.
5. `src/teste_ab/domain/cuped.py`.
6. `src/teste_ab/application/analise.py`: a ordem da análise.
7. `src/teste_ab/application/espiada.py`: experimento A/A.
8. `tests/unit/test_estatistica.py`: cada fórmula conferida à mão.

## Conceitos

### Hipótese, alfa e poder

- **Hipótese nula**: a mensagem nova não muda nada.
- **Alfa (5%)**: chance aceita de dizer "mudou" quando não mudou (falso
  positivo, erro tipo I).
- **Poder (80%)**: chance de dizer "mudou" quando mudou de verdade. O
  complemento, 20%, é o falso negativo (erro tipo II).
- **Efeito mínimo**: o menor ganho que justifica trocar. É decisão de
  negócio, não de estatística.

### Tamanho de amostra

Cai com o quadrado do efeito: metade do efeito pede quatro vezes mais gente.
É o teste `test_efeito_menor_pede_mais_gente_na_proporcao_do_quadrado`. Com
mais de um tratamento, o alfa é dividido já no planejamento.

### p-valor

Se a mensagem não mudasse nada, qual a chance de ver uma diferença pelo menos
deste tamanho? Não é "a chance de a hipótese ser verdadeira", que é o erro de
interpretação mais comum.

### Intervalo de confiança

O que decide é o tamanho do ganho, não só o "deu significativo". Um intervalo
de 95% contém o valor verdadeiro em 95% dos experimentos. No projeto, a
semente publicada é um dos 5%: o intervalo vai de 1,91 a 3,19 e o verdadeiro
é 1,88.

### SRM (Sample Ratio Mismatch)

Qui-quadrado entre a divisão observada e a sorteada. Limiar de 0,001 porque,
com dezenas de milhares de pessoas, o teste é muito sensível. Se falhar, não
se olha o resultado: quem sumiu não sumiu ao acaso.

### Comparações múltiplas

Oito comparações a 5% dão mais de 30% de chance de pelo menos um falso
positivo. **Holm** controla a chance de qualquer falso (decisão).
**Benjamini-Hochberg** controla a proporção de falsos entre os achados
(exploração).

### CUPED

Tira da métrica a parte que já existia antes do sorteio, usando uma variável
de antes: `y - theta·(x - média de x)`. A variância cai na proporção do
quadrado da correlação. A variável **tem** que ser de antes do sorteio.

### Não inferioridade

Para métrica de proteção. "Não deu significativo" não prova que não piorou:
pode ser falta de amostra. A pergunta certa é se o limite superior do aumento
fica abaixo de uma margem combinada antes.

### Espiar (peeking)

Olhar o p-valor todo dia e parar no primeiro abaixo de 0,05 transforma 5% de
falso positivo em 25%. Ou se fixa o horizonte, ou se usa um teste sequencial
feito para isso.

## Perguntas de entrevista, com a resposta

**"Como você decide quanto tempo o teste roda?"**
Antes de começar, pela taxa base, pelo menor efeito que interessa, pelo alfa
e pelo poder. No projeto: 19.347 por grupo, 21 dias. E fecho em semanas
inteiras, porque cobrança tem dia da semana forte.

**"O teste deu significativo no terceiro dia. Posso parar?"**
Não. Mostrei com 4.000 experimentos A/A que parar no primeiro p < 0,05 leva o
falso positivo de 5% para 25%.

**"Um grupo chegou com 5% menos gente. E aí?"**
Paro a análise e investigo o registro. O SRM do projeto deu p de 2,3 × 10⁻⁷
nesse caso, e a análise se recusa a calcular qualquer resultado.

**"A mensagem não ganhou no geral, mas ganhou em um segmento. Adoto para ele?"**
Não direto. No projeto, a faixa 90+ "ganhou" sem efeito verdadeiro, mesmo com
Benjamini-Hochberg. Segmento vira hipótese de um novo teste, desenhado para
ele.

**"O que é CUPED e quando não usar?"**
Redução de variância com covariável de antes do experimento. No projeto,
reduziu 17% da variância do valor recuperado. Não uso com variável medida
durante o teste, porque ela carrega parte do efeito.

**"Como você garante que a mensagem nova não piora outra coisa?"**
Métrica de proteção com não inferioridade: o descadastro não pode subir mais
de 0,5 ponto, e só aprovo se o limite superior ficar abaixo disso.

**"Como você sabe que sua análise está certa?"**
Simulei com efeito conhecido. Em 40 experimentos, a estimativa fica sem viés
e o intervalo cobre o valor verdadeiro com a frequência prometida. O
lembrete, sem efeito, nunca vence.

## Exercícios

1. Rode `planejar --efeito-minimo 0.005` e veja quantas semanas a operação
   precisaria. Discuta se vale.
2. Mude a perda no registro para 2% e descubra a partir de quanto o SRM pega.
3. Troque a covariável do CUPED pelo saldo e compare a redução de variância.
