"""Guards & Governance. Judge rules by evidence and tests — never by majority vote."""
from .permissions import ApprovalRequired

class SecurityGuard:
    def check(self, step):
        if step.get("type") == "run_python":
            from tools.python_tool import check_code, SecurityBlocked
            try:
                check_code(step.get("code", ""))
            except SecurityBlocked as e:
                return False, f"SecurityGuard: {e}"
            except SyntaxError:
                # Syntax is handled by CodeGuard so SecurityGuard does not crash the pipeline.
                return True, ""
        return True, ""

class CodeGuard:
    """Verifies code compiles before it is allowed to run."""
    def check(self, step):
        if step.get("type") == "run_python":
            import ast
            try:
                ast.parse(step.get("code", ""))
            except SyntaxError as e:
                return False, f"CodeGuard: SyntaxError: {e}"
        return True, ""

class SourceGuard:
    """Flags claims without any source evidence."""
    def check(self, step, evidence):
        if step.get("requires_source") and not evidence:
            return False, "SourceGuard: no source evidence attached"
        return True, ""

class MemoryGuard:
    """Prevents saving secrets/passwords into the vault."""
    BANNED = ["password", "passwd", "secret", "api_key", "token"]
    def check(self, text):
        low = text.lower()
        if any(b in low for b in self.BANNED):
            return False, "MemoryGuard: looks like a secret; not stored"
        return True, ""

class ResourceGuard:
    def __init__(self, pool):
        self.pool = pool
    def check(self):
        return self.pool.active_limit >= 1, ""

class AnswerGuard:
    """Separates CONFIDENCE from RISK. A yellow answer can be high-confidence but risky."""
    def assess(self, results):
        reds = [r for r in results if r.get("status") == "red"]
        if reds:
            return {"confidence": "low", "risk": "high", "verdict": "BLOCKED",
                    "reason": f"{len(reds)} step(s) failed: " + "; ".join(r.get("error", "")[:80] for r in reds)}
        yellows = [r for r in results if r.get("status") == "yellow"]
        conf = "medium" if yellows else "high"
        risk = "medium" if yellows else "low"
        return {"confidence": conf, "risk": risk,
                "verdict": "PASS WITH REVIEW" if yellows else "PASS",
                "reason": f"{len(yellows)} uncertain step(s)" if yellows else "all steps verified"}

class Judge:
    """Evidence-based final decision. One agent with a real bug + proof beats 20 without."""
    def decide(self, assessments, evidence):
        blocked = [a for a in assessments if a["verdict"] == "BLOCKED"]
        if blocked:
            return {"decision": "REJECT", "based_on": "failed guards", "detail": blocked[0]["reason"]}
        if not evidence and any(a["confidence"] == "low" for a in assessments):
            return {"decision": "NEEDS USER REVIEW", "based_on": "missing evidence"}
        needs_review = any(a["verdict"] == "PASS WITH REVIEW" for a in assessments)
        return {"decision": "APPROVE WITH REVIEW" if needs_review else "APPROVE",
                "based_on": f"{len(assessments)} guard assessments + {len(evidence)} evidence items"}
