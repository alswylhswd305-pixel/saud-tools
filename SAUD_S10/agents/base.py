import time

STATUSES = ["Sleeping", "Thinking", "Searching", "Reading", "Coding", "Testing",
            "Waiting Approval", "Done", "Failed"]

class CouncilMember:
    def __init__(self, name, role):
        self.name = name
        self.role = role
        self.status = "Sleeping"
        self.history = []

    def set_status(self, status, trace=None):
        assert status in STATUSES, status
        self.status = status
        if trace:
            trace.set_agent_status(self.name, self.role, status)

    def rest(self):
        self.set_status("Sleeping")
