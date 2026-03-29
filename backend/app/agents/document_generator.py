from app.agents.base_agent import BaseAgent
from app.core.pdf_generator import generate_pdf, save_document
from typing import Dict, Any
import secrets
from datetime import datetime
from pathlib import Path


TEMPLATES = {
    "leave_letter": {
        "title":       "Leave Application Letter",
        "fields":      ["student_name", "register_number", "date_from", "date_to", "reason"],
        "description": "Formal leave application to HOD / class advisor",
    },
    "project_approval": {
        "title":       "Project Approval Request",
        "fields":      ["student_name", "register_number", "project_title", "guide_name", "project_description"],
        "description": "Request for academic project approval",
    },
    "internship_request": {
        "title":       "Internship Permission Letter",
        "fields":      ["student_name", "register_number", "company_name", "internship_from", "internship_to"],
        "description": "Letter requesting permission to attend internship",
    },
    "bonafide_certificate": {
        "title":       "Bonafide Certificate Request",
        "fields":      ["student_name", "register_number", "purpose"],
        "description": "Request for bonafide certificate from the institution",
    },
    "complaint_report": {
        "title":       "Formal Complaint Report",
        "fields":      ["student_name", "register_number", "complaint_category", "description", "date_of_incident"],
        "description": "Formal written complaint to administration",
    },
    "noc_letter": {
        "title":       "No Objection Certificate (NOC)",
        "fields":      ["student_name", "register_number", "event_name", "event_date", "organizer"],
        "description": "NOC for attending external events, competitions, or hackathons",
    },
    "scholarship_request": {
        "title":       "Scholarship Application Letter",
        "fields":      ["student_name", "register_number", "scholarship_name", "cgpa", "reason"],
        "description": "Application letter for merit or need-based scholarship",
    },
    "study_schedule": {
        "title":       "Personalized Study Schedule",
        "fields":      ["student_name", "register_number", "subjects", "exam_date"],
        "description": "AI-generated study schedule for upcoming exams",
    },
    "lab_permission": {
        "title":       "Lab Access Permission Letter",
        "fields":      ["student_name", "register_number", "lab_name", "purpose", "date"],
        "description": "Request for extended lab access for project work",
    },
    "medical_leave": {
        "title":       "Medical Leave Application",
        "fields":      ["student_name", "register_number", "date_from", "date_to", "medical_reason"],
        "description": "Medical leave application with doctor certificate attachment",
    },
}


def _render(template_name: str, data: Dict) -> str:
    name    = data.get("student_name", "Student Name")
    reg     = data.get("register_number", "RAXXXXXXXX")
    today   = datetime.now().strftime("%d %B %Y")

    if template_name == "leave_letter":
        date_from = data.get("date_from", "DD-MM-YYYY")
        date_to   = data.get("date_to",   "DD-MM-YYYY")
        reason    = data.get("reason",    "personal reasons")
        return f"""Date: {today}

To,
The Head of Department,
Department of Computing Technologies,
SRM Institute of Science and Technology,
Kattankulathur - 603 203.

Subject: Leave Application from {date_from} to {date_to}

Respected Sir/Madam,

I, {name} (Register Number: {reg}), a student of your department, humbly request
you to grant me leave from {date_from} to {date_to} due to {reason}.

I assure you that I will complete any missed coursework upon my return and will
not let this absence affect my academic performance.

Kindly consider my application and grant the leave.

Thanking you,

Yours sincerely,
{name}
Register No: {reg}
"""

    elif template_name == "project_approval":
        title = data.get("project_title",       "Project Title")
        guide = data.get("guide_name",          "Faculty Name")
        desc  = data.get("project_description", "Project description.")
        return f"""Date: {today}

To,
The Head of Department,
Department of Computing Technologies,
SRM Institute of Science and Technology.

Subject: Request for Approval of Project — "{title}"

Respected Sir/Madam,

I, {name} (Register Number: {reg}), hereby request your approval for the following project:

Project Title : {title}
Project Guide : {guide}
Description   : {desc}

I assure completion within the stipulated time frame while adhering to all academic guidelines.

Yours sincerely,
{name}
Register No: {reg}
"""

    elif template_name == "internship_request":
        company    = data.get("company_name",    "Company Name")
        date_from  = data.get("internship_from", "DD-MM-YYYY")
        date_to    = data.get("internship_to",   "DD-MM-YYYY")
        return f"""Date: {today}

To,
The Head of Department,
Department of Computing Technologies,
SRM Institute of Science and Technology.

Subject: Permission for Internship at {company}

Respected Sir/Madam,

I, {name} (Register Number: {reg}), have been offered an internship at {company}
from {date_from} to {date_to}.

I request your kind permission to attend this internship, which will provide
valuable industry exposure and enhance my practical skills.

Yours sincerely,
{name}
Register No: {reg}
"""

    elif template_name == "bonafide_certificate":
        purpose = data.get("purpose", "passport/visa/bank application")
        return f"""Date: {today}

To Whom It May Concern,

This is to certify that {name} (Register Number: {reg}) is a bonafide student
of SRM Institute of Science and Technology, Kattankulathur.

This certificate is issued for the purpose of {purpose}.

Issued on: {today}

[Requires official stamp and signature to be valid]
"""

    elif template_name == "complaint_report":
        category    = data.get("complaint_category",  "General")
        description = data.get("description",         "Description of the issue.")
        incident_dt = data.get("date_of_incident",    today)
        return f"""Date: {today}

To,
The Dean of Student Affairs,
SRM Institute of Science and Technology,
Kattankulathur - 603 203.

Subject: Formal Complaint — {category}

Respected Sir/Madam,

I, {name} (Register Number: {reg}), hereby formally submit this complaint
regarding the following issue:

Category          : {category}
Date of Incident  : {incident_dt}
Description       :
{description}

I request your immediate attention and appropriate action to resolve this matter.

I am willing to provide any additional information required.

Yours sincerely,
{name}
Register No: {reg}
Date: {today}
"""

    elif template_name == "noc_letter":
        event_name = data.get("event_name", "External Event/Competition")
        event_date = data.get("event_date", "DD-MM-YYYY")
        organizer  = data.get("organizer",  "Organizing Institution")
        return f"""Date: {today}

To,
The Head of Department,
Department of Computing Technologies,
SRM Institute of Science and Technology,
Kattankulathur - 603 203.

Subject: Request for No Objection Certificate (NOC) — {event_name}

Respected Sir/Madam,

I, {name} (Register Number: {reg}), a student of your esteemed department,
would like to attend the following event:

Event Name    : {event_name}
Event Date    : {event_date}
Organizer     : {organizer}

I humbly request you to kindly issue a No Objection Certificate (NOC) for
the same. I assure you that my academics will not be affected and I will
submit any required documentation upon return.

Thanking you,

Yours sincerely,
{name}
Register No: {reg}
"""

    elif template_name == "scholarship_request":
        scholarship = data.get("scholarship_name", "Merit Scholarship")
        cgpa        = data.get("cgpa", "N/A")
        reason      = data.get("reason", "financial need and academic excellence")
        return f"""Date: {today}

To,
The Scholarship Committee,
SRM Institute of Science and Technology,
Kattankulathur - 603 203.

Subject: Application for {scholarship}

Respected Sir/Madam,

I, {name} (Register Number: {reg}), am writing to apply for the {scholarship}
offered by SRMIST.

Academic Details:
  Current CGPA    : {cgpa}
  Register Number : {reg}

I am applying for this scholarship due to {reason}. I am committed to
maintaining academic excellence and contributing positively to the
institution.

I have attached all required documents along with this application.
Kindly consider my application favorably.

Yours sincerely,
{name}
Register No: {reg}
Date: {today}
"""

    elif template_name == "study_schedule":
        subjects   = data.get("subjects",  "all enrolled subjects")
        exam_date  = data.get("exam_date", "upcoming end semester exams")
        dept       = data.get("department", "Computing Technologies")
        return f"""PERSONALIZED STUDY SCHEDULE
Generated by CampusOS AI | {today}
Student: {name} | {reg} | {dept}
Target: {exam_date}

═══════════════════════════════════════════════
SUBJECTS: {subjects}
═══════════════════════════════════════════════

WEEK 1 — Foundation & Revision
  Day 1-2 : Unit 1 & 2 of each subject (2 hrs/subject)
  Day 3-4 : Previous year question papers (2016-2023)
  Day 5   : Formula sheets + important theorems
  Day 6   : Mock test on Units 1-2
  Day 7   : Rest + light revision

WEEK 2 — Deep Dive
  Day 1-2 : Units 3-4 of each subject
  Day 3-4 : Practical/lab record completion
  Day 5   : Group study / peer teaching
  Day 6   : Mock test on Units 3-5
  Day 7   : Rest + concept maps

WEEK 3 — Exam Preparation
  Day 1-2 : Full syllabus revision
  Day 3   : Focus on high-weightage topics
  Day 4   : Past 5 years model papers
  Day 5   : Final revision + formula sheet
  Day 6   : Light revision only
  Day 7   : Exam day — review key points

DAILY ROUTINE:
  6:00 AM  - Wake up + morning routine
  7:00 AM  - Subject study (2 hours)
  9:00 AM  - Classes
  5:00 PM  - Lab / practical work
  7:00 PM  - Evening study (2 hours)
  9:00 PM  - Revision + Q&A practice
  10:30 PM - Sleep (8 hours mandatory)

TIPS FROM CAMPUSOS AI:
  ✓ Attend all internal assessments — 40% of total marks
  ✓ Minimum 75% attendance required to write exams
  ✓ Attempt all questions — no negative marking
  ✓ Write neat, structured answers for theory subjects

Generated by CampusOS Autonomous AI System
"""

    elif template_name == "lab_permission":
        lab_name = data.get("lab_name", "Research Lab")
        purpose  = data.get("purpose",  "project work")
        date     = data.get("date",     today)
        return f"""Date: {today}

To,
The Lab In-charge,
{lab_name},
SRM Institute of Science and Technology.

Subject: Request for Extended Lab Access

Respected Sir/Madam,

I, {name} (Register Number: {reg}), am currently working on a project that
requires extended access to {lab_name}.

Purpose       : {purpose}
Required Date : {date}
Duration      : 2-3 hours beyond regular hours

I assure you that I will follow all lab safety protocols and will be
responsible for any equipment used during this period.

Kindly grant permission for the same.

Yours sincerely,
{name}
Register No: {reg}
"""

    elif template_name == "medical_leave":
        date_from = data.get("date_from",      "DD-MM-YYYY")
        date_to   = data.get("date_to",        "DD-MM-YYYY")
        reason    = data.get("medical_reason", "medical reasons (doctor's certificate attached)")
        return f"""Date: {today}

To,
The Class Advisor / Head of Department,
Department of Computing Technologies,
SRM Institute of Science and Technology,
Kattankulathur - 603 203.

Subject: Application for Medical Leave — {date_from} to {date_to}

Respected Sir/Madam,

I, {name} (Register Number: {reg}), am unable to attend college from
{date_from} to {date_to} due to {reason}.

I have attached the medical certificate from the treating doctor.
I request you to kindly consider my medical leave application and
mark my attendance accordingly.

I assure you that I will complete all missed coursework and
assignments at the earliest.

Yours sincerely,
{name}
Register No: {reg}
[Medical Certificate Attached]
"""

    return f"Template '{template_name}' not found."


class DocumentGeneratorAgent(BaseAgent):
    """
    Autonomous Document Generator.
    Generates formal documents and saves them as downloadable files.
    """

    GENERATED_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "generated"

    def __init__(self, llm_manager, db, vector_store=None):
        super().__init__(llm_manager, db, vector_store)
        self.agent_name = "DocumentGeneratorAgent"
        self.GENERATED_DIR.mkdir(parents=True, exist_ok=True)

    def can_handle(self, intent: str) -> bool:
        return intent in ["generate_document", "list_templates"]

    def execute(self, request: Dict[str, Any]) -> Dict[str, Any]:
        self.reset_log()
        intent = request.get("intent", "")
        query  = request.get("query", "")
        self.log_action("THINK", {"query": query, "intent": intent})

        try:
            if intent == "list_templates":
                return self._list_templates()
            else:
                return self._generate(request)
        except Exception as e:
            self.log_action("ERROR", {"error": str(e)})
            return {"success": False, "message": f"Document generation failed: {str(e)}", "data": None}

    def _generate(self, request: Dict[str, Any]) -> Dict[str, Any]:
        query         = request.get("query", "")
        template_name = request.get("template") or self._detect_template(query)
        doc_data      = dict(request.get("data", {}) or {})

        # Pull top-level fields into doc_data
        for field in ["student_name", "register_number"]:
            if field not in doc_data:
                doc_data[field] = request.get(field) or request.get("user_id", "Student")

        # ── Auto-fill dates from query (Fix Q8) ────────────────────
        doc_data = self._extract_dates_from_query(query, doc_data)

        self.log_action("PLAN", {"action": "generate", "template": template_name})

        if template_name not in TEMPLATES:
            return {
                "success": False,
                "message": f"Template '{template_name}' not found. Available: {', '.join(TEMPLATES.keys())}",
                "data":    {"available_templates": list(TEMPLATES.keys())},
            }

        content     = _render(template_name, doc_data)
        document_id = f"DOC-{datetime.now().year}-{secrets.token_hex(3).upper()}"
        title       = TEMPLATES[template_name]["title"]

        self.log_action("EXECUTE", {"document_id": document_id, "template": template_name})

        # ── Save as downloadable HTML (print-ready PDF) ────────────
        file_path = save_document(content, title, document_id, str(self.GENERATED_DIR))
        download_url = f"/api/documents/download/{document_id}"

        self.log_action("REVIEW", {"result_valid": True, "file_saved": bool(file_path)})
        self.log_action("UPDATE", {"status": "completed"})

        return {
            "success": True,
            "message": f"Document generated! (ID: {document_id})",
            "data": {
                "document_id":   document_id,
                "template":      template_name,
                "title":         title,
                "content":       content,
                "download_url":  download_url,
                "created_at":    datetime.now().strftime("%Y-%m-%d %H:%M"),
                "note":          "Click 'Download' to get a print-ready PDF version.",
            },
        }

    def _extract_dates_from_query(self, query: str, doc_data: dict) -> dict:
        """
        Auto-fill ALL fields from natural language query.
        Extracts: dates, reason, purpose, company, event name.
        FIXED: no early return — reason/purpose extraction always runs.
        """
        import re
        from datetime import date, timedelta

        today = date.today()

        def needs_fill(key):
            val = doc_data.get(key, "")
            return not val or val in ("DD-MM-YYYY", "", "personal reasons",
                                      "passport/visa/bank application")

        q = query.lower()

        # ── Extract reason/purpose FIRST (before date extraction) ──────
        # "due to X", "because of X", "for X purpose", "for X internship"
        reason_extracted = None
        for phrase in ["due to ", "because of "]:
            idx = q.find(phrase)
            if idx != -1:
                raw = q[idx + len(phrase):].split(".")[0].strip()
                # Strip trailing date-like suffixes e.g. "medical reasons for 3 days"
                raw = re.sub(r'\s+for\s+\d+\s+days?.*$', '', raw).strip()
                raw = re.sub(r'\s+from\s+\d.*$', '', raw).strip()
                if raw and len(raw) > 3 and not raw[0].isdigit():
                    # ✅ FIX: keep lowercase — "due to medical reasons" not "due to Medical reasons"
                    reason_extracted = raw.lower()
                    break

        # For bonafide/purpose: extract the purpose from query
        purpose_extracted = None
        # "for iit kanpur summer internship" / "for bank loan" / "for visa"
        purpose_match = re.search(
            r'\bfor\s+(?!(?:\d+\s+days?|leave|letter|certificate|bonafide|noc)\b)(.{3,60})$',
            q
        )
        if purpose_match:
            raw_purpose = purpose_match.group(1).strip()
            raw_purpose = re.sub(r'\s+due\s+to.*$', '', raw_purpose).strip()
            if raw_purpose and len(raw_purpose) > 3:
                purpose_extracted = raw_purpose.title()

        # ── Apply reason/purpose ────────────────────────────────────────
        if reason_extracted and needs_fill("reason"):
            doc_data["reason"] = reason_extracted
        if reason_extracted and needs_fill("medical_reason"):
            doc_data["medical_reason"] = reason_extracted
        if purpose_extracted and needs_fill("purpose"):
            doc_data["purpose"] = purpose_extracted

        # Also extract company/internship destination
        company_match = re.search(r'(?:at|with|in)\s+([A-Z][A-Za-z\s&.]+?)(?:\s+from|\s+for|\s+internship|$)', query)
        if company_match and needs_fill("company_name"):
            doc_data["company_name"] = company_match.group(1).strip()
        # From query like "bonafide for IIT Kanpur summer internship"
        if purpose_extracted and needs_fill("company_name") and "internship" in q:
            doc_data["company_name"] = purpose_extracted

        # ── Pattern 1: "for N days" ─────────────────────────────────────
        m = re.search(r"for\s+(\d+)\s+days?", q)
        if m and needs_fill("date_from"):
            num_days  = int(m.group(1))
            date_from = today
            date_to   = today + timedelta(days=num_days - 1)
            doc_data["date_from"] = date_from.strftime("%d-%m-%Y")
            doc_data["date_to"]   = date_to.strftime("%d-%m-%Y")
            doc_data.setdefault("internship_from", date_from.strftime("%d-%m-%Y"))
            doc_data.setdefault("internship_to",   date_to.strftime("%d-%m-%Y"))

        # ── Pattern 2: "from <date> to <date>" ─────────────────────────
        m = re.search(
            r"from\s+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\w+ \d{1,2})\s+to\s+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\w+ \d{1,2})",
            q
        )
        if m and needs_fill("date_from"):
            try:
                from dateutil import parser as dparser
                d1 = dparser.parse(m.group(1), default=today)
                d2 = dparser.parse(m.group(2), default=today)
                doc_data["date_from"] = d1.strftime("%d-%m-%Y")
                doc_data["date_to"]   = d2.strftime("%d-%m-%Y")
                doc_data.setdefault("internship_from", d1.strftime("%d-%m-%Y"))
                doc_data.setdefault("internship_to",   d2.strftime("%d-%m-%Y"))
            except Exception:
                pass

        # ── Pattern 3: "tomorrow", "next week" ─────────────────────────
        if needs_fill("date_from"):
            if "tomorrow" in q:
                d = today + timedelta(days=1)
                doc_data["date_from"] = d.strftime("%d-%m-%Y")
                doc_data["date_to"]   = d.strftime("%d-%m-%Y")
            elif "next week" in q:
                d = today + timedelta(days=7)
                doc_data["date_from"] = d.strftime("%d-%m-%Y")
                doc_data["date_to"]   = (d + timedelta(days=4)).strftime("%d-%m-%Y")
            else:
                # Fallback
                doc_data["date_from"] = today.strftime("%d-%m-%Y")
                doc_data["date_to"]   = (today + timedelta(days=1)).strftime("%d-%m-%Y")

        return doc_data

    def _detect_template(self, text: str) -> str:
        t = text.lower()
        # Most specific first
        if any(w in t for w in ["noc", "no objection", "no-objection"]):
            return "noc_letter"
        if any(w in t for w in ["study schedule", "study plan", "exam schedule",
                                  "study timetable", "revision schedule"]):
            return "study_schedule"
        if any(w in t for w in ["scholarship", "financial aid", "merit award"]):
            return "scholarship_request"
        if any(w in t for w in ["lab permission", "lab access", "lab letter"]):
            return "lab_permission"
        # ✅ FIX: medical reasons / medical purpose → medical_leave template
        if any(w in t for w in ["medical leave", "sick leave", "health leave",
                                  "medical reason", "medical purpose", "fever",
                                  "illness", "hospital", "doctor", "surgery"]):
            return "medical_leave"
        if any(w in t for w in ["bonafide", "certificate", "bona fide"]):
            return "bonafide_certificate"
        if any(w in t for w in ["internship", "intern"]):
            return "internship_request"
        if any(w in t for w in ["project", "approval"]):
            return "project_approval"
        if any(w in t for w in ["complaint", "report"]):
            return "complaint_report"
        if any(w in t for w in ["leave", "absence", "absent"]):
            return "leave_letter"
        return "leave_letter"

    def _list_templates(self) -> Dict[str, Any]:
        self.log_action("PLAN", {"action": "list_templates"})
        self.log_action("EXECUTE", {"count": len(TEMPLATES)})
        self.log_action("REVIEW", {"result_valid": True})
        self.log_action("UPDATE", {"status": "completed"})
        return {
            "success": True,
            "message": f"Found {len(TEMPLATES)} document templates",
            "data": {
                "templates": [
                    {
                        "template_id":     k,
                        "title":           v["title"],
                        "description":     v["description"],
                        "required_fields": v["fields"],
                    }
                    for k, v in TEMPLATES.items()
                ]
            },
        }

    def validate_result(self, result: Dict[str, Any]) -> bool:
        return result.get("success", False)
