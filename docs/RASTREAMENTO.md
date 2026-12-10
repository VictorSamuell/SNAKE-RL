# Rastreamento e reprodução de decisões

> Registro da etapa de replay offline. O modelo distribuído atualmente fica em
> `models/dqn-4-seed42-200k.zip`. Consulte o [manual](MANUAL.md) para comandos
> atuais e o [piloto Google](PILOTO-GOOGLE.md) para as partidas no navegador.

Para a reconstrução a partir de sequências de pixels, veja também a
[leitura temporal calibrada](LEITURA-TEMPORAL.md), com replay das capturas reais
e testes de espera, curvas e crescimento em imagens sintéticas.

Esta etapa conecta **detecções discretas confirmadas** ao formato do DQN.
A ponte experimental `VisualTracker` agora conecta detecções aceitas por pixels
ao rastreador. Ela funciona nos testes sintéticos; as capturas reais coletadas
ainda são recusadas por ambiguidade do corpo. Veja os resultados e os limites
em [Visão computacional](VISAO-COMPUTACIONAL.md).

## Fluxo implementado

```text
Detecções completas + corpo inicial confirmado
                    ↓
             SnakeTracker
                    ↓
       encode_observation (compartilhado com treino)
                    ↓
            modelo DQN compatível
                    ↓
        registro da seta que seria enviada
```

`tracking.py` reconstrói o corpo por movimento: entra uma cabeça nova e sai a
cauda, exceto ao comer. A comida anterior, o placar e o conjunto de células
ocupadas precisam concordar. A cabeça pode entrar na casa da cauda quando ela
está saindo naquele movimento. A direção é inferida do deslocamento observado.

O relógio de passos sem comer começa no valor confirmado na inicialização.
Ele não pode ser inferido de um único print no meio de uma partida.

O codificador em `observation.py` é usado tanto por `SnakeEnv` quanto pelo
rastreador. Assim evitamos que treino e inferência usem convenções diferentes.
A ordem, normalização e dimensões das entradas dos modelos antigos foram mantidas.

## Condições de bloqueio

- Captura marcada como obstruída ou ambígua.
- Tempo que não avança ou intervalo maior que o configurado.
- Salto de mais de uma casa, meia-volta ou corpo diferente do previsto.
- Crescimento incompatível com o placar ou com a comida anterior.
- Mudança da fruta sem crescimento, posição inválida ou comida sobre o corpo.
- Contador sem comida atingindo o limite usado pelo simulador.

Depois de um erro, o rastreador exige inicialização explícita. Ele não reaproveita
silenciosamente um estado antigo. Capturas repetidas não contam como movimentos
nem geram decisões extras no reprodutor. Vitória não gera outra tecla.

`max_gap_seconds` é um limite configurável, não uma medição automática da
velocidade do Google. O padrão 0,20 s serve para os exemplos; o limite real deve
ser calibrado com a cadência de movimento e de captura. Consistência entre
estados não é prova universal de que nenhum movimento intermediário foi perdido.

## Experimento reproduzível sem navegador

O arquivo `examples/tracking-demo.json` é **sintético**, e não foi extraído dos
prints do Google. Contém estado inicial, crescimento, captura repetida e curva.
Cada frame declara tempo em segundos, cabeça, células ocupadas, fruta e placar.
O documento também declara largura, altura, ordem inicial do corpo e contador.

```powershell
.\.venv\Scripts\python.exe -m snake_rl.replay examples/tracking-demo.json --out runs/replay-sem-modelo.json
```

Para consultar o modelo 4×4 que foi treinado localmente:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.replay examples/tracking-demo.json --model runs/dqn-20261122-173846/model.zip --out runs/replay-com-modelo.json
```

Substitua o caminho do modelo caso sua execução tenha outro nome. A política
fica fixa, sem aprender durante a reprodução. Uma tecla sugerida pode ser uma
decisão ruim: rastrear corretamente não garante que a rede jogue bem.

O relatório registra origem, dimensões, frames processados, estados, ações e
setas. Nenhuma tecla é enviada ao navegador. O arquivo de saída precisa ser
novo. Ao encontrar inconsistência, a execução grava o bloqueio e sai com código 2.

## Evidência obtida

- 43 testes passaram após esta etapa.
- Em nove partidas completas do simulador (três sementes em três geometrias),
  cada corpo reconstruído e cada vetor do rastreador coincidiram com o ambiente.
- O exemplo de quatro frames foi reproduzido com o modelo 4×4 salvo pelo usuário.
  Ele confirmou dois movimentos; a captura repetida não gerou outra decisão.
- Resultado: [tracking-replay-model4x4.json](../benchmarks/tracking-replay-model4x4.json).

Esses testes validam lógica e formato de entrada, não visão em tempo real.
A etapa seguinte de [visão computacional](VISAO-COMPUTACIONAL.md) acrescenta
nove capturas reais e um detector experimental. Falta resolver a interpolação
do corpo e calibrar o transporte de teclado para obter controle autônomo.
