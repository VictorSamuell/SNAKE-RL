# Integração com Google Snake: primeira validação

> Registro histórico da primeira etapa. Para executar a versão atual, que já
> completou partidas no Google, consulte o [manual](MANUAL.md) e o
> [piloto atual](PILOTO-GOOGLE.md). Os trabalhos pendentes abaixo descrevem aquela etapa.

Teste realizado em 22/11/2026 no jogo real:
[Google Snake](https://www.google.com/fbx?fbx=snake_arcade).

## O que foi validado

- Abertura do jogo no navegador integrado e início pelo botão Jogar.
- Captura da arena Normal, 17 colunas × 15 linhas.
- Envio de uma seta para a direita: o placar passou de zero para uma maçã.
- Envio de Esc: abriu a tela de resultado. Não tratamos Esc como pausa de treino.
- Leitura da imagem salva: uma maçã candidata na célula `(12, 7)`, índices a partir de zero.
- Conversão das ações relativas do laboratório para setas absolutas.

**Este teste foi controle programado. Não foi uma partida jogada pelo DQN.**
Não acionamos o botão de demonstração do computador oferecido pelo próprio Google.

## Capturas reais

### Arena antes do primeiro movimento

![Tela inicial do Google Snake no navegador integrado](images/google/01-inicio.jpg)

### Resultado do teste de teclado

![Placar de uma maçã após enviar seta direita e encerrar com Esc](images/google/02-controle-uma-maca.jpg)

A espera de 1200 ms entre a seta e Esc foi um teste pontual de entrada. Não é
uma calibração confiável da velocidade do jogo nem uma política autônoma.

## Reproduzir a análise da captura

Dentro da pasta do projeto, instale a dependência opcional de leitura de imagens:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[browser]"
.\.venv\Scripts\python.exe -m snake_rl.google_adapter docs/images/google/01-inicio.jpg --rect 255 220 595 525 --preset google-normal --out runs/google-capture-analysis.json
```

`--rect` contém x, y, largura e altura **da arena**, sem cabeçalho ou bordas,
na imagem salva. Esses valores pertencem a esta captura; mudar zoom, janela ou
resolução exige nova calibração. Não são coordenadas universais do Google Snake.

O módulo mede frações de pixels vermelhos e azuis por célula na aparência padrão.
Ele retorna candidatos de comida e ocupação visual, não uma lista ordenada da
cobra. Olhos, animação entre células, menus, outros temas e efeitos podem
invalidar a leitura. Não use um relatório de cores como prova de um estado seguro.

O resultado original está em
[`benchmarks/google-initial-perception.json`](../benchmarks/google-initial-perception.json).
O campo `ready_for_dqn` é deliberadamente `false`: ainda faltam dados.

## Interface com o agente

`action_to_key(direction, action)` converte a direção atual e uma ação relativa
em `ArrowUp`, `ArrowRight`, `ArrowDown` ou `ArrowLeft`. Por exemplo, apontando para
baixo, virar à esquerda envia `ArrowRight`. `direction_from_heads()` só aceita
deslocamentos de uma casa e recusa saltos que indiquem quadros perdidos.

Essas funções não injetam teclas por conta própria. No teste documentado, a
ferramenta de navegador realizou as entradas; o módulo Python analisou o arquivo.

## Limites e trabalho restante

O Firefox no Windows não estava disponível para controle pela ferramenta;
usamos o navegador integrado. Nele, a interface de inspeção expôs os limites
do canvas, mas não `getContext()` para ler pixels diretamente. As capturas
funcionaram e foram usadas na análise offline.

Para ligar a rede em tempo real, ainda precisamos:

1. Capturar quadros com latência previsível e detectar quando cada movimento terminou.
2. Rastrear cabeça, direção e ordem completa do corpo, incluindo crescimento.
3. Tratar início, resultado, sobreposições e perda de sincronização sem enviar ações cegas.
4. Adaptar o estado observado ao vetor do ambiente e validar um modelo 17×15.
5. Executar várias partidas e medir desempenho real, separadamente do simulador.

O modelo 4×4 existente tem entradas incompatíveis com 17×15. O modelo curto do
preset Normal apenas verifica a integração de treino; não demonstrou competência.
O início do Google também é diferente do início padrão do nosso simulador.

Portanto, **a integração autônoma ainda não está concluída**. As evidências deste
documento comprovam abertura, captura, análise inicial e controle de teclado.

## Continuação: reconstrução e consulta à rede

O [rastreador e reprodutor de decisões](RASTREAMENTO.md) já reconstrói corpo,
direção e crescimento a partir de detecções completas, verifica consistência e
gera o vetor do modelo. O teste com o modelo 4×4 salvo é offline e usa dados
sintéticos declarados. A [ponte visual experimental](VISAO-COMPUTACIONAL.md)
agora liga pixels aceitos ao rastreador e registra nove novas capturas reais.
Todas foram recusadas por ambiguidade do corpo; falta calibrar a interpolação
e implementar o laço de controle online.

A [leitura temporal calibrada](LEITURA-TEMPORAL.md) já reconstrói um movimento
nessa sequência sob uma hipótese inicial manual. O relatório diferencia
interpolação de movimento confirmado; ainda falta validar a calibração e
curvas/crescimento em capturas contínuas reais antes do controle online.

O [teste posterior com 27 capturas](CAPTURA-CONTINUA.md) registrou a primeira
maçã e uma curva. Corrigiu a estimativa de direção e mediu falhas de cadência
e sincronização do placar; o controle autônomo continua pendente.

A [leitura visual de placar](PLACAR-NO-PRINT.md) agora corrige a associação
com leituras posteriores nessa amostra. O perfil é restrito aos dígitos 0 e 1
e não resolve as lacunas de captura.
