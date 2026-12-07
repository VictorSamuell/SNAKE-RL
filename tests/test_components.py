"""Compara a busca acelerada com uma inundação independente, pixel a pixel."""

import unittest
import numpy as np

from snake_rl.vision import _components


def reference(mask):
    """Implementação pequena e deliberadamente simples para servir de referência."""
    remaining = set(zip(*np.nonzero(mask)))
    groups = set()
    while remaining:
        pending = [remaining.pop()]
        group = set(pending)
        while pending:
            row, col = pending.pop()
            for point in ((row-1, col), (row+1, col), (row, col-1), (row, col+1)):
                if point in remaining:
                    remaining.remove(point)
                    group.add(point)
                    pending.append(point)
        groups.add(frozenset(group))
    return groups


class ComponentTests(unittest.TestCase):
    """A otimização precisa manter regiões, coordenadas e conexão por quatro lados."""

    def test_random_masks_and_area_filter_match_reference(self):
        """Inclui máscaras vazias, cheias, esparsas e densas em tamanhos diferentes."""
        rng = np.random.default_rng(42)
        for shape in ((0, 0), (1, 15), (15, 1), (20, 31)):
            for probability in (0, .1, .5, .9, 1):
                mask = rng.random(shape) < probability
                expected = reference(mask)
                for maximum in (None, 5, 40):
                    actual = {frozenset(map(tuple, points)) for points in
                              _components(mask, max_pixels=maximum)}
                    self.assertEqual(actual, {g for g in expected
                                              if maximum is None or len(g) <= maximum})

    def test_later_bridge_merges_regions_but_diagonal_contact_does_not(self):
        """Uma faixa pode juntar várias anteriores; uma linha vazia quebra conexão."""
        mask = np.array([[1, 0, 1, 0, 1], [1, 1, 1, 1, 1], [0, 0, 0, 0, 0],
                         [1, 0, 0, 0, 0], [0, 1, 0, 0, 0]], dtype=bool)
        actual = {frozenset(map(tuple, points)) for points in _components(mask)}
        self.assertEqual(actual, reference(mask))
        self.assertEqual(sorted(map(len, actual)), [1, 1, 8])


if __name__ == "__main__":
    unittest.main()
