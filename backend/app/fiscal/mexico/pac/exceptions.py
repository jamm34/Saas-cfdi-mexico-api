class PACRejectedError(Exception):
    """El PAC confirmó el rechazo del CFDI."""

    def __init__(self, message: str, code: str | None = None):
        self.message = message
        self.code = code
        super().__init__(message)