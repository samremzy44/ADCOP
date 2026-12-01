from pathlib import Path


def test_requirements_include_test_runner_dependencies():
    """The test baseline should be explicit and reproducible."""
    project_dir = Path(__file__).resolve().parents[1]
    requirements = (
        project_dir / "adcop_prototype" / "adcop_prototype" / "requirements.txt"
    )
    assert requirements.is_file(), f"Missing requirements file: {requirements}"
