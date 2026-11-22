"""Dimensões do laboratório e presets locais inspirados no Google Snake.

Os presets reproduzem os tamanhos, não os modos especiais, os gráficos ou o
sorteio interno do jogo do Google. Todas as dimensões são colunas × linhas.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Board:
    """Geometria imutável compartilhada pelas regras, observação e visualizador."""

    width: int
    height: int
    preset: str | None = None

    def __post_init__(self):
        """Mantém espaço suficiente para o início padrão de três segmentos."""
        if any(type(value) is not int or value < 4 for value in (self.width, self.height)):
            raise ValueError("Cada dimensao deve ser um inteiro maior ou igual a 4.")

    @property
    def area(self) -> int:
        """Quantidade de casas; também é o comprimento necessário para vencer."""
        return self.width * self.height

    @property
    def supports_cycle(self) -> bool:
        """Um retângulo sem obstáculos admite ciclo se ao menos um lado for par."""
        return self.width % 2 == 0 or self.height % 2 == 0

    @property
    def square_size(self) -> int | None:
        """Mantém o campo size dos relatórios antigos apenas quando é quadrado."""
        return self.width if self.width == self.height else None


# Tamanhos usados pela comunidade Google Snake; a fonte está indicada no README.
PRESETS = {
    "lab-8": Board(8, 8, "lab-8"),
    "google-small": Board(10, 9, "google-small"),
    "google-normal": Board(17, 15, "google-normal"),
    "google-large": Board(24, 21, "google-large"),
}


def resolve_board(size: int | None = None, preset: str | None = None) -> Board:
    """Resolve um preset ou um quadrado personalizado; o padrão continua 8×8."""
    if size is not None and preset is not None:
        raise ValueError("Escolha --size ou --preset, nao os dois.")
    if size is not None:
        return Board(size, size)
    name = preset or "lab-8"
    if name not in PRESETS:
        raise ValueError(f"Preset desconhecido: {name}")
    return PRESETS[name]
