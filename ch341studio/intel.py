"""Descritor de flash Intel (regiões Descriptor/BIOS/ME/GbE/...) e cápsulas (.CAP)."""

from dataclasses import dataclass

FLVALSIG = 0x0FF0A55A
REGION_NAMES = ["Descriptor", "BIOS", "ME", "GbE", "PDR", "DevExp1", "BIOS2", "Reservado7",
                "EC", "DevExp2", "IE", "10GbE-0", "10GbE-1", "Reservado13", "Reservado14", "PTT"]

# GUIDs (em bytes, little-endian) de cabeçalhos de cápsula conhecidos
CAPSULE_GUIDS = {
    bytes.fromhex("BD86663B760D3040B70EB5519E2FC5A0"): "EFI Capsule",
    bytes.fromhex("8BA63C4A2377FB48803D578CC1FEC44D"): "AMI Aptio Capsule",
}


@dataclass
class Region:
    index: int
    name: str
    base: int
    limit: int          # inclusivo

    @property
    def size(self) -> int:
        return self.limit - self.base + 1

    def label(self) -> str:
        return f"{self.name}: 0x{self.base:06X}–0x{self.limit:06X} ({self.size // 1024} KiB)"


@dataclass
class Descriptor:
    offset: int
    regions: list

    def region(self, name: str) -> Region | None:
        return next((r for r in self.regions if r.name == name), None)


def parse_descriptor(data: bytes) -> Descriptor | None:
    for off in (0x10, 0x00):
        if len(data) >= off + 0x40 and int.from_bytes(data[off:off + 4], "little") == FLVALSIG:
            flmap0 = int.from_bytes(data[off + 4:off + 8], "little")
            frba = ((flmap0 >> 16) & 0xFF) << 4
            if not 0 < frba < 0x1000:
                return None
            regions = []
            for i in range(len(REGION_NAMES)):
                pos = frba + 4 * i
                if pos + 4 > len(data) or pos >= 0x1000:
                    break
                val = int.from_bytes(data[pos:pos + 4], "little")
                base = (val & 0x7FFF) << 12
                limit = (((val >> 16) & 0x7FFF) << 12) | 0xFFF
                if val in (0, 0xFFFFFFFF) and i > 0:
                    continue
                if base > limit or limit >= len(data):
                    continue
                regions.append(Region(i, REGION_NAMES[i], base, limit))
            if regions and regions[0].index == 0:
                return Descriptor(off, regions)
            return None
    return None


def replace_region(image: bytes, region: Region, content: bytes) -> bytes:
    if len(content) != region.size:
        raise ValueError(f"O arquivo tem {len(content)} bytes e a região {region.name} "
                         f"tem {region.size} bytes")
    out = bytearray(image)
    out[region.base:region.limit + 1] = content
    return bytes(out)


# ------------------------------------------------------------------ cápsulas
# .CAP / cápsula UEFI: EFI_CAPSULE_HEADER = GUID(16) + HeaderSize(4) + Flags(4) + CapsuleImageSize(4)
# Nas cápsulas AMI (usadas pela ASUS), logo depois vem RomImageOffset(2): a posição da imagem.
AMI_GUIDS = {
    bytes.fromhex("8BA63C4A2377FB48803D578CC1FEC44D"),   # 4A3CA68B-7723-48FB-803D-578CC1FEC44D
    bytes.fromhex("90BBEE140A89DB43AED15D3C4588A418"),   # 14EEBB90-890A-43DB-AED1-5D3C4588A418 (assinada)
}
CAPSULE_GUIDS.update({
    bytes.fromhex("90BBEE140A89DB43AED15D3C4588A418"): "AMI Aptio Signed Capsule",
    bytes.fromhex("6270E03B511DD245832BF093257ED461"): "Toshiba Capsule",
})
COMMON_HEADER_SIZES = (0x800, 0x1000, 0x200, 0x400, 0x2000, 0x10000)
MAX_TRAILER = 0x10000        # assinatura/dados no fim do .CAP


@dataclass
class CapsuleInfo:
    name: str
    offset: int          # onde começa a imagem da BIOS dentro do arquivo
    image_size: int      # tamanho da imagem (sem cabeçalho e sem assinatura)


def capsule_info(data: bytes) -> CapsuleInfo | None:
    """Lê o cabeçalho de cápsula UEFI/AMI, se houver."""
    if len(data) < 0x40:
        return None
    guid = bytes(data[:16])
    hdr = int.from_bytes(data[16:20], "little")
    total = int.from_bytes(data[24:28], "little")
    name = CAPSULE_GUIDS.get(guid)
    if not (0x1C <= hdr < len(data)):
        return None
    if not name and not (total == len(data)):     # GUID desconhecido: exige campos coerentes
        return None
    offset = hdr
    if guid in AMI_GUIDS:
        rom_off = int.from_bytes(data[0x1C:0x1E], "little")
        if 0x1C < rom_off < len(data):
            offset = rom_off
    end = total if 0 < total <= len(data) and total > offset else len(data)
    return CapsuleInfo(name or "Cápsula UEFI", offset, end - offset)


def _looks_like_flash(img: bytes) -> bool:
    if parse_descriptor(img) is not None or img[:16].count(0xFF) == 16:
        return True
    if img.find(b"_FVH") >= 0 or img.find(b"$PSP") >= 0:
        return True
    for o in (0x20000, 0x820000, 0xC20000, 0xE20000, 0xF20000):   # assinatura AMD
        if img[o:o + 4] == b"\xAA\x55\xAA\x55":
            return True
    return False


def _mib(n: int) -> str:
    return f"{n / (1024 * 1024):g} MiB" if n >= 1024 * 1024 else f"{n // 1024} KiB"


def _p2_floor(n: int) -> int:
    return 1 << (n.bit_length() - 1) if n > 0 else 0


def plan_capsule(data: bytes, chip_size: int | None) -> tuple[int, int, str] | None:
    """Onde está a BIOS dentro do .CAP: (início, tamanho, explicação) ou None.

    chip_size: tamanho desejado da imagem (None = usar o tamanho que a cápsula informa).
    """
    info = capsule_info(data)
    if chip_size is None:
        if info and info.image_size > 0:
            size = info.image_size
            # BIOS tem tamanho potência de 2; o que sobra no fim é assinatura
            p2 = _p2_floor(size)
            if p2 != size and size - p2 <= MAX_TRAILER:
                size = p2
            trailer = len(data) - info.offset - size
            extra_txt = f" e {trailer} bytes de assinatura no fim" if trailer else ""
            return info.offset, size, f"Removido cabeçalho {info.name} de {info.offset} bytes{extra_txt}."
        return None
    if len(data) == chip_size:
        return None
    candidates = []               # (offset, explicação, confiável?)
    if info:
        candidates.append((info.offset, f"cabeçalho {info.name} de {info.offset} bytes", True))
    for off in COMMON_HEADER_SIZES:
        candidates.append((off, f"cabeçalho de {off} bytes", False))
    extra = len(data) - chip_size
    if 0 < extra <= 0x20000:
        candidates.append((extra, f"{extra} bytes extras no início", False))
    seen = set()
    for off, why, trusted in candidates:
        if off in seen or off < 0 or off + chip_size > len(data):
            continue
        seen.add(off)
        trailer = len(data) - off - chip_size
        if trailer > MAX_TRAILER:
            continue
        if (trusted and (not info or info.image_size >= chip_size)) or \
                _looks_like_flash(data[off:off + chip_size]):
            extra_txt = f" e {trailer} bytes de assinatura no fim" if trailer else ""
            return off, chip_size, f"Removido {why}{extra_txt}."
    return None


def strip_capsule(data: bytes, chip_size: int | None) -> tuple[bytes, str] | None:
    """Extrai a imagem da BIOS de um .CAP (ASUS e similares).

    Retorna (imagem, explicação) ou None se não reconhecer.
    """
    plan = plan_capsule(data, chip_size)
    if not plan:
        return None
    off, size, why = plan
    return bytes(data[off:off + size]), why


def describe_image(img: bytes) -> tuple[bool, str]:
    """(parece uma BIOS?, descrição curta) da imagem extraída."""
    d = parse_descriptor(img)
    if d is not None:
        names = ", ".join(r.name for r in sorted(d.regions, key=lambda r: r.base))
        return True, f"Descritor Intel encontrado (regiões: {names})"
    for o in (0x20000, 0x820000, 0xC20000, 0xE20000, 0xF20000):
        if img[o:o + 4] == b"\xAA\x55\xAA\x55":
            return True, "Imagem de placa AMD (assinatura AA55AA55)"
    if img.find(b"_FVH") >= 0:
        return True, "Volumes de firmware UEFI encontrados"
    if img[:16].count(0xFF) == 16:
        return True, "Começa com área vazia (0xFF), típico de BIOS"
    return False, "Não encontrei sinais de BIOS nesta imagem — confira o início e o tamanho"


def explain_capsule(data: bytes, chip_size: int | None, target: str = "a memória selecionada") -> str:
    """Por que não foi possível remover o cabeçalho (texto para o usuário).

    target: como chamar o tamanho pedido ("a memória selecionada", "o tamanho escolhido").
    """
    info = capsule_info(data)
    n = len(data)
    chip_txt = f"{chip_size:,} bytes ({_mib(chip_size)})".replace(",", ".") if chip_size else "—"
    if chip_size and n == chip_size:
        return (f"O arquivo já tem o tamanho de {target} ({chip_txt}); não há cabeçalho "
                "para remover.")
    if info:
        img = f"{info.image_size:,} bytes ({_mib(info.image_size)})".replace(",", ".")
        if chip_size and info.image_size != chip_size:
            return (f"Encontrei o cabeçalho {info.name}: a BIOS dentro do arquivo tem {img}, mas "
                    f"{target} tem {chip_txt}. Confira o modelo do chip (detecte de novo) "
                    "ou se o arquivo é da placa certa.")
        return f"Encontrei o cabeçalho {info.name}, mas a imagem dentro dele ({img}) não parece uma BIOS."
    if chip_size and n < chip_size:
        return (f"O arquivo ({n:,} bytes) é menor que {target} ({chip_txt}). "
                "Não é um .CAP com cabeçalho: pode ser só uma parte da BIOS.").replace(",", ".")
    return (f"Não reconheci o formato: o arquivo tem {n:,} bytes e {target} {chip_txt}, "
            "e não há cabeçalho de cápsula conhecido no início.").replace(",", ".")
