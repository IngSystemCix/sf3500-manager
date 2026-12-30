from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SystemFormat:
    code: str
    name: str
    extensions: frozenset[str]

    def accepts(self, filename: str) -> bool:
        return "." in filename and filename.rsplit(".", 1)[-1].lower() in {
            extension.removeprefix(".").lower() for extension in self.extensions
        }


SYSTEM_FORMATS: dict[str, SystemFormat] = {
    "FC": SystemFormat(
        "FC",
        "Family Computer / NES",
        frozenset({".nes", ".zip"}),
    ),
    "GB": SystemFormat(
        "GB",
        "Game Boy",
        frozenset({".gb", ".zip"}),
    ),
    "GBA": SystemFormat(
        "GBA",
        "Game Boy Advance",
        frozenset({".gba", ".zip"}),
    ),
    "GBC": SystemFormat(
        "GBC",
        "Game Boy Color",
        frozenset({".gbc", ".zip"}),
    ),
    "GG": SystemFormat(
        "GG",
        "Game Gear",
        frozenset({".gg", ".zip"}),
    ),
    "MAME": SystemFormat(
        "MAME",
        "Arcade MAME",
        frozenset({".zip"}),
    ),
    "MD": SystemFormat(
        "MD",
        "Mega Drive",
        frozenset({".md", ".gen", ".bin", ".zip"}),
    ),
    "NGPC": SystemFormat(
        "NGPC",
        "Neo Geo Pocket Color",
        frozenset({".ngp", ".ngc", ".zip"}),
    ),
    "PCE": SystemFormat(
        "PCE",
        "PC Engine",
        frozenset({".pce", ".zip"}),
    ),
    "PS": SystemFormat(
        "PS",
        "PlayStation",
        frozenset({".iso", ".pbp", ".chd"}),
    ),
    "SFC": SystemFormat(
        "SFC",
        "Super Famicom",
        frozenset({".sfc", ".smc", ".zip"}),
    ),
    "SMS": SystemFormat(
        "SMS",
        "Master System",
        frozenset({".sms", ".zip"}),
    ),
    "WSC": SystemFormat(
        "WSC",
        "WonderSwan Color",
        frozenset({".ws", ".wsc", ".zip"}),
    ),
    "ATARI": SystemFormat(
        "ATARI",
        "Atari",
        frozenset({".a26", ".bin", ".rom", ".zip"}),
    ),
}
