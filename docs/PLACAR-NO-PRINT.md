# Placar lido na própria captura

> Este documento preserva o ensaio histórico do perfil 0/1. O piloto atual usa
> `google-score-all.json`, com **0–9**, tolerância limitada e **49/49** capturas
> corretas em uma coleta independente. Veja o
> [relatório](../benchmarks/google-score-validation.json) e o
> [guia atual](PILOTO-GOOGLE.md). A demonstração automática do Google usada para
> coletar os dígitos não mede o desempenho do nosso jogador.

`scoreboard.py` lê o placar nos pixels do cabeçalho. Isso evita associar a arena
de um print ao placar obtido depois por acessibilidade. No quadro 014 da coleta,
a leitura dos pixels retorna **0**; o valor posterior era **1**.

O perfil histórico foi calibrado somente para os dígitos **0 e 1**, com os prints
000 e 017. Não é um OCR geral nem um modelo de aprendizado. É comparação exata
de máscaras de dígitos, específica da aparência e geometria calibradas.

## Resultado medido

| Amostra | Placar nos pixels | Placar posterior |
| --- | ---: | ---: |
| Quadros 000–013 | 0 | 0 |
| Quadro 014 | **0** | **1** |
| Quadros 015–026 | 1 | 1 |

Os 27 prints foram reconhecidos. Dois serviram de calibração; os outros
**25 foram verificados separadamente**, sem usar `score_after` como rótulo.
São imagens próximas da mesma sequência, com cabeçalhos muito semelhantes:
isso não comprova generalização para outra escala, fonte ou todos os dígitos.

A [auditoria com placar visual](../benchmarks/google-pixel-score-audit.json)
conserva o valor posterior e acrescenta `pixel_score`, cuja origem é
`same_image_pixels`. `score_after_disagrees` identifica a divergência no quadro
014. O campo legado `score_synchronized_with_pixels: false` continua se
referindo ao placar **posterior**, que não se torna sincronizado retroativamente.

## Como reproduzir

Dentro de `snake-rl`, com `.[browser]` instalado, leia o print problemático:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.scoreboard read docs/images/google/continuous-01/014.jpg --profile calibrations/google-score-01.json --out runs/placar-014.json
```

O resultado esperado tem `accepted: true`, `value: 0` e
`source: "same_image_pixels"`. Para auditar toda a coleta:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.capture_audit docs/images/google/continuous-01/capture.json --rect 255 220 595 525 --score-profile calibrations/google-score-01.json --out runs/auditoria-placar.json
```

A auditoria ainda retorna código 2 por causa das duas lacunas de aquisição.
Ler o placar corretamente não recupera imagens perdidas. Todos os comandos
preservam arquivos existentes: use um nome de saída novo em outra execução.

## Uso no rastreador

`TemporalVision(..., score_profile=perfil)` passa a extrair o placar do mesmo
array RGB entregue para ler a arena. Nesse modo, não passe o argumento `score`:
um valor externo conflitante é recusado, mesmo que pareça correto.
Se o cabeçalho sumir, mudar de escala ou apresentar padrão desconhecido, o
estado fica inválido e o vetor anterior não pode ser reutilizado.

O replay já oferece essa opção:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.temporal examples/google-temporal.json --score-profile calibrations/google-score-01.json --out runs/replay-placar-pixels.json
```

O [resultado versionado](../benchmarks/google-temporal-pixel-score.json)
preserva o único movimento reconstruído sob a hipótese inicial do experimento
anterior, agora com placar extraído dos pixels. Os campos `score_source` e
`last_confirmed_score` indicam a origem e o último placar confirmado.
Durante interpolação, esse último valor é histórico; não libera uma decisão.

## Calibração e recusas

O arquivo [google-score-labels.json](../examples/google-score-labels.json)
declara recorte, limiar de branco e imagens com rótulos conferidos visualmente.
O perfil inclui hashes das amostras e pode ser reconstruído:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.scoreboard calibrate examples/google-score-labels.json --out runs/perfil-placar.json
```

Cada símbolo precisa coincidir exatamente com uma máscara conhecida depois
da separação por colunas vazias. Não há escolha do candidato mais próximo.
Padrões desconhecidos, correspondências ambíguas, cortes, ruído, zeros à
esquerda e placar acima do limite configurado são recusados. A comparação
exata favorece recusas quando a renderização muda; novos exemplos rotulados
podem ampliar o perfil sem afrouxar esse critério.

Os dígitos conhecidos podem compor números como 10 e 101, mas essa composição
foi testada apenas com imagens sintéticas. Os dígitos 2–9 e placares reais com
múltiplos dígitos ainda precisam de exemplos e validação próprios.

## Limites atuais

A suíte passou com **73 testes**, incluindo oito novos testes de placar. Eles
cobrem calibração reproduzível, os 25 prints fora da calibração, símbolos
desconhecidos/ambíguos, corte, mudança de geometria, composição sintética,
limite de pontuação e crescimento no rastreador com placar visual sintético.

Placar e arena agora podem vir da **mesma captura visual**. Isso não prova que
o Google atualiza ambos no mesmo tick lógico. Continuam pendentes as lacunas
de captura, a perda dos olhos ao comer, a confirmação do corpo inicial e o
controle autônomo. Esta etapa não adicionou novas partidas nem treino.
