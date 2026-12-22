"""Run one checker so that a crash in it is one finding, not the end of the report."""


def guarded(name, fn):
    """`fn(*args) -> (errors, warnings)`; an exception becomes an error that names the check."""
    def run(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as e:                      # noqa: BLE001 - the point is that nothing escapes
            return [f"internal error in the {name} check ({type(e).__name__}: {e}); "
                    "usually a value of the wrong type — please report it"], []
    return run
