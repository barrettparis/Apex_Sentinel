import pytest
from unittest.mock import AsyncMock
from apex_sentinel.core.orchestrator import Orchestrator

@pytest.mark.asyncio
async def test_orchestrator_flow(mocker):
    # Mock agents to avoid real execution
    mocker.patch('apex_sentinel.core.orchestrator.explorer_agent', return_value={"scan_results": {"ports": []}})
    mocker.patch('apex_sentinel.core.orchestrator.scanner_agent', return_value={"vulnerabilities": []})
    mocker.patch('apex_sentinel.core.orchestrator.attacker_agent', return_value={"success": False})
    mocker.patch('apex_sentinel.core.orchestrator.remediator_agent', return_value={})
    mocker.patch('apex_sentinel.core.orchestrator.quantum_agent', return_value={})
    
    # Mock sandbox
    mock_sandbox = AsyncMock()
    mocker.patch('apex_sentinel.core.orchestrator.DockerSandboxManager', return_value=mock_sandbox)
    
    orch = Orchestrator(sandbox_mode="docker")
    report = await orch.run_mission("127.0.0.1")
    
    assert report["target"] == "127.0.0.1"
    assert "explorer" in report
    assert "scanner" in report
