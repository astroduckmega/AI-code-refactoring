# System Architecture Improvements & Upgrades

This document outlines the five major architectural, algorithmic, and engineering improvements implemented in the **AI-Based Automatic Code Refactoring Platform**:

1. **Closing the GraphCodeBERT & CodeT5+ Pipeline Loop** (Semantic Duplicates & Contextual Generation)
2. **Automated "Self-Healing" Validation & Repair Loop**
3. **Advanced Code Smell Detection & Metrics** (LCOM4, Cognitive Complexity, Security Smells)
4. **Asynchronous Task Architecture & WebSocket Live Progress Streaming**
5. **Algorithmic Asymptotic Complexity Analysis** (Time & Space Complexity)

---

## 1. Closing the GraphCodeBERT & CodeT5+ Pipeline Loop

### A. Semantic Clone Detection via GraphCodeBERT
* **Previous State:** Duplicate code detection was purely syntactic, hashing whitespace-normalized function bodies. It missed Type-3 and Type-4 code clones where variable names or statement ordering differed.
* **Upgrade:**
  * Added `detect_semantic_duplicates(functions, threshold=0.85)` in [`graphcodebert_service.py`](file:///backend/app/modules/semantic/graphcodebert_service.py).
  * Computes 768-dimensional dense semantic embeddings using `microsoft/graphcodebert-base`.
  * Evaluates pairwise cosine similarity across all functions. Pairs with cosine similarity $\ge 0.85$ are flagged as semantic near-duplicates.
  * Integrated seamlessly with [`detector.py`](file:///backend/app/modules/smell_detection/detector.py), providing fallback to signature-stripped structural hashing when GraphCodeBERT is disabled (`USE_GRAPHCODEBERT=false`).

### B. Style & Semantic Context Retrieval for Code Generation
* **Previous State:** The generator received only the raw source code and the flat list of planned operations, ignoring the optional `context` parameter supported by CodeT5+ and LLM backends.
* **Upgrade:**
  * Implemented `find_context_functions()` in `graphcodebert_service.py` to search for the most semantically relevant, clean functions from the codebase.
  * In [`refactor.py`](file:///backend/app/api/routes/refactor.py), the pipeline retrieves top contextual code snippets and passes them to `generator.generate(..., context=context_snippets)`.
  * Updated `OpenRouterGenerator`, `GeminiGenerator`, and `CodeT5Generator` to inject contextual style examples into prompt templates, ensuring generated code aligns with project naming and architectural patterns.

---

## 2. Automated "Self-Healing" Validation Loop

### Problem
Previously, if the generator produced code with a syntax error, compilation failure, or broken unit test, the system simply logged `is_syntax_valid=False` and returned broken code to the user.

### Solution: Multi-Tier Iterative Self-Correction
```
  [ Planned Operations ]
           │
           ▼
   [ Code Generation ] ◄──────────────────────────────┐
           │                                          │
           ▼                                          │  Repair Loop
   [ Multi-Tier Validator ]                           │  (Up to 2 retries)
     ├─ Syntax Check (AST / Tree-sitter)              │  Passes error log &
     ├─ Compiler Check (javac / toolchain)            │  failure traceback
     └─ Unit Tests (pytest runner)                    │
           │                                          │
           ├─ Failure (has_errors = True) ────────────┘
           │
           └─ Passed (or Max Retries Reached)
                   │
                   ▼
       [ Persist & Return Result ]
```

* **Core Changes:**
  * Added `has_errors` and `error_messages()` properties to `ValidationResult` in [`validator.py`](file:///backend/app/modules/validation/validator.py).
  * Extended `CodeGenerator` in [`base.py`](file:///backend/app/modules/generation/base.py) with a dedicated `repair()` method that constructs targeted fix prompts containing the exact compiler or syntax traceback.
  * In [`refactor.py`](file:///backend/app/api/routes/refactor.py), the pipeline executes an automated repair loop (up to $N=2$ retries). If self-healing succeeds, the result is flagged as repaired and the resolution history is logged into the audit trail.

---

## 3. Advanced Smell Detection & Quality Metrics

### A. Mathematical LCOM4 (Lack of Cohesion in Methods)
* **Replaced naive method count heuristic** with a graph-theoretic LCOM4 calculation in [`detector.py`](file:///backend/app/modules/smell_detection/detector.py):
  1. Methods $M = \{m_1, m_2, \dots\}$ and instance fields $A = \{a_1, a_2, \dots\}$ are extracted (excluding constructors `__init__`, `__del__`, and `__new__`).
  2. An undirected graph $G = (V, E)$ is constructed where nodes are methods. An edge $(m_i, m_j)$ exists if $m_i$ and $m_j$ access at least one common instance attribute, or if one method directly invokes the other.
  3. The number of connected components in $G$ represents the LCOM4 score.
  4. If $LCOM4 \ge 2$, the class contains disjoint responsibility clusters and triggers a `low_cohesion` smell recommending `split_class`.

### B. Cognitive Complexity Detection
* Implemented `_compute_cognitive_score()` following the SonarSource specification:
  * Penalizes nested control flow (`if`, `for`, `while`, `except`/`catch`) with structural increments proportional to the current nesting level ($+1 + \text{nesting}$).
  * Penalizes chained boolean operator sequences (`and`, `or`, `&&`, `||`) and jump statements (`break`, `continue`).
  * Flags functions with cognitive complexity $> 15$ with a `high_cognitive_complexity` smell recommending decomposition.

### C. Security & Code Hygiene Smells
Added four critical static analysis security detectors:
1. **Empty Exception Handlers (`empty_exception_handler`):** Flags silent `except ...: pass` or `catch (...) {}` blocks.
2. **Dangerous Dynamic Execution (`dangerous_dynamic_exec`):** Detects insecure invocations of `eval()`, `exec()`, or `os.system()`.
3. **Hardcoded Secrets (`hardcoded_secret`):** Detects embedded credentials, API keys, and authorization tokens.
4. **Insecure SQL Formatting (`insecure_sql_query`):** Detects raw SQL query construction via string formatting or concatenation vulnerable to SQL injection.

---

## 4. Asynchronous Task Architecture & WebSocket Streaming

### Problem
Heavy deep learning models (CodeT5+, LLMs) and compilation suites can take 15–45+ seconds to run, causing HTTP request timeouts and freezing client UIs.

### Solution: Background Task Manager & WebSockets
Created a reactive task tracking layer in [`task_manager.py`](file:///backend/app/modules/tasks/task_manager.py) and [`tasks.py`](file:///backend/app/api/routes/tasks.py):

* **Stage States:**
  `PENDING` (0%) $\to$ `PARSING` (15%) $\to$ `SEMANTIC_ANALYSIS` (30%) $\to$ `PLANNING` (45%) $\to$ `GENERATING` (65%) $\to$ `VALIDATING` (80%) $\to$ `REPAIRING` (88–95%) $\to$ `COMPLETED` (100%) / `FAILED`.

* **New Endpoints:**
  | Method | Endpoint | Description |
  |---|---|---|
  | `POST` | `/api/v1/refactor/async/{file_id}` | Dispatches refactoring as a background task and returns `task_id` immediately with HTTP 202. |
  | `GET` | `/api/v1/tasks/{task_id}` | Polls current stage, progress percentage, step description, and final result payload. |
  | `WebSocket` | `/api/v1/ws/tasks/{task_id}` | Real-time push stream broadcasting JSON state transitions directly to the browser. |

* **Backward Compatibility:**
  The synchronous endpoint `POST /api/v1/refactor/{file_id}` remains 100% functional, executing the exact same unified 8-stage pipeline.

---

## 5. Algorithmic Asymptotic Complexity Analysis (Time & Space Complexity)

### Problem
Traditional code quality metrics (e.g., Cyclomatic Complexity, Lines of Code, Halstead Effort) measure syntactic code structure, but fail to answer the most critical computer science question: **How does execution scale as input grows?** Prior to this upgrade, refactored code could unintentionally increase time or memory consumption (e.g., changing an in-place $O(1)$ algorithm into an $O(n^2)$ nested loop or introducing $O(n)$ auxiliary allocations) without any metric alerting the engineer.

### A. Static AST & Lexical Complexity Analyzer
Implemented an asymptotic complexity analyzer in [`metrics_service.py`](file:///backend/app/modules/metrics/metrics_service.py):

* **Time Complexity Engine:**
  * **Loop Nesting Depth Traversal:** Measures maximum control flow loop nesting depth across function scopes:
    * Depth 0 $\to \mathcal{O}(1)$ (constant time).
    * Depth 1 $\to \mathcal{O}(n)$ (linear time).
    * Depth 2 $\to \mathcal{O}(n^2)$ (quadratic time).
    * Depth $k \ge 3 \to \mathcal{O}(n^k)$ (polynomial time).
  * **Logarithmic Scanner:** Identifies logarithmic reduction in loops (e.g., while-loops with `//=`, `/=`, `>>=` updates) to detect $\mathcal{O}(\log n)$ or $\mathcal{O}(n \log n)$ binary search patterns.
  * **Built-in Sort Detection:** Scans for `.sort()` and `sorted()` invocations $\to \mathcal{O}(n \log n)$.
  * **Branching Recursion Detection:** Traverses the AST for multiple self-recursive calls per frame (e.g., `fib(n-1) + fib(n-2)`) to flag exponential $\mathcal{O}(2^n)$ algorithms.

* **Space Complexity (Auxiliary Memory) Engine:**
  * Detects auxiliary memory allocations (list/dict/set comprehensions, collection instantiations, `.append()`, `.extend()`).
  * Purely scalar variables $\to \mathcal{O}(1)$ optimal in-place memory.
  * Linear collection growth or recursion call stack depth $\to \mathcal{O}(n)$ auxiliary memory.
  * Multi-dimensional / nested allocations (e.g., 2D grid creation or allocations inside nested loops) $\to \mathcal{O}(n^2)$ auxiliary memory.

* **Multi-Language Support:**
  * **Python:** Full abstract syntax tree parsing via Python's `ast` visitor.
  * **Java / C++ / JavaScript / TypeScript:** Fast lexical scanner evaluating loop depth, recursion markers, and heap allocation patterns (`new ArrayList`, `new HashMap`, etc.).

### B. Database Snapshots & API Schemas
* **Database Schema Migration:** Added `time_complexity` and `space_complexity` columns to the `metric_snapshots` table in SQLite (`refactor.db`).
* **SQLAlchemy & Pydantic:** Updated [`models.py`](file:///backend/app/db/models.py) and [`schemas.py`](file:///backend/app/schemas.py) (`MetricSnapshotOut` and `MetricComparisonOut`).
* **Comparison API:** [`metrics.py`](file:///backend/app/api/routes/metrics.py) evaluates both before and after source codes, persisting snapshot records and returning `time_complexity_before`, `time_complexity_after`, `space_complexity_before`, and `space_complexity_after`.
* **PDF Report Generator:** [`report_generator.py`](file:///backend/app/modules/reports/report_generator.py) includes Time and Space Complexity in the formal PDF audit report table.

### C. Warm Editorial Comparison Dashboard
* In [`RefactorCompare.jsx`](file:///frontend/src/pages/RefactorCompare.jsx) and [`index.css`](file:///frontend/src/index.css), added two prominent comparison cards under the **Metrics** view:
  * **Before $\to$ After Badges:** Styled using JetBrains Mono with semantic color grading (sage green `#769372` for $\mathcal{O}(1)$ / constant, warm amber `#d4973b` for $\mathcal{O}(n)$ / linear, burnt crimson `#b33f37` for $\mathcal{O}(n^2)$ or exponential).
  * **Dynamic Progression Badges:** Evaluates asymptotic rank change to highlight *Complexity Reduced (Improved)*, *Optimal Complexity*, or *Maintained*.
  * **Asymptotic Explanations:** Real-time descriptions explaining the exact asymptotic behavior to engineers.

---

## Verification & Test Coverage

All enhancements are verified by the test suite:
* [`test_async_tasks.py`](file:///backend/app/tests/test_async_tasks.py): Verifies task lifecycle, state transitions, and stage progress mapping.
* [`test_self_healing.py`](file:///backend/app/tests/test_self_healing.py): Verifies validation error extraction and the automated repair feedback loop.
* [`test_smell_detection.py`](file:///backend/app/tests/test_smell_detection.py): Verifies LCOM4 calculation, cognitive complexity nesting penalties, security smells, and duplicate code detection.
* **Complexity Static Analyzer Suite**: Verified AST and lexical loop-depth, logarithmic division, recursion branching, and auxiliary memory allocation across Python, Java, and JS snippets.
* Total test suite status: **All tests passing, frontend builds cleanly with 0 errors**.

