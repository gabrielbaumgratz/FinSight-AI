import pytest

from app.chunking.base import ChunkingConfig, ChunkStrategy
from app.chunking.hierarchy import build_hierarchy
from app.chunking.strategies import split_table
from app.embeddings.providers import MockHashEmbedding
from app.ingestion.cleaning import assign_sections
from app.ingestion.types import Block, BlockKind
from app.models.enums import ChunkType

LOREM = (
    "Revenue increased because of higher subscription demand in North America. "
    "Operating costs rose with headcount. Management expects margins to recover. "
)


def doc_blocks() -> list[Block]:
    blocks = [
        Block(BlockKind.HEADING, "Results of Operations", 1, 1),
        *[Block(BlockKind.PARAGRAPH, LOREM * 3, 1) for _ in range(3)],
        Block(BlockKind.HEADING, "Risk Factors", 2, 1),
        Block(BlockKind.PARAGRAPH, "Cybersecurity risk could disrupt operations. " * 10, 2),
        Block(
            BlockKind.TABLE,
            "Income (in USD millions)\n|  | FY2024 |\n|---|---|\n"
            "| Revenue | 1,141.3 |\n| Net income | 112.6 |",
            3,
        ),
    ]
    assign_sections(blocks)
    return blocks


@pytest.mark.parametrize("strategy", list(ChunkStrategy))
def test_every_strategy_preserves_text_and_pages(strategy):
    cfg = ChunkingConfig(strategy=strategy, child_tokens=80, child_overlap=10, parent_tokens=300)
    parents = build_hierarchy(doc_blocks(), cfg, embed=MockHashEmbedding().embed_documents)
    children = [c for p in parents for c in p.children]
    assert children
    joined = " ".join(c.content for c in children)
    assert "Cybersecurity risk" in joined and "1,141.3" in joined
    for c in children:
        assert c.page_start is not None and c.page_start <= c.page_end
        assert c.token_count <= 80 * 1.2 or c.chunk_type == ChunkType.TABLE


def test_heading_aware_never_crosses_sections():
    cfg = ChunkingConfig(strategy=ChunkStrategy.HEADING_AWARE, child_tokens=120, child_overlap=0)
    parents = build_hierarchy(doc_blocks(), cfg)
    for p in parents:
        for c in p.children:
            if c.chunk_type == ChunkType.TEXT:
                assert not ("Cybersecurity" in c.content and "Revenue increased" in c.content)


def test_tables_are_isolated_with_caption():
    parents = build_hierarchy(doc_blocks(), ChunkingConfig())
    tables = [c for p in parents for c in p.children if c.chunk_type == ChunkType.TABLE]
    assert len(tables) == 1
    assert tables[0].content.startswith("Income (in USD millions)")
    assert tables[0].section_path == ["Risk Factors"]


def test_large_table_split_repeats_header():
    rows = "\n".join(f"| Item {i} | {i},000.0 |" for i in range(200))
    block = Block(BlockKind.TABLE, f"Big table\n| Line | FY2024 |\n|---|---|\n{rows}", 5)
    parts = split_table(block, max_tokens=150)
    assert len(parts) > 1
    for part in parts:
        lines = part.content.split("\n")
        assert lines[0] == "Big table" and lines[1] == "| Line | FY2024 |"
    all_rows = sum(len(p.content.split("\n")) - 3 for p in parts)
    assert all_rows == 200


def test_overlap_repeats_context_between_children():
    cfg = ChunkingConfig(strategy=ChunkStrategy.FIXED_OVERLAP, child_tokens=60, child_overlap=20)
    children = [
        c for p in build_hierarchy(doc_blocks(), cfg) for c in p.children if c.chunk_type == ChunkType.TEXT
    ]
    shared = sum(
        1 for a, b in zip(children, children[1:], strict=False) if a.content.split(". ")[-1][:30] in b.content
    )
    assert shared >= 1


def test_invalid_config_rejected():
    with pytest.raises(ValueError):
        ChunkingConfig(child_tokens=100, child_overlap=100)
