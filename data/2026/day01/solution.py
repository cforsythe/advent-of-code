from collections import defaultdict
import math


def parse(data: str):
    lines = data.strip().splitlines()
    freq = defaultdict(int)
    for l in lines:
        freq[int(l)] += 1
    return sorted(freq.items(), key=lambda item: item[1], reverse=True)


def part1(data: str):
    sorted_keys = parse(data)
    top_3_keys = [v[0] for v in sorted_keys[:3]]
    return math.prod(top_3_keys)


def part2(data: str):
    sorted_keys = parse(data)
    bottom_3_keys = [v[0] for v in sorted_keys[-3:]]
    return math.prod(bottom_3_keys)
