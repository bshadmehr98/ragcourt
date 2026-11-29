"""A flag's list of specs keeps each spec's parameters together (change 0007)."""

from ragcourt.commands.rank import names


def test_parameters_after_a_comma_stay_with_their_spec() -> None:
    assert names("dense,hybrid:fusion=convex,alpha=0.5,bm25") == (
        "dense",
        "hybrid:fusion=convex,alpha=0.5",
        "bm25",
    )
    assert names("mmr:base=dense,lambda_mult=0.7") == ("mmr:base=dense,lambda_mult=0.7",)
    assert names("nomic-embed-text,qwen3-embedding:0.6b") == ("nomic-embed-text", "qwen3-embedding:0.6b")


def test_a_semicolon_separates_whole_specs() -> None:
    assert names("recursive:size=256,overlap=32;fixed:size=60", ";") == (
        "recursive:size=256,overlap=32",
        "fixed:size=60",
    )
    assert names("a;b") == ("a", "b") and names("") is None and names(" a , ,b ") == ("a", "b")
