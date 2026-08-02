import schemasplint


def test_package_version():
    """Verify package version is defined."""
    assert schemasplint.__version__ == "0.1.0"
