from __future__ import annotations

import logging
from typing import Any

from app.core.models import SymbolRecord

logger = logging.getLogger(__name__)

NODE_TYPE_MAP = {
    "python": {
        "class_definition": "class",
        "function_definition": "function",
    },
    "javascript": {
        "class_declaration": "class",
        "function_declaration": "function",
        "method_definition": "method",
    },
    "typescript": {
        "class_declaration": "class",
        "function_declaration": "function",
        "method_definition": "method",
    },
    "java": {
        "class_declaration": "class",
        "method_declaration": "method",
    },
}


class TreeSitterService:
    def __init__(self) -> None:
        self._parsers: dict[str, Any] = {}

    def _get_parser(self, language: str):
        if language in self._parsers:
            return self._parsers[language]
        try:
            from tree_sitter_languages import get_parser

            parser = get_parser(language)
            self._parsers[language] = parser
            return parser
        except Exception as exc:
            logger.warning("parser unavailable: %s", exc)
            return None

    def parse_symbols(self, path: str, language: str, text: str) -> list[SymbolRecord]:
        parser = self._get_parser(language)
        if parser is None:
            return []

        node_types = NODE_TYPE_MAP.get(language, {})
        if not node_types:
            return []

        source_bytes = text.encode("utf-8", errors="ignore")
        lines = text.splitlines()

        try:
            tree = parser.parse(source_bytes)
        except Exception as exc:
            logger.warning("parse failed for %s: %s", path, exc)
            return []

        symbols: list[SymbolRecord] = []

        def node_text(node) -> str:
            start_row = node.start_point[0]
            end_row = node.end_point[0]
            return "\n".join(lines[start_row : end_row + 1])

        def extract_name(node) -> str | None:
            name_node = node.child_by_field_name("name")
            if name_node is None:
                return None
            raw = source_bytes[name_node.start_byte : name_node.end_byte]
            return raw.decode("utf-8", errors="ignore").strip() or None

        def walk(node, parent: str | None = None) -> None:
            mapped = node_types.get(node.type)
            this_parent = parent
            if mapped:
                name = extract_name(node)
                symbol = SymbolRecord(
                    symbol_name=name,
                    symbol_type=mapped,
                    start_line=int(node.start_point[0]) + 1,
                    end_line=int(node.end_point[0]) + 1,
                    code=node_text(node),
                    parent_symbol=parent,
                )
                symbols.append(symbol)
                this_parent = name or parent

            for child in node.children:
                walk(child, this_parent)

        walk(tree.root_node)
        return symbols
