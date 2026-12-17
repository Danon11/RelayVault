import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, Mock

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import server


async def call(client, tool, **args):
    params = StdioServerParameters(command=sys.executable,
        args=[str(Path(server.__file__).resolve()),client],env={"RELAY_DB":str(server.DB)})
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        assert len((await session.list_tools()).tools)==6
        result = await session.call_tool("relay_"+tool, {"project":"Demo",**args})
        assert not result.isError, result
        return result.content[0].text


async def test():
    assert "#1" in await call("codex","save",body="Проверить разрушения")
    rows = json.loads(await call("antigravity","recall",query="разруш"))
    assert rows[0]["source"]=="codex"
    assert "#2" in await call("opencode","save",body="Готово",share=True)
    assert json.loads(await call("codex","recall",after_id=1))[0]["source"]=="opencode"
    assert server.relay_recall("Other")=="[]"
    assert server.relay_savant("demo",[2],"q").startswith("Disabled")
    with patch.dict(os.environ,RELAY_SUBQ="1",COMMANDCODE_API_KEY="test"), patch.object(server.gateway.httpx,"post") as post:
        try:
            server.relay_savant("demo",[2,1],"q")
            raise AssertionError()
        except ValueError:
            post.assert_not_called()
        post.return_value = Mock(is_success=True)
        post.return_value.json.return_value={"choices":[{"message":{"content":"ok"}}]}
        assert server.relay_savant("demo",[2],"q")=="ok"
        assert "Готово" in post.call_args.kwargs["json"]["messages"][1]["content"]
    assert server.relay_forget("demo",1)=="Deleted"
    assert server.relay_recall("demo","разруш")=="[]"
    print("PASS: stdio handoffs, FTS, isolation, deletion, cloud gates and mock API")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,RELAY_SUBQ="0"):
        server.DB=Path(tmp)/"test.sqlite"
        asyncio.run(test())
