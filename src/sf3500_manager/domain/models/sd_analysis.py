from dataclasses import dataclass, field

from sf3500_manager.domain.models.system_info import SystemInfo


@dataclass(frozen=True, slots=True)
class SDAnalysis:
    root_path: str
    systems: list[SystemInfo] = field(default_factory=list)
    scan_errors: int = 0

    @property
    def total_files(self) -> int:
        return sum(system.file_count for system in self.systems)

    @property
    def total_size(self) -> int:
        return sum(system.total_size for system in self.systems)

    @property
    def system_count(self) -> int:
        return len(self.systems)
