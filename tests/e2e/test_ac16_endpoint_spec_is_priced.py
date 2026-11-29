"""Guarantee 16: an endpoint embedder written as a spec is priced by its model (design §10.3, §7.3)."""

from pathlib import Path

from ragcourt.testing import FakeOllamaState, fake_endpoint
from tests.conftest import Run, results_of

SPEC = 'embedders = ["endpoint:model=endpoint:remote/m,max_tokens=512", "fake"]'
PRICE = '[prices]\n"endpoint:remote/m" = 1000000\n'


def with_endpoint(project: Path, url: str) -> None:
    toml = project / "ragcourt.toml"
    text = toml.read_text().replace('embedders = ["fake-embed", "fake"]', SPEC)
    toml.write_text(text + f'\n[endpoints.remote]\nbase_url = "{url}"\n' + PRICE)


def test_ac16_the_plan_prices_an_endpoint_spec_by_its_model(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    project, _ = rank_project
    with_endpoint(project, "http://127.0.0.1:9")
    code, _, err = run("rank", corpus, "--yes", "--budget-usd", "0.5")
    assert code == 4
    assert "over the budget of $0.5" in err


def test_the_results_price_an_endpoint_spec_by_its_model(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    project, _ = rank_project
    with fake_endpoint() as (url, _):
        with_endpoint(project, url)
        code, _, err = run("rank", corpus, "--yes")
    assert code == 0, err
    assert results_of(project)["cost_usd"] > 0
