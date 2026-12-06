from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

def parse(data: str):
    forest = [[]]
    i = 0
    for l in data:
        if l == "\n":
            i += 1
            forest.append([])
            continue
        forest[i].append(l)
    return forest

def get_tree_set(forest: list):
    tree_set = set()
    for r in range(0, len(forest)):
        for c in range(0, len(forest[r])):
            if forest[r][c] == '#':
                tree_set.add((r, c))

    return tree_set


def part1(data: str):
    forest = parse(data)
    tree_set = get_tree_set(forest)
    t_map = defaultdict(list)
    for t in tree_set:
        t_map[t[0]].append(t[1])
            
    square_count = 0
    for k in t_map:
        for combo in combinations(t_map, 2):
            T_L = (k, combo[0])
            T_R = (k, combo[1])

            dist = combo[1] - combo[0]

            B_L = (k + dist, combo[0])
            B_R = (k + dist, combo[1])

            corners = set([T_L, T_R, B_L, B_R])
                    
            if corners.issubset(tree_set):
                square_count += 1

    return square_count


def part2(data: str):
    forest = parse(data)
    tree_set = get_tree_set(forest)

    square_count = 0
    for c in combinations(tree_set, 2):
        p1, p2 = c
        dr, dc = p2[0] - p1[0], p2[1] - p1[1]
        for rr, rc in ((-dc, dr), (dc, -dr)):
            if set([(p1[0] + rr, p1[1] + rc), (p2[0] + rr, p2[1] + rc)]).issubset(tree_set):
                square_count += 1

    return square_count//4
