"""
Research Paper Scraper for CampusOS Library Research Agent.
Phase 1: Mock/cached data
Phase 2: Real API calls to Semantic Scholar, arXiv, CrossRef
"""
import requests
import json
import time
from pathlib import Path
from typing import List, Dict


class ResearchScraper:
    """
    Fetches research papers from academic APIs.
    Falls back to cached data if APIs are unavailable.
    """

    CACHE_DIR = Path("data/scraped/research")
    HEADERS   = {"User-Agent": "CampusOS-Research-Bot/1.0 (StudAI Foundry 2026)"}

    def __init__(self):
        self.CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # ── Public API ─────────────────────────────────────────────────

    def search_papers(self, query: str, limit: int = 5) -> List[Dict]:
        """
        Search for research papers.
        Tries Semantic Scholar API first, falls back to arXiv, then cache.
        """
        cache_key = query.lower().replace(" ", "_")[:40]
        cached = self._load_cache(cache_key)
        if cached:
            return cached[:limit]

        # Try Semantic Scholar (free, no key needed)
        papers = self._search_semantic_scholar(query, limit)
        if papers:
            self._save_cache(cache_key, papers)
            return papers

        # Try arXiv
        papers = self._search_arxiv(query, limit)
        if papers:
            self._save_cache(cache_key, papers)
            return papers

        return self._get_mock_papers(query)[:limit]

    # ── Semantic Scholar ───────────────────────────────────────────

    def _search_semantic_scholar(self, query: str, limit: int) -> List[Dict]:
        """Search Semantic Scholar (free API, no key required)."""
        try:
            url    = "https://api.semanticscholar.org/graph/v1/paper/search"
            params = {
                "query":  query,
                "limit":  limit,
                "fields": "title,authors,year,abstract,externalIds,openAccessPdf",
            }
            resp = requests.get(url, params=params, headers=self.HEADERS, timeout=8)
            if resp.status_code != 200:
                return []

            data   = resp.json()
            papers = []
            for p in data.get("data", []):
                authors = ", ".join(a.get("name", "") for a in p.get("authors", [])[:3])
                pdf_url = p.get("openAccessPdf", {})
                papers.append({
                    "title":   p.get("title", "Unknown"),
                    "authors": authors or "Unknown Authors",
                    "year":    p.get("year"),
                    "summary": (p.get("abstract") or "")[:200],
                    "link":    pdf_url.get("url") if pdf_url else
                               f"https://www.semanticscholar.org/paper/{p.get('paperId','')}",
                    "source":  "Semantic Scholar",
                })
            return papers

        except Exception:
            return []

    # ── arXiv ──────────────────────────────────────────────────────

    def _search_arxiv(self, query: str, limit: int) -> List[Dict]:
        """Search arXiv API (free, no key required)."""
        try:
            import xml.etree.ElementTree as ET
            url    = "http://export.arxiv.org/api/query"
            params = {
                "search_query": f"all:{query}",
                "start":        0,
                "max_results":  limit,
                "sortBy":       "relevance",
            }
            resp = requests.get(url, params=params, headers=self.HEADERS, timeout=8)
            if resp.status_code != 200:
                return []

            root = ET.fromstring(resp.text)
            ns   = {"atom": "http://www.w3.org/2005/Atom"}
            papers = []

            for entry in root.findall("atom:entry", ns):
                title   = entry.find("atom:title",   ns)
                summary = entry.find("atom:summary", ns)
                link    = entry.find("atom:id",      ns)
                authors = entry.findall("atom:author", ns)
                year_raw = entry.find("atom:published", ns)
                year = year_raw.text[:4] if year_raw is not None else None

                papers.append({
                    "title":   title.text.strip()   if title   else "Unknown",
                    "authors": ", ".join(a.find("atom:name", ns).text
                                        for a in authors[:3]
                                        if a.find("atom:name", ns) is not None),
                    "year":    int(year) if year else None,
                    "summary": (summary.text.strip() if summary else "")[:200],
                    "link":    link.text.strip() if link else "",
                    "source":  "arXiv",
                })
            return papers

        except Exception:
            return []

    # ── Fallback mock data ─────────────────────────────────────────

    def _get_mock_papers(self, query: str) -> List[Dict]:
        """Return a helpful response when APIs are unavailable."""
        return [
            {
                "title":   f"Search results for '{query}' — Use online databases",
                "authors": "Multiple Authors",
                "year":    2024,
                "summary": "Use IEEE Xplore, Google Scholar, or ACM Digital Library to find papers on this topic.",
                "link":    f"https://scholar.google.com/scholar?q={query.replace(' ', '+')}",
                "source":  "Recommendation",
            }
        ]

    # ── Cache ──────────────────────────────────────────────────────

    def _load_cache(self, key: str) -> List[Dict]:
        path = self.CACHE_DIR / f"{key}.json"
        if path.exists() and (time.time() - path.stat().st_mtime) < 86400:  # 24h
            try:
                return json.loads(path.read_text())
            except Exception:
                pass
        return []

    def _save_cache(self, key: str, data: List[Dict]):
        path = self.CACHE_DIR / f"{key}.json"
        try:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        except Exception:
            pass


# Singleton
scraper = ResearchScraper()


if __name__ == "__main__":
    print("Testing Research Scraper...")
    results = scraper.search_papers("autonomous agents language models", limit=3)
    for r in results:
        print(f"\n📄 {r['title']} ({r['year']})")
        print(f"   Authors: {r['authors']}")
        print(f"   Summary: {r['summary'][:100]}...")
        print(f"   Link: {r['link']}")
