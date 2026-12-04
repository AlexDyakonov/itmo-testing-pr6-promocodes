class ServiceError(Exception):
    """Ошибка, о которой сервис сообщает клиенту: машинный код и понятное сообщение."""

    def __init__(self, code, message: str):
        super().__init__(message)
        self.code = code
        self.message = message
