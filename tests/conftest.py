import pytest

from comparador.__main__ import main


@pytest.fixture(scope="session")
def lake(tmp_path_factory):
    """El caso completo, corrido una vez por sesión (GX tarda unos segundos)."""
    lake = tmp_path_factory.mktemp("lake")
    assert main(["--lake", str(lake)]) == 0
    return lake
