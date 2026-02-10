from langchain_community.tools import DuckDuckGoSearchResults

class WebSearcher:
    def __init__(self, num_results: int = 3):
        self.tool = DuckDuckGoSearchResults(num_results=num_results)

    def search(self, query: str):
        return self.tool.invoke(query)

    @property
    def tool_name(self) -> str:
        return "DuckDuckGoSearchResults"
