"""Majlis Saud — role templates. Roles are logical; they do not imply one full model per role."""
from .base import CouncilMember
ALL_ROLES=["Secretary","Planner","Researcher","Web Reader","Programmer","Translator","File Agent","QA Agent","Source Guard","Code Guard","Memory Guard","Security Guard","Resource Guard","Tool Scout","Devil's Advocate","Vice President","Judge","Tester"]
INTENT_ROLES={
 "code":["Planner","Programmer","Code Guard","Tester","QA Agent","Judge"],
 "research":["Planner","Researcher","Web Reader","Source Guard","Devil's Advocate","Judge"],
 "translate":["Planner","Translator","QA Agent","Memory Guard","Judge"],
 "file":["Planner","File Agent","Security Guard","Judge"],
 "chat":["Secretary","Judge"],
}
class DynamicCouncil:
    @staticmethod
    def for_intent(intent):return [CouncilMember(r,r) for r in INTENT_ROLES.get(intent,INTENT_ROLES["chat"])]
    @staticmethod
    def member(council,role):return next((m for m in council if m.role==role),None)
