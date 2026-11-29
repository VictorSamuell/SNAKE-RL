# Piloto visual no Google Snake

O piloto escolheu movimentos no **Google Snake real** e chegou a **duas maçãs**
em uma tentativa curta. Usa BFS com simulação de crescimento e busca de uma
saída até a cauda. É uma estratégia programada: não usa o modelo DQN,
não treina durante a partida e não garante preencher o tabuleiro.

![Placar de duas maçãs na tentativa real](images/google/live-bfs-01/00026.jpg)

## Executar no Windows

No PowerShell, dentro do repositório `snake-rl`:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[browser-control]"
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m snake_rl.browser --seconds 60
```

Depois da instalação também existe o atalho `.\.venv\Scripts\snake-google.exe`.
O comando abre uma janela nova, sem usar o perfil pessoal do navegador.

1. Configure **mapa pequeno**, **velocidade tartaruga**, **uma maçã**, paredes
   e aparência padrão. Não selecione reprodução automática.
2. Clique **Jogar**, deixando a cobra parada na tela com as instruções de setas.
   Não inicie a partida manualmente.
3. Volte ao terminal e pressione **Enter**. A primeira seta vem do piloto.
4. **Ctrl+C no terminal** encerra. O prazo de `--seconds` também encerra;
   aumentar esse prazo não treina nem aumenta o limite do leitor de placar.

Não redimensione, altere o zoom ou jogue junto. A calibração espera viewport
1105×893, arena `[263, 221, 580, 522]`, mapa 10×9 e escala de pixels 1.
Se a renderização diferir, o comando pode encerrar já no primeiro quadro.

**Limite atual:** reconhece os dígitos **0, 1 e 2**. Um 3 desconhecido encerra
a tentativa. A inclusão do 2 foi verificada por replay da captura em que foi
calibrado, sem avaliação independente. Esta é uma demonstração curta,
não um jogador pronto para partidas completas.

O motor foi exercitado ao vivo pelo transporte CUA no navegador integrado.
O novo cliente Python/Playwright tem testes com transporte substituído e
capturas reais; **ainda não foi validado de ponta a ponta em sua própria janela**.
Fonte, JPEG, escala e latência podem exigir nova calibração. Teste com
transporte falso não é apresentado como teste real.

## Evidência registrada

As 27 imagens originais estão em [live-bfs-01](images/google/live-bfs-01/).
[capture.json](images/google/live-bfs-01/capture.json) guarda os horários;
[events.jsonl](images/google/live-bfs-01/events.jsonl), as decisões originais.
Esses registros não foram alterados para refletir correções posteriores.

- O piloto escolheu direita, baixo, esquerda, baixo e esquerda a partir das
  imagens e da comida. Não foi uma sequência previamente programada.
- O último print mostra **2 maçãs**, mas o controlador original registrava
  **1 confirmada**, pois o perfil usado só reconhecia 0/1.
- A parada original foi `score_unreadable` / `unknown_digit`, seguida de Escape.
- O replay com o novo perfil confirma comprimento 5 e termina aguardando a
  animação da próxima comida. Isso não é uma nova partida.
- O resultado demonstra captura → decisão → teclado por poucos segundos.
  Não mede taxa de vitória, confiabilidade entre partidas ou força da rede.

## Como funciona

```mermaid
flowchart LR
    A[Print] --> B[Olhos, comida e placar]
    B --> C[Hipótese de corpo e movimento]
    C --> D[BFS e busca de saída até a cauda]
    D --> E[Antecipação experimental da curva]
    E --> F[Seta na página]
    F --> A
```

O desenho da cabeça fica atrás do movimento lógico. Uma posição inicial
declarada e um deslocamento calibrado dos olhos estimam esse movimento.
Nas curvas, usamos o eixo dos olhos e o histórico de teclas: as pupilas
olham para a fruta e o pescoço fica ambíguo durante a animação.

O corpo é uma **hipótese propagada**, não uma leitura independente de todos
os segmentos. Durante ocultação curta, aceitamos até dois passos compatíveis
com a direção anterior e a tecla enviada. Essa reconstrução pode errar.
O placar valida crescimento, mas não comprova sozinho toda a rota.

O piloto interrompe se o intervalo de capturas supera 250 ms, a hipótese
colide, o placar é inconsistente/desconhecido ou a observação não se recupera
no limite configurado. O cliente recusa decisões atrasadas e solicita Escape
na saída; fechar sua janela dedicada garante o fim do controle.

## Resultados e diagnóstico

Cada execução cria `runs/google/<data-hora>/` (ou uma pasta nova de `--out`).
Esses dados ficam locais e são ignorados pelo Git:

| Arquivo | Conteúdo |
| --- | --- |
| `config.json` | Geometria, início, velocidade e limites |
| `score-profile.json` | Calibração exata usada |
| `00000.jpg`, … | Capturas originais |
| `events.jsonl` | Decisões, horários e confirmação do envio das teclas |
| `summary.json` | Motivo de saída e último estado confirmado |

`score_unreadable`: dígito/layout não reconhecido. `capture_gap` ou
`stale_decision`: atraso. `eyes_unavailable`: olhos não recuperados.
`initial_pose_mismatch`: início diferente. `duration_limit`: prazo atingido,
não vitória.

O serviço `python -m snake_rl.live` continua disponível para captura externa
por arquivos e **não envia teclas**. O cliente completo é `snake_rl.browser`.

## Testes e critérios pendentes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Cobertura: busca com barreiras, crescimento, movimentos legais no simulador,
replay das 27 capturas, tempo inválido, comida ausente, logs e término.

Para chamar a integração de jogador confiável, faltam calibrar os demais
dígitos com amostras independentes, verificar o cliente em sua janela e medir
partidas completas e falhas de sincronização. Depois será possível comparar
o DQN com este planejador.

APIs: [capturas Playwright](https://playwright.dev/python/docs/screenshots),
[teclado](https://playwright.dev/python/docs/api/class-keyboard) e
[instalação do Chromium](https://playwright.dev/python/docs/browsers).
