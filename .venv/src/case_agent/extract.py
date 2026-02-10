from bs4 import BeautifulSoup

# Extract main text content from HTML, removing junk and keeping it concise.(reduced it to 6000 to boost LLM )
def extract_main_text(html: str, max_chars: int = 6000) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")

    # remove junk
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside"]):
        tag.decompose()

    # heuristic: prefer <article>, else body text
    article = soup.find("article")
    text = article.get_text("\n", strip=True) if article else soup.get_text("\n", strip=True)

    # clean overly short lines
    lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) >= 30]
    cleaned = "\n".join(lines)

    return cleaned[:max_chars]
