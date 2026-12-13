# Comparação dos agentes no simulador

Avaliação sem treino, com 100 partidas por agente e sementes 20000–20099.
As regras, o início e o limite sem comida são iguais dentro de cada tabuleiro.
Os dados por partida estão nos JSONs de `benchmarks/`.

| Tabuleiro | Agente | Vitórias | Frutas médias | Movimentos médios |
| --- | --- | ---: | ---: | ---: |
| 4×4 | Aleatório | 0/100 | 0,23 | 2,95 |
| 4×4 | DQN, 200 mil passos | 1/100 | 9,07 | 86,16 |
| 4×4 | Ciclo | 100/100 | 13 | 52,17 |
| 4×4 | Ciclo com atalhos | 100/100 | 13 | 52,90 |
| 10×9 | Ciclo | 100/100 | 87 | 1947,81 |
| 10×9 | Ciclo com atalhos | 100/100 | 87 | 1811,04 |
| 10×9 | DQN, 200 mil passos | 0/100 | 3,53 | 181,98 |

No 10×9, os atalhos reduziram a média de movimentos em **7,02%**, mantendo as
100 vitórias observadas. No 4×4, não houve ganho: a média foi ligeiramente maior.
Não alegamos que toda seed ficará mais rápida. Trajetórias diferentes alteram
as casas livres e, portanto, as frutas sorteadas, mesmo usando a mesma seed.

Poucos movimentos também podem significar morrer cedo: compare movimentos
sempre junto de vitórias e frutas. As linhas DQN representam modelos diferentes,
treinados separadamente para 4×4 e 10×9. O novo modelo 10×9 é compatível com a
[conexão ao Google](DQN-GOOGLE.md), mas ainda não aprendeu a vencer.

## Por que os atalhos são seguros no simulador

O agente numera as casas do ciclo. Um atalho é uma casa vizinha na geometria,
mas pode avançar várias posições nessa numeração. Só é aceito se mantiver a
ordem circular dos segmentos, não passar a cauda e não ultrapassar a comida.
Entrar na casa da cauda só é permitido quando ela sai no mesmo movimento,
sem crescimento. Essa regra preserva a saída seguinte pelo ciclo.

O início do simulador já respeita a ordem do percurso. Corpos incompatíveis
são recusados. O algoritmo exige pelo menos um lado par; não resolve o
tabuleiro Normal 17×15. Os atalhos são um agente do **simulador** nesta entrega;
o piloto do navegador aceita ciclo puro, BFS ou o [DQN 10×9](DQN-GOOGLE.md).

```powershell
.\.venv\Scripts\snake-rl.exe watch --preset google-small --agent shortcut
.\.venv\Scripts\snake-rl.exe evaluate --preset google-small --agent shortcut --episodes 100 --seed 20000
```

## Evidência e reprodução

- [Aleatório 4×4](../benchmarks/random-4-release.json)
- [DQN 4×4](../benchmarks/dqn-4-200k-holdout.json) e [modelo](../models/README.md)
- [Ciclo 4×4](../benchmarks/cycle-4-release.json) / [atalhos 4×4](../benchmarks/shortcut-4-release.json)
- [Ciclo 10×9](../benchmarks/cycle-google-small-release.json) / [atalhos 10×9](../benchmarks/shortcut-google-small-release.json)
- [DQN 10×9](../benchmarks/dqn-google-small-200k-holdout.json) e [procedência](../benchmarks/dqn-google-small-provenance.json)

Os testes verificam partidas completas em quadrados e retângulos, crescimento,
ordem circular e rejeição de configurações incompatíveis. As 100 vitórias
medidas aqui não são partidas no site do Google: a execução visual tem seus
próprios resultados em [Piloto Google](PILOTO-GOOGLE.md).
