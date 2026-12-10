# Leitura do corpo entre capturas

> Registro histórico do replay temporal. Para executar o cliente completo e
> consultar os resultados atuais, use o [manual](MANUAL.md) e o
> [guia do piloto](PILOTO-GOOGLE.md).

O replay também aceita `--score-profile` para obter o
[placar nos pixels da própria imagem](PLACAR-NO-PRINT.md). Sem essa opção,
continua usando o placar fornecido no manifesto, como no experimento original.

Experimento posterior: a [captura real com maçã e curva](CAPTURA-CONTINUA.md)
revelou lacunas de aquisição e placar fora de sincronia. O detector de direção
foi corrigido; a nova sequência permanece bloqueada pelo rastreador.

O módulo `temporal.py` acrescenta uma reconstrução calibrada à leitura visual.
Na sequência real já coletada, ele processa nove imagens e reconstrói **um
movimento**, condicionado à hipótese manual do corpo inicial. Não controla o
navegador e não demonstra uma partida autônoma.

## Resultado reproduzível

```powershell
.\.venv\Scripts\python.exe -m snake_rl.temporal examples/google-temporal.json --out runs/google-temporal.json
```

Execute dentro da pasta `snake-rl`, com a dependência opcional `.[browser]`
instalada. O caminho de cada imagem é relativo ao manifesto. A saída precisa
ser nova; o comando preserva arquivos existentes.

O [manifesto](../examples/google-temporal.json) declara recorte, dimensões,
placar fornecido, tempos e corpo inicial. O
[relatório registrado](../benchmarks/google-temporal-replay.json) contém:

| Resultado | Quantidade |
| --- | ---: |
| Inicialização | 1 |
| Mesmo estado discreto, dentro da tolerância | 1 |
| Quadros intermediários em espera | 6 |
| Movimento reconstruído | 1 |
| Teclas enviadas / consultas ao DQN | 0 |

A hipótese do corpo passa de `[(3,7), (2,7), (1,7)]` para
`[(4,7), (3,7), (2,7)]`, sempre da cabeça para a cauda. No último print, a
cabeça já avança novamente, mas ainda não completou outra casa segundo a
calibração. Por isso o relatório termina com `observation_available: false`.
`blocked: false` significa que a sequência foi processada, não que está pronta
para controlar o jogo. `ready_for_online_control` permanece falso.

## Como o movimento é reconstruído

A inicialização recebe um corpo ordenado declarado e confere sua conectividade,
direção e suporte azul na imagem. Mede também a diferença entre o centro dos
olhos e o centro da célula declarada da cabeça. Esse deslocamento calibra a
posição do desenho; ele gira junto com a direção nos testes de curvas.

Nas capturas seguintes, o deslocamento dos olhos informa o progresso dentro
de uma casa. Durante a interpolação, o estado fica em espera e `observation()`
recusa devolver o vetor antigo. Quando a cabeça percorre uma casa, o código
propõe a nova cabeça e remove a cauda, exceto ao comer.

Essa proposta precisa concordar com os pixels: há um mínimo de azul por
segmento, e azul fora do contorno previsto provoca bloqueio. Pequenas sobras
na frente da cabeça e atrás da cauda são toleradas. Depois, `SnakeTracker`
verifica placar, comida, crescimento, colisão e direção. Só então o novo
estado fica disponível. O corpo é uma **hipótese propagada e conferida**,
não uma leitura independente da ordem dos segmentos a cada imagem.

`decision_due` sinaliza apenas um movimento novo confirmado que não terminou
o jogo. Repetições e quadros intermediários não geram essa indicação. O módulo
não conecta esse sinal a uma rede ou ao teclado.

## Perda de sincronização

Capturas atrasadas, relógio que não avança, salto da cabeça, oclusão, olhos
ausentes, regressão do movimento ou pixels incompatíveis exigem inicialização
explícita. Uma imagem antiga com um timestamp novo não deve encerrar a espera.

Há dois limites separados: `max_capture_gap`, padrão 0,20 s, limita o intervalo
entre imagens; `max_pending_seconds`, padrão 0,35 s, limita o tempo desde a
última confirmação discreta. Capturas intermediárias não renovam esse segundo
prazo. Esses valores são parâmetros experimentais, não medições universais
da velocidade do Google. Ultrapassar a janela de confirmação provoca bloqueio,
sem inventar passos que não foram observados.

## Evidência e limites

A suíte passou com **60 testes**, incluindo dez novos testes temporais.
Imagens sintéticas verificam quatro direções, curva com crescimento, igualdade
do vetor de observação com o codificador do treino, espera, repetição, prazo,
saltos, oclusão, regressão e inconsistências de pixels/placar. O teste com as
imagens reais reproduz o movimento condicionado à calibração declarada.

O corpo inicial do manifesto é uma hipótese manual que ainda não foi
confirmada pela lógica do Google. O instante zero da captura inicial é
convencional: não medimos seu intervalo até as oito capturas de movimento.
Os demais tempos são relativos ao fim das capturas, não aos ticks internos.
O placar foi fornecido a partir do que estava visível; não há OCR.

Assim, este resultado não valida temporização ao vivo, curvas e crescimento
reais, taxa de vitórias ou competência do DQN. O detector estrito anterior
continua recusando essas mesmas imagens isoladas; o resultado novo depende
de informações adicionais declaradas na calibração temporal.

O próximo experimento precisa coletar uma sequência contínua desde o início,
com curvas e uma maçã ingerida, confirmar a geometria inicial e comparar as
reconstruções com anotações verificadas. Isso permitirá ajustar o modelo de
animação e medir a cadência antes de enviar decisões ao navegador.
