from app.config import settings
from app.ml.parser import CParser

PARSER_VERSION = settings.parser_version


def parse(code: str) -> dict:
    return CParser(code).extract_metrics()