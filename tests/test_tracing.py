import sys

from app.tracing import observe


def test_tracing_is_off_by_default_and_changes_nothing():
    def func():
        return 1

    assert observe("step")(func) is func
    assert "langfuse" not in sys.modules
