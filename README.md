# AI-Based Automatic Code Refactoring Using GraphCodeBERT and CodeT5+

A research-oriented platform that parses source code with Tree-sitter, detects
code smells, plans an ordered sequence of refactoring operations, generates
refactored code, validates it, and compares software quality metrics
before/after — with a FastAPI backend and a React frontend.

## Honest status of the two named models

**GraphCodeBERT** and **CodeT5+** are both wired into this codebase with real,
correct integration code (`app/modules/semantic/graphcodebert_service.py` and
`app/modules/generation/codet5_generator.py`). Loading either requires
outbound access to Hugging Face and, for reasonable latency, a GPU — neither
was available in the sandbox this project was built in, so:

- `USE_GRAPHCODEBERT=false` by default. When `true`, GraphCodeBERT embeddings
  sharpen duplicate/near-duplicate detection and provide retrieval context
  (similar functions in the codebase) to the generator. When disabled, the
  pipeline falls back to structural (whitespace-normalized hash) duplicate
  detection, which is what actually runs today.
- `CODE_GENERATOR_BACKEND=claude` by default. This uses the Anthropic API
  (works out of the box, no GPU) behind the exact same `CodeGenerator`
  interface CodeT5+ implements. Set it to `codet5` once deployed somewhere
  with Hugging Face access to use `Salesforce/codet5p-220m` (or a larger
  checkpoint) as specified in the original research design — no other code
  changes are needed; routes, validation, and metrics depend only on the
  interface, not the implementation.

This design means the system is genuinely runnable today, and is a drop-in
away from the exact model stack the research brief specifies.

> [!NOTE]
> For a detailed architectural breakdown of recent platform upgrades (GraphCodeBERT semantic duplicate detection, self-healing validation loop, LCOM4 & cognitive complexity, and async WebSocket task streaming), see [IMPROVEMENTS.md](IMPROVEMENTS.md).

## Architecture

```
backend/
  app/
    core/            # config, security (JWT), logging
    db/               # SQLAlchemy models, session
    schemas.py        # Pydantic request/response contracts
    api/
      deps.py          # auth dependency
      routes/          # auth, uploads, analysis, refactor, metrics, reports, history
    modules/
      parsing/          # Tree-sitter -> AST + simplified DFG (Code Parsing Module)
      smell_detection/  # rule-based smell detector (Code Smell Detection Module)
      planner/           # orders detected smells into refactoring operations
      generation/        # CodeGenerator interface + CodeT5+ / Claude implementations
      semantic/           # GraphCodeBERT embedding service (Semantic Analysis Module)
      validation/         # syntax check, compile (java), unit tests (Validation Module)
      metrics/             # Radon + Lizard (Quality Evaluation Module)
      reports/              # PDF report generation (Report Generation Module)
frontend/
  src/
    pages/         # Login, Register, Dashboard, Upload, AnalysisReport, RefactorCompare, History
    components/    # Navbar, MetricsChart, DiffView
    context/       # AuthContext (JWT)
    services/api.js
```

Each module module is a clean, swappable unit behind a narrow interface —
e.g. `CodeGenerator` is implemented by both `ClaudeGenerator` and
`CodeT5Generator`; `SmellDetector` doesn't know or care whether its duplicate
signal came from a structural hash or a GraphCodeBERT embedding. This is the
seam a future RL-based planner or a GNN-based smell detector would plug into.

## Pipeline (what happens on "Refactor")

1. **Upload** → language detected from extension, source stored (DB + disk).
2. **Analyze** → Tree-sitter parses AST + a simplified DFG (variable
   def/use lines) → Radon/Lizard compute per-function complexity → the rule
   -based `SmellDetector` flags: long methods, large classes, poor naming,
   dead code, high cyclomatic complexity, duplicate code, excessive
   parameters, and (heuristic) coupling/cohesion issues.
3. **Plan** → `RefactoringPlanner` orders the detected smells into a
   sequence of operations (structural changes like `split_class` before
   local ones like `rename_identifier`).
4. **Generate** → the configured `CodeGenerator` (Claude or CodeT5+) is
   given the original code + the ordered plan and returns refactored code
   that should be functionally equivalent.
5. **Validate** → syntax check (AST for Python, Tree-sitter error-node
   check for Java), compilation (`javac`, if installed), and unit tests (if
   the user supplied test code).
6. **Compare** → Radon/Lizard re-run on the refactored code; Maintainability
   Index, Cyclomatic Complexity, LOC, Halstead metrics, coupling/cohesion
   estimates, and smell-count reduction % are all diffed before vs after.
7. **Report** → a PDF summarizing all of the above is generated on demand.

## Modifying code directly

Alongside the automated, smell-driven `/refactor` flow, the **Modify Code**
page (`/files/{id}/modify` in the frontend, `POST /api/v1/modify/{file_id}`
in the API) lets you change code two ways, and they compose:

- **Manual edit**: the code box is a real, editable text area. Type directly
  into it, then "Save manual edit as new file" persists it as a new
  `CodeFile` (via the existing upload endpoint) so it flows through the same
  analyze/refactor pipeline as any upload.
- **AI-assisted change**: describe what you want ("add a divide method with
  a ZeroDivisionError check") and it's applied via the same `CodeGenerator`
  interface used for refactoring — no separate model/prompt plumbing. Point
  it at `base_source` to apply the change on top of whatever's currently in
  the editor, so a manual edit and an AI edit can be layered in either
  order.

This reuses the `RefactorResult` table (a modification is stored with a
single-operation plan of type `add_feature`), so it shows up in the same
history/report machinery as an automated refactor.

## Running locally (no Docker)

### Backend

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1  # Windows PowerShell
# OR on macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: set ANTHROPIC_API_KEY if using the default "claude" generator backend
# set SMTP_* and SMTP_FROM_EMAIL to enable emailed password-reset links
python -m uvicorn app.main:app --reload-dir app
# -> http://localhost:8000/api/docs (Swagger UI)
```

The default `.env` uses SQLite (`sqlite:///./refactor.db`) so there's nothing
else to install to get a working backend. Switch `DATABASE_URL` to Postgres
for anything beyond local dev (see `.env.example`).

> `tree-sitter-languages` and `torch`/`transformers` are in `requirements.txt`
> but are the heaviest/most environment-sensitive dependencies. If Tree-sitter
> grammars aren't available, the parser automatically falls back to a
> regex-based extractor (`CodeParser._generic_fallback`) so the app keeps
> working — installing `tree-sitter-languages` properly (or building
> grammars) gives you real ASTs instead.

### Frontend

```bash
cd frontend
npm install
npm run dev
# -> http://localhost:5173, proxies /api to http://localhost:8000
```

## Optional: running with Docker Compose

Not required — the "Running locally" steps above are the primary, simplest
path (SQLite, no containers, nothing to install beyond `pip`/`npm`). Docker
Compose is here only if/when you want Postgres and containerized services:

```bash
cp backend/.env.example backend/.env   # set ANTHROPIC_API_KEY etc.
docker compose up --build
# frontend -> http://localhost:3000
# backend  -> http://localhost:8000/api/docs
# postgres -> localhost:5432
```

## API surface (all under `/api/v1`)

| Method | Path                                                           | Purpose                                                                                      |
| ------ | -------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| POST   | `/auth/register`, `/auth/login`, GET `/auth/me`                | Authentication                                                                               |
| POST   | `/auth/password-reset/request`, `/auth/password-reset/confirm` | Email-based password reset                                                                   |
| POST   | `/files/upload`, GET `/files`, GET `/files/{id}`               | File upload / retrieval                                                                      |
| POST   | `/analysis/{file_id}`, GET `/analysis/{file_id}`               | Run / list analyses                                                                          |
| POST   | `/refactor/{file_id}`, GET `/refactor/{file_id}`               | Run / list automated (smell-driven) refactors                                                |
| POST   | `/modify/{file_id}`                                            | Apply a user-described change to code (AI-assisted); manual edits go through `/files/upload` |
| GET    | `/metrics/compare/{file_id}`                                   | Before/after metric comparison                                                               |
| GET    | `/reports/{file_id}/pdf`                                       | Download PDF report                                                                          |
| GET    | `/history`                                                     | Activity history for the dashboard                                                           |

Full interactive docs at `/api/docs` (Swagger) and `/api/redoc`.

## Extending to a new language

1. Add the extension → language mapping in `core/config.py`
   (`LANGUAGE_EXTENSIONS`).
2. Add the Tree-sitter grammar name to `_TS_LANGUAGE_MAP` in
   `modules/parsing/tree_sitter_parser.py`. If the grammar's node type names
   differ from Python/Java's, add an entry to `_NODE_NAMES`; otherwise the
   generic fallback walk still produces usable (coarser) results.
3. Add a Lizard file-extension mapping in `modules/metrics/metrics_service.py`
   if it isn't already inferred (Lizard supports many languages out of the
   box).

Nothing else needs to change — the smell detector, planner, generator, and
validator are all already language-parametrized.

## Future work (per the original research scope)

- **Reinforcement-Learning-based refactoring optimization**: swap
  `RefactoringPlanner.plan()` for a learned policy over the same
  (smell-list, metrics) state → (operation sequence) action space.
- **Graph Neural Networks**: consume the DFG this pipeline already builds
  (`ParseResult.dfg`) as a graph for GNN-based smell/vulnerability detection,
  replacing or augmenting the rule-based `SmellDetector`.
- **Multi-agent AI workflows**: split "propose plan" / "generate code" /
  "critique & validate" into separate agent roles communicating over the
  same `RefactoringOperation` / `GenerationResult` contracts already defined.
- **IDE plugins** (VS Code, IntelliJ IDEA): thin clients against the existing
  REST API — no backend changes needed, just new frontends.
- **CI/CD integration**: the `/refactor` + `/metrics/compare` endpoints are
  already scriptable; wrap them in a GitHub Action / Jenkins step that fails
  the build if `smell_reduction_percentage` regresses or `tests_passed` is
  false.
- **Cloud deployment**: `docker-compose.yml` is a starting point for a
  single-host deploy; each service (`db`, `backend`, `frontend`) maps
  directly onto a managed Postgres instance + two container services on
  ECS/Cloud Run/AKS for production.

## Known limitations (stated plainly, for the research write-up)

- Coupling/cohesion metrics are single-file structural proxies (import count;
  self/this-reference ratio), not full CBO/LCOM computed over a resolved
  project graph — noted in code and in the metrics payload.
- The DFG built by the parser is a simplified def/use-line index, not a full
  dataflow solver (no alias analysis, no interprocedural flow).
- Dead-code detection is intentionally conservative (single-assignment,
  never-reused variables only) to avoid false positives without a full
  reachability analysis.
- Compilation validation only runs for Java, and only if `javac` is on PATH.
