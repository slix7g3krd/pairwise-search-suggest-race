import pytest
import full.suggest as mod

CASES = [
    ("sug_seq_discard", (1,)),
    ("sug_single_sort", (1,)),
    ("sug_caret_end", (1,)),
    ("sug_ime_commit", (1,)),
    ("sug_clear_on_fail", (1,)),
    ("sug_cache_key", (1,)),
    ("load_suggest", (1,)),
    ("build_suggest", (1,)),
    ("render_suggest", (1,)),
    ("validate_suggest", (1,)),
    ("metrics_suggest", (1,)),
    ("audit_suggest", (1,)),
    ("fallback_suggest", (1,)),
    ("determinism_suggest", (1,)),
    ("replay_suggest", (1,)),
]

@pytest.mark.parametrize("fn_name,args", CASES)
def test_contract(fn_name, args):
    fn = getattr(mod, fn_name)
    assert fn(*args) is not None
