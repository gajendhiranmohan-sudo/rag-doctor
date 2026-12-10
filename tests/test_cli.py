from typer.testing import CliRunner

import ragdoctor
from ragdoctor.cli import app


def test_version():
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.output.strip() == f"ragdoctor {ragdoctor.__version__}"


def test_public_api_imports():
    for name in ragdoctor.__all__:
        assert hasattr(ragdoctor, name), name
