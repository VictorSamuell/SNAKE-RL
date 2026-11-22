# Snake RL Lab

Um laboratório de aprendizado por reforço: construir um Snake confiável, treinar uma rede neural e medir o que ela realmente aprendeu.

Para estudar a implementação, siga o [guia de leitura do código](docs/COMO-FUNCIONA.md). Funções, classes, testes e configurações possuem comentários explicativos em português.

**Estado do projeto:** primeira versão funcional. O agente de ciclo é uma estratégia programada que preenche o tabuleiro nas regras atuais. O DQN é um experimento de aprendizado; a existência de um modelo salvo não significa que ele aprendeu a vencer.

## Comece aqui

Python 3.11 ou superior. No PowerShell, dentro desta pasta:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\snake-rl.exe watch --agent cycle
```

A janela permite pausar com **Espaço**, iniciar outra partida com **R** e sair com **Esc**. O ciclo percorre um caminho seguro, sem aprendizado. Depois experimente `watch --agent random` para observar a referência inicial.

Os comandos abaixo usam `snake-rl`. No Windows, você pode substituí-lo por `.\.venv\Scripts\snake-rl.exe`, sem ativar o ambiente. Em Linux/macOS, ative com `source .venv/bin/activate`. O visualizador usa Tkinter, incluído normalmente no instalador oficial do Python para Windows; no Linux pode ser necessário instalar o pacote do sistema `python3-tk`.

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

- **Observação:** três planos achatados com ordem dos segmentos, cabeça e comida; mais direção e contador de passos sem comer. A cauda tem valor `1 / tamanho²`, e cada segmento seguinte aumenta esse valor. Isso permite distinguir a ordem em que o corpo libera espaço.
- **Ações relativas:** `0` frente, `1` esquerda, `2` direita. Não existe meia-volta instantânea. Não usamos máscara de ações: o agente pode colidir e aprender com a penalidade.
- **Recompensas:** +1 por fruta, −1 por colisão, +10 pela última fruta que preenche o tabuleiro, zero pelos demais movimentos. O bônus final substitui o +1 daquela fruta.
- **Fim natural:** colisão ou vitória (`terminated`). Após `4 × tamanho²` movimentos sem comer, interrompemos o episódio por limite (`truncated`). Não damos recompensa por sobreviver parado em ciclos.
- **Regras iniciais:** tabuleiros quadrados pares a partir de 4×4, paredes fechadas, três segmentos iniciais, uma fruta por vez e início fixo alinhado ao ciclo. A fruta nasce somente em casas livres.
- **Treino:** DQN do Stable-Baselines3, MLP com duas camadas de 128 unidades, memória de 50 mil transições e execução em CPU. Não há adversário nem self-play.

O limite sem comer encerra loops, mas o agente ainda pode aprender comportamentos ruins. Caso isso aconteça, avalie as trajetórias e as métricas antes de mudar as recompensas.

## O que medir

`evaluate` salva resultados por partida e informa média de frutas, ocupação do tabuleiro, passos e taxa de vitória. Vitória significa ocupação de 100%. O retorno de recompensa sozinho não basta para comparar competência.

As sementes de avaliação começam em 10000 por padrão. Para comparar versões, mantenha as mesmas regras, tamanho e sementes. Separe um novo conjunto final, por exemplo a partir de 20000, depois de ajustar os experimentos; consultar o mesmo conjunto repetidamente o transforma em validação.

Cada treino salva `config.json` com versões e configuração, `train.monitor.csv` com resultados dos episódios, checkpoints a cada 10 mil passos e `model.zip`. Interromper com Ctrl+C salva o progresso. A primeira versão não implementa retomada exata do treino nem salva o replay buffer. Sementes ajudam a reproduzir resultados, mas versões e hardware também podem influenciar o treinamento.

## Estrutura

```text
src/snake_rl/core.py     Regras independentes de bibliotecas de IA
src/snake_rl/env.py      Interface Gymnasium e observações
src/snake_rl/cli.py      Treinamento, avaliação e comandos
src/snake_rl/viewer.py   Visualização em Tkinter
tests/                  Regras, determinismo e integração Gymnasium
.github/workflows/      Testes e treino curto no GitHub Actions
```

## Próximos marcos

Validação inicial local: **14 testes passaram**. Nas sementes de avaliação 10000–10099, o agente aleatório fez 0,07 fruta por partida e 0/100 vitórias no 8×8; o ciclo fez 61 frutas e 100/100 vitórias. O treino DQN de integração (1200 passos, 4×4) fez 0,05 fruta por partida e 0/20 vitórias. Os tamanhos são diferentes: esses números do DQN verificam a integração, não constituem uma comparação com os agentes no 8×8. Resultados por partida e versões estão em [benchmarks/initial-validation.json](benchmarks/initial-validation.json).

- [x] Simulador sem gráficos, seeds e testes dos casos críticos.
- [x] Agentes aleatório e ciclo seguro para comparação.
- [x] Interface DQN, avaliação em JSON e visualizador.
- [ ] Demonstrar aprendizado consistente no 4×4 com três sementes de treino.
- [ ] Publicar curvas de aprendizado e resultados, incluindo falhas.
- [ ] Evoluir para 6×6 e 8×8 e investigar onde o DQN falha.
- [ ] Comparar observações e algoritmos sem misturar regras ou sementes de teste.
- [ ] Preparar uma demonstração curta e uma versão publicada no GitHub.

A meta de engenharia desta etapa é ter uma experiência reproduzível de ponta a ponta. O critério de aprendizado seguinte é superar o agente aleatório de forma consistente em sementes reservadas. A taxa de preenchimento completo será medida separadamente.

## GitHub

Esta pasta tem seu próprio repositório Git local e histórico de commits, separado do histórico do bot de Telegram. Ela ainda está fisicamente dentro da pasta do bot. Execute os comandos Git a partir de `snake-rl/` para operar no projeto correto. Nenhum remoto do Snake foi configurado e os commits ainda não foram enviados ao GitHub.

Nesta instalação, o Git do bot ignora `/snake-rl/` por meio de sua configuração local `.git/info/exclude`. Essa exclusão não altera os arquivos versionados do bot nem o controle de versão interno do Snake.

O workflow interno será executado quando este repositório for publicado no GitHub; ele não é um workflow do bot. `.venv/` e `runs/` ficam fora do controle de versão. Se mover o projeto, recrie o ambiente virtual no novo caminho, pois a instalação editável e os executáveis podem guardar caminhos absolutos. Escolha a licença antes da publicação.

Referências: [Gymnasium: ambientes próprios](https://gymnasium.farama.org/introduction/create_custom_env/) · [Stable-Baselines3: DQN](https://stable-baselines3.readthedocs.io/en/master/modules/dqn.html).
