# Como ler e entender o Snake RL Lab

O projeto separa as regras do jogo, o jogador que decide a ação e a forma de
exibir ou registrar uma partida. Trocar um jogador não muda as regras.

## Ordem de leitura do código

1. [`core.py`](../src/snake_rl/core.py): comece por `reset()` e acompanhe um
   `step()`. Veja quando a cabeça entra, quando a cauda sai e como termina a partida.
2. Ainda em `core.py`, leia `hamiltonian_cycle()` e `CycleAgent.act()`. Esse
   jogador consulta a próxima casa de um percurso, sem aprender e sem procurar a fruta.
   Depois veja `ShortcutCycleAgent.act()`: ele encurta o percurso sem passar
   a cauda ou a comida na ordem circular. A [comparação medida](RESULTADOS-LAB.md)
   mostra onde isso ajudou e onde não trouxe ganho.
3. [`env.py`](../src/snake_rl/env.py): observe como o estado vira um vetor numérico
   e como o resultado de um movimento é traduzido para o formato Gymnasium.
4. [`cli.py`](../src/snake_rl/cli.py): `make_policy()` escolhe o jogador;
   `evaluate()` mede partidas; `train()` configura o aprendizado do DQN.
5. [`viewer.py`](../src/snake_rl/viewer.py): `tick()` pede uma decisão, aplica
   o movimento e redesenha. A janela não treina a rede.
6. [`tests/`](../tests): os testes mostram exemplos pequenos das regras e de
   situações em que uma implementação incorreta produziria aprendizado ruim.

Todas as funções e classes Python têm docstrings em português. Os comentários
nos blocos explicam decisões, convenções e casos especiais.

[`boards.py`](../src/snake_rl/boards.py) centraliza largura, altura e presets.
`SnakeGame` e `SnakeEnv` continuam aceitando `size=8` para os exemplos antigos;
um `Board` explícito permite retângulos. Se só a altura for par, a construção do
ciclo é transposta e a cobra começa na direção correta. Com dois lados ímpares,
o jogo é válido, mas os jogadores `cycle` e `shortcut` não são oferecidos.

O navegador é uma camada separada. Em [`browser.py`](../src/snake_rl/browser.py),
`SteppedCapture` controla o relógio da página, captura um print e deixa o jogo
parado durante a decisão. [`live.py`](../src/snake_rl/live.py) interpreta pixels,
mantém a hipótese do corpo e consulta o planejador ou, com `--agent dqn`, uma
rede 10×9 carregada por `google_dqn.py`. Ela recebe o mesmo vetor do treino,
incluindo os movimentos confirmados sem comer, e não atualiza pesos durante
a partida. Os tempos virtual e real são registrados separadamente, e as
[vitórias assistidas](PILOTO-GOOGLE.md) não são apresentadas como tempo real.
`StreamingCapture` recebe o fluxo contínuo de imagens do Chromium no modo
sem pausas. Guarda apenas o quadro mais recente e registra sua idade; receber
rapidamente uma imagem antiga não a torna uma observação atual. Em `vision.py`,
`_components()` une faixas de pixels vizinhas para localizar marcadores sem
percorrer todo o corpo pixel a pixel em Python.

## Um movimento do começo ao fim

Considere `snake = [(0, 2), (0, 1), (0, 0)]`, com a cabeça apontando para baixo.
O primeiro elemento é a cabeça; o último é a cauda.

- Ação `0`: segue para `(0, 3)`.
- Ação `1`: vira à esquerda em relação ao corpo e vai para `(1, 2)`.
- Ação `2`: vira à direita em relação ao corpo e tenta entrar em `(-1, 2)`,
  colidindo com a parede.

Sem comer, inserimos a cabeça e retiramos a cauda. Ao comer, inserimos a cabeça
e mantemos a cauda: o comprimento aumenta em um. Por isso, entrar na casa que a
cauda está abandonando pode ser permitido, enquanto entrar no meio do corpo não é.

## O que a rede recebe

No 8×8 são `3 × 64 + 5 = 197` números:

- 64 valores para a ordem dos segmentos. Zero significa vazio; a cauda recebe
  `1/64`, o próximo segmento `2/64`, até chegar à cabeça.
- 64 indicadores da posição da cabeça.
- 64 indicadores da posição da comida.
- Quatro indicadores de direção, dos quais apenas um vale 1.
- Um contador normalizado de passos sem comer.

A posição da cabeça aparece em um plano separado para ficar explícita. A ordem
do corpo informa mais do que uma simples marcação de casas ocupadas: ajuda a
rede a distinguir quais partes poderão liberar espaço antes.

O dicionário `info` contém pontuação, ocupação e motivo de término para avaliação;
ele não é uma entrada adicional da rede. A recompensa é outro retorno separado.

Para retângulos, a regra geral é `3 × largura × altura + 5`: são 275 números no
Pequeno, 770 no Normal e 1517 no Grande. Guardamos também as dimensões no modelo:
dois tabuleiros de mesma área, mas com formas diferentes, não são intercambiáveis.

## O que o DQN aprende

A rede tem duas camadas ocultas de 128 unidades e três saídas. Cada saída estima
o retorno futuro descontado de uma ação, chamado valor Q. Esses valores não são
probabilidades nem uma prova de que a ação é segura.

No treino, o agente mistura decisões da rede com exploração aleatória. Guarda
transições em uma memória e sorteia lotes para ajustar os pesos. A biblioteca
mantém também uma rede-alvo, atualizada periodicamente para estabilizar o treino.

`learning_starts` adia as atualizações; `buffer_size` limita a memória;
`batch_size` define o tamanho dos lotes; `gamma` controla o desconto do futuro;
`exploration_fraction` e `exploration_final_eps` controlam a exploração.

Não fornecemos demonstrações do ciclo nem punimos explicitamente cada movimento.
Descontar o futuro favorece recompensas mais próximas, mas não equivale a resolver
exatamente o problema de vencer com o menor número de passos.

## O que já existe e o que está planejado

| Jogador | Implementado? | Como decide |
| --- | --- | --- |
| Aleatório | Sim | Sorteia uma das três ações |
| Ciclo Hamiltoniano | Sim | Vai à próxima casa do percurso fixo |
| DQN | Sim | Consulta a rede salva ou aprende durante o treino |
| BFS com simulação da cobra | Sim, no piloto visual | Busca comida e verifica possibilidades de fuga |
| A* | Não | Alternativa de busca ainda não implementada |
| Ciclo com atalhos seguros | Sim, no simulador | Preserva a ordem circular ao encurtar trajetos |

BFS encontra caminhos mínimos num grafo sem pesos. A* pode reduzir a busca com
uma heurística apropriada; não é automaticamente mais rápido em todo tabuleiro.
Uma busca que trata o corpo atual como paredes resolve esse mapa estático, não
todo o problema dinâmico do Snake. Simular o percurso e verificar acesso à cauda
é uma heurística útil, mas não garante completar o tabuleiro.

O ciclo atual parte de um corpo alinhado ao percurso. O agente de atalhos
preserva a ordem circular do corpo e não ultrapassa a cauda ou a comida no
percurso. Não basta verificar se a próxima casa está vazia ou
decidir voltar ao ciclo quando a ocupação atingir uma porcentagem fixa.

O preset `google-normal` tem 17×15 casas, portanto não admite o ciclo. A vitória
por um caminho aberto continua possível. Ainda precisamos desenvolver e avaliar
um jogador competente para esse tamanho; o suporte ao tabuleiro não implica
que a rede já aprendeu a vencê-lo.

## Como interpretar resultados

`mean_steps` inclui derrotas e interrupções: morrer cedo também produz uma média
baixa. Leia passos junto com pontuação, ocupação e vitórias. Ao investigar
velocidade para zerar, use os registros individuais para comparar as partidas
vencidas e informe também quantas partidas falharam.

Use o mesmo tamanho e conjunto de sementes para comparar agentes. As sementes
reproduzem cada agente, mas não forçam frutas nas mesmas posições entre trajetórias
diferentes: a lista de casas livres depende das ações.

`--seed 10000` escolhe o sorteio; `--episodes 1000` pede mil partidas de avaliação;
`--steps 200000` pede duzentos mil movimentos de treinamento, repartidos entre
várias partidas. A janela `watch` apenas mostra um jogador em ação.

O comando `evaluate` usa `save_report()` para criar um novo JSON. Sem `--out`,
o nome inclui data e agente dentro de `runs/evaluations/`. A função Python
`evaluate()` apenas devolve o dicionário; não salva por conta própria. O modo
de escrita exclusivo impede sobrescrever outro experimento por acidente.

Os 100 sucessos do ciclo registrados em `benchmarks/` pertencem à estratégia
programada. O DQN de 200 mil passos obteve 9,07 frutas em média e 1 vitória
em 100 partidas 4×4, contra 0,23 frutas e nenhuma vitória do aleatório nesse
conjunto. Ainda não é um jogador consistentemente vencedor. Consulte a
[comparação publicada](RESULTADOS-LAB.md) e o [manual de comandos](MANUAL.md).
