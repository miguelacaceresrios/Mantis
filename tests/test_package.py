import mantis


def test_package_exposes_version() -> None:
    assert isinstance(mantis.__version__, str)
    assert mantis.__version__
