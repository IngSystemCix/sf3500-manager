from pathlib import Path

from sf3500_manager.domain.models.sd_analysis import SDAnalysis
from sf3500_manager.infrastructure.storage.sd_scanner import SDScanner


class AnalyzeSDService:
    def __init__(self, scanner: SDScanner | None = None) -> None:
        self.scanner = scanner or SDScanner()

    def execute(self, root_path: str | Path) -> SDAnalysis:
        return self.scanner.scan(root_path)
