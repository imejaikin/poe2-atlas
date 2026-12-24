"""Read the PoB2 distribution's local texture arrays. No client or network access."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path
import re
import struct


def definitions(directory: Path, names):
    """Read static definitions only. Never run Lua to classify a skill."""
    found, tags = {}, {}
    for path in directory.glob("*.lua"):
        for block in re.split(r'^skills\["', path.read_text("utf8"), flags=re.M)[1:]:
            name = re.search(r'^\s*name = "([^"]+)"', block, re.M)
            if name and name[1] in names:
                types = re.search(r'^\s*skillTypes = \{([^}]*)\}', block, re.M)
                if types:
                    tags.setdefault(name[1], set()).update(re.findall(r'\[SkillType\.(\w+)\] = true', types[1]))
                icon = re.search(r'^\s*icon = "([^"]+)"', block, re.M)
                if icon:
                    found[name[1]] = icon[1]
    return found, tags


def gem_maps(directory):
    src = (directory / "SkillAssets.lua").read_text("utf8")
    coords = {}
    for filename, body in re.findall(r'\["(gem-icons_[^"]+)"\]=\{(.*?)\n\s*\}', src, re.S):
        coords[filename] = {key: int(position) for key, position in
                            re.findall(r'\["([^"]+\.dds)"\]=(\d+)', body)}
    return coords


def decode(path, wanted):
    import zstandard
    from PIL import Image
    if path.stat().st_size > 32_000_000:
        return {}
    raw = path.read_bytes()
    try:
        if not 148 < zstandard.frame_content_size(raw) <= 64_000_000:
            return {}
        blob = zstandard.ZstdDecompressor().decompress(raw, max_output_size=64_000_000)
    except zstandard.ZstdError:
        return {}
    if blob[:4] != b"DDS " or blob[84:88] != b"DX10":
        return {}
    height, width = struct.unpack_from("<II", blob, 12)
    count, = struct.unpack_from("<I", blob, 140)
    if not count or (len(blob)-148) % count or not 1 <= min(width, height) <= max(width, height) <= 512:
        return {}
    stride = (len(blob)-148)//count
    header = blob[:140] + struct.pack("<I", 1) + blob[144:148]
    result = {}
    for key, coord in wanted.items():
        layer = coord[-1] if isinstance(coord, list) and coord else coord
        if not isinstance(layer, int) or not 1 <= layer <= count:
            continue
        start = 148 + (layer-1)*stride
        with Image.open(BytesIO(header + blob[start:start+stride]), formats=["DDS"]) as image:
            image.thumbnail((72,72))
            output = BytesIO()
            image.save(output, "WEBP", quality=86)
            result[key] = "data:image/webp;base64," + b64encode(output.getvalue()).decode("ascii")
    return result


def read(directory, coords, keys):
    result = {}
    for filename, mapping in coords.items():
        if not re.fullmatch(r"(skills|gem-icons)_\d+_\d+_(BC1|BC7|RGBA)\.dds\.zst", filename):
            continue
        wanted = {k: mapping[k] for k in keys if k in mapping}
        if wanted:
            try:
                result.update(decode(directory / filename, wanted))
            except (OSError, ImportError, ValueError, SyntaxError, RuntimeError, struct.error, NotImplementedError):
                continue
    return result
