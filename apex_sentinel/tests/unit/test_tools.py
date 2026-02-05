import pytest
from unittest.mock import AsyncMock, MagicMock
from apex_sentinel.tools.network.nmap import NmapTool

@pytest.mark.asyncio
async def test_nmap_tool_execution(mocker):
    # Mock subprocess
    mock_proc = AsyncMock()
    mock_proc.communicate.return_value = (b'<nmaprun></nmaprun>', b'')
    mock_proc.returncode = 0
    
    mocker.patch('asyncio.create_subprocess_exec', return_value=mock_proc)
    mocker.patch('shutil.which', return_value='/usr/bin/nmap')
    
    # Mock parsing to avoid XML errors on empty input
    mocker.patch.object(NmapTool, '_parse_output', return_value={"ports": []})
    
    tool = NmapTool()
    result = await tool.execute(target="127.0.0.1")
    
    assert isinstance(result, dict)
