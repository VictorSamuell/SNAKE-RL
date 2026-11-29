"""Leitura conservadora do placar por exemplos rotulados do próprio cabeçalho.

Cada dígito precisa ter uma amostra de calibração. Não se usa o placar de uma
leitura posterior nem se supõe que um símbolo desconhecido seja o mais próximo.
O perfil é específico da geometria, aparência e escala em que foi calibrado.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def glyph_distance(glyph, template):
    """Erro sobre a união dos pixels, tolerando até um pixel de alinhamento.

    Não estica símbolos: dimensões muito diferentes são recusadas. O limite
    absoluto e a distância ao segundo candidato impedem escolher só o mais próximo.
    """
    if any(abs(a-b) > 1 for a, b in zip(glyph.shape, template.shape)):
        return 1.0
    height = max(glyph.shape[0], template.shape[0])+2
    width = max(glyph.shape[1], template.shape[1])+2
    actual = np.zeros((height, width), dtype=bool)
    actual[1:1+glyph.shape[0], 1:1+glyph.shape[1]] = glyph
    best = 1.0
    for y in range(3):
        for x in range(3):
            candidate = np.zeros_like(actual)
            candidate[y:y+template.shape[0], x:x+template.shape[1]] = template
            union = np.count_nonzero(actual | candidate)
            if union:
                best = min(best, float(np.count_nonzero(actual ^ candidate)/union))
    return best


def _glyphs(rgb, rect, threshold):
    """Separa dígitos brancos por colunas vazias, preservando ruído como ambiguidade."""
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("A captura precisa estar em RGB.")
    if len(rect) != 4 or any(type(v) is not int for v in rect):
        raise ValueError("O recorte precisa conter quatro inteiros.")
    x, y, width, height = rect
    if (min(x, y) < 0 or min(width, height) <= 0
            or x+width > rgb.shape[1] or y+height > rgb.shape[0]):
        raise ValueError("Recorte do placar fora da captura.")
    if type(threshold) is not int or not 0 < threshold < 255:
        raise ValueError("Limiar de branco invalido.")
    mask = rgb[y:y+height, x:x+width].min(axis=2) > threshold
    if not mask.any():
        raise ValueError("score_not_visible")
    if mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any():
        raise ValueError("score_touches_crop_boundary")
    columns = np.flatnonzero(mask.any(axis=0))
    groups = np.split(columns, np.flatnonzero(np.diff(columns) > 1)+1)
    glyphs = []
    for group in groups:
        patch = mask[:, group[0]:group[-1]+1]
        rows = np.flatnonzero(patch.any(axis=1))
        tight = patch[rows[0]:rows[-1]+1]
        if tight.shape[0] < 6 or tight.sum() < 6:
            raise ValueError("noise_or_incomplete_digit")
        glyphs.append(tight)
    return glyphs


def calibrate_profile(document, base_dir):
    """Extrai padrões apenas de amostras cujo placar foi rotulado explicitamente."""
    from PIL import Image
    if not document.get("label_basis") or not document.get("samples"):
        raise ValueError("Declare origem dos rotulos e amostras.")
    rect, threshold = document["rect"], document.get("white_threshold", 170)
    templates, sources, geometry = {}, [], None
    for sample in document["samples"]:
        value = sample["score"]
        if type(value) is not int or value < 0:
            raise ValueError("Rotulo de placar invalido.")
        path = Path(base_dir)/sample["image"]
        with Image.open(path) as capture:
            rgb = np.asarray(capture.convert("RGB"))
        size = [rgb.shape[1], rgb.shape[0]]
        if geometry is not None and size != geometry:
            raise ValueError("As amostras precisam ter a mesma geometria.")
        geometry = size
        glyphs = _glyphs(rgb, rect, threshold)
        if len(glyphs) != len(str(value)):
            raise ValueError("Quantidade de simbolos diferente do rotulo fornecido.")
        for digit, glyph in zip(str(value), glyphs):
            rows = ["".join("1" if p else "0" for p in row) for row in glyph]
            if rows not in templates.setdefault(digit, []):
                templates[digit].append(rows)
        sources.append({"image": sample["image"], "score": value,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    result = {"schema_version": 1, "method": "calibrated_white_digit_templates",
            "capture_size": geometry, "rect": rect, "white_threshold": threshold,
            "matching": "exact_binary_mask",
            "label_basis": document["label_basis"], "calibration_samples": sources,
            "supported_digits": sorted(templates), "templates": templates}
    if document.get("matching") == "bounded_binary_mask":
        result.update(matching="bounded_binary_mask",
                      max_distance=document["max_distance"], min_margin=document["min_margin"])
    return result


def read_score(rgb, profile, *, max_score):
    """Retorna valor ou recusa, usando o método explícito do perfil.

    Perfis históricos usam igualdade exata. O perfil tolerante limita distância
    e exige margem para o segundo candidato. Geometria alterada é sempre recusada.
    """
    result = {"accepted": False, "value": None, "source": "same_image_pixels",
              "reason": None, "digits": []}
    if type(max_score) is not int or max_score < 0:
        raise ValueError("Limite de placar invalido.")
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("A captura precisa estar em RGB.")
    if profile.get("schema_version") != 1:
        raise ValueError("Versao de perfil nao suportada.")
    matching = profile.get("matching")
    if matching not in ("exact_binary_mask", "bounded_binary_mask"):
        raise ValueError("Metodo de comparacao de placar nao suportado.")
    if matching == "bounded_binary_mask" and not (
            0 <= profile.get("max_distance", -1) <= .25
            and 0 < profile.get("min_margin", -1) <= 1):
        raise ValueError("Limites de distancia ou margem invalidos.")
    if [rgb.shape[1], rgb.shape[0]] != profile["capture_size"]:
        return {**result, "reason": "capture_geometry_changed"}
    try:
        glyphs = _glyphs(rgb, profile["rect"], profile["white_threshold"])
    except ValueError as error:
        return {**result, "reason": str(error)}
    recognized = []
    for glyph in glyphs:
        candidates = []
        distances = {}
        for digit, examples in profile["templates"].items():
            if digit not in "0123456789" or len(digit) != 1:
                raise ValueError("Digito invalido no perfil.")
            matched = False
            distances[digit] = 1.0
            for rows in examples:
                if not rows or any(len(row) != len(rows[0]) or set(row)-set("01") for row in rows):
                    raise ValueError("Mascara de calibracao invalida.")
                template = np.asarray([[v == "1" for v in row] for row in rows])
                if matching == "bounded_binary_mask":
                    distances[digit] = min(distances[digit], glyph_distance(glyph, template))
                if template.shape == glyph.shape and np.array_equal(template, glyph):
                    matched = True
            if matched:
                candidates.append(digit)
        if matching == "bounded_binary_mask":
            ranking = sorted(distances, key=distances.get)
            if not ranking or distances[ranking[0]] > profile["max_distance"]:
                return {**result, "reason": "unknown_digit"}
            if len(ranking) > 1 and distances[ranking[1]]-distances[ranking[0]] < profile["min_margin"]:
                return {**result, "reason": "ambiguous_digit"}
            candidates = [ranking[0]]
        if not candidates:
            return {**result, "reason": "unknown_digit"}
        if len(candidates) > 1:
            return {**result, "reason": "ambiguous_digit"}
        digit = candidates[0]
        recognized.append(digit)
        detail = {"digit": digit, "match": matching}
        if matching == "bounded_binary_mask":
            detail["distance"] = distances[digit]
            detail["margin"] = distances[ranking[1]]-distances[digit] if len(ranking) > 1 else 1.0
        result["digits"].append(detail)
    text = "".join(recognized)
    if len(text) > 1 and text.startswith("0"):
        return {**result, "reason": "unexpected_leading_zero"}
    value = int(text)
    if value > max_score:
        return {**result, "reason": "score_above_board_limit"}
    return {**result, "accepted": True, "value": value, "reason": "matched_calibration"}


def main():
    """Calibra exemplos ou lê um print, sempre salvando em um arquivo novo."""
    parser = argparse.ArgumentParser(description="Ler placar nos pixels com calibracao explicita")
    commands = parser.add_subparsers(dest="command", required=True)
    calibrate = commands.add_parser("calibrate")
    calibrate.add_argument("labels", type=Path)
    calibrate.add_argument("--out", required=True, type=Path)
    read = commands.add_parser("read")
    read.add_argument("image", type=Path)
    read.add_argument("--profile", required=True, type=Path)
    read.add_argument("--max-score", type=int, default=252)
    read.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "calibrate":
        document = json.loads(args.labels.read_text(encoding="utf-8"))
        report = calibrate_profile(document, args.labels.parent)
    else:
        from PIL import Image
        profile = json.loads(args.profile.read_text(encoding="utf-8"))
        with Image.open(args.image) as capture:
            report = read_score(np.asarray(capture.convert("RGB")), profile, max_score=args.max_score)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2))
    return 2 if args.command == "read" and not report["accepted"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
