import time
import re
from langchain_ollama import OllamaLLM

from src.case_agent.queries import build_queries
from src.case_agent.search import WebSearcher
from src.case_agent.fetch_async import fetch_many_sync
from src.case_agent.extract import extract_main_text
from src.case_agent.analyze import CaseAnalyzer
from src.utils.cache import key_for, get_text, set_text
from src.utils.cache import get_text, set_text, key_for




URL_RE = re.compile(r"https?://[^\s\)\]\}\>\"']+")

def extract_urls_from_text(s: str) -> list[str]:
    if not s:
        return []
    return URL_RE.findall(s)



def pick_urls(all_results, max_sources: int) -> list[str]:
    urls: list[str] = []

    for item in all_results:
        # Case A: string output (DuckDuckGoSearchResults typical)
        if isinstance(item, str):
            for u in extract_urls_from_text(item):
                if u not in urls:
                    urls.append(u)
                if len(urls) >= max_sources:
                    return urls
            continue

        # Case B: dict output (some versions return list[dict])
        if isinstance(item, dict):
            u = item.get("link") or item.get("url") or item.get("href") or item.get("source")
            if not u:
                u = next(iter(extract_urls_from_text(" ".join(str(v) for v in item.values()))), None)
            if u and u not in urls:
                urls.append(u)
            if len(urls) >= max_sources:
                return urls
            continue

        # Case C: Document-like / other objects
        text = getattr(item, "page_content", None) or str(item)
        for u in extract_urls_from_text(text):
            if u not in urls:
                urls.append(u)
            if len(urls) >= max_sources:
                return urls

    return urls



def summarize_one(llm: OllamaLLM, url: str, text: str, max_chars: int = 3500) -> str:
    text = (text or "").strip()[:max_chars]
    if not text:
        return ""

    prompt = (
        "Summarize for OSINT case analysis.\n"
        f"URL: {url}\n\n"
        "Rules:\n"
        "- 3–5 sentences max.\n"
        "- Capture concrete claims, dates/time references, entities, and tactics.\n"
        "- Do not invent details.\n\n"
        f"ARTICLE:\n{text}\n"
    )
    return (llm.invoke(prompt) or "").strip()



def run_case_research(
    case_input: str,
    model: str = "phi3",
    num_results: int = 5,
    max_sources: int = 6,
    concurrency: int = 8,
    timeout_s: int = 20,
):
    t0 = time.perf_counter()

    searcher = WebSearcher(num_results=num_results)
    analyzer = CaseAnalyzer(model=model)

    # 1) Search
    queries = build_queries(case_input)
    all_results = []

    for q in queries:
        res = searcher.search(q)
        all_results.append(res)

        # ✅ CRITICAL FIX: prevent extend() on a string (which extends chars)
        # if isinstance(res, str):
        #     all_results.append(res)
        # elif isinstance(res, (list, tuple)):
        #     all_results.extend(res)
        # else:
        #     all_results.append(str(res))

    t1 = time.perf_counter()
    print(f"Search: {t1 - t0:.1f}s")

    

    # 2) Pick URLs
    urls = pick_urls(all_results, max_sources=max_sources)
    t2 = time.perf_counter()
    print(f"URL select: {t2 - t1:.1f}s  (kept {len(urls)} urls)")

    # 3) Fetch (async)
    results = fetch_many_sync(urls, concurrency=concurrency, timeout_s=timeout_s)
    t3 = time.perf_counter()
    ok = sum(1 for r in results if r.status == 200 and r.text)
    print(f"Fetch: {t3 - t2:.1f}s  (ok {ok}/{len(urls)})")

    # 4) Extract main text
    good_urls: list[str] = []
    texts: list[str] = []
    for r in results:
        if r.status == 200 and r.text and len(r.text) > 800:
            u = r.url
            k = key_for(u)

            cached_txt = get_text("extracted", k)
            if cached_txt is not None:
                txt = cached_txt
            else:
                try:
                    txt = extract_main_text(r.text)
                except Exception:
                    txt = ""
            set_text("extracted", k, txt)

            if txt.strip():
                good_urls.append(u)
                texts.append(txt)

    t4 = time.perf_counter()
    print(f"Extract: {t4 - t3:.1f}s  (usable {len(good_urls)})")

    if not good_urls:
        good_urls = urls
        texts = [""] * len(urls)

    # 5) Summarize-first
    sum_llm = OllamaLLM(model="phi3", temperature=0.0)

    summaries: list[str] = []
    for u, t in zip(good_urls, texts):
        k = key_for("summary|" + u)
        cached = get_text("summaries", k)

    if cached is not None:
        s = cached
    else:
        s = summarize_one(sum_llm, u, t)
        set_text("summaries", k, s)

    if s.strip():
        summaries.append(f"URL: {u}\nSUMMARY:\n{s}\n")

    t5 = time.perf_counter()
    print(f"Summarize: {t5 - t4:.1f}s  (summaries {len(summaries)}/{len(good_urls)})")

    # 6) Analyze summaries
    texts_for_analyzer = summaries if summaries else texts
    report = analyzer.analyze(case_input=case_input, urls=good_urls, texts=texts_for_analyzer)

    t6 = time.perf_counter()
    print(f"Analyze (LLM): {t6 - t5:.1f}s")
    print(f"TOTAL: {t6 - t0:.1f}s")

    return report
