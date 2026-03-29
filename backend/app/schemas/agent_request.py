from pydantic import BaseModel, Field
from typing import Optional, Dict, Any


class ChatRequest(BaseModel):
    query: str
    user_id:            Optional[str] = "demo_user"
    student_name:       Optional[str] = "Student"
    student_email:      Optional[str] = "student@srmist.edu.in"
    student_department: Optional[str] = "Computing Technologies"
    student_program:    Optional[str] = "B.Tech"
    student_year:       Optional[str] = "3rd Year"
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)
