# Dos pixels ao rastreador

> Registro histórico do detector estrito por imagem. As recusas abaixo pertencem
> a essa abordagem e coleta. O [piloto atual](PILOTO-GOOGLE.md) usa acompanhamento
> temporal e já completou partidas; veja os comandos no [manual](MANUAL.md).

Continuação: a [leitura temporal calibrada](LEITURA-TEMPORAL.md) processa esses
prints em sequência e reconstrói um movimento sob uma hipótese inicial explícita.
A [sequência real com curva](CAPTURA-CONTINUA.md) levou à correção da direção:
o detector usa o pescoço em vez do olhar das pupilas. Os critérios estritos de
ocupação por imagem continuam recusando as nove capturas iniciais.

O módulo `vision.py` identifica **candidatos** à cabeça, direção, corpo e maçã
na aparência azul padrão. `VisualTracker` conecta uma detecção aceita ao
`SnakeTracker`. Esta versão ainda não consegue reconstruir o corpo nas capturas
reais coletadas: as nove foram bloqueadas. Não há partida autônoma com o DQN.

## O que observamos no Google

Capturamos uma tela inicial e oito quadros após enviar uma única seta para a
direita. Esse movimento foi programado, sem decisão de um modelo. O placar
visível antes e depois da sequência era zero; o valor foi fornecido ao detector,
não reconhecido por OCR.

![Estado inicial usado na calibração](images/google/03-deteccao-inicial.jpg)

![Quadro real durante o movimento](images/google/04-movimento-07.jpg)

Nas nove imagens, o detector encontrou um par de olhos, direção candidata para
a direita e maçã na célula `(12, 7)`. As coordenadas começam em zero, com origem
no canto superior esquerdo. O tabuleiro calibrado tem 17 colunas e 15 linhas.

O desenho cruza fronteiras entre casas. Na captura inicial, por exemplo, há
azul forte em duas casas e azul parcial em outras duas. Arredondar tudo ou
escolher apenas as três casas esperadas esconderia a incerteza. Por isso,
**0 de 9 imagens produziram um Frame aceito**. Isso é uma limitação medida do
detector, não uma demonstração de desempenho do agente.

O [relatório versionado](../benchmarks/google-visual-detection.json) contém os
candidatos e motivos de recusa de cada imagem. Os intervalos de início/fim de
captura estão em [capturas-movimento.json](images/google/capturas-movimento.json).
São horários do transporte, não instantes de atualização da lógica do jogo.
O tempo zero da imagem inicial no relatório é apenas uma referência; a série
não constitui uma sequência validada para o rastreador.

## Como funciona

1. Recorta a arena conforme a calibração fornecida e mede vermelho e azul por casa.
2. Separa regiões brancas conectadas. Procura dois olhos de tamanho semelhante,
   rodeados de azul. Usa o eixo dos olhos e o azul do pescoço para estimar a
   direção, recusando casos com suporte semelhante dos dois lados.
3. Usa o centro do par como candidato à cabeça. Um centro entre casas é recusado.
4. Verifica corpo, comida e o placar fornecido. Casas parcialmente azuis,
   comprimento incompatível, falta de comida ou múltiplos pares impedem um Frame.
5. `VisualTracker` exige corpo inicial ordenado explicitamente. Depois, o
   rastreador valida cada transição. Uma recusa visual invalida o estado antigo
   e exige nova inicialização; nenhuma tecla é enviada.

Os limiares são experimentais: azul em pelo menos 55% da célula é candidato
a ocupação; entre 8% e 55% é ambíguo. O centro dos olhos deve ficar a até 10%
de uma casa do centro da célula. Esses números não são regras do Google.
Até a relação comprimento = placar + 3 é uma hipótese explícita do adaptador,
que precisa ser confirmada na calibração temporal antes do uso online.

Não há reconhecimento automático de menus, placar ou skins alternativas.
O chamador deve sinalizar oclusão com `clear=False`. Uma aprovação heurística
de pixels não comprova ausência de quadros perdidos nem sincronização real.

## Reproduzir a análise

Na pasta do projeto, instale a dependência opcional para ler PNG/JPEG:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[browser]"
.\.venv\Scripts\python.exe -m snake_rl.vision docs/images/google/03-deteccao-inicial.jpg --rect 255 220 595 525 --preset google-normal --score 0 --out runs/deteccao-inicial.json
```

O comando grava um JSON novo. Nesta captura, a recusa é esperada: `accepted`
fica `false`, com `partial_body_cells` e `body_length_score_mismatch`.
O programa retorna código 2 em uma recusa visual e 0 quando aceita um Frame.
Troque o nome da saída em outra execução; arquivos existentes são preservados.
O recorte é específico desses prints de 1105 × 893 pixels. Se mudar zoom,
janela ou tamanho da arena, é necessário recalibrar.

`ready_for_dqn` permanece falso no relatório visual: emitir um Frame não
substitui inicialização, ordenação do corpo, relógio e rastreamento. Uma
observação só fica disponível por `VisualTracker.tracker.observation()` depois
de todas as verificações do rastreador.

## O que os testes demonstram

A suíte completa passou com **50 testes** nesta etapa. Os sete novos testes
de visão verificam quatro direções em três escalas sintéticas, movimento,
captura repetida, olhos ausentes, comida ausente, placar inconsistente,
interpolação, oclusão, calibração inválida e perda de sincronização. Também
reproduzem a recusa das nove capturas reais versionadas.

As imagens sintéticas têm limites de células definidos. Elas validam a
ligação pixels → Frame → rastreador, mas não demonstram leitura confiável da
animação do Google. O próximo passo é calibrar a posição do desenho em relação
à célula lógica e rastrear cabeça/cauda entre quadros, incluindo curvas e
crescimento. Depois será possível medir a cadência e ligar decisões ao teclado.
