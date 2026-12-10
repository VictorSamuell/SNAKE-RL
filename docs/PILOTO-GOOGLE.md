# Piloto visual no Google Snake

O cliente abre o **Google Snake real em uma janela própria**, configura o menu,
lê prints e envia setas. Não acessa variáveis internas do jogo. O padrão usa
ciclo programado; `--agent dqn --model ...` permite executar uma
[rede compatível 10×9](DQN-GOOGLE.md), sem treinar durante a partida.

**Modo assistido:** o ciclo já completou partidas de **87 maçãs**, preenchendo
as 90 casas do mapa pequeno. O cliente pausa o relógio da página entre capturas
e o avança em intervalos de 64 ms. Continua lendo pixels e enviando setas,
mas **não é uma partida executada em tempo real**. Essa diferença faz parte
do modo de funcionamento, não é um resultado omitido da avaliação.

O modo `realtime` mantém o relógio normal e agora tem **duas partidas completas
de 87 maçãs**, incluindo uma repetição com o código fixo. A integração continua
limitada à configuração calibrada; duas vitórias não garantem sucesso em toda
partida, máquina ou futura versão do Google. As falhas de desenvolvimento
também estão arquivadas.

![Google Snake completo, 87 maçãs em tempo real](images/google/stream-validation/stream-validation-01/last.jpg)

## Executar no Windows

No PowerShell, dentro de `snake-rl`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[browser-control]"
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\snake-google.exe --auto-setup
```

Também funciona `python -m snake_rl.browser` usando o Python da `.venv`.
O comando abre uma sessão nova de Chromium, sem o perfil pessoal do navegador.
`--auto-setup` escolhe **uma maçã, paredes, mapa pequeno, velocidade tartaruga
e aparência pixel**, clica Jogar e envia a primeira seta. Não usa a reprodução
automática embutida no Google.

O padrão é `--agent cycle --clock-mode stepped --frame-ms 64 --seconds 600`.
O terminal informa o placar a cada cinco frutas. O relógio virtual da página
e o tempo real gasto pelo processo ficam separados nos registros.

Sem `--auto-setup`, configure essas opções, clique Jogar e deixe a cobra parada
na tela de instruções. Volte ao terminal e pressione Enter. A janela tem
viewport 1105×893, escala 1 e arena `[263, 221, 580, 522]`; não altere zoom,
tamanho ou controles durante a sessão. Outros layouts não estão calibrados.

**Ctrl+C encerra.** A janela dedicada fecha ao terminar. `--seconds` é o limite
em segundos **reais**, não treino nem número de partidas. Para testar sem
controlar o relógio da página:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --clock-mode realtime --seconds 600
```

| Opção | Uso |
| --- | --- |
| `--agent cycle` | Percurso Hamiltoniano, com entrada a partir do início do Google |
| `--agent bfs` | Caminho curto até a comida, simulação de crescimento e busca de fuga |
| `--agent dqn --model arquivo.zip` | Rede treinada para 10×9; não usa ajuda do ciclo/BFS |
| `--clock-mode stepped` | Padrão assistido: pausa o jogo entre capturas |
| `--clock-mode realtime` | Relógio normal, duas vitórias na configuração calibrada |
| `--capture-backend auto` | Fluxo contínuo de imagens em tempo real; prints no assistido |
| `--capture-backend screenshot` | Capturas individuais, inclusive para comparar com o fluxo |
| `--frame-ms 64` | Avanço do relógio no modo assistido; outros valores não têm a mesma validação |
| `--seconds 60` | Encerra ao atingir o prazo, sem contar isso como vitória |
| `--out runs/minha-partida` | Pasta nova para os registros; não sobrescreve outra execução |
| `--save-every 10` | Salva um print a cada dez capturas, além de teclas, placar e parada |
| `--save-every 1` | Guarda todos os prints para diagnóstico, consumindo mais disco |

O ciclo funciona no tabuleiro pequeno 10×9 do cliente. Sua garantia matemática
depende de corpo alinhado, regras compatíveis e execução correta das setas.
**Ela não garante a integração visual.** O BFS com verificação de cauda também
não garante vitória. O Normal 17×15 não admite ciclo Hamiltoniano fechado
nesse grid; este cliente ainda não joga os outros tamanhos.

## O que foi validado

| Parte | Evidência | Limite |
| --- | --- | --- |
| Leitor de placar | Dez dígitos, 49/49 capturas independentes corretas, incluindo dezenas | Mesmo layout e escala; não é OCR universal |
| Ciclo no simulador | Cinco sorteios com o início do Google, preenchendo 90 casas | Não mede sincronização no navegador |
| Cliente assistido | Partidas completas, com placar 87 e 90 células azuis no print final | Relógio controlado, mapa e aparência fixos |
| Cliente em tempo real | Duas partidas de 87 maçãs, confirmadas nos pixels finais | Amostra pequena; depende de latência e layout |
| Curvas e piscadas | Regressões com JPEGs reais e parada por movimento ausente | Replay não equivale a uma nova partida |

O [relatório do placar](../benchmarks/google-score-validation.json) separa
calibração (25 imagens), desenvolvimento (62) e avaliação independente (49).
A avaliação foi capturada depois de fixar a tolerância. As imagens vieram da
demonstração automática do Google **apenas para avaliar OCR**, não para mostrar
o nosso agente jogando. O leitor exige distância máxima e margem entre candidatos;
símbolos desconhecidos, ambíguos ou geometria alterada são recusados.

O [relatório desta versão](../benchmarks/google-release-validation.json) separa
calibração, partidas completas e o ensaio em tempo real. Guarda configuração,
motivo de saída, hashes e horários. A vitória é conferida também na captura
final: placar 87, 90 células predominantemente azuis e nenhuma fruta na arena.
Isso evita depender apenas da hipótese propagada pelo controlador.

| Ensaio assistido, 64 ms | Frutas | Movimentos | Tempo real |
| --- | ---: | ---: | ---: |
| Primeira partida completa | 87 | 2078 | 307,7 s |
| Repetição 1 | 87 | 1948 | 334,6 s |
| Repetição 2 | 87 | 2087 | 337,0 s |

Foram **três partidas completas na configuração corrigida**, incluindo duas
repetições. O ensaio anterior de calibração com 32 ms falhou e permanece no
relatório. Essa amostra pequena não representa uma garantia de 100% de vitórias.

O [relatório anterior](../benchmarks/google-browser-validation.json) preserva
as tentativas com erros, inclusive os máximos de 26 maçãs com ciclo e 25 com BFS
em tempo real. Esses máximos não são a taxa de sucesso da versão atual.

### Partidas sem pausas no relógio

O [desenvolvimento do fluxo contínuo](../benchmarks/google-stream-development.json)
registra cinco tentativas, com ajustes entre elas: 0, 21, 3, 12 e 87 maçãs.
Não é uma avaliação de cinco partidas com a mesma versão. Depois da primeira
vitória, uma [nova partida com código fixo](../benchmarks/google-stream-validation.json)
também preencheu o tabuleiro.

| Ensaio em tempo real | Frutas | Movimentos | Tempo real |
| --- | ---: | ---: | ---: |
| Primeira partida completa após as correções | 87 | 1787 | 321,0 s |
| Repetição com código fixo | 87 | 1841 | 330,6 s |

Os dois prints finais mostram placar 87, 90 células predominantemente azuis e
nenhuma fruta restante. Os logs completos estão comprimidos em `events.jsonl.gz`;
os relatórios guardam o SHA-256 dos bytes descomprimidos e das imagens finais.
As duas partidas usaram os mesmos hashes de código, ciclo, mapa pequeno,
tartaruga, aparência pixel e limite de 250 ms entre observações.

## Como o controle funciona

```mermaid
flowchart LR
    A[Print da página] --> B[Placar, comida e cabeça]
    B --> C[Hipótese de corpo e direção]
    C --> D[Ciclo ou BFS]
    D --> E[Seta na página]
    E --> A
    B --> F[Interromper se a leitura falhar]
```

O desenho da cabeça fica atrás da atualização lógica. O piloto mede o
deslocamento dos olhos no início; a pose em movimento tem uma calibração
própria, diferente da tela parada. O modo assistido usa deslocamento -0,8 casa
e não antecipa para compensar tempo de processamento.
Nas curvas, espera alinhamento com a linha ou coluna esperada. Na aparência
pixel, as duas narinas servem como marcador alternativo durante piscadas.
As pupilas não determinam o sentido: elas olham para a comida.

O corpo continua sendo uma **hipótese propagada**, não uma leitura independente
de todos os segmentos. Uma mudança do placar pode confirmar a chegada à fruta
conhecida se houver exatamente uma rota curta compatível. A configuração aceita
até seis passos de recuperação; isso não prova que o caminho inteiro foi observado.
A fruta nova é lida mesmo enquanto a curva está pendente.

Após comer, o placar pode confirmar o crescimento antes de a animação da
cabeça terminar. Uma imagem que parece recuar para o pescoço não desfaz o
corpo confirmado: o piloto aguarda sem enviar outra seta. A espera continua
limitada pelo watchdog de um segundo sem movimento.

Em tempo real, o transporte padrão usa o
[screencast do Chromium](https://chromedevtools.github.io/devtools-protocol/tot/Page/#method-startScreencast).
Ele recebe JPEGs continuamente e consome apenas o mais recente, sem acumular
uma fila de imagens antigas. O timestamp do compositor permite medir a idade
dos pixels, separadamente do tempo gasto esperando uma nova imagem. O modo
assistido mantém as capturas individuais e seu relógio controlado.
A gravação do print acontece depois de enviar a tecla, preservando os bytes
capturados antes dela. A busca de olhos/narinas une faixas de pixels adjacentes
e descarta componentes grandes antes de expandir suas coordenadas.

No modo em tempo real, o cliente interrompe com capturas separadas por mais de
250 ms ou decisões velhas. No assistido, o jogo está pausado durante a leitura:
os limites de movimento usam o tempo virtual, enquanto `--seconds` usa o tempo
real. Inconsistência de placar/corpo ou movimento ausente também encerram.
O suporte visual do pescoço usa recortes pequenos para reduzir processamento.

O [relógio do Playwright](https://playwright.dev/python/docs/clock) é instalado
antes de carregar a página, pausado após preparar o menu e avançado com
`run_for`. Isso controla timers e animações. Não extrai posição, corpo ou comida
de variáveis privadas do Google.

## Registros e diagnóstico

Cada execução cria `runs/google/<data-hora>/`, ou a pasta nova passada a `--out`.
Os registros ficam locais e são ignorados pelo Git. O arquivo de resumo não é
um modelo treinado; este comando não produz pesos de rede neural.

| Arquivo | Conteúdo |
| --- | --- |
| `config.json` | Geometria, início, aparência, agente e limites usados |
| `score-profile.json` | Perfil de leitura usado naquela tentativa |
| `runtime.json` | Versões e hashes dos módulos usados |
| `00000.jpg`, … | Capturas originais selecionadas |
| `events.jsonl` | Decisões, horários e metadados da captura; `image: null` quando o print não foi arquivado |
| `summary.json` | Motivo, modo de relógio, tempos real/virtual, placar, movimentos e imagens salvas |

`capture_gap` / `stale_decision` indicam atraso; `score_unreadable`, leitura
recusada; `eyes_unavailable`, marcadores ausentes; `motion_stalled`, falta de
movimento; `missed_move` / `turn_alignment_lost`, perda da hipótese espacial.
**Uma parada do controlador não prova derrota do jogo.** `duration_limit`
também não é vitória. `board_filled` só é emitido após crescimento confirmado
até 90 segmentos; as vitórias assistidas têm também a captura final arquivada.

O serviço `python -m snake_rl.live` continua disponível para transporte externo
por arquivos e não envia teclas. O cliente completo é `snake_rl.browser`.

## Testes e próximos critérios

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A suíte cobre simulador, treino/salvamento, busca, visão, placar, relógios,
transporte, atalhos, integridade dos registros e regressões reais. A entrega
tem vitórias verificadas nos modos assistido e em tempo real, na configuração
documentada. Uma avaliação maior em outras máquinas ainda é necessária para
estimar robustez. O [DQN no Google](DQN-GOOGLE.md) é uma opção experimental
separada das vitórias do ciclo. Outros tabuleiros continuam fora do piloto.

Referências: [capturas Playwright](https://playwright.dev/python/docs/screenshots),
[teclado](https://playwright.dev/python/docs/api/class-keyboard) e
[Chromium](https://playwright.dev/python/docs/browsers).
