"""Generates app/seed/problems.json.

Every expected output is produced by running a trusted reference solution on each test input,
so test cases are guaranteed to be consistent. Run:  python tools/build_seed.py
"""
import json
import pathlib
from collections import deque

OUT = pathlib.Path(__file__).resolve().parents[1] / "app" / "seed" / "problems.json"
PROBLEMS = []


def problem(**meta):
    def deco(fn):
        PROBLEMS.append({**meta, "solve": fn})
        return fn
    return deco


def ints(s):
    return list(map(int, s.split()))


# ------------------------------------------------------------------ Level 1
@problem(slug="sum-of-two-numbers", title="Sum of Two Numbers", topic="variables", difficulty="easy",
         description="Read two integers and print their sum.\n\nThis warm-up practises storing values in variables "
                     "and combining them.",
         input_format="A single line with two integers `a` and `b` separated by a space.",
         output_format="Print `a + b`.",
         constraints="-10^9 ≤ a, b ≤ 10^9",
         tests=["3 5", "-4 10", "0 0", "1000000000 1000000000", "-7 -8"])
def _(s):
    a, b = ints(s)
    return str(a + b)


@problem(slug="celsius-to-fahrenheit", title="Celsius to Fahrenheit", topic="data-types", difficulty="easy",
         description="Convert a temperature from Celsius to Fahrenheit using `F = C × 9 / 5 + 32`.\n\n"
                     "Watch out for integer division — the answer must be a decimal number.",
         input_format="One number `C` (may be decimal).",
         output_format="Print `F` rounded to exactly 2 decimal places.",
         constraints="-273.15 ≤ C ≤ 10^4",
         tests=["100", "36.6", "0", "-40", "-273.15", "25.5"])
def _(s):
    return f"{float(s) * 9 / 5 + 32:.2f}"


@problem(slug="hello-name", title="Personal Greeting", topic="input-output", difficulty="easy",
         description="Read a person's name and greet them.\n\nFor input `Ada` print `Hello, Ada!`",
         input_format="One line containing a name (may contain spaces).",
         output_format="Print `Hello, <name>!`",
         constraints="1 ≤ length of name ≤ 100",
         tests=["Ada", "Grace Hopper", "Linus", "Alan Turing"])
def _(s):
    return f"Hello, {s.strip()}!"


@problem(slug="even-or-odd", title="Even or Odd", topic="operators", difficulty="easy",
         description="Given an integer `n`, print `Even` if it is divisible by 2, otherwise `Odd`.\n\n"
                     "Hint: the modulo operator `%` gives the remainder of a division.",
         input_format="A single integer `n`.",
         output_format="`Even` or `Odd`.",
         constraints="-10^9 ≤ n ≤ 10^9",
         tests=["4", "7", "0", "-3", "-10", "999999999"])
def _(s):
    return "Even" if int(s) % 2 == 0 else "Odd"


# ------------------------------------------------------------------ Level 2
@problem(slug="largest-of-three", title="Largest of Three", topic="conditions", difficulty="easy",
         description="Read three integers and print the largest one using `if` / `else` comparisons.",
         input_format="One line with three integers.",
         output_format="The largest of the three.",
         constraints="-10^9 ≤ values ≤ 10^9",
         tests=["3 9 5", "-1 -5 -3", "7 7 2", "0 0 0", "1 2 3", "10 -10 9"])
def _(s):
    return str(max(ints(s)))


@problem(slug="leap-year", title="Leap Year", topic="conditions", difficulty="easy",
         description="A year is a leap year if it is divisible by 4, **except** years divisible by 100, "
                     "**unless** they are also divisible by 400.\n\nPrint `Leap` or `Not Leap`.",
         input_format="A single integer `year`.",
         output_format="`Leap` or `Not Leap`.",
         constraints="1 ≤ year ≤ 10^5",
         tests=["2024", "1900", "2000", "2023", "2100", "2400"])
def _(s):
    y = int(s)
    return "Leap" if (y % 4 == 0 and y % 100 != 0) or y % 400 == 0 else "Not Leap"


@problem(slug="sum-of-digits", title="Sum of Digits", topic="loops", difficulty="easy",
         description="Given a non-negative integer `n`, print the sum of its digits using a loop "
                     "(repeatedly take `n % 10` and divide by 10).",
         input_format="A single non-negative integer `n`.",
         output_format="The sum of the digits of `n`.",
         constraints="0 ≤ n ≤ 10^18",
         tests=["1234", "0", "9", "1000000000000000000", "987654321"])
def _(s):
    return str(sum(int(c) for c in s.strip()))


@problem(slug="fizzbuzz", title="FizzBuzz", topic="loops", difficulty="easy",
         description="Print the numbers from 1 to `n`, one per line. For multiples of 3 print `Fizz`, for multiples "
                     "of 5 print `Buzz`, and for multiples of both print `FizzBuzz`.",
         input_format="A single integer `n`.",
         output_format="`n` lines as described.",
         constraints="1 ≤ n ≤ 1000",
         tests=["5", "15", "1", "30"])
def _(s):
    out = []
    for i in range(1, int(s) + 1):
        out.append("FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i))
    return "\n".join(out)


@problem(slug="right-triangle-pattern", title="Right Triangle Pattern", topic="nested-loops", difficulty="easy",
         description="Print a right-angled triangle of `*` with `n` rows. Row `i` (1-based) contains `i` stars.\n\n"
                     "This needs a loop inside a loop.",
         input_format="A single integer `n`.",
         output_format="`n` lines; line `i` has `i` asterisks and nothing else.",
         constraints="1 ≤ n ≤ 50",
         tests=["3", "1", "5", "8"])
def _(s):
    return "\n".join("*" * i for i in range(1, int(s) + 1))


@problem(slug="multiplication-table", title="Multiplication Grid", topic="nested-loops", difficulty="medium",
         description="Print an `n × n` multiplication grid. The value in row `i`, column `j` (both 1-based) is "
                     "`i * j`. Separate values in a row with a single space.",
         input_format="A single integer `n`.",
         output_format="`n` lines with `n` space-separated integers each.",
         constraints="1 ≤ n ≤ 20",
         tests=["3", "1", "5", "10"])
def _(s):
    n = int(s)
    return "\n".join(" ".join(str(i * j) for j in range(1, n + 1)) for i in range(1, n + 1))


# ------------------------------------------------------------------ Level 3
@problem(slug="prime-check", title="Prime Number Check", topic="functions", difficulty="easy",
         description="Write a function `is_prime(n)` and use it to print `Prime` or `Not Prime`.\n\n"
                     "Remember: 0 and 1 are not prime. You only need to test divisors up to √n.",
         input_format="A single integer `n`.",
         output_format="`Prime` or `Not Prime`.",
         constraints="0 ≤ n ≤ 10^9",
         tests=["7", "10", "1", "2", "0", "999999937", "1000000000"])
def _(s):
    n = int(s)
    if n < 2:
        return "Not Prime"
    i = 2
    while i * i <= n:
        if n % i == 0:
            return "Not Prime"
        i += 1
    return "Prime"


@problem(slug="gcd-lcm", title="GCD and LCM", topic="functions", difficulty="medium",
         description="Write a function that computes the greatest common divisor of two positive integers using "
                     "the Euclidean algorithm, then use it to find the least common multiple "
                     "(`lcm = a / gcd * b`).\n\nPrint the GCD and the LCM separated by a space.",
         input_format="Two positive integers `a` and `b`.",
         output_format="`gcd lcm`",
         constraints="1 ≤ a, b ≤ 10^9",
         tests=["12 18", "7 13", "100 10", "1 1", "1000000000 999999999"])
def _(s):
    import math
    a, b = ints(s)
    g = math.gcd(a, b)
    return f"{g} {a // g * b}"


@problem(slug="factorial-recursion", title="Factorial using Recursion", topic="recursion", difficulty="easy",
         description="Compute `n!` with a **recursive** function: `fact(0) = 1`, `fact(n) = n × fact(n-1)`.",
         input_format="A single integer `n`.",
         output_format="The value of `n!`.",
         constraints="0 ≤ n ≤ 20 (the result fits in a 64-bit integer)",
         tests=["5", "0", "1", "10", "20"])
def _(s):
    import math
    return str(math.factorial(int(s)))


@problem(slug="fibonacci-series", title="Fibonacci Series", topic="recursion", difficulty="easy",
         description="Print the first `n` Fibonacci numbers, starting `0 1 1 2 3 ...`, separated by spaces.\n\n"
                     "Try writing it recursively first, then think about why that becomes slow.",
         input_format="A single integer `n`.",
         output_format="`n` space-separated Fibonacci numbers.",
         constraints="1 ≤ n ≤ 50",
         tests=["5", "1", "2", "10", "50"])
def _(s):
    n, a, b, out = int(s), 0, 1, []
    for _ in range(n):
        out.append(str(a))
        a, b = b, a + b
    return " ".join(out)


@problem(slug="tower-of-hanoi", title="Tower of Hanoi", topic="recursion", difficulty="medium",
         description="Move `n` disks from peg `A` to peg `C` using peg `B`, never placing a larger disk on a "
                     "smaller one. Print each move as `Move disk <k> from <X> to <Y>`, then a final line "
                     "`Total moves: <m>`.",
         input_format="A single integer `n`.",
         output_format="One line per move, then the total.",
         constraints="1 ≤ n ≤ 10",
         tests=["2", "1", "3", "4"])
def _(s):
    out = []

    def hanoi(k, a, b, c):
        if k == 0:
            return
        hanoi(k - 1, a, c, b)
        out.append(f"Move disk {k} from {a} to {c}")
        hanoi(k - 1, b, a, c)
    hanoi(int(s), "A", "B", "C")
    out.append(f"Total moves: {len(out)}")
    return "\n".join(out)


# ------------------------------------------------------------------ Level 4
@problem(slug="largest-in-array", title="Find the Largest Number in an Array", topic="arrays", difficulty="easy",
         description="Given `n` integers, print the largest one. Do it with a single pass through the array "
                     "(don't sort).",
         input_format="First line: `n`. Second line: `n` space-separated integers.",
         output_format="The maximum value.",
         constraints="1 ≤ n ≤ 10^5, -10^9 ≤ values ≤ 10^9",
         tests=["5\n3 9 2 7 4", "3\n-5 -1 -9", "1\n42", "6\n1 1 1 1 1 1", "4\n-1000000000 0 1000000000 5"])
def _(s):
    return str(max(ints(s)[1:]))


@problem(slug="second-largest", title="Second Largest Distinct Element", topic="arrays", difficulty="medium",
         description="Print the second largest **distinct** value in the array. If it doesn't exist (all values "
                     "equal), print `-1`.",
         input_format="First line: `n`. Second line: `n` integers.",
         output_format="The second largest distinct value, or `-1`.",
         constraints="1 ≤ n ≤ 10^5, 0 ≤ values ≤ 10^9",
         tests=["5\n3 9 2 7 4", "4\n5 5 5 5", "5\n10 10 9 8 10", "1\n7", "3\n0 1 0"])
def _(s):
    vals = sorted(set(ints(s)[1:]), reverse=True)
    return str(vals[1]) if len(vals) > 1 else "-1"


@problem(slug="rotate-array", title="Rotate Array Right", topic="arrays", difficulty="medium",
         description="Rotate an array to the right by `k` steps. Example: `[1 2 3 4 5]` rotated by 2 is "
                     "`[4 5 1 2 3]`. Note that `k` may be larger than `n`.",
         input_format="First line: `n k`. Second line: `n` integers.",
         output_format="The rotated array, space-separated.",
         constraints="1 ≤ n ≤ 10^5, 0 ≤ k ≤ 10^9",
         tests=["5 2\n1 2 3 4 5", "3 0\n7 8 9", "4 6\n1 2 3 4", "1 100\n5", "6 3\n10 20 30 40 50 60"])
def _(s):
    lines = s.split("\n")
    n, k = ints(lines[0])
    a = ints(lines[1])
    k %= n
    return " ".join(map(str, a[-k:] + a[:-k] if k else a))


@problem(slug="reverse-string", title="Reverse a String", topic="strings", difficulty="easy",
         description="Read a line of text and print it reversed, character by character.\n\n"
                     "Try doing it with a loop or two pointers instead of a built-in reverse.",
         input_format="One line of text (may contain spaces).",
         output_format="The reversed text.",
         constraints="1 ≤ length ≤ 10^4",
         tests=["hello", "CodeMentor AI", "a", "racecar", "12345 abc"])
def _(s):
    return s.rstrip("\n")[::-1]


@problem(slug="palindrome-check", title="Check for Palindrome", topic="strings", difficulty="easy",
         description="A phrase is a palindrome if, after lower-casing and removing every character that is not "
                     "a letter or digit, it reads the same forwards and backwards.\n\nPrint `true` or `false`.",
         input_format="One line of text.",
         output_format="`true` or `false`.",
         constraints="1 ≤ length ≤ 10^5",
         tests=["A man, a plan, a canal: Panama", "hello", "racecar", "No 'x' in Nixon", "ab", "1a2"])
def _(s):
    t = [c.lower() for c in s if c.isalnum()]
    return "true" if t == t[::-1] else "false"


@problem(slug="anagram-check", title="Valid Anagram", topic="strings", difficulty="medium",
         description="Two lowercase words are anagrams if they contain exactly the same letters with the same "
                     "counts. Print `YES` or `NO`.\n\nCan you do it in O(n) using a count array or hash map?",
         input_format="Two lines, each a lowercase word.",
         output_format="`YES` or `NO`.",
         constraints="1 ≤ length ≤ 10^5",
         tests=["listen\nsilent", "rat\ncar", "a\na", "aab\naba", "abc\nabcd"])
def _(s):
    a, b = s.split("\n")[:2]
    return "YES" if sorted(a.strip()) == sorted(b.strip()) else "NO"


@problem(slug="reverse-linked-list", title="Reverse a Linked List", topic="linked-lists", difficulty="medium",
         description="Build a singly linked list from the given values (in order), reverse it **by changing the "
                     "next pointers**, then print the reversed list as `v1 -> v2 -> ... -> NULL`.\n\n"
                     "For an empty list print just `NULL`.",
         input_format="First line: `n`. Second line: `n` integers (empty if `n = 0`).",
         output_format="The reversed list in the format shown.",
         constraints="0 ≤ n ≤ 10^4",
         tests=["5\n1 2 3 4 5", "1\n42", "0\n", "3\n7 7 1", "4\n-1 0 1 2"])
def _(s):
    vals = ints(s)[1:]
    return " -> ".join(map(str, vals[::-1] + [])) + (" -> NULL" if vals else "NULL")


@problem(slug="middle-of-linked-list", title="Middle of a Linked List", topic="linked-lists", difficulty="medium",
         description="Build a linked list from the values and print the value of its middle node. If there are "
                     "two middle nodes, print the **second** one.\n\nTry the slow/fast pointer technique.",
         input_format="First line: `n`. Second line: `n` integers.",
         output_format="The middle node's value.",
         constraints="1 ≤ n ≤ 10^4",
         tests=["5\n1 2 3 4 5", "6\n1 2 3 4 5 6", "1\n9", "2\n4 8"])
def _(s):
    v = ints(s)[1:]
    return str(v[len(v) // 2])


@problem(slug="balanced-parentheses", title="Balanced Parentheses", topic="stacks", difficulty="medium",
         description="Given a string of brackets `()[]{}`, determine whether every opening bracket is closed by "
                     "the same type of bracket in the correct order. Print `Balanced` or `Not Balanced`.",
         input_format="One line containing only bracket characters.",
         output_format="`Balanced` or `Not Balanced`.",
         constraints="1 ≤ length ≤ 10^5",
         tests=["()[]{}", "([)]", "{[()]}", "((", "]", "(()(()))"])
def _(s):
    pairs, st = {")": "(", "]": "[", "}": "{"}, []
    for c in s.strip():
        if c in "([{":
            st.append(c)
        elif not st or st.pop() != pairs[c]:
            return "Not Balanced"
    return "Balanced" if not st else "Not Balanced"


@problem(slug="stack-implementation", title="Stack Implementation", topic="stacks", difficulty="medium",
         description="Implement a stack and process `q` commands:\n\n- `push x` — push integer x\n"
                     "- `pop` — remove the top element and print it, or print `EMPTY`\n"
                     "- `peek` — print the top element, or `EMPTY`\n- `size` — print the number of elements",
         input_format="First line: `q`. Next `q` lines: commands.",
         output_format="One line of output for every `pop`, `peek` and `size` command.",
         constraints="1 ≤ q ≤ 10^5",
         tests=["6\npush 5\npush 8\npeek\npop\nsize\npop", "3\npop\npeek\nsize",
                "7\npush 1\npush 2\npush 3\npop\npop\npush 9\npeek", "4\npush -4\nsize\npop\nsize"])
def _(s):
    lines, st, out = s.split("\n"), [], []
    for cmd in lines[1:int(lines[0]) + 1]:
        p = cmd.split()
        if p[0] == "push":
            st.append(p[1])
        elif p[0] == "pop":
            out.append(st.pop() if st else "EMPTY")
        elif p[0] == "peek":
            out.append(st[-1] if st else "EMPTY")
        else:
            out.append(str(len(st)))
    return "\n".join(out)


@problem(slug="queue-implementation", title="Queue Implementation", topic="queues", difficulty="medium",
         description="Implement a FIFO queue and process `q` commands:\n\n- `enqueue x` — add x to the back\n"
                     "- `dequeue` — remove and print the front element, or `EMPTY`\n"
                     "- `front` — print the front element, or `EMPTY`\n- `size` — print the number of elements",
         input_format="First line: `q`. Next `q` lines: commands.",
         output_format="One line for every `dequeue`, `front` and `size` command.",
         constraints="1 ≤ q ≤ 10^5",
         tests=["6\nenqueue 5\nenqueue 8\nfront\ndequeue\nsize\ndequeue", "2\ndequeue\nsize",
                "7\nenqueue 1\nenqueue 2\nenqueue 3\ndequeue\nenqueue 4\nfront\nsize"])
def _(s):
    lines, q, out = s.split("\n"), deque(), []
    for cmd in lines[1:int(lines[0]) + 1]:
        p = cmd.split()
        if p[0] == "enqueue":
            q.append(p[1])
        elif p[0] == "dequeue":
            out.append(q.popleft() if q else "EMPTY")
        elif p[0] == "front":
            out.append(q[0] if q else "EMPTY")
        else:
            out.append(str(len(q)))
    return "\n".join(out)


@problem(slug="recent-counter", title="Sliding Window Counter", topic="queues", difficulty="hard",
         description="You receive `n` request timestamps in increasing order. After each request, print how many "
                     "requests happened in the last 3000 ms, i.e. in the inclusive range `[t - 3000, t]`.\n\n"
                     "A queue lets you drop old timestamps efficiently.",
         input_format="First line: `n`. Second line: `n` strictly increasing integers.",
         output_format="`n` space-separated counts.",
         constraints="1 ≤ n ≤ 10^5, 1 ≤ t ≤ 10^9",
         tests=["4\n1 100 3001 3002", "1\n5", "5\n1 2 3 5000 9000", "3\n1000 4000 7001"])
def _(s):
    ts, q, out = ints(s)[1:], deque(), []
    for t in ts:
        q.append(t)
        while q[0] < t - 3000:
            q.popleft()
        out.append(str(len(q)))
    return " ".join(out)


def _bst(vals):
    root = None
    nodes = {}

    def insert(node, v):
        if node is None:
            return [v, None, None]
        if v < node[0]:
            node[1] = insert(node[1], v)
        elif v > node[0]:
            node[2] = insert(node[2], v)
        return node
    for v in vals:
        root = insert(root, v)
    return root


@problem(slug="tree-traversal", title="Binary Search Tree Traversals", topic="trees", difficulty="hard",
         description="Insert the given values, in order, into an empty binary search tree (ignore duplicates). "
                     "Then print three lines: the **inorder**, **preorder** and **postorder** traversals, each as "
                     "space-separated values.",
         input_format="First line: `n`. Second line: `n` integers.",
         output_format="Three lines: inorder, preorder, postorder.",
         constraints="1 ≤ n ≤ 1000",
         tests=["5\n50 30 70 20 40", "1\n7", "4\n1 2 3 4", "7\n8 3 10 1 6 14 4", "3\n5 5 2"])
def _(s):
    root = _bst(ints(s)[1:])
    ino, pre, post = [], [], []

    def walk(n):
        if n is None:
            return
        pre.append(n[0])
        walk(n[1])
        ino.append(n[0])
        walk(n[2])
        post.append(n[0])
    walk(root)
    return "\n".join(" ".join(map(str, x)) for x in (ino, pre, post))


@problem(slug="bst-height", title="Height of a Binary Search Tree", topic="trees", difficulty="medium",
         description="Insert the values into an empty BST (ignore duplicates) and print its height, defined as the "
                     "number of **nodes** on the longest root-to-leaf path.",
         input_format="First line: `n`. Second line: `n` integers.",
         output_format="The height.",
         constraints="1 ≤ n ≤ 1000",
         tests=["5\n50 30 70 20 40", "1\n7", "4\n1 2 3 4", "7\n8 3 10 1 6 14 4"])
def _(s):
    def h(n):
        return 0 if n is None else 1 + max(h(n[1]), h(n[2]))
    return str(h(_bst(ints(s)[1:])))


# ------------------------------------------------------------------ Level 5
@problem(slug="binary-search", title="Binary Search", topic="searching", difficulty="easy",
         description="Given a sorted array and a target, print the 0-based index of the target using binary "
                     "search, or `-1` if it is not present. Values are distinct.",
         input_format="First line: `n target`. Second line: `n` sorted distinct integers.",
         output_format="The index or `-1`.",
         constraints="1 ≤ n ≤ 10^5",
         tests=["6 7\n1 3 5 7 9 11", "5 4\n1 2 3 5 6", "1 9\n9", "4 -1\n0 1 2 3", "7 13\n1 3 5 7 9 11 13"])
def _(s):
    lines = s.split("\n")
    _, t = ints(lines[0])
    a = ints(lines[1])
    return str(a.index(t) if t in a else -1)


@problem(slug="first-last-occurrence", title="First and Last Occurrence", topic="searching", difficulty="medium",
         description="Given a sorted array (with duplicates) and a target, print the 0-based index of its first "
                     "and last occurrence, or `-1 -1` if absent. Aim for O(log n) with two binary searches.",
         input_format="First line: `n target`. Second line: `n` sorted integers.",
         output_format="`first last`",
         constraints="1 ≤ n ≤ 10^5",
         tests=["6 8\n5 7 7 8 8 10", "6 6\n5 7 7 8 8 10", "1 1\n1", "5 2\n2 2 2 2 2"])
def _(s):
    lines = s.split("\n")
    _, t = ints(lines[0])
    a = ints(lines[1])
    if t not in a:
        return "-1 -1"
    return f"{a.index(t)} {len(a) - 1 - a[::-1].index(t)}"


@problem(slug="bubble-sort", title="Bubble Sort", topic="sorting", difficulty="easy",
         description="Sort the array in ascending order by implementing **bubble sort** yourself, then print it. "
                     "Also print, on a second line, how many swaps bubble sort performed.",
         input_format="First line: `n`. Second line: `n` integers.",
         output_format="Line 1: sorted array. Line 2: number of swaps.",
         constraints="1 ≤ n ≤ 1000",
         tests=["5\n5 1 4 2 8", "3\n1 2 3", "4\n4 3 2 1", "1\n0", "6\n3 -1 3 0 -1 2"])
def _(s):
    a = ints(s)[1:]
    swaps = 0
    for i in range(len(a)):
        for j in range(len(a) - 1 - i):
            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]
                swaps += 1
    return " ".join(map(str, a)) + f"\n{swaps}"


@problem(slug="merge-sort-inversions", title="Merge Sort & Inversions", topic="sorting", difficulty="hard",
         description="An inversion is a pair `(i, j)` with `i < j` and `a[i] > a[j]`. Use merge sort to sort the "
                     "array **and** count inversions in O(n log n).\n\nPrint the sorted array, then the count.",
         input_format="First line: `n`. Second line: `n` integers.",
         output_format="Line 1: sorted array. Line 2: inversion count.",
         constraints="1 ≤ n ≤ 10^5",
         tests=["5\n2 4 1 3 5", "3\n1 2 3", "4\n4 3 2 1", "6\n5 5 1 1 3 2"])
def _(s):
    a = ints(s)[1:]
    inv = sum(1 for i in range(len(a)) for j in range(i + 1, len(a)) if a[i] > a[j])
    return " ".join(map(str, sorted(a))) + f"\n{inv}"


@problem(slug="two-sum", title="Two Sum", topic="complexity", difficulty="medium",
         description="Find two different indices `i < j` such that `a[i] + a[j] = target` and print them "
                     "(0-based). Exactly one valid pair exists.\n\nA nested loop is O(n²). Can you do O(n) with a "
                     "hash map?",
         input_format="First line: `n target`. Second line: `n` integers.",
         output_format="`i j`",
         constraints="2 ≤ n ≤ 10^5",
         tests=["4 9\n2 7 11 15", "3 6\n3 2 4", "2 6\n3 3", "5 0\n-3 4 3 90 1"])
def _(s):
    lines = s.split("\n")
    _, t = ints(lines[0])
    a = ints(lines[1])
    seen = {}
    for j, v in enumerate(a):
        if t - v in seen:
            return f"{seen[t - v]} {j}"
        seen.setdefault(v, j)
    return "-1 -1"


@problem(slug="max-subarray", title="Maximum Subarray Sum", topic="problem-solving", difficulty="hard",
         description="Find the largest possible sum of a non-empty contiguous subarray.\n\n"
                     "Kadane's algorithm solves this in O(n): track the best sum ending at each position.",
         input_format="First line: `n`. Second line: `n` integers.",
         output_format="The maximum subarray sum.",
         constraints="1 ≤ n ≤ 10^5, -10^4 ≤ values ≤ 10^4",
         tests=["9\n-2 1 -3 4 -1 2 1 -5 4", "1\n-5", "5\n5 4 -1 7 8", "3\n-3 -2 -1"])
def _(s):
    a = ints(s)[1:]
    best = cur = a[0]
    for v in a[1:]:
        cur = max(v, cur + v)
        best = max(best, cur)
    return str(best)


@problem(slug="longest-unique-substring", title="Longest Substring Without Repeats", topic="problem-solving",
         difficulty="hard",
         description="Print the length of the longest substring that contains no repeated characters.\n\n"
                     "Hint: the sliding-window pattern with a set or last-seen map.",
         input_format="One line containing a string (no spaces).",
         output_format="The length.",
         constraints="1 ≤ length ≤ 10^5",
         tests=["abcabcbb", "bbbbb", "pwwkew", "a", "dvdf", "abcdefg"])
def _(s):
    s = s.strip()
    last, start, best = {}, 0, 0
    for i, c in enumerate(s):
        if c in last and last[c] >= start:
            start = last[c] + 1
        last[c] = i
        best = max(best, i - start + 1)
    return str(best)


def main():
    out = []
    for p in PROBLEMS:
        tests = []
        for i, inp in enumerate(p["tests"]):
            tests.append({"input": inp + "\n", "expected_output": p["solve"](inp) + "\n", "is_hidden": i >= 2})
        out.append({k: v for k, v in p.items() if k not in ("solve", "tests")} |
                   {"sample_input": tests[0]["input"], "sample_output": tests[0]["expected_output"],
                    "test_cases": tests})
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"Wrote {len(out)} problems to {OUT}")


if __name__ == "__main__":
    main()
