"""Computer Permission Levels 0-5.
Level 4/5 operations always create an explicit Approval Gate request.
"""
from __future__ import annotations
import uuid

LEVELS={0:"Chat only",1:"Read / search",2:"Create files inside Workspace",3:"Modify project files (with automatic backup)",4:"Install software / system changes",5:"Destructive / accounts / purchases / external data actions"}
class PermissionDenied(Exception): pass
class ApprovalRequired(Exception):
    def __init__(self,req_id,description,level):
        super().__init__(f"Approval required (level {level}): {description}"); self.req_id=req_id; self.description=description; self.level=level

class PermissionManager:
    def __init__(self,level=2): self.level=int(level)
    def require(self,level,description="",trace=None,approval_id=None):
        if self.level<level: raise PermissionDenied(f"Permission level {level} required ({LEVELS[level]}), current level {self.level}.")
        if level>=4:
            if approval_id and trace:
                d=trace.approval_decision(approval_id)
                if d=="approved": return True
                if d=="rejected": raise PermissionDenied(f"User rejected: {description or LEVELS[level]}")
            req_id=approval_id or uuid.uuid4().hex[:12]
            if trace:
                # avoid duplicate pending rows
                trace.request_approval(req_id,description or LEVELS[level],level)
                trace.emit("Approval Gate","WAITING APPROVAL",description or LEVELS[level],req_id,"yellow")
            raise ApprovalRequired(req_id,description or LEVELS[level],level)
        return True
