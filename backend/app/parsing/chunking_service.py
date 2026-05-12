from __future__ import annotations

import hashlib
from pathlib import Path

from app.core.models import SymbolRecord


class ChunkingService:
    def __init__(self, max_lines: int = 120, overlap_lines: int = 40) -> None:
        self.max_lines = max_lines
        self.overlap_lines = overlap_lines

    def _token_count(self, text: str) -> int:
        return len(text.split())

    def _make_header(
        self,
        file_path: str,
        language: str,
        start_line: int,
        end_line: int,
        symbol_name: str | None,
        symbol_type: str,
        chunk_type: str,
    ) -> str:
        return (
            f"FILE: {file_path}\\n"
            f"LANGUAGE: {language}\\n"
            f"SYMBOL: {symbol_name or '-'} ({symbol_type})\\n"
            f"RANGE: {start_line}-{end_line}\\n"
            f"CHUNK_TYPE: {chunk_type}\\n\\n"
        )

    def _build_chunk(
        self,
        file_path: str,
        language: str,
        symbol_name: str | None,
        symbol_type: str,
        chunk_type: str,
        start_line: int,
        end_line: int,
        body: str,
    ) -> dict:
        content = self._make_header(
            file_path=file_path,
            language=language,
            start_line=start_line,
            end_line=end_line,
            symbol_name=symbol_name,
            symbol_type=symbol_type,
            chunk_type=chunk_type,
        ) + body

        digest = hashlib.sha256(content.encode("utf-8", errors="ignore")).hexdigest()
        return {
            "language": language,
            "symbol_name": symbol_name,
            "symbol_type": symbol_type,
            "chunk_type": chunk_type,
            "start_line": start_line,
            "end_line": end_line,
            "token_count": self._token_count(content),
            "content": content,
            "content_hash": digest,
        }

    def chunk_file(
        self,
        file_path: str,
        language: str,
        text: str,
        symbols: list[SymbolRecord],
    ) -> list[dict]:
        lines = text.splitlines()
        rel = str(Path(file_path))
        chunks: list[dict] = []

        # Always include a file-level chunk for broad retrieval.
        chunks.append(
            self._build_chunk(
                file_path=rel,
                language=language,
                symbol_name=None,
                symbol_type="file",
                chunk_type="file",
                start_line=1,
                end_line=max(1, len(lines)),
                body=text,
            )
        )

        for symbol in symbols:
            if symbol.symbol_type not in {"class", "function", "method"}:
                continue
            chunks.append(
                self._build_chunk(
                    file_path=rel,
                    language=language,
                    symbol_name=symbol.symbol_name,
                    symbol_type=symbol.symbol_type,
                    chunk_type="ast_symbol",
                    start_line=symbol.start_line,
                    end_line=symbol.end_line,
                    body=symbol.code,
                )
            )

        if len(chunks) == 1:
            start = 0
            step = max(1, self.max_lines - self.overlap_lines)
            while start < len(lines):
                end = min(len(lines), start + self.max_lines)
                body = "\n".join(lines[start:end])
                if body.strip():
                    chunks.append(
                        self._build_chunk(
                            file_path=rel,
                            language=language,
                            symbol_name=None,
                            symbol_type="fallback",
                            chunk_type="sliding_window",
                            start_line=start + 1,
                            end_line=end,
                            body=body,
                        )
                    )
                if end == len(lines):
                    break
                start += step

        return chunks
