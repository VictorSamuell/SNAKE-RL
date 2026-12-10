# Manual do Snake RL Lab

Este repositório permite observar agentes jogando Snake, treinar uma rede neural,
comparar resultados e executar um bot visual no Google Snake. Os exemplos abaixo
usam PowerShell no Windows, sempre a partir da pasta `snake-rl`.

O jogador que venceu no Google usa um ciclo programado. O DQN aprende no
simulador e pode ser executado no navegador com um modelo 10×9 compatível.
Essa opção é experimental e não tem as vitórias publicadas do ciclo.

## Índice

- [Preparar e abrir o projeto](#preparar-e-abrir-o-projeto)
- [Escolher o que executar](#escolher-o-que-executar)
- [Assistir aos jogadores locais](#assistir-aos-jogadores-locais)
- [Escolher o tabuleiro](#escolher-o-tabuleiro)
- [Usar a rede neural já incluída](#usar-a-rede-neural-já-incluída)
- [Treinar uma nova rede neural](#treinar-uma-nova-rede-neural)
- [Avaliar e comparar agentes](#avaliar-e-comparar-agentes)
- [Executar o bot no Google](#executar-o-bot-no-google)
- [Encontrar modelos e resultados](#encontrar-modelos-e-resultados)
- [Analisar imagens e reproduzir registros](#analisar-imagens-e-reproduzir-registros)
- [Usar o serviço de decisões por arquivos](#usar-o-serviço-de-decisões-por-arquivos)
- [Programar usando o laboratório](#programar-usando-o-laboratório)
- [Executar testes e trabalhar com Git](#executar-testes-e-trabalhar-com-git)
- [Resolver problemas comuns](#resolver-problemas-comuns)
- [Entender os limites e estudar o código](#entender-os-limites-e-estudar-o-código)

## Preparar e abrir o projeto

Se você já tem esta instalação, abra `snake-rl` no VS Code e use **Terminal →
Novo Terminal**. Se o terminal estiver na pasta do bot de Telegram, entre em:

```powershell
cd .\snake-rl
```

Na instalação original, o caminho completo é:

```powershell
cd "C:\Users\Windows\Documents\Codex\2026-10-04\1-downloader-de-m-dia-port\outputs\telegram-media-bot\snake-rl"
```

Para baixar em outro computador, escolha uma pasta de trabalho e execute:

```powershell
git clone https://github.com/VictorSamuell/SNAKE-RL.git snake-rl
cd snake-rl
```

Use Python 3.11 ou superior. Em uma instalação nova:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[browser-control]"
.\.venv\Scripts\python.exe -m playwright install chromium
```

Isso instala o laboratório, leitura de imagens e controle do navegador. O
Chromium instalado pelo Playwright é usado em uma sessão própria. Para usar
somente o laboratório, `pip install -e .` basta; `.[browser]` acrescenta leitura
de imagens e atende aos testes de visão, sem instalar o navegador.

Não é preciso ativar a `.venv`: os exemplos chamam seus executáveis diretamente.
O `-e` instala em modo editável; alterações em `src/` passam a valer nas próximas
execuções. Mudanças nas dependências ou nos executáveis exigem reinstalar o pacote.

Em Linux/macOS, a preparação equivalente é:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[browser-control]"
python -m playwright install chromium
```

Com o ambiente ativo, use `python`, `snake-rl` e `snake-google` no lugar dos
caminhos Windows. A janela local depende de Tkinter; algumas instalações Linux
precisam do pacote `python3-tk`. As partidas reais do Google publicadas foram
validadas no Windows, no layout documentado.

## Escolher o que executar

| Quero fazer | Comando ou recurso |
| --- | --- |
| Ver uma estratégia segura no jogo local | `snake-rl watch --agent cycle` |
| Ver o ciclo local com atalhos | `snake-rl watch --agent shortcut` |
| Ver escolhas aleatórias | `snake-rl watch --agent random` |
| Ver uma rede salva jogar | `snake-rl watch --agent dqn --size 4 --model models/dqn-4-seed42-200k.zip` |
| Ensinar uma rede nova | `snake-rl train` |
| Medir várias partidas sem treinar | `snake-rl evaluate` |
| Jogar no Google em tempo real | `snake-google --auto-setup --clock-mode realtime` |
| Jogar no Google com relógio assistido | `snake-google --auto-setup` |
| Usar a rede neural no Google | `snake-google --auto-setup --agent dqn --model models/dqn-google-small-seed42-200k.zip --clock-mode realtime` |
| Investigar imagens e falhas | Módulos de análise descritos neste manual |

Esses comandos são escritos de forma curta na tabela; os exemplos completos
abaixo funcionam sem ativar o ambiente. `watch` é um visualizador de agentes,
não um modo para dirigir a cobra manualmente pelas setas.

## Assistir aos jogadores locais

```powershell
.\.venv\Scripts\snake-rl.exe watch --agent cycle
.\.venv\Scripts\snake-rl.exe watch --agent shortcut --preset google-small --fps 30
.\.venv\Scripts\snake-rl.exe watch --agent random --size 8
```

Execute um exemplo por vez. O primeiro abre o tabuleiro 8×8. O segundo usa o
tabuleiro 10×9 do simulador, com atalhos e 30 movimentos por segundo solicitados
ao visualizador. O ritmo efetivo também depende do processamento e do desenho.

| Tecla na janela | Efeito |
| --- | --- |
| Espaço | Pausar ou continuar |
| R | Iniciar outra partida |
| Esc | Fechar |

`watch` não treina e não salva relatórios de avaliação. `--fps` muda a velocidade
de exibição; não melhora o agente. Para reproduzir o exemplo inicial de 61
frutas no 8×8:

```powershell
.\.venv\Scripts\snake-rl.exe watch --agent cycle --size 8 --seed 10000
```

Opções de `watch`: `--agent` (`random`, `cycle`, `shortcut`, `dqn`; padrão
`cycle`), `--size` ou `--preset`, `--model`, `--seed` (10000) e `--fps` (12).
O caminho `--model` é obrigatório apenas para `dqn`.

## Escolher o tabuleiro

| Preset | Dimensões | Máximo de frutas | Agentes locais |
| --- | --- | ---: | --- |
| `lab-8` | 8×8 | 61 | Todos |
| `google-small` | 10×9 | 87 | Todos |
| `google-normal` | 17×15 | 252 | `random`, `dqn` |
| `google-large` | 24×21 | 501 | Todos |

Os máximos consideram o início com três segmentos. Os presets reproduzem
dimensões no simulador; não abrem o Google nem copiam seus sorteios e modos.

Use `--size 4`, `--size 6` etc. para quadrados personalizados, com lado mínimo
4. Não combine `--size` e `--preset`. Sem ambos, o padrão é `lab-8`.
Retângulos personalizados podem ser criados pela API Python `Board(largura,
altura)`; não há opções `--width` e `--height` na CLI.

`cycle` e `shortcut` exigem pelo menos um lado par. O Normal 17×15 não admite
o ciclo fechado usado por esses jogadores. Um DQN também precisa ser carregado
no mesmo tamanho e geometria em que foi treinado.

## Usar a rede neural já incluída

Não é necessário treinar para experimentar o modelo distribuído:

```powershell
.\.venv\Scripts\snake-rl.exe watch --agent dqn --size 4 --model models/dqn-4-seed42-200k.zip --fps 8
```

Esse modelo foi treinado por 200 mil movimentos no 4×4. Na avaliação publicada,
obteve 9,07 frutas em média e venceu 1 de 100 partidas. Serve para estudar o
aprendizado, mas não é um jogador consistentemente vencedor.

Para repetir a avaliação:

```powershell
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --size 4 --model models/dqn-4-seed42-200k.zip --episodes 100 --seed 20000
```

Veja [modelo e procedência](../models/README.md) e [comparação dos agentes](RESULTADOS-LAB.md).

## Treinar uma nova rede neural

Um teste curto verifica treino, salvamento e carregamento:

```powershell
.\.venv\Scripts\snake-rl.exe train --size 4 --steps 1200 --learning-starts 256 --out runs/meu-teste-01
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --size 4 --model runs/meu-teste-01/model.zip --episodes 20
```

Esse orçamento curto não demonstra competência. Para fazer um experimento maior:

```powershell
.\.venv\Scripts\snake-rl.exe train --size 4 --steps 200000 --seed 42 --threads 1 --out runs/meu-dqn-01
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --size 4 --model runs/meu-dqn-01/model.zip --episodes 100 --seed 20000
.\.venv\Scripts\snake-rl.exe watch --agent dqn --size 4 --model runs/meu-dqn-01/model.zip
```

| Opção de `train` | Padrão | O que controla |
| --- | --- | --- |
| `--size` / `--preset` | `lab-8` | Geometria; explicite 4×4 nos primeiros experimentos |
| `--steps` | 200000 | Orçamento de movimentos, somando várias partidas |
| `--seed` | 42 | Inicialização dos sorteios do treino |
| `--learning-starts` | 2000 | Coleta inicial antes das atualizações dos pesos |
| `--threads` | 1 | Threads de cálculo do PyTorch |
| `--out` | Pasta com data em `runs/` | Diretório novo para a execução |

Para treinar mais, aumente `--steps` em **uma nova execução e uma nova pasta**:

```powershell
.\.venv\Scripts\snake-rl.exe train --size 4 --steps 500000 --seed 42 --threads 1 --out runs/meu-dqn-500k-01
```

Esse comando começa outra rede do zero. A CLI não oferece `--resume` nem usa
`--model` para continuar treino. `Ctrl+C`, depois de iniciado o treinamento,
salva a rede atual e marca a execução como interrompida. Encerrar o processo à
força não dá a mesma garantia. Checkpoints são salvos a cada 10 mil passos;
não incluem o replay buffer e não permitem retomada exata do experimento.

O treino usa CPU. Não há opção `--device cuda` nesta CLI. Não é necessário
ter GPU. Mais passos levam mais tempo; mapas maiores aumentam memória e
dificuldade. A memória de experiências tem capacidade de 50 mil transições,
então ela não cresce indefinidamente com `--steps`.

Os hiperparâmetros fixos ficam em `train()` de [cli.py](../src/snake_rl/cli.py):
taxa de aprendizado `1e-4`, lote 64, desconto `0.99`, uma atualização a cada
quatro passos e rede com camadas `[128, 128]`. Alterá-los exige editar o código
e iniciar um experimento novo. Mais treino, sozinho, não garante mais vitórias.

## Avaliar e comparar agentes

`evaluate` executa partidas sem janela e sem modificar pesos. Sem `--out`,
salva automaticamente um JSON em `runs/evaluations/`.

```powershell
.\.venv\Scripts\snake-rl.exe evaluate --agent random --size 4 --episodes 100 --seed 20000
.\.venv\Scripts\snake-rl.exe evaluate --agent cycle --size 4 --episodes 100 --seed 20000
.\.venv\Scripts\snake-rl.exe evaluate --agent shortcut --size 4 --episodes 100 --seed 20000
```

Para medir mil partidas e escolher o arquivo:

```powershell
.\.venv\Scripts\snake-rl.exe evaluate --agent shortcut --preset google-small --episodes 1000 --seed 20000 --out runs/avaliacao-atalhos-1000-01.json
```

Opções: `--agent` (padrão `random`), `--size` ou `--preset`, `--model`,
`--episodes` (100), `--seed` (10000) e `--out`. Cada partida usa uma seed a
partir da inicial: 20000, 20001, 20002 etc.

| Campo do JSON | Como interpretar |
| --- | --- |
| `episodes` | Quantidade de partidas |
| `wins`, `win_rate` | Vitórias e proporção de vitórias, entre 0 e 1 |
| `mean_score` | Média de frutas |
| `mean_occupancy` | Fração média ocupada do tabuleiro |
| `mean_steps` | Média de movimentos, incluindo derrotas e interrupções |
| `results` | Resultado individual, seed, motivo de término e recompensa |

Morrer cedo também reduz movimentos. Compare velocidade junto de vitórias e
pontuação. Use o mesmo tabuleiro e conjunto de sementes entre agentes, mas
lembre que ações diferentes alteram as casas livres e podem alterar as frutas
sorteadas. A seed não obriga trajetórias diferentes a receberem maçãs iguais.

Para inspecionar um relatório no PowerShell:

```powershell
$relatorioSnake = Get-Content runs/avaliacao-atalhos-1000-01.json -Raw | ConvertFrom-Json
$relatorioSnake | Select-Object agent, episodes, wins, win_rate, mean_score, mean_steps
$relatorioSnake.results | Select-Object -First 5
```

## Executar o bot no Google

O comando abaixo abre uma janela própria, prepara a partida e começa a jogar:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --clock-mode realtime
```

Use mapa pequeno, velocidade tartaruga, uma maçã, paredes e aparência pixel.
O menu é preparado pelo comando. Não altere zoom, aparência ou tamanho da
janela durante a execução. O viewport calibrado é 1105×893 e a arena é
`[263, 221, 580, 522]`. Ele não assume o controle de uma aba pessoal já aberta.

As duas partidas completas publicadas fizeram 87 maçãs em aproximadamente
5min21s e 5min31s. Isso é uma amostra, não garantia para toda execução.

![Segunda vitória em tempo real com 87 maçãs](images/google/stream-validation/stream-validation-01/last.jpg)

Para usar o relógio assistido:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --clock-mode stepped
```

Nesse modo, o jogo pausa entre capturas e avança 64 ms virtuais por vez. Ele tem
três vitórias completas arquivadas, mas não representa tempo real. `stepped`
também é o padrão quando `--clock-mode` é omitido.

O terminal informa o placar a cada cinco frutas. `Ctrl+C` interrompe; a janela
dedicada fecha ao terminar. O bot não treina nem melhora os pesos enquanto joga.

| Opção de `snake-google` | Padrão | Uso |
| --- | --- | --- |
| `--auto-setup` | Desativado | Preparar menu e iniciar automaticamente |
| `--agent` | `cycle` | `cycle`, `bfs` ou `dqn`; `shortcut` não é opção aqui |
| `--model` | Sem modelo | Obrigatório somente para `dqn`; exige rede 10×9 |
| `--clock-mode` | `stepped` | `realtime` ou `stepped` |
| `--seconds` | 600 | Limite de tempo real da sessão, em segundos |
| `--capture-backend` | `auto` | `screencast` em tempo real; `screenshot` no assistido |
| `--frame-ms` | 64 | Avanço virtual no assistido, entre 16 e 80 ms |
| `--save-every` | 10 | Amostragem de prints; teclas, mudança de placar e parada são preservadas |
| `--out` | `runs/google/<data-hora>/` | Pasta nova da sessão |
| `--config` | `examples/google-small-live.json` | Geometria, aparência, início e limites do piloto |
| `--score-profile` | `calibrations/google-score-all.json` | Perfil de leitura dos dígitos 0–9 |

Para uma sessão curta de diagnóstico, guardando todos os prints:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --clock-mode realtime --seconds 30 --save-every 1 --out runs/google-diagnostico-01
```

Trinta segundos não são suficientes para esperar uma vitória completa. Guardar
todos os frames consome mais disco. Para experimentar a outra estratégia:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --agent bfs --clock-mode realtime --seconds 60
```

BFS procura caminhos e verifica possibilidades de fuga; não tem a garantia
matemática do ciclo. As vitórias publicadas pertencem ao `cycle`.

`--capture-backend screenshot` permite comparar capturas individuais com o
fluxo contínuo. `screencast` não pode ser combinado com `stepped`.
`--frame-ms` não altera a velocidade no modo `realtime`.

Sem `--auto-setup`, configure as opções na janela aberta, clique Jogar e deixe
a cobra parada, sem setas. Volte ao terminal e pressione Enter. Alterar apenas
`--config` não cria suporte automático a outro mapa; o piloto valida pequeno
e tartaruga. Não há `--preset` nem `--fps` no comando do Google.

Leia [Piloto Google](PILOTO-GOOGLE.md) para detalhes de sincronização e evidências.

Para colocar a rede neural no navegador:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --agent dqn --model models/dqn-google-small-seed42-200k.zip --clock-mode realtime
```

O modelo 4×4 anterior é incompatível e será recusado. O novo 10×9 ainda erra:
o controlador para se a rede propõe colisão, sem trocar a decisão por BFS ou
ciclo. Para testar com relógio assistido, troque `realtime` por `stepped`.
Veja [DQN no Google](DQN-GOOGLE.md) para treino, avaliação e resultados.

## Encontrar modelos e resultados

| Local ou arquivo | Conteúdo |
| --- | --- |
| `models/` | Modelos 4×4 e 10×9 incluídos, com procedência |
| `runs/dqn-<data-hora>/` ou `train --out` | Execução de treino |
| `model.zip` | Rede salva para `watch`, `evaluate` e replay |
| `config.json` do treino | Seeds, dimensões, versões, estado e passos efetivos |
| `train.monitor.csv` | Episódios do treino, recompensa, comprimento e resultados |
| `checkpoints/` | Modelos intermediários do treino |
| `runs/evaluations/` ou `evaluate --out` | JSON de avaliação |
| `runs/google/<data-hora>/` ou `snake-google --out` | Sessão do navegador |
| `summary.json` do navegador | Placar confirmado, motivo, tempos e contagens |
| `events.jsonl` | Um registro JSON por linha, com decisões e tempos |
| `runtime.json`, `score-profile.json`, `config.json` do navegador | Procedência do código e configuração usada |
| Prints `.jpg` | Imagens selecionadas da sessão |
| `benchmarks/` | Resultados selecionados e publicados no Git |
| `docs/images/google/` | Evidências selecionadas, incluindo logs comprimidos `.jsonl.gz` |

Os arquivos em `runs/` são locais e ignorados pelo Git. Um push não faz backup
dos seus treinos. `models/`, `benchmarks/` e evidências selecionadas são versionados.

Os comandos de saída usam arquivos ou pastas novos para preservar o histórico.
Se repetir um exemplo com `--out`, troque o sufixo `01` por `02` etc. Para
treino, avaliação e Google, omitir `--out` permite gerar nomes automaticamente.

Para ler a sessão curta do exemplo anterior:

```powershell
Get-Content runs/google-diagnostico-01/summary.json
Get-Content runs/google-diagnostico-01/events.jsonl -Tail 5
```

`duration_limit` significa prazo encerrado, não vitória. `board_filled` informa
que o controlador confirmou o crescimento até o tamanho do mapa. As vitórias
publicadas também foram verificadas nos pixels finais, separadamente da hipótese
de corpo mantida pelo piloto. Uma interrupção do piloto não prova derrota do jogo.

## Analisar imagens e reproduzir registros

Estes módulos funcionam offline e não enviam teclas. Precisam das dependências
de `.[browser]`, já incluídas em `.[browser-control]`. Cada `--out` abaixo é novo.

### Ler o placar de uma imagem

```powershell
.\.venv\Scripts\python.exe -m snake_rl.scoreboard read docs/images/google/stream-validation/stream-validation-01/last.jpg --profile calibrations/google-score-all.json --max-score 87 --out runs/manual-placar-01.json
```

Resultado esperado: leitura aceita e valor 87. A calibração é específica do
layout. Você pode reconstruir o perfil completo a partir dos exemplos rotulados:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.scoreboard calibrate examples/google-score-labels-all.json --out runs/manual-perfil-01.json
```

Para novas aparências, é necessário fornecer imagens e rótulos compatíveis,
recalibrar e validar. O perfil não é um OCR universal. Os arquivos históricos
`google-score-01.json` e `google-score-012.json` conhecem menos dígitos; não os
substitua pelo perfil completo ao reproduzir uma experiência histórica.

### Medir cores por casa

```powershell
.\.venv\Scripts\python.exe -m snake_rl.google_adapter docs/images/google/01-inicio.jpg --rect 255 220 595 525 --preset google-normal --out runs/manual-cores-01.json
```

`--rect` significa x, y, largura e altura da arena em pixels da imagem. Esse
recorte pertence ao print histórico indicado. O relatório mede vermelho e azul
por casa; não fornece sozinho a ordem do corpo nem um estado pronto para o DQN.

### Investigar a detecção de cabeça e corpo

```powershell
.\.venv\Scripts\python.exe -m snake_rl.vision docs/images/google/03-deteccao-inicial.jpg --rect 255 220 595 525 --preset google-normal --score 0 --timestamp 0 --out runs/manual-visao-01.json
```

Nesse detector, `--score` é informado pelo usuário. A imagem histórica é
recusada por ambiguidade do corpo: `accepted: false` e código de saída 2 são
esperados. Isso é diferente do piloto atual, que acompanha uma hipótese temporal.

### Reproduzir detecções e consultar o DQN

```powershell
.\.venv\Scripts\python.exe -m snake_rl.replay examples/tracking-demo.json --out runs/manual-replay-01.json
.\.venv\Scripts\python.exe -m snake_rl.replay examples/tracking-demo.json --model models/dqn-4-seed42-200k.zip --out runs/manual-replay-dqn-01.json
```

O exemplo é sintético e 4×4. O segundo comando registra as setas que o modelo
sugeriria, sem executá-las. `--max-gap` limita o intervalo entre detecções;
o padrão é 0,20 s. Uma inconsistência interrompe o replay com código 2.

### Reproduzir imagens ao longo do tempo

```powershell
.\.venv\Scripts\python.exe -m snake_rl.temporal examples/google-temporal.json --score-profile calibrations/google-score-01.json --out runs/manual-temporal-01.json
```

O manifesto contém caminhos de imagens, tempos, recorte e corpo inicial. O
perfil restrito é intencional nesse experimento histórico. O módulo não treina
nem consulta uma rede. Veja [leitura temporal](LEITURA-TEMPORAL.md).

### Auditar atrasos de uma coleta

```powershell
.\.venv\Scripts\python.exe -m snake_rl.capture_audit docs/images/google/continuous-01/capture.json --rect 255 220 595 525 --preset google-normal --max-gap 0.20 --score-profile calibrations/google-score-01.json --out runs/manual-auditoria-01.json
```

Essa coleta tem lacunas conhecidas; código 2 é esperado. O módulo lê o formato
`capture.json` da coleta histórica. Ele não recebe diretamente `events.jsonl`
das sessões recentes. Os formatos e suas bases de tempo são diferentes.

## Usar o serviço de decisões por arquivos

Recurso avançado para desenvolver outro capturador ou transporte:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.live --config examples/google-small-live.json --score-profile calibrations/google-score-all.json --out runs/manual-servico-01 --seconds 120
```

Esse comando cria uma pasta e aguarda requisições. Não abre navegador, captura
tela ou envia teclas. Para jogar normalmente, use `snake-google`.

O cliente externo deve seguir o protocolo de [live.py](../src/snake_rl/live.py):

1. Aguardar o arquivo `ready`.
2. Publicar `frame.jpg` completo e depois `request-0.json`, usando escrita
   temporária e troca atômica para evitar leitura parcial.
3. A requisição contém `{"id": 0, "timestamp": 0.0}`. O tempo é em segundos,
   crescente e compatível com os limites da configuração.
4. Aguardar `response-0.json`, que contém a decisão e eventualmente `key`.
5. Se for aplicar a tecla, o transporte externo é responsável por isso.
6. Só depois publicar o próximo frame e `request-1.json`, seguindo IDs consecutivos.

O serviço arquiva frames e decisões em `events.jsonl`. Para solicitar o fim,
crie `stop.signal` na pasta da sessão; ele também termina no prazo ou numa
decisão terminal. Não há resumo idêntico ao `summary.json` do cliente completo.
O agente vem da configuração; se `agent` estiver ausente, `VisualPilot` usa
BFS. `snake-google` define explicitamente seu padrão como ciclo.

## Programar usando o laboratório

Você pode importar as regras sem abrir janela. Salve este exemplo em um arquivo
Python e execute com `.\.venv\Scripts\python.exe caminho-do-arquivo.py`:

```python
from snake_rl.boards import Board
from snake_rl.core import SnakeGame, CycleAgent

# Regras e jogador são objetos separados.
tabuleiro = Board(10, 9)
jogo = SnakeGame(board=tabuleiro)
agente = CycleAgent(board=tabuleiro)
jogo.reset(seed=42)

while not jogo.done:
    acao = agente.act(jogo)
    transicao = jogo.step(acao)

print(jogo.reason, jogo.score, jogo.steps)
```

`SnakeGame.reset()` reinicia com três segmentos. `step()` recebe 0 (frente),
1 (esquerda) ou 2 (direita) e retorna recompensa, término e motivo.
Para integrar outra biblioteca de RL, use `SnakeEnv`: `reset()` retorna
`(observação, info)` e `step()` retorna `(observação, recompensa, terminated,
truncated, info)`. `terminated` inclui colisão/vitória; `truncated` é o limite
de movimentos sem comida. A observação tem `3 × área + 5` números.

Para criar um jogador programado, implemente a escolha de ação e depois
registre a opção em `make_policy()` e no parser de `cli.py`. Verifique também
os nomes no visualizador. Para mudar regras ou recompensas, comece em `core.py`
e adapte os testes. Modelos antigos foram treinados com regras e observações
específicas; uma mudança pode exigir novo treinamento.

## Executar testes e trabalhar com Git

Com as dependências de visão instaladas:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Para testar somente o simulador:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_core.py -v
```

Os testes incluem regras, Gymnasium, visão, placar, transporte, replay e
integridade das evidências publicadas. A suíte não abre o Google para jogar
uma partida nova. O workflow [.github/workflows/tests.yml](../.github/workflows/tests.yml)
também faz treinos curtos e carregamento de modelos em Windows e Linux.

Dentro da pasta `snake-rl`, confirme o repositório e examine mudanças:

```powershell
git rev-parse --show-toplevel
git status
git diff
git log -5 --oneline
```

O caminho retornado deve terminar em `snake-rl`. Para desenvolver em uma nova
branch, use um nome ainda não existente:

```powershell
git switch -c codex/minha-melhoria
```

Depois de editar e verificar os arquivos, adicione apenas os caminhos desejados.
Exemplo para uma alteração neste manual:

```powershell
git add docs/MANUAL.md
git commit -m "docs: esclarece comandos do manual"
git push -u origin codex/minha-melhoria
```

Commits registram alterações localmente; push envia ao GitHub. Nas execuções
seguintes da mesma branch, `git push` usa o destino configurado. Confira o
resultado na aba Actions do repositório. A `.venv`, caches e `runs/` são ignorados.

## Resolver problemas comuns

| Problema | Como resolver ou interpretar |
| --- | --- |
| Executável não encontrado | Confirme que está em `snake-rl` e que a `.venv` foi instalada |
| Python não encontrado ao criar o ambiente | Confira a instalação de Python; no Windows, tente `py -3 --version` e `py -3 -m venv .venv` |
| `No module named ...` | Instale com o Python da mesma `.venv`, não com outro `pip` |
| Chromium não encontrado | Execute `.\.venv\Scripts\python.exe -m playwright install chromium` |
| Ambiente existente aponta para Python removido | Crie outro ambiente com o Python instalado e reinstale as dependências |
| Tkinter ausente | Instale o suporte Tk da distribuição Python; afeta `watch`, não treino sem janela |
| Modelo incompatível | Use o tamanho original; o modelo `dqn-4` exige 4×4, e o `dqn-google-small` exige 10×9 |
| Ciclo recusado no Normal | É a limitação ímpar × ímpar; escolha mapa compatível ou outro agente |
| Arquivo ou pasta de saída já existe | Escolha outro `--out`; não sobrescreva o histórico |
| Janela parece parada | Confira se `watch` foi pausado com Espaço ou se a partida terminou |
| Google não configura o menu | Confira a instalação do navegador e o layout esperado; uma mudança do Google pode exigir ajuste |
| `capture_gap` / `stale_decision` | Houve intervalo excessivo ou imagem/decisão velha; examine os logs e tente o modo assistido |
| `score_unreadable` / `eyes_unavailable` | A imagem não correspondeu à leitura esperada; confira aparência, escala e perfil |
| `motion_stalled` | O piloto ficou um segundo sem confirmar movimento; examine os últimos prints |
| `missed_move` / `turn_alignment_lost` | O controlador perdeu a hipótese de deslocamento ou da curva |
| `duration_limit` | O tempo máximo foi atingido; não é vitória |
| `model_proposed_collision` | A rede escolheu uma colisão; a sessão para sem substituir sua ação por outro jogador |
| `model_idle_limit` | O DQN atingiu 360 movimentos sem comida, limite usado no treino 10×9 |
| Código 2 numa análise offline | Uma leitura, sequência ou cadência foi recusada; abra o JSON com os motivos |
| Google encerrou com código 0, mas não venceu | O cliente registra o resultado em `summary.json`; código 0 sozinho não comprova vitória |

Para limitar carga, mantenha `--threads 1`, comece pelo 4×4 e execute um treino
por vez. Os processos usam RAM enquanto rodam; modelos, checkpoints e prints
ocupam disco depois que terminam. `--save-every 1` aumenta o volume de imagens.
Não é necessário treinar novamente para assistir a um modelo salvo.

Consulte a ajuda disponível na versão instalada:

```powershell
.\.venv\Scripts\snake-rl.exe --help
.\.venv\Scripts\snake-rl.exe watch --help
.\.venv\Scripts\snake-rl.exe train --help
.\.venv\Scripts\snake-rl.exe evaluate --help
.\.venv\Scripts\snake-google.exe --help
.\.venv\Scripts\python.exe -m snake_rl.scoreboard --help
```

Os demais módulos executáveis também oferecem `--help`. Como alternativa aos
executáveis, use `python -m snake_rl.cli` e `python -m snake_rl.browser`, sempre
com o Python do ambiente instalado.

## Entender os limites e estudar o código

| Disponível nesta versão | Ainda não disponível |
| --- | --- |
| DQN no simulador e conexão experimental ao Google pequeno | DQN que vença consistentemente no Google |
| Google pequeno com ciclo ou BFS, na configuração calibrada | Google Normal/Grande ou aparências arbitrárias no piloto |
| Avaliações locais em várias seeds | Comando de avaliação automática de várias partidas no Google |
| Checkpoints e salvamento ao interromper o treino | Retomada exata pela CLI, com replay buffer |
| Análise e replay de imagens/detecções | Replay tratado como prova de uma nova partida no navegador |
| Treino em CPU | Seleção de GPU pela CLI |
| Ciclo com atalhos no simulador | Atalhos no jogador do Google ou implementação de A* |

O DQN publicado venceu 1/100 no 4×4. O ciclo e os atalhos venceram 100/100 nos
conjuntos publicados do 4×4 e 10×9. No Google, há duas vitórias em tempo real e
três assistidas, em experimentos separados. Consulte [resultados locais](RESULTADOS-LAB.md)
e [resultados do Google](PILOTO-GOOGLE.md); esses conjuntos não devem ser somados
como se fossem uma avaliação única do mesmo jogador e ambiente.

Uma ordem de estudo útil é:

1. [core.py](../src/snake_rl/core.py): regras, movimento, crescimento e ciclos.
2. [boards.py](../src/snake_rl/boards.py): dimensões e compatibilidade.
3. [observation.py](../src/snake_rl/observation.py) e [env.py](../src/snake_rl/env.py): estado numérico e interface de RL.
4. [cli.py](../src/snake_rl/cli.py): treino, avaliação e carregamento da rede.
5. [viewer.py](../src/snake_rl/viewer.py): desenho e controles da janela.
6. [planner.py](../src/snake_rl/planner.py): ciclo e busca do piloto visual.
7. [vision.py](../src/snake_rl/vision.py), [scoreboard.py](../src/snake_rl/scoreboard.py) e [live.py](../src/snake_rl/live.py): imagens, placar e hipótese de corpo.
8. [browser.py](../src/snake_rl/browser.py): captura, relógio, teclas e registros.
9. [tests/](../tests): exemplos verificáveis e regressões.

O [guia de funcionamento](COMO-FUNCIONA.md) explica as ideias por trás desses
arquivos. Os documentos de captura, visão e rastreamento preservam etapas
históricas; seus resultados e limitações pertencem à etapa descrita. Para
executar o cliente atual, use este manual e [Piloto Google](PILOTO-GOOGLE.md).
