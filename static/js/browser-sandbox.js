/**
 * Sandboxed in-browser code execution fallback for Python (Pyodide WASM)
 * and JavaScript (isolated Blob Web Worker).
 *
 * Used automatically for Run (sample tests / custom input) when remote
 * sandbox providers (Judge0 / Wandbox) return Service Unavailable.
 */
(function () {
  const PYODIDE_BASE = 'https://cdn.jsdelivr.net/pyodide/v0.27.5/full/';
  const JS_CASE_TIMEOUT_MS = 2500;
  const PY_LOAD_TIMEOUT_MS = 30000;
  const PY_CASE_TIMEOUT_MS = 3500;

  let pyWorker = null;
  let pyReady = false;
  let pyLoadPromise = null;
  let pyReqCounter = 0;
  const pyPending = new Map();

  function firstDiffIndex(expected, actual) {
    const left = String(expected || '');
    const right = String(actual || '');
    const upto = Math.min(left.length, right.length);
    for (let i = 0; i < upto; i++) {
      if (left[i] !== right[i]) return i;
    }
    return left.length !== right.length ? upto : -1;
  }

  function getSigSpecs() {
    if (typeof window !== 'undefined' && Array.isArray(window.__LC_SIG_SPECS__) && window.__LC_SIG_SPECS__.length) {
      return window.__LC_SIG_SPECS__;
    }
    return null;
  }

  function createJsWorker() {
    const source = `
      'use strict';
      self.onmessage = async function (event) {
        const { code, input, specs } = event.data || {};
        try {
          if (Array.isArray(specs) && specs.length) {
            self.__LC_SIG_SPECS__ = specs;
          }
          const fn = new Function(
            'fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource',
            'importScripts', 'indexedDB', 'caches', 'navigator',
            String(code || '') + '\\n;if (typeof solve === "function") return solve;' +
            'const _NL = String.fromCharCode(10), _SP = String.fromCharCode(32);' +
            'const _specs = (typeof self !== "undefined" && Array.isArray(self.__LC_SIG_SPECS__) && self.__LC_SIG_SPECS__.length) ? self.__LC_SIG_SPECS__ : [["twoSum","int_arr_int_to_int_arr"],["fizzBuzz","int_to_str_lines"],["isValid","str_to_bool"],["reverseString","str_to_str"],["isPalindrome","str_to_bool"],["maxOfThree","three_int_to_int"],["sumArray","int_arr_to_int"],["countVowels","str_to_int"],["factorial","int_to_int"],["fib","int_to_int"],["search","int_arr_int_to_int"],["mergeTwoSorted","two_int_arr_to_int_arr"],["moveZeroes","int_arr_to_int_arr"],["isAnagram","two_str_to_bool"],["firstUniqChar","str_to_int"],["longestCommonPrefix","str_arr_to_str"],["productExceptSelf","int_arr_to_int_arr"],["majorityElement","int_arr_to_int"],["maxSubArray","int_arr_to_int"],["climbStairs","int_to_int"],["coinChange","int_arr_int_to_int"],["lengthOfLongestSubstring","str_to_int"],["findKthLargest","int_arr_int_to_int"],["containsDuplicate","int_arr_to_bool"],["topKFrequent","int_arr_int_to_int_arr"],["longestConsecutive","int_arr_to_int"],["subarraySum","int_arr_int_to_int"],["twoSumSorted","int_arr_int_to_int_arr"],["missingNumber","int_arr_to_int"],["sortColors","int_arr_to_int_arr"],["rotateArray","int_arr_int_to_int_arr"],["nextPermutation","int_arr_to_int_arr"],["groupAnagrams","str_arr_to_str_groups"],["findDuplicates","int_arr_to_int_arr_or_none"],["LRUCache","lru_cache_ops"],["maxArea","int_arr_to_int"],["trap","int_arr_to_int"],["maxProfit","int_arr_to_int"],["maxProfitMulti","int_arr_to_int"],["dailyTemperatures","int_arr_to_int_arr"],["searchRotated","int_arr_int_to_int"],["findMin","int_arr_to_int"],["maxSlidingWindow","int_arr_int_to_int_arr"],["largestRectangleArea","int_arr_to_int"],["maxTotalFruits","int_arr_to_int"],["asteroidCollision","int_arr_to_int_arr_preserve_or_none"],["findPeakElement","int_arr_to_int"],["findDuplicate","int_arr_to_int"],["reverseList","int_arr_to_int_arr"],["isPalindromeList","int_arr_to_bool"],["swapPairs","int_arr_to_int_arr"],["reorderList","int_arr_to_int_arr"],["minEatingSpeed","int_arr_int_to_int"],["shipWithinDays","int_arr_int_to_int"],["calculate","str_to_int"],["decodeString","str_to_str"],["checkInclusion","two_str_to_bool"],["minWindow","two_str_to_str"],["characterReplacement","str_int_to_int"],["evalRPN","str_arr_to_int"],["removeNthFromEnd","int_arr_int_to_int_arr_or_empty"],["addTwoNumbers","two_int_arr_to_int_arr"],["findMedianSortedArrays","two_int_arr_to_float1"],["invertTree","str_to_str"],["maxDepth","str_to_int"],["diameterOfBinaryTree","str_to_int"],["isBalanced","str_to_bool"],["isSameTree","two_str_to_bool"],["isSubtree","two_str_to_bool"],["levelOrder","str_to_str"],["rightSideView","str_to_str"],["isValidBST","str_to_bool"],["maxPathSum","str_to_int"],["goodNodes","str_to_int"],["lastStoneWeight","int_arr_to_int"],["isValidSudoku","str_to_bool"],["encodeStrings","str_to_str"],["threeSum","str_to_str"],["minStackOps","str_to_str"],["carFleet","str_to_int"],["searchMatrix","str_to_bool"],["timeMapOps","str_to_str"],["mergeKLists","str_to_str"],["lowestCommonAncestor","str_to_int"],["kthSmallest","str_to_int"],["buildTree","str_to_str"],["trieOps","str_to_str"],["kClosest","str_to_str"],["leastInterval","str_int_to_int"],["medianFinderOps","str_to_str"],["topKFrequentWords","str_to_str"],["reorganizeString","str_to_str"],["kthLargestStream","str_to_str"],["mergeIntervals","str_to_str"],["insertInterval","str_to_str"],["eraseOverlapIntervals","str_to_int"],["canAttendMeetings","str_to_bool"],["minMeetingRooms","str_to_int"],["canJump","int_arr_to_bool"],["jumpMin","int_arr_to_int"],["canCompleteCircuit","str_to_int"],["subsetsCount","int_arr_to_int"],["combinationSumCount","int_arr_int_to_int"],["permuteStr","str_to_str"],["generateParenthesis","int_to_str_lines"],["existWord","str_to_bool"],["letterCombinations","str_to_str"],["partitionCount","str_to_int"],["totalNQueens","int_to_int"],["numIslands","str_to_int"],["maxAreaOfIsland","str_to_int"],["orangesRotting","str_to_int"],["canFinish","str_to_bool"],["findOrder","str_to_str"],["networkDelayTime","str_to_int"],["ladderLength","str_to_int"],["solveRegions","str_to_str"],["countComponents","str_to_int"],["validTree","str_to_bool"],["pacificAtlanticCount","str_to_int"],["shortestPathBinaryMatrix","str_to_int"],["rob","int_arr_to_int"],["robCircle","int_arr_to_int"],["longestPalindromeLen","str_to_int"],["countSubstrings","str_to_int"],["numDecodings","str_to_int"],["maxProduct","int_arr_to_int"],["wordBreak","str_to_bool"],["lengthOfLIS","int_arr_to_int"],["canPartition","int_arr_to_bool"],["uniquePaths","str_to_int"],["minPathSum","str_to_int"],["longestCommonSubsequence","two_str_to_int"],["minDistance","two_str_to_int"],["changeWays","str_to_int"],["findTargetSumWays","int_arr_int_to_int"],["isInterleave","str_to_bool"],["numDistinct","two_str_to_int"],["singleNumber","int_arr_to_int"],["hammingWeight","int_to_int"],["countBits","int_to_int_arr"],["reverseBits","int_to_int"],["spiralOrder","str_to_str"],["minAddToMakeValid","str_to_int"],["minRemoveToMakeValid","str_to_str"]];' +
            'if (typeof LRUCache === "function") return function(d){ const ls=String(d||"").split(_NL).map(function(s){return s.trim();}).filter(Boolean); if (ls.length && Number.isInteger(Number(ls[0])) && ls.slice(1).some(function(l){return l.indexOf("put ")===0||l.indexOf("get ")===0;})) { const c=new LRUCache(Number(ls[0])); const outs=[]; for(let k=1;k<ls.length;k++){ const ps=ls[k].split(_SP).filter(Boolean); if(ps[0]==="put"&&ps.length>=3) c.put(Number(ps[1]),Number(ps[2])); else if(ps[0]==="get"&&ps.length>=2) outs.push(String(c.get(Number(ps[1])))); } return outs.join(_SP); } throw new TypeError("Invalid LRUCache input: first line must be integer capacity followed by put/get operations."); };' +
            'for (let _i=0;_i<_specs.length;_i++){ const _nm=_specs[_i][0], _kd=_specs[_i][1]; if(_kd==="lru_cache_ops") continue; let _f=null; try { _f = eval("typeof " + _nm + " === \\x27function\\x27 ? " + _nm + " : null"); } catch(_){} if (!_f) continue;' +
            'return function(d){ const ls=String(d||"").split(_NL).map(function(s){return s.trim();}).filter(Boolean);' +
            'if (_kd==="int_arr_int_to_int_arr"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const b=ls[1]!==undefined?Number(ls[1]):0; const r=_f(a,b); return Array.isArray(r)?r.join(_SP):r; }' +
            'if (_kd==="int_to_str_lines"){ const r=_f(ls[0]?Number(ls[0]):0); return Array.isArray(r)?r.join(_NL):r; }' +
            'if (_kd==="str_to_bool"){ return _f(String(d||"").trim())?"true":"false"; }' +
            'if (_kd==="int_arr_int_to_int"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const b=ls[1]!==undefined?Number(ls[1]):0; return String(_f(a,b)); }' +
            'if (_kd==="two_int_arr_to_int_arr"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const b=ls[1]?ls[1].split(_SP).filter(Boolean).map(Number):[]; const r=_f(a,b); return Array.isArray(r)?r.join(_SP):r; }' +
            'if (_kd==="two_str_to_bool"){ return _f(ls[0]||"",ls[1]||"")?"true":"false"; }' +
            'if (_kd==="two_str_to_str"){ const r=_f(ls[0]||"",ls[1]||""); return r===null||r===undefined?"":String(r); }' +
            'if (_kd==="two_str_to_int"){ return String(_f(ls[0]||"",ls[1]||"")); }' +
            'if (_kd==="int_to_int_arr"){ const r=_f(ls[0]?Number(ls[0]):0); return Array.isArray(r)?r.join(_SP):r; }' +
            'if (_kd==="str_int_to_int"){ return String(_f(ls[0]||"",ls[1]!==undefined?Number(ls[1]):0)); }' +
            'if (_kd==="str_arr_to_int"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean):[]; return String(_f(a)); }' +
            'if (_kd==="int_arr_int_to_int_arr_or_empty"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const b=ls[1]!==undefined?Number(ls[1]):0; const r=_f(a,b); return (!Array.isArray(r)||!r.length)?"empty":r.join(_SP); }' +
            'if (_kd==="two_int_arr_to_float1"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const b=ls[1]?ls[1].split(_SP).filter(Boolean).map(Number):[]; return Number(_f(a,b)).toFixed(1); }' +
            'if (_kd==="str_to_str"||_kd==="str_to_int"){ return String(_f(String(d||"").trim())); }' +
            'if (_kd==="int_to_int"){ return String(_f(ls[0]?Number(ls[0]):0)); }' +
            'if (_kd==="three_int_to_int"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[0,0,0]; return String(_f(a[0],a[1],a[2])); }' +
            'if (_kd==="int_arr_to_int"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; return String(_f(a)); }' +
            'if (_kd==="int_arr_to_int_arr"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const r=_f(a); return Array.isArray(r)?r.join(_SP):r; }' +
            'if (_kd==="str_arr_to_str"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean):[]; return String(_f(a)); }' +
            'if (_kd==="int_arr_to_bool"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; return _f(a)?"true":"false"; }' +
            'if (_kd==="int_arr_to_int_arr_or_none"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const r=_f(a); return (!Array.isArray(r)||!r.length)?"none":r.slice().sort(function(x,y){return x-y;}).join(_SP); }' +
            'if (_kd==="int_arr_to_int_arr_preserve_or_none"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean).map(Number):[]; const r=_f(a); return (!Array.isArray(r)||!r.length)?"none":r.join(_SP); }' +
            'if (_kd==="str_arr_to_str_groups"){ const a=ls[0]?ls[0].split(_SP).filter(Boolean):[]; const gs=(_f(a)||[]).map(function(g){return g.slice().sort();}).sort(function(x,y){return (y.length-x.length)||String(x[0]||"").localeCompare(String(y[0]||""));}); return gs.map(function(g){return g.join(_SP);}).join("|"); }' +
            '}; }' +
            'throw new TypeError("Define solve(inputData) or a matching Solution function.");'
          );
          const solveFn = fn(
            undefined, undefined, undefined, undefined,
            undefined, undefined, undefined, undefined
          );
          const result = await Promise.resolve(solveFn(String(input ?? '')));
          self.postMessage({ ok: true, output: result === null || result === undefined ? '' : String(result), error: '' });
        } catch (err) {
          self.postMessage({ ok: false, output: '', error: err && err.message ? String(err.name ? err.name + ': ' + err.message : err.message) : String(err) });
        }
      };
    `;
    const blob = new Blob([source], { type: 'application/javascript' });
    const url = URL.createObjectURL(blob);
    const worker = new Worker(url);
    URL.revokeObjectURL(url);
    return worker;
  }

  function runJsCase(code, input) {
    return new Promise((resolve) => {
      const start = performance.now();
      let settled = false;
      const worker = createJsWorker();
      const timer = setTimeout(() => {
        if (settled) return;
        settled = true;
        worker.terminate();
        resolve({ ok: false, output: '', error: 'Time Limit Exceeded', elapsed: performance.now() - start });
      }, JS_CASE_TIMEOUT_MS);

      worker.onmessage = (event) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        worker.terminate();
        const data = event.data || {};
        resolve({
          ok: !!data.ok,
          output: String(data.output || ''),
          error: String(data.error || ''),
          elapsed: performance.now() - start,
        });
      };

      worker.onerror = (event) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        worker.terminate();
        resolve({
          ok: false,
          output: '',
          error: (event && event.message) ? String(event.message) : 'Runtime Error',
          elapsed: performance.now() - start,
        });
      };

      worker.postMessage({ code, input, specs: getSigSpecs() });
    });
  }

  function resetPyWorker(reason) {
    if (pyWorker) {
      try { pyWorker.terminate(); } catch (_) {}
    }
    pyWorker = null;
    pyReady = false;
    pyLoadPromise = null;
    for (const [, pending] of pyPending) {
      clearTimeout(pending.timer);
      pending.resolve({ ok: false, output: '', error: reason || 'Time Limit Exceeded', elapsed: 0 });
    }
    pyPending.clear();
  }

  function ensurePyWorker(onStatus) {
    if (pyReady && pyWorker) return Promise.resolve(pyWorker);
    if (pyLoadPromise) return pyLoadPromise;

    if (onStatus) onStatus('Loading Python sandbox (first run only)...');

    const source = `
      'use strict';
      importScripts('${PYODIDE_BASE}pyodide.js');
      let pyodide = null;
      const readyPromise = loadPyodide({ indexURL: '${PYODIDE_BASE}' }).then((py) => {
        pyodide = py;
        self.postMessage({ type: 'ready' });
        return py;
      }).catch((err) => {
        self.postMessage({ type: 'load_error', error: String(err && err.message ? err.message : err) });
        throw err;
      });

      self.onmessage = async function (event) {
        const { id, code, input, specs } = event.data || {};
        try {
          const py = await readyPromise;
          py.globals.set('__rm_code__', String(code || ''));
          py.globals.set('__rm_input__', String(input ?? ''));
          py.globals.set('__rm_specs_json__', Array.isArray(specs) && specs.length ? JSON.stringify(specs) : '');
          const raw = await py.runPythonAsync(\`
import io, json, sys, traceback
_orig_stdin = sys.stdin
_orig_stdout = sys.stdout
_out_buf = io.StringIO()
_res = {"ok": False, "output": "", "error": ""}
try:
    sys.stdin = io.StringIO(__rm_input__)
    sys.stdout = _out_buf
    _ns = {"__name__": "__main__"}
    exec(compile(__rm_code__, "<solution>", "exec"), _ns)
    _solve = _ns.get("solve")
    if callable(_solve):
        _val = _solve(__rm_input__)
    else:
        _sol_cls = _ns.get("Solution")
        _ls = [x.strip() for x in __rm_input__.strip().splitlines() if x.strip()]
        _specs = json.loads(__rm_specs_json__) if __rm_specs_json__ else [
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
        if "LRUCache" in _ns and _ls and _ls[0].lstrip("-").isdigit() and any(l.startswith(("put ", "get ")) for l in _ls[1:]):
            _c = _ns["LRUCache"](int(_ls[0]))
            _outs = []
            for _ln in _ls[1:]:
                _ps = _ln.split()
                if _ps[0] == "put" and len(_ps) >= 3: _c.put(int(_ps[1]), int(_ps[2]))
                elif _ps[0] == "get" and len(_ps) >= 2: _outs.append(str(_c.get(int(_ps[1]))))
            _val = " ".join(_outs)
            _matched = True
        else:
            _matched = False
        for _fn_name, _kind in _specs:
            if _kind == "lru_cache_ops":
                continue
            if _sol_cls is not None and hasattr(_sol_cls, _fn_name):
                _fn = getattr(_sol_cls(), _fn_name)
                if _kind == "int_arr_int_to_int_arr":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _b = int(_ls[1]) if len(_ls) > 1 else 0
                    _ans = _fn(_a, _b)
                    _val = " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
                elif _kind == "int_to_str_lines":
                    _ans = _fn(int(_ls[0]) if _ls else 0)
                    _val = chr(10).join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
                elif _kind == "str_to_bool":
                    _val = "true" if _fn(__rm_input__.strip()) else "false"
                elif _kind == "int_arr_int_to_int":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _b = int(_ls[1]) if len(_ls) > 1 else 0
                    _val = str(_fn(_a, _b))
                elif _kind == "two_int_arr_to_int_arr":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _b = [int(v) for v in _ls[1].split()] if len(_ls) > 1 else []
                    _ans = _fn(_a, _b)
                    _val = " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
                elif _kind == "two_str_to_bool":
                    _val = "true" if _fn(_ls[0] if _ls else "", _ls[1] if len(_ls) > 1 else "") else "false"
                elif _kind == "two_str_to_str":
                    _ans = _fn(_ls[0] if _ls else "", _ls[1] if len(_ls) > 1 else "")
                    _val = "" if _ans is None else str(_ans)
                elif _kind == "two_str_to_int":
                    _val = str(_fn(_ls[0] if _ls else "", _ls[1] if len(_ls) > 1 else ""))
                elif _kind == "int_to_int_arr":
                    _ans = _fn(int(_ls[0]) if _ls else 0)
                    _val = " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
                elif _kind == "str_int_to_int":
                    _val = str(_fn(_ls[0] if _ls else "", int(_ls[1]) if len(_ls) > 1 else 0))
                elif _kind == "str_arr_to_int":
                    _val = str(_fn(_ls[0].split() if _ls else []))
                elif _kind == "int_arr_int_to_int_arr_or_empty":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _n = int(_ls[1]) if len(_ls) > 1 else 0
                    _ans = _fn(_a, _n)
                    _val = "empty" if not _ans else " ".join(str(x) for x in _ans)
                elif _kind == "two_int_arr_to_float1":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _b = [int(v) for v in _ls[1].split()] if len(_ls) > 1 else []
                    _val = f"{float(_fn(_a, _b)):.1f}"
                elif _kind == "str_to_str" or _kind == "str_to_int":
                    _val = str(_fn(__rm_input__.strip()))
                elif _kind == "int_to_int":
                    _val = str(_fn(int(_ls[0]) if _ls else 0))
                elif _kind == "three_int_to_int":
                    _a = [int(v) for v in _ls[0].split()] if _ls else [0, 0, 0]
                    _val = str(_fn(_a[0], _a[1], _a[2]))
                elif _kind == "int_arr_to_int":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _val = str(_fn(_a))
                elif _kind == "int_arr_to_int_arr":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _ans = _fn(_a)
                    _val = " ".join(str(x) for x in _ans) if isinstance(_ans, (list, tuple)) else _ans
                elif _kind == "str_arr_to_str":
                    _val = str(_fn(_ls[0].split() if _ls else []))
                elif _kind == "int_arr_to_bool":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _val = "true" if _fn(_a) else "false"
                elif _kind == "int_arr_to_int_arr_or_none":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _ans = _fn(_a)
                    _val = "none" if not _ans else " ".join(str(x) for x in sorted(_ans))
                elif _kind == "int_arr_to_int_arr_preserve_or_none":
                    _a = [int(v) for v in _ls[0].split()] if _ls else []
                    _ans = _fn(_a)
                    _val = "none" if not _ans else " ".join(str(x) for x in _ans)
                elif _kind == "str_arr_to_str_groups":
                    _gs = [sorted(list(g)) for g in (_fn(_ls[0].split() if _ls else []) or [])]
                    _gs.sort(key=lambda g: (-len(g), g[0] if g else ""))
                    _val = "|".join(" ".join(g) for g in _gs)
                _matched = True
                break
        if not _matched:
            raise TypeError("Define solve(input_data) or a matching Solution method.")
    _res["ok"] = True
    _res["output"] = "" if _val is None else str(_val)
except SyntaxError as _exc:
    _res["error"] = f"SyntaxError: {_exc.msg} (line {_exc.lineno})"
except Exception as _exc:
    _tb = traceback.extract_tb(_exc.__traceback__)
    _last = _tb[-1] if _tb else None
    _loc = f" (line {_last.lineno})" if _last and _last.filename == "<solution>" else ""
    _res["error"] = f"{type(_exc).__name__}: {_exc}{_loc}"
finally:
    sys.stdin = _orig_stdin
    sys.stdout = _orig_stdout
json.dumps(_res)
\`);
          const parsed = JSON.parse(String(raw));
          self.postMessage({ type: 'result', id, ...parsed });
        } catch (err) {
          self.postMessage({
            type: 'result',
            id,
            ok: false,
            output: '',
            error: String(err && err.message ? err.message : err),
          });
        }
      };
    `;

    pyLoadPromise = new Promise((resolve, reject) => {
      const blob = new Blob([source], { type: 'application/javascript' });
      const url = URL.createObjectURL(blob);
      const worker = new Worker(url);
      URL.revokeObjectURL(url);
      pyWorker = worker;

      let settled = false;
      const loadTimer = setTimeout(() => {
        if (settled) return;
        settled = true;
        resetPyWorker('Python sandbox failed to load in time.');
        reject(new Error('Python sandbox load timeout'));
      }, PY_LOAD_TIMEOUT_MS);

      worker.onmessage = (event) => {
        const msg = event.data || {};
        if (msg.type === 'ready') {
          if (!settled) {
            settled = true;
            clearTimeout(loadTimer);
            pyReady = true;
            resolve(worker);
          }
          return;
        }
        if (msg.type === 'load_error') {
          if (!settled) {
            settled = true;
            clearTimeout(loadTimer);
            resetPyWorker(msg.error);
            reject(new Error(msg.error || 'Failed to load Python sandbox'));
          }
          return;
        }
        if (msg.type === 'result' && pyPending.has(msg.id)) {
          const pending = pyPending.get(msg.id);
          pyPending.delete(msg.id);
          clearTimeout(pending.timer);
          pending.resolve({
            ok: !!msg.ok,
            output: String(msg.output || ''),
            error: String(msg.error || ''),
            elapsed: performance.now() - pending.start,
          });
        }
      };

      worker.onerror = (event) => {
        const errMsg = (event && event.message) ? String(event.message) : 'Python sandbox worker error';
        if (!settled) {
          settled = true;
          clearTimeout(loadTimer);
          resetPyWorker(errMsg);
          reject(new Error(errMsg));
          return;
        }
        resetPyWorker(errMsg);
      };
    });

    return pyLoadPromise;
  }

  async function runPyCase(code, input, onStatus) {
    let worker;
    try {
      worker = await ensurePyWorker(onStatus);
    } catch (err) {
      return {
        ok: false,
        output: '',
        error: 'Code runner is temporarily unavailable. Please try again in a moment.',
        elapsed: 0,
        loadFailed: true,
      };
    }
    return new Promise((resolve) => {
      const id = ++pyReqCounter;
      const start = performance.now();
      const timer = setTimeout(() => {
        if (!pyPending.has(id)) return;
        pyPending.delete(id);
        resetPyWorker('Time Limit Exceeded');
        resolve({ ok: false, output: '', error: 'Time Limit Exceeded', elapsed: performance.now() - start });
      }, PY_CASE_TIMEOUT_MS);

      pyPending.set(id, { resolve, timer, start });
      worker.postMessage({ id, code, input, specs: getSigSpecs() });
    });
  }

  function classifyLocalFailure(status, firstActual) {
    const lowStatus = String(status || '').toLowerCase();
    const lowActual = String(firstActual || '').toLowerCase();
    if (lowStatus === 'accepted' || lowStatus === 'ran') return '';
    if (lowActual.includes('temporarily unavailable')) return 'service_unavailable';
    if (lowActual.includes('time limit exceeded')) return 'time_limit';
    if (lowActual.includes('error') || lowActual.includes('exception')) return 'runtime_error';
    return 'wrong_answer';
  }

  async function runTests(options) {
    const lang = String((options && options.language) || 'python').toLowerCase();
    const code = String((options && options.code) || '');
    const customInput = String((options && options.customInput) || '');
    const sampleTests = Array.isArray(options && options.sampleTests) ? options.sampleTests : [];
    const onStatus = options && typeof options.onStatus === 'function' ? options.onStatus : null;
    const runner = lang === 'javascript' ? runJsCase : (lang === 'python' ? (c, inp) => runPyCase(c, inp, onStatus) : null);

    if (!runner) return null;

    if (customInput.trim()) {
      const r = await runner(code, customInput);
      const actual = r.ok ? r.output.trim() : r.error.trim();
      const status = r.ok
        ? 'Ran'
        : r.loadFailed
          ? 'Service Unavailable'
          : actual === 'Time Limit Exceeded'
            ? 'Time Limit Exceeded'
            : 'Runtime Error';
      return {
        mode: 'run_custom',
        language: lang,
        passed: r.ok ? 1 : 0,
        total: 1,
        status,
        runtime_ms: Number(r.elapsed.toFixed(1)),
        failure_reason: classifyLocalFailure(status, actual),
        sandbox_source: 'browser',
        cases: [
          {
            index: 1,
            input: customInput,
            expected: 'N/A (custom run)',
            actual,
            diff_index: firstDiffIndex('N/A (custom run)', actual),
            passed: r.ok,
            time_ms: Number(r.elapsed.toFixed(1)),
            hidden: false,
          },
        ],
      };
    }

    const cases = [];
    let passed = 0;
    let totalTime = 0;
    let sawUnavailable = false;
    let sawTimeout = false;
    let sawRuntimeError = false;

    for (let i = 0; i < sampleTests.length; i++) {
      const tc = sampleTests[i] || {};
      const r = await runner(code, String(tc.input ?? ''));
      totalTime += r.elapsed;
      const expected = String(tc.expected ?? '').trim();
      const actual = r.ok ? r.output.trim() : r.error.trim();
      const isPass = r.ok && actual === expected;
      if (isPass) passed += 1;
      if (!r.ok) {
        if (r.loadFailed) sawUnavailable = true;
        else if (actual === 'Time Limit Exceeded') sawTimeout = true;
        else sawRuntimeError = true;
      }
      cases.push({
        index: i + 1,
        input: String(tc.input ?? ''),
        expected,
        actual,
        diff_index: firstDiffIndex(expected, actual),
        passed: isPass,
        time_ms: Number(r.elapsed.toFixed(1)),
        hidden: false,
      });
      if (sawUnavailable) break;
    }

    let status = passed === sampleTests.length ? 'Accepted' : 'Wrong Answer';
    if (passed < sampleTests.length) {
      if (sawUnavailable) status = 'Service Unavailable';
      else if (sawTimeout) status = 'Time Limit Exceeded';
      else if (sawRuntimeError) status = 'Runtime Error';
    }

    return {
      mode: 'run',
      language: lang,
      passed,
      total: sampleTests.length,
      status,
      runtime_ms: Number(totalTime.toFixed(1)),
      failure_reason: classifyLocalFailure(status, cases[0] ? cases[0].actual : ''),
      sandbox_source: 'browser',
      cases,
    };
  }

  async function runInputs(options) {
    const lang = String((options && options.language) || 'python').toLowerCase();
    const code = String((options && options.code) || '');
    const inputs = Array.isArray(options && options.inputs) ? options.inputs : [];
    const onStatus = options && typeof options.onStatus === 'function' ? options.onStatus : null;
    const runner = lang === 'javascript' ? runJsCase : (lang === 'python' ? (c, inp) => runPyCase(c, inp, onStatus) : null);
    if (!runner) return null;

    const outputs = [];
    const errors = [];
    const runtimes = [];
    let loadFailed = false;
    for (let i = 0; i < inputs.length; i++) {
      const r = await runner(code, String(inputs[i] ?? ''));
      outputs.push(r.ok ? r.output.trim() : '');
      errors.push(r.ok ? '' : r.error.trim());
      runtimes.push(Number(r.elapsed.toFixed(1)));
      if (r.loadFailed) {
        loadFailed = true;
        break;
      }
    }
    return { outputs, errors, runtimes, loadFailed };
  }

  window.ResuMateBrowserSandbox = {
    canRun(language) {
      const lang = String(language || '').toLowerCase();
      return lang === 'python' || lang === 'javascript';
    },
    runTests,
    runInputs,
  };
})();
