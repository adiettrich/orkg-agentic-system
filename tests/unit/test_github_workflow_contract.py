"""Structural safety checks for the manual GitHub workflow; no network."""

from pathlib import Path


def test_manual_candidate_workflow_guards() -> None:
    text = Path(".github/workflows/manual-candidate-research.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in text
    assert "schedule:" not in text
    assert "contents: read" in text and "persist-credentials: false" in text
    assert "cancel-in-progress: false" in text and "timeout-minutes: 10" in text
    assert "RESEARCH_QUERY: ${{ inputs.query }}" in text
    assert '"${{ inputs.query }}"' not in text
    assert "python -m orkg_system.workflows.github_candidates" in text
    assert "if: ${{ success() }}" in text and "if-no-files-found: error" in text
    assert "retention-days: 7" in text
    assert "actions/checkout@11d5960a326750d5838078e36cf38b85af677262" in text
    assert "actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065" in text
    assert "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" in text
