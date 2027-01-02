"""Additional DSA interview problems for the coding catalog."""

from typing import Any


_GENERIC_STARTERS = {
    "python": "def solve(input_data: str) -> str:\n    # Parse input_data and return output string\n    return \"\"\n",
    "javascript": "function solve(inputData) {\n  // Parse inputData and return output string\n  return \"\";\n}\n",
    "java": "import java.util.*;\n\npublic class Solution {\n  public static String solve(String inputData) {\n    // Parse inputData and return output string\n    return \"\";\n  }\n}\n",
    "cpp": "#include <bits/stdc++.h>\nusing namespace std;\n\nstring solve(const string& inputData) {\n    // Parse inputData and return output string\n    return \"\";\n}\n",
}


def _p(
    pid: str,
    title: str,
    difficulty: str,
    acceptance: float,
    tags: list[str],
    description: str,
    sample_tests: list[dict[str, str]],
    hidden_tests: list[dict[str, str]],
    constraints: list[str] = None,
) -> dict[str, Any]:
    return {
        "id": pid,
        "title": title,
        "difficulty": difficulty,
        "acceptance_rate": acceptance,
        "tags": tags,
        "constraints": constraints or ["Standard competitive constraints apply"],
        "examples": [{"input": t["input"], "output": t["expected"]} for t in sample_tests[:2]],
        "description": description,
        "starter_codes": dict(_GENERIC_STARTERS),
        "sample_tests": sample_tests,
        "hidden_tests": hidden_tests,
    }


EXTRA_PROBLEMS: list[dict[str, Any]] = [
    # --- Arrays & Hashing (12) ---
    _p(
        "contains-duplicate",
        "Contains Duplicate",
        "Easy",
        62.1,
        ["Array", "Hash Map"],
        "Given space-separated integers, return 'true' if any value appears at least twice, else 'false'.",
        [{"input": "1 2 3 1", "expected": "true"}, {"input": "1 2 3 4", "expected": "false"}],
        [{"input": "1 1 1 3 3 4 3 2 4 2", "expected": "true"}, {"input": "42", "expected": "false"}],
    ),
    _p(
        "top-k-frequent-elements",
        "Top K Frequent Elements",
        "Medium",
        63.4,
        ["Array", "Hash Map", "Heap"],
        "Line 1: space-separated integers. Line 2: integer k. Return the k most frequent elements sorted descending by frequency (ties ascending) separated by spaces.",
        [{"input": "1 1 1 2 2 3\n2", "expected": "1 2"}, {"input": "1\n1", "expected": "1"}],
        [{"input": "4 4 4 6 6 2 2 2 2\n2", "expected": "2 4"}],
    ),
    _p(
        "longest-consecutive-sequence",
        "Longest Consecutive Sequence",
        "Medium",
        47.3,
        ["Array", "Hash Map"],
        "Given space-separated integers, return the length of the longest consecutive elements sequence in O(n) time.",
        [{"input": "100 4 200 1 3 2", "expected": "4"}, {"input": "0 3 7 2 5 8 4 6 0 1", "expected": "9"}],
        [{"input": "", "expected": "0"}, {"input": "9 1 4 7 3 -1 0 5 8 -1 6", "expected": "7"}],
    ),
    _p(
        "subarray-sum-equals-k",
        "Subarray Sum Equals K",
        "Medium",
        44.1,
        ["Array", "Hash Map", "Prefix Sum"],
        "Line 1: space-separated integers. Line 2: integer k. Return the total number of continuous subarrays whose sum equals k.",
        [{"input": "1 1 1\n2", "expected": "2"}, {"input": "1 2 3\n3", "expected": "2"}],
        [{"input": "1 -1 0\n0", "expected": "3"}],
    ),
    _p(
        "two-sum-ii-sorted",
        "Two Sum II (Sorted Input)",
        "Medium",
        61.8,
        ["Array", "Two Pointers"],
        "Line 1: 1-indexed sorted space-separated integers. Line 2: target. Return 1-based indices 'i j' that sum to target.",
        [{"input": "2 7 11 15\n9", "expected": "1 2"}, {"input": "2 3 4\n6", "expected": "1 3"}],
        [{"input": "-1 0\n-1", "expected": "1 2"}],
    ),
    _p(
        "missing-number",
        "Missing Number",
        "Easy",
        68.2,
        ["Array", "Math", "Bit Manipulation"],
        "Given n distinct integers from 0..n separated by spaces, return the single missing number.",
        [{"input": "3 0 1", "expected": "2"}, {"input": "0 1", "expected": "2"}],
        [{"input": "9 6 4 2 3 5 7 0 1", "expected": "8"}],
    ),
    _p(
        "find-all-duplicates",
        "Find All Duplicates in Array",
        "Medium",
        75.4,
        ["Array", "Hash Map"],
        "Given integers where 1 <= a[i] <= n, return all elements that appear twice in ascending order separated by spaces (or 'none').",
        [{"input": "4 3 2 7 8 2 3 1", "expected": "2 3"}, {"input": "1 1 2", "expected": "1"}],
        [{"input": "1", "expected": "none"}],
    ),
    _p(
        "sort-colors",
        "Sort Colors (Dutch National Flag)",
        "Medium",
        64.7,
        ["Array", "Two Pointers"],
        "Given space-separated integers containing only 0, 1, and 2, sort them in-place and return space-separated values.",
        [{"input": "2 0 2 1 1 0", "expected": "0 0 1 1 2 2"}, {"input": "2 0 1", "expected": "0 1 2"}],
        [{"input": "0", "expected": "0"}],
    ),
    _p(
        "rotate-array",
        "Rotate Array",
        "Medium",
        41.5,
        ["Array", "Two Pointers"],
        "Line 1: space-separated integers. Line 2: non-negative integer k. Rotate array right by k steps and return space-separated values.",
        [{"input": "1 2 3 4 5 6 7\n3", "expected": "5 6 7 1 2 3 4"}, {"input": "-1 -100 3 99\n2", "expected": "3 99 -1 -100"}],
        [{"input": "1 2\n5", "expected": "2 1"}],
    ),
    _p(
        "next-permutation",
        "Next Permutation",
        "Medium",
        41.2,
        ["Array", "Two Pointers"],
        "Given space-separated integers, return the lexicographically next greater permutation (or lowest sorted order if none).",
        [{"input": "1 2 3", "expected": "1 3 2"}, {"input": "3 2 1", "expected": "1 2 3"}],
        [{"input": "1 1 5", "expected": "1 5 1"}],
    ),
    _p(
        "valid-sudoku-rows",
        "Valid Sudoku",
        "Medium",
        60.5,
        ["Array", "Hash Map", "Matrix"],
        "Given 9 lines of 9 space-separated tokens ('1'-'9' or '.'), return 'true' if the 9x9 Sudoku board is valid, else 'false'.",
        [{
            "input": "5 3 . . 7 . . . .\n6 . . 1 9 5 . . .\n. 9 8 . . . . 6 .\n8 . . . 6 . . . 3\n4 . . 8 . 3 . . 1\n7 . . . 2 . . . 6\n. 6 . . . . 2 8 .\n. . . 4 1 9 . . 5\n. . . . 8 . . 7 9",
            "expected": "true",
        }],
        [{
            "input": "8 3 . . 7 . . . .\n6 . . 1 9 5 . . .\n. 9 8 . . . . 6 .\n8 . . . 6 . . . 3\n4 . . 8 . 3 . . 1\n7 . . . 2 . . . 6\n. 6 . . . . 2 8 .\n. . . 4 1 9 . . 5\n. . . . 8 . . 7 9",
            "expected": "false",
        }],
    ),
    _p(
        "encode-decode-strings",
        "Encode and Decode Strings",
        "Medium",
        48.0,
        ["String", "Design"],
        "Given newline-separated strings, encode using length-prefix '<len>#<str>' format and return the encoded string.",
        [{"input": "lint\ncode\nlove\nyou", "expected": "4#lint4#code4#love3#you"}],
        [{"input": "we\nsay\n:\nyes", "expected": "2#we3#say1#:3#yes"}],
    ),
    # --- Two Pointers & Sliding Window (10) ---
    _p(
        "three-sum",
        "3Sum",
        "Medium",
        35.4,
        ["Array", "Two Pointers"],
        "Given space-separated integers, return all unique triplets [a,b,c] summing to 0 as sorted 'a b c' lines (or 'none').",
        [{"input": "-1 0 1 2 -1 -4", "expected": "-1 -1 2\n-1 0 1"}, {"input": "0 1 1", "expected": "none"}],
        [{"input": "0 0 0", "expected": "0 0 0"}],
    ),
    _p(
        "container-with-most-water",
        "Container With Most Water",
        "Medium",
        56.2,
        ["Array", "Two Pointers", "Greedy"],
        "Given space-separated non-negative bar heights, return the maximum water area between two lines.",
        [{"input": "1 8 6 2 5 4 8 3 7", "expected": "49"}, {"input": "1 1", "expected": "1"}],
        [{"input": "4 3 2 1 4", "expected": "16"}],
    ),
    _p(
        "trapping-rain-water",
        "Trapping Rain Water",
        "Hard",
        63.0,
        ["Array", "Two Pointers", "Stack"],
        "Given space-separated elevation heights, compute how much water can be trapped after raining.",
        [{"input": "0 1 0 2 1 0 1 3 2 1 2 1", "expected": "6"}, {"input": "4 2 0 3 2 5", "expected": "9"}],
        [{"input": "3 0 2 0 4", "expected": "7"}],
    ),
    _p(
        "best-time-buy-sell-stock",
        "Best Time to Buy and Sell Stock",
        "Easy",
        54.1,
        ["Array", "Sliding Window", "Greedy"],
        "Given space-separated daily stock prices, return the maximum profit from one buy and one later sell (or 0).",
        [{"input": "7 1 5 3 6 4", "expected": "5"}, {"input": "7 6 4 3 1", "expected": "0"}],
        [{"input": "2 4 1", "expected": "2"}],
    ),
    _p(
        "best-time-buy-sell-stock-ii",
        "Best Time to Buy and Sell Stock II",
        "Medium",
        67.8,
        ["Array", "Greedy"],
        "Given space-separated daily stock prices, return the maximum profit achievable with unlimited buy/sell transactions.",
        [{"input": "7 1 5 3 6 4", "expected": "7"}, {"input": "1 2 3 4 5", "expected": "4"}],
        [{"input": "7 6 4 3 1", "expected": "0"}],
    ),
    _p(
        "longest-repeating-char-replacement",
        "Longest Repeating Character Replacement",
        "Medium",
        55.2,
        ["String", "Sliding Window"],
        "Line 1: uppercase string s. Line 2: integer k. Return length of longest substring with same letter after at most k replacements.",
        [{"input": "ABAB\n2", "expected": "4"}, {"input": "AABABBA\n1", "expected": "4"}],
        [{"input": "AAAA\n0", "expected": "4"}],
    ),
    _p(
        "permutation-in-string",
        "Permutation in String",
        "Medium",
        45.6,
        ["String", "Sliding Window", "Hash Map"],
        "Line 1: s1. Line 2: s2. Return 'true' if s2 contains a permutation of s1, else 'false'.",
        [{"input": "ab\neidbaooo", "expected": "true"}, {"input": "ab\neidboaoo", "expected": "false"}],
        [{"input": "adc\ndcda", "expected": "true"}],
    ),
    _p(
        "minimum-window-substring",
        "Minimum Window Substring",
        "Hard",
        43.8,
        ["String", "Sliding Window", "Hash Map"],
        "Line 1: string s. Line 2: string t. Return the minimum window substring of s containing all characters of t (or empty string).",
        [{"input": "ADOBECODEBANC\nABC", "expected": "BANC"}, {"input": "a\na", "expected": "a"}],
        [{"input": "a\naa", "expected": ""}],
    ),
    _p(
        "sliding-window-maximum",
        "Sliding Window Maximum",
        "Hard",
        46.9,
        ["Array", "Sliding Window", "Stack"],
        "Read space-separated integers on line one and window size k on line two. Slide the window one position at a time and return its maximum at each step, separated by spaces. A window of size k over n values produces n − k + 1 results.",
        [{"input": "1 3 -1 -3 5 3 6 7\n3", "expected": "3 3 5 5 6 7"}, {"input": "1\n1", "expected": "1"}],
        [{"input": "9 11\n2", "expected": "11"}],
    ),
    _p(
        "fruit-into-baskets",
        "Fruit Into Baskets",
        "Medium",
        45.1,
        ["Array", "Sliding Window", "Hash Map"],
        "Given space-separated fruit type IDs, return the length of the longest subarray containing at most 2 distinct types.",
        [{"input": "1 2 1", "expected": "3"}, {"input": "0 1 2 2", "expected": "3"}],
        [{"input": "1 2 3 2 2", "expected": "4"}],
    ),
    # --- Stack & Monotonic Stack (8) ---
    _p(
        "min-stack-ops",
        "Min Stack Operations",
        "Medium",
        55.0,
        ["Stack", "Design"],
        "Execute newline-separated ops: 'push X', 'pop', 'top', 'getMin'. Return comma-separated results for 'top' and 'getMin'.",
        [{"input": "push -2\npush 0\npush -3\ngetMin\npop\ntop\ngetMin", "expected": "-3,0,-2"}],
        [{"input": "push 5\npush 2\ngetMin\npop\ngetMin", "expected": "2,5"}],
    ),
    _p(
        "eval-reverse-polish-notation",
        "Evaluate Reverse Polish Notation",
        "Medium",
        52.4,
        ["Stack", "Math"],
        "Given space-separated RPN tokens (+, -, *, / with truncation toward zero), return the integer result.",
        [{"input": "2 1 + 3 *", "expected": "9"}, {"input": "4 13 5 / +", "expected": "6"}],
        [{"input": "10 6 9 3 + -11 * / * 17 + 5 +", "expected": "22"}],
    ),
    _p(
        "daily-temperatures",
        "Daily Temperatures",
        "Medium",
        66.3,
        ["Array", "Stack"],
        "Given space-separated daily temperatures, return days to wait for a warmer temperature for each day (0 if none).",
        [{"input": "73 74 75 71 69 72 76 73", "expected": "1 1 4 2 1 1 0 0"}, {"input": "30 40 50 60", "expected": "1 1 1 0"}],
        [{"input": "30 60 90", "expected": "1 1 0"}],
    ),
    _p(
        "car-fleet",
        "Car Fleet",
        "Medium",
        52.1,
        ["Array", "Stack"],
        "Line 1: target. Line 2: positions. Line 3: speeds. Return number of car fleets that arrive at target.",
        [{"input": "12\n10 8 0 5 3\n2 4 1 1 3", "expected": "3"}, {"input": "10\n3\n3", "expected": "1"}],
        [{"input": "100\n0 2 4\n4 2 1", "expected": "1"}],
    ),
    _p(
        "largest-rectangle-histogram",
        "Largest Rectangle in Histogram",
        "Hard",
        45.4,
        ["Array", "Stack"],
        "Given space-separated bar heights of width 1, return the area of the largest rectangle in the histogram.",
        [{"input": "2 1 5 6 2 3", "expected": "10"}, {"input": "2 4", "expected": "4"}],
        [{"input": "6 2 5 4 5 1 6", "expected": "12"}],
    ),
    _p(
        "asteroid-collision",
        "Asteroid Collision",
        "Medium",
        44.7,
        ["Array", "Stack"],
        "Read space-separated asteroids moving at equal speed. Positive values move right and negative values move left. When two meet, the smaller absolute size breaks apart. Equal sizes destroy each other. Return the survivors in order or 'none'.",
        [{"input": "5 10 -5", "expected": "5 10"}, {"input": "8 -8", "expected": "none"}],
        [{"input": "10 2 -5", "expected": "10"}],
    ),
    _p(
        "decode-string",
        "Decode String",
        "Medium",
        60.0,
        ["String", "Stack"],
        "Given an encoded string like '3[a]2[bc]', return the decoded string.",
        [{"input": "3[a]2[bc]", "expected": "aaabcbc"}, {"input": "3[a2[c]]", "expected": "accaccacc"}],
        [{"input": "2[abc]3[cd]ef", "expected": "abcabccdcdcdef"}],
    ),
    _p(
        "basic-calculator-ii",
        "Basic Calculator II",
        "Medium",
        44.2,
        ["String", "Stack", "Math"],
        "Evaluate an expression string containing non-negative integers, +, -, *, /, and spaces (integer division truncating toward zero).",
        [{"input": "3+2*2", "expected": "7"}, {"input": " 3/2 ", "expected": "1"}],
        [{"input": " 3+5 / 2 ", "expected": "5"}],
    ),
    # --- Binary Search (8) ---
    _p(
        "search-rotated-sorted-array",
        "Search in Rotated Sorted Array",
        "Medium",
        41.6,
        ["Array", "Binary Search"],
        "Line 1: rotated sorted distinct integers. Line 2: target. Return index of target or -1 in O(log n) time.",
        [{"input": "4 5 6 7 0 1 2\n0", "expected": "4"}, {"input": "4 5 6 7 0 1 2\n3", "expected": "-1"}],
        [{"input": "1\n0", "expected": "-1"}],
    ),
    _p(
        "find-min-rotated-sorted",
        "Find Minimum in Rotated Sorted Array",
        "Medium",
        51.3,
        ["Array", "Binary Search"],
        "Given a rotated sorted array of unique integers, return the minimum element in O(log n) time.",
        [{"input": "3 4 5 1 2", "expected": "1"}, {"input": "4 5 6 7 0 1 2", "expected": "0"}],
        [{"input": "11 13 15 17", "expected": "11"}],
    ),
    _p(
        "search-2d-matrix",
        "Search a 2D Matrix",
        "Medium",
        50.8,
        ["Array", "Binary Search", "Matrix"],
        "Read the target on line one, then one sorted row per line with spaces between numbers. Row ranges can overlap, so a single binary search over the flattened matrix can miss the target. Return 'true' if any row contains it, otherwise 'false'.",
        [{"input": "3\n1 3 5 7\n10 11 16 20\n23 30 34 60", "expected": "true"}],
        [{"input": "13\n1 3 5 7\n10 11 16 20\n23 30 34 60", "expected": "false"}],
    ),
    _p(
        "koko-eating-bananas",
        "Koko Eating Bananas",
        "Medium",
        48.7,
        ["Array", "Binary Search"],
        "Line 1: space-separated pile sizes. Line 2: hours h. Return minimum integer eating speed k to finish within h hours.",
        [{"input": "3 6 7 11\n8", "expected": "4"}, {"input": "30 11 23 4 20\n5", "expected": "30"}],
        [{"input": "30 11 23 4 20\n6", "expected": "23"}],
    ),
    _p(
        "find-peak-element",
        "Find Peak Element",
        "Medium",
        46.1,
        ["Array", "Binary Search"],
        "Given space-separated integers where nums[i] != nums[i+1], return any index of a peak element.",
        [{"input": "1 2 3 1", "expected": "2"}, {"input": "1 2 1 3 5 6 4", "expected": "5"}],
        [{"input": "10", "expected": "0"}],
    ),
    _p(
        "ship-packages-within-d-days",
        "Capacity To Ship Packages Within D Days",
        "Medium",
        70.5,
        ["Array", "Binary Search"],
        "Line 1: space-separated package weights. Line 2: days. Return minimum ship capacity to ship all packages in order within days.",
        [{"input": "1 2 3 4 5 6 7 8 9 10\n5", "expected": "15"}, {"input": "3 2 2 4 1 4\n3", "expected": "6"}],
        [{"input": "1 2 3 1 1\n4", "expected": "3"}],
    ),
    _p(
        "median-two-sorted-arrays",
        "Median of Two Sorted Arrays",
        "Hard",
        41.4,
        ["Array", "Binary Search"],
        "Line 1: sorted integers A. Line 2: sorted integers B. Return the median formatted to 1 decimal place.",
        [{"input": "1 3\n2", "expected": "2.0"}, {"input": "1 2\n3 4", "expected": "2.5"}],
        [{"input": "0 0\n0 0", "expected": "0.0"}],
    ),
    _p(
        "time-based-kv-store",
        "Time Based Key-Value Store",
        "Medium",
        49.2,
        ["Hash Map", "Binary Search", "Design"],
        "Execute ops ('set k v t' or 'get k t') per line. Return comma-separated 'get' results ('null' if none).",
        [{"input": "set foo bar 1\nget foo 1\nget foo 3\nset foo bar2 4\nget foo 4\nget foo 5", "expected": "bar,bar,bar2,bar2"}],
        [{"input": "set a x 10\nget a 5\nget a 10", "expected": "null,x"}],
    ),
    # --- Linked List (8) ---
    _p(
        "reverse-linked-list",
        "Reverse Linked List",
        "Easy",
        77.6,
        ["Linked List"],
        "Given space-separated node values of a singly linked list, return the reversed list values separated by spaces.",
        [{"input": "1 2 3 4 5", "expected": "5 4 3 2 1"}, {"input": "1 2", "expected": "2 1"}],
        [{"input": "7", "expected": "7"}],
    ),
    _p(
        "remove-nth-from-end",
        "Remove Nth Node From End of List",
        "Medium",
        46.8,
        ["Linked List", "Two Pointers"],
        "Line 1: space-separated list values. Line 2: n. Remove the nth node from the end and return remaining values (or 'empty').",
        [{"input": "1 2 3 4 5\n2", "expected": "1 2 3 5"}, {"input": "1\n1", "expected": "empty"}],
        [{"input": "1 2\n1", "expected": "1"}],
    ),
    _p(
        "reorder-list",
        "Reorder List",
        "Medium",
        59.9,
        ["Linked List", "Two Pointers"],
        "Reorder list L0->L1->...->Ln to L0->Ln->L1->Ln-1->... Given space-separated values, return reordered values.",
        [{"input": "1 2 3 4", "expected": "1 4 2 3"}, {"input": "1 2 3 4 5", "expected": "1 5 2 4 3"}],
        [{"input": "1", "expected": "1"}],
    ),
    _p(
        "merge-k-sorted-lists",
        "Merge K Sorted Lists",
        "Hard",
        54.3,
        ["Linked List", "Heap"],
        "Given k lines of sorted space-separated integers, merge them into one sorted sequence separated by spaces.",
        [{"input": "1 4 5\n1 3 4\n2 6", "expected": "1 1 2 3 4 4 5 6"}],
        [{"input": "5 10\n1 2\n3", "expected": "1 2 3 5 10"}],
    ),
    _p(
        "add-two-numbers-lists",
        "Add Two Numbers (Linked Lists)",
        "Medium",
        44.1,
        ["Linked List", "Math"],
        "Line 1 & Line 2: digits of two non-negative integers in reverse order (space-separated). Return sum digits in reverse order.",
        [{"input": "2 4 3\n5 6 4", "expected": "7 0 8"}, {"input": "0\n0", "expected": "0"}],
        [{"input": "9 9 9\n1", "expected": "0 0 0 1"}],
    ),
    _p(
        "find-duplicate-number",
        "Find the Duplicate Number",
        "Medium",
        61.4,
        ["Array", "Two Pointers", "Linked List"],
        "Given n+1 integers in range [1, n] with one repeated number, return the duplicate using O(1) extra space.",
        [{"input": "1 3 4 2 2", "expected": "2"}, {"input": "3 1 3 4 2", "expected": "3"}],
        [{"input": "3 3 3 3 3", "expected": "3"}],
    ),
    _p(
        "palindrome-linked-list",
        "Palindrome Linked List",
        "Easy",
        54.2,
        ["Linked List", "Two Pointers"],
        "Given space-separated linked list values, return 'true' if it is a palindrome, else 'false'.",
        [{"input": "1 2 2 1", "expected": "true"}, {"input": "1 2", "expected": "false"}],
        [{"input": "1 0 1", "expected": "true"}],
    ),
    _p(
        "swap-nodes-in-pairs",
        "Swap Nodes in Pairs",
        "Medium",
        65.3,
        ["Linked List"],
        "Given space-separated linked list values, swap every two adjacent nodes and return the resulting values.",
        [{"input": "1 2 3 4", "expected": "2 1 4 3"}, {"input": "1 2 3", "expected": "2 1 3"}],
        [{"input": "1", "expected": "1"}],
    ),
    # --- Trees & BST (14) ---
    _p(
        "invert-binary-tree",
        "Invert Binary Tree",
        "Easy",
        77.8,
        ["Tree", "BFS", "DFS"],
        "Given level-order tree values ('null' for missing nodes), invert the tree and return level-order values trimmed of trailing nulls.",
        [{"input": "4 2 7 1 3 6 9", "expected": "4 7 2 9 6 3 1"}, {"input": "2 1 3", "expected": "2 3 1"}],
        [{"input": "1", "expected": "1"}],
    ),
    _p(
        "max-depth-binary-tree",
        "Maximum Depth of Binary Tree",
        "Easy",
        76.1,
        ["Tree", "DFS", "BFS"],
        "Given level-order tree values ('null' for missing nodes), return the maximum depth of the binary tree.",
        [{"input": "3 9 20 null null 15 7", "expected": "3"}, {"input": "1 null 2", "expected": "2"}],
        [{"input": "", "expected": "0"}],
    ),
    _p(
        "diameter-binary-tree",
        "Diameter of Binary Tree",
        "Easy",
        61.5,
        ["Tree", "DFS"],
        "Given level-order tree values ('null' for missing nodes), return the length (number of edges) of the longest path between any two nodes.",
        [{"input": "1 2 3 4 5", "expected": "3"}, {"input": "1 2", "expected": "1"}],
        [{"input": "1", "expected": "0"}],
    ),
    _p(
        "balanced-binary-tree",
        "Balanced Binary Tree",
        "Easy",
        53.2,
        ["Tree", "DFS"],
        "Given level-order tree values ('null' for missing nodes), return 'true' if height-balanced, else 'false'.",
        [{"input": "3 9 20 null null 15 7", "expected": "true"}, {"input": "1 2 2 3 3 null null 4 4", "expected": "false"}],
        [{"input": "1", "expected": "true"}],
    ),
    _p(
        "same-tree",
        "Same Tree",
        "Easy",
        63.4,
        ["Tree", "DFS"],
        "Line 1 & Line 2: level-order values of two binary trees ('null' for missing). Return 'true' if identical, else 'false'.",
        [{"input": "1 2 3\n1 2 3", "expected": "true"}, {"input": "1 2\n1 null 2", "expected": "false"}],
        [{"input": "1 2 1\n1 1 2", "expected": "false"}],
    ),
    _p(
        "subtree-of-another-tree",
        "Subtree of Another Tree",
        "Easy",
        48.9,
        ["Tree", "DFS"],
        "Line 1: root level-order. Line 2: subRoot level-order. Return 'true' if subRoot is a subtree of root, else 'false'.",
        [{"input": "3 4 5 1 2\n4 1 2", "expected": "true"}, {"input": "3 4 5 1 2 null null null null 0\n4 1 2", "expected": "false"}],
        [{"input": "1 1\n1", "expected": "true"}],
    ),
    _p(
        "lca-of-bst",
        "Lowest Common Ancestor of a BST",
        "Medium",
        66.2,
        ["Tree", "BST"],
        "Line 1: BST level-order. Line 2: 'p q'. Return the value of the lowest common ancestor of p and q.",
        [{"input": "6 2 8 0 4 7 9 null null 3 5\n2 8", "expected": "6"}, {"input": "6 2 8 0 4 7 9 null null 3 5\n2 4", "expected": "2"}],
        [{"input": "2 1\n2 1", "expected": "2"}],
    ),
    _p(
        "binary-tree-level-order",
        "Binary Tree Level Order Traversal",
        "Medium",
        68.7,
        ["Tree", "BFS"],
        "Given level-order tree values ('null' for missing), return each level's values as space-separated lines.",
        [{"input": "3 9 20 null null 15 7", "expected": "3\n9 20\n15 7"}],
        [{"input": "1", "expected": "1"}],
    ),
    _p(
        "binary-tree-right-side-view",
        "Binary Tree Right Side View",
        "Medium",
        64.1,
        ["Tree", "BFS"],
        "Given level-order tree values ('null' for missing), return values visible from the right side top-to-bottom.",
        [{"input": "1 2 3 null 5 null 4", "expected": "1 3 4"}, {"input": "1 null 3", "expected": "1 3"}],
        [{"input": "1 2", "expected": "1 2"}],
    ),
    _p(
        "validate-bst",
        "Validate Binary Search Tree",
        "Medium",
        33.6,
        ["Tree", "BST", "DFS"],
        "Given level-order tree values ('null' for missing), return 'true' if it is a valid BST, else 'false'.",
        [{"input": "2 1 3", "expected": "true"}, {"input": "5 1 4 null null 3 6", "expected": "false"}],
        [{"input": "5 4 6 null null 3 7", "expected": "false"}],
    ),
    _p(
        "kth-smallest-in-bst",
        "Kth Smallest Element in a BST",
        "Medium",
        73.8,
        ["Tree", "BST", "DFS"],
        "Line 1: BST level-order. Line 2: k. Return the kth smallest element (1-indexed).",
        [{"input": "3 1 4 null 2\n1", "expected": "1"}, {"input": "5 3 6 2 4 null null 1\n3", "expected": "3"}],
        [{"input": "2 1 3\n2", "expected": "2"}],
    ),
    _p(
        "construct-tree-preorder-inorder",
        "Construct Binary Tree from Preorder & Inorder",
        "Medium",
        64.9,
        ["Tree", "DFS", "Array"],
        "Line 1: preorder values. Line 2: inorder values. Return level-order traversal (trimmed of trailing nulls).",
        [{"input": "3 9 20 15 7\n9 3 15 20 7", "expected": "3 9 20 null null 15 7"}],
        [{"input": "-1\n-1", "expected": "-1"}],
    ),
    _p(
        "binary-tree-max-path-sum",
        "Binary Tree Maximum Path Sum",
        "Hard",
        40.6,
        ["Tree", "DFS", "DP"],
        "Given level-order tree values ('null' for missing), return the maximum path sum between any two nodes.",
        [{"input": "1 2 3", "expected": "6"}, {"input": "-10 9 20 null null 15 7", "expected": "42"}],
        [{"input": "-3", "expected": "-3"}],
    ),
    _p(
        "count-good-nodes-tree",
        "Count Good Nodes in Binary Tree",
        "Medium",
        73.2,
        ["Tree", "DFS"],
        "Given level-order tree values ('null' for missing), count nodes where no ancestor has a strictly greater value.",
        [{"input": "3 1 4 3 null 1 5", "expected": "4"}, {"input": "3 3 null 4 2", "expected": "3"}],
        [{"input": "1", "expected": "1"}],
    ),
    # --- Tries & Heap (8) ---
    _p(
        "implement-trie-ops",
        "Implement Trie (Prefix Tree)",
        "Medium",
        66.4,
        ["Trie", "Design"],
        "Execute newline ops ('insert w', 'search w', 'startsWith p'). Return comma-separated booleans ('true'/'false') for queries.",
        [{"input": "insert apple\nsearch apple\nsearch app\nstartsWith app\ninsert app\nsearch app", "expected": "true,false,true,true"}],
        [{"input": "insert hello\nstartsWith hel\nsearch hell", "expected": "true,false"}],
    ),
    _p(
        "k-closest-points-origin",
        "K Closest Points to Origin",
        "Medium",
        66.9,
        ["Heap", "Array", "Math"],
        "Line 1: k. Remaining lines: 'x y' coordinates. Return k closest points sorted by distance ascending ('x,y' per line).",
        [{"input": "1\n1 3\n-2 2", "expected": "-2,2"}, {"input": "2\n3 3\n5 -1\n-2 4", "expected": "3,3\n-2,4"}],
        [{"input": "1\n0 1\n1 0", "expected": "0,1"}],
    ),
    _p(
        "task-scheduler",
        "Task Scheduler",
        "Medium",
        60.4,
        ["Heap", "Greedy", "Array"],
        "Line 1: space-separated task letters. Line 2: cooldown n. Return minimum CPU intervals needed to finish all tasks.",
        [{"input": "A A A B B B\n2", "expected": "8"}, {"input": "A C A B D B\n1", "expected": "6"}],
        [{"input": "A A A B B B\n0", "expected": "6"}],
    ),
    _p(
        "find-median-data-stream",
        "Find Median from Data Stream",
        "Hard",
        52.4,
        ["Heap", "Design"],
        "Execute ops ('addNum X' or 'findMedian'). Return comma-separated medians formatted to 1 decimal place.",
        [{"input": "addNum 1\naddNum 2\nfindMedian\naddNum 3\nfindMedian", "expected": "1.5,2.0"}],
        [{"input": "addNum 5\nfindMedian\naddNum 15\naddNum 1\nfindMedian", "expected": "5.0,5.0"}],
    ),
    _p(
        "last-stone-weight",
        "Last Stone Weight",
        "Easy",
        65.4,
        ["Heap", "Array"],
        "Given space-separated stone weights, repeatedly smash the two heaviest; return remaining stone weight or 0.",
        [{"input": "2 7 4 1 8 1", "expected": "1"}, {"input": "1", "expected": "1"}],
        [{"input": "2 2", "expected": "0"}],
    ),
    _p(
        "top-k-frequent-words",
        "Top K Frequent Words",
        "Medium",
        58.5,
        ["Heap", "Hash Map", "String"],
        "Line 1: space-separated words. Line 2: k. Return top k frequent words (ties broken lexicographically) separated by spaces.",
        [{"input": "i love leetcode i love coding\n2", "expected": "i love"}],
        [{"input": "the day is sunny the the the sunny is is\n4", "expected": "the is sunny day"}],
    ),
    _p(
        "reorganize-string",
        "Reorganize String",
        "Medium",
        55.1,
        ["Heap", "Greedy", "String"],
        "Given string s, return 'possible' if characters can be rearranged so no two adjacent are equal, else 'impossible'.",
        [{"input": "aab", "expected": "possible"}, {"input": "aaab", "expected": "impossible"}],
        [{"input": "vvvlo", "expected": "possible"}],
    ),
    _p(
        "kth-largest-in-stream",
        "Kth Largest Element in a Stream",
        "Easy",
        59.3,
        ["Heap", "Design"],
        "Line 1: k. Line 2: initial numbers. Line 3: stream values to add one by one. Return comma-separated kth largest after each add.",
        [{"input": "3\n4 5 8 2\n3 5 10 9 4", "expected": "4,5,5,8,8"}],
        [{"input": "1\n\n-3 -2 -4 0 4", "expected": "-3,-2,-2,0,4"}],
    ),
    # --- Intervals & Greedy (8) ---
    _p(
        "merge-intervals",
        "Merge Intervals",
        "Medium",
        48.1,
        ["Intervals", "Array"],
        "Given 'start end' intervals per line, merge all overlapping intervals and return sorted 'start end' lines.",
        [{"input": "1 3\n2 6\n8 10\n15 18", "expected": "1 6\n8 10\n15 18"}, {"input": "1 4\n4 5", "expected": "1 5"}],
        [{"input": "1 4\n0 4", "expected": "0 4"}],
    ),
    _p(
        "insert-interval",
        "Insert Interval",
        "Medium",
        42.0,
        ["Intervals", "Array"],
        "Line 1: new interval 's e'. Remaining lines: sorted non-overlapping 's e' intervals. Return merged 's e' lines.",
        [{"input": "2 5\n1 3\n6 9", "expected": "1 5\n6 9"}],
        [{"input": "4 8\n1 2\n3 5\n6 7\n8 10\n12 16", "expected": "1 2\n3 10\n12 16"}],
    ),
    _p(
        "non-overlapping-intervals",
        "Non-overlapping Intervals",
        "Medium",
        54.0,
        ["Intervals", "Greedy"],
        "Given 'start end' intervals per line, return the minimum number of intervals to remove to make the rest non-overlapping.",
        [{"input": "1 2\n2 3\n3 4\n1 3", "expected": "1"}, {"input": "1 2\n1 2\n1 2", "expected": "2"}],
        [{"input": "1 2\n2 3", "expected": "0"}],
    ),
    _p(
        "meeting-rooms",
        "Meeting Rooms",
        "Easy",
        58.4,
        ["Intervals"],
        "Given 'start end' meeting intervals per line, return 'true' if a person can attend all meetings, else 'false'.",
        [{"input": "0 30\n5 10\n15 20", "expected": "false"}, {"input": "7 10\n2 4", "expected": "true"}],
        [{"input": "1 5\n5 8", "expected": "true"}],
    ),
    _p(
        "meeting-rooms-ii",
        "Meeting Rooms II",
        "Medium",
        51.6,
        ["Intervals", "Heap"],
        "Given 'start end' meeting intervals per line, return the minimum number of conference rooms required.",
        [{"input": "0 30\n5 10\n15 20", "expected": "2"}, {"input": "7 10\n2 4", "expected": "1"}],
        [{"input": "1 10\n2 7\n3 19\n8 12\n10 20\n11 30", "expected": "4"}],
    ),
    _p(
        "jump-game",
        "Jump Game",
        "Medium",
        38.9,
        ["Array", "Greedy", "DP"],
        "Given space-separated max jump lengths from each index, return 'true' if you can reach the last index, else 'false'.",
        [{"input": "2 3 1 1 4", "expected": "true"}, {"input": "3 2 1 0 4", "expected": "false"}],
        [{"input": "0", "expected": "true"}],
    ),
    _p(
        "jump-game-ii",
        "Jump Game II",
        "Medium",
        40.8,
        ["Array", "Greedy", "DP"],
        "Given space-separated max jump lengths, return the minimum number of jumps to reach the last index.",
        [{"input": "2 3 1 1 4", "expected": "2"}, {"input": "2 3 0 1 4", "expected": "2"}],
        [{"input": "1 1 1 1", "expected": "3"}],
    ),
    _p(
        "gas-station",
        "Gas Station",
        "Medium",
        45.7,
        ["Array", "Greedy"],
        "Line 1: gas array. Line 2: cost array. Return starting gas station index to complete the circuit once, or -1.",
        [{"input": "1 2 3 4 5\n3 4 5 1 2", "expected": "3"}, {"input": "2 3 4\n3 4 3", "expected": "-1"}],
        [{"input": "5 1 2 3 4\n4 4 1 5 1", "expected": "4"}],
    ),
    # --- Backtracking (8) ---
    _p(
        "subsets-count-and-list",
        "Subsets",
        "Medium",
        78.9,
        ["Array", "Backtracking"],
        "Given space-separated distinct integers, return the total count of power-set subsets.",
        [{"input": "1 2 3", "expected": "8"}, {"input": "0", "expected": "2"}],
        [{"input": "4 5 6 7", "expected": "16"}],
    ),
    _p(
        "combination-sum",
        "Combination Sum",
        "Medium",
        72.6,
        ["Array", "Backtracking"],
        "Line 1: distinct candidates. Line 2: target. Return the number of unique combinations that sum to target (reuse allowed).",
        [{"input": "2 3 6 7\n7", "expected": "2"}, {"input": "2 3 5\n8", "expected": "3"}],
        [{"input": "2\n1", "expected": "0"}],
    ),
    _p(
        "permutations-count",
        "Permutations",
        "Medium",
        79.1,
        ["Array", "Backtracking"],
        "Given space-separated distinct integers, return all permutations sorted lexicographically as space-separated lines.",
        [{"input": "1 2", "expected": "1 2\n2 1"}],
        [{"input": "1 2 3", "expected": "1 2 3\n1 3 2\n2 1 3\n2 3 1\n3 1 2\n3 2 1"}],
    ),
    _p(
        "generate-parentheses",
        "Generate Parentheses",
        "Medium",
        75.5,
        ["String", "Backtracking", "Stack"],
        "Given n pairs of parentheses, return all valid combinations sorted lexicographically, one per line.",
        [{"input": "2", "expected": "(())\n()()"}, {"input": "1", "expected": "()"}],
        [{"input": "3", "expected": "((()))\n(()())\n(())()\n()(())\n()()()"}],
    ),
    _p(
        "word-search-grid",
        "Word Search",
        "Medium",
        43.7,
        ["Matrix", "Backtracking", "DFS"],
        "Line 1: target word. Remaining lines: space-separated board letters. Return 'true' if word exists via adjacent cells, else 'false'.",
        [{"input": "ABCCED\nA B C E\nS F C S\nA D E E", "expected": "true"}],
        [{"input": "ABCB\nA B C E\nS F C S\nA D E E", "expected": "false"}],
    ),
    _p(
        "letter-combinations-phone",
        "Letter Combinations of a Phone Number",
        "Medium",
        61.7,
        ["String", "Backtracking"],
        "Given digits '2'-'9', return all possible letter combinations sorted lexicographically separated by spaces (or 'none').",
        [{"input": "23", "expected": "ad ae af bd be bf cd ce cf"}, {"input": "", "expected": "none"}],
        [{"input": "2", "expected": "a b c"}],
    ),
    _p(
        "palindrome-partitioning-count",
        "Palindrome Partitioning",
        "Medium",
        70.2,
        ["String", "Backtracking", "DP"],
        "Given string s, return the number of ways to partition s such that every substring is a palindrome.",
        [{"input": "aab", "expected": "2"}, {"input": "a", "expected": "1"}],
        [{"input": "aaa", "expected": "4"}],
    ),
    _p(
        "n-queens-count",
        "N-Queens",
        "Hard",
        69.8,
        ["Backtracking", "Matrix"],
        "Given integer n (1 <= n <= 9), return the number of distinct solutions to the n-queens puzzle.",
        [{"input": "4", "expected": "2"}, {"input": "1", "expected": "1"}],
        [{"input": "8", "expected": "92"}],
    ),
    # --- Graphs & Shortest Path (12) ---
    _p(
        "number-of-islands",
        "Number of Islands",
        "Medium",
        60.3,
        ["Graph", "BFS", "DFS", "Matrix"],
        "Given a grid of '1' (land) and '0' (water) rows (space-separated), return the number of islands.",
        [{"input": "1 1 1 1 0\n1 1 0 1 0\n1 1 0 0 0\n0 0 0 0 0", "expected": "1"}],
        [{"input": "1 1 0 0 0\n1 1 0 0 0\n0 0 1 0 0\n0 0 0 1 1", "expected": "3"}],
    ),
    _p(
        "max-area-of-island",
        "Max Area of Island",
        "Medium",
        72.5,
        ["Graph", "DFS", "BFS", "Matrix"],
        "Given a binary grid (space-separated 0/1 rows), return the maximum area of an island (or 0).",
        [{"input": "0 0 1 0 0\n0 1 1 1 0\n0 0 1 0 0", "expected": "5"}],
        [{"input": "0 0 0\n0 0 0", "expected": "0"}],
    ),
    _p(
        "rotting-oranges",
        "Rotting Oranges",
        "Medium",
        55.0,
        ["Graph", "BFS", "Matrix"],
        "Given grid rows (0=empty, 1=fresh, 2=rotten), return minimum minutes until no fresh orange remains, or -1.",
        [{"input": "2 1 1\n1 1 0\n0 1 1", "expected": "4"}, {"input": "2 1 1\n0 1 1\n1 0 1", "expected": "-1"}],
        [{"input": "0 2", "expected": "0"}],
    ),
    _p(
        "course-schedule",
        "Course Schedule",
        "Medium",
        47.6,
        ["Graph", "Topological Sort", "BFS"],
        "In Course Schedule I, all courses can be finished exactly when the prerequisites contain no cycle. Read the course count on line one and pairs a b (take b before a) on the remaining lines. Return 'true' if you can finish or 'false' otherwise.",
        [{"input": "2\n1 0", "expected": "true"}, {"input": "2\n1 0\n0 1", "expected": "false"}],
        [{"input": "4\n1 0\n2 1\n3 2", "expected": "true"}],
    ),
    _p(
        "course-schedule-ii",
        "Course Schedule II",
        "Medium",
        51.5,
        ["Graph", "Topological Sort", "BFS"],
        "Line 1: numCourses. Remaining lines: 'a b' (take b before a). Return valid topological order (smallest index first on ties) or 'impossible'.",
        [{"input": "2\n1 0", "expected": "0 1"}, {"input": "4\n1 0\n2 0\n3 1\n3 2", "expected": "0 1 2 3"}],
        [{"input": "2\n1 0\n0 1", "expected": "impossible"}],
    ),
    _p(
        "network-delay-time",
        "Network Delay Time (Dijkstra)",
        "Medium",
        55.3,
        ["Graph", "Heap", "Shortest Path"],
        "Line 1: 'n k' (nodes 1..n, start k). Remaining lines: 'u v w'. Return time for all nodes to receive signal, or -1.",
        [{"input": "4 2\n2 1 1\n2 3 1\n3 4 1", "expected": "2"}, {"input": "2 1\n1 2 1", "expected": "1"}],
        [{"input": "2 2\n1 2 1", "expected": "-1"}],
    ),
    _p(
        "word-ladder-length",
        "Word Ladder",
        "Hard",
        40.3,
        ["Graph", "BFS", "Hash Map"],
        "Line 1: beginWord. Line 2: endWord. Line 3: space-separated wordList. Return shortest transformation length, or 0.",
        [{"input": "hit\ncog\nhot dot dog lot log cog", "expected": "5"}],
        [{"input": "hit\ncog\nhot dot dog lot log", "expected": "0"}],
    ),
    _p(
        "surrounded-regions",
        "Surrounded Regions",
        "Medium",
        40.8,
        ["Graph", "DFS", "Matrix"],
        "Given space-separated 'X'/'O' grid rows, flip all 'O' regions not connected to the border into 'X' and return the grid.",
        [{"input": "X X X X\nX O O X\nX X O X\nX O X X", "expected": "X X X X\nX X X X\nX X X X\nX O X X"}],
        [{"input": "X", "expected": "X"}],
    ),
    _p(
        "number-of-connected-components",
        "Number of Connected Components",
        "Medium",
        63.4,
        ["Graph", "Union Find", "DFS"],
        "Line 1: n (nodes 0..n-1). Remaining lines: undirected edges 'u v'. Return count of connected components.",
        [{"input": "5\n0 1\n1 2\n3 4", "expected": "2"}],
        [{"input": "5\n0 1\n1 2\n2 3\n3 4", "expected": "1"}],
    ),
    _p(
        "graph-valid-tree",
        "Graph Valid Tree",
        "Medium",
        48.6,
        ["Graph", "Union Find", "DFS"],
        "Line 1: n (nodes 0..n-1). Remaining lines: undirected edges 'u v'. Return 'true' if edges form a valid tree, else 'false'.",
        [{"input": "5\n0 1\n0 2\n0 3\n1 4", "expected": "true"}],
        [{"input": "5\n0 1\n1 2\n2 3\n1 3\n1 4", "expected": "false"}],
    ),
    _p(
        "pacific-atlantic-water-flow",
        "Pacific Atlantic Water Flow",
        "Medium",
        56.2,
        ["Graph", "DFS", "BFS", "Matrix"],
        "Given space-separated height matrix rows, return count of cells that can flow to both Pacific (top/left) and Atlantic (bottom/right).",
        [{"input": "1 2 2 3 5\n3 2 3 4 4\n2 4 5 3 1\n6 7 1 4 5\n5 1 1 2 4", "expected": "7"}],
        [{"input": "1", "expected": "1"}],
    ),
    _p(
        "shortest-path-binary-matrix",
        "Shortest Path in Binary Matrix",
        "Medium",
        48.5,
        ["Graph", "BFS", "Matrix"],
        "Given n x n 0/1 grid (8-directional moves on 0s), return shortest clear path length from top-left to bottom-right, or -1.",
        [{"input": "0 1\n1 0", "expected": "2"}, {"input": "0 0 0\n1 1 0\n1 1 0", "expected": "4"}],
        [{"input": "1 0 0\n1 1 0\n1 1 0", "expected": "-1"}],
    ),
    # --- Dynamic Programming & Bit Manipulation (22 -> total 100!) ---
    _p(
        "house-robber",
        "House Robber",
        "Medium",
        51.5,
        ["DP", "Array"],
        "Given space-separated money in each house, return maximum amount you can rob without robbing adjacent houses.",
        [{"input": "1 2 3 1", "expected": "4"}, {"input": "2 7 9 3 1", "expected": "12"}],
        [{"input": "5", "expected": "5"}],
    ),
    _p(
        "house-robber-ii",
        "House Robber II (Circular)",
        "Medium",
        42.6,
        ["DP", "Array"],
        "Houses are arranged in a circle (first and last are adjacent). Return the maximum amount you can rob.",
        [{"input": "2 3 2", "expected": "3"}, {"input": "1 2 3 1", "expected": "4"}],
        [{"input": "1 2 3", "expected": "3"}],
    ),
    _p(
        "longest-palindromic-substring",
        "Longest Palindromic Substring",
        "Medium",
        34.6,
        ["String", "DP", "Two Pointers"],
        "Given string s, return the length of the longest palindromic substring.",
        [{"input": "babad", "expected": "3"}, {"input": "cbbd", "expected": "2"}],
        [{"input": "racecar", "expected": "7"}],
    ),
    _p(
        "palindromic-substrings-count",
        "Palindromic Substrings",
        "Medium",
        70.6,
        ["String", "DP"],
        "Given string s, return how many substrings of s are palindromes.",
        [{"input": "abc", "expected": "3"}, {"input": "aaa", "expected": "6"}],
        [{"input": "aba", "expected": "4"}],
    ),
    _p(
        "decode-ways",
        "Decode Ways",
        "Medium",
        35.5,
        ["String", "DP"],
        "Given digit string s ('A'=1..'Z'=26), return the total number of ways to decode it.",
        [{"input": "12", "expected": "2"}, {"input": "226", "expected": "3"}],
        [{"input": "06", "expected": "0"}],
    ),
    _p(
        "max-product-subarray",
        "Maximum Product Subarray",
        "Medium",
        35.2,
        ["Array", "DP"],
        "Given space-separated integers, find the contiguous subarray with the largest product and return its product.",
        [{"input": "2 3 -2 4", "expected": "6"}, {"input": "-2 0 -1", "expected": "0"}],
        [{"input": "-2 3 -4", "expected": "24"}],
    ),
    _p(
        "word-break",
        "Word Break",
        "Medium",
        47.3,
        ["String", "DP", "Hash Map"],
        "Line 1: string s. Line 2: space-separated dictionary words. Return 'true' if s can be segmented into dictionary words, else 'false'.",
        [{"input": "leetcode\nleet code", "expected": "true"}, {"input": "catsandog\ncats dog sand and cat", "expected": "false"}],
        [{"input": "applepenapple\napple pen", "expected": "true"}],
    ),
    _p(
        "longest-increasing-subsequence",
        "Longest Increasing Subsequence",
        "Medium",
        56.3,
        ["Array", "DP", "Binary Search"],
        "Given space-separated integers, return the length of the longest strictly increasing subsequence.",
        [{"input": "10 9 2 5 3 7 101 18", "expected": "4"}, {"input": "0 1 0 3 2 3", "expected": "4"}],
        [{"input": "7 7 7 7", "expected": "1"}],
    ),
    _p(
        "partition-equal-subset-sum",
        "Partition Equal Subset Sum",
        "Medium",
        46.7,
        ["Array", "DP"],
        "Can you split the given positive integers into two groups with equal sums? If one subset reaches half the total, the remaining numbers must make the other half. Return 'true' if this is possible and 'false' otherwise.",
        [{"input": "1 5 11 5", "expected": "true"}, {"input": "1 2 3 5", "expected": "false"}],
        [{"input": "2 2 1 1", "expected": "true"}],
    ),
    _p(
        "unique-paths",
        "Unique Paths",
        "Medium",
        64.9,
        ["Math", "DP", "Matrix"],
        "Given 'm n' grid dimensions, return the number of unique paths from top-left to bottom-right moving only right or down.",
        [{"input": "3 7", "expected": "28"}, {"input": "3 2", "expected": "3"}],
        [{"input": "1 1", "expected": "1"}],
    ),
    _p(
        "min-path-sum",
        "Minimum Path Sum",
        "Medium",
        64.9,
        ["Matrix", "DP"],
        "Given grid rows of non-negative integers, return the minimum path sum from top-left to bottom-right moving right or down.",
        [{"input": "1 3 1\n1 5 1\n4 2 1", "expected": "7"}],
        [{"input": "1 2 3\n4 5 6", "expected": "12"}],
    ),
    _p(
        "longest-common-subsequence",
        "Longest Common Subsequence",
        "Medium",
        57.8,
        ["String", "DP"],
        "Line 1: text1. Line 2: text2. Return the length of their longest common subsequence.",
        [{"input": "abcde\nace", "expected": "3"}, {"input": "abc\ndef", "expected": "0"}],
        [{"input": "abc\nabc", "expected": "3"}],
    ),
    _p(
        "edit-distance",
        "Edit Distance (Levenshtein)",
        "Medium",
        57.3,
        ["String", "DP"],
        "Line 1: word1. Line 2: word2. Return minimum insert, delete, or replace operations to convert word1 to word2.",
        [{"input": "horse\nros", "expected": "3"}, {"input": "intention\nexecution", "expected": "5"}],
        [{"input": "abc\nabc", "expected": "0"}],
    ),
    _p(
        "coin-change-ii",
        "Coin Change II (Combinations)",
        "Medium",
        64.1,
        ["Array", "DP"],
        "Line 1: amount. Line 2: space-separated coin denominations. Return number of combinations that make up amount.",
        [{"input": "5\n1 2 5", "expected": "4"}, {"input": "3\n2", "expected": "0"}],
        [{"input": "10\n10", "expected": "1"}],
    ),
    _p(
        "target-sum-ways",
        "Target Sum",
        "Medium",
        47.5,
        ["Array", "DP", "Backtracking"],
        "Line 1: space-separated integers. Line 2: target. Return number of ways to assign + or - to reach target.",
        [{"input": "1 1 1 1 1\n3", "expected": "5"}, {"input": "1\n1", "expected": "1"}],
        [{"input": "1 0\n1", "expected": "2"}],
    ),
    _p(
        "interleaving-string",
        "Interleaving String",
        "Medium",
        40.4,
        ["String", "DP"],
        "Line 1: s1. Line 2: s2. Line 3: s3. Return 'true' if s3 is formed by interleaving s1 and s2, else 'false'.",
        [{"input": "aabcc\ndbbca\naadbbcbcac", "expected": "true"}],
        [{"input": "aabcc\ndbbca\naadbbbaccc", "expected": "false"}],
    ),
    _p(
        "distinct-subsequences",
        "Distinct Subsequences",
        "Hard",
        48.0,
        ["String", "DP"],
        "Read source s on the first line and target t on the second. Count the ways to form t by choosing increasing indices in s. Different index choices count separately even when the letters are identical.",
        [{"input": "rabbbit\nrabbit", "expected": "3"}, {"input": "babgbag\nbag", "expected": "5"}],
        [{"input": "aaa\naa", "expected": "3"}],
    ),
    _p(
        "single-number",
        "Single Number",
        "Easy",
        74.2,
        ["Array", "Bit Manipulation"],
        "Given space-separated integers where every element appears twice except one, find that single one in O(1) space.",
        [{"input": "2 2 1", "expected": "1"}, {"input": "4 1 2 1 2", "expected": "4"}],
        [{"input": "1", "expected": "1"}],
    ),
    _p(
        "number-of-1-bits",
        "Number of 1 Bits (Hamming Weight)",
        "Easy",
        72.6,
        ["Bit Manipulation"],
        "Given a positive integer n, return the number of set bits (1s) in its binary representation.",
        [{"input": "11", "expected": "3"}, {"input": "128", "expected": "1"}],
        [{"input": "2147483645", "expected": "30"}],
    ),
    _p(
        "counting-bits",
        "Counting Bits",
        "Easy",
        78.8,
        ["DP", "Bit Manipulation"],
        "Given integer n, return space-separated count of 1s in binary for every number from 0 to n.",
        [{"input": "2", "expected": "0 1 1"}, {"input": "5", "expected": "0 1 1 2 1 2"}],
        [{"input": "0", "expected": "0"}],
    ),
    _p(
        "reverse-bits",
        "Reverse Bits (32-bit)",
        "Easy",
        60.5,
        ["Bit Manipulation"],
        "Given a 32-bit unsigned integer n, reverse its 32 bits and return the resulting unsigned integer.",
        [{"input": "43261596", "expected": "964176192"}],
        [{"input": "4294967293", "expected": "3221225471"}],
    ),
    _p(
        "spiral-matrix",
        "Spiral Matrix",
        "Medium",
        51.4,
        ["Matrix", "Array", "Simulation"],
        "Given space-separated matrix rows, return all elements in spiral order separated by spaces.",
        [{"input": "1 2 3\n4 5 6\n7 8 9", "expected": "1 2 3 6 9 8 7 4 5"}],
        [{"input": "1 2 3 4\n5 6 7 8\n9 10 11 12", "expected": "1 2 3 4 8 12 11 10 9 5 6 7"}],
    ),
    _p(
        "minimum-add-to-make-parentheses-valid",
        "Minimum Add to Make Parentheses Valid",
        "Medium",
        0.0,
        ["String", "Stack", "Greedy"],
        "Given a string of round parentheses, return the minimum number of individual parentheses to insert anywhere so every opening parenthesis has a closing partner in the correct order.",
        [{"input": "())", "expected": "1"}, {"input": ")((", "expected": "3"}],
        [{"input": "(())()", "expected": "0"}, {"input": ")))", "expected": "3"},
         {"input": "))((", "expected": "4"}, {"input": "(()", "expected": "1"}],
        ["1 <= length <= 100000", "Each character is ( or )."],
    ),
    _p(
        "minimum-remove-to-make-valid-parentheses",
        "Minimum Remove to Make Valid Parentheses",
        "Medium",
        0.0,
        ["String", "Stack"],
        "Remove the fewest parentheses to make the string valid. Return the resulting string, keeping every letter in order. For a unique answer, scan left to right and pair each closing parenthesis with the most recent unmatched opening parenthesis. Delete all unpaired parentheses.",
        [{"input": "a)b(c)d", "expected": "ab(c)d"}, {"input": "(a(b)c", "expected": "a(b)c"}],
        [{"input": "a(b)c", "expected": "a(b)c"}, {"input": "))a((", "expected": "a"},
         {"input": "a((b)c)d)e(", "expected": "a((b)c)de"}, {"input": "abc", "expected": "abc"}],
        ["1 <= length <= 100000", "Lowercase English letters and round parentheses only, with at least one letter."],
    ),
]


def _starters(py: str, js: str, java: str, cpp: str) -> dict[str, str]:
    return {"python": py, "javascript": js, "java": java, "cpp": cpp}


_LEETCODE_OVERRIDES: dict[str, dict[str, Any]] = {
    "contains-duplicate": {
        "constraints": ["1 <= nums.length <= 10^5"],
        "description": "Given an integer array `nums`, return `true` if any value appears **at least twice** in the array, and return `false` if every element is *distinct*.",
        "examples": [
            {"input": "1 2 3 1", "output": "true", "display_input": "nums = [1,2,3,1]", "display_output": "true", "explanation": "The element `1` occurs at indices `0` and `3`."},
            {"input": "1 2 3 4", "output": "false", "display_input": "nums = [1,2,3,4]", "display_output": "false", "explanation": "All elements are distinct."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def containsDuplicate(self, nums: list[int]) -> bool:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {boolean}\n */\nvar containsDuplicate = function(nums) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public boolean containsDuplicate(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool containsDuplicate(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "top-k-frequent-elements": {
        "constraints": ["1 <= nums.length <= 10^5", "1 <= k <= number of unique elements in nums."],
        "description": "Given an integer array `nums` and an integer `k`, return the `k` **most frequent** elements sorted descending by frequency (ties ascending).",
        "examples": [
            {"input": "1 1 1 2 2 3\n2", "output": "1 2", "display_input": "nums = [1,1,1,2,2,3], k = 2", "display_output": "[1,2]", "explanation": "`1` appears `3` times and `2` appears `2` times."},
            {"input": "1\n1", "output": "1", "display_input": "nums = [1], k = 1", "display_output": "[1]", "explanation": "Only `1` exists in the array."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def topKFrequent(self, nums: list[int], k: int) -> list[int]:\n        \n",
            "/**\n * @param {number[]} nums\n * @param {number} k\n * @return {number[]}\n */\nvar topKFrequent = function(nums, k) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int[] topKFrequent(int[] nums, int k) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> topKFrequent(vector<int>& nums, int k) {\n        \n    }\n};\n",
        ),
    },
    "longest-consecutive-sequence": {
        "constraints": ["0 <= nums.length <= 10^5"],
        "follow_up": "Can you solve this in `O(n)` time?",
        "description": "Given an unsorted array of integers `nums`, return the length of the **longest consecutive elements sequence**.\n\nYou must write an algorithm that runs in `O(n)` time.",
        "examples": [
            {"input": "100 4 200 1 3 2", "output": "4", "display_input": "nums = [100,4,200,1,3,2]", "display_output": "4", "explanation": "The longest consecutive sequence is `[1, 2, 3, 4]`, length `4`."},
            {"input": "0 3 7 2 5 8 4 6 0 1", "output": "9", "display_input": "nums = [0,3,7,2,5,8,4,6,0,1]", "display_output": "9", "explanation": "The sequence `0..8` has length `9`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def longestConsecutive(self, nums: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar longestConsecutive = function(nums) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int longestConsecutive(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int longestConsecutive(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "subarray-sum-equals-k": {
        "constraints": ["1 <= nums.length <= 2 * 10^4"],
        "description": "Given an array of integers `nums` and an integer `k`, return the total number of *continuous subarrays* whose sum equals `k`.",
        "examples": [
            {"input": "1 1 1\n2", "output": "2", "display_input": "nums = [1,1,1], k = 2", "display_output": "2", "explanation": "Both `[1,1]` at indices `0..1` and `1..2` sum to `2`."},
            {"input": "1 2 3\n3", "output": "2", "display_input": "nums = [1,2,3], k = 3", "display_output": "2", "explanation": "Both `[1,2]` and `[3]` sum to `3`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def subarraySum(self, nums: list[int], k: int) -> int:\n        \n",
            "/**\n * @param {number[]} nums\n * @param {number} k\n * @return {number}\n */\nvar subarraySum = function(nums, k) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int subarraySum(int[] nums, int k) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int subarraySum(vector<int>& nums, int k) {\n        \n    }\n};\n",
        ),
    },
    "two-sum-ii-sorted": {
        "constraints": ["2 <= numbers.length <= 3 * 10^4", "numbers is sorted in non-decreasing order."],
        "description": "Given a **1-indexed** array of integers `numbers` sorted in non-decreasing order, find two numbers that add up to `target`.\n\nReturn their **1-based** indices `[index1, index2]`.",
        "examples": [
            {"input": "2 7 11 15\n9", "output": "1 2", "display_input": "numbers = [2,7,11,15], target = 9", "display_output": "[1,2]", "explanation": "`2 + 7 = 9`, so return 1-based indices `[1, 2]`."},
            {"input": "2 3 4\n6", "output": "1 3", "display_input": "numbers = [2,3,4], target = 6", "display_output": "[1,3]", "explanation": "`2 + 4 = 6`, so return 1-based indices `[1, 3]`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def twoSumSorted(self, numbers: list[int], target: int) -> list[int]:\n        \n",
            "/**\n * @param {number[]} numbers\n * @param {number} target\n * @return {number[]}\n */\nvar twoSumSorted = function(numbers, target) {\n    \n};\n",
            "class Solution {\n    public int[] twoSumSorted(int[] numbers, int target) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> twoSumSorted(vector<int>& numbers, int target) {\n        \n    }\n};\n",
        ),
    },
    "missing-number": {
        "constraints": ["1 <= nums.length <= 10^4", "All numbers in nums are unique."],
        "follow_up": "Could you implement this with `O(1)` extra space and `O(n)` time?",
        "description": "Given an array `nums` containing `n` distinct numbers in the range `[0, n]`, return the **only number** in the range that is *missing* from the array.",
        "examples": [
            {"input": "3 0 1", "output": "2", "display_input": "nums = [3,0,1]", "display_output": "2", "explanation": "`2` is missing from the range `[0, 3]`."},
            {"input": "0 1", "output": "2", "display_input": "nums = [0,1]", "display_output": "2", "explanation": "`2` is missing from the range `[0, 2]`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def missingNumber(self, nums: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar missingNumber = function(nums) {\n    \n};\n",
            "class Solution {\n    public int missingNumber(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int missingNumber(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "sort-colors": {
        "constraints": ["1 <= nums.length <= 300", "Each element is 0, 1, or 2."],
        "follow_up": "Can you solve this in one pass with `O(1)` extra space?",
        "description": "Given an array `nums` containing only `0`, `1`, and `2`, sort them in **non-decreasing order** and return the sorted array.",
        "examples": [
            {"input": "2 0 2 1 1 0", "output": "0 0 1 1 2 2", "display_input": "nums = [2,0,2,1,1,0]", "display_output": "[0,0,1,1,2,2]", "explanation": "Grouping all `0`s, then `1`s, then `2`s yields `[0,0,1,1,2,2]`."},
            {"input": "2 0 1", "output": "0 1 2", "display_input": "nums = [2,0,1]", "display_output": "[0,1,2]", "explanation": "Sorted order is `[0,1,2]`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def sortColors(self, nums: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number[]}\n */\nvar sortColors = function(nums) {\n    \n};\n",
            "class Solution {\n    public int[] sortColors(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> sortColors(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "rotate-array": {
        "constraints": ["1 <= nums.length <= 10^5", "0 <= k <= 10^5"],
        "follow_up": "Can you solve it in `O(1)` extra space using three reversals?",
        "description": "Given an integer array `nums`, rotate the array to the **right** by `k` steps (where `k` is non-negative), and return the rotated array.",
        "examples": [
            {"input": "1 2 3 4 5 6 7\n3", "output": "5 6 7 1 2 3 4", "display_input": "nums = [1,2,3,4,5,6,7], k = 3", "display_output": "[5,6,7,1,2,3,4]", "explanation": "Rotating right by `3` steps moves `[5,6,7]` to the front."},
            {"input": "-1 -100 3 99\n2", "output": "3 99 -1 -100", "display_input": "nums = [-1,-100,3,99], k = 2", "display_output": "[3,99,-1,-100]", "explanation": "Rotating right by `2` steps moves `[3,99]` to the front."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def rotateArray(self, nums: list[int], k: int) -> list[int]:\n        \n",
            "/**\n * @param {number[]} nums\n * @param {number} k\n * @return {number[]}\n */\nvar rotateArray = function(nums, k) {\n    \n};\n",
            "class Solution {\n    public int[] rotateArray(int[] nums, int k) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> rotateArray(vector<int>& nums, int k) {\n        \n    }\n};\n",
        ),
    },
    "next-permutation": {
        "constraints": ["1 <= nums.length <= 100", "0 <= nums[i] <= 100"],
        "description": "Given an integer array `nums`, return its **next lexicographically greater permutation**.\n\nIf such an arrangement is not possible, return the *lowest possible order* (sorted ascending).",
        "examples": [
            {"input": "1 2 3", "output": "1 3 2", "display_input": "nums = [1,2,3]", "display_output": "[1,3,2]", "explanation": "The next lexicographical permutation after `[1,2,3]` is `[1,3,2]`."},
            {"input": "3 2 1", "output": "1 2 3", "display_input": "nums = [3,2,1]", "display_output": "[1,2,3]", "explanation": "No greater permutation exists, so wrap to `[1,2,3]`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def nextPermutation(self, nums: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number[]}\n */\nvar nextPermutation = function(nums) {\n    \n};\n",
            "class Solution {\n    public int[] nextPermutation(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> nextPermutation(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "find-all-duplicates": {
        "constraints": ["1 <= nums.length <= 10^5", "1 <= nums[i] <= nums.length"],
        "follow_up": "Can you solve this in `O(n)` time and `O(1)` extra space?",
        "description": "Given an integer array `nums` where each integer appears **once** or **twice**, return an array of all the integers that appear *twice* in **ascending order** (empty array `[]` displays as `none`).",
        "examples": [
            {"input": "4 3 2 7 8 2 3 1", "output": "2 3", "display_input": "nums = [4,3,2,7,8,2,3,1]", "display_output": "[2,3]", "explanation": "`2` and `3` each appear twice."},
            {"input": "1 1 2", "output": "1", "display_input": "nums = [1,1,2]", "display_output": "[1]", "explanation": "Only `1` appears twice."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def findDuplicates(self, nums: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number[]}\n */\nvar findDuplicates = function(nums) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int[] findDuplicates(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> findDuplicates(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "container-with-most-water": {
        "constraints": ["2 <= height.length <= 10^5", "0 <= height[i] <= 10^4"],
        "description": "Given an integer array `height` of length `n`, find two lines that together with the x-axis form a container holding the **most water**.\n\nReturn the *maximum amount of water* a container can store.",
        "examples": [
            {"input": "1 8 6 2 5 4 8 3 7", "output": "49", "display_input": "height = [1,8,6,2,5,4,8,3,7]", "display_output": "49", "explanation": "Lines at indices `1` and `8` (`min(8, 7) × 7 = 49`) hold the most water."},
            {"input": "1 1", "output": "1", "display_input": "height = [1,1]", "display_output": "1", "explanation": "The single pair gives area `1 × 1 = 1`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def maxArea(self, height: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} height\n * @return {number}\n */\nvar maxArea = function(height) {\n    \n};\n",
            "class Solution {\n    public int maxArea(int[] height) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxArea(vector<int>& height) {\n        \n    }\n};\n",
        ),
    },
    "trapping-rain-water": {
        "constraints": ["1 <= height.length <= 2 * 10^4", "0 <= height[i] <= 10^5"],
        "description": "Given `n` non-negative integers representing an elevation map where the width of each bar is `1`, compute how much **water it can trap** after raining.",
        "examples": [
            {"input": "0 1 0 2 1 0 1 3 2 1 2 1", "output": "6", "display_input": "height = [0,1,0,2,1,0,1,3,2,1,2,1]", "display_output": "6", "explanation": "A total of `6` units of rainwater are trapped between the bars."},
            {"input": "4 2 0 3 2 5", "output": "9", "display_input": "height = [4,2,0,3,2,5]", "display_output": "9", "explanation": "Water trapped above bars `1..4` sums to `9`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def trap(self, height: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} height\n * @return {number}\n */\nvar trap = function(height) {\n    \n};\n",
            "class Solution {\n    public int trap(int[] height) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int trap(vector<int>& height) {\n        \n    }\n};\n",
        ),
    },
    "best-time-buy-sell-stock": {
        "constraints": ["1 <= prices.length <= 10^5", "0 <= prices[i] <= 10^4"],
        "description": "You are given an array `prices` where `prices[i]` is the price of a stock on day `i`.\n\nChoose **one day** to buy and a **different future day** to sell. Return the *maximum profit* (or `0` if none is possible).",
        "examples": [
            {"input": "7 1 5 3 6 4", "output": "5", "display_input": "prices = [7,1,5,3,6,4]", "display_output": "5", "explanation": "Buy on day `2` (`price = 1`) and sell on day `5` (`price = 6`), profit `6 - 1 = 5`."},
            {"input": "7 6 4 3 1", "output": "0", "display_input": "prices = [7,6,4,3,1]", "display_output": "0", "explanation": "Prices strictly decrease, so max profit is `0`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def maxProfit(self, prices: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} prices\n * @return {number}\n */\nvar maxProfit = function(prices) {\n    \n};\n",
            "class Solution {\n    public int maxProfit(int[] prices) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxProfit(vector<int>& prices) {\n        \n    }\n};\n",
        ),
    },
    "best-time-buy-sell-stock-ii": {
        "constraints": ["1 <= prices.length <= 3 * 10^4", "0 <= prices[i] <= 10^4"],
        "description": "You are given an integer array `prices` where `prices[i]` is the price on day `i`.\n\nYou may complete **multiple transactions** (holding at most one share at a time). Return the *maximum total profit*.",
        "examples": [
            {"input": "7 1 5 3 6 4", "output": "7", "display_input": "prices = [7,1,5,3,6,4]", "display_output": "7", "explanation": "Buy at `1`, sell at `5` (`+4`), then buy at `3`, sell at `6` (`+3`) for `7`."},
            {"input": "1 2 3 4 5", "output": "4", "display_input": "prices = [1,2,3,4,5]", "display_output": "4", "explanation": "Buy at `1` and sell at `5` for profit `4`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def maxProfitMulti(self, prices: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} prices\n * @return {number}\n */\nvar maxProfitMulti = function(prices) {\n    \n};\n",
            "class Solution {\n    public int maxProfitMulti(int[] prices) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxProfitMulti(vector<int>& prices) {\n        \n    }\n};\n",
        ),
    },
    "daily-temperatures": {
        "constraints": ["1 <= temperatures.length <= 10^5", "30 <= temperatures[i] <= 100"],
        "description": "Given an array of integers `temperatures` representing daily temperatures, return an array `answer` such that `answer[i]` is the number of days to wait for a **warmer temperature** (or `0` if none exists).",
        "examples": [
            {"input": "73 74 75 71 69 72 76 73", "output": "1 1 4 2 1 1 0 0", "display_input": "temperatures = [73,74,75,71,69,72,76,73]", "display_output": "[1,1,4,2,1,1,0,0]", "explanation": "Use a monotonic decreasing stack of indices for `O(n)` time."},
            {"input": "30 40 50 60", "output": "1 1 1 0", "display_input": "temperatures = [30,40,50,60]", "display_output": "[1,1,1,0]", "explanation": "Each day except the last warms up the very next day."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def dailyTemperatures(self, temperatures: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} temperatures\n * @return {number[]}\n */\nvar dailyTemperatures = function(temperatures) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int[] dailyTemperatures(int[] temperatures) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> dailyTemperatures(vector<int>& temperatures) {\n        \n    }\n};\n",
        ),
    },
    "search-rotated-sorted-array": {
        "constraints": ["1 <= nums.length <= 5000", "All values in nums are unique."],
        "follow_up": "Can you achieve `O(log n)` runtime complexity?",
        "description": "Given a **rotated sorted array** `nums` of distinct integers and an integer `target`, return the *index of `target`* if it exists, or `-1` otherwise.",
        "examples": [
            {"input": "4 5 6 7 0 1 2\n0", "output": "4", "display_input": "nums = [4,5,6,7,0,1,2], target = 0", "display_output": "4", "explanation": "`0` is located at index `4`."},
            {"input": "4 5 6 7 0 1 2\n3", "output": "-1", "display_input": "nums = [4,5,6,7,0,1,2], target = 3", "display_output": "-1", "explanation": "`3` does not exist in `nums`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def searchRotated(self, nums: list[int], target: int) -> int:\n        \n",
            "/**\n * @param {number[]} nums\n * @param {number} target\n * @return {number}\n */\nvar searchRotated = function(nums, target) {\n    \n};\n",
            "class Solution {\n    public int searchRotated(int[] nums, int target) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int searchRotated(vector<int>& nums, int target) {\n        \n    }\n};\n",
        ),
    },
    "find-min-rotated-sorted": {
        "constraints": ["1 <= nums.length <= 5000", "All values in nums are unique."],
        "follow_up": "Can you solve this in `O(log n)` time?",
        "description": "Suppose a sorted array `nums` of unique elements is rotated between `1` and `n` times.\n\nReturn the **minimum element** in `nums`.",
        "examples": [
            {"input": "3 4 5 1 2", "output": "1", "display_input": "nums = [3,4,5,1,2]", "display_output": "1", "explanation": "The minimum value is `1`."},
            {"input": "4 5 6 7 0 1 2", "output": "0", "display_input": "nums = [4,5,6,7,0,1,2]", "display_output": "0", "explanation": "The minimum value is `0`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def findMin(self, nums: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar findMin = function(nums) {\n    \n};\n",
            "class Solution {\n    public int findMin(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int findMin(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "sliding-window-maximum": {
        "constraints": ["1 <= k <= nums.length <= 10^5"],
        "description": "Given an integer array `nums` and a sliding window of size `k` moving left to right, return the **max value in each window**.",
        "examples": [
            {"input": "1 3 -1 -3 5 3 6 7\n3", "output": "3 3 5 5 6 7", "display_input": "nums = [1,3,-1,-3,5,3,6,7], k = 3", "display_output": "[3,3,5,5,6,7]", "explanation": "Window maxima across the `6` positions are `[3,3,5,5,6,7]`."},
            {"input": "1\n1", "output": "1", "display_input": "nums = [1], k = 1", "display_output": "[1]", "explanation": "Only one window exists containing `1`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def maxSlidingWindow(self, nums: list[int], k: int) -> list[int]:\n        \n",
            "/**\n * @param {number[]} nums\n * @param {number} k\n * @return {number[]}\n */\nvar maxSlidingWindow = function(nums, k) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int[] maxSlidingWindow(int[] nums, int k) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> maxSlidingWindow(vector<int>& nums, int k) {\n        \n    }\n};\n",
        ),
    },
    "largest-rectangle-histogram": {
        "constraints": ["1 <= heights.length <= 10^5", "0 <= heights[i] <= 10^4"],
        "description": "Given an array of integers `heights` representing histogram bar heights (each bar has width `1`), return the area of the **largest rectangle** in the histogram.",
        "examples": [
            {"input": "2 1 5 6 2 3", "output": "10", "display_input": "heights = [2,1,5,6,2,3]", "display_output": "10", "explanation": "Bars `5` and `6` form a `2 × 5 = 10` rectangle."},
            {"input": "2 4", "output": "4", "display_input": "heights = [2,4]", "display_output": "4", "explanation": "The bar of height `4` gives area `4`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def largestRectangleArea(self, heights: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} heights\n * @return {number}\n */\nvar largestRectangleArea = function(heights) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int largestRectangleArea(int[] heights) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int largestRectangleArea(vector<int>& heights) {\n        \n    }\n};\n",
        ),
    },
    "fruit-into-baskets": {
        "constraints": ["1 <= fruits.length <= 10^5", "0 <= fruits[i] < fruits.length"],
        "description": "Given an integer array `fruits` where `fruits[i]` is the type of fruit the `i`-th tree produces, return the **maximum number of fruits** you can pick in a contiguous subarray containing at most `2` distinct types.",
        "examples": [
            {"input": "1 2 1", "output": "3", "display_input": "fruits = [1,2,1]", "display_output": "3", "explanation": "We can pick from all `3` trees."},
            {"input": "0 1 2 2", "output": "3", "display_input": "fruits = [0,1,2,2]", "display_output": "3", "explanation": "We can pick `[1,2,2]`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def maxTotalFruits(self, fruits: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} fruits\n * @return {number}\n */\nvar maxTotalFruits = function(fruits) {\n    \n};\n",
            "class Solution {\n    public int maxTotalFruits(int[] fruits) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxTotalFruits(vector<int>& fruits) {\n        \n    }\n};\n",
        ),
    },
    "asteroid-collision": {
        "constraints": ["2 <= asteroids.length <= 10^4", "asteroids[i] != 0"],
        "description": "Given an array `asteroids` representing asteroids in a row (positive moves right, negative moves left), simulate collisions where the smaller absolute value explodes and equal sizes both explode.\n\nReturn the surviving asteroids in order (empty array `[]` displays as `none`).",
        "examples": [
            {"input": "5 10 -5", "output": "5 10", "display_input": "asteroids = [5,10,-5]", "display_output": "[5,10]", "explanation": "`10` and `-5` collide resulting in `10`. `5` and `10` never collide."},
            {"input": "8 -8", "output": "none", "display_input": "asteroids = [8,-8]", "display_output": "[]", "explanation": "Equal sizes destroy each other, displaying `none`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def asteroidCollision(self, asteroids: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} asteroids\n * @return {number[]}\n */\nvar asteroidCollision = function(asteroids) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int[] asteroidCollision(int[] asteroids) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> asteroidCollision(vector<int>& asteroids) {\n        \n    }\n};\n",
        ),
    },
    "find-peak-element": {
        "constraints": ["1 <= nums.length <= 1000", "nums[i] != nums[i + 1] for all valid i"],
        "follow_up": "Can you solve this in `O(log n)` time?",
        "description": "A **peak element** is an element strictly greater than its neighbors.\n\nGiven a 0-indexed integer array `nums`, find a peak element and return its *index*.",
        "examples": [
            {"input": "1 2 3 1", "output": "2", "display_input": "nums = [1,2,3,1]", "display_output": "2", "explanation": "`3` at index `2` is a peak element."},
            {"input": "1 2 1 3 5 6 4", "output": "5", "display_input": "nums = [1,2,1,3,5,6,4]", "display_output": "5", "explanation": "`6` at index `5` is a peak element."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def findPeakElement(self, nums: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar findPeakElement = function(nums) {\n    \n};\n",
            "class Solution {\n    public int findPeakElement(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int findPeakElement(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "find-duplicate-number": {
        "constraints": ["1 <= nums.length <= 10^5", "1 <= nums[i] <= n"],
        "follow_up": "Can you solve this using only `O(1)` extra space without modifying `nums`?",
        "description": "Given an array `nums` containing `n + 1` integers where each integer is in the range `[1, n]` inclusive, there is only **one repeated number**.\n\nReturn that *repeated number*.",
        "examples": [
            {"input": "1 3 4 2 2", "output": "2", "display_input": "nums = [1,3,4,2,2]", "display_output": "2", "explanation": "`2` appears twice."},
            {"input": "3 1 3 4 2", "output": "3", "display_input": "nums = [3,1,3,4,2]", "display_output": "3", "explanation": "`3` appears twice."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def findDuplicate(self, nums: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar findDuplicate = function(nums) {\n    \n};\n",
            "class Solution {\n    public int findDuplicate(int[] nums) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int findDuplicate(vector<int>& nums) {\n        \n    }\n};\n",
        ),
    },
    "reverse-linked-list": {
        "constraints": ["0 <= list.length <= 5000"],
        "follow_up": "A linked list can be reversed either iteratively or recursively. Could you implement both?",
        "description": "Given the node values of a singly linked list in order as `values`, **reverse** the list and return the reversed values.",
        "examples": [
            {"input": "1 2 3 4 5", "output": "5 4 3 2 1", "display_input": "values = [1,2,3,4,5]", "display_output": "[5,4,3,2,1]", "explanation": "Reversing `[1,2,3,4,5]` yields `[5,4,3,2,1]`."},
            {"input": "1 2", "output": "2 1", "display_input": "values = [1,2]", "display_output": "[2,1]", "explanation": "The two nodes swap order."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def reverseList(self, values: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} values\n * @return {number[]}\n */\nvar reverseList = function(values) {\n    \n};\n",
            "class Solution {\n    public int[] reverseList(int[] values) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> reverseList(vector<int>& values) {\n        \n    }\n};\n",
        ),
    },
    "palindrome-linked-list": {
        "constraints": ["1 <= list.length <= 10^5"],
        "follow_up": "Could you do it in `O(n)` time and `O(1)` space?",
        "description": "Given the node values of a singly linked list as `values`, return `true` if it is a **palindrome**, or `false` otherwise.",
        "examples": [
            {"input": "1 2 2 1", "output": "true", "display_input": "values = [1,2,2,1]", "display_output": "true", "explanation": "The list reads the same forwards and backwards."},
            {"input": "1 2", "output": "false", "display_input": "values = [1,2]", "display_output": "false", "explanation": "`[1,2]` is not a palindrome."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def isPalindromeList(self, values: list[int]) -> bool:\n        \n",
            "/**\n * @param {number[]} values\n * @return {boolean}\n */\nvar isPalindromeList = function(values) {\n    \n};\n",
            "class Solution {\n    public boolean isPalindromeList(int[] values) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isPalindromeList(vector<int>& values) {\n        \n    }\n};\n",
        ),
    },
    "swap-nodes-in-pairs": {
        "constraints": ["0 <= list.length <= 100"],
        "description": "Given a list of node values `values`, **swap every two adjacent elements** and return the resulting list.",
        "examples": [
            {"input": "1 2 3 4", "output": "2 1 4 3", "display_input": "values = [1,2,3,4]", "display_output": "[2,1,4,3]", "explanation": "Pairs `(1,2)` and `(3,4)` are swapped."},
            {"input": "1 2 3", "output": "2 1 3", "display_input": "values = [1,2,3]", "display_output": "[2,1,3]", "explanation": "The last node `3` stays in place."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def swapPairs(self, values: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} values\n * @return {number[]}\n */\nvar swapPairs = function(values) {\n    \n};\n",
            "class Solution {\n    public int[] swapPairs(int[] values) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> swapPairs(vector<int>& values) {\n        \n    }\n};\n",
        ),
    },
    "reorder-list": {
        "constraints": ["1 <= list.length <= 5 * 10^4"],
        "description": "Given a list `L0 → L1 → … → Ln-1 → Ln`, reorder it into **`L0 → Ln → L1 → Ln-1 → L2 → Ln-2 → …`** and return the reordered values.",
        "examples": [
            {"input": "1 2 3 4", "output": "1 4 2 3", "display_input": "values = [1,2,3,4]", "display_output": "[1,4,2,3]", "explanation": "Interleaves front and reversed back halves."},
            {"input": "1 2 3 4 5", "output": "1 5 2 4 3", "display_input": "values = [1,2,3,4,5]", "display_output": "[1,5,2,4,3]", "explanation": "Middle element `3` ends up last."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def reorderList(self, values: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} values\n * @return {number[]}\n */\nvar reorderList = function(values) {\n    \n};\n",
            "class Solution {\n    public int[] reorderList(int[] values) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> reorderList(vector<int>& values) {\n        \n    }\n};\n",
        ),
    },
    "koko-eating-bananas": {
        "constraints": ["1 <= piles.length <= 10^4", "piles.length <= h <= 10^9"],
        "description": "Koko has `piles` of bananas and `h` hours to eat them all at speed `k` bananas/hour (at most one pile per hour).\n\nReturn the **minimum integer `k`** such that she finishes all piles within `h` hours.",
        "examples": [
            {"input": "3 6 7 11\n8", "output": "4", "display_input": "piles = [3,6,7,11], h = 8", "display_output": "4", "explanation": "At speed `4`, hours taken are `1 + 2 + 2 + 3 = 8`."},
            {"input": "30 11 23 4 20\n5", "output": "30", "display_input": "piles = [30,11,23,4,20], h = 5", "display_output": "30", "explanation": "One pile must be eaten per hour, so speed must be `max(piles) = 30`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def minEatingSpeed(self, piles: list[int], h: int) -> int:\n        \n",
            "/**\n * @param {number[]} piles\n * @param {number} h\n * @return {number}\n */\nvar minEatingSpeed = function(piles, h) {\n    \n};\n",
            "class Solution {\n    public int minEatingSpeed(int[] piles, int h) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int minEatingSpeed(vector<int>& piles, int h) {\n        \n    }\n};\n",
        ),
    },
    "ship-packages-within-d-days": {
        "constraints": ["1 <= days <= weights.length <= 5 * 10^4"],
        "description": "A conveyor belt has packages with `weights` that must be shipped in order within `days` days.\n\nReturn the **least weight capacity** of the ship to deliver all packages within `days` days.",
        "examples": [
            {"input": "1 2 3 4 5 6 7 8 9 10\n5", "output": "15", "display_input": "weights = [1,2,3,4,5,6,7,8,9,10], days = 5", "display_output": "15", "explanation": "Minimum capacity `15` splits cleanly into `5` daily shipments."},
            {"input": "3 2 2 4 1 4\n3", "output": "6", "display_input": "weights = [3,2,2,4,1,4], days = 3", "display_output": "6", "explanation": "Shipments `[3,2]`, `[2,4]`, `[1,4]` fit in capacity `6`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def shipWithinDays(self, weights: list[int], days: int) -> int:\n        \n",
            "/**\n * @param {number[]} weights\n * @param {number} days\n * @return {number}\n */\nvar shipWithinDays = function(weights, days) {\n    \n};\n",
            "class Solution {\n    public int shipWithinDays(int[] weights, int days) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int shipWithinDays(vector<int>& weights, int days) {\n        \n    }\n};\n",
        ),
    },
    "basic-calculator-ii": {
        "constraints": ["1 <= s.length <= 3 * 10^5", "s consists of integers and operators (+, -, *, /) separated by spaces."],
        "description": "Given a string `s` representing an arithmetic expression with non-negative integers, `+`, `-`, `*`, `/`, and spaces, evaluate it and return the integer result (**integer division truncates toward zero**).",
        "examples": [
            {"input": "3+2*2", "output": "7", "display_input": 's = "3+2*2"', "display_output": "7", "explanation": "Multiplication runs before addition: `3 + 4 = 7`."},
            {"input": " 3/2 ", "output": "1", "display_input": 's = " 3/2 "', "display_output": "1", "explanation": "Integer division truncates `1.5` to `1`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def calculate(self, s: str) -> int:\n        \n",
            "/**\n * @param {string} s\n * @return {number}\n */\nvar calculate = function(s) {\n    \n};\n",
            "class Solution {\n    public int calculate(String s) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int calculate(string s) {\n        \n    }\n};\n",
        ),
    },
    "decode-string": {
        "constraints": ["1 <= s.length <= 30", "s consists of lowercase letters, digits, and square brackets."],
        "description": "Given an encoded string `s` following the rule `k[encoded_string]` (where `encoded_string` repeats `k` times), return the **decoded string**.",
        "examples": [
            {"input": "3[a]2[bc]", "output": "aaabcbc", "display_input": 's = "3[a]2[bc]"', "display_output": '"aaabcbc"', "explanation": "`a` repeats `3` times and `bc` repeats `2` times."},
            {"input": "3[a2[c]]", "output": "accaccacc", "display_input": 's = "3[a2[c]]"', "display_output": '"accaccacc"', "explanation": "Nested brackets decode from inside out."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def decodeString(self, s: str) -> str:\n        \n",
            "/**\n * @param {string} s\n * @return {string}\n */\nvar decodeString = function(s) {\n    \n};\n",
            "class Solution {\n    public String decodeString(String s) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string decodeString(string s) {\n        \n    }\n};\n",
        ),
    },
    "permutation-in-string": {
        "constraints": ["1 <= s1.length, s2.length <= 10^4", "s1 and s2 consist of lowercase English letters."],
        "description": "Given two strings `s1` and `s2`, return `true` if `s2` contains a **permutation** of `s1`, or `false` otherwise.",
        "examples": [
            {"input": "ab\neidbaooo", "output": "true", "display_input": 's1 = "ab", s2 = "eidbaooo"', "display_output": "true", "explanation": "`s2` contains the permutation `\"ba\"` of `s1`."},
            {"input": "ab\neidboaoo", "output": "false", "display_input": 's1 = "ab", s2 = "eidboaoo"', "display_output": "false", "explanation": "No permutation of `\"ab\"` exists in `s2`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def checkInclusion(self, s1: str, s2: str) -> bool:\n        \n",
            "/**\n * @param {string} s1\n * @param {string} s2\n * @return {boolean}\n */\nvar checkInclusion = function(s1, s2) {\n    \n};\n",
            "class Solution {\n    public boolean checkInclusion(String s1, String s2) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool checkInclusion(string s1, string s2) {\n        \n    }\n};\n",
        ),
    },
    "minimum-window-substring": {
        "constraints": ["1 <= s.length, t.length <= 10^5", "s and t consist of uppercase and lowercase English letters."],
        "description": "Given two strings `s` and `t`, return the **minimum window substring** of `s` such that every character in `t` (including duplicates) is included in the window, or `\"\"` if none exists.",
        "examples": [
            {"input": "ADOBECODEBANC\nABC", "output": "BANC", "display_input": 's = "ADOBECODEBANC", t = "ABC"', "display_output": '"BANC"', "explanation": "The minimum window containing `A`, `B`, and `C` is `\"BANC\"`."},
            {"input": "a\na", "output": "a", "display_input": 's = "a", t = "a"', "display_output": '"a"', "explanation": "The entire string `s` is the minimum window."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def minWindow(self, s: str, t: str) -> str:\n        \n",
            "/**\n * @param {string} s\n * @param {string} t\n * @return {string}\n */\nvar minWindow = function(s, t) {\n    \n};\n",
            "class Solution {\n    public String minWindow(String s, String t) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string minWindow(string s, string t) {\n        \n    }\n};\n",
        ),
    },
    "longest-repeating-char-replacement": {
        "constraints": ["1 <= s.length <= 10^5", "0 <= k <= s.length"],
        "description": "You are given a string `s` of uppercase English letters and an integer `k`. You may replace at most `k` characters with any uppercase letter.\n\nReturn the length of the **longest substring** containing the same letter after at most `k` replacements.",
        "examples": [
            {"input": "ABAB\n2", "output": "4", "display_input": 's = "ABAB", k = 2', "display_output": "4", "explanation": "Replace the two `A`s with `B`s (or vice versa)."},
            {"input": "AABABBA\n1", "output": "4", "display_input": 's = "AABABBA", k = 1', "display_output": "4", "explanation": "Replace one `A` in `AABA` or `BABB` to get length `4`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def characterReplacement(self, s: str, k: int) -> int:\n        \n",
            "/**\n * @param {string} s\n * @param {number} k\n * @return {number}\n */\nvar characterReplacement = function(s, k) {\n    \n};\n",
            "class Solution {\n    public int characterReplacement(String s, int k) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int characterReplacement(string s, int k) {\n        \n    }\n};\n",
        ),
    },
    "eval-reverse-polish-notation": {
        "constraints": ["1 <= tokens.length <= 10^4", "Division between two integers truncates toward zero."],
        "description": "Evaluate an arithmetic expression in **Reverse Polish Notation** (`tokens`). Valid operators are `+`, `-`, `*`, and `/`.\n\nReturn the integer value of the expression.",
        "examples": [
            {"input": "2 1 + 3 *", "output": "9", "display_input": 'tokens = ["2","1","+","3","*"]', "display_output": "9", "explanation": "`((2 + 1) * 3) = 9`."},
            {"input": "4 13 5 / +", "output": "6", "display_input": 'tokens = ["4","13","5","/","+"]', "display_output": "6", "explanation": "`(4 + (13 / 5)) = 6`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def evalRPN(self, tokens: list[str]) -> int:\n        \n",
            "/**\n * @param {string[]} tokens\n * @return {number}\n */\nvar evalRPN = function(tokens) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int evalRPN(String[] tokens) {\n        \n    }\n}\n",
            "#include <string>\n#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int evalRPN(vector<string>& tokens) {\n        \n    }\n};\n",
        ),
    },
    "remove-nth-from-end": {
        "constraints": ["1 <= sz <= 30", "1 <= n <= sz"],
        "description": "Given the node values of a singly linked list as `values`, remove the **`n`-th node from the end** and return the remaining values (empty list `[]` displays as `empty`).",
        "examples": [
            {"input": "1 2 3 4 5\n2", "output": "1 2 3 5", "display_input": "values = [1,2,3,4,5], n = 2", "display_output": "[1,2,3,5]", "explanation": "Removing `4` (2nd from end) leaves `[1,2,3,5]`."},
            {"input": "1\n1", "output": "empty", "display_input": "values = [1], n = 1", "display_output": "[]", "explanation": "Removing the only node leaves an empty list (`empty`)."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def removeNthFromEnd(self, values: list[int], n: int) -> list[int]:\n        \n",
            "/**\n * @param {number[]} values\n * @param {number} n\n * @return {number[]}\n */\nvar removeNthFromEnd = function(values, n) {\n    \n};\n",
            "class Solution {\n    public int[] removeNthFromEnd(int[] values, int n) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> removeNthFromEnd(vector<int>& values, int n) {\n        \n    }\n};\n",
        ),
    },
    "add-two-numbers-lists": {
        "constraints": ["1 <= l1.length, l2.length <= 100", "0 <= digit <= 9"],
        "description": "You are given two non-empty arrays `l1` and `l2` representing non-negative integers stored in **reverse digit order**.\n\nAdd the two numbers and return the sum in the same reverse digit order.",
        "examples": [
            {"input": "2 4 3\n5 6 4", "output": "7 0 8", "display_input": "l1 = [2,4,3], l2 = [5,6,4]", "display_output": "[7,0,8]", "explanation": "`342 + 465 = 807`."},
            {"input": "0\n0", "output": "0", "display_input": "l1 = [0], l2 = [0]", "display_output": "[0]", "explanation": "`0 + 0 = 0`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def addTwoNumbers(self, l1: list[int], l2: list[int]) -> list[int]:\n        \n",
            "/**\n * @param {number[]} l1\n * @param {number[]} l2\n * @return {number[]}\n */\nvar addTwoNumbers = function(l1, l2) {\n    \n};\n",
            "class Solution {\n    public int[] addTwoNumbers(int[] l1, int[] l2) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> addTwoNumbers(vector<int>& l1, vector<int>& l2) {\n        \n    }\n};\n",
        ),
    },
    "median-two-sorted-arrays": {
        "constraints": ["0 <= m, n <= 1000", "1 <= m + n <= 2000"],
        "follow_up": "The overall runtime complexity should be `O(log (m+n))`.",
        "description": "Given two sorted arrays `nums1` and `nums2` of sizes `m` and `n`, return the **median** of the two sorted arrays (formatted to `1` decimal place).",
        "examples": [
            {"input": "1 3\n2", "output": "2.0", "display_input": "nums1 = [1,3], nums2 = [2]", "display_output": "2.0", "explanation": "Merged array is `[1,2,3]` and median is `2.0`."},
            {"input": "1 2\n3 4", "output": "2.5", "display_input": "nums1 = [1,2], nums2 = [3,4]", "display_output": "2.5", "explanation": "Merged array is `[1,2,3,4]` and median is `(2 + 3) / 2 = 2.5`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def findMedianSortedArrays(self, nums1: list[int], nums2: list[int]) -> float:\n        \n",
            "/**\n * @param {number[]} nums1\n * @param {number[]} nums2\n * @return {number}\n */\nvar findMedianSortedArrays = function(nums1, nums2) {\n    \n};\n",
            "class Solution {\n    public double findMedianSortedArrays(int[] nums1, int[] nums2) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    double findMedianSortedArrays(vector<int>& nums1, vector<int>& nums2) {\n        \n    }\n};\n",
        ),
    },
    "invert-binary-tree": {
        "constraints": ["0 <= nodes <= 100", "Input is space-separated level-order values (`null` for missing nodes)."],
        "description": "Given the level-order serialization `root` of a binary tree, **invert the tree** (swap every node's left and right children) and return its level-order representation.",
        "examples": [
            {"input": "4 2 7 1 3 6 9", "output": "4 7 2 9 6 3 1", "display_input": "root = [4,2,7,1,3,6,9]", "display_output": "[4,7,2,9,6,3,1]", "explanation": "Every subtree swaps left and right children."},
            {"input": "2 1 3", "output": "2 3 1", "display_input": "root = [2,1,3]", "display_output": "[2,3,1]", "explanation": "`1` and `3` swap positions."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def invertTree(self, root: str) -> str:\n        \n",
            "/**\n * @param {string} root\n * @return {string}\n */\nvar invertTree = function(root) {\n    \n};\n",
            "class Solution {\n    public String invertTree(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string invertTree(string root) {\n        \n    }\n};\n",
        ),
    },
    "max-depth-binary-tree": {
        "constraints": ["0 <= nodes <= 10^4", "Input is space-separated level-order values (`null` for missing nodes)."],
        "description": "Given the level-order serialization `root` of a binary tree, return its **maximum depth** (number of nodes along the longest path from root to farthest leaf).",
        "examples": [
            {"input": "3 9 20 null null 15 7", "output": "3", "display_input": "root = [3,9,20,null,null,15,7]", "display_output": "3", "explanation": "Longest path is `3 -> 20 -> 15` (or `7`) with `3` nodes."},
            {"input": "1 null 2", "output": "2", "display_input": "root = [1,null,2]", "display_output": "2", "explanation": "Depth is `2`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def maxDepth(self, root: str) -> int:\n        \n",
            "/**\n * @param {string} root\n * @return {number}\n */\nvar maxDepth = function(root) {\n    \n};\n",
            "class Solution {\n    public int maxDepth(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxDepth(string root) {\n        \n    }\n};\n",
        ),
    },
    "diameter-binary-tree": {
        "constraints": ["1 <= nodes <= 10^4", "Input is space-separated level-order values (`null` for missing nodes)."],
        "description": "Given the level-order serialization `root` of a binary tree, return the length of its **diameter** (number of *edges* on the longest path between any two nodes).",
        "examples": [
            {"input": "1 2 3 4 5", "output": "3", "display_input": "root = [1,2,3,4,5]", "display_output": "3", "explanation": "Longest path is `[4,2,1,3]` or `[5,2,1,3]` (`3` edges)."},
            {"input": "1 2", "output": "1", "display_input": "root = [1,2]", "display_output": "1", "explanation": "Single edge between `1` and `2`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def diameterOfBinaryTree(self, root: str) -> int:\n        \n",
            "/**\n * @param {string} root\n * @return {number}\n */\nvar diameterOfBinaryTree = function(root) {\n    \n};\n",
            "class Solution {\n    public int diameterOfBinaryTree(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int diameterOfBinaryTree(string root) {\n        \n    }\n};\n",
        ),
    },
    "balanced-binary-tree": {
        "constraints": ["0 <= nodes <= 5000", "Input is space-separated level-order values (`null` for missing nodes)."],
        "description": "Given the level-order serialization `root` of a binary tree, return `true` if it is **height-balanced** (left and right subtree heights differ by at most `1` for every node), or `false` otherwise.",
        "examples": [
            {"input": "3 9 20 null null 15 7", "output": "true", "display_input": "root = [3,9,20,null,null,15,7]", "display_output": "true", "explanation": "Every node satisfies the balance condition."},
            {"input": "1 2 2 3 3 null null 4 4", "output": "false", "display_input": "root = [1,2,2,3,3,null,null,4,4]", "display_output": "false", "explanation": "The root's left subtree is `2` levels taller than the right."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def isBalanced(self, root: str) -> bool:\n        \n",
            "/**\n * @param {string} root\n * @return {boolean}\n */\nvar isBalanced = function(root) {\n    \n};\n",
            "class Solution {\n    public boolean isBalanced(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isBalanced(string root) {\n        \n    }\n};\n",
        ),
    },
    "same-tree": {
        "constraints": ["0 <= nodes <= 100", "Each line is a space-separated level-order tree (`null` for missing nodes)."],
        "description": "Given two level-order serialized binary trees `p` and `q`, return `true` if they are **structurally identical** with the same node values, or `false` otherwise.",
        "examples": [
            {"input": "1 2 3\n1 2 3", "output": "true", "display_input": "p = [1,2,3], q = [1,2,3]", "display_output": "true", "explanation": "Both trees have identical structure and values."},
            {"input": "1 2\n1 null 2", "output": "false", "display_input": "p = [1,2], q = [1,null,2]", "display_output": "false", "explanation": "Node `2` is a left child in `p` and a right child in `q`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def isSameTree(self, p: str, q: str) -> bool:\n        \n",
            "/**\n * @param {string} p\n * @param {string} q\n * @return {boolean}\n */\nvar isSameTree = function(p, q) {\n    \n};\n",
            "class Solution {\n    public boolean isSameTree(String p, String q) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isSameTree(string p, string q) {\n        \n    }\n};\n",
        ),
    },
    "subtree-of-another-tree": {
        "constraints": ["1 <= root.nodes <= 2000", "1 <= subRoot.nodes <= 1000"],
        "description": "Given two level-order serialized binary trees `root` and `subRoot`, return `true` if there is a subtree of `root` identical to `subRoot`, or `false` otherwise.",
        "examples": [
            {"input": "3 4 5 1 2\n4 1 2", "output": "true", "display_input": "root = [3,4,5,1,2], subRoot = [4,1,2]", "display_output": "true", "explanation": "Subtree rooted at `4` matches `subRoot`."},
            {"input": "3 4 5 1 2 null null null null 0\n4 1 2", "output": "false", "display_input": "root = [3,4,5,1,2,null,null,null,null,0], subRoot = [4,1,2]", "display_output": "false", "explanation": "Node `2` has an extra child `0`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def isSubtree(self, root: str, subRoot: str) -> bool:\n        \n",
            "/**\n * @param {string} root\n * @param {string} subRoot\n * @return {boolean}\n */\nvar isSubtree = function(root, subRoot) {\n    \n};\n",
            "class Solution {\n    public boolean isSubtree(String root, String subRoot) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isSubtree(string root, string subRoot) {\n        \n    }\n};\n",
        ),
    },
    "binary-tree-level-order": {
        "constraints": ["0 <= nodes <= 2000", "Output one line per level with space-separated node values."],
        "description": "Given the level-order serialization `root` of a binary tree, return its **level-order traversal** (nodes grouped by depth, one line per level).",
        "examples": [
            {"input": "3 9 20 null null 15 7", "output": "3\n9 20\n15 7", "display_input": "root = [3,9,20,null,null,15,7]", "display_output": "[[3],[9,20],[15,7]]", "explanation": "Levels are `3`, `9 20`, and `15 7`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def levelOrder(self, root: str) -> str:\n        \n",
            "/**\n * @param {string} root\n * @return {string}\n */\nvar levelOrder = function(root) {\n    \n};\n",
            "class Solution {\n    public String levelOrder(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string levelOrder(string root) {\n        \n    }\n};\n",
        ),
    },
    "binary-tree-right-side-view": {
        "constraints": ["0 <= nodes <= 100", "Input is space-separated level-order values (`null` for missing nodes)."],
        "description": "Given the level-order serialization `root` of a binary tree, imagine standing on the **right side** of it and return the visible node values from top to bottom.",
        "examples": [
            {"input": "1 2 3 null 5 null 4", "output": "1 3 4", "display_input": "root = [1,2,3,null,5,null,4]", "display_output": "[1,3,4]", "explanation": "The rightmost nodes on each level are `1`, `3`, and `4`."},
            {"input": "1 null 3", "output": "1 3", "display_input": "root = [1,null,3]", "display_output": "[1,3]", "explanation": "Rightmost nodes are `1` and `3`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def rightSideView(self, root: str) -> str:\n        \n",
            "/**\n * @param {string} root\n * @return {string}\n */\nvar rightSideView = function(root) {\n    \n};\n",
            "class Solution {\n    public String rightSideView(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string rightSideView(string root) {\n        \n    }\n};\n",
        ),
    },
    "validate-bst": {
        "constraints": ["1 <= nodes <= 10^4", "Input is space-separated level-order values (`null` for missing nodes)."],
        "description": "Given the level-order serialization `root` of a binary tree, return `true` if it is a **valid Binary Search Tree (BST)**, or `false` otherwise.",
        "examples": [
            {"input": "2 1 3", "output": "true", "display_input": "root = [2,1,3]", "display_output": "true", "explanation": "`1 < 2 < 3` satisfies BST ordering."},
            {"input": "5 1 4 null null 3 6", "output": "false", "display_input": "root = [5,1,4,null,null,3,6]", "display_output": "false", "explanation": "Right child `4` is less than root `5`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def isValidBST(self, root: str) -> bool:\n        \n",
            "/**\n * @param {string} root\n * @return {boolean}\n */\nvar isValidBST = function(root) {\n    \n};\n",
            "class Solution {\n    public boolean isValidBST(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isValidBST(string root) {\n        \n    }\n};\n",
        ),
    },
    "binary-tree-max-path-sum": {
        "constraints": ["1 <= nodes <= 3 * 10^4", "-1000 <= node.val <= 1000"],
        "description": "A **path** in a binary tree is any sequence of nodes connected by edges (each node appears at most once).\n\nGiven the level-order serialization `root`, return the **maximum path sum** of any non-empty path.",
        "examples": [
            {"input": "1 2 3", "output": "6", "display_input": "root = [1,2,3]", "display_output": "6", "explanation": "Optimal path is `2 -> 1 -> 3` with sum `6`."},
            {"input": "-10 9 20 null null 15 7", "output": "42", "display_input": "root = [-10,9,20,null,null,15,7]", "display_output": "42", "explanation": "Optimal path is `15 -> 20 -> 7` with sum `42`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def maxPathSum(self, root: str) -> int:\n        \n",
            "/**\n * @param {string} root\n * @return {number}\n */\nvar maxPathSum = function(root) {\n    \n};\n",
            "class Solution {\n    public int maxPathSum(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxPathSum(string root) {\n        \n    }\n};\n",
        ),
    },
    "count-good-nodes-tree": {
        "constraints": ["1 <= nodes <= 10^5", "Input is space-separated level-order values (`null` for missing nodes)."],
        "description": "A node `X` in a binary tree is **good** if the path from the root to `X` contains no node with a value strictly greater than `X`.\n\nReturn the number of *good nodes*.",
        "examples": [
            {"input": "3 1 4 3 null 1 5", "output": "4", "display_input": "root = [3,1,4,3,null,1,5]", "display_output": "4", "explanation": "Good nodes are `3` (root), `4`, `3` (left leaf), and `5`."},
            {"input": "3 3 null 4 2", "output": "3", "display_input": "root = [3,3,null,4,2]", "display_output": "3", "explanation": "Node `2` is blocked by `3`."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def goodNodes(self, root: str) -> int:\n        \n",
            "/**\n * @param {string} root\n * @return {number}\n */\nvar goodNodes = function(root) {\n    \n};\n",
            "class Solution {\n    public int goodNodes(String root) {\n        \n    }\n}\n",
            "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int goodNodes(string root) {\n        \n    }\n};\n",
        ),
    },
    "last-stone-weight": {
        "constraints": ["1 <= stones.length <= 30", "1 <= stones[i] <= 1000"],
        "description": "Repeatedly smash the **two heaviest stones** `x <= y`: if `x == y`, both are destroyed; otherwise `y - x` remains.\n\nReturn the weight of the last remaining stone (or `0` if none remain).",
        "examples": [
            {"input": "2 7 4 1 8 1", "output": "1", "display_input": "stones = [2,7,4,1,8,1]", "display_output": "1", "explanation": "After smashing heaviest pairs, only stone `1` remains."},
            {"input": "1", "output": "1", "display_input": "stones = [1]", "display_output": "1", "explanation": "Only one stone exists."},
        ],
        "starter_codes": _starters(
            "class Solution:\n    def lastStoneWeight(self, stones: list[int]) -> int:\n        \n",
            "/**\n * @param {number[]} stones\n * @return {number}\n */\nvar lastStoneWeight = function(stones) {\n    \n};\n",
            "import java.util.*;\n\nclass Solution {\n    public int lastStoneWeight(int[] stones) {\n        \n    }\n}\n",
            "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int lastStoneWeight(vector<int>& stones) {\n        \n    }\n};\n",
        ),
    },
    'valid-sudoku-rows': {
            "description": "Determine whether a 9×9 Sudoku `board` (rows, columns, and 3×3 sub-boxes) is **valid** (ignoring `.` empty cells).",
            "examples": [
                    {
                            "input": "5 3 . . 7 . . . .\n6 . . 1 9 5 . . .\n. 9 8 . . . . 6 .\n8 . . . 6 . . . 3\n4 . . 8 . 3 . . 1\n7 . . . 2 . . . 6\n. 6 . . . . 2 8 .\n. . . 4 1 9 . . 5\n. . . . 8 . . 7 9",
                            "output": "true",
                            "display_input": "5 3 . . 7 . . . .\n6 . . 1 9 5 . . .\n. 9 8 . . . . 6 .\n8 . . . 6 . . . 3\n4 . . 8 . 3 . . 1\n7 . . . 2 . . . 6\n. 6 . . . . 2 8 .\n. . . 4 1 9 . . 5\n. . . . 8 . . 7 9",
                            "display_output": "true"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def isValidSudoku(self, board: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} board\n * @return {boolean}\n */\nvar isValidSudoku = function(board) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean isValidSudoku(String board) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isValidSudoku(string board) {\n        \n    }\n};\n"
            }
    },
    'encode-decode-strings': {
            "description": "Encode a newline-separated list of strings `strs` into a single length-prefixed string using `<length>#<word>` chunks.",
            "examples": [
                    {
                            "input": "lint\ncode\nlove\nyou",
                            "output": "4#lint4#code4#love3#you",
                            "display_input": "lint\ncode\nlove\nyou",
                            "display_output": "4#lint4#code4#love3#you"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def encodeStrings(self, strs: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} strs\n * @return {string}\n */\nvar encodeStrings = function(strs) {\n    \n};\n",
                    "java": "class Solution {\n    public String encodeStrings(String strs) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string encodeStrings(string strs) {\n        \n    }\n};\n"
            }
    },
    'three-sum': {
            "description": "Given space-separated integers `nums`, return all unique triplets summing to `0` (one sorted triplet per line, or `none`).",
            "examples": [
                    {
                            "input": "-1 0 1 2 -1 -4",
                            "output": "-1 -1 2\n-1 0 1",
                            "display_input": "-1 0 1 2 -1 -4",
                            "display_output": "-1 -1 2\n-1 0 1"
                    },
                    {
                            "input": "0 1 1",
                            "output": "none",
                            "display_input": "0 1 1",
                            "display_output": "none"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def threeSum(self, nums: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} nums\n * @return {string}\n */\nvar threeSum = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public String threeSum(String nums) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string threeSum(string nums) {\n        \n    }\n};\n"
            }
    },
    'min-stack-ops': {
            "description": "Simulate a **Min Stack** supporting `push x`, `pop`, `top`, and `getMin` in `O(1)` time, returning query outputs comma-separated.",
            "examples": [
                    {
                            "input": "push -2\npush 0\npush -3\ngetMin\npop\ntop\ngetMin",
                            "output": "-3,0,-2",
                            "display_input": "push -2\npush 0\npush -3\ngetMin\npop\ntop\ngetMin",
                            "display_output": "-3,0,-2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def minStackOps(self, ops: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} ops\n * @return {string}\n */\nvar minStackOps = function(ops) {\n    \n};\n",
                    "java": "class Solution {\n    public String minStackOps(String ops) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string minStackOps(string ops) {\n        \n    }\n};\n"
            }
    },
    'car-fleet': {
            "description": "Given target distance on line 1, car positions on line 2, and speeds on line 3, return the number of **car fleets** arriving at the destination.",
            "examples": [
                    {
                            "input": "12\n10 8 0 5 3\n2 4 1 1 3",
                            "output": "3",
                            "display_input": "12\n10 8 0 5 3\n2 4 1 1 3",
                            "display_output": "3"
                    },
                    {
                            "input": "10\n3\n3",
                            "output": "1",
                            "display_input": "10\n3\n3",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def carFleet(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar carFleet = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int carFleet(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int carFleet(string data) {\n        \n    }\n};\n"
            }
    },
    'search-2d-matrix': {
            "description": "Given `target` on line 1 and a row-sorted 2D matrix on the following lines, return `true` if `target` exists in the matrix.",
            "examples": [
                    {
                            "input": "3\n1 3 5 7\n10 11 16 20\n23 30 34 60",
                            "output": "true",
                            "display_input": "3\n1 3 5 7\n10 11 16 20\n23 30 34 60",
                            "display_output": "true"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def searchMatrix(self, data: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {boolean}\n */\nvar searchMatrix = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean searchMatrix(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool searchMatrix(string data) {\n        \n    }\n};\n"
            }
    },
    'time-based-kv-store': {
            "description": "Simulate a **Time Based Key-Value Store** supporting `set key value timestamp` and `get key timestamp`, returning `get` outputs comma-separated.",
            "examples": [
                    {
                            "input": "set foo bar 1\nget foo 1\nget foo 3\nset foo bar2 4\nget foo 4\nget foo 5",
                            "output": "bar,bar,bar2,bar2",
                            "display_input": "set foo bar 1\nget foo 1\nget foo 3\nset foo bar2 4\nget foo 4\nget foo 5",
                            "display_output": "bar,bar,bar2,bar2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def timeMapOps(self, ops: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} ops\n * @return {string}\n */\nvar timeMapOps = function(ops) {\n    \n};\n",
                    "java": "class Solution {\n    public String timeMapOps(String ops) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string timeMapOps(string ops) {\n        \n    }\n};\n"
            }
    },
    'merge-k-sorted-lists': {
            "description": "Given multiple sorted lists (one space-separated list per line), **merge all k lists** into one sorted space-separated line.",
            "examples": [
                    {
                            "input": "1 4 5\n1 3 4\n2 6",
                            "output": "1 1 2 3 4 4 5 6",
                            "display_input": "1 4 5\n1 3 4\n2 6",
                            "display_output": "1 1 2 3 4 4 5 6"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def mergeKLists(self, lists: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} lists\n * @return {string}\n */\nvar mergeKLists = function(lists) {\n    \n};\n",
                    "java": "class Solution {\n    public String mergeKLists(String lists) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string mergeKLists(string lists) {\n        \n    }\n};\n"
            }
    },
    'lca-of-bst': {
            "description": "Given a level-order BST on line 1 and two node values `p q` on line 2, return the value of their **lowest common ancestor**.",
            "examples": [
                    {
                            "input": "6 2 8 0 4 7 9 null null 3 5\n2 8",
                            "output": "6",
                            "display_input": "6 2 8 0 4 7 9 null null 3 5\n2 8",
                            "display_output": "6"
                    },
                    {
                            "input": "6 2 8 0 4 7 9 null null 3 5\n2 4",
                            "output": "2",
                            "display_input": "6 2 8 0 4 7 9 null null 3 5\n2 4",
                            "display_output": "2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def lowestCommonAncestor(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar lowestCommonAncestor = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int lowestCommonAncestor(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int lowestCommonAncestor(string data) {\n        \n    }\n};\n"
            }
    },
    'kth-smallest-in-bst': {
            "description": "Given a level-order BST on line 1 and integer `k` on line 2, return the **`k`-th smallest** value (1-indexed).",
            "examples": [
                    {
                            "input": "3 1 4 null 2\n1",
                            "output": "1",
                            "display_input": "3 1 4 null 2\n1",
                            "display_output": "1"
                    },
                    {
                            "input": "5 3 6 2 4 null null 1\n3",
                            "output": "3",
                            "display_input": "5 3 6 2 4 null null 1\n3",
                            "display_output": "3"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def kthSmallest(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar kthSmallest = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int kthSmallest(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int kthSmallest(string data) {\n        \n    }\n};\n"
            }
    },
    'construct-tree-preorder-inorder': {
            "description": "Given `preorder` traversal on line 1 and `inorder` traversal on line 2, reconstruct the binary tree and return its level-order values.",
            "examples": [
                    {
                            "input": "3 9 20 15 7\n9 3 15 20 7",
                            "output": "3 9 20 null null 15 7",
                            "display_input": "3 9 20 15 7\n9 3 15 20 7",
                            "display_output": "3 9 20 null null 15 7"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def buildTree(self, data: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {string}\n */\nvar buildTree = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public String buildTree(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string buildTree(string data) {\n        \n    }\n};\n"
            }
    },
    'implement-trie-ops': {
            "description": "Simulate a **Trie (Prefix Tree)** supporting `insert`, `search`, and `startsWith`, returning boolean query outputs comma-separated.",
            "examples": [
                    {
                            "input": "insert apple\nsearch apple\nsearch app\nstartsWith app\ninsert app\nsearch app",
                            "output": "true,false,true,true",
                            "display_input": "insert apple\nsearch apple\nsearch app\nstartsWith app\ninsert app\nsearch app",
                            "display_output": "true,false,true,true"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def trieOps(self, ops: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} ops\n * @return {string}\n */\nvar trieOps = function(ops) {\n    \n};\n",
                    "java": "class Solution {\n    public String trieOps(String ops) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string trieOps(string ops) {\n        \n    }\n};\n"
            }
    },
    'k-closest-points-origin': {
            "description": "Given integer `k` on line 1 and points `x y` on the following lines, return the **`k` closest points** to the origin.",
            "examples": [
                    {
                            "input": "1\n1 3\n-2 2",
                            "output": "-2,2",
                            "display_input": "1\n1 3\n-2 2",
                            "display_output": "-2,2"
                    },
                    {
                            "input": "2\n3 3\n5 -1\n-2 4",
                            "output": "3,3\n-2,4",
                            "display_input": "2\n3 3\n5 -1\n-2 4",
                            "display_output": "3,3\n-2,4"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def kClosest(self, data: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {string}\n */\nvar kClosest = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public String kClosest(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string kClosest(string data) {\n        \n    }\n};\n"
            }
    },
    'task-scheduler': {
            "description": "Given space-separated CPU `tasks` on line 1 and cooldown `n` on line 2, return the **minimum intervals** needed to finish all tasks.",
            "examples": [
                    {
                            "input": "A A A B B B\n2",
                            "output": "8",
                            "display_input": "A A A B B B\n2",
                            "display_output": "8"
                    },
                    {
                            "input": "A C A B D B\n1",
                            "output": "6",
                            "display_input": "A C A B D B\n1",
                            "display_output": "6"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def leastInterval(self, tasks: str, n: int) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} tasks\n * @param {number} n\n * @return {number}\n */\nvar leastInterval = function(tasks, n) {\n    \n};\n",
                    "java": "class Solution {\n    public int leastInterval(String tasks, int n) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int leastInterval(string tasks, int n) {\n        \n    }\n};\n"
            }
    },
    'find-median-data-stream': {
            "description": "Simulate a **Median Finder** supporting `addNum x` and `findMedian`, returning medians formatted to 1 decimal place comma-separated.",
            "examples": [
                    {
                            "input": "addNum 1\naddNum 2\nfindMedian\naddNum 3\nfindMedian",
                            "output": "1.5,2.0",
                            "display_input": "addNum 1\naddNum 2\nfindMedian\naddNum 3\nfindMedian",
                            "display_output": "1.5,2.0"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def medianFinderOps(self, ops: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} ops\n * @return {string}\n */\nvar medianFinderOps = function(ops) {\n    \n};\n",
                    "java": "class Solution {\n    public String medianFinderOps(String ops) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string medianFinderOps(string ops) {\n        \n    }\n};\n"
            }
    },
    'top-k-frequent-words': {
            "description": "Given space-separated words on line 1 and integer `k` on line 2, return the **`k` most frequent words** (ties broken lexicographically).",
            "examples": [
                    {
                            "input": "i love leetcode i love coding\n2",
                            "output": "i love",
                            "display_input": "i love leetcode i love coding\n2",
                            "display_output": "i love"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def topKFrequentWords(self, data: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {string}\n */\nvar topKFrequentWords = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public String topKFrequentWords(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string topKFrequentWords(string data) {\n        \n    }\n};\n"
            }
    },
    'reorganize-string': {
            "description": "Given a string `s`, return `possible` if its characters can be rearranged so no two adjacent characters match, or `impossible` otherwise.",
            "examples": [
                    {
                            "input": "aab",
                            "output": "possible",
                            "display_input": "aab",
                            "display_output": "possible"
                    },
                    {
                            "input": "aaab",
                            "output": "impossible",
                            "display_input": "aaab",
                            "display_output": "impossible"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def reorganizeString(self, s: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @return {string}\n */\nvar reorganizeString = function(s) {\n    \n};\n",
                    "java": "class Solution {\n    public String reorganizeString(String s) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string reorganizeString(string s) {\n        \n    }\n};\n"
            }
    },
    'kth-largest-in-stream': {
            "description": "Given `k` on line 1, initial stream values on line 2, and added values on line 3, return the **`k`-th largest** value after each addition comma-separated.",
            "examples": [
                    {
                            "input": "3\n4 5 8 2\n3 5 10 9 4",
                            "output": "4,5,5,8,8",
                            "display_input": "3\n4 5 8 2\n3 5 10 9 4",
                            "display_output": "4,5,5,8,8"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def kthLargestStream(self, data: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {string}\n */\nvar kthLargestStream = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public String kthLargestStream(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string kthLargestStream(string data) {\n        \n    }\n};\n"
            }
    },
    'merge-intervals': {
            "description": "Given intervals `start end` (one per line), **merge all overlapping intervals** and output one merged interval per line.",
            "examples": [
                    {
                            "input": "1 3\n2 6\n8 10\n15 18",
                            "output": "1 6\n8 10\n15 18",
                            "display_input": "1 3\n2 6\n8 10\n15 18",
                            "display_output": "1 6\n8 10\n15 18"
                    },
                    {
                            "input": "1 4\n4 5",
                            "output": "1 5",
                            "display_input": "1 4\n4 5",
                            "display_output": "1 5"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def mergeIntervals(self, intervals: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} intervals\n * @return {string}\n */\nvar mergeIntervals = function(intervals) {\n    \n};\n",
                    "java": "class Solution {\n    public String mergeIntervals(String intervals) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string mergeIntervals(string intervals) {\n        \n    }\n};\n"
            }
    },
    'insert-interval': {
            "description": "Given a new interval on line 1 and sorted non-overlapping intervals on following lines, **insert and merge** the interval.",
            "examples": [
                    {
                            "input": "2 5\n1 3\n6 9",
                            "output": "1 5\n6 9",
                            "display_input": "2 5\n1 3\n6 9",
                            "display_output": "1 5\n6 9"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def insertInterval(self, data: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {string}\n */\nvar insertInterval = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public String insertInterval(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string insertInterval(string data) {\n        \n    }\n};\n"
            }
    },
    'non-overlapping-intervals': {
            "description": "Given intervals `start end` (one per line), return the **minimum number of intervals** to remove so the rest do not overlap.",
            "examples": [
                    {
                            "input": "1 2\n2 3\n3 4\n1 3",
                            "output": "1",
                            "display_input": "1 2\n2 3\n3 4\n1 3",
                            "display_output": "1"
                    },
                    {
                            "input": "1 2\n1 2\n1 2",
                            "output": "2",
                            "display_input": "1 2\n1 2\n1 2",
                            "display_output": "2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def eraseOverlapIntervals(self, intervals: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} intervals\n * @return {number}\n */\nvar eraseOverlapIntervals = function(intervals) {\n    \n};\n",
                    "java": "class Solution {\n    public int eraseOverlapIntervals(String intervals) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int eraseOverlapIntervals(string intervals) {\n        \n    }\n};\n"
            }
    },
    'meeting-rooms': {
            "description": "Given meeting intervals `start end` (one per line), return `true` if a person can attend **all meetings** without overlap.",
            "examples": [
                    {
                            "input": "0 30\n5 10\n15 20",
                            "output": "false",
                            "display_input": "0 30\n5 10\n15 20",
                            "display_output": "false"
                    },
                    {
                            "input": "7 10\n2 4",
                            "output": "true",
                            "display_input": "7 10\n2 4",
                            "display_output": "true"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def canAttendMeetings(self, intervals: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} intervals\n * @return {boolean}\n */\nvar canAttendMeetings = function(intervals) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean canAttendMeetings(String intervals) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool canAttendMeetings(string intervals) {\n        \n    }\n};\n"
            }
    },
    'meeting-rooms-ii': {
            "description": "Given meeting intervals `start end` (one per line), return the **minimum number of conference rooms** required.",
            "examples": [
                    {
                            "input": "0 30\n5 10\n15 20",
                            "output": "2",
                            "display_input": "0 30\n5 10\n15 20",
                            "display_output": "2"
                    },
                    {
                            "input": "7 10\n2 4",
                            "output": "1",
                            "display_input": "7 10\n2 4",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def minMeetingRooms(self, intervals: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} intervals\n * @return {number}\n */\nvar minMeetingRooms = function(intervals) {\n    \n};\n",
                    "java": "class Solution {\n    public int minMeetingRooms(String intervals) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int minMeetingRooms(string intervals) {\n        \n    }\n};\n"
            }
    },
    'jump-game': {
            "description": "Given an array `nums` where `nums[i]` is the maximum jump length from index `i`, return `true` if you can reach the **last index**.",
            "examples": [
                    {
                            "input": "2 3 1 1 4",
                            "output": "true",
                            "display_input": "2 3 1 1 4",
                            "display_output": "true"
                    },
                    {
                            "input": "3 2 1 0 4",
                            "output": "false",
                            "display_input": "3 2 1 0 4",
                            "display_output": "false"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def canJump(self, nums: list[int]) -> bool:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {boolean}\n */\nvar canJump = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean canJump(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool canJump(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'jump-game-ii': {
            "description": "Given an array `nums` of maximum jump lengths from each index, return the **minimum number of jumps** to reach the last index.",
            "examples": [
                    {
                            "input": "2 3 1 1 4",
                            "output": "2",
                            "display_input": "2 3 1 1 4",
                            "display_output": "2"
                    },
                    {
                            "input": "2 3 0 1 4",
                            "output": "2",
                            "display_input": "2 3 0 1 4",
                            "display_output": "2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def jumpMin(self, nums: list[int]) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar jumpMin = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public int jumpMin(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int jumpMin(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'gas-station': {
            "description": "Given `gas` on line 1 and `cost` on line 2, return the starting station index to complete the circular route (or `-1`).",
            "examples": [
                    {
                            "input": "1 2 3 4 5\n3 4 5 1 2",
                            "output": "3",
                            "display_input": "1 2 3 4 5\n3 4 5 1 2",
                            "display_output": "3"
                    },
                    {
                            "input": "2 3 4\n3 4 3",
                            "output": "-1",
                            "display_input": "2 3 4\n3 4 3",
                            "display_output": "-1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def canCompleteCircuit(self, gas: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} gas\n * @return {number}\n */\nvar canCompleteCircuit = function(gas) {\n    \n};\n",
                    "java": "class Solution {\n    public int canCompleteCircuit(String gas) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int canCompleteCircuit(string gas) {\n        \n    }\n};\n"
            }
    },
    'subsets-count-and-list': {
            "description": "Given an integer array `nums` of unique elements, return the **total number of subsets** (the power set size).",
            "examples": [
                    {
                            "input": "1 2 3",
                            "output": "8",
                            "display_input": "1 2 3",
                            "display_output": "8"
                    },
                    {
                            "input": "0",
                            "output": "2",
                            "display_input": "0",
                            "display_output": "2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def subsetsCount(self, nums: list[int]) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar subsetsCount = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public int subsetsCount(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int subsetsCount(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'combination-sum': {
            "description": "Given distinct `candidates` on line 1 and `target` on line 2, return the **number of unique combinations** summing to `target`.",
            "examples": [
                    {
                            "input": "2 3 6 7\n7",
                            "output": "2",
                            "display_input": "2 3 6 7\n7",
                            "display_output": "2"
                    },
                    {
                            "input": "2 3 5\n8",
                            "output": "3",
                            "display_input": "2 3 5\n8",
                            "display_output": "3"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def combinationSumCount(self, candidates: list[int], target: int) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} candidates\n * @param {number} target\n * @return {number}\n */\nvar combinationSumCount = function(candidates, target) {\n    \n};\n",
                    "java": "class Solution {\n    public int combinationSumCount(int[] candidates, int target) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int combinationSumCount(vector<int>& candidates, int target) {\n        \n    }\n};\n"
            }
    },
    'permutations-count': {
            "description": "Given space-separated distinct integers `nums`, return **all permutations** (one space-separated permutation per line in lexicographic order).",
            "examples": [
                    {
                            "input": "1 2",
                            "output": "1 2\n2 1",
                            "display_input": "1 2",
                            "display_output": "1 2\n2 1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def permuteStr(self, nums: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} nums\n * @return {string}\n */\nvar permuteStr = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public String permuteStr(String nums) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string permuteStr(string nums) {\n        \n    }\n};\n"
            }
    },
    'generate-parentheses': {
            "description": "Given `n` pairs of parentheses, generate **all well-formed parentheses combinations** (one per line).",
            "examples": [
                    {
                            "input": "2",
                            "output": "(())\n()()",
                            "display_input": "2",
                            "display_output": "(())\n()()"
                    },
                    {
                            "input": "1",
                            "output": "()",
                            "display_input": "1",
                            "display_output": "()"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def generateParenthesis(self, n: int) -> list[str]:\n        \n",
                    "javascript": "/**\n * @param {number} n\n * @return {string[]}\n */\nvar generateParenthesis = function(n) {\n    \n};\n",
                    "java": "import java.util.*;\n\nclass Solution {\n    public List<String> generateParenthesis(int n) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\n#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<string> generateParenthesis(int n) {\n        \n    }\n};\n"
            }
    },
    'word-search-grid': {
            "description": "Given `word` on line 1 and a character grid on the following lines, return `true` if `word` exists via adjacent cells without reusing a cell.",
            "examples": [
                    {
                            "input": "ABCCED\nA B C E\nS F C S\nA D E E",
                            "output": "true",
                            "display_input": "ABCCED\nA B C E\nS F C S\nA D E E",
                            "display_output": "true"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def existWord(self, data: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {boolean}\n */\nvar existWord = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean existWord(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool existWord(string data) {\n        \n    }\n};\n"
            }
    },
    'letter-combinations-phone': {
            "description": "Given a string of phone `digits` (`2`-`9`), return all **letter combinations** space-separated in lexicographic order.",
            "examples": [
                    {
                            "input": "23",
                            "output": "ad ae af bd be bf cd ce cf",
                            "display_input": "23",
                            "display_output": "ad ae af bd be bf cd ce cf"
                    },
                    {
                            "input": "",
                            "output": "none",
                            "display_input": "",
                            "display_output": "none"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def letterCombinations(self, digits: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} digits\n * @return {string}\n */\nvar letterCombinations = function(digits) {\n    \n};\n",
                    "java": "class Solution {\n    public String letterCombinations(String digits) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string letterCombinations(string digits) {\n        \n    }\n};\n"
            }
    },
    'palindrome-partitioning-count': {
            "description": "Given a string `s`, return the **number of ways** to partition `s` such that every substring is a palindrome.",
            "examples": [
                    {
                            "input": "aab",
                            "output": "2",
                            "display_input": "aab",
                            "display_output": "2"
                    },
                    {
                            "input": "a",
                            "output": "1",
                            "display_input": "a",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def partitionCount(self, s: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar partitionCount = function(s) {\n    \n};\n",
                    "java": "class Solution {\n    public int partitionCount(String s) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int partitionCount(string s) {\n        \n    }\n};\n"
            }
    },
    'n-queens-count': {
            "description": "Given an integer `n`, return the **number of distinct solutions** to the **`n`-queens** puzzle.",
            "examples": [
                    {
                            "input": "4",
                            "output": "2",
                            "display_input": "4",
                            "display_output": "2"
                    },
                    {
                            "input": "1",
                            "output": "1",
                            "display_input": "1",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def totalNQueens(self, n: int) -> int:\n        \n",
                    "javascript": "/**\n * @param {number} n\n * @return {number}\n */\nvar totalNQueens = function(n) {\n    \n};\n",
                    "java": "class Solution {\n    public int totalNQueens(int n) {\n        \n    }\n}\n",
                    "cpp": "class Solution {\npublic:\n    int totalNQueens(int n) {\n        \n    }\n};\n"
            }
    },
    'number-of-islands': {
            "description": "Given a 2D grid of `1`s (land) and `0`s (water), return the **number of islands** formed by horizontally/vertically adjacent land cells.",
            "examples": [
                    {
                            "input": "1 1 1 1 0\n1 1 0 1 0\n1 1 0 0 0\n0 0 0 0 0",
                            "output": "1",
                            "display_input": "1 1 1 1 0\n1 1 0 1 0\n1 1 0 0 0\n0 0 0 0 0",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def numIslands(self, grid: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} grid\n * @return {number}\n */\nvar numIslands = function(grid) {\n    \n};\n",
                    "java": "class Solution {\n    public int numIslands(String grid) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int numIslands(string grid) {\n        \n    }\n};\n"
            }
    },
    'max-area-of-island': {
            "description": "Given a 2D binary `grid` of `1`s (land) and `0`s (water), return the **maximum area of an island** (or `0` if none).",
            "examples": [
                    {
                            "input": "0 0 1 0 0\n0 1 1 1 0\n0 0 1 0 0",
                            "output": "5",
                            "display_input": "0 0 1 0 0\n0 1 1 1 0\n0 0 1 0 0",
                            "display_output": "5"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def maxAreaOfIsland(self, grid: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} grid\n * @return {number}\n */\nvar maxAreaOfIsland = function(grid) {\n    \n};\n",
                    "java": "class Solution {\n    public int maxAreaOfIsland(String grid) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxAreaOfIsland(string grid) {\n        \n    }\n};\n"
            }
    },
    'rotting-oranges': {
            "description": "Given a `grid` of empty (`0`), fresh (`1`), and rotten (`2`) oranges, return the **minimum minutes** until no fresh orange remains (or `-1`).",
            "examples": [
                    {
                            "input": "2 1 1\n1 1 0\n0 1 1",
                            "output": "4",
                            "display_input": "2 1 1\n1 1 0\n0 1 1",
                            "display_output": "4"
                    },
                    {
                            "input": "2 1 1\n0 1 1\n1 0 1",
                            "output": "-1",
                            "display_input": "2 1 1\n0 1 1\n1 0 1",
                            "display_output": "-1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def orangesRotting(self, grid: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} grid\n * @return {number}\n */\nvar orangesRotting = function(grid) {\n    \n};\n",
                    "java": "class Solution {\n    public int orangesRotting(String grid) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int orangesRotting(string grid) {\n        \n    }\n};\n"
            }
    },
    'course-schedule': {
            "description": "Given `numCourses` on line 1 and prerequisite pairs `a b` on following lines, return `true` if you can **finish all courses**.",
            "examples": [
                    {
                            "input": "2\n1 0",
                            "output": "true",
                            "display_input": "2\n1 0",
                            "display_output": "true"
                    },
                    {
                            "input": "2\n1 0\n0 1",
                            "output": "false",
                            "display_input": "2\n1 0\n0 1",
                            "display_output": "false"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def canFinish(self, data: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {boolean}\n */\nvar canFinish = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean canFinish(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool canFinish(string data) {\n        \n    }\n};\n"
            }
    },
    'course-schedule-ii': {
            "description": "Given `numCourses` on line 1 and prerequisite pairs `a b` on following lines, return a valid **course ordering** space-separated.",
            "examples": [
                    {
                            "input": "2\n1 0",
                            "output": "0 1",
                            "display_input": "2\n1 0",
                            "display_output": "0 1"
                    },
                    {
                            "input": "4\n1 0\n2 0\n3 1\n3 2",
                            "output": "0 1 2 3",
                            "display_input": "4\n1 0\n2 0\n3 1\n3 2",
                            "display_output": "0 1 2 3"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def findOrder(self, data: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {string}\n */\nvar findOrder = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public String findOrder(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string findOrder(string data) {\n        \n    }\n};\n"
            }
    },
    'network-delay-time': {
            "description": "Given `n k` on line 1 and directed weighted edges `u v w` on following lines, return the **time for all nodes to receive the signal** (or `-1`).",
            "examples": [
                    {
                            "input": "4 2\n2 1 1\n2 3 1\n3 4 1",
                            "output": "2",
                            "display_input": "4 2\n2 1 1\n2 3 1\n3 4 1",
                            "display_output": "2"
                    },
                    {
                            "input": "2 1\n1 2 1",
                            "output": "1",
                            "display_input": "2 1\n1 2 1",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def networkDelayTime(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar networkDelayTime = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int networkDelayTime(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int networkDelayTime(string data) {\n        \n    }\n};\n"
            }
    },
    'word-ladder-length': {
            "description": "Given `beginWord` on line 1, `endWord` on line 2, and space-separated `wordList` on line 3, return the **shortest transformation sequence length**.",
            "examples": [
                    {
                            "input": "hit\ncog\nhot dot dog lot log cog",
                            "output": "5",
                            "display_input": "hit\ncog\nhot dot dog lot log cog",
                            "display_output": "5"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def ladderLength(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar ladderLength = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int ladderLength(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int ladderLength(string data) {\n        \n    }\n};\n"
            }
    },
    'surrounded-regions': {
            "description": "Given an `m × n` board of `X` and `O`, **capture all regions** of `O` completely surrounded by `X` and output the resulting board.",
            "examples": [
                    {
                            "input": "X X X X\nX O O X\nX X O X\nX O X X",
                            "output": "X X X X\nX X X X\nX X X X\nX O X X",
                            "display_input": "X X X X\nX O O X\nX X O X\nX O X X",
                            "display_output": "X X X X\nX X X X\nX X X X\nX O X X"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def solveRegions(self, board: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} board\n * @return {string}\n */\nvar solveRegions = function(board) {\n    \n};\n",
                    "java": "class Solution {\n    public String solveRegions(String board) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string solveRegions(string board) {\n        \n    }\n};\n"
            }
    },
    'number-of-connected-components': {
            "description": "Given `n` on line 1 and undirected edges `u v` on following lines, return the **number of connected components**.",
            "examples": [
                    {
                            "input": "5\n0 1\n1 2\n3 4",
                            "output": "2",
                            "display_input": "5\n0 1\n1 2\n3 4",
                            "display_output": "2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def countComponents(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar countComponents = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int countComponents(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int countComponents(string data) {\n        \n    }\n};\n"
            }
    },
    'graph-valid-tree': {
            "description": "Given `n` on line 1 and undirected edges `u v` on following lines, return `true` if the edges form a **valid tree**.",
            "examples": [
                    {
                            "input": "5\n0 1\n0 2\n0 3\n1 4",
                            "output": "true",
                            "display_input": "5\n0 1\n0 2\n0 3\n1 4",
                            "display_output": "true"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def validTree(self, data: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {boolean}\n */\nvar validTree = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean validTree(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool validTree(string data) {\n        \n    }\n};\n"
            }
    },
    'pacific-atlantic-water-flow': {
            "description": "Given an `m × n` matrix `heights`, return the **count of cells** from which rainwater can flow to both the Pacific and Atlantic oceans.",
            "examples": [
                    {
                            "input": "1 2 2 3 5\n3 2 3 4 4\n2 4 5 3 1\n6 7 1 4 5\n5 1 1 2 4",
                            "output": "7",
                            "display_input": "1 2 2 3 5\n3 2 3 4 4\n2 4 5 3 1\n6 7 1 4 5\n5 1 1 2 4",
                            "display_output": "7"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def pacificAtlanticCount(self, heights: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} heights\n * @return {number}\n */\nvar pacificAtlanticCount = function(heights) {\n    \n};\n",
                    "java": "class Solution {\n    public int pacificAtlanticCount(String heights) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int pacificAtlanticCount(string heights) {\n        \n    }\n};\n"
            }
    },
    'shortest-path-binary-matrix': {
            "description": "Given an `n × n` binary `grid`, return the length of the **shortest 8-directional clear path** from top-left to bottom-right (or `-1`).",
            "examples": [
                    {
                            "input": "0 1\n1 0",
                            "output": "2",
                            "display_input": "0 1\n1 0",
                            "display_output": "2"
                    },
                    {
                            "input": "0 0 0\n1 1 0\n1 1 0",
                            "output": "4",
                            "display_input": "0 0 0\n1 1 0\n1 1 0",
                            "display_output": "4"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def shortestPathBinaryMatrix(self, grid: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} grid\n * @return {number}\n */\nvar shortestPathBinaryMatrix = function(grid) {\n    \n};\n",
                    "java": "class Solution {\n    public int shortestPathBinaryMatrix(String grid) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int shortestPathBinaryMatrix(string grid) {\n        \n    }\n};\n"
            }
    },
    'house-robber': {
            "description": "Given an array `nums` of money in each house along a street, return the **maximum amount you can rob** without robbing two adjacent houses.",
            "examples": [
                    {
                            "input": "1 2 3 1",
                            "output": "4",
                            "display_input": "1 2 3 1",
                            "display_output": "4"
                    },
                    {
                            "input": "2 7 9 3 1",
                            "output": "12",
                            "display_input": "2 7 9 3 1",
                            "display_output": "12"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def rob(self, nums: list[int]) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar rob = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public int rob(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int rob(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'house-robber-ii': {
            "description": "Given an array `nums` of money in houses arranged in a **circle**, return the **maximum amount you can rob** without robbing adjacent houses.",
            "examples": [
                    {
                            "input": "2 3 2",
                            "output": "3",
                            "display_input": "2 3 2",
                            "display_output": "3"
                    },
                    {
                            "input": "1 2 3 1",
                            "output": "4",
                            "display_input": "1 2 3 1",
                            "display_output": "4"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def robCircle(self, nums: list[int]) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar robCircle = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public int robCircle(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int robCircle(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'longest-palindromic-substring': {
            "description": "Given a string `s`, return the **length of the longest palindromic substring** in `s`.",
            "examples": [
                    {
                            "input": "babad",
                            "output": "3",
                            "display_input": "babad",
                            "display_output": "3"
                    },
                    {
                            "input": "cbbd",
                            "output": "2",
                            "display_input": "cbbd",
                            "display_output": "2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def longestPalindromeLen(self, s: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar longestPalindromeLen = function(s) {\n    \n};\n",
                    "java": "class Solution {\n    public int longestPalindromeLen(String s) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int longestPalindromeLen(string s) {\n        \n    }\n};\n"
            }
    },
    'palindromic-substrings-count': {
            "description": "Given a string `s`, return the **total number of palindromic substrings** in `s`.",
            "examples": [
                    {
                            "input": "abc",
                            "output": "3",
                            "display_input": "abc",
                            "display_output": "3"
                    },
                    {
                            "input": "aaa",
                            "output": "6",
                            "display_input": "aaa",
                            "display_output": "6"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def countSubstrings(self, s: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar countSubstrings = function(s) {\n    \n};\n",
                    "java": "class Solution {\n    public int countSubstrings(String s) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int countSubstrings(string s) {\n        \n    }\n};\n"
            }
    },
    'decode-ways': {
            "description": "Given a digit string `s` where `1`-`26` map to `A`-`Z`, return the **number of ways to decode** `s`.",
            "examples": [
                    {
                            "input": "12",
                            "output": "2",
                            "display_input": "12",
                            "display_output": "2"
                    },
                    {
                            "input": "226",
                            "output": "3",
                            "display_input": "226",
                            "display_output": "3"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def numDecodings(self, s: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar numDecodings = function(s) {\n    \n};\n",
                    "java": "class Solution {\n    public int numDecodings(String s) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int numDecodings(string s) {\n        \n    }\n};\n"
            }
    },
    'max-product-subarray': {
            "description": "Given an integer array `nums`, find the contiguous subarray with the **largest product** and return that product.",
            "examples": [
                    {
                            "input": "2 3 -2 4",
                            "output": "6",
                            "display_input": "2 3 -2 4",
                            "display_output": "6"
                    },
                    {
                            "input": "-2 0 -1",
                            "output": "0",
                            "display_input": "-2 0 -1",
                            "display_output": "0"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def maxProduct(self, nums: list[int]) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar maxProduct = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public int maxProduct(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxProduct(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'word-break': {
            "description": "Given a string `s` on line 1 and space-separated `wordDict` on line 2, return `true` if `s` can be segmented into dictionary words.",
            "examples": [
                    {
                            "input": "leetcode\nleet code",
                            "output": "true",
                            "display_input": "leetcode\nleet code",
                            "display_output": "true"
                    },
                    {
                            "input": "catsandog\ncats dog sand and cat",
                            "output": "false",
                            "display_input": "catsandog\ncats dog sand and cat",
                            "display_output": "false"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def wordBreak(self, data: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {boolean}\n */\nvar wordBreak = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean wordBreak(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool wordBreak(string data) {\n        \n    }\n};\n"
            }
    },
    'longest-increasing-subsequence': {
            "description": "Given an integer array `nums`, return the length of the **longest strictly increasing subsequence**.",
            "examples": [
                    {
                            "input": "10 9 2 5 3 7 101 18",
                            "output": "4",
                            "display_input": "10 9 2 5 3 7 101 18",
                            "display_output": "4"
                    },
                    {
                            "input": "0 1 0 3 2 3",
                            "output": "4",
                            "display_input": "0 1 0 3 2 3",
                            "display_output": "4"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def lengthOfLIS(self, nums: list[int]) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar lengthOfLIS = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public int lengthOfLIS(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int lengthOfLIS(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'partition-equal-subset-sum': {
            "description": "Given an integer array `nums`, return `true` if it can be partitioned into **two subsets with equal sum**.",
            "examples": [
                    {
                            "input": "1 5 11 5",
                            "output": "true",
                            "display_input": "1 5 11 5",
                            "display_output": "true"
                    },
                    {
                            "input": "1 2 3 5",
                            "output": "false",
                            "display_input": "1 2 3 5",
                            "display_output": "false"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def canPartition(self, nums: list[int]) -> bool:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {boolean}\n */\nvar canPartition = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean canPartition(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool canPartition(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'unique-paths': {
            "description": "Given grid dimensions `m n`, return the number of **unique paths** from top-left to bottom-right moving only right or down.",
            "examples": [
                    {
                            "input": "3 7",
                            "output": "28",
                            "display_input": "3 7",
                            "display_output": "28"
                    },
                    {
                            "input": "3 2",
                            "output": "3",
                            "display_input": "3 2",
                            "display_output": "3"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def uniquePaths(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar uniquePaths = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int uniquePaths(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int uniquePaths(string data) {\n        \n    }\n};\n"
            }
    },
    'min-path-sum': {
            "description": "Given a grid of non-negative integers, find a path from top-left to bottom-right (right/down only) that **minimizes the sum**.",
            "examples": [
                    {
                            "input": "1 3 1\n1 5 1\n4 2 1",
                            "output": "7",
                            "display_input": "1 3 1\n1 5 1\n4 2 1",
                            "display_output": "7"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def minPathSum(self, grid: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} grid\n * @return {number}\n */\nvar minPathSum = function(grid) {\n    \n};\n",
                    "java": "class Solution {\n    public int minPathSum(String grid) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int minPathSum(string grid) {\n        \n    }\n};\n"
            }
    },
    'longest-common-subsequence': {
            "description": "Given two strings `text1` and `text2`, return the length of their **longest common subsequence**.",
            "examples": [
                    {
                            "input": "abcde\nace",
                            "output": "3",
                            "display_input": "abcde\nace",
                            "display_output": "3"
                    },
                    {
                            "input": "abc\ndef",
                            "output": "0",
                            "display_input": "abc\ndef",
                            "display_output": "0"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def longestCommonSubsequence(self, text1: str, text2: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} text1\n * @param {string} text2\n * @return {number}\n */\nvar longestCommonSubsequence = function(text1, text2) {\n    \n};\n",
                    "java": "class Solution {\n    public int longestCommonSubsequence(String text1, String text2) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int longestCommonSubsequence(string text1, string text2) {\n        \n    }\n};\n"
            }
    },
    'edit-distance': {
            "description": "Given two strings `word1` and `word2`, return the **minimum number of operations** (insert, delete, replace) to convert `word1` to `word2`.",
            "examples": [
                    {
                            "input": "horse\nros",
                            "output": "3",
                            "display_input": "horse\nros",
                            "display_output": "3"
                    },
                    {
                            "input": "intention\nexecution",
                            "output": "5",
                            "display_input": "intention\nexecution",
                            "display_output": "5"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def minDistance(self, word1: str, word2: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} word1\n * @param {string} word2\n * @return {number}\n */\nvar minDistance = function(word1, word2) {\n    \n};\n",
                    "java": "class Solution {\n    public int minDistance(String word1, String word2) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int minDistance(string word1, string word2) {\n        \n    }\n};\n"
            }
    },
    'coin-change-ii': {
            "description": "Given `amount` on line 1 and space-separated `coins` on line 2, return the **number of combinations** that make up `amount`.",
            "examples": [
                    {
                            "input": "5\n1 2 5",
                            "output": "4",
                            "display_input": "5\n1 2 5",
                            "display_output": "4"
                    },
                    {
                            "input": "3\n2",
                            "output": "0",
                            "display_input": "3\n2",
                            "display_output": "0"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def changeWays(self, data: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {number}\n */\nvar changeWays = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public int changeWays(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int changeWays(string data) {\n        \n    }\n};\n"
            }
    },
    'target-sum-ways': {
            "description": "Given `nums` on line 1 and `target` on line 2, return the **number of ways** to assign `+`/`-` signs so the sum equals `target`.",
            "examples": [
                    {
                            "input": "1 1 1 1 1\n3",
                            "output": "5",
                            "display_input": "1 1 1 1 1\n3",
                            "display_output": "5"
                    },
                    {
                            "input": "1\n1",
                            "output": "1",
                            "display_input": "1\n1",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def findTargetSumWays(self, nums: list[int], target: int) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @param {number} target\n * @return {number}\n */\nvar findTargetSumWays = function(nums, target) {\n    \n};\n",
                    "java": "class Solution {\n    public int findTargetSumWays(int[] nums, int target) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int findTargetSumWays(vector<int>& nums, int target) {\n        \n    }\n};\n"
            }
    },
    'interleaving-string': {
            "description": "Given `s1`, `s2`, and `s3` on lines 1–3, return `true` if `s3` is formed by an **interleaving** of `s1` and `s2`.",
            "examples": [
                    {
                            "input": "aabcc\ndbbca\naadbbcbcac",
                            "output": "true",
                            "display_input": "aabcc\ndbbca\naadbbcbcac",
                            "display_output": "true"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def isInterleave(self, data: str) -> bool:\n        \n",
                    "javascript": "/**\n * @param {string} data\n * @return {boolean}\n */\nvar isInterleave = function(data) {\n    \n};\n",
                    "java": "class Solution {\n    public boolean isInterleave(String data) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isInterleave(string data) {\n        \n    }\n};\n"
            }
    },
    'distinct-subsequences': {
            "description": "Given two strings `s` and `t`, return the **number of distinct subsequences** of `s` that equal `t`.",
            "examples": [
                    {
                            "input": "rabbbit\nrabbit",
                            "output": "3",
                            "display_input": "rabbbit\nrabbit",
                            "display_output": "3"
                    },
                    {
                            "input": "babgbag\nbag",
                            "output": "5",
                            "display_input": "babgbag\nbag",
                            "display_output": "5"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def numDistinct(self, s: str, t: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @param {string} t\n * @return {number}\n */\nvar numDistinct = function(s, t) {\n    \n};\n",
                    "java": "class Solution {\n    public int numDistinct(String s, String t) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int numDistinct(string s, string t) {\n        \n    }\n};\n"
            }
    },
    'single-number': {
            "description": "Given a non-empty array `nums` where every element appears twice except one, find and return that **single element**.",
            "examples": [
                    {
                            "input": "2 2 1",
                            "output": "1",
                            "display_input": "2 2 1",
                            "display_output": "1"
                    },
                    {
                            "input": "4 1 2 1 2",
                            "output": "4",
                            "display_input": "4 1 2 1 2",
                            "display_output": "4"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def singleNumber(self, nums: list[int]) -> int:\n        \n",
                    "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar singleNumber = function(nums) {\n    \n};\n",
                    "java": "class Solution {\n    public int singleNumber(int[] nums) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int singleNumber(vector<int>& nums) {\n        \n    }\n};\n"
            }
    },
    'number-of-1-bits': {
            "description": "Given a non-negative integer `n`, return the **number of set bits** (`1`s) in its binary representation.",
            "examples": [
                    {
                            "input": "11",
                            "output": "3",
                            "display_input": "11",
                            "display_output": "3"
                    },
                    {
                            "input": "128",
                            "output": "1",
                            "display_input": "128",
                            "display_output": "1"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def hammingWeight(self, n: int) -> int:\n        \n",
                    "javascript": "/**\n * @param {number} n\n * @return {number}\n */\nvar hammingWeight = function(n) {\n    \n};\n",
                    "java": "class Solution {\n    public int hammingWeight(int n) {\n        \n    }\n}\n",
                    "cpp": "class Solution {\npublic:\n    int hammingWeight(int n) {\n        \n    }\n};\n"
            }
    },
    'counting-bits': {
            "description": "Given an integer `n`, return an array `ans` of length `n + 1` where `ans[i]` is the **number of `1` bits** in `i`.",
            "examples": [
                    {
                            "input": "2",
                            "output": "0 1 1",
                            "display_input": "2",
                            "display_output": "0 1 1"
                    },
                    {
                            "input": "5",
                            "output": "0 1 1 2 1 2",
                            "display_input": "5",
                            "display_output": "0 1 1 2 1 2"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def countBits(self, n: int) -> list[int]:\n        \n",
                    "javascript": "/**\n * @param {number} n\n * @return {number[]}\n */\nvar countBits = function(n) {\n    \n};\n",
                    "java": "class Solution {\n    public int[] countBits(int n) {\n        \n    }\n}\n",
                    "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> countBits(int n) {\n        \n    }\n};\n"
            }
    },
    'reverse-bits': {
            "description": "Reverse the bits of a given **32-bit unsigned integer** `n` and return the resulting integer.",
            "examples": [
                    {
                            "input": "43261596",
                            "output": "964176192",
                            "display_input": "43261596",
                            "display_output": "964176192"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def reverseBits(self, n: int) -> int:\n        \n",
                    "javascript": "/**\n * @param {number} n\n * @return {number}\n */\nvar reverseBits = function(n) {\n    \n};\n",
                    "java": "class Solution {\n    public int reverseBits(int n) {\n        \n    }\n}\n",
                    "cpp": "class Solution {\npublic:\n    int reverseBits(int n) {\n        \n    }\n};\n"
            }
    },
    'spiral-matrix': {
            "description": "Given an `m × n` integer `matrix` (space-separated rows), return all elements in **spiral order** space-separated.",
            "examples": [
                    {
                            "input": "1 2 3\n4 5 6\n7 8 9",
                            "output": "1 2 3 6 9 8 7 4 5",
                            "display_input": "1 2 3\n4 5 6\n7 8 9",
                            "display_output": "1 2 3 6 9 8 7 4 5"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def spiralOrder(self, matrix: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} matrix\n * @return {string}\n */\nvar spiralOrder = function(matrix) {\n    \n};\n",
                    "java": "class Solution {\n    public String spiralOrder(String matrix) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string spiralOrder(string matrix) {\n        \n    }\n};\n"
            }
    },
    'minimum-add-to-make-parentheses-valid': {
            "description": "Given a parentheses string `s`, return the **minimum number of parentheses** to add to make `s` valid.",
            "examples": [
                    {
                            "input": "())",
                            "output": "1",
                            "display_input": "())",
                            "display_output": "1"
                    },
                    {
                            "input": ")((",
                            "output": "3",
                            "display_input": ")((",
                            "display_output": "3"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def minAddToMakeValid(self, s: str) -> int:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar minAddToMakeValid = function(s) {\n    \n};\n",
                    "java": "class Solution {\n    public int minAddToMakeValid(String s) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int minAddToMakeValid(string s) {\n        \n    }\n};\n"
            }
    },
    'minimum-remove-to-make-valid-parentheses': {
            "description": "Given a string `s` of `(`, `)`, and lowercase letters, remove the **minimum number of parentheses** to make `s` valid.",
            "examples": [
                    {
                            "input": "a)b(c)d",
                            "output": "ab(c)d",
                            "display_input": "a)b(c)d",
                            "display_output": "ab(c)d"
                    },
                    {
                            "input": "(a(b)c",
                            "output": "a(b)c",
                            "display_input": "(a(b)c",
                            "display_output": "a(b)c"
                    }
            ],
            "starter_codes": {
                    "python": "class Solution:\n    def minRemoveToMakeValid(self, s: str) -> str:\n        \n",
                    "javascript": "/**\n * @param {string} s\n * @return {string}\n */\nvar minRemoveToMakeValid = function(s) {\n    \n};\n",
                    "java": "class Solution {\n    public String minRemoveToMakeValid(String s) {\n        \n    }\n}\n",
                    "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string minRemoveToMakeValid(string s) {\n        \n    }\n};\n"
            }
    },
}

for _entry in EXTRA_PROBLEMS:
    _ovr = _LEETCODE_OVERRIDES.get(_entry["id"])
    if _ovr:
        _entry.update(_ovr)
