# Snake RL Lab

Um laboratório de aprendizado por reforço: construir um Snake confiável, treinar uma rede neural e medir o que ela realmente aprendeu.

O [manual completo de uso](docs/MANUAL.md) reúne instalação, comandos, treino,
avaliação, Google Snake, análise de imagens, arquivos gerados e solução de problemas.

Para estudar a implementação, siga o [guia de leitura do código](docs/COMO-FUNCIONA.md). Funções, classes, testes e configurações possuem comentários explicativos em português.

O [piloto visual no Google Snake real](docs/PILOTO-GOOGLE.md) completou
**duas partidas em tempo real: 87 maçãs e 90 casas ocupadas**, usando ciclo
programado, leitura de imagens e setas. Os tempos foram 5min21s e 5min31s.
Funciona na configuração calibrada: mapa pequeno, tartaruga e aparência pixel.
Essa amostra não garante vitória em toda partida ou máquina.

O laboratório também inclui **ciclo com atalhos** e um **DQN treinado no 4×4**,
com [comparação em 100 partidas por agente](docs/RESULTADOS-LAB.md). O modelo
4×4 não é compatível com o navegador. Há também um
[DQN experimental 10×9 para jogar no Google](docs/DQN-GOOGLE.md): ele escolhe
as próprias ações, mas ainda não aprendeu a vencer consistentemente. As
vitórias de 87 maçãs acima pertencem ao ciclo programado.

Com as dependências opcionais instaladas, execute na pasta do projeto:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --clock-mode realtime
```

O menu é configurado automaticamente para mapa pequeno, tartaruga e aparência
pixel. Sem `--clock-mode realtime`, o padrão continua sendo o **modo assistido**:
pausa o relógio da página entre capturas e o avança em intervalos de 64 ms.
Esse modo tem três vitórias completas arquivadas e não é execução em tempo real.
Ambos usam ciclo e um limite padrão de 600 segundos de tempo real.
`--seconds` limita a duração; **não é quantidade de treino**. Ctrl+C encerra.

![Google Snake preenchido pelo ciclo em tempo real, com 87 maçãs](docs/images/google/stream-validation/stream-validation-01/last.jpg)

Para experimentar, siga as [instruções do piloto](docs/PILOTO-GOOGLE.md#executar-no-windows).
O DQN é treinado no simulador local. O modelo 10×9 também pode ser executado
no Google, sem atualizar pesos durante a partida; veja o [guia da rede no navegador](docs/DQN-GOOGLE.md).

O módulo de replay permite [rastrear estados e reproduzir decisões do modelo](docs/RASTREAMENTO.md)
sem enviar teclas, com bloqueio em caso de inconsistência entre capturas.

**Estado do projeto:** simulador com tabuleiros quadrados e retangulares, incluindo presets dos tamanhos do Google Snake. O ciclo é uma estratégia programada que preenche tabuleiros compatíveis, com pelo menos um lado par e início alinhado. O DQN é um experimento de aprendizado; a existência de um modelo salvo não significa que ele aprendeu a vencer.

## Primeiro exemplo: vitória no laboratório 8×8

![Ciclo programado preenchendo 64 casas, com 61 frutas, 977 movimentos e seed 10000](docs/images/cycle-victory-8x8-seed10000.png)

Captura enviada pelo usuário na versão inicial do visualizador. É **uma partida vencida pelo agente de ciclo**, sem treinamento: 61 frutas, 64/64 casas e 977 movimentos. **Seed 10000 não significa dez mil treinos.** É o valor que permite repetir o sorteio dessa partida. A janela atual identifica esse campo como “Seed do sorteio”.

## Comece aqui

Python 3.11 ou superior. No PowerShell, dentro desta pasta:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\snake-rl.exe watch --agent cycle
```

A janela permite pausar com **Espaço**, iniciar outra partida com **R** e sair com **Esc**. O ciclo percorre um caminho seguro, sem aprendizado. Depois experimente `watch --agent random` para observar a referência inicial.

Os comandos abaixo usam `snake-rl`. No Windows, você pode substituí-lo por `.\.venv\Scripts\snake-rl.exe`, sem ativar o ambiente. Em Linux/macOS, ative com `source .venv/bin/activate`. O visualizador usa Tkinter, incluído normalmente no instalador oficial do Python para Windows; no Linux pode ser necessário instalar o pacote do sistema `python3-tk`.

## Seed, movimentos e partidas são coisas diferentes

| Opção | Significado | Como aumentar a quantidade |
| --- | --- | --- |
| `--seed 10000` | Identificador do sorteio, usado para reprodução | Não controla quantidade nem força do jogador |
| `train --steps 200000` | Orçamento total de movimentos de treinamento, distribuídos por várias partidas | Aumente `--steps` para treinar por mais movimentos |
| `evaluate --episodes 1000` | Quantidade de partidas de avaliação com pesos fixos | Aumente `--episodes` para medir mais partidas |
| `watch --fps 30` | Velocidade da demonstração na janela | Muda só o ritmo de exibição |

Uma partida de 977 movimentos é um episódio com 977 passos. A seed 10000 pode
ser usada em uma ou em mil partidas; numa avaliação, as sementes são 10000,
10001, 10002 e assim por diante. `watch` não treina o modelo nem salva avaliações.

Para repetir a captura:

```powershell
.\.venv\Scripts\snake-rl.exe watch --agent cycle --size 8 --seed 10000
```

Para avaliar **mil partidas**, sem alterar o código:

```powershell
.\.venv\Scripts\snake-rl.exe evaluate --agent cycle --episodes 1000 --seed 10000
```

Para comparar uma rede treinada, troque o agente e informe o tamanho correto:

```powershell
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --size 4 --model runs/dqn-4-seed42/model.zip --episodes 1000 --seed 20000
```

Avaliar mais vezes melhora a medida do desempenho; não ensina a rede. Para
ensinar, use `train --steps ...`. Não existe um número universal de passos que
garanta um bom jogador. Comece pelo 4×4, acompanhe a evolução em sementes
reservadas e repita o treino com sementes diferentes antes de aumentar o mapa.

## Presets com os tamanhos do Google Snake

| Preset | Colunas × linhas | Casas | Frutas para preencher, começando com 3 segmentos | Agentes disponíveis |
| --- | --- | --- | --- | --- |
| `lab-8` (padrão) | 8×8 | 64 | 61 | `cycle`, `shortcut`, `random`, `dqn` |
| `google-small` | 10×9 | 90 | 87 | `cycle`, `shortcut`, `random`, `dqn` |
| `google-normal` | 17×15 | 255 | 252 | `random`, `dqn` |
| `google-large` | 24×21 | 504 | 501 | `cycle`, `shortcut`, `random`, `dqn` |

Dimensões conferidas na documentação do projeto comunitário
[Google Snake Wall Solver](https://github.com/DarkSnakeGang/GoogleSnakeWallSolver/blob/main/README.md#board-sizes).
São **presets do nosso simulador local**, com paredes e uma fruta por vez. Eles
não controlam o Google Snake no navegador nem reproduzem seus modos especiais,
gráficos, posição inicial ou gerador de frutas. A mesma seed não corresponde a
uma partida do jogo do Google.

```powershell
.\.venv\Scripts\snake-rl.exe watch --preset google-small --agent cycle
.\.venv\Scripts\snake-rl.exe watch --preset google-large --agent cycle --fps 60
.\.venv\Scripts\snake-rl.exe watch --preset google-normal --agent random
```

**O Normal é ímpar × ímpar:** não existe ciclo Hamiltoniano nesse retângulo com
essas regras. O jogo e o treino funcionam, mas o agente `cycle` é recusado com
uma explicação. Preencher 255 casas por outro percurso é possível; ainda não
demonstramos um agente que faça isso consistentemente. O planejador BFS é uma
alternativa do piloto visual. O agente `shortcut` já implementa atalhos que
preservam a ordem circular no simulador; veja a [comparação](docs/RESULTADOS-LAB.md).

Para iniciar um experimento no Normal, depois de entender o laboratório menor:

```powershell
.\.venv\Scripts\snake-rl.exe train --preset google-normal --steps 200000 --seed 42 --out runs/google-normal-seed42
.\.venv\Scripts\snake-rl.exe evaluate --preset google-normal --agent dqn --model runs/google-normal-seed42/model.zip --episodes 100
```

O modelo guarda largura e altura e precisa ser avaliado no mesmo tabuleiro.
Alterar `--size` ou `--preset` exige um treino novo nesta versão. `--size` e
`--preset` são alternativas; não use os dois no mesmo comando. A memória de
treino cresce com a área do mapa, assim como a dificuldade do problema.

## Primeiro experimento

1. Rode os testes e compare os agentes no tabuleiro 8×8:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\snake-rl.exe evaluate --agent random --episodes 100 --out runs/random-8.json
.\.venv\Scripts\snake-rl.exe evaluate --agent cycle --episodes 100 --out runs/cycle-8.json
```

2. Faça um treino curto no 4×4 para verificar a integração:

```powershell
.\.venv\Scripts\snake-rl.exe train --size 4 --steps 1200 --learning-starts 256 --out runs/smoke
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --size 4 --model runs/smoke/model.zip --episodes 20
```

Esse teste verifica treino, salvamento e carregamento. **Não é um treinamento suficiente para demonstrar competência.** Use uma pasta nova a cada treino; o comando recusa sobrescrever uma execução existente.

3. Comece a investigar aprendizado em um tabuleiro pequeno:

```powershell
.\.venv\Scripts\snake-rl.exe train --size 4 --steps 200000 --seed 42 --out runs/dqn-4-seed42
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --size 4 --model runs/dqn-4-seed42/model.zip --episodes 100 --seed 10000 --out runs/dqn-4-seed42/evaluation.json
.\.venv\Scripts\snake-rl.exe watch --agent dqn --size 4 --model runs/dqn-4-seed42/model.zip
```

Repita com sementes de treino diferentes, como 43 e 44, usando pastas novas. Compare também `random` e `cycle` com `--size 4` e as mesmas sementes de avaliação. A quantidade de passos é um orçamento experimental, sem garantia de vitória ou prazo fixo. O modelo só aceita o tamanho de tabuleiro usado em seu treinamento.

## Como o agente aprende

```mermaid
flowchart LR
    A[Estado completo do Snake] --> B[Rede DQN]
    B --> C[Frente, esquerda ou direita]
    C --> D[Simulador sem gráficos]
    D --> E[Recompensa e próximo estado]
    E --> F[Memória de experiências]
    F --> G[Atualização da rede]
    G --> B
    D --> A
```

- **Observação:** três planos achatados com ordem dos segmentos, cabeça e comida; mais direção e contador de passos sem comer. A cauda tem valor `1 / (largura × altura)`, e cada segmento seguinte aumenta esse valor. Isso permite distinguir a ordem em que o corpo libera espaço.
- **Ações relativas:** `0` frente, `1` esquerda, `2` direita. Não existe meia-volta instantânea. Não usamos máscara de ações: o agente pode colidir e aprender com a penalidade.
- **Recompensas:** +1 por fruta, −1 por colisão, +10 pela última fruta que preenche o tabuleiro, zero pelos demais movimentos. O bônus final substitui o +1 daquela fruta.
- **Fim natural:** colisão ou vitória (`terminated`). Após `4 × largura × altura` movimentos sem comer, interrompemos o episódio por limite (`truncated`). Não damos recompensa por sobreviver parado em ciclos.
- **Regras iniciais:** tabuleiros com largura e altura de pelo menos 4, paredes fechadas, três segmentos iniciais e uma fruta por vez. Nos tabuleiros que admitem ciclo, o início já é alinhado a ele. A fruta nasce somente em casas livres.
- **Treino:** DQN do Stable-Baselines3, MLP com duas camadas de 128 unidades, memória de 50 mil transições e execução em CPU. Não há adversário nem self-play.

O limite sem comer encerra loops, mas o agente ainda pode aprender comportamentos ruins. Caso isso aconteça, avalie as trajetórias e as métricas antes de mudar as recompensas.

## O que medir

`evaluate` salva resultados por partida e informa média de frutas, ocupação do tabuleiro, passos e taxa de vitória. Vitória significa ocupação de 100%. O retorno de recompensa sozinho não basta para comparar competência. `mean_steps` inclui derrotas e interrupções: menos passos pode significar apenas morrer antes.

As sementes de avaliação começam em 10000 por padrão. Para comparar versões, mantenha as mesmas regras, tamanho e sementes. Separe um novo conjunto final, por exemplo a partir de 20000, depois de ajustar os experimentos; consultar o mesmo conjunto repetidamente o transforma em validação.

Cada treino salva `config.json` com versões e configuração, `train.monitor.csv` com resultados dos episódios, checkpoints a cada 10 mil passos e `model.zip`. Interromper com Ctrl+C salva o progresso. A primeira versão não implementa retomada exata do treino nem salva o replay buffer. Sementes ajudam a reproduzir resultados, mas versões e hardware também podem influenciar o treinamento.

## Onde os resultados são salvos

| Arquivo ou pasta | Conteúdo | Atualização |
| --- | --- | --- |
| `benchmarks/initial-validation.json` | Registro consolidado da primeira validação: aleatório, ciclo e treino DQN curto | Histórico versionado; novos comandos não o atualizam |
| `runs/evaluations/<data>-<agente>-<largura>x<altura>.json` | Relatório de uma nova avaliação, com cada partida e suas métricas | Criado automaticamente por `evaluate` sem `--out` |
| Caminho passado em `evaluate --out ...` | Mesmo relatório, com nome escolhido por você | Cria arquivo novo; recusa sobrescrever outro |
| Pasta passada em `train --out ...` | Modelo, configuração, logs por episódio e checkpoints | Pertence àquela execução de treino |

Exemplo com nome escolhido:

```powershell
.\.venv\Scripts\snake-rl.exe evaluate --preset google-small --agent cycle --episodes 1000 --out runs/evaluations/google-small-1000.json
```

O terminal imprime o caminho completo do JSON ao terminar. Os relatórios novos
usam `schema_version: 2` e incluem `width`, `height` e `preset`. O campo legado
`size` só tem valor para quadrados. Dentro de `results` ficam a seed, frutas
(`score`), movimentos (`steps`), resultado (`reason`), vitória (`is_success`) e
outras métricas de cada partida. O registro inicial permanece em seu formato
original. `runs/` é ignorada pelo Git; só resultados escolhidos para publicação
devem ser promovidos a `benchmarks/`.

## Estrutura

O [piloto do Google](docs/PILOTO-GOOGLE.md) lê a tela, acompanha a cobra e envia
setas. Os estudos do [detector por pixels](docs/VISAO-COMPUTACIONAL.md) e da
[reconstrução temporal](docs/LEITURA-TEMPORAL.md) mostram como a leitura da
arena evoluiu até o controle de partidas completas.

O [teste real com maçã e curva](docs/CAPTURA-CONTINUA.md) acrescenta 27 prints,
correção da direção pelo pescoço e auditoria dos intervalos e do placar.

A [leitura do placar no próprio print](docs/PLACAR-NO-PRINT.md) corrige a
associação com leituras posteriores. Os perfis históricos 0/1 e 0/1/2 foram
preservados. O [piloto ao vivo](docs/PILOTO-GOOGLE.md) usa agora
`calibrations/google-score-all.json`, com os dez dígitos e tolerância limitada.

```text
src/snake_rl/core.py     Regras independentes de bibliotecas de IA
src/snake_rl/boards.py   Dimensões, presets e compatibilidade com ciclos
src/snake_rl/env.py      Interface Gymnasium e observações
src/snake_rl/cli.py      Treinamento, avaliação e comandos
src/snake_rl/viewer.py   Visualização em Tkinter
src/snake_rl/browser.py  Captura e controle da janela do Google
src/snake_rl/live.py     Rastreamento visual e decisões do piloto
src/snake_rl/planner.py  Ciclo e busca em largura no navegador
src/snake_rl/google_dqn.py  Carregamento da rede 10×9 para o Google
tests/                  Regras, treino, visão, controle e evidências
.github/workflows/      Testes e treino curto no GitHub Actions
```

## Resultados desta versão

| Ambiente | Jogador | Resultado observado |
| --- | --- | --- |
| [Simulador 10×9](docs/RESULTADOS-LAB.md) | Ciclo e ciclo com atalhos | Cada agente venceu 100 de 100 partidas. Os atalhos reduziram a média de movimentos em 7,02%. |
| [Simulador 4×4 e 10×9](docs/RESULTADOS-LAB.md) | DQN treinado separadamente por tamanho | Em 100 partidas por modelo, houve 1 vitória no 4×4 e nenhuma no 10×9. |
| [Google pequeno](docs/PILOTO-GOOGLE.md) | Ciclo programado | Duas vitórias em tempo real e três no modo assistido, com 87 maçãs cada. |
| [Google pequeno](docs/DQN-GOOGLE.md) | DQN 10×9 | A rede fez 2 maçãs em tempo real e 13 no modo assistido. As duas sessões terminaram quando ela propôs uma colisão. |

As partidas no navegador demonstram o funcionamento na configuração calibrada.
Ainda há poucas partidas para estimar uma taxa de vitória no Google. A
[validação inicial](benchmarks/initial-validation.json) permanece disponível
para acompanhar a evolução do projeto.

### Estudos futuros

O próximo experimento de aprendizado seria repetir os treinos com sementes
diferentes, publicar as curvas de aprendizado e investigar as falhas do DQN
em outros tamanhos. O [manual](docs/MANUAL.md) mostra como usar os modelos
incluídos e reproduzir as avaliações atuais.

## GitHub

Esta pasta tem seu próprio repositório Git local e histórico de commits, separado do histórico do bot de Telegram. Ela ainda está fisicamente dentro da pasta do bot. Execute os comandos Git a partir de `snake-rl/` para operar no projeto correto. O remoto `origin` aponta para [VictorSamuell/SNAKE-RL](https://github.com/VictorSamuell/SNAKE-RL), cuja branch padrão atual é `codex/initial-lab`.

Nesta instalação, o Git do bot ignora `/snake-rl/` por meio de sua configuração local `.git/info/exclude`. Essa exclusão não altera os arquivos versionados do bot nem o controle de versão interno do Snake.

No VS Code, abra a pasta `snake-rl` como projeto. O arquivo `.vscode/settings.json`
impede a abertura automática de repositórios das pastas superiores e inclui o
repositório atual na busca. Se uma janela já aberta ainda mostrar os commits do
Telegram, execute **Developer: Reload Window** pela paleta (`Ctrl+Shift+P`).
Na barra inferior deve aparecer a branch do Snake, atualmente `codex/initial-lab`.
Não é necessário remover remotos, apagar `.git` ou reescrever o histórico.

O workflow deste repositório define testes para pushes e pull requests; seus resultados ficam na aba Actions do GitHub. Ele não é um workflow do bot. `.venv/` e `runs/` ficam fora do controle de versão. Se mover o projeto, recrie o ambiente virtual no novo caminho, pois a instalação editável e os executáveis podem guardar caminhos absolutos.

Referências: [Gymnasium: ambientes próprios](https://gymnasium.farama.org/introduction/create_custom_env/) · [Stable-Baselines3: DQN](https://stable-baselines3.readthedocs.io/en/master/modules/dqn.html).
