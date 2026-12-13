from pathlib import Path

import pytest

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


@pytest.fixture
def sample():
    return lambda name: (SAMPLES / f"{name}.txt").read_text(encoding="utf-8")
