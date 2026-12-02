from dataclasses import dataclass

from .errors import E03, E09, E10, MiniOSError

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

    def place(self, hole, pid, size_kb):
        block = Region(hole.start, hole.start + size_kb, pid)
        pieces = [block]
        if block.end < hole.end:
            pieces.append(Region(block.end, hole.end, None))
        index = self.regions.index(hole)
        self.regions[index : index + 1] = pieces
        return block
