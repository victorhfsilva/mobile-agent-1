from __future__ import annotations

from pathlib import Path

import pytest

from pentest_agent.agent.coverage import CoverageLedger
from pentest_agent.errors import ToolError

def test_registra_e_deduplica(tmp_path):
    ledger = CoverageLedger(tmp_path)
    first = ledger.record(test="troca-de-id", result="safe", endpoint="/a")
    again = ledger.record(test="troca-de-id", result="vulnerable", endpoint="/a")
    assert first.id == again.id
    assert again.result == "vulnerable"
    assert len(ledger) == 1

def test_endpoints_distintos_sao_itens_distintos(tmp_path):
    ledger = CoverageLedger(tmp_path)
    ledger.record(test="troca-de-id", result="safe", endpoint="/a")
    ledger.record(test="troca-de-id", result="safe", endpoint="/b")
    assert len(ledger) == 2

def test_resultado_invalido(tmp_path):
    ledger = CoverageLedger(tmp_path)
    with pytest.raises(ToolError):
        ledger.record(test="x", result="talvez")

def test_teste_obrigatorio(tmp_path):
    ledger = CoverageLedger(tmp_path)
    with pytest.raises(ToolError):
        ledger.record(test="", result="safe")

def test_missing_e_cobertura(tmp_path):
    ledger = CoverageLedger(tmp_path)
    ledger.record(test="troca-de-id", result="safe")
    assert ledger.missing(["troca-de-id", "dois-usuarios"]) == ["dois-usuarios"]
    ledger.record(test="dois-usuarios", result="vulnerable")
    assert ledger.missing(["troca-de-id", "dois-usuarios"]) == []

def test_counts_e_persistencia(tmp_path):
    ledger = CoverageLedger(tmp_path)
    ledger.record(test="a", result="vulnerable")
    ledger.record(test="b", result="safe")
    ledger.record(test="c", result="inconclusive")
    counts = ledger.counts()
    assert counts["vulnerable"] == 1
    assert counts["safe"] == 1
    assert counts["inconclusive"] == 1
    assert (tmp_path / "coverage.json").is_file()
