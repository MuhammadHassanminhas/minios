E01 = "E01"
E02 = "E02"
E03 = "E03"
E04 = "E04"
E05 = "E05"
E06 = "E06"
E07 = "E07"
E08 = "E08"
E09 = "E09"
E10 = "E10"
E11 = "E11"
E12 = "E12"
E99 = "E99"


class MiniOSError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
