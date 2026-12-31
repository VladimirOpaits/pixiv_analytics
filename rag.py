"""PageUnit y búsqueda de referencias visuales sobre los artefactos de WD14."""

from pathlib import Path

import numpy as np


def page_unit(manga, path):
    # El recolector escribe pNNN. Enumerar la lista comprimiría los huecos.
    stem = Path(path).stem
    if not stem.startswith("p") or not stem[1:].isdigit():
        raise ValueError(f"Se esperaba pNNN.ext: {path}")
    idx = int(stem[1:])
    count = int(manga["page_count"])
    if not 0 <= idx < count:
        raise ValueError(f"Página fuera de rango: {path}")
    mode = manga.get("source_mode", "")
    return {
        "manga_id": int(manga["manga_id"]),
        "author_id": int(manga["author_id"]),
        "page_count": count,
        "page_idx": idx,
        "is_cover": idx == 0,
        "norm_pos": None if idx == 0 else (idx - 1) / max(count - 2, 1),
        "source_mode": mode,
        "audience": {"male_r18": "male", "female_r18": "female"}.get(mode, "unknown"),
    }


def windows(rows, width):
    """Índices ordenados de ventanas completas, sin saltar páginas ausentes."""
    if width not in (1, 2, 3):
        raise ValueError("W debe ser 1, 2 o 3")
    index = {}
    for i, row in enumerate(rows):
        if row["is_cover"]:
            continue
        key = (row["manga_id"], row["page_idx"])
        if key in index:
            raise ValueError(f"Página repetida: {key}")
        index[key] = i
    for manga, start in sorted(index):
        keys = [(manga, start + offset) for offset in range(width)]
        if all(key in index for key in keys):
            yield tuple(index[key] for key in keys)


def references(rows, embeddings, width=2, k=1, minimum=0.0, maximum=0.95):
    """kNN por ventana con MMR y un máximo de dos referencias por obra donante.

    Cada consulta es independiente. El director lleva el presupuesto del capítulo.
    """
    if len(embeddings) != len(rows):
        raise ValueError("No coinciden las páginas y los embeddings")
    spans = list(windows(rows, width))
    if not spans:
        return
    vectors = np.asarray(embeddings, dtype=np.float32)[np.asarray(spans)].reshape(len(spans), -1)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms == 0).any():
        raise ValueError("Embedding vacío o no finito")
    vectors /= norms
    ids = np.array([rows[s[0]]["manga_id"] for s in spans])
    authors = np.array([rows[s[0]]["author_id"] for s in spans])
    for i, query in enumerate(spans):
        scores = vectors @ vectors[i]
        valid = ((ids != ids[i]) & (authors != authors[i])
                 & (scores >= minimum) & (scores < maximum))
        selected = []
        redundancy = np.zeros_like(scores)
        while valid.any() and len(selected) < k:
            j = int(np.argmax(np.where(valid, 0.75 * scores - 0.25 * redundancy, -np.inf)))
            selected.append(j)
            redundancy = np.maximum(redundancy, vectors @ vectors[j])
            valid &= redundancy < maximum
            valid[j] = False
            if sum(ids[t] == ids[j] for t in selected) >= 2:
                valid &= ids != ids[j]
        yield query, [(spans[j], float(scores[j])) for j in selected]
