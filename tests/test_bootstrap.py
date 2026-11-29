"""Guard the template-to-project bootstrap: no unresolved placeholders remain."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FILLED_DOCS = (
    "AGENTS.md",
    "README.md",
    "agent_resources/project_specification.md",
    "agent_resources/testing_logging_debugging.md",
    "agent_resources/milestones_specification.md",
    "agent_resources/architecture/architecture_overview.md",
    "agent_resources/architecture/contracts.md",
    "agent_resources/milestones/M0_project_foundation.md",
    "agent_resources/tasks/001_bootstrap_project.md",
)


def test_filled_docs_have_no_placeholders() -> None:
    for relative_path in FILLED_DOCS:
        text = (ROOT / relative_path).read_text(encoding="utf-8")
        assert "TODO:" not in text, f"unresolved placeholder in {relative_path}"
        assert "YYYY. MM. DD." not in text, f"unresolved date in {relative_path}"


def test_product_milestones_have_files() -> None:
    for name in (
        "M1_puzzle_data.md",
        "M2_solving_core.md",
        "M3_web_application.md",
        "M4_verification_and_docs.md",
    ):
        assert (ROOT / "agent_resources" / "milestones" / name).is_file()


def test_project_metadata_declares_python_and_pytest() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'requires-python = ">=3.11"' in text
    assert "pytest" in text
