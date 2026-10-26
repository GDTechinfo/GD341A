"""Benchmark do gravador: velocidade de leitura e de gravação."""

import os
import time
from dataclasses import dataclass, field

from .errors import ChipError


@dataclass
class BenchResult:
    read_kibs: float = 0.0
    write_kibs: float = 0.0
    region: tuple = (0, 0)
    notes: list = field(default_factory=list)

    def summary(self) -> str:
        fmt = lambda v: f"{v:.1f}".replace(".", ",") + " KiB/s"
        parts = [f"Leitura: {fmt(self.read_kibs)}"]
        if self.write_kibs:
            parts.append(f"Gravação: {fmt(self.write_kibs)}")
        return " • ".join(parts)


def run(flash, include_write: bool = False, write_size: int = 64 * 1024,
        read_size: int = 1024 * 1024, progress=None, log=None) -> BenchResult:
    """Mede leitura e, opcionalmente, gravação numa área no fim do chip.

    A gravação é feita numa cópia de segurança: o conteúdo original da área é lido
    antes e regravado (e verificado) no final.
    """
    log = log or (lambda m: None)
    chip = flash._need_chip()
    res = BenchResult()
    rs = min(read_size, chip.size)
    t = time.perf_counter()
    flash.read(0, rs, stage="Benchmark: leitura")
    res.read_kibs = rs / 1024 / max(time.perf_counter() - t, 1e-6)
    log(f"Leitura de {rs // 1024} KiB: {res.read_kibs:.1f} KiB/s")
    if not include_write:
        return res

    ws = min(write_size, chip.size // 2)
    ws -= ws % chip.block if ws >= chip.block else ws % chip.sector
    base = chip.size - ws
    res.region = (base, ws)
    original = flash.read(base, ws, stage="Benchmark: copiando a área de teste")
    flash._prepare_write()
    pattern = os.urandom(ws)
    try:
        flash._erase_range(base, ws, stats=_Dummy(), stage="Benchmark: apagando")
        t = time.perf_counter()
        flash.program(base, pattern, skip_blank=False, stage="Benchmark: gravando")
        res.write_kibs = ws / 1024 / max(time.perf_counter() - t, 1e-6)
        if flash.read(base, ws, stage=None) != pattern:
            raise ChipError("Benchmark: a gravação de teste não conferiu (verifique o contato)")
        log(f"Gravação de {ws // 1024} KiB: {res.write_kibs:.1f} KiB/s")
    finally:
        flash._erase_range(base, ws, stats=_Dummy(), stage="Benchmark: restaurando")
        flash.program(base, original, stage="Benchmark: restaurando")
        if flash.read(base, ws, stage=None) != original:
            raise ChipError("ATENÇÃO: a área de teste não foi restaurada corretamente! "
                            f"Endereço 0x{base:X}, {ws} bytes.")
        log("Área de teste restaurada e conferida.")
    return res


class _Dummy:
    erased_sectors = erased_blocks = programmed_pages = skipped_bytes = 0
