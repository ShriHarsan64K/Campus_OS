from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pathlib import Path

router = APIRouter()

GENERATED_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "generated"


@router.post("/documents/generate")
def generate_document(body: dict, request: Request):
    master = request.app.state.master_agent
    result = master.execute({
        "query":        body.get("template", "leave_letter"),
        "user_id":      body.get("user_id", "demo_user"),
        "student_name": body.get("student_name", "Student"),
        "template":     body.get("template"),
        "data":         body.get("data", {}),
    })
    return result


@router.get("/documents/templates")
def list_templates(request: Request):
    master = request.app.state.master_agent
    return master.execute({"query": "list templates", "user_id": "system"})


@router.get("/documents/download/{document_id}")
def download_document(document_id: str):
    """
    Download a generated document as a print-ready HTML page.
    Browser can File → Print → Save as PDF from this page.
    """
    # Search for the file
    html_path = GENERATED_DIR / f"{document_id}.html"

    if not html_path.exists():
        # Search recursively in case directory structure differs
        matches = list(GENERATED_DIR.rglob(f"{document_id}.html"))
        if not matches:
            raise HTTPException(status_code=404, detail=f"Document {document_id} not found.")
        html_path = matches[0]

    return FileResponse(
        path=html_path,
        media_type="text/html",
        filename=f"{document_id}.html",
        headers={"Content-Disposition": f'inline; filename="{document_id}.html"'},
    )


@router.get("/documents/list")
def list_documents(user_id: str = "demo_user"):
    """List all generated documents."""
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for f in GENERATED_DIR.glob("DOC-*.html"):
        files.append({
            "document_id": f.stem,
            "filename":    f.name,
            "created_at":  f.stat().st_mtime,
            "download_url": f"/api/documents/download/{f.stem}",
        })
    files.sort(key=lambda x: x["created_at"], reverse=True)
    return {"success": True, "data": {"documents": files[:20]}}
