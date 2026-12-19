class AIError(Exception):
    """An expected failure. main.py turns it into the shared error body:
    {"error": code, "message": message, "details": [...]} with this HTTP status."""

    def __init__(self, status: int, code: str, message: str, details: list[str] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or []

    def to_body(self) -> dict:
        return {"error": self.code, "message": self.message, "details": self.details}
