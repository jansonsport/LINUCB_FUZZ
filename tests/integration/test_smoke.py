import pytest

from agentic_fuzzing.bootstrap import (
    build_binary,
    llvm_tools,
    tinycc_smoke,
    toy_coverage_smoke,
    toy_edge_smoke,
)

pytestmark = pytest.mark.integration


def test_real_toy_coverage():
    try:
        llvm_tools()
    except FileNotFoundError as error:
        pytest.skip(str(error))
    report = toy_coverage_smoke()
    assert report["unique_regions"]["A"] >= 1
    assert report["unique_regions"]["B"] >= 1


def test_real_toy_edge_coverage():
    report = toy_edge_smoke()
    assert report["unique_edges"] == {"A": 1, "B": 1}


@pytest.mark.parametrize("mode", ["plain", "coverage", "sanitizer"])
def test_real_tinycc_compilation(mode):
    try:
        build_binary(mode)
    except FileNotFoundError as error:
        pytest.skip(str(error))
    report = tinycc_smoke(mode)
    assert report["fixtures"]["expressions.c"]["outcome"] == "accepted"
    assert report["fixtures"]["rejected.c"]["outcome"] == "rejected"
    if mode == "coverage":
        assert report["fixtures"]["rejected.c"]["regions"] > 0
        assert report["different_regions_expressions_vs_pointers"] > 0
