# Teste real com maçã e curva

> Registro histórico desta coleta. Os perfis e pendências descritos aqui não
> representam toda a versão atual. Consulte o [manual](MANUAL.md) e as
> [partidas completas do piloto](PILOTO-GOOGLE.md).

Continuação implementada: a [leitura no próprio print](PLACAR-NO-PRINT.md)
reconhece os dígitos 0 e 1 desta coleta e distingue o placar visual do posterior.
As medições e o relato abaixo documentam o experimento original.

Registramos 27 capturas do Google Snake, desde a tela inicial até depois de
comer a primeira maçã e virar para cima. Foram enviadas duas teclas programadas:
`Right` para iniciar e `Up` após a acessibilidade informar placar 1. Não houve
decisão do DQN nem demonstração de vitória.

![Curva real depois da primeira maçã](images/google/continuous-01/017.jpg)

O [registro bruto](images/google/continuous-01/capture.json) conserva início e
fim de cada captura, fim da leitura do placar e horário de início das chamadas
de teclado. Os tempos usam um relógio monotônico, em segundos. A sequência
inteira foi preservada; nenhum intervalo foi reduzido para passar nos testes.

## Correção da direção

O detector anterior usava a posição da pupila para decidir o sentido da cabeça.
Esta sequência mostrou que essa associação é incorreta: durante a subida,
as pupilas apontam para baixo. O desenho dos olhos também muda perto da maçã.

Agora o par de olhos fornece posição e eixo da cabeça. O detector compara azul
dos dois lados desse eixo, em uma região atrás da cabeça, para estimar onde
está o pescoço. A direção candidata aponta para o lado oposto. Quando há azul
semelhante dos dois lados, a direção fica indefinida e o rastreador bloqueia.
Essa heurística ainda pode falhar em curvas apertadas, corpo próximo da cabeça
e outras aparências; não é uma prova geométrica universal.

A correção identifica direção para cima nos **12 quadros 015–026**. A trajetória
dos centros dos olhos tem coordenada vertical decrescente, corroborando a
subida nessa amostra. Os quadros 013 e 014 não oferecem o par de olhos esperado
durante a animação junto à maçã; continuam sem detecção válida.

## O placar posterior pode pertencer a outro instante

No print **014**, o cabeçalho ainda mostra **0**:

![Print com placar zero antes da atualização](images/google/continuous-01/014.jpg)

A leitura de acessibilidade concluída depois desse print já informou **1**.
Essa diferença foi conferida visualmente; não implementamos OCR. Por isso,
`score_after` é preservado como leitura posterior e nunca promovido a placar
sincronizado com os pixels. A auditoria marca
`score_synchronized_with_pixels: false` em todos os registros.

## Cadência medida

| Medição | Resultado aproximado |
| --- | ---: |
| Duração mediana da chamada de screenshot | 29 ms |
| Intervalo mediano entre finais de captura | 62 ms |
| Intervalo ao redor da primeira tecla | 255 ms |
| Intervalo ao redor da curva | 342 ms |
| Maior atraso da leitura do placar após o print | 45 ms |

As duas lacunas excedem o limite atual de 200 ms. Com os horários reais, o
rastreador bloqueia já no quadro 001. A auditoria percorre as demais imagens
para estudar falhas de percepção, sem continuar o estado perdido nem emitir
decisões. Não aumentamos o limite de tempo nem fabricamos passos intermediários.

Esses números descrevem esta coleta e incluem as operações realizadas entre
prints. Não são uma medição isolada da latência do teclado ou do relógio interno
do Google. Também não confirmam o corpo inicial hipotético do replay anterior.

## Reproduzir a auditoria

Na pasta `snake-rl`, com a dependência opcional `.[browser]` instalada:

```powershell
.\.venv\Scripts\python.exe -m snake_rl.capture_audit docs/images/google/continuous-01/capture.json --rect 255 220 595 525 --out runs/auditoria-contínua.json
```

O comando cria um JSON novo e retorna **código 2 nesta sequência**, porque
detecta lacunas. Isso é esperado. Arquivos existentes são preservados.
O [relatório versionado](../benchmarks/google-continuous-audit.json) registra
tempos, olhos, direção candidata, maçãs candidatas e as entradas de teclado.
Não reconstrói corpo, não consulta uma rede e não envia teclas.

## Validação e próximo passo

A suíte passou com **65 testes**. As regressões novas cobrem a direção real
para cima, a recusa de direção ambígua, relógios inválidos, preservação de
lacunas e bloqueio do rastreador na primeira lacuna real. Os testes anteriores
de movimento, curva, crescimento e observações continuam passando.

O próximo passo é separar a captura contínua das operações de teclado e
acessibilidade, sincronizar placar e pixels e tratar a breve perda dos olhos
durante a alimentação. Uma sequência sincronizada permitirá validar o corpo
inicial e o crescimento sem depender de informações de instantes diferentes.
