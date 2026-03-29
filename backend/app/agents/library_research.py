from app.agents.base_agent import BaseAgent
from typing import Dict, Any, List
import re
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import json
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger("campusos.library_research")

# Cache dir
CACHE_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "paper_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

LIBRARY_INFO = {
    "timings":     "Monday–Saturday: 8:00 AM – 10:00 PM. Sunday: 10:00 AM – 6:00 PM.",
    "ebooks":      "Access via student portal → Digital Resources. Databases: IEEE Xplore, Springer, ACM, Elsevier.",
    "journals":    "Subscribed: IEEE, Springer, ACM, Elsevier, Taylor & Francis.",
    "contact":     "library@srmist.edu.in | Extension: 1234",
    "renewal":     "Online renewal via library portal. Max 2 renewals per book.",
    "loan_period": "UG: 14 days (3 books max). PG/Research: 30 days (5 books max). Fine: ₹2/day.",
}

# SRM curriculum mapping — topics per department
SRM_CURRICULUM = {
    "machine learning":     "B.Tech CSE AI/ML — Semester 5-7. Covers supervised, unsupervised, reinforcement learning.",
    "deep learning":        "B.Tech CSE AI/ML — Semester 6. Neural networks, CNNs, RNNs, Transformers.",
    "computer vision":      "B.Tech CSE AI/ML — Semester 7. Image processing, object detection, segmentation.",
    "natural language processing": "B.Tech CSE — Elective. Text processing, transformers, LLMs.",
    "data structures":      "B.Tech CSE — Semester 3. Arrays, linked lists, trees, graphs, hashing.",
    "algorithms":           "B.Tech CSE — Semester 4. Sorting, searching, dynamic programming, graph algorithms.",
    "operating systems":    "B.Tech CSE — Semester 4. Process management, memory, file systems.",
    "database management":  "B.Tech CSE — Semester 4. SQL, normalization, transactions, indexing.",
    "computer networks":    "B.Tech NWC/CSE — Semester 5. TCP/IP, routing, protocols, security.",
    "cloud computing":      "B.Tech CSE — Semester 7. AWS/Azure, virtualization, microservices.",
    "iot":                  "B.Tech CSE/EE — Semester 6. Sensors, protocols, edge computing.",
    "cybersecurity":        "B.Tech CSE — Elective. Cryptography, network security, ethical hacking.",
    "fluid mechanics":      "B.Tech Mechanical — Semester 4. Fluid properties, Bernoulli, flow analysis.",
    "thermodynamics":       "B.Tech Mechanical — Semester 3. Laws of thermodynamics, cycles, heat transfer.",
    "signals systems":      "B.Tech ECE — Semester 3. Fourier, Laplace, Z-transforms, filters.",
    "vlsi":                 "B.Tech ECE — Semester 6. CMOS, logic design, fabrication.",
    "autonomous agents":    "B.Tech CSE AI/ML — Research elective. Multi-agent systems, planning, LLMs.",
    "reinforcement learning":"B.Tech AI/ML — Semester 7. MDP, Q-learning, policy gradients.",
    "federated learning":   "B.Tech AI/ML — Research. Distributed ML, privacy-preserving AI.",
    "transformer":          "B.Tech AI/ML — Semester 6. Attention mechanism, BERT, GPT architectures.",
    "blockchain":           "B.Tech CSE — Elective. Distributed ledger, smart contracts, consensus.",
    "augmented reality":    "B.Tech CSE — Elective. AR/VR technologies, Unity, spatial computing.",
}


class LibraryResearchAgent(BaseAgent):

    def __init__(self, llm_manager, db, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "LibraryResearchAgent"

    def can_handle(self, intent: str) -> bool:
        return intent in [
            "library_research", "search_papers", "library_info",
            "summarize_article", "generate_study_notes",
        ]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        intent  = request.get("intent", "library_research")
        query   = request.get("query", "")
        q_lower = query.lower()
        self.log_action("THINK", {"query": query, "intent": intent})

        try:
            if intent == "library_info":
                return self._get_library_info(query)
            elif intent == "summarize_article":
                return self._summarize_article(query, request)
            elif intent == "generate_study_notes":
                return self._generate_study_notes(query)
            else:
                url = self._extract_url(query)
                if url:
                    return self._summarize_article(query, request)

                # ✅ FIX: "find/search/papers on" → ALWAYS search, NEVER procedural
                IS_PAPER_SEARCH = any(phrase in q_lower for phrase in [
                    "find paper", "search paper", "get paper", "show paper",
                    "find research", "search research", "recent paper",
                    "papers on", "paper on", "research on", "arxiv",
                    "find articles", "fetch paper", "gimme paper", "give me paper",
                ])

                if not IS_PAPER_SEARCH:
                    IS_PROCEDURAL = any(phrase in q_lower for phrase in [
                        "how to write", "how do i write", "how to format",
                        "ieee format", "ieee template", "research paper format",
                        "how to find novelty", "what is novelty",
                        "how to publish", "how to submit paper",
                        "literature review how to", "steps to write",
                    ])
                    if IS_PROCEDURAL:
                        return self._procedural_knowledge(query, request)

                # Study notes check
                if any(w in q_lower for w in ["note", "notes", "study", "explain", "teach me", "i need notes"]):
                    return self._generate_study_notes(query)

                return self._search_research(query)
        except Exception as e:
            self.log_action("ERROR", {"error": str(e)})
            return {"success": False, "message": f"Library error: {str(e)}", "data": None}

    # ── Search Papers — Real arXiv + Semantic Scholar ──────────────

    def _search_research(self, query: str) -> Dict[str, Any]:
        self.log_action("PLAN", {"action": "search_papers", "query": query})

        # Clean query
        topic = re.sub(
            r'\b(find|show|get|search|give me|fetch|look up|papers on|research on|'
            r'articles on|recent|latest|research|paper|papers|article|articles|'
            r'about|on|for|me|some|few|top|best|new)\b',
            ' ', query, flags=re.I
        )
        topic = re.sub(r'\s+', ' ', topic).strip()
        if not topic or len(topic) < 3:
            topic = query.strip()

        # Try arXiv first (real API, no key needed)
        papers = self._fetch_arxiv(topic, max_results=10, year_from=2020)

        # Fallback to Semantic Scholar if arXiv gives < 3
        if len(papers) < 3:
            ss_papers = self._fetch_semantic_scholar(topic, max_results=10)
            # Merge, deduplicate by title
            existing_titles = {p["title"].lower() for p in papers}
            for p in ss_papers:
                if p["title"].lower() not in existing_titles:
                    papers.append(p)
                    existing_titles.add(p["title"].lower())

        # Filter to 2020+ only
        papers = [p for p in papers if not p.get("year") or p.get("year", 0) >= 2020]
        papers = papers[:10]

        # Curriculum context
        curriculum_note = self._get_curriculum_context(topic)

        # ✅ FIX: Strict prompt — cannot generate novelty guides or how-to content
        if papers:
            context = "\n".join([
                f"[{i+1}] {p['title']} ({p.get('year','N/A')}) by {p.get('authors','Unknown')[:60]}"
                for i, p in enumerate(papers[:6])
            ])
            prompt = f"""You are an academic librarian. A student searched for papers on "{topic}".

Papers found on arXiv:
{context}

Write exactly 2 sentences:
1. What research area these papers cover and the main approach explored.
2. Why this matters for engineering students at SRMIST.

STRICT RULE: Do NOT write how-to guides, novelty explanations, or research tips.
Just describe what research exists on this topic. Be factual and brief."""
        else:
            prompt = f"""Papers on "{topic}" not retrieved right now.
In 2 brief sentences, suggest the student search on: IEEE Xplore, Google Scholar, arXiv.
Give specific keywords they should use. Be concise."""

        self.log_action("EXECUTE", {"arxiv_results": len(papers), "calling_llm": True})

        summary = self.llm_manager.query(prompt=prompt, task_type="creative",
                                          temperature=0.4, max_tokens=300)

        self.log_action("REVIEW", {"result_valid": True, "papers_found": len(papers)})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Found {len(papers)} recent paper(s) on {topic}",
            "data": {
                "query":           topic,
                "summary":         summary,
                "papers":          papers,
                "year_filter":     "2020–2025",
                "curriculum_note": curriculum_note,
                "databases":       ["arXiv", "Semantic Scholar", "IEEE Xplore", "Google Scholar"],
                "note":            "Access full papers via library portal with your student ID.",
            },
        }

    # ── arXiv API ──────────────────────────────────────────────────

    def _fetch_arxiv(self, query: str, max_results: int = 10, year_from: int = 2020) -> List[Dict]:
        """Fetch recent papers from arXiv API."""
        try:
            # Strip filler words so arXiv gets clean signal
            STOP = {"find","search","papers","research","on","about","for","me",
                    "show","get","recent","latest","give","some","related","to","the","a","an",
                    "generate","topic","of","list","fetch","bring","pull","summarize",
                    "summarise","regarding","concerning","involving","around","from",
                    "paper","article","articles","study","studies","literature","journal",
                    "me","us","our","my","i","want","need","please","can","could","would",
                    "explore","look","find","discover"}
            topic_words = [w for w in query.lower().split() if w not in STOP and len(w) > 2]
            clean_topic = " ".join(topic_words) if topic_words else query

            cache_key = f"arxiv_v8_{clean_topic.lower().replace(' ', '_')[:40]}_{year_from}"
            cached    = self._load_cache(cache_key)
            if cached:
                return cached

            # arXiv search with CS category filter for CS topics
            cs_kw = {"agent","agents","learning","neural","deep","machine","nlp","llm",
                      "transformer","data","science","ai","ml","autonomous","robot","vision",
                      "language","model","network","retrieval","generation","classification",
                      "reinforcement","generative","attention","embedding","fine-tuning",
                      "architecture","diffusion","multimodal","reasoning","inference"}
            is_cs = bool(set(query.lower().split()) & cs_kw)
            if is_cs:
                # Use both ti: and abs: with category filter for CS topics
                # Encode multi-word topics with + separators for arXiv API
                enc = urllib.parse.quote(clean_topic.replace(" ", "+"))
                # Use abs: (abstract) — more results than ti: but more precise than all:
                search_query = (
                    f"(cat:cs.AI+OR+cat:cs.LG+OR+cat:cs.CL+OR+cat:cs.CV+OR+cat:cs.RO+OR+cat:cs.NE+OR+cat:cs.DC+OR+cat:cs.SE)"
                    f"+AND+abs:{enc}"
                )
            else:
                enc = urllib.parse.quote(clean_topic.replace(" ", "+"))
                search_query = f"abs:{enc}"
            url = (
                f"http://export.arxiv.org/api/query"
                f"?search_query={search_query}"
                f"&start=0&max_results={max_results}"
                f"&sortBy=submittedDate&sortOrder=descending"
            )

            req  = urllib.request.Request(url, headers={"User-Agent": "CampusOS/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                xml_text = resp.read().decode("utf-8")

            # ✅ FIX: Use both namespaced and non-namespaced parsing for robustness
            root = ET.fromstring(xml_text)
            ns   = {"atom": "http://www.w3.org/2005/Atom"}
            papers = []

            # Try namespaced first, fall back to iterating all tags
            entries = root.findall("atom:entry", ns)
            if not entries:
                entries = root.findall("{http://www.w3.org/2005/Atom}entry")

            for entry in entries:
                def _find(tag):
                    el = entry.find(f"atom:{tag}", ns)
                    if el is None:
                        el = entry.find(f"{{http://www.w3.org/2005/Atom}}{tag}")
                    return el

                def _findall(tag):
                    els = entry.findall(f"atom:{tag}", ns)
                    if not els:
                        els = entry.findall(f"{{http://www.w3.org/2005/Atom}}{tag}")
                    return els

                title     = _find("title")
                summary   = _find("summary")
                link_el   = _find("id")
                published = _find("published")
                authors   = _findall("author")

                year = None
                if published is not None and published.text:
                    try: year = int(published.text[:4])
                    except: pass

                if year and year < year_from:
                    continue

                author_parts = []
                for a in authors[:3]:
                    name_el = a.find("atom:name", ns) or a.find("{http://www.w3.org/2005/Atom}name")
                    if name_el is not None and name_el.text:
                        author_parts.append(name_el.text)
                author_names = ", ".join(author_parts)
                if len(authors) > 3:
                    author_names += " et al."

                # Clean title — strip whitespace and newlines
                raw_title    = (title.text or "").strip().replace("\n", " ").replace("  ", " ")
                title_text   = raw_title if raw_title else "Untitled Paper"
                summary_text = (summary.text or "").strip().replace("\n", " ") if summary else ""

                # Build link — arXiv <id> element has full URL like http://arxiv.org/abs/XXXX
                # Force https and ensure it's a valid URL
                raw_link = (link_el.text or "").strip() if link_el else ""
                if raw_link:
                    safe_link = raw_link.replace("http://", "https://")
                else:
                    # Fallback: also check <link> elements with href attribute
                    safe_link = ""
                    for lnk in entry.findall(f"atom:link", ns) + entry.findall(f"{{http://www.w3.org/2005/Atom}}link"):
                        href = lnk.get("href", "")
                        ltype = lnk.get("type", "")
                        rel   = lnk.get("rel", "")
                        if href and ("abs" in href or rel == "alternate"):
                            safe_link = href.replace("http://", "https://")
                            break

                papers.append({
                    "title":   title_text,
                    "authors": author_names or "Unknown Authors",
                    "year":    year,
                    "summary": summary_text[:200],
                    "link":    safe_link,
                    "source":  "arXiv",
                })

            # Post-fetch relevance filter — ensure papers are on-topic
            topic_kw = set(clean_topic.lower().split())
            def is_relevant(p):
                # Accept if any topic keyword appears in title or summary
                text = (p.get("title","") + " " + p.get("summary","")).lower()
                matches = sum(1 for kw in topic_kw if len(kw) > 2 and kw in text)
                return matches >= 1  # at least 1 topic word must appear

            relevant = [p for p in papers if is_relevant(p)]
            final_papers = relevant if len(relevant) >= 3 else papers  # fallback if too strict

            self._save_cache(cache_key, final_papers)
            logger.info(f"✅ arXiv: {len(papers)} fetched, {len(final_papers)} relevant for '{query}'")
            return final_papers

        except Exception as e:
            logger.warning(f"arXiv fetch failed for '{query}': {e}")
            return []

    # ── Semantic Scholar API ───────────────────────────────────────

    def _fetch_semantic_scholar(self, query: str, max_results: int = 10) -> List[Dict]:
        """Fetch from Semantic Scholar (free, no key)."""
        try:
            cache_key = f"ss_v2_{query.lower().replace(' ', '_')[:40]}"
            cached    = self._load_cache(cache_key)
            if cached:
                return cached

            url    = "https://api.semanticscholar.org/graph/v1/paper/search"
            params = urllib.parse.urlencode({
                "query":  query,
                "limit":  max_results,
                "fields": "title,authors,year,abstract,externalIds,openAccessPdf",
            })
            req  = urllib.request.Request(
                f"{url}?{params}",
                headers={"User-Agent": "CampusOS/1.0"}
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))

            papers = []
            for p in data.get("data", []):
                year = p.get("year")
                if year and year < 2020:
                    continue
                authors = ", ".join(a.get("name", "") for a in p.get("authors", [])[:3])
                if len(p.get("authors", [])) > 3:
                    authors += " et al."
                pdf = p.get("openAccessPdf", {})
                papers.append({
                    "title":   p.get("title", "Unknown"),
                    "authors": authors or "Unknown",
                    "year":    year,
                    "summary": (p.get("abstract") or "")[:200],
                    "link":    pdf.get("url") if pdf else f"https://www.semanticscholar.org/paper/{p.get('paperId','')}",
                    "source":  "Semantic Scholar",
                })

            self._save_cache(cache_key, papers)
            return papers

        except Exception as e:
            logger.warning(f"Semantic Scholar failed for '{query}': {e}")
            return []

    # ── Deep Study Notes ───────────────────────────────────────────

    def _generate_study_notes(self, query: str) -> Dict[str, Any]:
        # ✅ FIX: strip all common prefixes before extracting topic
        topic = re.sub(
            r'\b(generate|create|make|give|need|want|i need|i want)\b',
            '', query, flags=re.I
        )
        # Strip paper-search prefixes that bleed in from M5 pronoun resolution
        topic = re.sub(
            r'\b(find\s+(?:me\s+)?(?:research\s+)?papers?\s+(?:for|on|about)?|'
            r'search\s+(?:for\s+)?(?:research\s+)?papers?\s+(?:on|about)?|'
            r'get\s+(?:me\s+)?(?:research\s+)?papers?\s+(?:on|about)?)\b',
            '', topic, flags=re.I
        )
        # Strip study notes keywords
        topic = re.sub(
            r'\b(study\s+notes?\s+(?:on|for|about)?|notes?\s+(?:on|for|about)?|'
            r'notes?\s+for|about|regarding|on\b)\b',
            '', topic, flags=re.I
        )
        topic = re.sub(r'\s+', ' ', topic).strip()
        if not topic or len(topic) < 3:
            topic = query.strip()

        curriculum_context = self._get_curriculum_context(topic)

        self.log_action("PLAN", {"action": "study_notes", "topic": topic,
                                  "curriculum": bool(curriculum_context)})
        self.log_action("EXECUTE", {"calling_llm": True})

        prompt = f"""You are a senior professor at SRMIST generating comprehensive exam-ready study notes for a B.Tech/M.Tech student.

Topic: {topic}
SRM Curriculum Context: {curriculum_context}

Generate DEEPLY DETAILED, EXAM-FOCUSED study notes. This must be MUCH better than ChatGPT/Gemini — include real engineering depth.

Format exactly as follows:

# {topic.title()} — Complete Study Notes (SRMIST)

## 1. Introduction & Importance
[3-4 sentences: what is this, why it matters in engineering, real-world relevance]

## 2. Core Concepts & Theory
[For each major concept: clear definition, mathematical formulation if applicable, intuitive explanation]
- Cover at least 5-6 core concepts

## 3. Key Algorithms / Methods / Processes
[Step-by-step explanation of main algorithms or processes. Include pseudocode or equations where relevant]

## 4. Important Formulas & Equations
[All key formulas with variable definitions]

## 5. Worked Example
[One complete worked example showing how to apply the concepts]

## 6. Applications in Engineering
[5 real-world applications specific to this topic]

## 7. Common Mistakes & How to Avoid Them
[3-4 common exam/practical mistakes]

## 8. Previous Year Exam Questions (SRMIST Pattern)
[5 exam questions with brief answers — mix of 2-mark and 10-mark patterns]

## 9. Quick Revision Checklist
[10 bullet points — everything to check before exam]

## 10. Further Resources
[2-3 textbooks + 2 online resources recommended for SRMIST syllabus]

Be technically accurate, in-depth, and curriculum-aligned. Use proper terminology."""

        notes = self.llm_manager.query(prompt=prompt, task_type="creative",
                                        temperature=0.3, max_tokens=1200)

        self.log_action("REVIEW", {"result_valid": len(notes) > 200})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Study notes generated for: {topic}",
            "data": {
                "topic":            topic,
                "notes":            notes,
                "type":             "study_notes",
                "word_count":       len(notes.split()),
                "curriculum_note":  curriculum_context,
                "tip":              "These notes follow SRMIST exam patterns. Combine with your class materials!",
            },
        }

    # ── Summarize Article ──────────────────────────────────────────

    def _summarize_article(self, query: str, request: Dict[str, Any]) -> Dict[str, Any]:
        url = self._extract_url(query)
        self.log_action("PLAN", {"action": "summarize", "url": url or "topic"})

        if url:
            # Force https
            url = url.replace("http://", "https://")
            content = self._fetch_url_content(url)

            if content:
                prompt = f"""You are an expert academic research assistant helping an SRMIST B.Tech/M.Tech student
evaluate a research paper for their project.

Paper URL: {url}
Paper Content (excerpt):
{content[:3000]}

Give a DEEPLY DETAILED analysis that helps the student decide if this paper is useful for their project:

## 📄 Paper Overview
[Title, authors, year, publication venue if visible]

## 🎯 What This Paper Is About
[2-3 sentences — clear explanation in simple terms]

## 🔬 Key Contributions & Findings
[4-5 specific findings with technical details — not vague]

## ⚙️ Methodology & Approach
[How did they do the research? What datasets, models, experiments?]

## 📊 Results & Performance
[Specific numbers, accuracy, improvements over baselines if mentioned]

## ✅ Is This Useful For Your Project?
[Direct answer + why. What kind of project would benefit from this paper?]

## 🔗 Related Topics To Explore
[3 follow-up search terms to find similar papers]

## 📚 SRM Curriculum Relevance
[Which semester/course at SRMIST covers this topic?]

Be specific, technical, and honest. If the content is incomplete, say so clearly."""
            else:
                prompt = f"""You are an expert academic research assistant.
A student pasted this URL but the content couldn't be fetched: {url}

Based on the URL structure, provide:

## 📄 What This Paper Likely Covers
[Based on URL keywords — be honest this is a guess]

## 🔍 How To Access This Paper
1. Try Google Scholar: scholar.google.com
2. Search the DOI/title on Semantic Scholar
3. Access via SRMIST library portal → IEEE/Springer/ACM
4. Try unpaywall.org for free version

## 🔑 Suggested Search Keywords
[3-4 keywords to find this or similar papers]

Be helpful and honest that you couldn't fetch the full content."""
            self.log_action("EXECUTE", {"url_fetched": bool(content)})

        else:
            # Topic-based deep summary
            topic = re.sub(
                r'\b(summarize|summary of|summarise|explain|what is|tell me about)\b',
                '', query, flags=re.I
            ).strip()
            if not topic:
                topic = query.strip()

            prompt = f"""You are an expert academic librarian at SRMIST.
A student wants an in-depth summary of: "{topic}"

Provide a comprehensive analysis:

## 📖 What Is {topic.title()}?
[Clear definition + context — 2-3 sentences]

## 🏗️ Core Concepts
[5-6 key concepts with brief technical explanations]

## 🔬 Current Research Trends (2020-2025)
[What are researchers working on in this area right now?]

## ⚙️ Key Methods & Algorithms
[Main approaches/techniques used in this field]

## 🛠️ Practical Applications
[5 real-world applications — specifically relevant to engineering]

## ✅ Is This Worth Researching For Your Project?
[Honest assessment — what type of project would benefit?]

## 🔍 Best Search Terms For Papers
[5 specific search queries for IEEE Xplore / Google Scholar]

## 📚 SRM Curriculum Context
[Which SRMIST course covers this? Which semester?]

Be thorough, technical, and genuinely helpful."""
            self.log_action("EXECUTE", {"topic_summary": topic})

        summary = self.llm_manager.query(
            prompt=prompt,
            task_type="creative",
            temperature=0.3,
            max_tokens=900,
        )
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": "Article summarized",
            "data": {
                "summary":    summary,
                "source_url": url,
                "type":       "url_summary" if url else "topic_summary",
                "note":       "Access full papers at library.srmist.edu.in with your student ID.",
            },
        }

    # ── Library Info ───────────────────────────────────────────────

    def _get_library_info(self, query: str) -> Dict[str, Any]:
        self.log_action("PLAN",    {"action": "library_info"})
        q    = query.lower()
        info = {}
        if any(w in q for w in ["time", "hour", "open", "close", "timing"]):
            info["timings"] = LIBRARY_INFO["timings"]
        if any(w in q for w in ["ebook", "digital", "online", "journal", "ieee"]):
            info["ebooks"] = LIBRARY_INFO["ebooks"]
            info["journals"] = LIBRARY_INFO["journals"]
        if any(w in q for w in ["renew", "return", "fine", "borrow", "loan"]):
            info["loan_period"] = LIBRARY_INFO["loan_period"]
            info["renewal"]     = LIBRARY_INFO["renewal"]
        if any(w in q for w in ["contact", "email", "phone"]):
            info["contact"] = LIBRARY_INFO["contact"]
        if not info:
            info = LIBRARY_INFO
        self.log_action("EXECUTE", {"keys": list(info.keys())})
        self.log_action("REVIEW",  {"result_valid": True})
        self.log_action("UPDATE",  {"status": "completed"})
        return {
            "success": True,
            "message": "Library information retrieved",
            "data":    {"library_info": info, "portal": "https://library.srmist.edu.in"},
        }

    # ── Curriculum Context ─────────────────────────────────────────

    def _get_curriculum_context(self, topic: str) -> str:
        topic_lower = topic.lower()
        for key, context in SRM_CURRICULUM.items():
            if key in topic_lower or any(word in topic_lower for word in key.split()):
                return context
        return "General engineering curriculum — applicable across departments."

    # ── Helpers ────────────────────────────────────────────────────

    def _extract_url(self, text: str) -> str:
        m = re.search(r'https?://[^\s]+', text)
        return m.group(0) if m else None

    def _fetch_url_content(self, url: str) -> str:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "CampusOS/1.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            text = re.sub(r'<[^>]+>', ' ', html)
            text = re.sub(r'\s+', ' ', text).strip()
            return text[:3000]
        except Exception:
            return ""

    def _load_cache(self, key: str) -> List:
        path = CACHE_DIR / f"{key}.json"
        try:
            if path.exists():
                import time
                if time.time() - path.stat().st_mtime < 86400:  # 24h cache
                    return json.loads(path.read_text())
        except Exception:
            pass
        return []

    def _save_cache(self, key: str, data: list):
        try:
            (CACHE_DIR / f"{key}.json").write_text(json.dumps(data, ensure_ascii=False))
        except Exception:
            pass

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return result.get("success", False)