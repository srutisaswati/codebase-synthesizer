from __future__ import annotations

from typing import Iterable

import torch
from FlagEmbedding import BGEM3FlagModel

from app.core.config import settings


class BGEM3EmbeddingService:
    def __init__(self) -> None:
        self.embedding_model: BGEM3FlagModel | None = None

    def _load(self) -> None:
        if self.embedding_model is not None:
            return

        use_fp16 = torch.cuda.is_available()
        self.embedding_model = BGEM3FlagModel(settings.embedding_model_id, use_fp16=use_fp16)

        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = getattr(self.embedding_model, "model", None)
        if model is not None and hasattr(model, "to"):
            model.to(device)

    def _encode_batch(self, sentences: list[str]) -> torch.Tensor:
        self._load()
        if self.embedding_model is None:
            raise RuntimeError("embedding model failed to load")

        output = self.embedding_model.encode(
            sentences,
            batch_size=settings.embedding_batch_size,
            max_length=settings.embedding_max_length,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False,
        )
        dense_vecs = output["dense_vecs"]
        return torch.as_tensor(dense_vecs, dtype=torch.float32).cpu()

    def _encode_texts(self, texts: list[str]) -> torch.Tensor:
        if not texts:
            return torch.empty((0, 0), dtype=torch.float32)

        batches = []
        batch_size = max(1, settings.embedding_batch_size)
        for i in range(0, len(texts), batch_size):
            batches.append(self._encode_batch(texts[i : i + batch_size]))

        return torch.cat(batches, dim=0) if batches else torch.empty((0, 0), dtype=torch.float32)

    def embed_documents(self, texts: Iterable[str]) -> torch.Tensor:
        return self._encode_texts(list(texts))

    def embed_query(self, query: str) -> torch.Tensor:
        return self._encode_texts([query])[0]


bge_m3_service = BGEM3EmbeddingService()