from dataclasses import dataclass

from .errors import E03, E06, E07, E09, E10, MiniOSError

FIRST = "first"
BEST = "best"
WORST = "worst"
FITS = (FIRST, BEST, WORST)


@dataclass(frozen=True)
class Region:
    start: int
    end: int
    pid: object

    @property
    def size(self):
        return self.end - self.start

    @property
    def is_hole(self):
        return self.pid is None


@dataclass(frozen=True)
class MemoryMap:
    size_kb: int
    regions: list
    external_frag_kb: int
    largest_hole_kb: int


def check_int(name, value, minimum):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise MiniOSError(E03, f"{name} must be an integer >= {minimum}, got {value!r}")
    return value


def pick_hole(holes, size, fit):
    candidates = [hole for hole in holes if hole.size >= size]
    if not candidates:
        return None
    if fit == FIRST:
        return candidates[0]
    if fit == BEST:
        return min(candidates, key=lambda hole: (hole.size, hole.start))
    return max(candidates, key=lambda hole: (hole.size, -hole.start))


def require_memory(memory):
    if memory is None:
        raise MiniOSError(E06, "memory not initialised (use mem init <size>)")
    return memory


def format_mem(memory_map):
    lines = []
    for region in memory_map.regions:
        owner = "HOLE" if region.is_hole else f"P{region.pid}"
        lines.append(f"[{region.start}-{region.end}] {owner}")
    lines.append(
        f"EXTERNAL_FRAG={memory_map.external_frag_kb} KB LARGEST_HOLE={memory_map.largest_hole_kb} KB"
    )
    return "\n".join(lines)


class ContiguousMemory:
    def __init__(self, size_kb):
        self.size_kb = check_int("memory size", size_kb, 1)
        self.regions = [Region(0, self.size_kb, None)]

    def holes(self):
        return [region for region in self.regions if region.is_hole]

    def block_of(self, pid):
        for region in self.regions:
            if region.pid == pid:
                return region
        return None

    def malloc(self, pid, size_kb, fit):
        check_int("pid", pid, 0)
        check_int("size", size_kb, 1)
        if fit not in FITS:
            raise MiniOSError(E09, f"unknown fit '{fit}' ({' '.join(FITS)})")
        if self.block_of(pid) is not None:
            raise MiniOSError(E10, f"pid {pid} already has a block")
        hole = pick_hole(self.holes(), size_kb, fit)
        if hole is None:
            largest = max((h.size for h in self.holes()), default=0)
            raise MiniOSError(E10, f"no hole of {size_kb} KB (largest {largest} KB)")
        return self.place(hole, pid, size_kb)

    def free(self, pid):
        check_int("pid", pid, 0)
        block = self.block_of(pid)
        if block is None:
            raise MiniOSError(E07, f"no block for pid {pid}")
        index = self.regions.index(block)
        self.regions[index] = Region(block.start, block.end, None)
        self.merge_holes()
        return block

    def merge_holes(self):
        merged = []
        for region in self.regions:
            if merged and merged[-1].is_hole and region.is_hole:
                merged[-1] = Region(merged[-1].start, region.end, None)
            else:
                merged.append(region)
        self.regions = merged

    def snapshot(self):
        sizes = [hole.size for hole in self.holes()]
        return MemoryMap(self.size_kb, list(self.regions), sum(sizes), max(sizes, default=0))

    def place(self, hole, pid, size_kb):
        block = Region(hole.start, hole.start + size_kb, pid)
        pieces = [block]
        if block.end < hole.end:
            pieces.append(Region(block.end, hole.end, None))
        index = self.regions.index(hole)
        self.regions[index : index + 1] = pieces
        return block
