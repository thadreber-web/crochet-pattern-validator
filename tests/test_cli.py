import json
from pathlib import Path

from crochet_validator.cli import main

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"


def test_cli_valid_example(capsys):
    exit_code = main([str(EXAMPLES_DIR / "cat_head.json"), "--strict"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "[VALID]" in captured.out


def test_cli_broken_example_fails_without_fix(capsys):
    exit_code = main([str(EXAMPLES_DIR / "broken_llm_output.json")])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "[INVALID]" in captured.out


def test_cli_broken_example_passes_with_fix(tmp_path, capsys):
    out_file = tmp_path / "fixed.json"
    exit_code = main(
        [
            str(EXAMPLES_DIR / "broken_llm_output.json"),
            "--fix",
            "--output",
            str(out_file),
            "--json",
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0
    payload = json.loads(captured.out)
    assert payload["ok"] is True
    assert len(payload["auto_corrections"]) == 2
    assert out_file.exists()
    fixed = json.loads(out_file.read_text(encoding="utf-8"))
    assert fixed["parts"][0]["rounds"][5]["stitch_total"] == 36
    assert fixed["parts"][0]["rounds"][6]["stitch_total"] == 36
