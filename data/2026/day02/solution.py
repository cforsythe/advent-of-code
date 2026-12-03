from collections import defaultdict

def parse(data: str):
    parsed = data.strip().splitlines()[0]
    return parsed


def part1(data: str):
    lines = parse(data)
    pattern = "roygbv"

    ind_map = {}
    
    for i, l in enumerate(pattern):
        ind_map[l] = i
    
    dist = 0

    ## 3, 1, 4
    ## 1, 0, 5
    for l in lines:
        curr = dist % 6
        new = ind_map[l]
        if curr < new:
            dist += new - curr
        if curr == new:
            dist += 6
        if curr > new:
            dist += (5 - curr) + new + 1

    return dist


def part2(data: str):
    lines = parse(data)
    pattern = "roygbv"
    
    freq_map = defaultdict(int)
    for l in lines:
        freq_map[l] += 1

    dist = 0
    new_prog = ""
    for move in range(0, len(lines)):
        for i in range(6, 0, -1):
            l_ind = (dist + i) % 6
            l = pattern[l_ind]
            if freq_map[l] > 0:
                dist += i
                freq_map[l] -=1
                new_prog += l
                break
                
    return dist
