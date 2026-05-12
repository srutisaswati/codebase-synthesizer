from __future__ import annotations

import json
from pathlib import Path

import faiss
import numpy as np

from app.core.config import settings


EMBEDDING_DIM = 1024


class FaissService:
    def _index_path(self, project_id: int) -> Path:
        return Path(settings.index_root) / f"project_{project_id}.index"

    def _meta_path(self, project_id: int) -> Path:
        return Path(settings.index_root) / f"project_{project_id}.meta.json"

    def save(self, project_id: int, vectors: np.ndarray, chunk_ids: list[int]) -> None:
        if vectors.dtype != np.float32:
            vectors = vectors.astype(np.float32)

        if vectors.ndim != 2 or vectors.shape[1] != EMBEDDING_DIM:
            raise ValueError(
                f"embedding dimension mismatch for project {project_id}: expected {EMBEDDING_DIM}, got {vectors.shape}"
            )

        index = faiss.IndexFlatL2(EMBEDDING_DIM)
        if len(vectors) > 0:
            index.add(vectors)

        faiss.write_index(index, str(self._index_path(project_id)))
        self._meta_path(project_id).write_text(
            json.dumps({"chunk_ids": chunk_ids, "embedding_dim": EMBEDDING_DIM}, ensure_ascii=True),
            encoding="utf-8",
        )

    def exists(self, project_id: int) -> bool:
        return self._index_path(project_id).exists() and self._meta_path(project_id).exists()

    def load(self, project_id: int) -> tuple[faiss.Index, list[int]]:
        index = faiss.read_index(str(self._index_path(project_id)))
        meta = json.loads(self._meta_path(project_id).read_text(encoding="utf-8"))

        index_dim = int(getattr(index, "d", -1))
        meta_dim = int(meta.get("embedding_dim", index_dim))
        if index_dim != EMBEDDING_DIM or meta_dim != EMBEDDING_DIM:
            raise ValueError(
                "FAISS index dimension mismatch: "
                f"expected {EMBEDDING_DIM}, index has {index_dim}, metadata has {meta_dim}. "
                f"Re-index project {project_id} with the current embedding model."
            )

        return index, [int(x) for x in meta.get("chunk_ids", [])]

    def search(self, project_id: int, query_vector: np.ndarray, top_k: int) -> list[tuple[int, float]]:
        index, chunk_ids = self.load(project_id)
        if len(chunk_ids) == 0:
            return []

        q = query_vector.astype(np.float32)
        if q.ndim == 1:
            q = q.reshape(1, -1)

        scores, idxs = index.search(q, top_k)
        out: list[tuple[int, float]] = []
        for pos, score in zip(idxs[0], scores[0]):
            if pos < 0 or pos >= len(chunk_ids):
                continue
            out.append((chunk_ids[pos], float(score)))
        return out

    def delete(self, project_id: int) -> None:
        self._index_path(project_id).unlink(missing_ok=True)
        self._meta_path(project_id).unlink(missing_ok=True)


faiss_service = FaissService()
