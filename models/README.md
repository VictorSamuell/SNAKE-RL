# Modelos DQN de referência

`dqn-4-seed42-200k.zip` é a rede treinada no simulador **4×4** por 200 mil
movimentos, com seed 42. O arquivo tem cerca de 402 KiB. A configuração original
está em `dqn-4-seed42-200k.training.json`; o hash e as versões das dependências
estão em [proveniência](../benchmarks/dqn-4-provenance.json).

Em 100 sementes reservadas (20000–20099), sem exploração ou atualização de pesos,
fez **9,07 frutas em média e 1 vitória**. O máximo no 4×4 é 13 frutas. Isso
demonstra aprendizado em relação ao aleatório, mas não um jogador que vence
consistentemente. Não é a política que controla o navegador.

```powershell
.\.venv\Scripts\snake-rl.exe watch --agent dqn --size 4 --model models/dqn-4-seed42-200k.zip
.\.venv\Scripts\snake-rl.exe evaluate --agent dqn --size 4 --model models/dqn-4-seed42-200k.zip --episodes 100 --seed 20000
```

Para repetir o protocolo de treinamento em uma pasta nova:

```powershell
.\.venv\Scripts\snake-rl.exe train --size 4 --steps 200000 --seed 42 --threads 1 --out runs/meu-dqn-4
```

Versões, plataforma e operações numéricas podem mudar os pesos finais. A seed
ajuda na reprodução, mas não promete igualdade entre todas as plataformas.
Modelos para outros tamanhos precisam de um treinamento próprio.

## Modelo Google pequeno 10×9

`dqn-google-small-seed42-200k.zip` foi treinado por 200 mil movimentos em CPU,
com seed 42. Em 100 partidas reservadas do simulador, fez 3,53 frutas em média
e não venceu. Ele é compatível com o piloto visual, mas ainda é experimental.

```powershell
.\.venv\Scripts\snake-rl.exe watch --agent dqn --preset google-small --model models/dqn-google-small-seed42-200k.zip
.\.venv\Scripts\snake-google.exe --auto-setup --agent dqn --model models/dqn-google-small-seed42-200k.zip --clock-mode realtime
```

A configuração está em `dqn-google-small-seed42-200k.training.json`; consulte
[procedência](../benchmarks/dqn-google-small-provenance.json),
[avaliação](../benchmarks/dqn-google-small-200k-holdout.json) e
[ensaios no Google](../docs/DQN-GOOGLE.md). A rede não é substituída pelo ciclo
quando erra, e as vitórias do ciclo não são atribuídas a este modelo.
