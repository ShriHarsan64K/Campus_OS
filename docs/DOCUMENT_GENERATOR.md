# Document Generator Agent — v4.1 Specification

**File:** `backend/app/agents/document_generator.py`
**Role:** Auto-generate formal documents from natural language, pre-filled with extracted data

---

## Overview

The DocumentGeneratorAgent generates 10 types of formal documents from a single natural language query. It auto-extracts dates, reasons, purposes, and destinations — no form filling required. Documents are saved as downloadable HTML files.

**New in v4.1:** Early return bug fixed (reason extraction now runs before date extraction), medical reason template detection expanded, bonafide purpose auto-extraction, lowercase reason in letter body, cover letter added to DOC signal.

---

## Handled Intents

| Intent | Description |
|--------|-------------|
| `generate_document` | Generate any of the 10 document types |
| `list_templates` | Show available document templates |

---

## 10 Document Templates

| Template ID | Document | Key Fields |
|-------------|---------|------------|
| `leave_letter` | Leave Application | dates, reason |
| `medical_leave` | Medical Leave Application | dates, medical_reason |
| `bonafide_certificate` | Bonafide Certificate | purpose |
| `noc_letter` | No Objection Certificate | event_name, event_date, organizer |
| `internship_request` | Internship Permission Letter | company_name, dates |
| `project_approval` | Project Approval Request | project_title, guide_name |
| `complaint_report` | Formal Complaint Report | category, description |
| `scholarship_request` | Scholarship Application | scholarship_name, cgpa, reason |
| `study_schedule` | Personalized Study Schedule | subjects, exam_date |
| `lab_permission` | Lab Access Permission Letter | lab_name, purpose, date |

---

## Template Detection (_detect_template)

```python
def _detect_template(self, text: str) -> str:
    t = text.lower()
    if any(w in t for w in ["noc", "no objection"]):           return "noc_letter"
    if any(w in t for w in ["study schedule", "exam schedule"]): return "study_schedule"
    if any(w in t for w in ["scholarship", "financial aid"]):   return "scholarship_request"
    if any(w in t for w in ["lab permission", "lab access"]):   return "lab_permission"
    # v4.1: expanded medical detection
    if any(w in t for w in [
        "medical leave", "sick leave", "medical reason",
        "medical purpose", "fever", "illness", "hospital", "doctor", "surgery"
    ]):                                                          return "medical_leave"
    if any(w in t for w in ["bonafide", "certificate"]):       return "bonafide_certificate"
    if any(w in t for w in ["internship", "intern"]):          return "internship_request"
    if any(w in t for w in ["project", "approval"]):           return "project_approval"
    if any(w in t for w in ["complaint", "report"]):           return "complaint_report"
    if any(w in t for w in ["leave", "absence", "absent"]):    return "leave_letter"
    return "leave_letter"
```

---

## Auto-Extraction (_extract_dates_from_query) — v4.1 Fix

**Critical fix:** Reason and purpose are extracted FIRST, before date patterns. Previously the function returned early after matching "for N days", skipping reason extraction entirely.

```python
def _extract_dates_from_query(self, query, doc_data):
    q = query.lower()

    # ── STEP 1: Extract reason/purpose FIRST ──────────────────
    reason_extracted = None
    for phrase in ["due to ", "because of "]:
        idx = q.find(phrase)
        if idx != -1:
            raw = q[idx + len(phrase):].split(".")[0].strip()
            raw = re.sub(r'\s+for\s+\d+\s+days?.*$', '', raw).strip()
            if raw and len(raw) > 3 and not raw[0].isdigit():
                reason_extracted = raw.lower()  # lowercase for natural letter flow
                break

    # Extract bonafide purpose: "for IIT Kanpur summer internship"
    purpose_match = re.search(
        r'\bfor\s+(?!(?:\d+\s+days?|leave|letter|certificate|bonafide|noc)\b)(.{3,60})$',
        q
    )
    if purpose_match:
        purpose_extracted = purpose_match.group(1).strip().title()

    # Apply extracted fields
    if reason_extracted:
        doc_data["reason"] = reason_extracted
        doc_data["medical_reason"] = reason_extracted
    if purpose_extracted and needs_fill("purpose"):
        doc_data["purpose"] = purpose_extracted

    # ── STEP 2: Extract dates ──────────────────────────────────
    # Pattern: "for N days"
    m = re.search(r"for\s+(\d+)\s+days?", q)
    if m and needs_fill("date_from"):
        n = int(m.group(1))
        doc_data["date_from"] = today.strftime("%d-%m-%Y")
        doc_data["date_to"]   = (today + timedelta(days=n-1)).strftime("%d-%m-%Y")

    # Pattern: "from <date> to <date>"
    # Pattern: "tomorrow", "next week"
    # Fallback: today → tomorrow

    return doc_data  # No more early returns
```

---

## DOC Signal in Master Agent (v4.1 Fix)

```python
# Now catches all bonafide/cover letter variants
DOC = has_re([
    r"(generate|create|make|write|draft).{0,25}(letter|certificate|noc|schedule)",
    r"(generate|create|make).{0,30}(bonafide|bona fide|noc)",
    r"(bonafide|bona fide).{0,30}(for|from|iit|nit|company|internship)",
    r"\bbonafide\b|\bbona fide\b",    # standalone = always document
]) or has([
    "bonafide", "bona fide", "cover letter", "resume letter",
    "noc letter", "leave letter", "experience letter",
    "generate certificate", "make certificate",
])
```

**Queries now correctly routed to DocumentGeneratorAgent:**
- `generate me bonafide for IIT Kanpur summer internship` ✅
- `generate bonafide` ✅
- `bonafide for placement` ✅
- `generate a resume cover letter` ✅
- `generate an NOC letter` ✅

---

## Example Extractions

| Query | Template | reason/purpose | dates |
|-------|----------|----------------|-------|
| "leave letter for 3 days due to medical reasons" | medical_leave | medical reasons | 27-03 → 29-03 |
| "leave for 2 days because of family function" | leave_letter | family function | 27-03 → 28-03 |
| "bonafide for IIT Kanpur summer internship" | bonafide_certificate | IIT Kanpur Summer Internship | — |
| "bonafide for bank loan" | bonafide_certificate | Bank Loan | — |
| "medical leave for 5 days due to fever" | medical_leave | fever | 27-03 → 31-03 |

---

## Document Output

Documents are saved as HTML files for print-ready display:
```
backend/data/generated/DOC-2026-XXXXXX.html
```

Download URL:
```
GET /api/documents/download/{document_id}
```

---

## Response Format

```json
{
  "success": true,
  "message": "Document generated! (ID: DOC-2026-629754)",
  "data": {
    "document_id": "DOC-2026-629754",
    "template": "medical_leave",
    "title": "Medical Leave Application",
    "content": "Date: 27 March 2026\n\nTo,\nThe Class Advisor...",
    "download_url": "/api/documents/download/DOC-2026-629754",
    "created_at": "2026-03-27 01:50",
    "note": "Click Download to get a print-ready version."
  }
}
```

---

## ChatPage Download (v4.1 Fix)

The download button now triggers on `document_id` alone (not `document_type`):
```tsx
{msg.data.document_id && (
  <a href={`${getApiBaseUrl()}/api/documents/download/${msg.data.document_id}`}>
    ⬇️ Download
  </a>
)}
```

Title fallback chain: `document_type || template || title || 'Document Generated'`
