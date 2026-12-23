from agent.environment import (NOT_FOUND, get_violation_example,
                               lookup_principle, normalize_name)


def test_existing_principle():
    assert lookup_principle("srp").startswith("srp:")


def test_name_is_normalized():
    assert lookup_principle("  S.R.P ").startswith("srp:")
    assert lookup_principle("Open Closed").startswith("ocp:")
    assert normalize_name("liskov_substitution") == "lsp"


def test_unknown_principle():
    assert lookup_principle("dry").startswith(NOT_FOUND)


def test_violation_example():
    assert get_violation_example("LSP").startswith("lsp violation:")
    assert get_violation_example("kiss").startswith(NOT_FOUND)
