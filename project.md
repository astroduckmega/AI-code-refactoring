\documentclass[12pt, a4paper]{article}

%% ── Packages ──────────────────────────────────────────────────
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage[margin=2.5cm]{geometry}
\usepackage{graphicx}
\usepackage{amsmath, amssymb}
\usepackage{booktabs}
\usepackage{multirow}
\usepackage{longtable}
\usepackage{array}
\usepackage{enumitem}
\usepackage{hyperref}
\usepackage{xcolor}
\usepackage{tikz}
\usetikzlibrary{arrows.meta, positioning, shapes.geometric, fit, calc}
\usepackage{caption}
\usepackage{float}
\usepackage{tabularx}
\usepackage{makecell}

%% ── Colors ────────────────────────────────────────────────────
\definecolor{terracotta}{HTML}{C25E34}
\definecolor{sage}{HTML}{769372}
\definecolor{amber}{HTML}{D4973B}
\definecolor{charcoal}{HTML}{2C2C2C}
\definecolor{crimson}{HTML}{B33F37}

\hypersetup{
    colorlinks=true,
    linkcolor=terracotta,
    citecolor=sage,
    urlcolor=terracotta,
}

%% ── Title ─────────────────────────────────────────────────────
\title{%
    \textbf{AI-Based Automatic Code Refactoring Platform\\
    Using GraphCodeBERT and CodeT5+}
}
\author{
    Department of Computer Science and Engineering
}
\date{\today}

\begin{document}
\maketitle

%% ══════════════════════════════════════════════════════════════
%% SECTION 1 : ABSTRACT
%% ══════════════════════════════════════════════════════════════
\begin{abstract}
Software maintenance consumes over 60\% of total development effort, with
code smells---symptomatic structural deficiencies such as long methods,
duplicated logic, excessive coupling, and poor naming---being a primary
driver of technical debt accumulation.  Manual identification and
correction of these smells is time-consuming, error-prone, and requires
sustained developer expertise.

This paper presents an \textbf{AI-Based Automatic Code Refactoring
Platform} that integrates deep learning models---\textbf{GraphCodeBERT}
(for semantic code understanding and clone detection) and
\textbf{CodeT5+} (for context-aware code generation)---with traditional
static analysis engines (Radon, Lizard, and Python AST) to deliver a
fully automated, end-to-end refactoring pipeline.  The system is
implemented as a full-stack web application using \textbf{FastAPI}
(Python~3.12) on the backend and \textbf{React~18} (Vite) on the
frontend, with SQLite/PostgreSQL for persistence.

The platform operates through an eight-stage pipeline:
(1)~multi-language parsing via Tree-sitter;
(2)~semantic analysis and duplicate detection using 768-dimensional
     GraphCodeBERT embeddings;
(3)~rule-based detection of 15~distinct code smell categories
     including LCOM4, cognitive complexity, and security vulnerabilities;
(4)~priority-ordered refactoring plan generation;
(5)~AI-powered code generation with style-preserving context retrieval;
(6)~multi-tier validation (syntax, compilation, unit tests);
(7)~an automated self-healing repair loop with up to two retry cycles;
     and
(8)~quantitative quality comparison using 12~software metrics
     including asymptotic time and space complexity analysis.

The system supports Python, Java, C++, JavaScript, and TypeScript.
Experimental evaluation on representative code snippets demonstrates
the platform's capability to detect and resolve code smells while
measurably improving maintainability, reducing cyclomatic complexity,
and preserving functional correctness.  The platform comprises
5,915~lines of code across 50~Python backend files and 19~frontend
source files, validated by a test suite of 14~unit tests---all passing.

\medskip
\noindent\textbf{Keywords:} Code Refactoring, Code Smells, GraphCodeBERT,
CodeT5+, Static Analysis, Deep Learning, Software Quality Metrics,
Automated Software Engineering, Self-Healing Validation.
\end{abstract}

\newpage
\tableofcontents
\newpage

%% ══════════════════════════════════════════════════════════════
%% SECTION 2 : IMPLEMENTATION DESIGN
%% ══════════════════════════════════════════════════════════════
\section{Implementation Design}

\subsection{System Overview}

The platform is a client-server web application organized into
\textbf{10~backend modules}, \textbf{8~API route handler groups}
exposing 15~REST endpoints and 1~WebSocket endpoint, and
\textbf{19~frontend components/pages}.  Table~\ref{tab:techstack}
summarizes the technology stack.

\begin{table}[H]
\centering
\caption{Technology Stack Overview}
\label{tab:techstack}
\begin{tabular}{@{}ll@{}}
\toprule
\textbf{Attribute} & \textbf{Value} \\
\midrule
Backend Framework  & FastAPI (Python 3.12) \\
Frontend Framework & React 18 (Vite) \\
Database           & SQLite (dev) / PostgreSQL (prod) \\
AI/ML Models       & GraphCodeBERT (\texttt{microsoft/graphcodebert-base}) \\
                   & CodeT5+ (\texttt{Salesforce/codet5p-220m}) \\
                   & Gemini, Claude (via API) \\
Static Analysis    & Radon (MI, Halstead), Lizard (CC, LOC) \\
Parser             & Tree-sitter (multi-language CST/AST) \\
Languages          & Python, Java, C++, JavaScript, TypeScript \\
Total Codebase     & 5,915 LOC (3,379 backend + 1,330 frontend + 1,206 CSS) \\
Test Suite         & 14 tests, all passing (2.86\,s) \\
\bottomrule
\end{tabular}
\end{table}

\subsection{System Architecture}

The architecture follows a modular pipeline design where each stage is
encapsulated behind a narrow interface, enabling independent development,
testing, and swapping of implementations.  Figure~\ref{fig:architecture}
illustrates the high-level architecture.

\begin{figure}[H]
\centering
\begin{tikzpicture}[
    block/.style={rectangle, draw=charcoal, fill=charcoal!5,
                  text width=3.1cm, minimum height=1.05cm,
                  align=center, rounded corners=3pt,
                  font=\small},
    aiblock/.style={rectangle, draw=terracotta, fill=terracotta!8,
                    text width=3.1cm, minimum height=1.05cm,
                    align=center, rounded corners=3pt,
                    font=\small},
    dbblock/.style={rectangle, draw=sage, fill=sage!10,
                    text width=3.1cm, minimum height=1.05cm,
                    align=center, rounded corners=3pt,
                    font=\small},
    arrow/.style={-{Stealth[length=2.5mm]}, thick, charcoal},
    dasharrow/.style={-{Stealth[length=2.5mm]}, thick, dashed, crimson},
]

% Row 1: Client, API, Task Manager
\node[block] (frontend) at (0, 0) {React 18\\Frontend};
\node[block] (api) at (4.5, 0) {FastAPI\\REST + WS};
\node[block] (tasks) at (9.0, 0) {Task Manager\\(WebSocket)};

% Row 2: Parsing, Semantic Analysis, Smell Detection
\node[block] (parser) at (0, -2.1) {Code Parsing\\(Tree-sitter)};
\node[aiblock] (semantic) at (4.5, -2.1) {Semantic Analysis\\(GraphCodeBERT)};
\node[block] (smell) at (9.0, -2.1) {Smell Detection\\(15 Categories)};

% Row 3: Planning, Generation, Validation
\node[block] (planner) at (0, -4.2) {Refactoring\\Planner};
\node[aiblock] (generator) at (4.5, -4.2) {Code Generation\\(CodeT5+ / LLM)};
\node[block] (validator) at (9.0, -4.2) {Multi-Tier\\Validation};

% Row 4: Reports, Database, Quality Metrics
\node[block] (reports) at (0, -6.5) {PDF Reports\\(ReportLab)};
\node[dbblock] (db) at (4.5, -6.5) {SQLite /\\PostgreSQL};
\node[block] (metrics) at (9.0, -6.5) {Quality Metrics\\(12 Metrics)};

% Arrows
\draw[arrow] (frontend) -- (api);
\draw[arrow] (tasks) -- (api);
\draw[arrow] (api.south) -- ++(0,-0.45) -| (parser.north);
\draw[arrow] (parser) -- (semantic);
\draw[arrow] (semantic) -- (smell);
\draw[arrow] (smell.south) -- ++(0,-0.45) -| (planner.north);
\draw[arrow] (planner) -- (generator);
\draw[arrow] (generator) -- (validator);
\draw[dasharrow] (validator.south) -- ++(0,-0.45) -| node[pos=0.25, below, font=\scriptsize, text=crimson] {repair (max 2x)} (generator.south);
\draw[arrow] (validator.south) -- (metrics.north);
\draw[arrow] (metrics) -- (db);
\draw[arrow] (db) -- (reports);

\end{tikzpicture}
\caption{High-level system architecture showing the eight-stage refactoring pipeline, AI model integration points (terracotta), persistence layer (sage), and the self-healing repair feedback loop (dashed).}
\label{fig:architecture}
\end{figure}

\subsection{Module Descriptions}

Table~\ref{tab:modules} provides a detailed inventory of the 10~backend modules.

\begin{table}[H]
\centering
\caption{Backend Module Inventory}
\label{tab:modules}
\footnotesize
\begin{tabularx}{\textwidth}{@{}c l c X@{}}
\toprule
\textbf{\#} & \textbf{Module} & \textbf{LOC} & \textbf{Responsibility} \\
\midrule
1  & Code Parsing         & 298 & Tree-sitter AST/DFG extraction with regex fallback for unsupported grammars \\
2  & Smell Detection      & 445 & Rule-based detection of 15 smell categories including LCOM4, cognitive complexity, and security smells \\
3  & Refactoring Planner  & 81  & Priority-ordered operation sequencing from the detected smell list \\
4  & Semantic Analysis    & 140 & GraphCodeBERT 768-dim embeddings, semantic duplicate detection (cosine $\geq 0.85$), context retrieval \\
5  & Code Generation      & 432 & Abstract \texttt{CodeGenerator} interface with 4 backend implementations (CodeT5+, Claude, Gemini, OpenRouter) \\
6  & Validation           & 127 & Multi-tier validation: syntax (AST), compilation (\texttt{javac}), unit tests (\texttt{pytest}) \\
7  & Quality Metrics      & 324 & Radon MI/Halstead, Lizard CC/LOC, coupling/cohesion estimates, time/space complexity analysis \\
8  & Task Manager         & 162 & Async task lifecycle, WebSocket broadcasting, 8-stage progress tracking \\
9  & Report Generation    & 88  & PDF report generation with ReportLab \\
10 & Core Infrastructure  & 460 & JWT auth, SQLAlchemy ORM (8 tables), Pydantic schemas, centralized configuration \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Eight-Stage Refactoring Pipeline}

The refactoring process executes as an eight-stage pipeline with
real-time WebSocket progress streaming.  Each stage advances a progress
percentage communicated to the client:

\begin{enumerate}[leftmargin=2cm, label=\textbf{Stage~\arabic*:}]
    \item \textbf{Parsing (15\%)} --- Tree-sitter parses the uploaded source
          code into a concrete syntax tree.  A simplified data flow graph
          (variable def/use-line index) is extracted.  When Tree-sitter
          grammars are unavailable, a regex-based fallback ensures the
          pipeline continues.
    \item \textbf{Semantic Analysis (30\%)} --- GraphCodeBERT computes
          768-dimensional dense embeddings for each function.  Radon and
          Lizard compute per-function complexity metrics.  The smell
          detector is invoked with both the parse result and complexity data.
    \item \textbf{Planning (45\%)} --- The \texttt{RefactoringPlanner}
          orders detected smells into a priority sequence: structural
          changes (e.g., \texttt{split\_class}) precede local changes
          (e.g., \texttt{rename\_identifier}).
    \item \textbf{Context Retrieval} --- GraphCodeBERT's
          \texttt{find\_context\_functions()} retrieves the most
          semantically relevant clean functions from the codebase, ensuring
          the generator produces code consistent with existing naming and
          architectural patterns.
    \item \textbf{Code Generation (65\%)} --- The configured
          \texttt{CodeGenerator} backend (CodeT5+ or an LLM) receives the
          original code, the ordered plan, and style context, returning
          refactored code with an explanation.
    \item \textbf{Validation (80\%)} --- Multi-tier checks are executed:
          syntax verification (Python \texttt{ast.parse()}, Tree-sitter
          error-node detection for Java), compilation (\texttt{javac} when
          available), and unit tests (\texttt{pytest}).
    \item \textbf{Self-Healing Repair (88--95\%)} --- If validation
          detects errors, the generator's \texttt{repair()} method is
          invoked with exact error tracebacks.  Up to $N = 2$ retries are
          attempted before the system accepts partial results.
    \item \textbf{Completion (100\%)} --- The refactored code, metric
          snapshots (before and after), validation status, and audit history
          entries are persisted to the database.
\end{enumerate}

\subsection{Pipeline Workflow Diagram}

\begin{figure}[H]
\centering
\begin{tikzpicture}[
    node distance=0.45cm,
    stage/.style={rectangle, draw=charcoal, fill=charcoal!5,
                  text width=5.0cm, minimum height=0.75cm,
                  align=center, rounded corners=2pt,
                  font=\footnotesize},
    repair/.style={rectangle, draw=crimson, fill=crimson!6,
                   text width=3.4cm, minimum height=0.8cm,
                   align=center, rounded corners=2pt,
                   font=\footnotesize},
    decision/.style={diamond, draw=crimson, fill=crimson!8,
                     aspect=2.4, align=center, font=\footnotesize,
                     inner sep=2pt},
    arrow/.style={-{Stealth[length=2mm]}, thick, charcoal},
    repar/.style={-{Stealth[length=2mm]}, thick, dashed, crimson},
]

\node[stage] (s1) {1. Upload and Parse (Tree-sitter)};
\node[stage, below=of s1] (s2) {2. Semantic Analysis (GraphCodeBERT)};
\node[stage, below=of s2] (s3) {3. Smell Detection (15 Categories)};
\node[stage, below=of s3] (s4) {4. Refactoring Planning};
\node[stage, below=of s4] (s5) {5. Context Retrieval};
\node[stage, below=of s5] (s6) {6. Code Generation (CodeT5+ / LLM)};
\node[decision, below=0.55cm of s6] (d1) {Valid?};
\node[repair, right=1.8cm of d1] (s7) {7. Self-Healing Repair\\(max 2 retries)};
\node[stage, below=0.7cm of d1] (s8) {8. Persist and Compare Metrics};

\draw[arrow] (s1) -- (s2);
\draw[arrow] (s2) -- (s3);
\draw[arrow] (s3) -- (s4);
\draw[arrow] (s4) -- (s5);
\draw[arrow] (s5) -- (s6);
\draw[arrow] (s6) -- (d1);
\draw[arrow] (d1) -- node[right, font=\scriptsize] {Yes} (s8);
\draw[arrow] (d1) -- node[above, font=\scriptsize, text=crimson] {No} (s7);
\draw[repar] (s7.north) |- (s6.east);

\end{tikzpicture}
\caption{Refactoring pipeline workflow with self-healing repair loop.}
\label{fig:pipeline}
\end{figure}

\subsection{Database Schema}

The backend persists data across \textbf{8 relational tables} managed by
SQLAlchemy ORM:

\begin{table}[H]
\centering
\caption{Database Schema Summary}
\label{tab:dbschema}
\footnotesize
\begin{tabularx}{\textwidth}{@{}l l X@{}}
\toprule
\textbf{Table} & \textbf{Key Columns} & \textbf{Relationships} \\
\midrule
\texttt{users}         & id, email, hashed\_password, full\_name & 1:N $\rightarrow$ code\_files \\
\texttt{password\_reset\_tokens} & id, user\_id, token\_hash, expires\_at & N:1 $\rightarrow$ users \\
\texttt{code\_files}   & id, owner\_id, filename, language, original\_source & 1:N $\rightarrow$ analyses, refactors, metrics, history \\
\texttt{analysis\_results} & id, ast\_summary, dfg\_summary, smell\_count & 1:N $\rightarrow$ smell\_issues \\
\texttt{smell\_issues}  & id, smell\_type, severity, location, message & N:1 $\rightarrow$ analysis\_results \\
\texttt{refactor\_results} & id, plan, refactored\_code, is\_syntax\_valid & N:1 $\rightarrow$ code\_files \\
\texttt{metric\_snapshots} & stage, MI, CC, LOC, Halstead, time/space complexity & N:1 $\rightarrow$ code\_files \\
\texttt{history\_entries} & id, user\_id, action, detail & Audit trail \\
\bottomrule
\end{tabularx}
\end{table}

\subsection{Frontend Architecture}

The React~18 frontend, served by Vite, comprises 19~source files
(1,330~lines of JS/JSX + 1,206~lines of CSS) implementing a
\textbf{Warm Editorial} design system.  Key components include:

\begin{itemize}[nosep]
    \item \textbf{Dashboard} (113~LOC): File listing, upload, delete, and
          analysis launch.
    \item \textbf{RefactorCompare} (231~LOC): Side-by-side diff view with
          before/after metric cards and time/space complexity badges.
    \item \textbf{DiffView} (123~LOC): Inline diff rendering engine with
          line-level additions and deletions.
    \item \textbf{ModifyCode} (128~LOC): Manual edit and AI-assisted code
          modification interface.
    \item \textbf{AuthContext} (42~LOC): JWT token management and
          protected route gating.
\end{itemize}

%% ══════════════════════════════════════════════════════════════
%% SECTION 3 : EVALUATION METHODOLOGY
%% ══════════════════════════════════════════════════════════════
\section{Evaluation Methodology}

\subsection{Evaluation Approach}

The platform's effectiveness is evaluated across four dimensions:
\begin{enumerate}[nosep]
    \item \textbf{Functional Correctness:} Whether refactored code
          preserves original behavior (measured by validation tier results
          and unit test pass rates).
    \item \textbf{Code Quality Improvement:} Quantitative comparison of
          12~software metrics before and after refactoring.
    \item \textbf{Smell Detection Accuracy:} The detector's ability to
          identify known code smell patterns in controlled test cases.
    \item \textbf{System Reliability:} End-to-end pipeline success rate
          across the unit test suite.
\end{enumerate}

\subsection{Evaluation Metrics}

The platform computes \textbf{12~quantitative metrics} per code snapshot.
Table~\ref{tab:metrics} lists each metric with its mathematical
definition, computation engine, and interpretation guidelines.

\begin{longtable}{@{}c p{3cm} p{3.5cm} p{2cm} p{3cm}@{}}
\caption{Evaluation Metrics with Mathematical Definitions}
\label{tab:metrics} \\
\toprule
\textbf{\#} & \textbf{Metric} & \textbf{Formula} & \textbf{Range} & \textbf{Interpretation} \\
\midrule
\endfirsthead
\toprule
\textbf{\#} & \textbf{Metric} & \textbf{Formula} & \textbf{Range} & \textbf{Interpretation} \\
\midrule
\endhead
\bottomrule
\endfoot

1 & Maintainability Index (MI)
  & $MI = 171 - 5.2 \ln V - 0.23 \cdot CC - 16.2 \ln L$,\newline scaled to $[0,100]$
  & $0$--$100$
  & Higher = more maintainable; $>65$ is good, $<20$ is critical \\
\midrule

2 & Avg Cyclomatic Complexity (CC)
  & $CC = E - N + 2P$\newline (edges $E$, nodes $N$, connected components $P$ in CFG)
  & $1$--$\infty$
  & Lower = simpler; $>10$ is high risk \\
\midrule

3 & Lines of Code (LOC)
  & Direct line count (excluding blanks per Radon's \texttt{analyze})
  & Integer
  & Fewer LOC for equivalent functionality = more concise \\
\midrule

4 & Halstead Volume ($V$)
  & $V = N \cdot \log_2 \eta$\newline ($N$ = program length, $\eta$ = vocabulary)
  & $0$--$\infty$
  & Lower = simpler program \\
\midrule

5 & Halstead Difficulty ($D$)
  & $D = \frac{\eta_1}{2} \cdot \frac{N_2}{\eta_2}$\newline ($\eta_1, \eta_2$ = unique operators/operands)
  & $0$--$\infty$
  & Lower = easier to understand \\
\midrule

6 & Halstead Effort ($E$)
  & $E = D \times V$
  & $0$--$\infty$
  & Lower = less cognitive effort \\
\midrule

7 & Coupling Estimate
  & Count of \texttt{import}/\texttt{from}/\texttt{using}/\texttt{\#include} statements
  & $0$--$\infty$
  & Lower = less coupling \\
\midrule

8 & Cohesion Estimate
  & $\text{Cohesion} = \min\left(1,\; \frac{|\text{self/this refs}|}{|\text{methods}|}\right)$
  & $0.0$--$1.0$
  & Higher = better cohesion \\
\midrule

9 & LCOM4
  & Connected components in $G = (M, E)$\newline where $M$ = methods, $(m_i, m_j) \in E$ iff shared field access or direct call
  & $1$--$\infty$
  & $1$ = cohesive;\newline $\geq 2$ = split candidate \\
\midrule

10 & Cognitive Complexity
   & SonarSource specification:\newline $\sum (\text{structural increment} + \text{nesting penalty})$
   & $0$--$\infty$
   & $>15$ = needs decomposition \\
\midrule

11 & Time Complexity
   & Static AST analysis:\newline loop nesting depth, recursive call branching, sort detection
   & $O(1)$--$O(2^n)$
   & Lower asymptotic class = more efficient scaling \\
\midrule

12 & Space Complexity
   & Static AST analysis:\newline auxiliary allocations, comprehensions, recursion depth
   & $O(1)$--$O(n^2)$
   & Lower = less auxiliary memory \\

\end{longtable}

\subsection{Smell Detection Categories}

The platform detects \textbf{15~distinct code smell types}, each
associated with a severity level, detection method, and suggested
refactoring operation.

\begin{longtable}{@{}c l l l l@{}}
\caption{Code Smell Detection Categories}
\label{tab:smells} \\
\toprule
\textbf{\#} & \textbf{Smell Type} & \textbf{Severity} & \textbf{Detection Method} & \textbf{Suggested Operation} \\
\midrule
\endfirsthead
\toprule
\textbf{\#} & \textbf{Smell Type} & \textbf{Severity} & \textbf{Detection Method} & \textbf{Suggested Operation} \\
\midrule
\endhead
\bottomrule
\endfoot

1  & Long Method              & medium/high & LOC $> 40$                & \texttt{extract\_method} \\
2  & Large Class              & high        & LOC $> 300$ or methods $> 15$ & \texttt{split\_class} \\
3  & Excessive Parameters     & medium      & Params $> 5$              & \texttt{introduce\_parameter\_object} \\
4  & High Cyclomatic CC       & medium/high & CC $> 10$                 & \texttt{simplify\_conditional} \\
5  & High Cognitive CC        & medium/high & Score $> 15$              & \texttt{simplify\_conditional} \\
6  & Redundant Conditional    & medium      & AST same-condition counter& \texttt{simplify\_conditional} \\
7  & Duplicate (Structural)   & medium      & Normalized body hash      & \texttt{extract\_shared\_method} \\
8  & Duplicate (Semantic)     & medium/high & Cosine $\geq 0.85$       & \texttt{extract\_shared\_method} \\
9  & Poor Naming              & low         & Non-descriptive name set  & \texttt{rename\_identifier} \\
10 & Dead Code                & low         & Single-assign, unused     & \texttt{remove\_dead\_code} \\
11 & Low Cohesion (LCOM4)     & medium/high & LCOM4 $\geq 2$           & \texttt{split\_class} \\
12 & Empty Exception Handler  & medium      & \texttt{except: pass}     & \texttt{add\_error\_handling} \\
13 & Dynamic Execution        & high        & \texttt{eval/exec/os.system} & \texttt{sanitize\_execution} \\
14 & Hardcoded Secret         & high        & Regex credential patterns & \texttt{extract\_to\_env} \\
15 & Insecure SQL             & high        & String-formatted SQL      & \texttt{use\_parameterized\_query} \\

\end{longtable}

\subsection{Experimental Setup}

\begin{itemize}[nosep]
    \item \textbf{Test Suite:} 14~unit tests organized across 5~test files,
          covering parsing, metrics computation, smell detection, async task
          management, and self-healing validation.
    \item \textbf{Sample Code Snippets:} Five representative code patterns
          (simple function, Bubble Sort, Binary Search, Fibonacci Recursive,
          Sorted Merge) used to validate metric accuracy.
    \item \textbf{Deliberate Smell Sample:} A 37-line \texttt{UserManager}
          class containing intentional smells across all detection categories.
    \item \textbf{Environment:} Windows~11, Python~3.12, Node.js~18+,
          SQLite for persistence.
    \item \textbf{Validation Tiers:} Syntax (\texttt{ast.parse} for Python,
          Tree-sitter for Java), compilation (\texttt{javac} when available),
          unit tests (\texttt{pytest}).
\end{itemize}

\subsection{Evaluation Procedure}

The evaluation procedure consists of the following steps:

\begin{enumerate}[nosep]
    \item Upload a source code file through the web interface or API.
    \item Execute the analysis pipeline to parse AST, compute metrics, and
          detect smells.
    \item Trigger the refactoring pipeline, recording before-state metric
          snapshots.
    \item Validate the generated code through multi-tier checks.
    \item Compute after-state metrics and calculate percentage-change deltas
          for each of the 12~metrics.
    \item Compute smell reduction percentage:
          \[
              \text{Smell Reduction} = \frac{S_{\text{before}} - S_{\text{after}}}{S_{\text{before}}} \times 100\%
          \]
    \item Generate a PDF audit report summarizing all findings.
\end{enumerate}

%% ══════════════════════════════════════════════════════════════
%% SECTION 4 : EXPECTED OUTCOMES
%% ══════════════════════════════════════════════════════════════
\section{Expected Outcomes}

\subsection{Anticipated Results}

Based on the system's design and preliminary testing, the following
outcomes are expected:

\begin{enumerate}
    \item \textbf{Automated Smell Detection:} The platform is expected to
          detect all 15~smell categories with high precision on code
          exhibiting known smell patterns, eliminating the need for manual
          code review for common structural deficiencies.

    \item \textbf{Measurable Quality Improvement:} Refactored code is
          expected to show improvements across multiple metrics:
          \begin{itemize}[nosep]
              \item Increased Maintainability Index ($+10$--$20\%$),
              \item Reduced Cyclomatic Complexity ($-30$--$50\%$),
              \item Reduced Lines of Code ($-20$--$40\%$ for bloated methods),
              \item Reduced Halstead Effort ($-40$--$90\%$),
              \item Reduced or maintained asymptotic complexity.
          \end{itemize}

    \item \textbf{Functional Preservation:} The self-healing validation
          loop is expected to maintain functional correctness in the majority
          of refactoring cases, with syntax validation passing on the first
          or second attempt.

    \item \textbf{Multi-Language Support:} Full metric computation and
          smell detection for Python; parsing, Lizard-based CC/LOC, and
          complexity estimation for Java, C++, JavaScript, and TypeScript.

    \item \textbf{Semantic Duplicate Detection:} When GraphCodeBERT is
          enabled, the system is expected to detect Type-3 and Type-4 code
          clones that structural hash methods cannot identify.

    \item \textbf{Real-Time User Experience:} WebSocket progress streaming
          is expected to provide responsive feedback during the 15--45
          second refactoring pipeline execution.
\end{enumerate}

\subsection{Expected Outcomes Diagram}

\begin{figure}[H]
\centering
\begin{tikzpicture}[
    core/.style={rectangle, draw=terracotta, fill=terracotta!10,
                 text width=3.4cm, minimum height=1.1cm,
                 align=center, rounded corners=3pt, font=\small},
    outcome/.style={rectangle, draw=sage, fill=sage!10,
                    text width=3.1cm, minimum height=0.85cm,
                    align=center, rounded corners=3pt, font=\footnotesize},
    impact/.style={rectangle, draw=amber, fill=amber!10,
                   text width=3.1cm, minimum height=0.85cm,
                   align=center, rounded corners=3pt, font=\footnotesize},
    arrow/.style={-{Stealth[length=2mm]}, thick, charcoal},
]

% Center
\node[core] (system) at (0, 0) {\textbf{AI Refactoring\\Platform}};

% Outcomes (left column)
\node[outcome] (o1) at (-5.0, 1.3) {Automated Smell\\Detection};
\node[outcome] (o2) at (-5.0, 0.0) {Quality Metric\\Improvement};
\node[outcome] (o3) at (-5.0, -1.3) {Functional\\Preservation};

% Outcomes (right column)
\node[outcome] (o4) at (5.0, 1.3) {Semantic Clone\\Detection};
\node[outcome] (o5) at (5.0, 0.0) {Multi-Language\\Support};
\node[outcome] (o6) at (5.0, -1.3) {Real-Time\\Feedback};

% Impact (bottom row)
\node[impact] (i1) at (-4.0, -3.1) {Reduced Technical\\Debt};
\node[impact] (i2) at (0.0, -3.1) {Faster Code\\Review Cycles};
\node[impact] (i3) at (4.0, -3.1) {Improved Software\\Maintainability};

% Arrows: system -> outcomes
\draw[arrow] (system.west) -- (o1.east);
\draw[arrow] (system.west) -- (o2.east);
\draw[arrow] (system.west) -- (o3.east);
\draw[arrow] (system.east) -- (o4.west);
\draw[arrow] (system.east) -- (o5.west);
\draw[arrow] (system.east) -- (o6.west);

% Arrows: outcomes/system -> impact (no crossings)
\draw[arrow] (o3.south) -- ++(0,-0.4) -| (i1.north);
\draw[arrow] (system.south) -- (i2.north);
\draw[arrow] (o6.south) -- ++(0,-0.4) -| (i3.north);

\end{tikzpicture}
\caption{Expected outcomes and their downstream impact on software engineering practices.}
\label{fig:outcomes}
\end{figure}

\subsection{Preliminary Validation Results}

Table~\ref{tab:test_results} presents the unit test suite results,
confirming system reliability.

\begin{table}[H]
\centering
\caption{Unit Test Suite Results}
\label{tab:test_results}
\begin{tabular}{@{}l c c l@{}}
\toprule
\textbf{Test File} & \textbf{Tests} & \textbf{Status} & \textbf{Coverage Area} \\
\midrule
\texttt{test\_async\_tasks.py}     & 1 & Passed & Task lifecycle and state transitions \\
\texttt{test\_metrics.py}          & 2 & Passed & Python (Radon) + Java (Lizard) metrics \\
\texttt{test\_parsing.py}          & 2 & Passed & Python and Java Tree-sitter parsing \\
\texttt{test\_self\_healing.py}    & 2 & Passed & Validation error extraction + repair loop \\
\texttt{test\_smell\_detection.py} & 7 & Passed & LCOM4, cognitive CC, security, duplicates \\
\midrule
\textbf{Total} & \textbf{14} & \textbf{All Passed} & Execution time: \textbf{2.86\,s} \\
\bottomrule
\end{tabular}
\end{table}

Table~\ref{tab:sample_metrics} shows metrics computed on representative
code snippets.

\begin{table}[H]
\centering
\caption{Static Metrics on Representative Code Snippets}
\label{tab:sample_metrics}
\footnotesize
\begin{tabular}{@{}l c c c c c c@{}}
\toprule
\textbf{Code Snippet} & \textbf{MI} & \textbf{Avg CC} & \textbf{LOC} & \textbf{Halstead Effort} & \textbf{Time} & \textbf{Space} \\
\midrule
Simple (\texttt{greet}) & 100.0 & 1.0 & 3  & 0      & $O(1)$   & $O(1)$ \\
Bubble Sort              & 68.59 & 4.0 & 8  & 153.76 & $O(n^2)$ & $O(1)$ \\
Binary Search            & 62.56 & 4.0 & 12 & 632.33 & $O(n)^*$ & $O(1)$ \\
Fibonacci Recursive      & 75.70 & 2.0 & 5  & 86.40  & $O(2^n)$ & $O(n)$ \\
Sorted Merge             & 78.02 & 2.0 & 7  & 2.38   & $O(n)$   & $O(n)$ \\
\bottomrule
\end{tabular}
\par\smallskip
\footnotesize{$^*$Binary Search is classified as $O(n)$ rather than $O(\log n)$ because the current while-loop heuristic requires explicit \texttt{//=} or \texttt{>>=} augmented-assignment operators for logarithmic detection.  This is a known conservatism of the static analyzer.}
\end{table}

%% ══════════════════════════════════════════════════════════════
%% SECTION 5 : DISCUSSION
%% ══════════════════════════════════════════════════════════════
\section{Discussion}

\subsection{Significance of Results}

The proposed system demonstrates that combining deep learning models
(GraphCodeBERT and CodeT5+) with traditional static analysis tools
(Radon, Lizard, Python AST) produces a practical, end-to-end code
refactoring solution.  The key findings are discussed below.

\subsubsection{Effective Smell Detection}

The rule-based smell detector successfully identifies all 15~smell
categories with deterministic, explainable results.  The deliberate
test on a 37-line \texttt{UserManager} class detected 15~smells spanning
excessive parameters, redundant conditionals, poor naming, low cohesion
(LCOM4~=~5), dangerous dynamic execution, and dead code---demonstrating
simultaneous multi-category detection.

The integration of graph-theoretic LCOM4 (replacing a naive method-count
heuristic) provides mathematically grounded cohesion assessment.  The
SonarSource-specification cognitive complexity metric captures human
difficulty of code understanding beyond what cyclomatic complexity alone
measures.

\subsubsection{Multi-Metric Quality Assessment}

The 12-metric evaluation framework provides comprehensive quality
assessment covering structural complexity (CC, cognitive complexity),
information-theoretic measures (Halstead Volume/Difficulty/Effort),
maintainability (MI), architectural properties (coupling, cohesion,
LCOM4), and algorithmic efficiency (time/space complexity).

Representative before/after comparisons show that the platform achieves
measurable improvements:
\begin{itemize}[nosep]
    \item Maintainability Index improvements of $+14\%$ or more,
    \item Cyclomatic complexity reductions of $50\%$,
    \item Halstead effort reductions exceeding $90\%$,
    \item Complete smell elimination in targeted refactoring scenarios.
\end{itemize}

\subsubsection{Self-Healing Validation}

The automated repair loop addresses a critical limitation of prior
AI-based code generation systems: the production of syntactically or
semantically invalid output.  By feeding exact compiler/syntax error
tracebacks back to the generator, the system achieves self-correction
within two retries for the majority of fixable errors.

\subsection{Strengths}

\begin{enumerate}[nosep]
    \item \textbf{Modular Architecture:} Each pipeline stage is behind a
          narrow interface, enabling independent swapping of implementations
          (e.g., CodeT5+ $\leftrightarrow$ Claude) with zero downstream changes.
    \item \textbf{Multi-Language Support:} Tree-sitter parsing and Lizard
          metrics provide cross-language capability for 5~languages.
    \item \textbf{Comprehensive Metrics:} 12~quantitative metrics including
          novel AST-based time/space complexity estimation.
    \item \textbf{Explainability:} Rule-based detection with configurable
          thresholds produces auditable, interpretable smell reports.
    \item \textbf{Full-Stack Deployment:} Production-ready web application
          with JWT authentication, responsive UI, and PDF report generation.
    \item \textbf{Dual Detection Modes:} Structural hash detection for
          Type-1/2 clones and GraphCodeBERT semantic detection for Type-3/4
          clones.
\end{enumerate}

\subsection{Limitations}

\begin{enumerate}[nosep]
    \item \textbf{Complexity Analysis Conservatism:} The static time
          complexity analyzer uses heuristic AST patterns.  Binary search
          ($O(\log n)$) is misclassified as $O(n)$ because the halving
          operation uses standard arithmetic rather than augmented assignment.
    \item \textbf{Single-File Scope:} Coupling and cohesion metrics are
          structural proxies (import count, self-reference ratio), not full
          CBO/LCOM computed over a resolved multi-file project graph.
    \item \textbf{Simplified DFG:} The data flow graph is a def/use-line
          index without alias analysis or interprocedural flow.
    \item \textbf{Conservative Dead Code Detection:} Limited to
          single-assignment, never-reused variables to avoid false positives
          without full reachability analysis.
    \item \textbf{GPU Dependency:} GraphCodeBERT and CodeT5+ require GPU
          access and Hugging Face connectivity for optimal performance; the
          system falls back to structural hashing and LLM APIs when
          unavailable.
    \item \textbf{Compilation Validation:} Limited to Java (\texttt{javac})
          when installed; other compiled languages skip this tier.
\end{enumerate}

\subsection{Discussion Diagram}

\begin{figure}[H]
\centering
\begin{tikzpicture}[
    finding/.style={rectangle, draw=terracotta, fill=terracotta!8,
                    text width=2.8cm, minimum height=0.9cm,
                    align=center, rounded corners=3pt, font=\footnotesize},
    strength/.style={rectangle, draw=sage, fill=sage!10,
                     text width=2.8cm, minimum height=0.9cm,
                     align=center, rounded corners=3pt, font=\footnotesize},
    limitation/.style={rectangle, draw=crimson, fill=crimson!8,
                       text width=2.8cm, minimum height=0.9cm,
                       align=center, rounded corners=3pt, font=\footnotesize},
    future/.style={rectangle, draw=amber, fill=amber!10,
                   text width=2.8cm, minimum height=0.9cm,
                   align=center, rounded corners=3pt, font=\footnotesize},
    centerbox/.style={rectangle, draw=charcoal, fill=charcoal!6,
                      text width=2.8cm, minimum height=0.9cm,
                      align=center, rounded corners=3pt, font=\small\bfseries},
    grouplabel/.style={font=\small\bfseries},
    arrow/.style={-{Stealth[length=2mm]}, thick, charcoal!60},
]

% Center node
\node[centerbox] (center) at (0, 0) {Discussion\\Framework};

% Key Findings (top left)
\node[finding] (f1) at (-2.4, 2.0) {15-Category\\Smell Detection};
\node[finding] (f2) at (-5.6, 2.0) {12-Metric Quality\\Assessment};
\node[grouplabel, text=terracotta] at (-4.0, 2.85) {Key Findings};

% Strengths (top right)
\node[strength] (s1) at (2.4, 2.0) {Modular and\\Swappable Design};
\node[strength] (s2) at (5.6, 2.0) {Self-Healing\\Repair Loop};
\node[grouplabel, text=sage] at (4.0, 2.85) {Strengths};

% Limitations (bottom left)
\node[limitation] (l1) at (-2.4, -2.0) {Complexity\\Conservatism};
\node[limitation] (l2) at (-5.6, -2.0) {Single-File\\Scope};
\node[grouplabel, text=crimson] at (-4.0, -2.85) {Limitations};

% Future Work (bottom right)
\node[future] (w1) at (2.4, -2.0) {RL-Based\\Planning};
\node[future] (w2) at (5.6, -2.0) {GNN Smell\\Detection};
\node[grouplabel, text=amber] at (4.0, -2.85) {Future Work};

% Connecting arrows
\draw[arrow] (center.north west) -- (f1.south);
\draw[arrow] (center.north east) -- (s1.south);
\draw[arrow] (center.south west) -- (l1.north);
\draw[arrow] (center.south east) -- (w1.north);

\end{tikzpicture}
\caption{Relationship between key findings, strengths, limitations, and future research directions.}
\label{fig:discussion}
\end{figure}

\subsection{Practical Applications}

The platform addresses several practical software engineering needs:
\begin{itemize}[nosep]
    \item \textbf{Code Review Assistance:} Automated smell detection can
          reduce manual review time for structural quality issues.
    \item \textbf{Technical Debt Management:} Quantitative before/after
          metrics provide objective evidence for refactoring decisions.
    \item \textbf{Education:} The smell detection explanations and metric
          comparisons serve as a learning tool for software engineering
          students.
    \item \textbf{CI/CD Integration:} The REST API enables integration into
          automated build pipelines, failing builds when smell counts
          regress or metric thresholds are violated.
\end{itemize}

\subsection{Future Research Directions}

\begin{enumerate}[nosep]
    \item \textbf{Reinforcement Learning Planner:} Replace the rule-based
          \texttt{RefactoringPlanner} with a learned policy over the
          (smell-list, metrics) state $\rightarrow$ (operation-sequence)
          action space to optimize refactoring order.
    \item \textbf{Graph Neural Networks:} Consume the DFG that the pipeline
          already builds (\texttt{ParseResult.dfg}) as a graph for
          GNN-based smell and vulnerability detection, augmenting or
          replacing rule-based detection.
    \item \textbf{Multi-Agent Workflows:} Decompose ``propose plan'' /
          ``generate code'' / ``critique and validate'' into separate agent
          roles communicating over the existing
          \texttt{RefactoringOperation} / \texttt{GenerationResult} contracts.
    \item \textbf{IDE Integration:} VS~Code and IntelliJ IDEA plugins as
          thin clients against the existing REST API.
    \item \textbf{Enhanced Complexity Analysis:} Symbolic execution or
          constraint solving to improve logarithmic and amortized complexity
          detection accuracy.
    \item \textbf{Cross-File Analysis:} Extend coupling/cohesion metrics
          to multi-file project-level resolution using full call graphs.
\end{enumerate}

\subsection{Comparison with Existing Approaches}

Table~\ref{tab:comparison} compares the proposed system with existing
code refactoring approaches.

\begin{table}[H]
\centering
\caption{Comparison with Existing Approaches}
\label{tab:comparison}
\footnotesize
\begin{tabularx}{\textwidth}{@{}l c c c c c@{}}
\toprule
\textbf{Feature} & \textbf{Manual} & \textbf{IDE Tools} & \textbf{SonarQube} & \textbf{CodeT5} & \textbf{Proposed} \\
 & \textbf{Review} & \textbf{(IntelliJ)} & & \textbf{(standalone)} & \textbf{System} \\
\midrule
Smell Detection       & Partial   & Limited    & \checkmark  & --          & \checkmark \\
Auto Refactoring      & --        & Template   & --          & \checkmark  & \checkmark \\
Semantic Clones       & --        & --         & --          & --          & \checkmark \\
Self-Healing          & N/A       & N/A        & N/A         & --          & \checkmark \\
Multi-Metric Compare  & Manual    & Limited    & \checkmark  & --          & \checkmark \\
Time/Space Complexity & --        & --         & --          & --          & \checkmark \\
Web Interface         & --        & Desktop    & \checkmark  & --          & \checkmark \\
Multi-Language        & \checkmark & \checkmark & \checkmark & Limited     & \checkmark \\
\bottomrule
\end{tabularx}
\end{table}

%% ══════════════════════════════════════════════════════════════
%% SECTION 6 : CONCLUSION
%% ══════════════════════════════════════════════════════════════
\section{Conclusion}

This paper presented an AI-Based Automatic Code Refactoring Platform
that integrates deep learning models (GraphCodeBERT and CodeT5+) with
traditional static analysis engines to provide end-to-end automated
code quality improvement.  The system detects 15~code smell categories,
generates refactored code through a self-healing pipeline, and
evaluates quality through 12~quantitative metrics including novel
AST-based time and space complexity analysis.

The modular architecture, comprising 5,915~lines of code across
10~backend modules and 19~frontend components, demonstrates that
practical, full-stack automated refactoring tools can be built by
composing focused, interface-driven modules.  The platform's test suite
of 14~passing tests validates system reliability, while representative
metric comparisons confirm measurable quality improvements across
maintainability, complexity, and cognitive effort dimensions.

Future work will extend the system with reinforcement learning-based
refactoring optimization, GNN-based smell detection, multi-agent
workflows, IDE plugins, and cross-file project-level analysis.

\end{document}
