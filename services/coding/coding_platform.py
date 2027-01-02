import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Optional

import db.backend as db

DB_PATH = "bookings.db"
_SUBMISSION_TS_COL_CACHE: str = ""
_SUBMISSION_TS_CACHE_READY: bool = False
_SUBMISSION_TS_WARNED: bool = False

SUPPORTED_LANGUAGES = ("python", "java", "cpp", "javascript")
DIFFICULTIES = ("Easy", "Medium", "Hard")

GENERIC_STARTERS = {
    "python": "def solve(input_data: str) -> str:\n    # Parse input_data and return output string\n    return \"\"\n",
    "javascript": "function solve(inputData) {\n  // Parse inputData and return output string\n  return \"\";\n}\n",
    "java": "import java.util.*;\n\npublic class Solution {\n  public static String solve(String inputData) {\n    // Parse inputData and return output string\n    return \"\";\n  }\n}\n",
    "cpp": "#include <bits/stdc++.h>\nusing namespace std;\n\nstring solve(const string& inputData) {\n    // Parse inputData and return output string\n    return \"\";\n}\n",
}


DEFAULT_PROBLEMS: list[dict[str, Any]] = [
    {
        "id": "fizzbuzz",
        "title": "FizzBuzz Stream",
        "difficulty": "Easy",
        "acceptance_rate": 87.1,
        "tags": ["Math", "Simulation"],
        "constraints": ["1 <= n <= 10^4"],
        "examples": [
            {
                "input": "5",
                "output": "1\n2\nFizz\n4\nBuzz",
                "display_input": "n = 5",
                "display_output": '["1","2","Fizz","4","Buzz"]',
                "explanation": "Multiples of `3` become `Fizz` and multiples of `5` become `Buzz`.",
            },
            {
                "input": "3",
                "output": "1\n2\nFizz",
                "display_input": "n = 3",
                "display_output": '["1","2","Fizz"]',
                "explanation": "Only `3` is divisible by `3`, so the output is `[\"1\",\"2\",\"Fizz\"]`.",
            },
        ],
        "description": (
            "Given an integer `n`, return a string array `answer` (**1-indexed**) where:\n\n"
            "- `answer[i] == \"FizzBuzz\"` if `i` is divisible by `3` and `5`.\n"
            "- `answer[i] == \"Fizz\"` if `i` is divisible by `3`.\n"
            "- `answer[i] == \"Buzz\"` if `i` is divisible by `5`.\n"
            "- `answer[i] == i` (as a string) if none of the above conditions are true."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def fizzBuzz(self, n: int) -> list[str]:\n        \n",
            "javascript": "/**\n * @param {number} n\n * @return {string[]}\n */\nvar fizzBuzz = function(n) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public List<String> fizzBuzz(int n) {\n        \n    }\n}\n",
            "cpp": "#include <string>\n#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<string> fizzBuzz(int n) {\n        \n    }\n};\n",
        },
        "sample_tests": [
            {"input": "5", "expected": "1\n2\nFizz\n4\nBuzz"},
            {"input": "3", "expected": "1\n2\nFizz"},
        ],
        "hidden_tests": [
            {"input": "15", "expected": "1\n2\nFizz\n4\nBuzz\nFizz\n7\n8\nFizz\nBuzz\n11\nFizz\n13\n14\nFizzBuzz"},
        ],
    },
    {
        "id": "two-sum-indices",
        "title": "Two Sum Indices",
        "difficulty": "Easy",
        "acceptance_rate": 74.6,
        "tags": ["Array", "Hash Map"],
        "constraints": [
            "2 <= nums.length <= 10^5",
            "-10^9 <= nums[i] <= 10^9",
            "-10^9 <= target <= 10^9",
            "Only one valid answer exists.",
        ],
        "examples": [
            {
                "input": "2 7 11 15\n9",
                "output": "0 1",
                "display_input": "nums = [2,7,11,15], target = 9",
                "display_output": "[0,1]",
                "explanation": "The sum of `nums[0]` and `nums[1]` is `2 + 7 = 9`, which equals the target. Therefore, the indices `[0, 1]` are returned.",
            },
            {
                "input": "3 2 4\n6",
                "output": "1 2",
                "display_input": "nums = [3,2,4], target = 6",
                "display_output": "[1,2]",
                "explanation": "The sum of `nums[1]` and `nums[2]` is `2 + 4 = 6`, which equals the target. Therefore, the indices `[1, 2]` are returned.",
            },
            {
                "input": "3 3\n6",
                "output": "0 1",
                "display_input": "nums = [3,3], target = 6",
                "display_output": "[0,1]",
                "explanation": "The sum of `nums[0]` and `nums[1]` is `3 + 3 = 6`, which equals the target. Therefore, the indices `[0, 1]` are returned.",
            },
        ],
        "follow_up": "Can you come up with an algorithm that is less than `O(n²)` time complexity?",
        "description": (
            "You are given an array of integers `nums` and an integer `target`, return *indices of the two numbers such that they add up to `target`*.\n\n"
            "You may assume that each input would have **exactly one solution**, and you may not use the *same* element twice.\n\n"
            "You can return the answer in any order."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def twoSum(self, nums: list[int], target: int) -> list[int]:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @param {number} target\n * @return {number[]}\n */\nvar twoSum = function(nums, target) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public int[] twoSum(int[] nums, int target) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> twoSum(vector<int>& nums, int target) {\n        \n    }\n};\n",
        },
        "sample_tests": [
            {"input": "2 7 11 15\n9", "expected": "0 1"},
            {"input": "3 2 4\n6", "expected": "1 2"},
        ],
        "hidden_tests": [
            {"input": "3 3\n6", "expected": "0 1"},
        ],
    },
    {
        "id": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": "Medium",
        "acceptance_rate": 62.4,
        "tags": ["Stack", "String"],
        "constraints": ["1 <= len(s) <= 10^5", "s contains only ()[]{}"],
        "examples": [
            {
                "input": "()[]{}",
                "output": "true",
                "display_input": 's = "()[]{}"',
                "display_output": "true",
                "explanation": "Every opening bracket is closed in the exact matching order.",
            },
            {
                "input": "(]",
                "output": "false",
                "display_input": 's = "(]"',
                "display_output": "false",
                "explanation": "The `(` bracket is mismatched with `]`.",
            },
        ],
        "description": (
            "Given a string `s` containing just the characters `'('`, `')'`, `'{'`, `'}'`, `'['` and `']'`, "
            "determine if the input string is *valid*.\n\n"
            "An input string is valid if open brackets are closed by the **same type** of brackets "
            "and in the **correct order**, and every close bracket has a corresponding open bracket."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def isValid(self, s: str) -> bool:\n        \n",
            "javascript": "/**\n * @param {string} s\n * @return {boolean}\n */\nvar isValid = function(s) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public boolean isValid(String s) {\n        \n    }\n}\n",
            "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isValid(string s) {\n        \n    }\n};\n",
        },
        "sample_tests": [
            {"input": "()[]{}", "expected": "true"},
            {"input": "(]", "expected": "false"},
        ],
        "hidden_tests": [
            {"input": "([{}])", "expected": "true"},
            {"input": "(((", "expected": "false"},
        ],
    },
    {
        "id": "reverse-string",
        "title": "Reverse String",
        "difficulty": "Easy",
        "acceptance_rate": 89.4,
        "tags": ["String", "Two Pointers"],
        "constraints": ["1 <= s.length <= 10^5"],
        "examples": [
            {
                "input": "hello",
                "output": "olleh",
                "display_input": 's = "hello"',
                "display_output": '"olleh"',
                "explanation": "Reversing every character in `\"hello\"` gives `\"olleh\"`.",
            },
        ],
        "description": (
            "Write a function that reverses a string `s` and returns the reversed string.\n\n"
            "Try solving it in `O(n)` time with two pointers."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def reverseString(self, s: str) -> str:\n        \n",
            "javascript": "/**\n * @param {string} s\n * @return {string}\n */\nvar reverseString = function(s) {\n    \n};\n",
            "java": "class Solution {\n    public String reverseString(String s) {\n        \n    }\n}\n",
            "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    string reverseString(string s) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "hello", "expected": "olleh"}],
        "hidden_tests": [{"input": "abcd", "expected": "dcba"}],
    },
    {
        "id": "palindrome-check",
        "title": "Palindrome Check",
        "difficulty": "Easy",
        "acceptance_rate": 84.2,
        "tags": ["String"],
        "constraints": ["1 <= s.length <= 10^5"],
        "examples": [
            {
                "input": "level",
                "output": "true",
                "display_input": 's = "level"',
                "display_output": "true",
                "explanation": "`\"level\"` reads the same forwards and backwards.",
            },
        ],
        "description": (
            "Given a string `s`, return `true` if it is a *palindrome*, or `false` otherwise.\n\n"
            "A palindrome reads identically from left to right and from right to left."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def isPalindrome(self, s: str) -> bool:\n        \n",
            "javascript": "/**\n * @param {string} s\n * @return {boolean}\n */\nvar isPalindrome = function(s) {\n    \n};\n",
            "java": "class Solution {\n    public boolean isPalindrome(String s) {\n        \n    }\n}\n",
            "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isPalindrome(string s) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "level", "expected": "true"}],
        "hidden_tests": [{"input": "hello", "expected": "false"}],
    },
    {
        "id": "max-of-three",
        "title": "Maximum of Three Numbers",
        "difficulty": "Easy",
        "acceptance_rate": 92.1,
        "tags": ["Math"],
        "constraints": ["-10^9 <= a, b, c <= 10^9"],
        "examples": [
            {
                "input": "2 9 5",
                "output": "9",
                "display_input": "a = 2, b = 9, c = 5",
                "display_output": "9",
                "explanation": "Among `2`, `9`, and `5`, the largest value is `9`.",
            },
        ],
        "description": "Given three integers `a`, `b`, and `c`, return the **maximum** value among them.",
        "starter_codes": {
            "python": "class Solution:\n    def maxOfThree(self, a: int, b: int, c: int) -> int:\n        \n",
            "javascript": "/**\n * @param {number} a\n * @param {number} b\n * @param {number} c\n * @return {number}\n */\nvar maxOfThree = function(a, b, c) {\n    \n};\n",
            "java": "class Solution {\n    public int maxOfThree(int a, int b, int c) {\n        \n    }\n}\n",
            "cpp": "class Solution {\npublic:\n    int maxOfThree(int a, int b, int c) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "2 9 5", "expected": "9"}],
        "hidden_tests": [{"input": "-1 -4 -3", "expected": "-1"}],
    },
    {
        "id": "sum-array",
        "title": "Sum of Array",
        "difficulty": "Easy",
        "acceptance_rate": 90.7,
        "tags": ["Array"],
        "constraints": ["1 <= nums.length <= 10^5"],
        "examples": [
            {
                "input": "1 2 3 4",
                "output": "10",
                "display_input": "nums = [1,2,3,4]",
                "display_output": "10",
                "explanation": "`1 + 2 + 3 + 4 = 10`.",
            },
        ],
        "description": "Given an integer array `nums`, return the **total sum** of all elements in `nums`.",
        "starter_codes": {
            "python": "class Solution:\n    def sumArray(self, nums: list[int]) -> int:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar sumArray = function(nums) {\n    \n};\n",
            "java": "class Solution {\n    public int sumArray(int[] nums) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int sumArray(vector<int>& nums) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "1 2 3 4", "expected": "10"}],
        "hidden_tests": [{"input": "5 5 5", "expected": "15"}],
    },
    {
        "id": "count-vowels",
        "title": "Count Vowels",
        "difficulty": "Easy",
        "acceptance_rate": 83.5,
        "tags": ["String"],
        "constraints": ["1 <= s.length <= 10^5"],
        "examples": [
            {
                "input": "hello",
                "output": "2",
                "display_input": 's = "hello"',
                "display_output": "2",
                "explanation": "The vowels in `\"hello\"` are `e` and `o`.",
            },
        ],
        "description": "Given a string `s`, return the count of vowels (`a`, `e`, `i`, `o`, `u`) in `s`.",
        "starter_codes": {
            "python": "class Solution:\n    def countVowels(self, s: str) -> int:\n        \n",
            "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar countVowels = function(s) {\n    \n};\n",
            "java": "class Solution {\n    public int countVowels(String s) {\n        \n    }\n}\n",
            "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int countVowels(string s) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "hello", "expected": "2"}],
        "hidden_tests": [{"input": "rhythm", "expected": "0"}],
    },
    {
        "id": "factorial-number",
        "title": "Factorial Number",
        "difficulty": "Easy",
        "acceptance_rate": 79.8,
        "tags": ["Math", "Recursion"],
        "constraints": ["0 <= n <= 12"],
        "examples": [
            {
                "input": "5",
                "output": "120",
                "display_input": "n = 5",
                "display_output": "120",
                "explanation": "`5! = 5 × 4 × 3 × 2 × 1 = 120`.",
            },
        ],
        "description": "Given a non-negative integer `n`, return the factorial `n!`.\n\nBy convention, `0! = 1`.",
        "starter_codes": {
            "python": "class Solution:\n    def factorial(self, n: int) -> int:\n        \n",
            "javascript": "/**\n * @param {number} n\n * @return {number}\n */\nvar factorial = function(n) {\n    \n};\n",
            "java": "class Solution {\n    public int factorial(int n) {\n        \n    }\n}\n",
            "cpp": "class Solution {\npublic:\n    int factorial(int n) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "5", "expected": "120"}],
        "hidden_tests": [{"input": "0", "expected": "1"}],
    },
    {
        "id": "fibonacci-nth",
        "title": "Nth Fibonacci",
        "difficulty": "Easy",
        "acceptance_rate": 74.9,
        "tags": ["DP", "Math"],
        "constraints": ["0 <= n <= 40"],
        "examples": [
            {
                "input": "7",
                "output": "13",
                "display_input": "n = 7",
                "display_output": "13",
                "explanation": "The Fibonacci sequence starts `0, 1, 1, 2, 3, 5, 8, 13`.",
            },
        ],
        "description": "The **Fibonacci numbers** form a sequence such that `F(0) = 0`, `F(1) = 1`, and `F(n) = F(n - 1) + F(n - 2)` for `n > 1`.\n\nGiven `n`, calculate `F(n)`.",
        "starter_codes": {
            "python": "class Solution:\n    def fib(self, n: int) -> int:\n        \n",
            "javascript": "/**\n * @param {number} n\n * @return {number}\n */\nvar fib = function(n) {\n    \n};\n",
            "java": "class Solution {\n    public int fib(int n) {\n        \n    }\n}\n",
            "cpp": "class Solution {\npublic:\n    int fib(int n) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "7", "expected": "13"}],
        "hidden_tests": [{"input": "10", "expected": "55"}],
    },
    {
        "id": "binary-search-index",
        "title": "Binary Search Index",
        "difficulty": "Easy",
        "acceptance_rate": 71.5,
        "tags": ["Binary Search", "Array"],
        "constraints": ["1 <= nums.length <= 10^4", "nums is sorted in ascending order."],
        "follow_up": "Can you solve this in `O(log n)` runtime complexity?",
        "examples": [
            {
                "input": "1 3 5 7 9\n7",
                "output": "3",
                "display_input": "nums = [1,3,5,7,9], target = 7",
                "display_output": "3",
                "explanation": "`7` exists in `nums` and its 0-based index is `3`.",
            },
        ],
        "description": (
            "Given an array of integers `nums` which is sorted in **ascending order**, and an integer `target`, "
            "write a function to search `target` in `nums`.\n\n"
            "If `target` exists, return its index. Otherwise, return `-1`."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def search(self, nums: list[int], target: int) -> int:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @param {number} target\n * @return {number}\n */\nvar search = function(nums, target) {\n    \n};\n",
            "java": "class Solution {\n    public int search(int[] nums, int target) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int search(vector<int>& nums, int target) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "1 3 5 7 9\n7", "expected": "3"}],
        "hidden_tests": [{"input": "1 2 4 8\n3", "expected": "-1"}],
    },
    {
        "id": "merge-two-sorted",
        "title": "Merge Two Sorted Arrays",
        "difficulty": "Medium",
        "acceptance_rate": 68.8,
        "tags": ["Array", "Two Pointers"],
        "constraints": ["Both `list1` and `list2` are sorted in non-decreasing order."],
        "examples": [
            {
                "input": "1 3 5\n2 4 6",
                "output": "1 2 3 4 5 6",
                "display_input": "list1 = [1,3,5], list2 = [2,4,6]",
                "display_output": "[1,2,3,4,5,6]",
                "explanation": "Merging both sorted arrays in order produces `[1,2,3,4,5,6]`.",
            },
        ],
        "description": (
            "You are given two integer arrays `list1` and `list2`, each sorted in **non-decreasing order**.\n\n"
            "Merge them into a single sorted array and return the result."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def mergeTwoSorted(self, list1: list[int], list2: list[int]) -> list[int]:\n        \n",
            "javascript": "/**\n * @param {number[]} list1\n * @param {number[]} list2\n * @return {number[]}\n */\nvar mergeTwoSorted = function(list1, list2) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public int[] mergeTwoSorted(int[] list1, int[] list2) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> mergeTwoSorted(vector<int>& list1, vector<int>& list2) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "1 3 5\n2 4 6", "expected": "1 2 3 4 5 6"}],
        "hidden_tests": [{"input": "1 2 2\n2 2 3", "expected": "1 2 2 2 2 3"}],
    },
    {
        "id": "move-zeroes",
        "title": "Move Zeroes",
        "difficulty": "Easy",
        "acceptance_rate": 72.9,
        "tags": ["Array", "Two Pointers"],
        "constraints": ["1 <= nums.length <= 10^5"],
        "examples": [
            {
                "input": "0 1 0 3 12",
                "output": "1 3 12 0 0",
                "display_input": "nums = [0,1,0,3,12]",
                "display_output": "[1,3,12,0,0]",
                "explanation": "All non-zero values stay in order `[1, 3, 12]` followed by the zeroes.",
            },
        ],
        "description": "Given an integer array `nums`, move all `0`'s to the end while maintaining the *relative order* of the non-zero elements, and return the resulting array.",
        "starter_codes": {
            "python": "class Solution:\n    def moveZeroes(self, nums: list[int]) -> list[int]:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @return {number[]}\n */\nvar moveZeroes = function(nums) {\n    \n};\n",
            "java": "class Solution {\n    public int[] moveZeroes(int[] nums) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> moveZeroes(vector<int>& nums) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "0 1 0 3 12", "expected": "1 3 12 0 0"}],
        "hidden_tests": [{"input": "0 0 1", "expected": "1 0 0"}],
    },
    {
        "id": "anagram-check",
        "title": "Valid Anagram",
        "difficulty": "Easy",
        "acceptance_rate": 80.2,
        "tags": ["Hash Map", "String"],
        "constraints": ["1 <= s.length, t.length <= 5 * 10^4", "s and t consist of lowercase English letters."],
        "examples": [
            {
                "input": "anagram\nnagaram",
                "output": "true",
                "display_input": 's = "anagram", t = "nagaram"',
                "display_output": "true",
                "explanation": "Both strings contain the exact same character frequencies.",
            },
        ],
        "description": (
            "Given two strings `s` and `t`, return `true` if `t` is an *anagram* of `s`, "
            "and `false` otherwise.\n\n"
            "An anagram uses all the original letters **exactly once**."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def isAnagram(self, s: str, t: str) -> bool:\n        \n",
            "javascript": "/**\n * @param {string} s\n * @param {string} t\n * @return {boolean}\n */\nvar isAnagram = function(s, t) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public boolean isAnagram(String s, String t) {\n        \n    }\n}\n",
            "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    bool isAnagram(string s, string t) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "anagram\nnagaram", "expected": "true"}],
        "hidden_tests": [{"input": "rat\ncar", "expected": "false"}],
    },
    {
        "id": "first-unique-char",
        "title": "First Unique Character",
        "difficulty": "Easy",
        "acceptance_rate": 66.1,
        "tags": ["Hash Map", "String"],
        "constraints": ["1 <= s.length <= 10^5"],
        "examples": [
            {
                "input": "leetcode",
                "output": "0",
                "display_input": 's = "leetcode"',
                "display_output": "0",
                "explanation": "The character `'l'` at index `0` is the first character that never repeats.",
            },
        ],
        "description": "Given a string `s`, find the *first non-repeating character* in it and return its 0-based index.\n\nIf it does not exist, return `-1`.",
        "starter_codes": {
            "python": "class Solution:\n    def firstUniqChar(self, s: str) -> int:\n        \n",
            "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar firstUniqChar = function(s) {\n    \n};\n",
            "java": "class Solution {\n    public int firstUniqChar(String s) {\n        \n    }\n}\n",
            "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int firstUniqChar(string s) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "leetcode", "expected": "0"}],
        "hidden_tests": [{"input": "aabb", "expected": "-1"}],
    },
    {
        "id": "longest-common-prefix",
        "title": "Longest Common Prefix",
        "difficulty": "Easy",
        "acceptance_rate": 64.9,
        "tags": ["String"],
        "constraints": ["1 <= strs.length <= 200", "strs[i] consists of lowercase English letters."],
        "examples": [
            {
                "input": "flower flow flight",
                "output": "fl",
                "display_input": 'strs = ["flower","flow","flight"]',
                "display_output": '"fl"',
                "explanation": "All three strings share the prefix `\"fl\"`.",
            },
        ],
        "description": "Write a function to find the *longest common prefix* string amongst an array of strings `strs`.\n\nIf there is no common prefix, return an empty string `\"\"`.",
        "starter_codes": {
            "python": "class Solution:\n    def longestCommonPrefix(self, strs: list[str]) -> str:\n        \n",
            "javascript": "/**\n * @param {string[]} strs\n * @return {string}\n */\nvar longestCommonPrefix = function(strs) {\n    \n};\n",
            "java": "class Solution {\n    public String longestCommonPrefix(String[] strs) {\n        \n    }\n}\n",
            "cpp": "#include <string>\n#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    string longestCommonPrefix(vector<string>& strs) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "flower flow flight", "expected": "fl"}],
        "hidden_tests": [{"input": "dog racecar car", "expected": ""}],
    },
    {
        "id": "product-except-self",
        "title": "Product of Array Except Self",
        "difficulty": "Medium",
        "acceptance_rate": 58.7,
        "tags": ["Array", "Prefix"],
        "constraints": ["2 <= nums.length <= 10^5", "You must not use the division operation."],
        "follow_up": "Can you solve this in `O(n)` time and `O(1)` extra space (excluding the output array)?",
        "examples": [
            {
                "input": "1 2 3 4",
                "output": "24 12 8 6",
                "display_input": "nums = [1,2,3,4]",
                "display_output": "[24,12,8,6]",
                "explanation": "Each output slot holds the product of all elements except the one at that index.",
            },
        ],
        "description": "Given an integer array `nums`, return an array `answer` such that `answer[i]` is equal to the product of all the elements of `nums` except `nums[i]`.\n\nWrite an algorithm that runs in `O(n)` time and **without using the division operation**.",
        "starter_codes": {
            "python": "class Solution:\n    def productExceptSelf(self, nums: list[int]) -> list[int]:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @return {number[]}\n */\nvar productExceptSelf = function(nums) {\n    \n};\n",
            "java": "class Solution {\n    public int[] productExceptSelf(int[] nums) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<int> productExceptSelf(vector<int>& nums) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "1 2 3 4", "expected": "24 12 8 6"}],
        "hidden_tests": [{"input": "-1 1 0 -3 3", "expected": "0 0 9 0 0"}],
    },
    {
        "id": "majority-element",
        "title": "Majority Element",
        "difficulty": "Easy",
        "acceptance_rate": 77.6,
        "tags": ["Array", "Voting"],
        "constraints": ["The majority element always exists in the array."],
        "follow_up": "Can you solve this in `O(n)` time and `O(1)` space?",
        "examples": [
            {
                "input": "3 2 3",
                "output": "3",
                "display_input": "nums = [3,2,3]",
                "display_output": "3",
                "explanation": "`3` appears `2` times, which is more than `⌊3 / 2⌋ = 1`.",
            },
        ],
        "description": "Given an array `nums` of size `n`, return the *majority element*.\n\nThe majority element is the element that appears more than `⌊n / 2⌋` times.",
        "starter_codes": {
            "python": "class Solution:\n    def majorityElement(self, nums: list[int]) -> int:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar majorityElement = function(nums) {\n    \n};\n",
            "java": "class Solution {\n    public int majorityElement(int[] nums) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int majorityElement(vector<int>& nums) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "3 2 3", "expected": "3"}],
        "hidden_tests": [{"input": "2 2 1 1 1 2 2", "expected": "2"}],
    },
    {
        "id": "max-subarray-sum",
        "title": "Maximum Subarray Sum",
        "difficulty": "Medium",
        "acceptance_rate": 61.8,
        "tags": ["Array", "DP"],
        "constraints": ["1 <= nums.length <= 10^5"],
        "follow_up": "Can you solve it using an `O(n)` single-pass approach?",
        "examples": [
            {
                "input": "-2 1 -3 4 -1 2 1 -5 4",
                "output": "6",
                "display_input": "nums = [-2,1,-3,4,-1,2,1,-5,4]",
                "display_output": "6",
                "explanation": "The subarray `[4,-1,2,1]` has the largest sum `6`.",
            },
        ],
        "description": "Given an integer array `nums`, find the *contiguous subarray* with the **largest sum**, and return its sum.",
        "starter_codes": {
            "python": "class Solution:\n    def maxSubArray(self, nums: list[int]) -> int:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @return {number}\n */\nvar maxSubArray = function(nums) {\n    \n};\n",
            "java": "class Solution {\n    public int maxSubArray(int[] nums) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxSubArray(vector<int>& nums) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "-2 1 -3 4 -1 2 1 -5 4", "expected": "6"}],
        "hidden_tests": [{"input": "1", "expected": "1"}],
    },
    {
        "id": "climbing-stairs",
        "title": "Climbing Stairs",
        "difficulty": "Easy",
        "acceptance_rate": 73.1,
        "tags": ["DP"],
        "constraints": ["1 <= n <= 45"],
        "examples": [
            {
                "input": "3",
                "output": "3",
                "display_input": "n = 3",
                "display_output": "3",
                "explanation": "There are three ways to climb to the top: `1+1+1`, `1+2`, and `2+1`.",
            },
        ],
        "description": "You are climbing a staircase. It takes `n` steps to reach the top.\n\nEach time you can either climb `1` or `2` steps. In how many *distinct ways* can you climb to the top?",
        "starter_codes": {
            "python": "class Solution:\n    def climbStairs(self, n: int) -> int:\n        \n",
            "javascript": "/**\n * @param {number} n\n * @return {number}\n */\nvar climbStairs = function(n) {\n    \n};\n",
            "java": "class Solution {\n    public int climbStairs(int n) {\n        \n    }\n}\n",
            "cpp": "class Solution {\npublic:\n    int climbStairs(int n) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "3", "expected": "3"}],
        "hidden_tests": [{"input": "5", "expected": "8"}],
    },
    {
        "id": "coin-change-min",
        "title": "Coin Change Minimum Coins",
        "difficulty": "Medium",
        "acceptance_rate": 52.4,
        "tags": ["DP"],
        "constraints": ["1 <= coins.length <= 12", "0 <= amount <= 10^4"],
        "examples": [
            {
                "input": "1 2 5\n11",
                "output": "3",
                "display_input": "coins = [1,2,5], amount = 11",
                "display_output": "3",
                "explanation": "`11 = 5 + 5 + 1`, using `3` coins in total.",
            },
        ],
        "description": (
            "You are given an integer array `coins` representing coins of different denominations "
            "and an integer `amount` representing a total amount of money.\n\n"
            "Return the **fewest number of coins** needed to make up that amount. "
            "If that amount cannot be made up by any combination, return `-1`."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def coinChange(self, coins: list[int], amount: int) -> int:\n        \n",
            "javascript": "/**\n * @param {number[]} coins\n * @param {number} amount\n * @return {number}\n */\nvar coinChange = function(coins, amount) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public int coinChange(int[] coins, int amount) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int coinChange(vector<int>& coins, int amount) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "1 2 5\n11", "expected": "3"}],
        "hidden_tests": [{"input": "2\n3", "expected": "-1"}],
    },
    {
        "id": "longest-substring-no-repeat",
        "title": "Longest Substring Without Repeating",
        "difficulty": "Medium",
        "acceptance_rate": 49.6,
        "tags": ["Sliding Window", "String"],
        "constraints": ["0 <= s.length <= 10^5"],
        "examples": [
            {
                "input": "abcabcbb",
                "output": "3",
                "display_input": 's = "abcabcbb"',
                "display_output": "3",
                "explanation": "The longest substring without repeating characters is `\"abc\"`, with length `3`.",
            },
        ],
        "description": (
            "Given a string `s`, find the length of the **longest substring** "
            "without *repeating characters*."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def lengthOfLongestSubstring(self, s: str) -> int:\n        \n",
            "javascript": "/**\n * @param {string} s\n * @return {number}\n */\nvar lengthOfLongestSubstring = function(s) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public int lengthOfLongestSubstring(String s) {\n        \n    }\n}\n",
            "cpp": "#include <string>\nusing namespace std;\n\nclass Solution {\npublic:\n    int lengthOfLongestSubstring(string s) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "abcabcbb", "expected": "3"}],
        "hidden_tests": [{"input": "bbbbb", "expected": "1"}],
    },
    {
        "id": "group-anagrams",
        "title": "Group Anagrams",
        "difficulty": "Medium",
        "acceptance_rate": 57.2,
        "tags": ["Hash Map", "String"],
        "constraints": ["1 <= strs.length <= 10^4", "Each word contains lowercase English letters."],
        "examples": [
            {
                "input": "eat tea tan ate nat bat",
                "output": "ate eat tea|nat tan|bat",
                "display_input": 'strs = ["eat","tea","tan","ate","nat","bat"]',
                "display_output": '[["ate","eat","tea"],["nat","tan"],["bat"]]',
                "explanation": "Words with identical letter counts are grouped together, sorted internally, then groups are ordered by descending size and first word.",
            },
        ],
        "description": (
            "Given an array of strings `strs`, group the *anagrams* together.\n\n"
            "Return the list of anagram groups (each group sorted alphabetically, groups sorted by descending size, then first word)."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def groupAnagrams(self, strs: list[str]) -> list[list[str]]:\n        \n",
            "javascript": "/**\n * @param {string[]} strs\n * @return {string[][]}\n */\nvar groupAnagrams = function(strs) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public List<List<String>> groupAnagrams(String[] strs) {\n        \n    }\n}\n",
            "cpp": "#include <string>\n#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    vector<vector<string>> groupAnagrams(vector<string>& strs) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "eat tea tan ate nat bat", "expected": "ate eat tea|nat tan|bat"}],
        "hidden_tests": [{"input": "ab ba abc", "expected": "ab ba|abc"}],
    },
    {
        "id": "kth-largest-element",
        "title": "Kth Largest Element",
        "difficulty": "Medium",
        "acceptance_rate": 63.7,
        "tags": ["Heap", "Array"],
        "constraints": ["1 <= k <= nums.length <= 10^5"],
        "examples": [
            {
                "input": "3 2 1 5 6 4\n2",
                "output": "5",
                "display_input": "nums = [3,2,1,5,6,4], k = 2",
                "display_output": "5",
                "explanation": "Sorting descending gives `[6,5,4,3,2,1]`, so the 2nd largest element is `5`.",
            },
        ],
        "description": (
            "Given an integer array `nums` and an integer `k`, return the `k`-th **largest element** in the array.\n\n"
            "Note that it is the `k`-th largest element in *sorted order*, not the `k`-th distinct element."
        ),
        "starter_codes": {
            "python": "class Solution:\n    def findKthLargest(self, nums: list[int], k: int) -> int:\n        \n",
            "javascript": "/**\n * @param {number[]} nums\n * @param {number} k\n * @return {number}\n */\nvar findKthLargest = function(nums, k) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass Solution {\n    public int findKthLargest(int[] nums, int k) {\n        \n    }\n}\n",
            "cpp": "#include <vector>\nusing namespace std;\n\nclass Solution {\npublic:\n    int findKthLargest(vector<int>& nums, int k) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "3 2 1 5 6 4\n2", "expected": "5"}],
        "hidden_tests": [{"input": "3 2 3 1 2 4 5 5 6\n4", "expected": "4"}],
    },
    {
        "id": "lru-cache-ops",
        "title": "LRU Cache Operations",
        "difficulty": "Hard",
        "acceptance_rate": 41.3,
        "tags": ["Design", "Hash Map"],
        "constraints": ["1 <= capacity <= 3000", "0 <= key, value <= 10^4"],
        "description": (
            "Design a data structure that follows the constraints of a **Least Recently Used (LRU) cache**.\n\n"
            "Implement the `LRUCache` class with `get(key)` (returns the value or `-1`) and `put(key, value)` "
            "(inserts/updates and evicts the least recently used key when capacity is exceeded), both in `O(1)` average time."
        ),
        "examples": [
            {
                "input": "2\nput 1 1\nput 2 2\nget 1\nput 3 3\nget 2",
                "output": "1 -1",
                "display_input": 'capacity = 2, ops = [put(1,1), put(2,2), get(1), put(3,3), get(2)]',
                "display_output": "[1, -1]",
                "explanation": "`get(1)` returns `1` and marks key `1` recently used; `put(3,3)` evicts key `2`, so `get(2)` returns `-1`.",
            },
        ],
        "starter_codes": {
            "python": "class LRUCache:\n    def __init__(self, capacity: int):\n        \n\n    def get(self, key: int) -> int:\n        \n\n    def put(self, key: int, value: int) -> None:\n        \n",
            "javascript": "/**\n * @param {number} capacity\n */\nvar LRUCache = function(capacity) {\n    \n};\n\nLRUCache.prototype.get = function(key) {\n    \n};\n\nLRUCache.prototype.put = function(key, value) {\n    \n};\n",
            "java": "import java.util.*;\n\nclass LRUCache {\n    public LRUCache(int capacity) {\n        \n    }\n    public int get(int key) {\n        return -1;\n    }\n    public void put(int key, int value) {\n        \n    }\n}\n",
            "cpp": "#include <list>\n#include <unordered_map>\nusing namespace std;\n\nclass LRUCache {\npublic:\n    LRUCache(int capacity) {\n        \n    }\n    int get(int key) {\n        return -1;\n    }\n    void put(int key, int value) {\n        \n    }\n};\n",
        },
        "sample_tests": [{"input": "2\nput 1 1\nput 2 2\nget 1\nput 3 3\nget 2", "expected": "1 -1"}],
        "hidden_tests": [{"input": "1\nput 1 1\nput 2 2\nget 1\nget 2", "expected": "-1 2"}],
    },
]

from services.coding.problem_bank_extra import EXTRA_PROBLEMS

DEFAULT_PROBLEMS.extend(EXTRA_PROBLEMS)


_CODING_SCHEMA_KEYS: set[str] = set()


def _conn():
    key = db.get_database_url() or db.get_sqlite_path()
    if key not in _CODING_SCHEMA_KEYS:
        _CODING_SCHEMA_KEYS.add(key)
        try:
            init_coding_tables()
        except Exception:
            _CODING_SCHEMA_KEYS.discard(key)
    return db.get_conn()


def reset_submission_ts_cache() -> None:
    global _SUBMISSION_TS_COL_CACHE, _SUBMISSION_TS_CACHE_READY, _SUBMISSION_TS_WARNED
    _SUBMISSION_TS_COL_CACHE = ""
    _SUBMISSION_TS_CACHE_READY = False
    _SUBMISSION_TS_WARNED = False


def submission_ts_column(conn=None) -> str:
    global _SUBMISSION_TS_COL_CACHE, _SUBMISSION_TS_CACHE_READY, _SUBMISSION_TS_WARNED
    if _SUBMISSION_TS_CACHE_READY:
        return _SUBMISSION_TS_COL_CACHE

    close_after = False
    if conn is None:
        conn = _conn()
        close_after = True
    try:
        cols = set(db.list_columns(conn, "coding_submissions"))
        if "created_ts" in cols:
            _SUBMISSION_TS_COL_CACHE = "created_ts"
        elif "ts" in cols:
            _SUBMISSION_TS_COL_CACHE = "ts"
        else:
            _SUBMISSION_TS_COL_CACHE = ""
            if not _SUBMISSION_TS_WARNED:
                print("WARN: coding_submissions has neither created_ts nor ts; using safe defaults.")
                _SUBMISSION_TS_WARNED = True
        _SUBMISSION_TS_CACHE_READY = True
        return _SUBMISSION_TS_COL_CACHE
    finally:
        if close_after:
            conn.close()


def _json_load(raw: str, fallback: Any):
    try:
        return json.loads(raw or "")
    except Exception:
        return fallback


def _ensure_column(conn, table: str, col: str, ddl: str) -> None:
    parts = (ddl or "").strip().split(None, 1)
    col_type = parts[1] if len(parts) > 1 else "TEXT"
    db.ensure_column(conn, table, col, col_type)


def init_coding_tables() -> None:
    reset_submission_ts_cache()
    conn = db.get_conn()
    try:
        _init_coding_tables_with_conn(conn)
    finally:
        conn.close()
    reset_submission_ts_cache()


def _init_coding_tables_with_conn(conn) -> None:
    cur = conn.cursor()
    id_col = db.id_pk_col()
    db.execute(cur,
        """
        CREATE TABLE IF NOT EXISTS coding_problems(
            id TEXT PRIMARY KEY,
            title TEXT,
            difficulty TEXT,
            description TEXT,
            tags_json TEXT,
            constraints_json TEXT,
            examples_json TEXT,
            sample_tests_json TEXT,
            hidden_tests_json TEXT,
            starter_py TEXT,
            starter_js TEXT,
            starter_java TEXT,
            starter_cpp TEXT,
            created_ts INTEGER
        )
        """
    )
    _ensure_column(conn, "coding_problems", "starter_java", "starter_java TEXT")
    _ensure_column(conn, "coding_problems", "starter_cpp", "starter_cpp TEXT")
    _ensure_column(conn, "coding_problems", "entry_fn", "entry_fn TEXT")
    _ensure_column(conn, "coding_problems", "io_shape", "io_shape TEXT")
    _ensure_column(conn, "coding_problems", "status", "status TEXT DEFAULT 'published'")
    _ensure_column(conn, "coding_problems", "source_note", "source_note TEXT")
    _ensure_column(conn, "coding_problems", "hints_json", "hints_json TEXT")
    _ensure_column(conn, "coding_problems", "editorial_json", "editorial_json TEXT")

    db.execute(
        cur,
        """
        CREATE TABLE IF NOT EXISTS coding_search_misses(
            query_norm TEXT PRIMARY KEY,
            query_sample TEXT,
            miss_count INTEGER DEFAULT 1,
            last_seen_ts INTEGER
        )
        """,
    )

    db.execute(cur,
        f"""
        CREATE TABLE IF NOT EXISTS coding_submissions(
            id {id_col},
            problem_id TEXT,
            language TEXT,
            mode TEXT,
            status TEXT,
            passed INTEGER,
            total INTEGER,
            runtime_ms REAL,
            user_email TEXT,
            created_ts INTEGER
        )
        """
    )
    _ensure_column(conn, "coding_submissions", "user_email", "user_email TEXT")
    _ensure_column(conn, "coding_submissions", "explanation", "explanation TEXT")
    _ensure_column(conn, "coding_submissions", "session_idem", "session_idem TEXT")
    _ensure_column(conn, "coding_submissions", "created_ts", "created_ts INTEGER")
    cols = set(db.list_columns(conn, "coding_submissions"))
    if "created_ts" in cols and "ts" in cols:
        db.execute(
            cur,
            "UPDATE coding_submissions SET created_ts=ts WHERE (created_ts IS NULL OR created_ts=0) AND ts IS NOT NULL",
        )
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_coding_submissions_user_created ON coding_submissions(user_email, created_ts)")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_coding_submissions_user_status ON coding_submissions(user_email, status)")
    if "ts" in cols:
        db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_coding_submissions_user_ts ON coding_submissions(user_email, ts)")

    db.execute(
        cur,
        """
        CREATE TABLE IF NOT EXISTS coding_problem_versions(
            id TEXT PRIMARY KEY,
            problem_id TEXT,
            version_no INTEGER,
            changed_ts INTEGER,
            payload_json TEXT
        )
        """,
    )
    db.execute(
        cur,
        """
        CREATE TABLE IF NOT EXISTS coding_idempotency(
            idem_key TEXT PRIMARY KEY,
            user_email TEXT,
            problem_id TEXT,
            language TEXT,
            mode TEXT,
            response_json TEXT,
            created_ts INTEGER
        )
        """,
    )
    db.execute(
        cur,
        f"""
        CREATE TABLE IF NOT EXISTS coding_attempt_timeline(
            id {id_col},
            user_email TEXT,
            problem_id TEXT,
            language TEXT,
            mode TEXT,
            status TEXT,
            passed INTEGER,
            total INTEGER,
            runtime_ms REAL,
            code_hash TEXT,
            code_size INTEGER,
            code_preview TEXT,
            explanation TEXT,
            failure_reason TEXT,
            result_json TEXT,
            created_ts INTEGER
        )
        """,
    )
    _ensure_column(conn, "coding_attempt_timeline", "code_hash", "code_hash TEXT")
    _ensure_column(conn, "coding_attempt_timeline", "code_size", "code_size INTEGER")
    _ensure_column(conn, "coding_attempt_timeline", "code_preview", "code_preview TEXT")
    _ensure_column(conn, "coding_attempt_timeline", "explanation", "explanation TEXT")
    _ensure_column(conn, "coding_attempt_timeline", "failure_reason", "failure_reason TEXT")
    _ensure_column(conn, "coding_attempt_timeline", "result_json", "result_json TEXT")
    _ensure_column(conn, "coding_attempt_timeline", "created_ts", "created_ts INTEGER")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_timeline_user_problem_ts ON coding_attempt_timeline(user_email, problem_id, created_ts)")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_timeline_user_ts ON coding_attempt_timeline(user_email, created_ts)")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_timeline_problem_hash ON coding_attempt_timeline(problem_id, code_hash)")

    db.execute(
        cur,
        """
        CREATE TABLE IF NOT EXISTS coding_judge_jobs(
            job_id TEXT PRIMARY KEY,
            user_email TEXT,
            problem_id TEXT,
            language TEXT,
            mode TEXT,
            code_text TEXT,
            custom_input TEXT,
            explanation TEXT,
            idem_key TEXT,
            timed_mode TEXT,
            status TEXT,
            result_json TEXT,
            error_text TEXT,
            created_ts INTEGER,
            updated_ts INTEGER
        )
        """,
    )
    _ensure_column(conn, "coding_judge_jobs", "custom_input", "custom_input TEXT")
    _ensure_column(conn, "coding_judge_jobs", "explanation", "explanation TEXT")
    _ensure_column(conn, "coding_judge_jobs", "idem_key", "idem_key TEXT")
    _ensure_column(conn, "coding_judge_jobs", "timed_mode", "timed_mode TEXT")
    _ensure_column(conn, "coding_judge_jobs", "status", "status TEXT")
    _ensure_column(conn, "coding_judge_jobs", "result_json", "result_json TEXT")
    _ensure_column(conn, "coding_judge_jobs", "error_text", "error_text TEXT")
    _ensure_column(conn, "coding_judge_jobs", "updated_ts", "updated_ts INTEGER")
    db.execute(cur, "CREATE INDEX IF NOT EXISTS idx_judge_jobs_user_status_ts ON coding_judge_jobs(user_email, status, created_ts)")

    conn.commit()


import threading

_CUSTOM_PROBLEMS_CACHE_TTL_SEC = 120.0
_custom_problems_cache_lock = threading.Lock()
_custom_problems_cache: Optional[tuple[float, list[dict[str, Any]]]] = None


def invalidate_custom_problems_cache() -> None:
    global _custom_problems_cache
    with _custom_problems_cache_lock:
        _custom_problems_cache = None


def _load_custom_problem_rows() -> list[dict[str, Any]]:
    global _custom_problems_cache
    now = time.monotonic()
    with _custom_problems_cache_lock:
        cached = _custom_problems_cache
        if cached is not None and (now - cached[0]) < _CUSTOM_PROBLEMS_CACHE_TTL_SEC:
            return list(cached[1])
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(cur,
            """
            SELECT id,title,difficulty,description,tags_json,constraints_json,examples_json,
                   sample_tests_json,hidden_tests_json,starter_py,starter_js,starter_java,starter_cpp,
                   entry_fn,io_shape,status,source_note,hints_json,editorial_json
            FROM coding_problems ORDER BY created_ts DESC
            """
        )
        rows = cur.fetchall()
        acc_rates: dict[str, float] = {}
        try:
            db.execute(
                cur,
                """
                SELECT problem_id,
                       COUNT(*) AS total_cnt,
                       SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS ok_cnt
                FROM coding_submissions
                WHERE mode = 'submit' AND problem_id LIKE 'custom-%'
                GROUP BY problem_id
                """,
            )
            for srow in cur.fetchall():
                if srow and srow[0] and int(srow[1] or 0) > 0:
                    acc_rates[str(srow[0])] = round((int(srow[2] or 0) / int(srow[1])) * 100.0, 1)
        except Exception:
            acc_rates = {}
    finally:
        conn.close()
    parsed: list[dict[str, Any]] = []
    for r in rows:
        row_status = str(r[15] or "published").strip().lower()
        if row_status not in ("", "published"):
            continue
        parsed.append(
            {
                "id": r[0],
                "title": r[1],
                "difficulty": r[2] or "Easy",
                "acceptance_rate": acc_rates.get(str(r[0]), 0.0),
                "tags": _json_load(r[4], []),
                "constraints": _json_load(r[5], []),
                "examples": _json_load(r[6], []),
                "description": r[3] or "",
                "starter_codes": {
                    "python": r[9] or "def solve(input_data: str) -> str:\n    return \"\"\n",
                    "javascript": r[10] or "function solve(inputData) {\n  return \"\";\n}\n",
                    "java": r[11] or "public class Solution {\n  public static String solve(String inputData) {\n    return \"\";\n  }\n}\n",
                    "cpp": r[12] or "#include <bits/stdc++.h>\nusing namespace std;\n\nstring solve(const string& inputData) {\n    return \"\";\n}\n",
                },
                "sample_tests": _json_load(r[7], []),
                "hidden_tests": _json_load(r[8], []),
                "entry_fn": str(r[13] or "").strip(),
                "io_shape": str(r[14] or "").strip(),
                "status": row_status or "published",
                "source_note": str(r[16] or "").strip(),
                "hints": _json_load(r[17], []) if len(r) > 17 else [],
                "editorial": _json_load(r[18], {}) if len(r) > 18 else {},
                "custom": True,
            }
        )
    with _custom_problems_cache_lock:
        _custom_problems_cache = (time.monotonic(), parsed)
    return list(parsed)


def get_all_problems(query: str = "", difficulty: str = "") -> list[dict[str, Any]]:
    problems = list(DEFAULT_PROBLEMS)
    problems.extend(_load_custom_problem_rows())

    q = (query or "").strip().lower()
    d = (difficulty or "").strip().lower()

    if q:
        problems = [
            p for p in problems
            if q in p.get("title", "").lower()
            or q in p.get("description", "").lower()
            or any(q in str(t).lower() for t in p.get("tags", []))
        ]

    if d and d != "all":
        problems = [p for p in problems if p.get("difficulty", "").lower() == d]

    return problems


def get_custom_problems() -> list[dict[str, Any]]:
    return [p for p in get_all_problems() if p.get("custom")]


def get_problem(problem_id: str) -> dict[str, Any]:
    all_problems = get_all_problems()
    for p in all_problems:
        if p["id"] == problem_id:
            return p
    return all_problems[0]


def parse_test_lines(raw: str) -> list[dict[str, str]]:
    tests = []
    for line in (raw or "").splitlines():
        row = line.strip()
        if not row or "|||" not in row:
            continue
        inp, exp = row.split("|||", 1)
        tests.append({"input": inp.strip().replace("\\n", "\n"), "expected": exp.strip().replace("\\n", "\n")})
    return tests


def _starter_defaults() -> dict[str, str]:
    return {
        "python": "def solve(input_data: str) -> str:\n    # Write your solution here\n    return \"\"\n",
        "javascript": "function solve(inputData) {\n  // Write your solution here\n  return \"\";\n}\n",
        "java": "import java.util.*;\n\npublic class Solution {\n  public static String solve(String inputData) {\n    // Write your solution here\n    return \"\";\n  }\n}\n",
        "cpp": "#include <bits/stdc++.h>\nusing namespace std;\n\nstring solve(const string& inputData) {\n    // Write your solution here\n    return \"\";\n}\n",
    }


def add_custom_problem(
    title: str,
    difficulty: str,
    description: str,
    tags: list[str],
    constraints: list[str],
    examples: list[dict[str, str]],
    sample_tests: list[dict[str, str]],
    hidden_tests: list[dict[str, str]],
    starter_py: str,
    starter_js: str,
    starter_java: str,
    starter_cpp: str,
) -> str:
    problem_id = f"custom-{int(time.time() * 1000)}"
    defaults = _starter_defaults()
    conn = _conn()
    cur = conn.cursor()
    db.execute(cur, 
        """
        INSERT INTO coding_problems(
            id,title,difficulty,description,tags_json,constraints_json,examples_json,
            sample_tests_json,hidden_tests_json,starter_py,starter_js,starter_java,starter_cpp,created_ts
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            problem_id,
            title.strip(),
            difficulty.strip() if difficulty.strip() in DIFFICULTIES else "Easy",
            description.strip(),
            json.dumps(tags),
            json.dumps(constraints),
            json.dumps(examples),
            json.dumps(sample_tests),
            json.dumps(hidden_tests),
            starter_py or defaults["python"],
            starter_js or defaults["javascript"],
            starter_java or defaults["java"],
            starter_cpp or defaults["cpp"],
            int(time.time()),
        ),
    )
    conn.commit()
    conn.close()
    invalidate_custom_problems_cache()
    save_problem_version(problem_id)
    return problem_id


def update_custom_problem(
    problem_id: str,
    title: str,
    difficulty: str,
    description: str,
    tags: list[str],
    constraints: list[str],
    examples: list[dict[str, str]],
    sample_tests: list[dict[str, str]],
    hidden_tests: list[dict[str, str]],
    starter_py: str,
    starter_js: str,
    starter_java: str,
    starter_cpp: str,
) -> bool:
    if not str(problem_id).startswith("custom-"):
        return False
    defaults = _starter_defaults()
    conn = _conn()
    cur = conn.cursor()
    db.execute(cur, 
        """
        UPDATE coding_problems
        SET title=?, difficulty=?, description=?, tags_json=?, constraints_json=?, examples_json=?,
            sample_tests_json=?, hidden_tests_json=?, starter_py=?, starter_js=?, starter_java=?, starter_cpp=?
        WHERE id=?
        """,
        (
            title.strip(),
            difficulty.strip() if difficulty.strip() in DIFFICULTIES else "Easy",
            description.strip(),
            json.dumps(tags),
            json.dumps(constraints),
            json.dumps(examples),
            json.dumps(sample_tests),
            json.dumps(hidden_tests),
            starter_py or defaults["python"],
            starter_js or defaults["javascript"],
            starter_java or defaults["java"],
            starter_cpp or defaults["cpp"],
            problem_id,
        ),
    )
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    if changed:
        invalidate_custom_problems_cache()
        save_problem_version(problem_id)
    return changed


def delete_custom_problem(problem_id: str) -> bool:
    if not str(problem_id).startswith("custom-"):
        return False
    conn = _conn()
    cur = conn.cursor()
    db.execute(cur, "DELETE FROM coding_problems WHERE id=?", (problem_id,))
    changed = cur.rowcount > 0
    conn.commit()
    conn.close()
    if changed:
        invalidate_custom_problems_cache()
    return changed


def get_pending_review_problems() -> list[dict[str, Any]]:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT id,title,difficulty,description,tags_json,constraints_json,examples_json,
                   sample_tests_json,hidden_tests_json,starter_py,starter_js,starter_java,starter_cpp,
                   entry_fn,io_shape,status,source_note,created_ts
            FROM coding_problems
            WHERE LOWER(COALESCE(status, 'published')) = 'pending_review'
            ORDER BY created_ts DESC
            """,
        )
        rows = cur.fetchall()
    except Exception:
        return []
    finally:
        conn.close()
    items: list[dict[str, Any]] = []
    for r in rows:
        items.append(
            {
                "id": r[0],
                "title": r[1],
                "difficulty": r[2] or "Medium",
                "tags": _json_load(r[4], []),
                "constraints": _json_load(r[5], []),
                "examples": _json_load(r[6], []),
                "description": r[3] or "",
                "starter_codes": {
                    "python": r[9] or "",
                    "javascript": r[10] or "",
                    "java": r[11] or "",
                    "cpp": r[12] or "",
                },
                "sample_tests": _json_load(r[7], []),
                "hidden_tests": _json_load(r[8], []),
                "entry_fn": str(r[13] or "").strip(),
                "io_shape": str(r[14] or "").strip(),
                "status": str(r[15] or "pending_review").strip().lower(),
                "source_note": str(r[16] or "").strip(),
                "created_ts": int(r[17] or 0),
                "custom": True,
            }
        )
    return items


def set_custom_problem_status(problem_id: str, new_status: str) -> bool:
    allowed = {"published", "pending_review", "rejected"}
    status_val = str(new_status or "").strip().lower()
    if status_val not in allowed or not str(problem_id or "").startswith("custom-"):
        return False
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "UPDATE coding_problems SET status=? WHERE id=?",
            (status_val, problem_id),
        )
        changed = cur.rowcount > 0
        conn.commit()
    finally:
        conn.close()
    if changed:
        invalidate_custom_problems_cache()
    return changed


def _normalize_search_miss(raw_query: str) -> Optional[tuple[str, str]]:
    sample = re.sub(r"\s+", " ", (raw_query or "").strip())
    if len(sample) < 3 or len(sample) > 60:
        return None
    if not re.search(r"[a-zA-Z]{2,}", sample):
        return None
    return sample.lower(), sample


def record_search_miss(raw_query: str) -> bool:
    norm = _normalize_search_miss(raw_query)
    if not norm:
        return False
    query_norm, query_sample = norm
    now_ts = int(time.time())
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            INSERT INTO coding_search_misses(query_norm, query_sample, miss_count, last_seen_ts)
            VALUES (?,?,?,?)
            ON CONFLICT(query_norm) DO UPDATE SET
                miss_count = coding_search_misses.miss_count + 1,
                last_seen_ts = excluded.last_seen_ts,
                query_sample = excluded.query_sample
            """,
            (query_norm, query_sample, 1, now_ts),
        )
        conn.commit()
    except Exception:
        return False
    finally:
        conn.close()
    return True


def get_top_search_misses(limit: int = 10) -> list[dict[str, Any]]:
    safe_limit = max(1, min(int(limit or 10), 100))
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT query_sample, miss_count, last_seen_ts
            FROM coding_search_misses
            ORDER BY miss_count DESC, last_seen_ts DESC
            LIMIT ?
            """,
            (safe_limit,),
        )
        rows = cur.fetchall()
    except Exception:
        return []
    finally:
        conn.close()
    return [
        {"query": str(r[0] or ""), "miss_count": int(r[1] or 0), "last_seen_ts": int(r[2] or 0)}
        for r in rows
        if r and r[0]
    ]


def save_submission(
    problem_id: str,
    language: str,
    mode: str,
    status: str,
    passed: int,
    total: int,
    runtime_ms: float,
    user_email: str = "",
    explanation: str = "",
    session_idem: str = "",
) -> None:
    conn = _conn()
    cur = conn.cursor()
    db.execute(cur, 
        """
        INSERT INTO coding_submissions(problem_id,language,mode,status,passed,total,runtime_ms,user_email,created_ts,explanation,session_idem)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            problem_id,
            language,
            mode,
            status,
            int(passed),
            int(total),
            float(runtime_ms),
            (user_email or "").strip().lower(),
            int(time.time()),
            (explanation or "").strip()[:2000],
            (session_idem or "").strip()[:120],
        ),
    )
    conn.commit()
    conn.close()


def _normalize_code_for_hash(code: str) -> str:
    src = str(code or "")
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.DOTALL)
    src = re.sub(r"//.*", "", src)
    src = re.sub(r"#.*", "", src)
    src = re.sub(r"\s+", "", src)
    return src[:200000]


def code_fingerprint(code: str) -> str:
    normalized = _normalize_code_for_hash(code)
    if not normalized:
        return ""
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _code_preview(code: str, max_len: int = 480) -> str:
    text = str(code or "").strip()
    if len(text) <= max_len:
        return text
    return text[:max_len].rstrip() + "\n..."


def get_user_problem_statuses(
    user_email: str = "",
    session_attempts: list[dict[str, Any]] = None,
) -> dict[str, str]:
    """Return {problem_id: 'solved' | 'attempted'} for a user/session."""
    statuses: dict[str, str] = {}

    for att in session_attempts or []:
        if not isinstance(att, dict):
            continue
        pid = str(att.get("problem_id") or "").strip()
        if not pid:
            continue
        mode = str(att.get("mode") or "submit").strip().lower()
        is_accepted = mode == "submit" and str(att.get("status") or "").strip() == "Accepted"
        if is_accepted:
            statuses[pid] = "solved"
        elif pid not in statuses:
            statuses[pid] = "attempted"

    email = (user_email or "").strip().lower()
    if not email:
        return statuses

    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "SELECT problem_id, status, mode FROM coding_submissions WHERE user_email=?",
            (email,),
        )
        for pid_raw, sub_status, sub_mode in cur.fetchall() or []:
            pid = str(pid_raw or "").strip()
            if not pid:
                continue
            mode = str(sub_mode or "submit").strip().lower()
            if mode == "submit" and str(sub_status or "").strip() == "Accepted":
                statuses[pid] = "solved"
            elif pid not in statuses:
                statuses[pid] = "attempted"
    except Exception:
        pass
    finally:
        conn.close()

    return statuses


def save_attempt_timeline(
    problem_id: str,
    language: str,
    mode: str,
    status: str,
    passed: int,
    total: int,
    runtime_ms: float,
    code: str = "",
    user_email: str = "",
    explanation: str = "",
    result: dict[str, Any] = None,
) -> None:
    email = (user_email or "").strip().lower()
    if not email:
        return
    payload = dict(result or {})
    failure_reason = str(payload.get("failure_reason") or "")
    if not failure_reason and payload:
        failure_reason = classify_failure_reason(payload)
    conn = _conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        INSERT INTO coding_attempt_timeline(
            user_email,problem_id,language,mode,status,passed,total,runtime_ms,
            code_hash,code_size,code_preview,explanation,failure_reason,result_json,created_ts
        )
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            email,
            (problem_id or "").strip(),
            (language or "python").strip().lower(),
            (mode or "").strip().lower(),
            (status or "").strip(),
            int(passed or 0),
            int(total or 0),
            float(runtime_ms or 0.0),
            code_fingerprint(code),
            len(code or ""),
            _code_preview(code),
            (explanation or "").strip()[:2000],
            failure_reason[:80],
            json.dumps(payload or {}, ensure_ascii=False),
            int(time.time()),
        ),
    )
    conn.commit()
    conn.close()


def get_problem_timeline(user_email: str, problem_id: str, limit: int = 20) -> list[dict[str, Any]]:
    from datetime import datetime, timezone

    email = (user_email or "").strip().lower()
    if not email:
        return []
    conn = _conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        SELECT mode,status,passed,total,runtime_ms,code_hash,code_size,code_preview,explanation,failure_reason,created_ts,language
        FROM coding_attempt_timeline
        WHERE user_email=? AND problem_id=?
        ORDER BY created_ts DESC, id DESC
        LIMIT ?
        """,
        (email, (problem_id or "").strip(), max(1, int(limit))),
    )
    rows = cur.fetchall()
    conn.close()
    out = []
    for r in rows:
        ts_val = int(r[10] or 0)
        date_label = ""
        if ts_val > 0:
            dt = datetime.fromtimestamp(ts_val, tz=timezone.utc)
            date_label = f"{dt.strftime('%b')} {dt.day}, {dt.year}"
        lang_raw = str(r[11] or "python").strip().lower()
        out.append(
            {
                "mode": str(r[0] or ""),
                "language": lang_raw,
                "status": str(r[1] or ""),
                "score": f"{int(r[2] or 0)}/{int(r[3] or 0)}",
                "runtime_ms": round(float(r[4] or 0.0), 1),
                "code_hash": str(r[5] or "")[:12],
                "code_size": int(r[6] or 0),
                "code_preview": str(r[7] or ""),
                "explanation": str(r[8] or ""),
                "failure_reason": str(r[9] or ""),
                "ts": ts_val,
                "date_label": date_label,
            }
        )
    return out


def enqueue_judge_job(
    user_email: str,
    problem_id: str,
    language: str,
    mode: str,
    code_text: str,
    custom_input: str = "",
    explanation: str = "",
    idem_key: str = "",
    timed_mode: str = "",
) -> str:
    now = int(time.time())
    clean_email = (user_email or "").strip().lower()
    clean_pid = (problem_id or "").strip()
    clean_lang = (language or "python").strip().lower()
    clean_idem = (idem_key or "").strip()[:120]
    seed = f"{now}:{clean_pid}:{clean_lang}:{len(code_text or '')}:{os.urandom(6).hex()}"
    job_id = f"job-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16]}"
    conn = _conn()
    try:
        cur = conn.cursor()
        if clean_idem:
            db.execute(
                cur,
                """
                SELECT job_id FROM coding_judge_jobs
                WHERE idem_key=? AND user_email=? AND problem_id=? AND language=? AND status IN ('queued', 'running')
                ORDER BY created_ts DESC LIMIT 1
                """,
                (clean_idem, clean_email, clean_pid, clean_lang),
            )
            existing = cur.fetchone()
            if existing and existing[0]:
                return str(existing[0])

        # Periodically prune stale records older than 7 days to keep tables bounded.
        if now % 20 == 0:
            cutoff = now - (7 * 86400)
            for tbl in ("coding_idempotency", "coding_judge_jobs"):
                try:
                    db.execute(cur, f"DELETE FROM {tbl} WHERE created_ts < ?", (cutoff,))
                except Exception:
                    if db.is_postgres():
                        conn.rollback()

        db.execute(
            cur,
            """
            INSERT INTO coding_judge_jobs(
                job_id,user_email,problem_id,language,mode,code_text,custom_input,explanation,idem_key,timed_mode,
                status,result_json,error_text,created_ts,updated_ts
            )
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                job_id,
                clean_email,
                clean_pid,
                clean_lang,
                (mode or "submit").strip().lower(),
                str(code_text or ""),
                str(custom_input or ""),
                (explanation or "").strip()[:2000],
                clean_idem,
                (timed_mode or "").strip()[:20],
                "queued",
                "{}",
                "",
                now,
                now,
            ),
        )
        conn.commit()
        return job_id
    finally:
        conn.close()


def get_judge_job(
    job_id: str,
    user_email: str = "",
    allowed_job_ids: Optional[list[str]] = None,
    internal: bool = False,
) -> dict[str, Any]:
    job = (job_id or "").strip()
    if not job:
        return {}
    email = (user_email or "").strip().lower()
    if not internal and not email and allowed_job_ids is not None and job not in allowed_job_ids:
        return {}
    conn = _conn()
    try:
        cur = conn.cursor()
        if internal:
            db.execute(
                cur,
                """
                SELECT job_id,user_email,problem_id,language,mode,code_text,custom_input,explanation,idem_key,timed_mode,
                       status,result_json,error_text,created_ts,updated_ts
                FROM coding_judge_jobs
                WHERE job_id=?
                """,
                (job,),
            )
        elif email:
            db.execute(
                cur,
                """
                SELECT job_id,user_email,problem_id,language,mode,code_text,custom_input,explanation,idem_key,timed_mode,
                       status,result_json,error_text,created_ts,updated_ts
                FROM coding_judge_jobs
                WHERE job_id=? AND user_email=?
                """,
                (job, email),
            )
        else:
            db.execute(
                cur,
                """
                SELECT job_id,user_email,problem_id,language,mode,code_text,custom_input,explanation,idem_key,timed_mode,
                       status,result_json,error_text,created_ts,updated_ts
                FROM coding_judge_jobs
                WHERE job_id=? AND (user_email='' OR user_email IS NULL)
                """,
                (job,),
            )
        row = cur.fetchone()
    finally:
        conn.close()
    if not row:
        return {}
    parsed = _json_load(row[11], {})
    return {
        "job_id": row[0],
        "user_email": row[1] or "",
        "problem_id": row[2] or "",
        "language": row[3] or "python",
        "mode": row[4] or "submit",
        "code_text": row[5] or "",
        "custom_input": row[6] or "",
        "explanation": row[7] or "",
        "idem_key": row[8] or "",
        "timed_mode": row[9] or "",
        "status": row[10] or "queued",
        "result": parsed if isinstance(parsed, dict) else {},
        "error_text": row[12] or "",
        "created_ts": int(row[13] or 0),
        "updated_ts": int(row[14] or 0),
    }


def _set_judge_job_state(job_id: str, status: str, result: dict[str, Any] = None, error_text: str = "") -> None:
    conn = _conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        UPDATE coding_judge_jobs
        SET status=?, result_json=?, error_text=?, updated_ts=?
        WHERE job_id=?
        """,
        (
            str(status or ""),
            json.dumps(result or {}, ensure_ascii=False),
            str(error_text or "")[:800],
            int(time.time()),
            (job_id or "").strip(),
        ),
    )
    conn.commit()
    conn.close()


def process_judge_job(job_id: str) -> dict[str, Any]:
    job = get_judge_job(job_id, internal=True)
    if not job:
        return {"ok": False, "error": "job_not_found"}
    if job.get("status") in ("completed", "failed"):
        return {"ok": True, "status": job.get("status")}

    # Atomically claim queued job so concurrent workers cannot double-evaluate.
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            "UPDATE coding_judge_jobs SET status='running', updated_ts=? WHERE job_id=? AND status='queued'",
            (int(time.time()), job["job_id"]),
        )
        claimed = cur.rowcount or 0
        conn.commit()
    finally:
        conn.close()
    if claimed == 0:
        return {"ok": True, "status": job.get("status") or "running"}
    try:
        problem = get_problem(str(job.get("problem_id") or ""))
        result = evaluate_submission(
            problem=problem,
            code=str(job.get("code_text") or ""),
            language=str(job.get("language") or "python"),
            mode=str(job.get("mode") or "submit"),
            custom_input=str(job.get("custom_input") or ""),
        )
        save_submission(
            problem_id=str(job.get("problem_id") or ""),
            language=str(job.get("language") or "python"),
            mode=str(job.get("mode") or "submit"),
            status=str(result.get("status") or ""),
            passed=int(result.get("passed") or 0),
            total=int(result.get("total") or 0),
            runtime_ms=float(result.get("runtime_ms") or 0.0),
            user_email=str(job.get("user_email") or ""),
            explanation=str(job.get("explanation") or ""),
            session_idem=str(job.get("idem_key") or ""),
        )
        save_attempt_timeline(
            problem_id=str(job.get("problem_id") or ""),
            language=str(job.get("language") or "python"),
            mode=str(job.get("mode") or "submit"),
            status=str(result.get("status") or ""),
            passed=int(result.get("passed") or 0),
            total=int(result.get("total") or 0),
            runtime_ms=float(result.get("runtime_ms") or 0.0),
            code=str(job.get("code_text") or ""),
            user_email=str(job.get("user_email") or ""),
            explanation=str(job.get("explanation") or ""),
            result=result,
        )
        if str(job.get("mode") or "").lower() == "submit":
            store_idempotent_response(
                idem_key=str(job.get("idem_key") or ""),
                user_email=str(job.get("user_email") or ""),
                problem_id=str(job.get("problem_id") or ""),
                language=str(job.get("language") or "python"),
                mode="submit",
                response=result,
            )
        _set_judge_job_state(job["job_id"], "completed", result=result, error_text="")
        return {"ok": True, "status": "completed", "result": result}
    except Exception as exc:
        _set_judge_job_state(job["job_id"], "failed", result={}, error_text=str(exc))
        return {"ok": False, "status": "failed", "error": str(exc)}


def get_submission_stats(limit: int = 200) -> dict[str, Any]:
    conn = _conn()
    cur = conn.cursor()

    db.execute(cur, 
        """
        SELECT problem_id,
               COUNT(*) AS total_runs,
               SUM(CASE WHEN status='Accepted' THEN 1 ELSE 0 END) AS accepted,
               AVG(runtime_ms) AS avg_runtime
        FROM coding_submissions
        GROUP BY problem_id
        ORDER BY total_runs DESC
        LIMIT ?
        """,
        (max(1, int(limit)),),
    )
    rows = cur.fetchall()

    db.execute(cur, "SELECT COUNT(*) FROM coding_submissions")
    total_submissions = int(cur.fetchone()[0])
    conn.close()

    return {
        "total_submissions": total_submissions,
        "by_problem": [
            {
                "problem_id": r[0],
                "total_runs": int(r[1] or 0),
                "accepted": int(r[2] or 0),
                "accept_rate": round((float(r[2] or 0) / float(r[1] or 1)) * 100.0, 1),
                "avg_runtime_ms": round(float(r[3] or 0.0), 1),
            }
            for r in rows
        ],
    }


def get_submission_stats_extended(limit: int = 200) -> dict[str, Any]:
    base = get_submission_stats(limit=limit)
    conn = _conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        SELECT language,
               COUNT(*) AS total_runs,
               SUM(CASE WHEN status='Accepted' THEN 1 ELSE 0 END) AS accepted
        FROM coding_submissions
        GROUP BY language
        ORDER BY total_runs DESC
        """,
    )
    lang_rows = cur.fetchall()
    db.execute(
        cur,
        """
        SELECT problem_id,
               status,
               mode
        FROM coding_submissions
        """,
    )
    sub_rows = cur.fetchall()
    conn.close()

    difficulty_map = {str(p.get("id") or ""): str(p.get("difficulty") or "Unknown") for p in get_all_problems()}
    diff_buckets: dict[str, list[int]] = {}
    run_count = 0
    submit_count = 0
    for pid, status_val, mode_val in sub_rows:
        if str(mode_val or "").lower() == "submit":
            submit_count += 1
        else:
            run_count += 1
        diff = difficulty_map.get(str(pid or ""), "Unknown")
        bucket = diff_buckets.setdefault(diff, [0, 0])
        bucket[0] += 1
        if str(status_val or "") == "Accepted":
            bucket[1] += 1

    base["run_count"] = run_count
    base["submit_count"] = submit_count
    base["by_language"] = [
        {
            "language": str(r[0] or "unknown"),
            "total_runs": int(r[1] or 0),
            "accept_rate": round((float(r[2] or 0) / max(1, float(r[1] or 1))) * 100.0, 1),
        }
        for r in lang_rows
    ]
    base["by_difficulty"] = sorted(
        [
            {
                "difficulty": diff,
                "total_runs": vals[0],
                "accept_rate": round((vals[1] / max(1, vals[0])) * 100.0, 1),
            }
            for diff, vals in diff_buckets.items()
        ],
        key=lambda x: -x["total_runs"],
    )
    return base


def get_user_submission_summary(user_email: str, limit: int = 20) -> dict[str, Any]:
    email = (user_email or "").strip().lower()
    if not email:
        return {
            "total": 0,
            "accepted": 0,
            "accept_rate": 0.0,
            "avg_runtime_ms": 0.0,
            "by_language": [],
            "recent": [],
        }

    conn = _conn()
    cur = conn.cursor()
    ts_col = submission_ts_column(conn)
    db.execute(cur, 
        """
        SELECT COUNT(*),
               SUM(CASE WHEN status='Accepted' THEN 1 ELSE 0 END),
               AVG(runtime_ms)
        FROM coding_submissions
        WHERE user_email=?
        """,
        (email,),
    )
    agg = cur.fetchone() or (0, 0, 0.0)

    db.execute(cur, 
        """
        SELECT language,
               COUNT(*) AS total,
               SUM(CASE WHEN status='Accepted' THEN 1 ELSE 0 END) AS accepted
        FROM coding_submissions
        WHERE user_email=?
        GROUP BY language
        ORDER BY total DESC
        """,
        (email,),
    )
    lang_rows = cur.fetchall()

    recent_rows = []
    if ts_col:
        db.execute(
            cur,
            f"""
            SELECT problem_id, language, mode, status, passed, total, runtime_ms, {ts_col}
            FROM coding_submissions
            WHERE user_email=?
            ORDER BY id DESC
            LIMIT ?
            """,
            (email, max(1, int(limit))),
        )
        recent_rows = cur.fetchall()
    conn.close()

    total = int(agg[0] or 0)
    accepted = int(agg[1] or 0)
    return {
        "total": total,
        "accepted": accepted,
        "accept_rate": round((accepted / max(1, total)) * 100.0, 1),
        "avg_runtime_ms": round(float(agg[2] or 0.0), 1),
        "by_language": [
            {
                "language": r[0],
                "total": int(r[1] or 0),
                "accepted": int(r[2] or 0),
                "accept_rate": round((float(r[2] or 0) / max(1, float(r[1] or 1))) * 100.0, 1),
            }
            for r in lang_rows
        ],
        "recent": [
            {
                "problem_id": r[0],
                "language": r[1],
                "mode": r[2],
                "status": r[3],
                "score": f"{int(r[4] or 0)}/{int(r[5] or 0)}",
                "runtime_ms": round(float(r[6] or 0.0), 1),
                "ts": int(r[7] or 0),
            }
            for r in recent_rows
        ],
    }


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


SANDBOX_UNAVAILABLE_MSG = "Code runner is temporarily unavailable. Please try again in a moment."


def is_sandbox_unavailable(err: str) -> bool:
    low = (err or "").strip().lower()
    return (
        "sandbox provider error" in low
        or "code runner is temporarily unavailable" in low
    )


def normalize_runtime_error(err: str) -> str:
    e = (err or "").strip()
    low = e.lower()
    if is_sandbox_unavailable(e):
        return SANDBOX_UNAVAILABLE_MSG
    if "time limit exceeded" in low or "timeout" in low:
        return "Time Limit Exceeded"
    if "memory" in low:
        return "Memory Limit Exceeded"
    if "syntaxerror" in low or "compilation error" in low:
        return "Compilation Error"
    if "traceback" in low or "exception" in low:
        return "Runtime Exception"
    return e[:300] or "Runtime Error"


def first_diff_index(expected: str, actual: str) -> int:
    left = expected or ""
    right = actual or ""
    upto = min(len(left), len(right))
    for i in range(upto):
        if left[i] != right[i]:
            return i
    if len(left) != len(right):
        return upto
    return -1


def classify_failure_reason(result: dict[str, Any]) -> str:
    status = str(result.get("status", "")).lower()
    cases = result.get("cases", []) or []
    if "accepted" in status:
        return "accepted"
    if "service unavailable" in status:
        return "service_unavailable"
    if "runtime" in status:
        return "runtime_error"
    if "failed" in status and not cases:
        return "unknown_failure"
    fails = [c for c in cases if not c.get("passed")]
    if not fails:
        return "partial"
    first = fails[0]
    actual = str(first.get("actual", "")).lower()
    if is_sandbox_unavailable(actual):
        return "service_unavailable"
    if "time limit exceeded" in actual:
        return "time_limit"
    if "error" in actual or "exception" in actual:
        return "runtime_error"
    if first_diff_index(str(first.get("expected", "")), str(first.get("actual", ""))) >= 0:
        return "wrong_answer"
    return "wrong_answer"


def _slice_with_cursor(text: str, idx: int, radius: int = 24) -> dict[str, Any]:
    src = str(text or "")
    idx = max(idx, 0)
    start = max(0, idx - radius)
    end = min(len(src), idx + radius)
    return {
        "snippet": src[start:end],
        "cursor": idx - start,
        "start": start,
        "end": end,
    }


def build_failure_debug(result: dict[str, Any]) -> dict[str, Any]:
    payload = dict(result or {})
    if str(payload.get("status", "")).lower() == "accepted":
        return {}
    fails = [c for c in (payload.get("cases") or []) if not c.get("passed")]
    if not fails:
        return {}
    case = fails[0]
    is_hidden = bool(case.get("hidden"))
    expected = str(case.get("expected", ""))
    actual = str(case.get("actual", ""))
    diff_idx = -1 if is_hidden else int(case.get("diff_index") if case.get("diff_index") is not None else -1)
    if not is_hidden and diff_idx < 0:
        diff_idx = first_diff_index(expected, actual)
    hint = "Check parsing and output formatting."
    reason = str(payload.get("failure_reason") or "")
    if reason == "service_unavailable":
        hint = "The code runner is temporarily unavailable. Retry in a few seconds — your code was not marked wrong."
    elif reason == "time_limit":
        hint = "Optimize algorithmic complexity and avoid nested scans."
    elif reason == "runtime_error":
        hint = "Add guard checks for empty input and invalid indexes."
    elif reason == "wrong_answer":
        hint = "Validate edge cases and off-by-one boundaries."
    return {
        "case_index": int(case.get("index") or 1),
        "hidden": is_hidden,
        "mismatch_index": int(diff_idx),
        "expected_ctx": {} if is_hidden else _slice_with_cursor(expected, diff_idx),
        "actual_ctx": {} if is_hidden else _slice_with_cursor(actual, diff_idx),
        "input_preview": str(case.get("input", ""))[:200],
        "hint": hint,
    }


def estimate_complexity(code: str, language: str, constraints: list[str]) -> dict[str, str]:
    raw_lines = (code or "").splitlines()
    src = (code or "").lower()
    # Count real loop statements (exclude Python list/generator comprehensions on single lines)
    loop_indents: list[int] = []
    has_nested = False
    for ln in raw_lines:
        stripped = ln.lstrip()
        if not stripped or stripped.startswith(("#", "//", "/*", "*")):
            continue
        low = stripped.lower()
        is_loop = low.startswith(("for ", "for(", "while ", "while("))
        if is_loop:
            indent = len(ln) - len(stripped)
            if any(indent > prev for prev in loop_indents):
                has_nested = True
            loop_indents = [prev for prev in loop_indents if prev < indent] + [indent]

    recursion = "solve(" in src and src.count("solve(") >= 2
    has_sort = any(tok in src for tok in (".sort(", "sorted(", "arrays.sort", "std::sort"))

    if has_nested:
        big_o = "O(n^2)"
    elif recursion and not loop_indents:
        big_o = "O(2^n)"
    elif loop_indents and has_sort:
        big_o = "O(n log n)"
    elif loop_indents:
        big_o = "O(n)"
    elif has_sort:
        big_o = "O(n log n)"
    else:
        big_o = "O(1)"

    expected = "O(n) or better"
    cons = " ".join(constraints or []).lower()
    if "10^5" in cons or "100000" in cons:
        expected = "O(n log n) or better"
    if "10^3" in cons:
        expected = "O(n^2) is acceptable"
    verdict = "aligned" if ("n^2" in big_o and "n^2" in expected) or ("n^2" not in big_o and "2^n" not in big_o and "or better" in expected) else "needs_optimization"
    return {"estimated": big_o, "expected": expected, "verdict": verdict}


def _problem_payload(problem: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": problem.get("id"),
        "title": problem.get("title"),
        "difficulty": problem.get("difficulty"),
        "description": problem.get("description"),
        "tags": problem.get("tags", []),
        "constraints": problem.get("constraints", []),
        "examples": problem.get("examples", []),
        "sample_tests": problem.get("sample_tests", []),
        "hidden_tests": problem.get("hidden_tests", []),
        "starter_codes": problem.get("starter_codes", {}),
    }


def _next_problem_version_no(problem_id: str) -> int:
    conn = _conn()
    cur = conn.cursor()
    db.execute(cur, "SELECT COALESCE(MAX(version_no),0) FROM coding_problem_versions WHERE problem_id=?", (problem_id,))
    row = cur.fetchone() or (0,)
    conn.close()
    return int(row[0] or 0) + 1


def save_problem_version(problem_id: str) -> None:
    problem = get_problem(problem_id)
    if not problem:
        return
    version_no = _next_problem_version_no(problem_id)
    conn = _conn()
    cur = conn.cursor()
    version_id = f"{problem_id}-v{version_no}-{int(time.time())}"
    db.execute(
        cur,
        """
        INSERT INTO coding_problem_versions(id,problem_id,version_no,changed_ts,payload_json)
        VALUES (?,?,?,?,?)
        """,
        (version_id, problem_id, version_no, int(time.time()), json.dumps(_problem_payload(problem))),
    )
    conn.commit()
    conn.close()


def coverage_report(problem: dict[str, Any]) -> dict[str, Any]:
    sample = len(problem.get("sample_tests", []) or [])
    hidden = len(problem.get("hidden_tests", []) or [])
    tags = len(problem.get("tags", []) or [])
    constraints = len(problem.get("constraints", []) or [])
    score = 0
    score += 30 if sample >= 2 else 10
    score += 30 if hidden >= 2 else 10
    score += 20 if tags >= 2 else 10
    score += 20 if constraints >= 1 else 0
    return {
        "sample_tests": sample,
        "hidden_tests": hidden,
        "tags": tags,
        "constraints": constraints,
        "coverage_score": min(100, score),
        "ready_to_publish": sample >= 1 and hidden >= 1 and constraints >= 1,
    }


def export_problems_json() -> str:
    rows = []
    for p in get_all_problems():
        rows.append(_problem_payload(p))
    return json.dumps(rows, indent=2)


def export_problems_csv() -> str:
    def _esc(v: Any) -> str:
        return str(v or "").replace("\n", "\\n")

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "title", "difficulty", "tags", "description", "constraints", "sample_tests", "hidden_tests"])
    for p in get_all_problems():
        writer.writerow([
            p.get("id", ""),
            p.get("title", ""),
            p.get("difficulty", ""),
            ",".join([str(t) for t in p.get("tags", [])]),
            p.get("description", ""),
            "\\n".join([str(c) for c in p.get("constraints", [])]),
            "\\n".join([f"{_esc(t.get('input',''))}|||{_esc(t.get('expected',''))}" for t in p.get("sample_tests", [])]),
            "\\n".join([f"{_esc(t.get('input',''))}|||{_esc(t.get('expected',''))}" for t in p.get("hidden_tests", [])]),
        ])
    return out.getvalue()


def import_problems_from_json(raw: str) -> dict[str, int]:
    created = 0
    updated = 0
    failed = 0
    data = json.loads(raw or "[]")
    if not isinstance(data, list):
        return {"created": 0, "updated": 0, "failed": 1}
    for item in data:
        try:
            if not isinstance(item, dict):
                failed += 1
                continue
            pid = str(item.get("id", "")).strip()
            title = str(item.get("title", "")).strip()
            if not title:
                failed += 1
                continue
            existing = None
            if pid:
                for p in get_all_problems():
                    if p.get("id") == pid:
                        existing = p
                        break
            tags = [str(t).strip() for t in (item.get("tags") or []) if str(t).strip()]
            constraints = [str(t).strip() for t in (item.get("constraints") or []) if str(t).strip()]
            examples = item.get("examples") or []
            sample_tests = item.get("sample_tests") or []
            hidden_tests = item.get("hidden_tests") or []
            starters = item.get("starter_codes") or {}
            if existing and str(existing.get("id", "")).startswith("custom-"):
                changed = update_custom_problem(
                    problem_id=existing["id"],
                    title=title,
                    difficulty=str(item.get("difficulty", "Easy")),
                    description=str(item.get("description", "")),
                    tags=tags,
                    constraints=constraints,
                    examples=examples,
                    sample_tests=sample_tests,
                    hidden_tests=hidden_tests,
                    starter_py=str(starters.get("python", "")),
                    starter_js=str(starters.get("javascript", "")),
                    starter_java=str(starters.get("java", "")),
                    starter_cpp=str(starters.get("cpp", "")),
                )
                updated += 1 if changed else 0
            else:
                add_custom_problem(
                    title=title,
                    difficulty=str(item.get("difficulty", "Easy")),
                    description=str(item.get("description", "")),
                    tags=tags,
                    constraints=constraints,
                    examples=examples,
                    sample_tests=sample_tests,
                    hidden_tests=hidden_tests,
                    starter_py=str(starters.get("python", "")),
                    starter_js=str(starters.get("javascript", "")),
                    starter_java=str(starters.get("java", "")),
                    starter_cpp=str(starters.get("cpp", "")),
                )
                created += 1
        except Exception:
            failed += 1
    return {"created": created, "updated": updated, "failed": failed}


def _scoped_idem_key(idem_key: str, user_email: str = "", problem_id: str = "", language: str = "") -> str:
    raw = (idem_key or "").strip()[:120]
    if not raw:
        return ""
    email = (user_email or "").strip().lower()
    pid = (problem_id or "").strip()
    lang = (language or "").strip().lower()
    return hashlib.sha256(f"{email}|{pid}|{lang}|{raw}".encode("utf-8")).hexdigest()[:64]


def fetch_idempotent_response(
    idem_key: str,
    user_email: str = "",
    problem_id: str = "",
    language: str = "",
) -> dict[str, Any]:
    key = _scoped_idem_key(idem_key, user_email=user_email, problem_id=problem_id, language=language)
    if not key:
        return {}
    conn = _conn()
    cur = conn.cursor()
    db.execute(
        cur,
        "SELECT response_json FROM coding_idempotency WHERE idem_key=?",
        (key,),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        return {}
    try:
        return json.loads(row[0] or "{}")
    except Exception:
        return {}


def store_idempotent_response(
    idem_key: str,
    user_email: str,
    problem_id: str,
    language: str,
    mode: str,
    response: dict[str, Any],
) -> None:
    key = _scoped_idem_key(idem_key, user_email=user_email, problem_id=problem_id, language=language)
    if not key:
        return
    conn = _conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        INSERT INTO coding_idempotency(idem_key,user_email,problem_id,language,mode,response_json,created_ts)
        VALUES (?,?,?,?,?,?,?)
        ON CONFLICT(idem_key) DO UPDATE SET
            response_json=excluded.response_json,
            created_ts=excluded.created_ts
        """,
        (
            key,
            (user_email or "").strip().lower(),
            (problem_id or "").strip(),
            (language or "").strip().lower(),
            (mode or "").strip(),
            json.dumps(response or {}),
            int(time.time()),
        ),
    )
    conn.commit()
    conn.close()


def hint_ladder(problem: dict[str, Any], code: str, result: dict[str, Any], level: int = 1) -> dict[str, str]:
    lvl = max(1, min(3, int(level or 1)))
    custom_hints = [str(h).strip() for h in (problem.get("hints") or []) if str(h).strip()]
    if lvl - 1 < len(custom_hints):
        return {"level": str(lvl), "hint": custom_hints[lvl - 1]}
    tags = ", ".join(problem.get("tags", [])[:3]) or "problem decomposition"
    fail = classify_failure_reason(result or {})
    if lvl == 1:
        text = f"Concept hint: focus on {tags}. Start with a clear input/output mapping."
    elif lvl == 2:
        if fail == "wrong_answer":
            text = "Edge-case hint: test empty input, single element, and duplicate values."
        elif fail == "time_limit":
            text = "Edge-case hint: optimize loops and avoid repeated scans of the full input."
        else:
            text = "Edge-case hint: validate parsing and output format exactly."
    else:
        if fail in ("time_limit", "needs_optimization"):
            text = "Approach hint: try hash map / two pointers / prefix strategy to reduce complexity."
        else:
            text = "Approach hint: write small helper steps, assert each step with one sample."
    return {"level": str(lvl), "hint": text}


def coding_followup_questions(problem: dict[str, Any], code: str, language: str = "python") -> list[str]:
    title = str(problem.get("title", "this problem"))
    return [
        f"What is the time and space complexity of your solution for {title}?",
        "Which edge case was hardest, and how did your code handle it?",
        f"If input size grows 100x, what would you refactor first in your {language} implementation?",
    ]


def review_code_heuristic(problem: dict[str, Any], code: str, result: dict[str, Any], language: str = "python") -> dict[str, Any]:
    src = code or ""
    lines = [ln for ln in src.splitlines() if ln.strip()]
    comments = sum(1 for ln in lines if ln.strip().startswith(("#", "//", "/*", "*")))
    fail_reason = classify_failure_reason(result or {})
    notes = []
    if len(lines) > 120:
        notes.append("Solution is long; consider extracting helper functions.")
    if comments == 0:
        notes.append("Add 1-2 comments for non-obvious logic blocks.")
    if fail_reason == "wrong_answer":
        notes.append("Your logic is close; add targeted edge-case tests.")
    if fail_reason == "time_limit":
        notes.append("Optimize complexity; avoid nested scans where possible.")
    if not notes:
        notes.append("Structure looks clean. Next step: tighten variable naming and add one edge-case guard.")
    complexity = estimate_complexity(src, language, problem.get("constraints", []))
    return {
        "summary": "Heuristic code review",
        "notes": notes[:4],
        "complexity": complexity,
    }


def ai_code_review(
    problem: dict[str, Any],
    code: str,
    language: str = "python",
    result: Any = None,
) -> dict[str, Any]:
    """AI-powered code review & optimal solution walkthrough with heuristic fallback."""
    fallback = review_code_heuristic(problem, code, result or {}, language=language)
    fallback_out = {
        "source": "heuristic",
        "summary": fallback.get("summary", "Heuristic code review"),
        "time_complexity": fallback.get("complexity", {}).get("estimated", "O(n)"),
        "space_complexity": "O(n)",
        "bugs_or_edge_cases": fallback.get("notes", []),
        "optimal_approach": f"Target {fallback.get('complexity', {}).get('expected', 'O(n) or better')} using the core pattern for {problem.get('title', 'this problem')}.",
        "optimal_code": "",
    }
    try:
        from services.ai.provider import get_ai_providers, invoke_json_llm

        providers = get_ai_providers(timeout=7)
        if not providers:
            return fallback_out
        providers = [(providers[0][0], providers[0][1][:1], providers[0][2])]

        prompt = (
            f"You are a senior algorithms interviewer reviewing a candidate's {language} solution.\n"
            f"Problem: {problem.get('title')} ({problem.get('difficulty')})\n"
            f"Description: {problem.get('description')}\n"
            f"Candidate Code:\n```{language}\n{(code or '')[:4000]}\n```\n"
            f"Last Test Status: {(result or {}).get('status', 'Not run')}\n\n"
            "Return ONLY a JSON object with keys:\n"
            '- "summary": 1-2 sentence concise review\n'
            '- "time_complexity": e.g. "O(n)"\n'
            '- "space_complexity": e.g. "O(n)"\n'
            '- "bugs_or_edge_cases": list of 2-4 concise strings\n'
            '- "optimal_approach": 1-2 sentence explanation of the optimal algorithm\n'
            f'- "optimal_code": clean optimal {language} implementation using def solve(input_data: str) -> str (or equivalent)'
        )
        data = invoke_json_llm(providers, prompt, max_tokens=900, temperature=0.2)
        if isinstance(data, dict) and data.get("summary"):
            return {
                "source": "ai",
                "summary": str(data.get("summary") or ""),
                "time_complexity": str(data.get("time_complexity") or fallback_out["time_complexity"]),
                "space_complexity": str(data.get("space_complexity") or "O(n)"),
                "bugs_or_edge_cases": [str(x) for x in (data.get("bugs_or_edge_cases") or [])][:5],
                "optimal_approach": str(data.get("optimal_approach") or fallback_out["optimal_approach"]),
                "optimal_code": str(data.get("optimal_code") or ""),
            }
    except Exception:
        pass
    return fallback_out


def weak_tags_for_user(user_email: str, window_days: int = 30) -> list[dict[str, Any]]:
    email = (user_email or "").strip().lower()
    if not email:
        return []
    since = int(time.time()) - (max(1, int(window_days)) * 24 * 60 * 60)
    conn = _conn()
    cur = conn.cursor()
    ts_col = submission_ts_column(conn)
    if ts_col:
        db.execute(
            cur,
            f"""
            SELECT problem_id, status
            FROM coding_submissions
            WHERE user_email=? AND {ts_col}>=?
            ORDER BY {ts_col} DESC
            LIMIT 300
            """,
            (email, since),
        )
        rows = cur.fetchall()
    else:
        rows = []
    conn.close()
    problems = {p["id"]: p for p in get_all_problems()}
    tag_stats: dict[str, dict[str, int]] = {}
    for pid, status in rows:
        tags = (problems.get(pid, {}) or {}).get("tags", []) or []
        for t in tags:
            key = str(t)
            bucket = tag_stats.setdefault(key, {"total": 0, "accepted": 0})
            bucket["total"] += 1
            if str(status or "") == "Accepted":
                bucket["accepted"] += 1
    ranked = []
    for tag, st in tag_stats.items():
        total = st["total"]
        acc = st["accepted"]
        rate = (acc / max(1, total)) * 100.0
        ranked.append({"tag": tag, "attempts": total, "accept_rate": round(rate, 1)})
    ranked.sort(key=lambda x: (x["accept_rate"], -x["attempts"]))
    return ranked[:6]


def recommend_next_problem(user_email: str, exclude_problem_id: str = "") -> dict[str, Any]:
    weak = weak_tags_for_user(user_email)
    weak_tag = weak[0]["tag"] if weak else ""
    problems = get_all_problems()
    if weak_tag:
        for p in problems:
            if p.get("id") == exclude_problem_id:
                continue
            if weak_tag in (p.get("tags") or []):
                return p
    for p in problems:
        if p.get("id") != exclude_problem_id:
            return p
    return {}


def study_plan(user_email: str, days: int = 7) -> list[str]:
    weak = weak_tags_for_user(user_email)
    focus = [w["tag"] for w in weak[:3]] or ["Arrays", "Hash Map", "DP"]
    if days <= 7:
        return [
            f"Day 1-2: Solve 2 Easy problems on {focus[0]}.",
            f"Day 3-4: Solve 2 Medium problems on {focus[1] if len(focus) > 1 else focus[0]}.",
            "Day 5: Review failed submissions and write edge-case checklist.",
            f"Day 6-7: Timed mock set on {focus[-1]} and one mixed revision problem.",
        ]
    return [
        f"Week 1: Foundation refresh on {focus[0]} and {focus[1] if len(focus) > 1 else focus[0]}.",
        "Week 2: Medium difficulty focus + runtime optimization drills.",
        f"Week 3: Problem sets on {focus[-1]} + interview-style explanations.",
        "Week 4: Timed mixed mocks and retrospective on recurring mistakes.",
    ]


def interview_readiness_score(user_email: str) -> dict[str, Any]:
    summary = get_user_submission_summary(user_email, limit=100)
    total = _safe_int(summary.get("total"))
    accept = _safe_float(summary.get("accept_rate"))
    speed = _safe_float(summary.get("avg_runtime_ms"))
    consistency = min(100.0, total * 5.0)
    speed_score = 100.0 if speed <= 120 else max(20.0, 140.0 - (speed / 2.5))
    score = round((accept * 0.5) + (consistency * 0.25) + (speed_score * 0.25), 1)
    band = "High" if score >= 75 else ("Medium" if score >= 50 else "Low")
    return {"score": score, "band": band, "accept_rate": accept, "consistency": round(consistency, 1), "speed_score": round(speed_score, 1)}


def _day_start(ts: int) -> int:
    t = time.localtime(int(ts or time.time()))
    return int(time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, t.tm_wday, t.tm_yday, t.tm_isdst)))


def topic_mastery_report(user_email: str, window_days: int = 45) -> list[dict[str, Any]]:
    email = (user_email or "").strip().lower()
    if not email:
        return []
    since = int(time.time()) - max(1, int(window_days)) * 24 * 60 * 60
    conn = _conn()
    cur = conn.cursor()
    ts_col = submission_ts_column(conn)
    if not ts_col:
        conn.close()
        return []
    db.execute(
        cur,
        f"""
        SELECT problem_id, mode, status
        FROM coding_submissions
        WHERE user_email=? AND {ts_col}>=?
        ORDER BY {ts_col} DESC
        LIMIT 1200
        """,
        (email, since),
    )
    rows = cur.fetchall()
    conn.close()
    problems = {p["id"]: p for p in get_all_problems()}
    by_tag: dict[str, dict[str, float]] = {}
    for pid, mode, status in rows:
        tags = (problems.get(str(pid), {}) or {}).get("tags", []) or []
        for tag in tags:
            key = str(tag)
            bucket = by_tag.setdefault(key, {"attempts": 0.0, "accepted": 0.0, "submit_attempts": 0.0})
            bucket["attempts"] += 1.0
            if str(mode or "").lower() == "submit":
                bucket["submit_attempts"] += 1.0
            if str(status or "") == "Accepted":
                bucket["accepted"] += 1.0
    ranked = []
    for tag, st in by_tag.items():
        attempts = int(st["attempts"])
        accepted = int(st["accepted"])
        submit_attempts = int(st["submit_attempts"])
        acc_rate = round((accepted / max(1, submit_attempts)) * 100.0, 1)
        volume_score = min(30.0, attempts * 4.5)
        mastery = round((acc_rate * 0.7) + volume_score, 1)
        level = "Building"
        if mastery >= 78 and attempts >= 4:
            level = "Strong"
        elif mastery >= 55:
            level = "Developing"
        ranked.append(
            {
                "tag": tag,
                "attempts": attempts,
                "accepted": accepted,
                "accept_rate": acc_rate,
                "mastery_score": mastery,
                "level": level,
            }
        )
    ranked.sort(key=lambda x: (x["mastery_score"], x["attempts"]), reverse=True)
    return ranked[:12]


def daily_goal_progress(
    user_email: str,
    goal_accepted: int = 1,
    goal_review: int = 1,
    lookback_days: int = 30,
) -> dict[str, Any]:
    email = (user_email or "").strip().lower()
    if not email:
        return {
            "accepted_today": 0,
            "review_today": 0,
            "goal_accepted": goal_accepted,
            "goal_review": goal_review,
            "goal_met_today": False,
            "streak_days": 0,
            "last_7_days": [],
        }
    now = int(time.time())
    start = _day_start(now) - (max(1, int(lookback_days)) - 1) * 24 * 60 * 60
    conn = _conn()
    cur = conn.cursor()
    db.execute(
        cur,
        """
        SELECT mode, status, created_ts
        FROM coding_attempt_timeline
        WHERE user_email=? AND created_ts>=?
        ORDER BY created_ts DESC
        """,
        (email, start),
    )
    rows = cur.fetchall()
    if not rows:
        ts_col = submission_ts_column(conn)
        if ts_col:
            db.execute(
                cur,
                f"""
                SELECT mode, status, {ts_col}
                FROM coding_submissions
                WHERE user_email=? AND {ts_col}>=?
                ORDER BY {ts_col} DESC
                """,
                (email, start),
            )
            rows = cur.fetchall()
    conn.close()

    per_day: dict[str, dict[str, int]] = {}
    for mode, status, ts in rows:
        day = time.strftime("%Y-%m-%d", time.localtime(int(ts or 0)))
        bucket = per_day.setdefault(day, {"accepted": 0, "review": 0})
        if str(mode or "").lower() == "submit" and str(status or "") == "Accepted":
            bucket["accepted"] += 1
        if str(mode or "").lower() in ("run", "submit", "hint", "interviewer"):
            bucket["review"] += 1

    today = time.strftime("%Y-%m-%d", time.localtime(now))
    today_bucket = per_day.get(today, {"accepted": 0, "review": 0})
    goal_met_today = today_bucket["accepted"] >= goal_accepted and today_bucket["review"] >= goal_review

    streak = 0
    cursor = _day_start(now)
    for _ in range(max(1, int(lookback_days))):
        key = time.strftime("%Y-%m-%d", time.localtime(cursor))
        b = per_day.get(key, {"accepted": 0, "review": 0})
        if b["accepted"] >= goal_accepted and b["review"] >= goal_review:
            streak += 1
            cursor -= 24 * 60 * 60
            continue
        break

    spark = []
    cursor = _day_start(now) - (6 * 24 * 60 * 60)
    for _ in range(7):
        key = time.strftime("%Y-%m-%d", time.localtime(cursor))
        b = per_day.get(key, {"accepted": 0, "review": 0})
        spark.append(
            {
                "day": key[5:],
                "accepted": b["accepted"],
                "review": b["review"],
                "met": b["accepted"] >= goal_accepted and b["review"] >= goal_review,
            }
        )
        cursor += 24 * 60 * 60

    return {
        "accepted_today": int(today_bucket["accepted"]),
        "review_today": int(today_bucket["review"]),
        "goal_accepted": int(goal_accepted),
        "goal_review": int(goal_review),
        "goal_met_today": bool(goal_met_today),
        "streak_days": int(streak),
        "last_7_days": spark,
    }


def personalized_practice_queue(user_email: str, current_problem_id: str = "", limit: int = 5) -> list[dict[str, Any]]:
    problems = get_all_problems()
    if not problems:
        return []
    email = (user_email or "").strip().lower()
    solved = set()
    if email:
        conn = _conn()
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT DISTINCT problem_id
            FROM coding_submissions
            WHERE user_email=? AND status='Accepted' AND mode='submit'
            """,
            (email,),
        )
        solved = {str(r[0]) for r in cur.fetchall()}
        conn.close()
    weak = weak_tags_for_user(email, window_days=45) if email else []
    weak_top = [w["tag"] for w in weak[:3]]

    ranked = []
    for p in problems:
        pid = str(p.get("id") or "")
        if not pid or pid == str(current_problem_id or ""):
            continue
        tags = [str(t) for t in (p.get("tags") or [])]
        difficulty = str(p.get("difficulty") or "Easy")
        score = 0
        reasons = []
        if pid not in solved:
            score += 28
            reasons.append("Not solved yet")
        for i, tag in enumerate(weak_top):
            if tag in tags:
                score += max(6, 24 - (i * 6))
                reasons.append(f"Targets weak tag: {tag}")
                break
        if difficulty == "Easy":
            score += 8
        elif difficulty == "Medium":
            score += 11
        else:
            score += 7
        ranked.append(
            {
                "id": pid,
                "title": str(p.get("title") or pid),
                "difficulty": difficulty,
                "tags": tags,
                "reason": reasons[0] if reasons else "Balanced next-step practice",
                "score": score,
            }
        )
    ranked.sort(key=lambda x: (x["score"], x["difficulty"] == "Medium"), reverse=True)
    return ranked[: max(1, int(limit))]


def editorial_bundle(problem: dict[str, Any], result: dict[str, Any], code: str = "", language: str = "python") -> dict[str, Any]:
    p = dict(problem or {})
    r = dict(result or {})
    custom_ed = p.get("editorial") if isinstance(p.get("editorial"), dict) else {}
    difficulty = str(p.get("difficulty") or "Easy")
    tags = [str(t) for t in (p.get("tags") or [])]
    tag_hint = ", ".join(tags[:3]) if tags else "core data structures"
    target_complexity = str(custom_ed.get("optimal_complexity") or "").strip() or "O(n)"
    if not custom_ed.get("optimal_complexity"):
        if difficulty == "Medium":
            target_complexity = "O(n log n)"
        elif difficulty == "Hard":
            target_complexity = "O(n log n) or better"
    user_est = ((r.get("complexity") or {}).get("estimated") or "Unknown")
    compare = "Aligned with expected constraints"
    if user_est not in ("Unknown", target_complexity):
        if "n^2" in str(user_est).lower() and "n log n" in target_complexity.lower():
            compare = "Likely slower than ideal. Consider hash/prefix/heap strategy."
        elif "2^n" in str(user_est).lower():
            compare = "Brute-force complexity detected; optimize with memoization/dp."
    custom_pitfalls = [str(x).strip() for x in (custom_ed.get("pitfalls") or []) if str(x).strip()]
    pitfalls = custom_pitfalls or [
        "Input parsing edge cases (empty line, trailing spaces).",
        "Off-by-one conditions around loops or pointers.",
        "Output formatting must exactly match expected result.",
    ]
    approach = str(custom_ed.get("approach") or "").strip() or f"Use {tag_hint} to build a deterministic solution with clear state transitions."
    return {
        "approach": approach,
        "optimal_complexity": target_complexity,
        "user_complexity": str(user_est),
        "comparison": compare,
        "pitfalls": pitfalls,
        "checklist": [
            "Cover empty/single-element input.",
            "Validate one negative/edge sample manually.",
            "Confirm final output format and separators.",
        ],
        "next_step": f"Refactor your {language} solution into small helper blocks, then rerun hidden-style tests.",
    }


def weekly_contest_set(reference_ts: int = 0) -> dict[str, Any]:
    now = int(reference_ts or time.time())
    t = time.localtime(now)
    week = int(time.strftime("%W", t))
    year = int(t.tm_year)
    contest_id = f"{year}-W{week:02d}"
    all_probs = get_all_problems()
    easies = [p for p in all_probs if str(p.get("difficulty")) == "Easy"]
    mediums = [p for p in all_probs if str(p.get("difficulty")) == "Medium"]
    hards = [p for p in all_probs if str(p.get("difficulty")) == "Hard"]
    seed = year * 100 + week

    def _pick(rows: list[dict[str, Any]], offset: int) -> dict[str, Any]:
        if not rows:
            return {}
        idx = abs(seed + offset) % len(rows)
        return rows[idx]

    chosen = []
    for i, bucket in enumerate((easies, mediums, hards)):
        p = _pick(bucket, i * 17)
        if p:
            chosen.append(p)
    if not chosen:
        return {"id": contest_id, "title": "Weekly Contest", "problem_ids": [], "problems": [], "start_ts": 0, "end_ts": 0}

    week_start = _day_start(now) - (t.tm_wday * 24 * 60 * 60)
    week_end = week_start + (7 * 24 * 60 * 60)
    return {
        "id": contest_id,
        "title": f"Weekly Contest · {contest_id}",
        "problem_ids": [str(p.get("id")) for p in chosen],
        "problems": [{"id": p.get("id"), "title": p.get("title"), "difficulty": p.get("difficulty")} for p in chosen],
        "start_ts": int(week_start),
        "end_ts": int(week_end),
    }


def contest_snapshot(user_email: str = "", limit: int = 10) -> dict[str, Any]:
    contest = weekly_contest_set()
    pids = list(contest.get("problem_ids") or [])
    if not pids:
        return {"contest": contest, "leaderboard": [], "user_rank": 0, "user_percentile": 0.0}
    conn = _conn()
    cur = conn.cursor()
    ts_col = submission_ts_column(conn)
    if not ts_col:
        conn.close()
        return {"contest": contest, "leaderboard": [], "user_rank": 0, "user_percentile": 0.0}
    placeholders = ",".join(["?"] * len(pids))
    params: list[Any] = list(pids)
    params.extend([int(contest.get("start_ts") or 0), int(contest.get("end_ts") or 0)])
    db.execute(
        cur,
        f"""
        SELECT user_email, problem_id, status, runtime_ms, {ts_col}
        FROM coding_submissions
        WHERE mode='submit' AND problem_id IN ({placeholders}) AND {ts_col}>=? AND {ts_col}<?
        ORDER BY {ts_col} DESC
        LIMIT 4000
        """,
        tuple(params),
    )
    rows = cur.fetchall()
    conn.close()

    board: dict[str, dict[str, Any]] = {}
    for user_email_row, pid, status, runtime_ms, ts in rows:
        user = str(user_email_row or "").strip().lower()
        if not user:
            continue
        bucket = board.setdefault(user, {"user_email": user, "by_problem": {}, "last_ts": int(ts or 0)})
        bucket["last_ts"] = max(bucket["last_ts"], int(ts or 0))
        best = bucket["by_problem"].get(pid)
        current = {"accepted": str(status or "") == "Accepted", "runtime_ms": float(runtime_ms or 0.0), "ts": int(ts or 0)}
        if best is None:
            bucket["by_problem"][pid] = current
        else:
            if current["accepted"] and (not best["accepted"] or current["runtime_ms"] < best["runtime_ms"]):
                bucket["by_problem"][pid] = current

    leaderboard = []
    for user, data in board.items():
        solved = 0
        penalty = 0.0
        for pid in pids:
            best = data["by_problem"].get(pid)
            if best and best["accepted"]:
                solved += 1
                penalty += max(1.0, best["runtime_ms"])
            elif best:
                penalty += 4500.0
        leaderboard.append(
            {
                "user_email": user,
                "solved": solved,
                "penalty": round(penalty, 1),
                "last_ts": int(data["last_ts"]),
            }
        )
    leaderboard.sort(key=lambda x: (x["solved"], -x["penalty"], -x["last_ts"]), reverse=True)
    top = leaderboard[: max(1, int(limit))]
    for idx, row in enumerate(top, start=1):
        row["rank"] = idx
    email = (user_email or "").strip().lower()
    user_rank = 0
    user_percentile = 0.0
    if email and leaderboard:
        for idx, row in enumerate(leaderboard, start=1):
            if row["user_email"] == email:
                user_rank = idx
                break
        if user_rank:
            user_percentile = round((1.0 - ((user_rank - 1) / max(1, len(leaderboard)))) * 100.0, 1)
    return {
        "contest": contest,
        "leaderboard": top,
        "user_rank": user_rank,
        "user_percentile": user_percentile,
    }


def plagiarism_alerts(limit: int = 20) -> list[dict[str, Any]]:
    conn = _conn()
    try:
        cur = conn.cursor()
        db.execute(
            cur,
            """
            SELECT problem_id, code_hash, COUNT(*) AS total_rows, COUNT(DISTINCT user_email) AS user_count, MAX(created_ts) AS last_ts
            FROM coding_attempt_timeline
            WHERE mode='submit' AND code_hash IS NOT NULL AND code_hash<>''
            GROUP BY problem_id, code_hash
            HAVING COUNT(DISTINCT user_email) >= 2
            ORDER BY user_count DESC, total_rows DESC, last_ts DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        )
        groups = cur.fetchall()
        if not groups:
            return []
        hashes = list({str(g[1]) for g in groups if g[1]})
        placeholders = ",".join("?" for _ in hashes)
        db.execute(
            cur,
            f"""
            SELECT problem_id, code_hash, user_email, code_preview, created_ts
            FROM coding_attempt_timeline
            WHERE mode='submit' AND code_hash IN ({placeholders})
            ORDER BY created_ts DESC
            """,
            tuple(hashes),
        )
        sample_rows = cur.fetchall()
    finally:
        conn.close()

    by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for p_id, c_hash, u_email, preview, ts_val in sample_rows:
        key = (str(p_id or ""), str(c_hash or ""))
        bucket = by_key.setdefault(key, [])
        if len(bucket) < 4:
            bucket.append({
                "user_email": str(u_email or ""),
                "code_preview": str(preview or ""),
                "ts": int(ts_val or 0),
            })

    alerts = []
    for problem_id, code_hash, total_rows, user_count, last_ts in groups:
        alerts.append(
            {
                "problem_id": str(problem_id or ""),
                "code_hash": str(code_hash or "")[:12],
                "total_rows": int(total_rows or 0),
                "user_count": int(user_count or 0),
                "last_ts": int(last_ts or 0),
                "samples": by_key.get((str(problem_id or ""), str(code_hash or "")), []),
            }
        )
    return alerts


_SIGNATURE_SPECS: list[tuple[str, str]] = [
    ("twoSum", "int_arr_int_to_int_arr"),
    ("fizzBuzz", "int_to_str_lines"),
    ("isValid", "str_to_bool"),
    ("reverseString", "str_to_str"),
    ("isPalindrome", "str_to_bool"),
    ("maxOfThree", "three_int_to_int"),
    ("sumArray", "int_arr_to_int"),
    ("countVowels", "str_to_int"),
    ("factorial", "int_to_int"),
    ("fib", "int_to_int"),
    ("search", "int_arr_int_to_int"),
    ("mergeTwoSorted", "two_int_arr_to_int_arr"),
    ("moveZeroes", "int_arr_to_int_arr"),
    ("isAnagram", "two_str_to_bool"),
    ("firstUniqChar", "str_to_int"),
    ("longestCommonPrefix", "str_arr_to_str"),
    ("productExceptSelf", "int_arr_to_int_arr"),
    ("majorityElement", "int_arr_to_int"),
    ("maxSubArray", "int_arr_to_int"),
    ("climbStairs", "int_to_int"),
    ("coinChange", "int_arr_int_to_int"),
    ("lengthOfLongestSubstring", "str_to_int"),
    ("findKthLargest", "int_arr_int_to_int"),
    ("containsDuplicate", "int_arr_to_bool"),
    ("topKFrequent", "int_arr_int_to_int_arr"),
    ("longestConsecutive", "int_arr_to_int"),
    ("subarraySum", "int_arr_int_to_int"),
    ("twoSumSorted", "int_arr_int_to_int_arr"),
    ("missingNumber", "int_arr_to_int"),
    ("sortColors", "int_arr_to_int_arr"),
    ("rotateArray", "int_arr_int_to_int_arr"),
    ("nextPermutation", "int_arr_to_int_arr"),
    ("groupAnagrams", "str_arr_to_str_groups"),
    ("findDuplicates", "int_arr_to_int_arr_or_none"),
    ("LRUCache", "lru_cache_ops"),
    ("maxArea", "int_arr_to_int"),
    ("trap", "int_arr_to_int"),
    ("maxProfit", "int_arr_to_int"),
    ("maxProfitMulti", "int_arr_to_int"),
    ("dailyTemperatures", "int_arr_to_int_arr"),
    ("searchRotated", "int_arr_int_to_int"),
    ("findMin", "int_arr_to_int"),
    ("maxSlidingWindow", "int_arr_int_to_int_arr"),
    ("largestRectangleArea", "int_arr_to_int"),
    ("maxTotalFruits", "int_arr_to_int"),
    ("asteroidCollision", "int_arr_to_int_arr_preserve_or_none"),
    ("findPeakElement", "int_arr_to_int"),
    ("findDuplicate", "int_arr_to_int"),
    ("reverseList", "int_arr_to_int_arr"),
    ("isPalindromeList", "int_arr_to_bool"),
    ("swapPairs", "int_arr_to_int_arr"),
    ("reorderList", "int_arr_to_int_arr"),
    ("minEatingSpeed", "int_arr_int_to_int"),
    ("shipWithinDays", "int_arr_int_to_int"),
    ("calculate", "str_to_int"),
    ("decodeString", "str_to_str"),
    ("checkInclusion", "two_str_to_bool"),
    ("minWindow", "two_str_to_str"),
    ("characterReplacement", "str_int_to_int"),
    ("evalRPN", "str_arr_to_int"),
    ("removeNthFromEnd", "int_arr_int_to_int_arr_or_empty"),
    ("addTwoNumbers", "two_int_arr_to_int_arr"),
    ("findMedianSortedArrays", "two_int_arr_to_float1"),
    ("invertTree", "str_to_str"),
    ("maxDepth", "str_to_int"),
    ("diameterOfBinaryTree", "str_to_int"),
    ("isBalanced", "str_to_bool"),
    ("isSameTree", "two_str_to_bool"),
    ("isSubtree", "two_str_to_bool"),
    ("levelOrder", "str_to_str"),
    ("rightSideView", "str_to_str"),
    ("isValidBST", "str_to_bool"),
    ("maxPathSum", "str_to_int"),
    ("goodNodes", "str_to_int"),
    ("lastStoneWeight", "int_arr_to_int"),
    ("isValidSudoku", "str_to_bool"),
    ("encodeStrings", "str_to_str"),
    ("threeSum", "str_to_str"),
    ("minStackOps", "str_to_str"),
    ("carFleet", "str_to_int"),
    ("searchMatrix", "str_to_bool"),
    ("timeMapOps", "str_to_str"),
    ("mergeKLists", "str_to_str"),
    ("lowestCommonAncestor", "str_to_int"),
    ("kthSmallest", "str_to_int"),
    ("buildTree", "str_to_str"),
    ("trieOps", "str_to_str"),
    ("kClosest", "str_to_str"),
    ("leastInterval", "str_int_to_int"),
    ("medianFinderOps", "str_to_str"),
    ("topKFrequentWords", "str_to_str"),
    ("reorganizeString", "str_to_str"),
    ("kthLargestStream", "str_to_str"),
    ("mergeIntervals", "str_to_str"),
    ("insertInterval", "str_to_str"),
    ("eraseOverlapIntervals", "str_to_int"),
    ("canAttendMeetings", "str_to_bool"),
    ("minMeetingRooms", "str_to_int"),
    ("canJump", "int_arr_to_bool"),
    ("jumpMin", "int_arr_to_int"),
    ("canCompleteCircuit", "str_to_int"),
    ("subsetsCount", "int_arr_to_int"),
    ("combinationSumCount", "int_arr_int_to_int"),
    ("permuteStr", "str_to_str"),
    ("generateParenthesis", "int_to_str_lines"),
    ("existWord", "str_to_bool"),
    ("letterCombinations", "str_to_str"),
    ("partitionCount", "str_to_int"),
    ("totalNQueens", "int_to_int"),
    ("numIslands", "str_to_int"),
    ("maxAreaOfIsland", "str_to_int"),
    ("orangesRotting", "str_to_int"),
    ("canFinish", "str_to_bool"),
    ("findOrder", "str_to_str"),
    ("networkDelayTime", "str_to_int"),
    ("ladderLength", "str_to_int"),
    ("solveRegions", "str_to_str"),
    ("countComponents", "str_to_int"),
    ("validTree", "str_to_bool"),
    ("pacificAtlanticCount", "str_to_int"),
    ("shortestPathBinaryMatrix", "str_to_int"),
    ("rob", "int_arr_to_int"),
    ("robCircle", "int_arr_to_int"),
    ("longestPalindromeLen", "str_to_int"),
    ("countSubstrings", "str_to_int"),
    ("numDecodings", "str_to_int"),
    ("maxProduct", "int_arr_to_int"),
    ("wordBreak", "str_to_bool"),
    ("lengthOfLIS", "int_arr_to_int"),
    ("canPartition", "int_arr_to_bool"),
    ("uniquePaths", "str_to_int"),
    ("minPathSum", "str_to_int"),
    ("longestCommonSubsequence", "two_str_to_int"),
    ("minDistance", "two_str_to_int"),
    ("changeWays", "str_to_int"),
    ("findTargetSumWays", "int_arr_int_to_int"),
    ("isInterleave", "str_to_bool"),
    ("numDistinct", "two_str_to_int"),
    ("singleNumber", "int_arr_to_int"),
    ("hammingWeight", "int_to_int"),
    ("countBits", "int_to_int_arr"),
    ("reverseBits", "int_to_int"),
    ("spiralOrder", "str_to_str"),
    ("minAddToMakeValid", "str_to_int"),
    ("minRemoveToMakeValid", "str_to_str"),
]


def get_effective_signature_specs() -> list[tuple[str, str]]:
    """Return built-in _SIGNATURE_SPECS merged with any published custom DB problem specs."""
    merged = list(_SIGNATURE_SPECS)
    seen = {fn for fn, _ in merged}
    try:
        for p in _load_custom_problem_rows():
            fn = str(p.get("entry_fn") or "").strip()
            shape = str(p.get("io_shape") or "").strip()
            if fn and shape and fn not in seen:
                merged.append((fn, shape))
                seen.add(fn)
    except Exception:
        pass
    return merged


_PY_DISPATCH_HELPER = """
def _rm_dispatch(_ns, data):
    _solve = _ns.get("solve")
    if callable(_solve):
        return _solve(data)
    _lines = [x.strip() for x in data.strip().splitlines() if x.strip()]
    _lru_cls = _ns.get("LRUCache")
    if _lru_cls is not None and _lines and _lines[0].lstrip("-").isdigit() and any(l.startswith(("put ", "get ")) for l in _lines[1:]):
        _cache = _lru_cls(int(_lines[0]))
        _outs = []
        for _ln in _lines[1:]:
            _parts = _ln.split()
            if _parts[0] == "put" and len(_parts) >= 3:
                _cache.put(int(_parts[1]), int(_parts[2]))
            elif _parts[0] == "get" and len(_parts) >= 2:
                _outs.append(str(_cache.get(int(_parts[1]))))
        return " ".join(_outs)
    _sol_cls = _ns.get("Solution")
    for _fn_name, _kind in _RM_SPECS:
        if _kind == "lru_cache_ops":
            continue
        if _sol_cls is not None and hasattr(_sol_cls, _fn_name):
            _fn = getattr(_sol_cls(), _fn_name)
            if _kind == "int_arr_int_to_int_arr":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                _target = int(_lines[1]) if len(_lines) > 1 else 0
                _ans = _fn(_nums, _target)
                return " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
            elif _kind == "int_to_str_lines":
                _n = int(_lines[0]) if _lines else 0
                _ans = _fn(_n)
                return "\\n".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
            elif _kind == "str_to_bool":
                return "true" if _fn(data.strip()) else "false"
            elif _kind == "int_arr_int_to_int":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                _target = int(_lines[1]) if len(_lines) > 1 else 0
                return str(_fn(_nums, _target))
            elif _kind == "two_int_arr_to_int_arr":
                _a = [int(v) for v in _lines[0].split()] if _lines else []
                _b = [int(v) for v in _lines[1].split()] if len(_lines) > 1 else []
                _ans = _fn(_a, _b)
                return " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
            elif _kind == "two_str_to_bool":
                _s = _lines[0] if _lines else ""
                _t = _lines[1] if len(_lines) > 1 else ""
                return "true" if _fn(_s, _t) else "false"
            elif _kind == "two_str_to_str":
                _s = _lines[0] if _lines else ""
                _t = _lines[1] if len(_lines) > 1 else ""
                _ans = _fn(_s, _t)
                return "" if _ans is None else str(_ans)
            elif _kind == "two_str_to_int":
                _s = _lines[0] if _lines else ""
                _t = _lines[1] if len(_lines) > 1 else ""
                return str(_fn(_s, _t))
            elif _kind == "int_to_int_arr":
                _n = int(_lines[0]) if _lines else 0
                _ans = _fn(_n)
                return " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
            elif _kind == "str_int_to_int":
                _s = _lines[0] if _lines else ""
                _k = int(_lines[1]) if len(_lines) > 1 else 0
                return str(_fn(_s, _k))
            elif _kind == "str_arr_to_int":
                _toks = _lines[0].split() if _lines else []
                return str(_fn(_toks))
            elif _kind == "int_arr_int_to_int_arr_or_empty":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                _n = int(_lines[1]) if len(_lines) > 1 else 0
                _ans = _fn(_nums, _n)
                return "empty" if not _ans else " ".join(str(x) for x in _ans)
            elif _kind == "two_int_arr_to_float1":
                _a = [int(v) for v in _lines[0].split()] if _lines else []
                _b = [int(v) for v in _lines[1].split()] if len(_lines) > 1 else []
                return f"{float(_fn(_a, _b)):.1f}"
            elif _kind == "str_to_str" or _kind == "str_to_int":
                return str(_fn(data.strip()))
            elif _kind == "int_to_int":
                return str(_fn(int(_lines[0]) if _lines else 0))
            elif _kind == "three_int_to_int":
                _nums = [int(v) for v in _lines[0].split()] if _lines else [0, 0, 0]
                return str(_fn(_nums[0], _nums[1], _nums[2]))
            elif _kind == "int_arr_to_int":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                return str(_fn(_nums))
            elif _kind == "int_arr_to_int_arr":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                _ans = _fn(_nums)
                return " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
            elif _kind == "int_arr_to_int_arr_or_none":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                _ans = _fn(_nums)
                if not _ans:
                    return "none"
                return " ".join(str(x) for x in sorted(_ans))
            elif _kind == "int_arr_to_int_arr_preserve_or_none":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                _ans = _fn(_nums)
                if not _ans:
                    return "none"
                return " ".join(str(x) for x in _ans)
            elif _kind == "int_arr_to_bool":
                _nums = [int(v) for v in _lines[0].split()] if _lines else []
                return "true" if _fn(_nums) else "false"
            elif _kind == "str_arr_to_str":
                _words = _lines[0].split() if _lines else []
                return str(_fn(_words))
            elif _kind == "str_arr_to_str_groups":
                _words = _lines[0].split() if _lines else []
                _groups = [sorted(list(g)) for g in (_fn(_words) or [])]
                _groups.sort(key=lambda g: (-len(g), g[0] if g else ""))
                return "|".join(" ".join(g) for g in _groups)
    raise TypeError("Define solve(input_data) or a matching Solution method.")
"""


def _runner_script_python(user_code: str) -> str:
    specs_literal = repr(get_effective_signature_specs())
    return f"""import __future__, sys
_RM_SPECS = {specs_literal}
{_PY_DISPATCH_HELPER}
_user_code = {user_code!r}
_ns = {{"__name__": "__main__"}}
exec(compile(_user_code, "<solution>", "exec", flags=__future__.annotations.compiler_flag), _ns)
result = _rm_dispatch(_ns, sys.stdin.read())
sys.stdout.write("" if result is None else str(result))
"""


def _runner_script_python_batch(user_code: str, inputs: list[str]) -> str:
    import json

    specs_literal = repr(get_effective_signature_specs())
    inputs_literal = json.dumps(inputs)
    return f"""import __future__, io, json, sys, time, traceback
_RM_SPECS = {specs_literal}
{_PY_DISPATCH_HELPER}
_user_code = {user_code!r}
_inputs = {inputs_literal}
_orig_stdout = sys.stdout
_out = []
try:
    _ns = {{"__name__": "__main__"}}
    sys.stdout = io.StringIO()
    exec(compile(_user_code, "<solution>", "exec", flags=__future__.annotations.compiler_flag), _ns)
    sys.stdout = _orig_stdout
    for _inp in _inputs:
        _t0 = time.perf_counter()
        _buf = io.StringIO()
        try:
            sys.stdout = _buf
            _val = _rm_dispatch(_ns, _inp)
            _out.append({{"ok": True, "out": "" if _val is None else str(_val), "err": "", "ms": round((time.perf_counter() - _t0) * 1000.0, 2)}})
        except Exception as _exc:
            _tb = traceback.extract_tb(_exc.__traceback__)
            _loc = f" (line {{_tb[-1].lineno}})" if _tb and _tb[-1].filename == "<solution>" else ""
            _out.append({{"ok": False, "out": "", "err": f"{{type(_exc).__name__}}: {{_exc}}{{_loc}}", "ms": round((time.perf_counter() - _t0) * 1000.0, 2)}})
        finally:
            sys.stdout = _orig_stdout
except SyntaxError as _exc:
    sys.stdout = _orig_stdout
    _msg = f"SyntaxError: {{_exc.msg}} (line {{_exc.lineno}})"
    _out = [{{"ok": False, "out": "", "err": _msg, "ms": 0.0}} for _ in _inputs]
except Exception as _exc:
    sys.stdout = _orig_stdout
    _msg = f"{{type(_exc).__name__}}: {{_exc}}"
    _out = [{{"ok": False, "out": "", "err": _msg, "ms": 0.0}} for _ in _inputs]
_orig_stdout.write("\\n__RM_BATCH__:" + json.dumps(_out))
"""


def _runner_script_js(user_code: str) -> str:
    import json

    specs_json = json.dumps(get_effective_signature_specs())
    return f"""{user_code}

const fs = require("fs");
const data = fs.readFileSync(0, "utf8");
const _SPECS = {specs_json};
try {{
  let out;
  if (typeof solve === "function") {{
    out = solve(data);
  }} else if (typeof LRUCache === "function") {{
    const _lines = String(data || "").split("\\n").map((s) => s.trim()).filter(Boolean);
    const _cache = new LRUCache(_lines[0] ? Number(_lines[0]) : 0);
    const _outs = [];
    for (let _k = 1; _k < _lines.length; _k++) {{
      const _ps = _lines[_k].split(/\\s+/);
      if (_ps[0] === "put" && _ps.length >= 3) _cache.put(Number(_ps[1]), Number(_ps[2]));
      else if (_ps[0] === "get" && _ps.length >= 2) _outs.push(String(_cache.get(Number(_ps[1]))));
    }}
    out = _outs.join(" ");
  }} else {{
    let matched = false;
    const _lines = String(data || "").split("\\n").map((s) => s.trim()).filter(Boolean);
    for (const [_name, _kind] of _SPECS) {{
      let _fn = null;
      try {{ _fn = eval("typeof " + _name + " === 'function' ? " + _name + " : null"); }} catch (_) {{}}
      if (!_fn) continue;
      if (_kind === "int_arr_int_to_int_arr") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _target = _lines[1] !== undefined ? Number(_lines[1]) : 0;
        const _ans = _fn(_nums, _target);
        out = Array.isArray(_ans) ? _ans.join(" ") : _ans;
      }} else if (_kind === "int_to_str_lines") {{
        const _ans = _fn(_lines[0] ? Number(_lines[0]) : 0);
        out = Array.isArray(_ans) ? _ans.join("\\n") : _ans;
      }} else if (_kind === "str_to_bool") {{
        out = _fn(String(data || "").trim()) ? "true" : "false";
      }} else if (_kind === "int_arr_int_to_int") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _target = _lines[1] !== undefined ? Number(_lines[1]) : 0;
        out = String(_fn(_nums, _target));
      }} else if (_kind === "two_int_arr_to_int_arr") {{
        const _a = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _b = _lines[1] ? _lines[1].split(/\\s+/).map(Number) : [];
        const _ans = _fn(_a, _b);
        out = Array.isArray(_ans) ? _ans.join(" ") : _ans;
      }} else if (_kind === "two_str_to_bool") {{
        out = _fn(_lines[0] || "", _lines[1] || "") ? "true" : "false";
      }} else if (_kind === "two_str_to_str") {{
        const _ans = _fn(_lines[0] || "", _lines[1] || "");
        out = _ans === null || _ans === undefined ? "" : String(_ans);
      }} else if (_kind === "two_str_to_int") {{
        out = String(_fn(_lines[0] || "", _lines[1] || ""));
      }} else if (_kind === "int_to_int_arr") {{
        const _ans = _fn(_lines[0] ? Number(_lines[0]) : 0);
        out = Array.isArray(_ans) ? _ans.join(" ") : _ans;
      }} else if (_kind === "str_int_to_int") {{
        out = String(_fn(_lines[0] || "", _lines[1] !== undefined ? Number(_lines[1]) : 0));
      }} else if (_kind === "str_arr_to_int") {{
        const _toks = _lines[0] ? _lines[0].split(/\\s+/).filter(Boolean) : [];
        out = String(_fn(_toks));
      }} else if (_kind === "int_arr_int_to_int_arr_or_empty") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _n = _lines[1] !== undefined ? Number(_lines[1]) : 0;
        const _ans = _fn(_nums, _n);
        out = (!Array.isArray(_ans) || !_ans.length) ? "empty" : _ans.join(" ");
      }} else if (_kind === "two_int_arr_to_float1") {{
        const _a = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _b = _lines[1] ? _lines[1].split(/\\s+/).map(Number) : [];
        out = Number(_fn(_a, _b)).toFixed(1);
      }} else if (_kind === "str_to_str" || _kind === "str_to_int") {{
        out = String(_fn(String(data || "").trim()));
      }} else if (_kind === "int_to_int") {{
        out = String(_fn(_lines[0] ? Number(_lines[0]) : 0));
      }} else if (_kind === "three_int_to_int") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [0, 0, 0];
        out = String(_fn(_nums[0], _nums[1], _nums[2]));
      }} else if (_kind === "int_arr_to_int") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        out = String(_fn(_nums));
      }} else if (_kind === "int_arr_to_int_arr") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _ans = _fn(_nums);
        out = Array.isArray(_ans) ? _ans.join(" ") : _ans;
      }} else if (_kind === "int_arr_to_bool") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        out = _fn(_nums) ? "true" : "false";
      }} else if (_kind === "int_arr_to_int_arr_or_none") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _ans = _fn(_nums);
        out = (!Array.isArray(_ans) || !_ans.length) ? "none" : _ans.slice().sort((a, b) => a - b).join(" ");
      }} else if (_kind === "int_arr_to_int_arr_preserve_or_none") {{
        const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
        const _ans = _fn(_nums);
        out = (!Array.isArray(_ans) || !_ans.length) ? "none" : _ans.join(" ");
      }} else if (_kind === "str_arr_to_str_groups") {{
        const _words = _lines[0] ? _lines[0].split(/\\s+/).filter(Boolean) : [];
        const _groups = (_fn(_words) || []).map((g) => g.slice().sort()).sort((a, b) => (b.length - a.length) || String(a[0] || "").localeCompare(String(b[0] || "")));
        out = _groups.map((g) => g.join(" ")).join("|");
      }} else if (_kind === "lru_cache_ops") {{
        continue;
      }} else if (_kind === "str_arr_to_str") {{
        const _words = _lines[0] ? _lines[0].split(/\\s+/).filter(Boolean) : [];
        out = String(_fn(_words));
      }}
      matched = true;
      break;
    }}
    if (!matched) throw new TypeError("Define solve(inputData) or a matching Solution function.");
  }}
  Promise.resolve(out)
    .then((val) => process.stdout.write(String(val ?? "")))
    .catch((err) => {{
      console.error(String(err));
      process.exit(1);
    }});
}} catch (e) {{
  console.error(String(e));
  process.exit(1);
}}
"""


def _match_signature_spec(user_code: str) -> Optional[tuple[str, str]]:
    src = user_code or ""
    if "solve(" in src:
        return None
    if "class LRUCache" in src:
        return "LRUCache", "lru_cache_ops"
    for fn_name, kind in get_effective_signature_specs():
        if kind == "lru_cache_ops":
            continue
        if f"{fn_name}(" in src:
            return fn_name, kind
    return None


def _runner_script_java(user_code: str) -> tuple[str, str]:
    matched = _match_signature_spec(user_code)
    if matched:
        fn_name, kind = matched
        helpers = """
  static int[] parseInts(String line) {
    if (line == null || line.trim().isEmpty()) return new int[0];
    String[] parts = line.trim().split("\\\\s+");
    int[] arr = new int[parts.length];
    for (int i = 0; i < parts.length; i++) arr[i] = Integer.parseInt(parts[i]);
    return arr;
  }
  static String joinInts(int[] arr) {
    if (arr == null || arr.length == 0) return "";
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < arr.length; i++) {
      if (i > 0) sb.append(" ");
      sb.append(arr[i]);
    }
    return sb.toString();
  }
"""
        bodies = {
            "int_arr_int_to_int_arr": f"int[] a = parseInts(l0); int b = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); System.out.print(joinInts(new Solution().{fn_name}(a, b)));",
            "int_to_str_lines": f"int n = Integer.parseInt((l0 == null ? \"0\" : l0.trim())); java.util.List<String> ans = new Solution().{fn_name}(n); System.out.print(ans == null ? \"\" : String.join(\"\\n\", ans));",
            "str_to_bool": f"System.out.print(new Solution().{fn_name}(all.trim()) ? \"true\" : \"false\");",
            "int_arr_int_to_int": f"int[] a = parseInts(l0); int b = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); System.out.print(new Solution().{fn_name}(a, b));",
            "two_int_arr_to_int_arr": f"int[] a = parseInts(l0); int[] b = parseInts(l1); System.out.print(joinInts(new Solution().{fn_name}(a, b)));",
            "two_str_to_bool": f"System.out.print(new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), l1 == null ? \"\" : l1.trim()) ? \"true\" : \"false\");",
        "two_str_to_str": f"String out = new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), l1 == null ? \"\" : l1.trim()); System.out.print(out == null ? \"\" : out);",
        "two_str_to_int": f"System.out.print(new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), l1 == null ? \"\" : l1.trim()));",
        "int_to_int_arr": f"int n = Integer.parseInt((l0 == null ? \"0\" : l0.trim())); System.out.print(joinInts(new Solution().{fn_name}(n)));",
        "str_int_to_int": f"int k = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); System.out.print(new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), k));",
        "str_arr_to_int": f"String[] toks = (l0 == null || l0.trim().isEmpty()) ? new String[0] : l0.trim().split(\"\\\\s+\"); System.out.print(new Solution().{fn_name}(toks));",
        "int_arr_int_to_int_arr_or_empty": f"int[] a = parseInts(l0); int n = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); int[] r = new Solution().{fn_name}(a, n); System.out.print((r == null || r.length == 0) ? \"empty\" : joinInts(r));",
        "two_int_arr_to_float1": f"int[] a = parseInts(l0); int[] b = parseInts(l1); System.out.print(String.format(java.util.Locale.US, \"%.1f\", new Solution().{fn_name}(a, b)));",
            "str_to_str": f"String out = new Solution().{fn_name}(all.trim()); System.out.print(out == null ? \"\" : out);",
            "str_to_int": f"System.out.print(new Solution().{fn_name}(all.trim()));",
            "int_to_int": f"int n = Integer.parseInt((l0 == null ? \"0\" : l0.trim())); System.out.print(new Solution().{fn_name}(n));",
            "three_int_to_int": f"int[] a = parseInts(l0); System.out.print(new Solution().{fn_name}(a[0], a[1], a[2]));",
            "int_arr_to_int": f"int[] a = parseInts(l0); System.out.print(new Solution().{fn_name}(a));",
            "int_arr_to_int_arr": f"int[] a = parseInts(l0); System.out.print(joinInts(new Solution().{fn_name}(a)));",
            "int_arr_to_bool": f"int[] a = parseInts(l0); System.out.print(new Solution().{fn_name}(a) ? \"true\" : \"false\");",
            "int_arr_to_int_arr_or_none": f"int[] a = parseInts(l0); int[] r = new Solution().{fn_name}(a); if (r == null || r.length == 0) System.out.print(\"none\"); else {{ java.util.Arrays.sort(r); System.out.print(joinInts(r)); }}",
        "int_arr_to_int_arr_preserve_or_none": f"int[] a = parseInts(l0); int[] r = new Solution().{fn_name}(a); if (r == null || r.length == 0) System.out.print(\"none\"); else System.out.print(joinInts(r));",
            "str_arr_to_str_groups": f"String[] w = (l0 == null || l0.trim().isEmpty()) ? new String[0] : l0.trim().split(\"\\\\s+\"); java.util.List<java.util.List<String>> gs = new Solution().{fn_name}(w); java.util.List<java.util.List<String>> norm = new java.util.ArrayList<>(); if (gs != null) for (java.util.List<String> g : gs) {{ java.util.List<String> c = new java.util.ArrayList<>(g); java.util.Collections.sort(c); norm.add(c); }} norm.sort((x, y) -> x.size() != y.size() ? y.size() - x.size() : (x.isEmpty() ? \"\" : x.get(0)).compareTo(y.isEmpty() ? \"\" : y.get(0))); java.util.List<String> out = new java.util.ArrayList<>(); for (java.util.List<String> g : norm) out.add(String.join(\" \", g)); System.out.print(String.join(\"|\", out));",
            "lru_cache_ops": "String[] ls = all.trim().split(\"\\\\n+\"); LRUCache cache = new LRUCache(Integer.parseInt(ls[0].trim())); java.util.List<String> outs = new java.util.ArrayList<>(); for (int i = 1; i < ls.length; i++) { String[] ps = ls[i].trim().split(\"\\\\s+\"); if (ps[0].equals(\"put\") && ps.length >= 3) cache.put(Integer.parseInt(ps[1]), Integer.parseInt(ps[2])); else if (ps[0].equals(\"get\") && ps.length >= 2) outs.add(String.valueOf(cache.get(Integer.parseInt(ps[1])))); } System.out.print(String.join(\" \", outs));",
            "str_arr_to_str": f"String[] w = (l0 == null || l0.trim().isEmpty()) ? new String[0] : l0.trim().split(\"\\\\s+\"); String out = new Solution().{fn_name}(w); System.out.print(out == null ? \"\" : out);",
        }
        body = bodies[kind]
        runner = f"""
import java.io.*;

public class Main {{{helpers}
  public static void main(String[] args) throws Exception {{
    BufferedReader br = new BufferedReader(new InputStreamReader(System.in));
    StringBuilder sb = new StringBuilder();
    String line;
    String l0 = null, l1 = null;
    while ((line = br.readLine()) != null) {{
      if (l0 == null) l0 = line;
      else if (l1 == null) l1 = line;
      sb.append(line).append("\\n");
    }}
    String all = sb.toString();
    {body}
  }}
}}
"""
        return user_code, runner
    runner = """
import java.io.*;

public class Main {
  public static void main(String[] args) throws Exception {
    StringBuilder sb = new StringBuilder();
    BufferedReader br = new BufferedReader(new InputStreamReader(System.in));
    String line;
    while ((line = br.readLine()) != null) {
      sb.append(line);
      sb.append("\\n");
    }
    String data = sb.toString();
    String out = Solution.solve(data);
    if (out == null) out = "";
    System.out.print(out);
  }
}
"""
    return user_code, runner


def _runner_script_cpp(user_code: str) -> str:
    matched = _match_signature_spec(user_code)
    if matched:
        fn_name, kind = matched
        bodies = {
            "int_arr_int_to_int_arr": f"auto a = _parse_ints(l0); int b = l1.empty() ? 0 : std::stoi(l1); std::cout << _join_ints(Solution().{fn_name}(a, b));",
            "int_to_str_lines": f"int n = l0.empty() ? 0 : std::stoi(l0); auto ans = Solution().{fn_name}(n); for (size_t i = 0; i < ans.size(); ++i) {{ if (i) std::cout << \"\\n\"; std::cout << ans[i]; }}",
            "str_to_bool": f"std::cout << (Solution().{fn_name}(_trim(all)) ? \"true\" : \"false\");",
            "int_arr_int_to_int": f"auto a = _parse_ints(l0); int b = l1.empty() ? 0 : std::stoi(l1); std::cout << Solution().{fn_name}(a, b);",
            "two_int_arr_to_int_arr": f"auto a = _parse_ints(l0); auto b = _parse_ints(l1); std::cout << _join_ints(Solution().{fn_name}(a, b));",
            "two_str_to_bool": f"std::cout << (Solution().{fn_name}(_trim(l0), _trim(l1)) ? \"true\" : \"false\");",
        "two_str_to_str": f"std::cout << Solution().{fn_name}(_trim(l0), _trim(l1));",
        "two_str_to_int": f"std::cout << Solution().{fn_name}(_trim(l0), _trim(l1));",
        "int_to_int_arr": f"int n = l0.empty() ? 0 : std::stoi(l0); std::cout << _join_ints(Solution().{fn_name}(n));",
        "str_int_to_int": f"int k = l1.empty() ? 0 : std::stoi(l1); std::cout << Solution().{fn_name}(_trim(l0), k);",
        "str_arr_to_int": f"std::istringstream iss(l0); std::vector<std::string> toks; std::string tok; while (iss >> tok) toks.push_back(tok); std::cout << Solution().{fn_name}(toks);",
        "int_arr_int_to_int_arr_or_empty": f"auto a = _parse_ints(l0); int n = l1.empty() ? 0 : std::stoi(l1); auto r = Solution().{fn_name}(a, n); std::cout << (r.empty() ? \"empty\" : _join_ints(r));",
        "two_int_arr_to_float1": f"auto a = _parse_ints(l0); auto b = _parse_ints(l1); std::cout << std::fixed << std::setprecision(1) << Solution().{fn_name}(a, b);",
            "str_to_str": f"std::cout << Solution().{fn_name}(_trim(all));",
            "str_to_int": f"std::cout << Solution().{fn_name}(_trim(all));",
            "int_to_int": f"int n = l0.empty() ? 0 : std::stoi(l0); std::cout << Solution().{fn_name}(n);",
            "three_int_to_int": f"auto a = _parse_ints(l0); std::cout << Solution().{fn_name}(a[0], a[1], a[2]);",
            "int_arr_to_int": f"auto a = _parse_ints(l0); std::cout << Solution().{fn_name}(a);",
            "int_arr_to_int_arr": f"auto a = _parse_ints(l0); std::cout << _join_ints(Solution().{fn_name}(a));",
            "int_arr_to_bool": f"auto a = _parse_ints(l0); std::cout << (Solution().{fn_name}(a) ? \"true\" : \"false\");",
            "int_arr_to_int_arr_or_none": f"auto a = _parse_ints(l0); auto r = Solution().{fn_name}(a); if (r.empty()) std::cout << \"none\"; else {{ std::sort(r.begin(), r.end()); std::cout << _join_ints(r); }}",
        "int_arr_to_int_arr_preserve_or_none": f"auto a = _parse_ints(l0); auto r = Solution().{fn_name}(a); if (r.empty()) std::cout << \"none\"; else std::cout << _join_ints(r);",
            "str_arr_to_str_groups": f"std::istringstream iss(l0); std::vector<std::string> w; std::string tok; while (iss >> tok) w.push_back(tok); auto gs = Solution().{fn_name}(w); for (auto& g : gs) std::sort(g.begin(), g.end()); std::sort(gs.begin(), gs.end(), [](const auto& a, const auto& b){{ return a.size() != b.size() ? a.size() > b.size() : (a.empty()?\"\":a[0]) < (b.empty()?\"\":b[0]); }}); for (size_t i=0;i<gs.size();++i){{ if(i) std::cout<<\"|\"; for(size_t j=0;j<gs[i].size();++j){{ if(j) std::cout<<\" \"; std::cout<<gs[i][j]; }} }}",
            "lru_cache_ops": "int cap = l0.empty() ? 0 : std::stoi(l0); LRUCache cache(cap); std::istringstream _all(all); std::string _ln; std::getline(_all, _ln); bool _first = true; while (std::getline(_all, _ln)) { std::istringstream _ps(_ln); std::string op; if (!(_ps >> op)) continue; if (op == \"put\") { int k=0, v=0; _ps >> k >> v; cache.put(k, v); } else if (op == \"get\") { int k=0; _ps >> k; if (!_first) std::cout << \" \"; _first = false; std::cout << cache.get(k); } }",
            "str_arr_to_str": f"std::istringstream iss(l0); std::vector<std::string> w; std::string tok; while (iss >> tok) w.push_back(tok); std::cout << Solution().{fn_name}(w);",
        }
        body = bodies[kind]
        return f"""#include <algorithm>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
{user_code}

static std::string _trim(const std::string& s) {{
    size_t a = s.find_first_not_of(" \\t\\r\\n");
    if (a == std::string::npos) return "";
    size_t b = s.find_last_not_of(" \\t\\r\\n");
    return s.substr(a, b - a + 1);
}}
static std::vector<int> _parse_ints(const std::string& s) {{
    std::istringstream iss(s);
    std::vector<int> v;
    int x = 0;
    while (iss >> x) v.push_back(x);
    return v;
}}
static std::string _join_ints(const std::vector<int>& v) {{
    std::string out;
    for (size_t i = 0; i < v.size(); ++i) {{
        if (i) out += " ";
        out += std::to_string(v[i]);
    }}
    return out;
}}

int main() {{
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string l0, l1, line, all;
    bool has0 = false, has1 = false;
    while (std::getline(std::cin, line)) {{
        if (!has0) {{ l0 = line; has0 = true; }}
        else if (!has1) {{ l1 = line; has1 = true; }}
        all += line + "\\n";
    }}
    {body}
    return 0;
}}
"""
    return f"""{user_code}

int main() {{
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string input((std::istreambuf_iterator<char>(std::cin)), std::istreambuf_iterator<char>());
    std::string out = solve(input);
    std::cout << out;
    return 0;
}}
"""


_SHARED_EVAL_POOL = None
_SHARED_EVAL_POOL_LOCK = __import__("threading").Lock()


def _get_eval_pool():
    global _SHARED_EVAL_POOL
    if _SHARED_EVAL_POOL is None:
        with _SHARED_EVAL_POOL_LOCK:
            if _SHARED_EVAL_POOL is None:
                from concurrent.futures import ThreadPoolExecutor

                _SHARED_EVAL_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="coding-eval")
    return _SHARED_EVAL_POOL


def run_code_once(
    code: str,
    input_data: str,
    language: str = "python",
    timeout_sec: float = 2.0,
) -> tuple[bool, str, str, float]:
    from services.coding.sandbox import run_sandboxed

    lang = (language or "python").lower()
    if lang == "javascript":
        wrapped = _runner_script_js(code)
        java_pair = None
    elif lang == "java":
        wrapped = ""
        java_pair = _runner_script_java(code)
    elif lang == "cpp":
        wrapped = _runner_script_cpp(code)
        java_pair = None
    else:
        wrapped = _runner_script_python(code)
        java_pair = None

    ok, stdout, stderr, elapsed = run_sandboxed(
        user_code=code,
        wrapped_code=wrapped,
        input_data=input_data,
        language=lang,
        timeout_sec=timeout_sec,
        java_pair=java_pair,
    )
    return ok, stdout, normalize_runtime_error(stderr), elapsed


def _encode_length_prefixed_inputs(inputs: list[str]) -> str:
    parts = [f"{len(inputs)}\n"]
    for item in inputs:
        raw = str(item or "")
        parts.append(f"{len(raw.encode('utf-8'))}\n{raw}")
    return "".join(parts)


def _parse_batch_results(stdout: str, expected_count: int) -> Optional[list[tuple[bool, str, str, float]]]:
    marker = "__RM_BATCH__:"
    if marker not in (stdout or ""):
        return None
    raw = stdout.rsplit(marker, 1)[1].strip()
    try:
        items = json.loads(raw)
        if isinstance(items, list) and len(items) == expected_count:
            return [
                (
                    bool(it.get("ok")),
                    str(it.get("out") or ""),
                    normalize_runtime_error(str(it.get("err") or "")) if str(it.get("err") or "").strip() else "",
                    float(it.get("ms") or 0.0),
                )
                for it in items
            ]
    except Exception:
        return None
    return None


def _runner_script_js_batch(
    user_code: str,
    inputs: list[str],
    specs_override: Optional[list[tuple[str, str]]] = None,
) -> str:
    import json

    specs = specs_override if specs_override is not None else get_effective_signature_specs()
    specs_json = json.dumps(specs)
    inputs_json = json.dumps(inputs)
    return f"""const _RM_ORIG_WRITE = process.stdout.write.bind(process.stdout);
const _RM_ORIG_LOG = console.log.bind(console);
const _RM_INPUTS = {inputs_json};
const _RM_SPECS = {specs_json};
const _RM_OUT = [];
function _rmDispatch(data) {{
  if (typeof solve === "function") return solve(data);
  if (typeof LRUCache === "function") {{
    const _lines = String(data || "").split("\\n").map((s) => s.trim()).filter(Boolean);
    if (_lines.length && Number.isInteger(Number(_lines[0])) && _lines.slice(1).some((l) => l.startsWith("put ") || l.startsWith("get "))) {{
      const _cache = new LRUCache(Number(_lines[0]));
      const _outs = [];
      for (let _k = 1; _k < _lines.length; _k++) {{
        const _ps = _lines[_k].split(/\\s+/);
        if (_ps[0] === "put" && _ps.length >= 3) _cache.put(Number(_ps[1]), Number(_ps[2]));
        else if (_ps[0] === "get" && _ps.length >= 2) _outs.push(String(_cache.get(Number(_ps[1]))));
      }}
      return _outs.join(" ");
    }}
    throw new TypeError("Invalid LRUCache input: first line must be integer capacity followed by put/get operations.");
  }}
  const _lines = String(data || "").split("\\n").map((s) => s.trim()).filter(Boolean);
  for (const [_name, _kind] of _RM_SPECS) {{
    if (_kind === "lru_cache_ops") continue;
    let _fn = null;
    try {{ _fn = eval("typeof " + _name + " === 'function' ? " + _name + " : null"); }} catch (_) {{}}
    if (!_fn) continue;
    if (_kind === "int_arr_int_to_int_arr") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _target = _lines[1] !== undefined ? Number(_lines[1]) : 0;
      const _ans = _fn(_nums, _target);
      return Array.isArray(_ans) ? _ans.join(" ") : _ans;
    }} else if (_kind === "int_to_str_lines") {{
      const _ans = _fn(_lines[0] ? Number(_lines[0]) : 0);
      return Array.isArray(_ans) ? _ans.join("\\n") : _ans;
    }} else if (_kind === "str_to_bool") {{
      return _fn(String(data || "").trim()) ? "true" : "false";
    }} else if (_kind === "int_arr_int_to_int") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _target = _lines[1] !== undefined ? Number(_lines[1]) : 0;
      return String(_fn(_nums, _target));
    }} else if (_kind === "two_int_arr_to_int_arr") {{
      const _a = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _b = _lines[1] ? _lines[1].split(/\\s+/).map(Number) : [];
      const _ans = _fn(_a, _b);
      return Array.isArray(_ans) ? _ans.join(" ") : _ans;
    }} else if (_kind === "two_str_to_bool") {{
      return _fn(_lines[0] || "", _lines[1] || "") ? "true" : "false";
    }} else if (_kind === "two_str_to_str") {{
      const _ans = _fn(_lines[0] || "", _lines[1] || "");
      return _ans === null || _ans === undefined ? "" : String(_ans);
    }} else if (_kind === "two_str_to_int") {{
      return String(_fn(_lines[0] || "", _lines[1] || ""));
    }} else if (_kind === "int_to_int_arr") {{
      const _ans = _fn(_lines[0] ? Number(_lines[0]) : 0);
      return Array.isArray(_ans) ? _ans.join(" ") : _ans;
    }} else if (_kind === "str_int_to_int") {{
      return String(_fn(_lines[0] || "", _lines[1] !== undefined ? Number(_lines[1]) : 0));
    }} else if (_kind === "str_arr_to_int") {{
      const _toks = _lines[0] ? _lines[0].split(/\\s+/).filter(Boolean) : [];
      return String(_fn(_toks));
    }} else if (_kind === "int_arr_int_to_int_arr_or_empty") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _n = _lines[1] !== undefined ? Number(_lines[1]) : 0;
      const _ans = _fn(_nums, _n);
      return (!Array.isArray(_ans) || !_ans.length) ? "empty" : _ans.join(" ");
    }} else if (_kind === "two_int_arr_to_float1") {{
      const _a = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _b = _lines[1] ? _lines[1].split(/\\s+/).map(Number) : [];
      return Number(_fn(_a, _b)).toFixed(1);
    }} else if (_kind === "str_to_str" || _kind === "str_to_int") {{
      return String(_fn(String(data || "").trim()));
    }} else if (_kind === "int_to_int") {{
      return String(_fn(_lines[0] ? Number(_lines[0]) : 0));
    }} else if (_kind === "three_int_to_int") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [0, 0, 0];
      return String(_fn(_nums[0], _nums[1], _nums[2]));
    }} else if (_kind === "int_arr_to_int") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      return String(_fn(_nums));
    }} else if (_kind === "int_arr_to_int_arr") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _ans = _fn(_nums);
      return Array.isArray(_ans) ? _ans.join(" ") : _ans;
    }} else if (_kind === "int_arr_to_bool") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      return _fn(_nums) ? "true" : "false";
    }} else if (_kind === "int_arr_to_int_arr_or_none") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _ans = _fn(_nums);
      return (!Array.isArray(_ans) || !_ans.length) ? "none" : _ans.slice().sort((a, b) => a - b).join(" ");
    }} else if (_kind === "int_arr_to_int_arr_preserve_or_none") {{
      const _nums = _lines[0] ? _lines[0].split(/\\s+/).map(Number) : [];
      const _ans = _fn(_nums);
      return (!Array.isArray(_ans) || !_ans.length) ? "none" : _ans.join(" ");
    }} else if (_kind === "str_arr_to_str_groups") {{
      const _words = _lines[0] ? _lines[0].split(/\\s+/).filter(Boolean) : [];
      const _groups = (_fn(_words) || []).map((g) => g.slice().sort()).sort((a, b) => (b.length - a.length) || String(a[0] || "").localeCompare(String(b[0] || "")));
      return _groups.map((g) => g.join(" ")).join("|");
    }} else if (_kind === "str_arr_to_str") {{
      const _words = _lines[0] ? _lines[0].split(/\\s+/).filter(Boolean) : [];
      return String(_fn(_words));
    }}
  }}
  throw new TypeError("Define solve(inputData) or a matching Solution function.");
}}
{user_code}
(async () => {{
  process.stdout.write = () => true;
  console.log = () => {{}};
  for (const _inp of _RM_INPUTS) {{
    const _t0 = Date.now();
    try {{
      const _val = await Promise.resolve(_rmDispatch(_inp));
      _RM_OUT.push({{ ok: true, out: _val === null || _val === undefined ? "" : String(_val), err: "", ms: Date.now() - _t0 }});
    }} catch (_err) {{
      _RM_OUT.push({{ ok: false, out: "", err: String(_err && _err.message ? (_err.name ? _err.name + ": " + _err.message : _err.message) : _err), ms: Date.now() - _t0 }});
    }}
  }}
  process.stdout.write = _RM_ORIG_WRITE;
  console.log = _RM_ORIG_LOG;
  _RM_ORIG_WRITE("\\n__RM_BATCH__:" + JSON.stringify(_RM_OUT));
}})();
"""


def _java_case_body(user_code: str, spec_override: Optional[tuple[str, str]] = None) -> Optional[str]:
    matched = spec_override or _match_signature_spec(user_code)
    if not matched:
        return None
    fn_name, kind = matched
    bodies = {
        "int_arr_int_to_int_arr": f"int[] a = parseInts(l0); int b = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); System.out.print(joinInts(new Solution().{fn_name}(a, b)));",
        "int_to_str_lines": f"int n = Integer.parseInt((l0 == null ? \"0\" : l0.trim())); java.util.List<String> ans = new Solution().{fn_name}(n); System.out.print(ans == null ? \"\" : String.join(\"\\n\", ans));",
        "str_to_bool": f"System.out.print(new Solution().{fn_name}(all.trim()) ? \"true\" : \"false\");",
        "int_arr_int_to_int": f"int[] a = parseInts(l0); int b = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); System.out.print(new Solution().{fn_name}(a, b));",
        "two_int_arr_to_int_arr": f"int[] a = parseInts(l0); int[] b = parseInts(l1); System.out.print(joinInts(new Solution().{fn_name}(a, b)));",
        "two_str_to_bool": f"System.out.print(new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), l1 == null ? \"\" : l1.trim()) ? \"true\" : \"false\");",
        "two_str_to_str": f"String out = new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), l1 == null ? \"\" : l1.trim()); System.out.print(out == null ? \"\" : out);",
        "two_str_to_int": f"System.out.print(new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), l1 == null ? \"\" : l1.trim()));",
        "int_to_int_arr": f"int n = Integer.parseInt((l0 == null ? \"0\" : l0.trim())); System.out.print(joinInts(new Solution().{fn_name}(n)));",
        "str_int_to_int": f"int k = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); System.out.print(new Solution().{fn_name}(l0 == null ? \"\" : l0.trim(), k));",
        "str_arr_to_int": f"String[] toks = (l0 == null || l0.trim().isEmpty()) ? new String[0] : l0.trim().split(\"\\\\s+\"); System.out.print(new Solution().{fn_name}(toks));",
        "int_arr_int_to_int_arr_or_empty": f"int[] a = parseInts(l0); int n = Integer.parseInt((l1 == null ? \"0\" : l1.trim())); int[] r = new Solution().{fn_name}(a, n); System.out.print((r == null || r.length == 0) ? \"empty\" : joinInts(r));",
        "two_int_arr_to_float1": f"int[] a = parseInts(l0); int[] b = parseInts(l1); System.out.print(String.format(java.util.Locale.US, \"%.1f\", new Solution().{fn_name}(a, b)));",
        "str_to_str": f"String out = new Solution().{fn_name}(all.trim()); System.out.print(out == null ? \"\" : out);",
        "str_to_int": f"System.out.print(new Solution().{fn_name}(all.trim()));",
        "int_to_int": f"int n = Integer.parseInt((l0 == null ? \"0\" : l0.trim())); System.out.print(new Solution().{fn_name}(n));",
        "three_int_to_int": f"int[] a = parseInts(l0); System.out.print(new Solution().{fn_name}(a[0], a[1], a[2]));",
        "int_arr_to_int": f"int[] a = parseInts(l0); System.out.print(new Solution().{fn_name}(a));",
        "int_arr_to_int_arr": f"int[] a = parseInts(l0); System.out.print(joinInts(new Solution().{fn_name}(a)));",
        "int_arr_to_bool": f"int[] a = parseInts(l0); System.out.print(new Solution().{fn_name}(a) ? \"true\" : \"false\");",
        "int_arr_to_int_arr_or_none": f"int[] a = parseInts(l0); int[] r = new Solution().{fn_name}(a); if (r == null || r.length == 0) System.out.print(\"none\"); else {{ java.util.Arrays.sort(r); System.out.print(joinInts(r)); }}",
        "int_arr_to_int_arr_preserve_or_none": f"int[] a = parseInts(l0); int[] r = new Solution().{fn_name}(a); if (r == null || r.length == 0) System.out.print(\"none\"); else System.out.print(joinInts(r));",
        "str_arr_to_str_groups": f"String[] w = (l0 == null || l0.trim().isEmpty()) ? new String[0] : l0.trim().split(\"\\\\s+\"); java.util.List<java.util.List<String>> gs = new Solution().{fn_name}(w); java.util.List<java.util.List<String>> norm = new java.util.ArrayList<>(); if (gs != null) for (java.util.List<String> g : gs) {{ java.util.List<String> c = new java.util.ArrayList<>(g); java.util.Collections.sort(c); norm.add(c); }} norm.sort((x, y) -> x.size() != y.size() ? y.size() - x.size() : (x.isEmpty() ? \"\" : x.get(0)).compareTo(y.isEmpty() ? \"\" : y.get(0))); java.util.List<String> out = new java.util.ArrayList<>(); for (java.util.List<String> g : norm) out.add(String.join(\" \", g)); System.out.print(String.join(\"|\", out));",
        "lru_cache_ops": "String[] ls = all.trim().split(\"\\\\n+\"); LRUCache cache = new LRUCache(Integer.parseInt(ls[0].trim())); java.util.List<String> outs = new java.util.ArrayList<>(); for (int i = 1; i < ls.length; i++) { String[] ps = ls[i].trim().split(\"\\\\s+\"); if (ps[0].equals(\"put\") && ps.length >= 3) cache.put(Integer.parseInt(ps[1]), Integer.parseInt(ps[2])); else if (ps[0].equals(\"get\") && ps.length >= 2) outs.add(String.valueOf(cache.get(Integer.parseInt(ps[1])))); } System.out.print(String.join(\" \", outs));",
        "str_arr_to_str": f"String[] w = (l0 == null || l0.trim().isEmpty()) ? new String[0] : l0.trim().split(\"\\\\s+\"); String out = new Solution().{fn_name}(w); System.out.print(out == null ? \"\" : out);",
    }
    return bodies[kind]


def _runner_script_java_batch(user_code: str, spec_override: Optional[tuple[str, str]] = None) -> tuple[str, str]:
    body = _java_case_body(user_code, spec_override=spec_override) or 'String _o = Solution.solve(all); System.out.print(_o == null ? "" : _o);'
    helpers = """
  static int[] parseInts(String line) {
    if (line == null || line.trim().isEmpty()) return new int[0];
    String[] parts = line.trim().split("\\\\s+");
    int[] arr = new int[parts.length];
    for (int i = 0; i < parts.length; i++) arr[i] = Integer.parseInt(parts[i]);
    return arr;
  }
  static String joinInts(int[] arr) {
    if (arr == null || arr.length == 0) return "";
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < arr.length; i++) {
      if (i > 0) sb.append(" ");
      sb.append(arr[i]);
    }
    return sb.toString();
  }
  static String jsonEsc(String s) {
    if (s == null) return "";
    StringBuilder sb = new StringBuilder();
    for (int i = 0; i < s.length(); i++) {
      char c = s.charAt(i);
      if (c == '\\\\') sb.append("\\\\\\\\");
      else if (c == '"') sb.append("\\\\\\"");
      else if (c == '\\n') sb.append("\\\\n");
      else if (c == '\\r') sb.append("\\\\r");
      else if (c == '\\t') sb.append("\\\\t");
      else if (c < 0x20) sb.append(String.format("\\\\u%04x", (int) c));
      else sb.append(c);
    }
    return sb.toString();
  }
  static String readLineUtf8(InputStream in) throws IOException {
    ByteArrayOutputStream baos = new ByteArrayOutputStream();
    int b;
    while ((b = in.read()) != -1) {
      if (b == '\\n') break;
      baos.write(b);
    }
    return baos.toString("UTF-8");
  }
"""
    runner = f"""
import java.io.*;

public class Main {{{helpers}
  public static void main(String[] args) throws Exception {{
    PrintStream origOut = System.out;
    InputStream in = System.in;
    String countStr = readLineUtf8(in).trim();
    int count = countStr.isEmpty() ? 0 : Integer.parseInt(countStr);
    StringBuilder json = new StringBuilder("[");
    for (int _c = 0; _c < count; _c++) {{
      if (_c > 0) json.append(",");
      int len = Integer.parseInt(readLineUtf8(in).trim());
      byte[] buf = new byte[len];
      int off = 0;
      while (off < len) {{
        int n = in.read(buf, off, len - off);
        if (n < 0) break;
        off += n;
      }}
      String all = new String(buf, 0, off, "UTF-8");
      String[] rawLines = all.split("\\r?\\n", -1);
      String l0 = rawLines.length > 0 ? rawLines[0] : null;
      String l1 = rawLines.length > 1 ? rawLines[1] : null;
      ByteArrayOutputStream cap = new ByteArrayOutputStream();
      long t0 = System.nanoTime();
      try {{
        System.setOut(new PrintStream(cap, true, "UTF-8"));
        {body}
        System.setOut(origOut);
        double ms = (System.nanoTime() - t0) / 1e6;
        json.append("{{\\"ok\\":true,\\"out\\":\\"").append(jsonEsc(cap.toString("UTF-8")))
            .append("\\",\\"err\\":\\"\\",\\"ms\\":").append(String.format(java.util.Locale.US, "%.2f", ms)).append("}}");
      }} catch (Throwable ex) {{
        System.setOut(origOut);
        double ms = (System.nanoTime() - t0) / 1e6;
        String msg = ex.getClass().getSimpleName() + (ex.getMessage() == null ? "" : ": " + ex.getMessage());
        json.append("{{\\"ok\\":false,\\"out\\":\\"\\",\\"err\\":\\"").append(jsonEsc(msg))
            .append("\\",\\"ms\\":").append(String.format(java.util.Locale.US, "%.2f", ms)).append("}}");
      }}
    }}
    json.append("]");
    origOut.print("\\n__RM_BATCH__:" + json.toString());
  }}
}}
"""
    return user_code, runner


def _cpp_case_body(user_code: str, spec_override: Optional[tuple[str, str]] = None) -> Optional[str]:
    matched = spec_override or _match_signature_spec(user_code)
    if not matched:
        return None
    fn_name, kind = matched
    bodies = {
        "int_arr_int_to_int_arr": f"auto a = _parse_ints(l0); int b = l1.empty() ? 0 : std::stoi(l1); std::cout << _join_ints(Solution().{fn_name}(a, b));",
        "int_to_str_lines": f"int n = l0.empty() ? 0 : std::stoi(l0); auto ans = Solution().{fn_name}(n); for (size_t i = 0; i < ans.size(); ++i) {{ if (i) std::cout << \"\\n\"; std::cout << ans[i]; }}",
        "str_to_bool": f"std::cout << (Solution().{fn_name}(_trim(all)) ? \"true\" : \"false\");",
        "int_arr_int_to_int": f"auto a = _parse_ints(l0); int b = l1.empty() ? 0 : std::stoi(l1); std::cout << Solution().{fn_name}(a, b);",
        "two_int_arr_to_int_arr": f"auto a = _parse_ints(l0); auto b = _parse_ints(l1); std::cout << _join_ints(Solution().{fn_name}(a, b));",
        "two_str_to_bool": f"std::cout << (Solution().{fn_name}(_trim(l0), _trim(l1)) ? \"true\" : \"false\");",
        "two_str_to_str": f"std::cout << Solution().{fn_name}(_trim(l0), _trim(l1));",
        "two_str_to_int": f"std::cout << Solution().{fn_name}(_trim(l0), _trim(l1));",
        "int_to_int_arr": f"int n = l0.empty() ? 0 : std::stoi(l0); std::cout << _join_ints(Solution().{fn_name}(n));",
        "str_int_to_int": f"int k = l1.empty() ? 0 : std::stoi(l1); std::cout << Solution().{fn_name}(_trim(l0), k);",
        "str_arr_to_int": f"std::istringstream iss(l0); std::vector<std::string> toks; std::string tok; while (iss >> tok) toks.push_back(tok); std::cout << Solution().{fn_name}(toks);",
        "int_arr_int_to_int_arr_or_empty": f"auto a = _parse_ints(l0); int n = l1.empty() ? 0 : std::stoi(l1); auto r = Solution().{fn_name}(a, n); std::cout << (r.empty() ? \"empty\" : _join_ints(r));",
        "two_int_arr_to_float1": f"auto a = _parse_ints(l0); auto b = _parse_ints(l1); std::cout << std::fixed << std::setprecision(1) << Solution().{fn_name}(a, b);",
        "str_to_str": f"std::cout << Solution().{fn_name}(_trim(all));",
        "str_to_int": f"std::cout << Solution().{fn_name}(_trim(all));",
        "int_to_int": f"int n = l0.empty() ? 0 : std::stoi(l0); std::cout << Solution().{fn_name}(n);",
        "three_int_to_int": f"auto a = _parse_ints(l0); std::cout << Solution().{fn_name}(a[0], a[1], a[2]);",
        "int_arr_to_int": f"auto a = _parse_ints(l0); std::cout << Solution().{fn_name}(a);",
        "int_arr_to_int_arr": f"auto a = _parse_ints(l0); std::cout << _join_ints(Solution().{fn_name}(a));",
        "int_arr_to_bool": f"auto a = _parse_ints(l0); std::cout << (Solution().{fn_name}(a) ? \"true\" : \"false\");",
        "int_arr_to_int_arr_or_none": f"auto a = _parse_ints(l0); auto r = Solution().{fn_name}(a); if (r.empty()) std::cout << \"none\"; else {{ std::sort(r.begin(), r.end()); std::cout << _join_ints(r); }}",
        "int_arr_to_int_arr_preserve_or_none": f"auto a = _parse_ints(l0); auto r = Solution().{fn_name}(a); if (r.empty()) std::cout << \"none\"; else std::cout << _join_ints(r);",
        "str_arr_to_str_groups": f"std::istringstream iss(l0); std::vector<std::string> w; std::string tok; while (iss >> tok) w.push_back(tok); auto gs = Solution().{fn_name}(w); for (auto& g : gs) std::sort(g.begin(), g.end()); std::sort(gs.begin(), gs.end(), [](const auto& a, const auto& b){{ return a.size() != b.size() ? a.size() > b.size() : (a.empty()?\"\":a[0]) < (b.empty()?\"\":b[0]); }}); for (size_t i=0;i<gs.size();++i){{ if(i) std::cout<<\"|\"; for(size_t j=0;j<gs[i].size();++j){{ if(j) std::cout<<\" \"; std::cout<<gs[i][j]; }} }}",
        "lru_cache_ops": "int cap = l0.empty() ? 0 : std::stoi(l0); LRUCache cache(cap); std::istringstream _all(all); std::string _ln; std::getline(_all, _ln); bool _first = true; while (std::getline(_all, _ln)) { std::istringstream _ps(_ln); std::string op; if (!(_ps >> op)) continue; if (op == \"put\") { int k=0, v=0; _ps >> k >> v; cache.put(k, v); } else if (op == \"get\") { int k=0; _ps >> k; if (!_first) std::cout << \" \"; _first = false; std::cout << cache.get(k); } }",
        "str_arr_to_str": f"std::istringstream iss(l0); std::vector<std::string> w; std::string tok; while (iss >> tok) w.push_back(tok); std::cout << Solution().{fn_name}(w);",
    }
    return bodies[kind]


def _runner_script_cpp_batch(user_code: str, spec_override: Optional[tuple[str, str]] = None) -> str:
    body = _cpp_case_body(user_code, spec_override=spec_override) or "std::cout << solve(all);"
    return f"""#include <algorithm>
#include <chrono>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
{user_code}

static std::string _trim(const std::string& s) {{
    size_t a = s.find_first_not_of(" \\t\\r\\n");
    if (a == std::string::npos) return "";
    size_t b = s.find_last_not_of(" \\t\\r\\n");
    return s.substr(a, b - a + 1);
}}
static std::vector<int> _parse_ints(const std::string& s) {{
    std::istringstream iss(s);
    std::vector<int> v;
    int x = 0;
    while (iss >> x) v.push_back(x);
    return v;
}}
static std::string _join_ints(const std::vector<int>& v) {{
    std::string out;
    for (size_t i = 0; i < v.size(); ++i) {{
        if (i) out += " ";
        out += std::to_string(v[i]);
    }}
    return out;
}}
static std::string _json_esc(const std::string& s) {{
    std::string out;
    for (unsigned char c : s) {{
        if (c == '\\\\') out += "\\\\\\\\";
        else if (c == '"') out += "\\\\\\"";
        else if (c == '\\n') out += "\\\\n";
        else if (c == '\\r') out += "\\\\r";
        else if (c == '\\t') out += "\\\\t";
        else if (c < 0x20) {{
            std::ostringstream hx;
            hx << "\\\\u" << std::hex << std::setw(4) << std::setfill('0') << (int)c;
            out += hx.str();
        }} else out += (char)c;
    }}
    return out;
}}

int main() {{
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string count_line;
    if (!std::getline(std::cin, count_line)) return 0;
    int count = count_line.empty() ? 0 : std::stoi(count_line);
    std::ostringstream json;
    json << "[";
    std::streambuf* orig_buf = std::cout.rdbuf();
    for (int _c = 0; _c < count; ++_c) {{
        if (_c > 0) json << ",";
        std::string len_line;
        std::getline(std::cin, len_line);
        int len = len_line.empty() ? 0 : std::stoi(len_line);
        std::string all(len, '\\0');
        if (len > 0) std::cin.read(&all[0], len);
        std::string l0, l1, line;
        std::istringstream _ls(all);
        if (std::getline(_ls, line)) l0 = line;
        if (std::getline(_ls, line)) l1 = line;
        std::ostringstream cap;
        auto t0 = std::chrono::steady_clock::now();
        try {{
            std::cout.rdbuf(cap.rdbuf());
            {body}
            std::cout.rdbuf(orig_buf);
            double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
            json << "{{\\"ok\\":true,\\"out\\":\\"" << _json_esc(cap.str()) << "\\",\\"err\\":\\"\\",\\"ms\\":" << std::fixed << std::setprecision(2) << ms << "}}";
        }} catch (const std::exception& ex) {{
            std::cout.rdbuf(orig_buf);
            double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
            json << "{{\\"ok\\":false,\\"out\\":\\"\\",\\"err\\":\\"" << _json_esc(ex.what()) << "\\",\\"ms\\":" << std::fixed << std::setprecision(2) << ms << "}}";
        }} catch (...) {{
            std::cout.rdbuf(orig_buf);
            double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
            json << "{{\\"ok\\":false,\\"out\\":\\"\\",\\"err\\":\\"Runtime Error\\",\\"ms\\":" << std::fixed << std::setprecision(2) << ms << "}}";
        }}
    }}
    json << "]";
    std::cout.rdbuf(orig_buf);
    std::cout << "\\n__RM_BATCH__:" << json.str();
    return 0;
}}
"""


def run_python_batch(
    code: str,
    inputs: list[str],
    timeout_sec: float = 4.0,
) -> Optional[list[tuple[bool, str, str, float]]]:
    """Run multiple Python test cases in a single sandbox call. Returns None to fall back."""
    from services.coding.sandbox import run_sandboxed

    wrapped = _runner_script_python_batch(code, inputs)
    ok, stdout, stderr, elapsed = run_sandboxed(
        user_code=code,
        wrapped_code=wrapped,
        input_data="",
        language="python",
        timeout_sec=timeout_sec,
        java_pair=None,
    )
    if not ok and is_sandbox_unavailable(stderr):
        return [(False, "", normalize_runtime_error(stderr), elapsed)]
    return _parse_batch_results(stdout, len(inputs))


def run_language_batch(
    code: str,
    inputs: list[str],
    language: str,
    timeout_sec: float = 5.0,
) -> Optional[list[tuple[bool, str, str, float]]]:
    """Run multiple JS/Java/C++ test cases in a single sandbox call. Returns None to fall back."""
    from services.coding.sandbox import run_sandboxed

    lang = (language or "python").lower()
    if lang == "python":
        return run_python_batch(code, inputs, timeout_sec=timeout_sec)
    if lang == "javascript":
        ok, stdout, stderr, elapsed = run_sandboxed(
            user_code=code,
            wrapped_code=_runner_script_js_batch(code, inputs),
            input_data="",
            language="javascript",
            timeout_sec=timeout_sec,
            java_pair=None,
        )
    elif lang == "java":
        ok, stdout, stderr, elapsed = run_sandboxed(
            user_code=code,
            wrapped_code="",
            input_data=_encode_length_prefixed_inputs(inputs),
            language="java",
            timeout_sec=timeout_sec,
            java_pair=_runner_script_java_batch(code),
        )
    elif lang == "cpp":
        ok, stdout, stderr, elapsed = run_sandboxed(
            user_code=code,
            wrapped_code=_runner_script_cpp_batch(code),
            input_data=_encode_length_prefixed_inputs(inputs),
            language="cpp",
            timeout_sec=timeout_sec,
            java_pair=None,
        )
    else:
        return None
    if not ok and is_sandbox_unavailable(stderr):
        return [(False, "", normalize_runtime_error(stderr), elapsed)]
    return _parse_batch_results(stdout, len(inputs))


def _run_cases_parallel(
    code: str,
    tests: list[dict[str, Any]],
    language: str,
) -> list[tuple[bool, str, str, float]]:
    if len(tests) <= 1:
        return [run_code_once(code, case["input"], language=language) for case in tests]
    first_res = run_code_once(code, tests[0]["input"], language=language)
    if (not first_res[0]) and is_sandbox_unavailable(first_res[2]):
        return [first_res]

    def _exec_one(case_item: dict[str, Any]) -> tuple[bool, str, str, float]:
        return run_code_once(code, case_item["input"], language=language)

    return [first_res] + list(_get_eval_pool().map(_exec_one, tests[1:]))


_ORIG_RUN_CODE_ONCE = run_code_once


def evaluate_submission(
    problem: dict[str, Any],
    code: str,
    language: str = "python",
    mode: str = "run",
    custom_input: str = "",
) -> dict[str, Any]:
    language = (language or "python").lower()
    if language not in SUPPORTED_LANGUAGES:
        language = "python"

    if mode == "run" and str(custom_input or "").strip():
        ok, out, err, elapsed = run_code_once(code, custom_input, language=language)
        unavailable = (not ok) and is_sandbox_unavailable(err)
        actual = str(out).strip() if ok else err.strip()
        status_label = "Ran" if ok else ("Service Unavailable" if unavailable else "Runtime Error")
        reason_label = "" if ok else ("service_unavailable" if unavailable else "runtime_error")
        out = {
            "mode": "run_custom",
            "language": language,
            "passed": 1 if ok else 0,
            "total": 1,
            "status": status_label,
            "runtime_ms": round(elapsed, 1),
            "failure_reason": reason_label,
            "cases": [
                {
                    "index": 1,
                    "input": custom_input,
                    "expected": "N/A (custom run)",
                    "actual": actual,
                    "diff_index": first_diff_index("N/A (custom run)", actual),
                    "passed": ok,
                    "time_ms": round(elapsed, 1),
                    "hidden": False,
                }
            ],
        }
        out["failure_debug"] = build_failure_debug(out) if not ok else {}
        return out

    tests = list(problem.get("sample_tests", []))
    if mode == "submit":
        tests = tests + list(problem.get("hidden_tests", []))

    case_results = []
    passed = 0
    wall_start = time.perf_counter()
    sample_count = len(problem.get("sample_tests", []))

    if language in ("python", "javascript", "java", "cpp") and len(tests) > 1 and run_code_once is _ORIG_RUN_CODE_ONCE:
        batched = run_language_batch(code, [c["input"] for c in tests], language=language, timeout_sec=max(4.5, 1.5 * len(tests)))
        outcomes = batched if batched is not None else _run_cases_parallel(code, tests, language)
    else:
        outcomes = _run_cases_parallel(code, tests, language)

    total_time = (time.perf_counter() - wall_start) * 1000.0

    for i, (case, (ok, out, err, elapsed)) in enumerate(zip(tests, outcomes), start=1):
        expected = str(case["expected"]).strip()
        actual = str(out).strip()
        is_pass = ok and actual == expected
        hidden = mode == "submit" and i > sample_count
        if is_pass:
            passed += 1
        shown_actual = "Hidden output" if (hidden and ok) else (actual if ok else err.strip())
        case_results.append(
            {
                "index": i,
                "input": case["input"] if not hidden else "Hidden test case",
                "expected": expected if not hidden else "Hidden expected output",
                "actual": shown_actual,
                "diff_index": -1 if hidden else first_diff_index(expected, shown_actual),
                "passed": is_pass,
                "time_ms": round(elapsed, 1),
                "hidden": hidden,
            }
        )
        if not ok and is_sandbox_unavailable(err):
            break

    result = {
        "mode": mode,
        "language": language,
        "passed": passed,
        "total": len(tests),
        "status": "Accepted" if passed == len(tests) else "Wrong Answer",
        "runtime_ms": round(total_time, 1),
        "cases": case_results,
    }
    failure_reason = classify_failure_reason(result)
    if passed < len(tests):
        if failure_reason == "service_unavailable":
            result["status"] = "Service Unavailable"
        elif failure_reason in ("timeout", "time_limit"):
            result["status"] = "Time Limit Exceeded"
        elif failure_reason in ("runtime_error", "syntax_error"):
            result["status"] = "Runtime Error"
    result["failure_reason"] = failure_reason
    result["complexity"] = estimate_complexity(code, language, problem.get("constraints", []))
    result["failure_debug"] = build_failure_debug(result)
    return result


def starter_for_language(problem: dict[str, Any], language: str) -> str:
    language = (language or "python").lower()
    starters = problem.get("starter_codes", {})
    if language in starters:
        return starters[language]
    return starters.get("python", _starter_defaults()["python"])


COMPANY_SETS = {
    "Amazon": [
        "two-sum-indices", "merge-two-sorted", "product-except-self", "coin-change-min", "lru-cache-ops",
        "number-of-islands", "rotting-oranges", "merge-intervals", "k-closest-points-origin", "top-k-frequent-words",
        "trapping-rain-water", "word-ladder-length", "meeting-rooms-ii", "course-schedule",
    ],
    "Google": [
        "longest-substring-no-repeat", "group-anagrams", "kth-largest-element", "max-subarray-sum",
        "median-two-sorted-arrays", "word-search-grid", "network-delay-time", "longest-increasing-subsequence",
        "binary-tree-max-path-sum", "eval-reverse-polish-notation",
        "pacific-atlantic-water-flow", "n-queens-count", "edit-distance",
    ],
    "Meta": [
        "valid-parentheses", "anagram-check", "first-unique-char", "climbing-stairs",
        "three-sum", "subarray-sum-equals-k", "binary-tree-right-side-view",
        "lca-of-bst", "minimum-window-substring", "basic-calculator-ii", "merge-k-sorted-lists",
        "valid-sudoku-rows", "diameter-binary-tree",
    ],
    "Microsoft": [
        "reverse-linked-list", "validate-bst", "spiral-matrix", "search-rotated-sorted-array",
        "house-robber", "word-break", "longest-palindromic-substring", "implement-trie-ops",
        "course-schedule-ii", "container-with-most-water",
    ],
    "Vercel": [
        "fizzbuzz", "reverse-string", "binary-search-index", "move-zeroes",
        "contains-duplicate", "best-time-buy-sell-stock", "top-k-frequent-elements", "time-based-kv-store",
        "daily-temperatures", "decode-string",
    ],
}


def company_sets() -> dict[str, list[str]]:
    return dict(COMPANY_SETS)


def get_company_problems(company: str) -> list[dict[str, Any]]:
    name = (company or "").strip()
    if not name:
        return []
    wanted = set(COMPANY_SETS.get(name, []))
    if not wanted:
        return []
    return [p for p in get_all_problems() if p.get("id") in wanted]


CHALLENGE_PRESETS: dict[str, dict[str, Any]] = {
    "sprint": {
        "key": "sprint",
        "title": "Quick Sprint",
        "duration_min": 20,
        "mix": [("Easy", 1), ("Medium", 1)],
        "description": "20 min · 1 Easy + 1 Medium problem",
    },
    "interview": {
        "key": "interview",
        "title": "Standard Interview",
        "duration_min": 45,
        "mix": [("Easy", 1), ("Medium", 2)],
        "description": "45 min · 1 Easy + 2 Medium problems",
    },
    "hardcore": {
        "key": "hardcore",
        "title": "Hardcore Contest",
        "duration_min": 60,
        "mix": [("Medium", 2), ("Hard", 1)],
        "description": "60 min · 2 Medium + 1 Hard problem",
    },
}


def build_timed_challenge(preset_key: str = "interview") -> dict[str, Any]:
    """Create a timed coding challenge session with a balanced problem mix."""
    import random
    import uuid

    preset = CHALLENGE_PRESETS.get((preset_key or "").strip().lower(), CHALLENGE_PRESETS["interview"])
    all_probs = get_all_problems()
    by_diff: dict[str, list[dict[str, Any]]] = {"Easy": [], "Medium": [], "Hard": []}
    for p in all_probs:
        d = str(p.get("difficulty") or "Medium")
        if d in by_diff:
            by_diff[d].append(p)

    chosen: list[str] = []
    for diff, count in preset["mix"]:
        pool = list(by_diff.get(diff, []))
        random.shuffle(pool)
        for item in pool[:count]:
            if item["id"] not in chosen:
                chosen.append(item["id"])

    now = int(time.time())
    duration_min = int(preset["duration_min"])
    return {
        "challenge_id": uuid.uuid4().hex[:10],
        "preset": preset["key"],
        "title": preset["title"],
        "duration_min": duration_min,
        "started_ts": now,
        "ends_ts": now + duration_min * 60,
        "problem_ids": chosen,
        "results": {},
        "finished": False,
        "finished_ts": 0,
    }


def score_timed_challenge(challenge: dict[str, Any]) -> dict[str, Any]:
    """Compute final performance breakdown for a timed coding challenge."""
    probs_by_id = {p["id"]: p for p in get_all_problems()}
    pids = list(challenge.get("problem_ids") or [])
    results_map = dict(challenge.get("results") or {})
    started_ts = int(challenge.get("started_ts") or time.time())
    finished_ts = int(challenge.get("finished_ts") or time.time())
    elapsed_sec = max(1, finished_ts - started_ts)
    allowed_sec = max(60, int(challenge.get("duration_min") or 45) * 60)
    used_sec = min(elapsed_sec, allowed_sec)

    rows: list[dict[str, Any]] = []
    solved_count = 0
    attempted_count = 0
    total_passed = 0
    total_cases = 0
    strong_tags: list[str] = []
    weak_tags: list[str] = []

    for pid in pids:
        prob = probs_by_id.get(pid) or {"id": pid, "title": pid, "difficulty": "Medium", "tags": []}
        rec = results_map.get(pid) or {}
        status = str(rec.get("status") or "Not Attempted")
        attempts = int(rec.get("attempts") or 0)
        passed = int(rec.get("passed") or 0)
        total = int(rec.get("total") or 0)
        runtime_ms = float(rec.get("runtime_ms") or 0.0)
        if attempts > 0:
            attempted_count += 1
        if status == "Accepted":
            solved_count += 1
            strong_tags.extend(prob.get("tags") or [])
        else:
            weak_tags.extend(prob.get("tags") or [])
        total_passed += passed
        total_cases += total
        rows.append({
            "id": pid,
            "title": prob.get("title", pid),
            "difficulty": prob.get("difficulty", "Medium"),
            "tags": prob.get("tags") or [],
            "status": status,
            "attempts": attempts,
            "passed": passed,
            "total": total,
            "runtime_ms": round(runtime_ms, 1),
        })

    n_probs = max(1, len(pids))
    solve_pct = round((solved_count / n_probs) * 100)
    test_pct = round((total_passed / max(1, total_cases)) * 100) if total_cases else 0
    if solved_count == len(pids):
        verdict = "Strong Hire / Ace Performance"
        verdict_level = "strong"
    elif solve_pct >= 50:
        verdict = "Good Progress / Almost Ready"
        verdict_level = "good"
    else:
        verdict = "Needs More Practice"
        verdict_level = "needs_work"

    mins, secs = divmod(used_sec, 60)
    return {
        "total_problems": len(pids),
        "solved_count": solved_count,
        "attempted_count": attempted_count,
        "solve_pct": solve_pct,
        "test_pct": test_pct,
        "time_used_str": f"{mins}m {secs:02d}s",
        "duration_min": int(challenge.get("duration_min") or 45),
        "verdict": verdict,
        "verdict_level": verdict_level,
        "strong_tags": list(dict.fromkeys(strong_tags))[:5],
        "weak_tags": list(dict.fromkeys(t for t in weak_tags if t not in strong_tags))[:5],
        "rows": rows,
    }
