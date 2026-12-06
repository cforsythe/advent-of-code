from itertools import combinations_with_replacement as combinations
from itertools import product

def parse(data: str):
    data = data.replace("[", "").replace("]", "")
    parsed = data.strip().splitlines()
    return parsed[0].split(" ")

def get_combos(lines):
    all_combinations = []
    for i in range(1, 4):
        all_combinations.extend(product(lines, repeat=i))
    return all_combinations

OPS = ['/', "*", "oct", "bksp", "->"]

def get_value_from_op(num: int, op: str):
    has_math = any(m in op for m in OPS)
    if num == 0 and not has_math:
        num = int(op)
        return num
    
    if not has_math:
        num = int(str(num) + op)
        return num

    if '/' in op:
        divisor = int(op[1:])
        num = num // divisor
        return num
    if '*' in op:
        mult = int(op[1:])
        num = num * mult
        return num
    if '->' in op:
        str_num = str(num)
        replace, w = op.split('->')
        str_num = str_num.replace(replace, w)
        num = int(str_num)
        return num
    if op == 'oct':
        if num == 0:
            return num
        num = int(oct(num)[2:])
        return num
    if op == 'bksp':
        num = num // 10
        return num

def part1(data: str):
    lines = parse(data)
    combos = get_combos(lines)
    diff_nums = set()
    for c in combos:
        num = 0
        for op in c:
            num = get_value_from_op(num, op)

        diff_nums.add(num)

    return sum(diff_nums)


def part2(data: str):
    lines = parse(data)

    nums_seen = {0}
    available = {0}
    while available:
        nxt = set()
        for num in available:
            for op in lines:
                res = get_value_from_op(num, op)
                if res > 9999 or res in nums_seen:
                    continue
                nxt.add(res)

        nums_seen |= nxt
        available = nxt

    return sum(nums_seen)



    return None
