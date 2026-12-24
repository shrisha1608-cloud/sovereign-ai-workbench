from pydantic import BaseModel
from typing import Literal, Optional
from datetime import datetime

class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    department: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[Literal["ADMIN", "MANAGER", "ENGINEER", "INSPECTOR", "OPERATOR", "VIEWER"]] = None
    department: Optional[str] = None
    is_active: Optional[bool] = None
