from typing import Dict, Any, List
from apex_sentinel.tools.base import BaseTool

try:
    from duckduckgo_search import DDGS
    HAS_DDGS = True
except ImportError:
    HAS_DDGS = False

class WebSearchTool(BaseTool):
    """Performs web searches to find exploits and documentation."""
    tool_name = "web_search"

    async def execute(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        if not HAS_DDGS:
            return {"error": "duckduckgo-search library not installed. Cannot perform search."}
        
        try:
            results = []
            # Use the synchronous DDGS in a way that doesn't block if possible, 
            # but for simplicity in this context we run it directly.
            with DDGS() as ddgs:
                # ddgs.text returns a generator
                for r in ddgs.text(query, max_results=max_results):
                    results.append(r)
            return {"results": results}
        except Exception as e:
            return {"error": str(e)}
