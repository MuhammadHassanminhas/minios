from dataclasses import dataclass


@dataclass
class BankerState:
    available: list
    allocation: list
    max: list


def fits(small, big):
    return all(a <= b for a, b in zip(small, big))


def need_matrix(state):
    return [
        [wanted - held for wanted, held in zip(max_row, alloc_row)]
        for max_row, alloc_row in zip(state.max, state.allocation)
    ]


def format_need(state):
    lines = ["NEED"]
    for pid, row in enumerate(need_matrix(state)):
        lines.append(f"P{pid} " + " ".join(str(value) for value in row))
    return "\n".join(lines)
