"""Public reference solutions. Render as escaped text, never run in a request."""

PYTHON_SOLUTIONS = {
    "two-sum-indices": '''def solve(input_data):
    line, target = input_data.splitlines()
    target = int(target)
    seen = {}
    for j, value in enumerate(map(int, line.split())):
        other = target - value
        if other in seen:
            return f"{seen[other]} {j}"
        seen.setdefault(value, j)
    return "-1 -1"''',
    "subarray-sum-equals-k": '''def solve(input_data):
    line, k = input_data.splitlines()
    k = int(k)
    counts = {0: 1}
    total = matches = 0
    for value in map(int, line.split()):
        total += value
        matches += counts.get(total - k, 0)
        counts[total] = counts.get(total, 0) + 1
    return str(matches)''',
    "valid-parentheses": '''def solve(input_data):
    close = {"(": ")", "[": "]", "{": "}"}
    pending = []
    for char in input_data.strip():
        if char in close:
            pending.append(close[char])
        elif not pending or pending.pop() != char:
            return "false"
    return "false" if pending else "true"''',
    "asteroid-collision": '''def solve(input_data):
    survivors = []
    for rock in map(int, input_data.split()):
        while survivors and survivors[-1] > 0 > rock:
            if survivors[-1] < -rock:
                survivors.pop()
                continue
            if survivors[-1] == -rock:
                survivors.pop()
            break
        else:
            survivors.append(rock)
    return " ".join(map(str, survivors)) or "none"''',
    "coin-change-min": '''def solve(input_data):
    line, amount = input_data.splitlines()
    coins = list(map(int, line.split()))
    amount = int(amount)
    unreachable = amount + 1
    best = [0] + [unreachable] * amount
    for total in range(1, amount + 1):
        for coin in coins:
            if coin <= total:
                best[total] = min(
                    best[total], 1 + best[total - coin]
                )
    return str(-1 if best[-1] == unreachable else best[-1])''',
    "house-robber": '''def solve(input_data):
    older = best = 0
    for money in map(int, input_data.split()):
        older, best = best, max(best, older + money)
    return str(best)''',
    "search-2d-matrix": '''def solve(input_data):
    from bisect import bisect_left

    first, *rows = input_data.splitlines()
    target = int(first)
    for line in rows:
        row = list(map(int, line.split()))
        if row and row[0] <= target <= row[-1]:
            i = bisect_left(row, target)
            if row[i] == target:
                return "true"
    return "false"''',
    "longest-consecutive-sequence": '''def solve(input_data):
    values = set(map(int, input_data.split()))
    longest = 0
    for start in values:
        if start - 1 in values:
            continue
        end = start + 1
        while end in values:
            end += 1
        longest = max(longest, end - start)
    return str(longest)''',
    "anagram-check": '''def solve(input_data):
    from collections import Counter

    a, b = input_data.splitlines()
    return str(Counter(a) == Counter(b)).lower()''',
    "factorial-number": '''def solve(input_data):
    n = int(input_data)
    product = 1
    for factor in range(2, n + 1):
        product *= factor
    return str(product)''',
    "missing-number": '''def solve(input_data):
    values = list(map(int, input_data.split()))
    missing = len(values)
    for index, value in enumerate(values):
        missing ^= index ^ value
    return str(missing)''',
    "number-of-1-bits": '''def solve(input_data):
    value = int(input_data)
    count = 0
    while value > 0:
        value &= value - 1
        count += 1
    return str(count)''',
    "find-duplicate-number": '''def solve(input_data):
    values = list(map(int, input_data.split()))
    slow = fast = 0
    while True:
        slow = values[slow]
        fast = values[values[fast]]
        if slow == fast:
            break
    start = 0
    while start != slow:
        start = values[start]
        slow = values[slow]
    return str(start)''',
    "find-median-data-stream": '''def solve(input_data):
    from heapq import heappop, heappush

    lower, upper, answers = [], [], []
    for command in input_data.splitlines():
        if command.startswith("addNum"):
            x = int(command.split()[1])
            heappush(lower, -x)
            heappush(upper, -heappop(lower))
            if len(upper) > len(lower):
                heappush(lower, -heappop(upper))
        elif command == "findMedian":
            median = -lower[0]
            if len(lower) == len(upper):
                median = (median + upper[0]) / 2
            answers.append(f"{median:.1f}")
    return ",".join(answers)''',
    "course-schedule-ii": '''def solve(input_data):
    from heapq import heapify, heappop, heappush

    count, *pairs = input_data.splitlines()
    n = int(count)
    unlocks = [[] for _ in range(n)]
    needed = [0] * n
    for pair in pairs:
        course, prerequisite = map(int, pair.split())
        unlocks[prerequisite].append(course)
        needed[course] += 1
    ready = [i for i in range(n) if needed[i] == 0]
    heapify(ready)
    order = []
    while ready:
        course = heappop(ready)
        order.append(str(course))
        for child in unlocks[course]:
            needed[child] -= 1
            if needed[child] == 0:
                heappush(ready, child)
    return " ".join(order) if len(order) == n else "impossible"''',
    "number-of-connected-components": '''def solve(input_data):
    first, *edges = input_data.splitlines()
    n = int(first)
    neighbors = [[] for _ in range(n)]
    for edge in edges:
        u, v = map(int, edge.split())
        neighbors[u].append(v)
        neighbors[v].append(u)
    seen = set()
    groups = 0
    for start in range(n):
        if start in seen:
            continue
        groups += 1
        stack = [start]
        seen.add(start)
        while stack:
            for nxt in neighbors[stack.pop()]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
    return str(groups)''',
    "network-delay-time": '''def solve(input_data):
    from heapq import heappop, heappush

    first, *edges = input_data.splitlines()
    n, start = map(int, first.split())
    graph = [[] for _ in range(n + 1)]
    for edge in edges:
        u, v, weight = map(int, edge.split())
        graph[u].append((v, weight))
    pending = [(0, start)]
    reached = set()
    while pending:
        time, node = heappop(pending)
        if node in reached:
            continue
        reached.add(node)
        if len(reached) == n:
            return str(time)
        for other, delay in graph[node]:
            if other not in reached:
                heappush(pending, (time + delay, other))
    return "-1"''',
    "add-two-numbers-lists": '''def solve(input_data):
    from itertools import zip_longest

    a, b = input_data.splitlines()
    carry = 0
    digits = []
    for x, y in zip_longest(a.split(), b.split(), fillvalue="0"):
        carry, digit = divmod(int(x) + int(y) + carry, 10)
        digits.append(str(digit))
    if carry:
        digits.append(str(carry))
    return " ".join(digits)''',
    "reverse-linked-list": '''def solve(input_data):
    # Each node is a pair [value, next_node].
    head = None
    for value in reversed(input_data.split()):
        head = [value, head]

    previous = None
    while head:
        following = head[1]
        head[1] = previous
        previous, head = head, following

    result = []
    while previous:
        value, previous = previous
        result.append(value)
    return " ".join(result)''',
    "reorder-list": '''def solve(input_data):
    head = None
    for value in reversed(input_data.split()):
        head = [value, head]
    if not head:
        return ""

    slow = fast = head
    while fast[1] and fast[1][1]:
        slow = slow[1]
        fast = fast[1][1]
    current, slow[1] = slow[1], None
    tail = None
    while current:
        following = current[1]
        current[1] = tail
        tail, current = current, following

    front = head
    while tail:
        left, right = front[1], tail[1]
        front[1], tail[1] = tail, left
        front, tail = left, right

    result = []
    while head:
        value, head = head
        result.append(value)
    return " ".join(result)''',
    "binary-tree-level-order": r'''def solve(input_data):
    tokens = iter(input_data.split())
    root = next(tokens, "null")
    level = [] if root == "null" else [root]
    lines = []
    while level:
        lines.append(" ".join(level))
        children = []
        for parent in level:
            for side in range(2):
                child = next(tokens, "null")
                if child != "null":
                    children.append(child)
        level = children
    return "\n".join(lines)''',
    "construct-tree-preorder-inorder": '''def solve(input_data):
    from collections import deque

    first, second = input_data.splitlines()
    preorder = iter(first.split())
    position = {v: i for i, v in enumerate(second.split())}

    # Stack entries hold a half-open range and a child slot.
    root = [None]
    tasks = [(0, len(position), root, 0)]
    while tasks:
        lo, hi, parent, slot = tasks.pop()
        if lo >= hi:
            continue
        value = next(preorder)
        mid = position[value]
        node = [value, None, None]
        parent[slot] = node
        tasks.append((mid + 1, hi, node, 2))
        tasks.append((lo, mid, node, 1))

    queue = deque(root)
    result = []
    while queue:
        node = queue.popleft()
        if node is None:
            result.append("null")
        else:
            result.append(node[0])
            queue.extend(node[1:])
    while result and result[-1] == "null":
        result.pop()
    return " ".join(result)''',
}
