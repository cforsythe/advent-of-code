def parse(data: str):
    return data.strip().splitlines()

def get_smallest_p(word:str):
    for p in range (1, len(word)+1):
        clash = False
        slots = {}
        for i in range(0, len(word)):
            if word[i] == "?":
                continue
            
            k = i % p
            if k in slots and slots[k] != word[i]:
                clash = True
                break

            slots[k] = word[i]

        if not clash:
            return p

def part1(data: str):
    lines = parse(data)
    
    instructo = 0
    for word in lines:
        instructo += get_smallest_p(word)
            
    return instructo


def part2(data: str):
    lines = parse(data)

    lines = "".join(lines)

    return get_smallest_p(lines)
