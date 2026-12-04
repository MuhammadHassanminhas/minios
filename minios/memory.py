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


@dataclass(frozen=True)
class Translation:
    valid: bool
    page: int
    offset: int
    frame: object
    physical: object


def translate(page_size, table, logical):
    check_int("page size", page_size, 1)
    check_int("logical address", logical, 0)
    page, offset = divmod(logical, page_size)
    if page >= len(table):
        return Translation(False, page, offset, None, None)
    frame = table[page]
    return Translation(True, page, offset, frame, frame * page_size + offset)


def format_translation(result):
    if not result.valid:
        return "INVALID: page beyond page table"
    return (
        f"PAGE={result.page} OFFSET={result.offset} FRAME={result.frame} PHYSICAL={result.physical}"
    )


class Paging:
    def __init__(self):
        self.page_size = None
        self.tables = {}

    def set_page_size(self, size):
        self.page_size = check_int("page size", size, 1)

    def set_table(self, pid, frames):
        check_int("pid", pid, 0)
        if not frames:
            raise MiniOSError(E03, "page table needs at least one frame")
        self.tables[pid] = [check_int("frame", frame, 0) for frame in frames]

    def table_for(self, pid):
        if self.page_size is None:
            raise MiniOSError(E06, "page size not set (use pagesize <bytes>)")
        table = self.tables.get(pid)
        if table is None:
            raise MiniOSError(E06, f"no page table for pid {pid} (use pagetable <pid> <f0 f1 ...>)")
        return table

    def translate(self, pid, logical):
        return translate(self.page_size, self.table_for(pid), logical)

    def tlb(self, pid, addresses):
        return tlb_run(self.page_size, self.table_for(pid), addresses)


PAGEREP_ALGORITHMS = ("fifo", "lru", "opt")


@dataclass(frozen=True)
class PageFaults:
    algo: str
    frames: int
    faults: int


def next_use(page, future):
    return future.index(page) if page in future else len(future)


def opt_victim(resident, future):
    return max(resident, key=lambda page: (next_use(page, future), -page))


def page_steps(algo, frames, refs):
    # Lecture 13 (ch. 9.4): page replacement — one stepper for FIFO, LRU and OPT
    resident = []
    for index, page in enumerate(refs):
        if page in resident:
            if algo == "lru":
                resident.remove(page)
                resident.append(page)
            yield False, None
            continue
        victim = None
        if len(resident) == frames:
            victim = opt_victim(resident, refs[index + 1 :]) if algo == "opt" else resident[0]
            resident.remove(victim)
        resident.append(page)
        yield True, victim


def count_faults(algo, frames, refs):
    return sum(fault for fault, _ in page_steps(algo, frames, refs))


def fifo_faults(frames, refs):
    return count_faults("fifo", frames, refs)


def lru_faults(frames, refs):
    return count_faults("lru", frames, refs)


def opt_faults(frames, refs):
    return count_faults("opt", frames, refs)


def frames_over_time(algo, frames, refs):
    slots = [None] * frames
    columns = []
    for page, (fault, victim) in zip(refs, page_steps(algo, frames, refs)):
        if fault:
            slots[slots.index(victim)] = page
        columns.append(list(slots))
    return columns


def check_pagerep_algo(algo):
    if algo != "all" and algo not in PAGEREP_ALGORITHMS:
        raise MiniOSError(E09, f"unknown algorithm '{algo}' ({' '.join(PAGEREP_ALGORITHMS)} all)")
    return PAGEREP_ALGORITHMS if algo == "all" else (algo,)


def pagerep(algo, frames, refs):
    names = check_pagerep_algo(algo)
    check_int("frames", frames, 1)
    if not refs:
        raise MiniOSError(E03, "reference string needs at least one page")
    for page in refs:
        check_int("page", page, 0)
    return [PageFaults(name, frames, count_faults(name, frames, list(refs))) for name in names]


def format_pagerep(results):
    return "\n".join(f"{result.algo.upper()} faults={result.faults}" for result in results)


TLB_ENTRIES = 4
TLB_NS = 10
MEMORY_NS = 100


@dataclass(frozen=True)
class TLBLookup:
    hit: bool
    translation: Translation


@dataclass(frozen=True)
class TLBReport:
    lookups: list
    hits: int
    misses: int
    hit_ratio: float
    eat_ns: float


def tlb_lookup(cache, translation):
    page = translation.page
    hit = translation.valid and page in cache
    if hit:
        cache.remove(page)
    elif translation.valid and len(cache) == TLB_ENTRIES:
        cache.pop(0)
    if translation.valid:
        cache.append(page)
    return TLBLookup(hit, translation)


def tlb_run(page_size, table, addresses):
    if not addresses:
        raise MiniOSError(E03, "tlb needs at least one logical address")
    translations = [translate(page_size, table, logical) for logical in addresses]
    cache = []
    lookups = [tlb_lookup(cache, translation) for translation in translations]
    hits = sum(1 for lookup in lookups if lookup.hit)
    misses = len(lookups) - hits
    hit_cost = TLB_NS + MEMORY_NS
    miss_cost = TLB_NS + 2 * MEMORY_NS
    eat = (hits * hit_cost + misses * miss_cost) / len(lookups)
    return TLBReport(lookups, hits, misses, hits / len(lookups), eat)


def format_tlb(report):
    lines = [
        ("HIT " if lookup.hit else "MISS ") + format_translation(lookup.translation) for lookup in report.lookups
    ]
    lines.append(
        f"TLB: hits={report.hits} misses={report.misses} ratio={report.hit_ratio:.2f} EAT={report.eat_ns:.2f} ns"
    )
    return "\n".join(lines)
