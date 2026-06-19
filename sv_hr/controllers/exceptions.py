
class APIException(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class UnauthorizedException(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class DisallowedHost(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class DecryptionError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)
