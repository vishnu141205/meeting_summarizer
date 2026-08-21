from datetime import datetime
from typing import List

from pydantic import BaseModel


class ActionItem(BaseModel):
    task: str
    owner: str = "Unassigned"
    due_date: str = "Not specified"


class MeetingResponse(BaseModel):
    id: int
    original_filename: str
    transcript: str
    summary: str
    action_items: List[ActionItem]
    created_at: datetime


class MeetingListItem(BaseModel):
    id: int
    original_filename: str
    created_at: datetime
