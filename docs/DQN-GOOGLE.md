# Rede neural jogando no Google Snake

O comando `snake-google` aceita `--agent dqn --model arquivo.zip`. A rede recebe
o estado reconstruído das imagens e escolhe frente, esquerda ou direita. O
cliente converte a ação em uma seta e a envia à janela própria do Google.
Os pesos ficam fixos: jogar no navegador não é treinamento.

## Executar o modelo incluído

Na pasta `snake-rl`, com `.[browser-control]` e o Chromium do Playwright instalados:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --agent dqn --model models/dqn-google-small-seed42-200k.zip --clock-mode realtime
```

O cliente prepara mapa pequeno 10×9, tartaruga, uma maçã, paredes e aparência
pixel. `Ctrl+C` encerra. O limite padrão é de 600 segundos reais.
Para pausar o relógio da página entre leituras, use o modo assistido:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --agent dqn --model models/dqn-google-small-seed42-200k.zip --clock-mode stepped
```

O modelo anterior `dqn-4-seed42-200k.zip` não funciona nesse mapa. A rede 4×4
recebe 53 números; a 10×9 recebe 275. O cliente verifica espaços e geometria
antes de abrir o navegador e rejeita modelos incompatíveis. O argumento
`--model` só pode ser usado junto de `--agent dqn`.

## Resultados do primeiro modelo

O arquivo incluído foi treinado no simulador 10×9 por 200 mil movimentos,
com seed 42 e uma thread de CPU. A avaliação em 100 seeds reservadas,
20000–20099, obteve **3,53 frutas em média e nenhuma vitória**.
O [relatório completo](../benchmarks/dqn-google-small-200k-holdout.json) preserva
as partidas, e a [procedência](../benchmarks/dqn-google-small-provenance.json)
identifica os pesos e a configuração do treino.

| Ensaio no Google real | Frutas | Movimentos confirmados | Tempo real | Encerramento |
| --- | ---: | ---: | ---: | --- |
| Assistido | 13 | 182 | 25,3 s | A rede propôs colisão |
| Tempo real | 2 | 29 | 5,3 s | A rede propôs colisão |

O assistido avançou 32,768 segundos virtuais. São duas partidas de integração,
com sorteios próprios do Google; elas não medem uma taxa de vitória nem provam
que a diferença de pontuação foi causada pelo transporte.

![Placar de duas maçãs no ensaio neural em tempo real](images/google/dqn/google-dqn-realtime-01/last.jpg)

O [relatório das sessões](../benchmarks/google-dqn-validation.json) inclui hashes,
prints finais e logs comprimidos. As ações registradas foram reproduzidas
usando o mesmo modelo e as observações dos registros. Isso verifica a ligação
entre estado e decisão; não prova que a percepção reconstruiu cada célula do
Google sem erro. Os dois placares finais foram conferidos também nos pixels.

As vitórias anteriores de 87 maçãs são do ciclo programado. Este modelo neural
ainda não é um jogador consistente e não herdou a estratégia do ciclo.

## Como a rede recebe o estado

`VisualPilot` mantém corpo ordenado, direção, fruta, placar e movimentos sem
comida. O codificador `encode_observation()` é o mesmo usado no treinamento.
Frames repetidos não incrementam o contador; crescimento confirmado o zera.

A primeira inferência é preparada antes da captura, em CPU com uma thread.
O carregamento reutiliza a validação de modelos do laboratório. `model.predict`
é determinístico e não modifica os pesos durante a sessão.

Uma ação só é pedida para um estado novo ou uma decisão pendente. Quando a
fruta ainda não está visível, o cliente aguarda a leitura em vez de inventar
uma posição. Essa espera pode ser prejudicial no modo em tempo real, em que
o jogo continua andando. Os limites de visão e de sincronização continuam ativos.

Não há substituição automática por BFS/ciclo e não há antecipação de estado
por BFS no modo DQN. Se a ação prevê uma colisão imediata, o cliente registra
`model_proposed_collision` e encerra antes de executá-la. Isso conta como
interrupção por escolha do modelo, não como vitória nem morte observada no jogo.
Com 360 movimentos confirmados sem comida, encerra com `model_idle_limit`,
usando o limite do ambiente de treino 10×9.

## Treinar outro modelo e medir

Use uma pasta nova:

```powershell
.\.venv\Scripts\snake-rl.exe train --preset google-small --steps 200000 --seed 42 --threads 1 --out runs/meu-dqn-google-01
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --preset google-small --model runs/meu-dqn-google-01/model.zip --episodes 100 --seed 20000
.\.venv\Scripts\snake-rl.exe watch --agent dqn --preset google-small --model runs/meu-dqn-google-01/model.zip
.\.venv\Scripts\snake-google.exe --auto-setup --agent dqn --model runs/meu-dqn-google-01/model.zip --clock-mode realtime
```

O treino começa no estado padrão do simulador. O Google tem corpo inicial e
sorteio de comida diferentes. Igualdade de dimensões permite conectar a rede,
mas não garante bom desempenho fora das situações aprendidas. Mais passos
não garantem melhoria; compare sementes, pontuação, ocupação e vitórias.

## Arquivos e diagnóstico

O cliente salva a sessão em `runs/google/<data-hora>/`, ou no diretório novo
informado por `--out`. `config.json` registra caminho e SHA-256 do modelo,
geometria, versões, CPU, uma thread e inferência determinística sem treino.
`events.jsonl` registra `policy: dqn`, `model_action`, `idle_steps`, corpo,
fruta e direção nas decisões. Na recusa por colisão, também preserva a ação
que a rede propôs. `summary.json` separa o motivo de parada e o modo de relógio.

O serviço legado por arquivos `snake_rl.live` não recebe o modelo pela sua CLI;
esta integração usa `snake-google` ou `python -m snake_rl.browser`. Os limites
gerais e os comandos de diagnóstico estão no [manual](MANUAL.md).
