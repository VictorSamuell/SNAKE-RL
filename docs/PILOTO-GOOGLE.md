# Piloto visual no Google Snake

O cliente abre o **Google Snake real em uma janela própria**, configura o menu,
lê prints e envia setas. Não acessa variáveis internas do jogo. Usa estratégias
programadas; não executa nem treina o modelo DQN durante a partida.

**Entrega experimental:** os ensaios de desenvolvimento chegaram a **26 maçãs
com ciclo** e **25 com BFS**. Ainda não houve vitória completa no Google.
Falhas de captura, curvas e animação podem interromper uma tentativa. Os máximos
foram obtidos durante ajustes, não são uma taxa de sucesso da versão final.

![Captura real de 26 maçãs, interrompida durante uma curva](images/google/control-regressions/turn.jpg)

## Executar no Windows

No PowerShell, dentro de `snake-rl`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[browser-control]"
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\snake-google.exe --auto-setup --agent cycle --seconds 60
```

Também funciona `python -m snake_rl.browser` usando o Python da `.venv`.
O comando abre uma sessão nova de Chromium, sem o perfil pessoal do navegador.
`--auto-setup` escolhe **uma maçã, paredes, mapa pequeno, velocidade tartaruga
e aparência pixel**, clica Jogar e envia a primeira seta. Não usa a reprodução
automática embutida no Google.

Sem `--auto-setup`, configure essas opções, clique Jogar e deixe a cobra parada
na tela de instruções. Volte ao terminal e pressione Enter. A janela tem
viewport 1105×893, escala 1 e arena `[263, 221, 580, 522]`; não altere zoom,
tamanho ou controles durante a sessão. Outros layouts não estão calibrados.

**Ctrl+C encerra.** A janela dedicada fecha ao terminar. `--seconds` é o limite
em segundos, não treino nem número de partidas. Para uma tentativa mais longa:

```powershell
.\.venv\Scripts\snake-google.exe --auto-setup --agent cycle --seconds 600
```

| Opção | Uso |
| --- | --- |
| `--agent cycle` | Percurso Hamiltoniano, com entrada a partir do início do Google |
| `--agent bfs` | Caminho curto até a comida, simulação de crescimento e busca de fuga |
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
| Cliente real | Captura → decisão → tecla em sua própria janela | Ensaios de desenvolvimento com falhas registradas |
| Curvas e piscadas | Regressões com JPEGs reais e parada por movimento ausente | Replay não equivale a uma nova partida |

O [relatório do placar](../benchmarks/google-score-validation.json) separa
calibração (25 imagens), desenvolvimento (62) e avaliação independente (49).
A avaliação foi capturada depois de fixar a tolerância. As imagens vieram da
demonstração automática do Google **apenas para avaliar OCR**, não para mostrar
o nosso agente jogando. O leitor exige distância máxima e margem entre candidatos;
símbolos desconhecidos, ambíguos ou geometria alterada são recusados.

O [relatório do cliente](../benchmarks/google-browser-validation.json) registra
as tentativas, configurações, motivos de saída e hashes dos logs. Os registros
históricos não foram reescritos após as correções. A última versão também foi
exercitada ao vivo; consulte seus resultados de encerramento no relatório.

Nas duas verificações finais, o ciclo parou com **1 maçã por atraso de captura**
e o BFS com **6 maçãs por ausência de movimento**. Portanto, os recordes de
desenvolvimento não demonstram desempenho consistente da versão entregue.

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
deslocamento dos olhos no início e aplica uma margem de posição calibrada.
Nas curvas, espera alinhamento com a linha ou coluna esperada. Na aparência
pixel, as duas narinas servem como marcador alternativo durante piscadas.
As pupilas não determinam o sentido: elas olham para a comida.

O corpo continua sendo uma **hipótese propagada**, não uma leitura independente
de todos os segmentos. Uma mudança do placar pode confirmar a chegada à fruta
conhecida se houver exatamente uma rota curta compatível. A configuração aceita
até seis passos de recuperação; isso não prova que o caminho inteiro foi observado.
A fruta nova é lida mesmo enquanto a curva está pendente.

O cliente interrompe com capturas separadas por mais de 250 ms, decisões velhas,
inconsistência de placar/corpo ou movimento ausente por um segundo. Esses limites
podem causar paradas em computadores ocupados. O suporte visual do pescoço usa
recortes pequenos para reduzir o custo de processamento.

## Registros e diagnóstico

Cada execução cria `runs/google/<data-hora>/`, ou a pasta nova passada a `--out`.
Os registros ficam locais e são ignorados pelo Git. O arquivo de resumo não é
um modelo treinado; este comando não produz pesos de rede neural.

| Arquivo | Conteúdo |
| --- | --- |
| `config.json` | Geometria, início, aparência, agente e limites usados |
| `score-profile.json` | Perfil de leitura usado naquela tentativa |
| `00000.jpg`, … | Capturas originais selecionadas |
| `events.jsonl` | Todas as decisões e horários; `image: null` quando o print não foi arquivado |
| `summary.json` | Motivo, duração observada, placar confirmado, movimentos hipotéticos e imagens salvas |

`capture_gap` / `stale_decision` indicam atraso; `score_unreadable`, leitura
recusada; `eyes_unavailable`, marcadores ausentes; `motion_stalled`, falta de
movimento; `missed_move` / `turn_alignment_lost`, perda da hipótese espacial.
**Uma parada do controlador não prova derrota do jogo.** `duration_limit`
também não é vitória. `board_filled` só é emitido após crescimento confirmado
até 90 segmentos; não foi observado nas partidas reais desta entrega.

O serviço `python -m snake_rl.live` continua disponível para transporte externo
por arquivos e não envia teclas. O cliente completo é `snake_rl.browser`.

## Testes e próximos critérios

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A suíte final passou em **96 testes**, cobrindo simulador, treino/salvamento, busca, visão, placar,
tempo, transporte e regressões reais. Para sair de experimental ainda falta
uma série de partidas completas com a configuração final fixa, medindo vitórias
e interrupções. A integração do DQN ao Google continua fora desta entrega.

Referências: [capturas Playwright](https://playwright.dev/python/docs/screenshots),
[teclado](https://playwright.dev/python/docs/api/class-keyboard) e
[Chromium](https://playwright.dev/python/docs/browsers).
