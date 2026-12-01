import React from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const CAPABILITIES = [
  {
    tag: "01 / PARSING",
    title: "Multi-Language AST & DFG",
    desc: "Parses Python, Java, C++, JavaScript, and TypeScript via Tree-sitter into concrete syntax trees and def/use data-flow summaries, with automatic regex fallback.",
  },
  {
    tag: "02 / SMELL DETECTION",
    title: "15 Structural & Security Rules",
    desc: "Detects long methods, large classes, LCOM4 low cohesion, cognitive complexity, redundant conditionals, semantic clones, hardcoded secrets, and unsafe SQL.",
  },
  {
    tag: "03 / SELF-HEALING AI",
    title: "Validated Code Generation",
    desc: "Plans priority-ordered refactors for CodeT5+ or LLM backends, then verifies output via AST syntax, javac, and pytest—auto-repairing failures up to 2 retries.",
  },
  {
    tag: "04 / EVALUATION",
    title: "12 Metrics & Complexity",
    desc: "Compares Maintainability Index, Cyclomatic Complexity, Halstead effort, LCOM4, and asymptotic Time & Space complexity side-by-side with exportable PDF reports.",
  },
];

const PIPELINE_STAGES = [
  { step: "01", name: "Parse", detail: "Tree-sitter CST/AST & DFG extraction" },
  { step: "02", name: "Analyze", detail: "GraphCodeBERT embeddings & 15 smell rules" },
  { step: "03", name: "Plan", detail: "Priority-ordered refactoring operations" },
  { step: "04", name: "Context", detail: "Semantic retrieval for style consistency" },
  { step: "05", name: "Generate", detail: "CodeT5+ / Claude / Gemini / OpenRouter" },
  { step: "06", name: "Validate", detail: "AST syntax, javac build & pytest suite" },
  { step: "07", name: "Self-Heal", detail: "Traceback-guided repair loop (max 2x)" },
  { step: "08", name: "Compare", detail: "Side-by-side diff, metrics & PDF audit" },
];

export default function Home() {
  const { user } = useAuth();

  return (
    <div className="home-page">
      {!user && (
        <header className="home-public-nav">
          <Link to="/" className="navbar-brand">
            <svg width="24" height="24" viewBox="0 0 40 40" fill="none">
              <polygon
                points="20,4 36,32 4,32"
                stroke="#C25E34"
                strokeWidth="2.5"
                fill="rgba(194,94,52,0.15)"
                strokeLinejoin="round"
              />
              <circle cx="20" cy="22" r="3" fill="#C25E34" />
            </svg>
            <span>Refactro</span>
          </Link>
          <div className="home-public-actions">
            <Link to="/login" className="btn btn-ghost">
              Sign in
            </Link>
            <Link to="/register" className="btn btn-primary">
              Get Started
            </Link>
          </div>
        </header>
      )}

      <section className="home-hero">
        <div className="home-hero-copy">
          <div className="home-eyebrow">
            AI-Based Automatic Code Refactoring Platform
          </div>
          <h1 className="home-title">
            Detect code smells.
            <br />
            Refactor with AI.
            <br />
            <span>Prove every improvement.</span>
          </h1>
          <p className="home-subtitle">
            A full-stack software engineering workbench powered by{" "}
            <strong>GraphCodeBERT</strong> and <strong>CodeT5+</strong>{" "}
            alongside Radon, Lizard, and Tree-sitter. Upload source files,
            uncover structural and security smells, run self-healing
            refactorings, and inspect before/after quality metrics side by side.
          </p>
          <div className="home-cta-row">
            {user ? (
              <>
                <Link to="/dashboard" className="btn btn-primary">
                  Open Dashboard
                </Link>
                <Link to="/upload" className="btn btn-ghost">
                  Upload Source File
                </Link>
              </>
            ) : (
              <>
                <Link to="/register" className="btn btn-primary">
                  Create Free Account
                </Link>
                <Link to="/login" className="btn btn-ghost">
                  Sign in to Workspace
                </Link>
              </>
            )}
          </div>
          <div className="home-lang-strip">
            <span className="muted small">Supported languages:</span>
            <span className="lang-pill">Python</span>
            <span className="lang-pill">Java</span>
            <span className="lang-pill">C++</span>
            <span className="lang-pill">JavaScript</span>
            <span className="lang-pill">TypeScript</span>
          </div>
        </div>

        <aside className="home-preview-card" aria-label="Sample refactoring output">
          <div className="home-preview-header">
            <span className="mono small">user_manager.py — Refactor Preview</span>
            <span className="badge badge-pass">Validation Passed</span>
          </div>
          <div className="home-preview-metrics">
            <div className="home-metric-box">
              <span className="home-metric-label">Maintainability</span>
              <span className="home-metric-val">
                69.7 <span className="muted">→</span>{" "}
                <strong className="text-add">79.7</strong>
              </span>
            </div>
            <div className="home-metric-box">
              <span className="home-metric-label">Cyclomatic CC</span>
              <span className="home-metric-val">
                4.0 <span className="muted">→</span>{" "}
                <strong className="text-add">2.0</strong>
              </span>
            </div>
            <div className="home-metric-box">
              <span className="home-metric-label">Time / Space</span>
              <span className="home-metric-val mono">
                O(n²) <span className="muted">→</span>{" "}
                <strong className="text-add">O(1)</strong>
              </span>
            </div>
          </div>
          <div className="home-preview-code">
            <div className="home-code-line rem">
              <span>-</span>
              <code>if marks &gt;= 40: print("Pass")  # repeated 3x</code>
            </div>
            <div className="home-code-line add">
              <span>+</span>
              <code>if marks &gt;= 40:</code>
            </div>
            <div className="home-code-line add">
              <span>+</span>
              <code>    print("Pass — Eligible for next semester")</code>
            </div>
          </div>
          <div className="home-preview-footer">
            <span className="badge badge-smell">redundant_conditional resolved</span>
            <span className="muted small mono">Smell reduction: 100%</span>
          </div>
        </aside>
      </section>

      <section className="home-section">
        <div className="home-section-head">
          <h2>Core Capabilities</h2>
          <p className="muted">
            Deterministic static analysis paired with deep-learning semantic
            understanding and automated verification.
          </p>
        </div>
        <div className="home-features-grid">
          {CAPABILITIES.map((cap) => (
            <article key={cap.tag} className="home-feature-card">
              <span className="home-feature-tag mono">{cap.tag}</span>
              <h3>{cap.title}</h3>
              <p className="muted">{cap.desc}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="home-section">
        <div className="home-section-head">
          <h2>8-Stage Refactoring Pipeline</h2>
          <p className="muted">
            Streamed in real time via WebSockets from initial AST parsing to
            verified metric comparison.
          </p>
        </div>
        <div className="home-pipeline-grid">
          {PIPELINE_STAGES.map((stage) => (
            <div key={stage.step} className="home-stage-card">
              <span className="home-stage-num mono">{stage.step}</span>
              <div>
                <h4>{stage.name}</h4>
                <p className="muted small">{stage.detail}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <footer className="home-footer">
        <div className="home-stack-list mono small muted">
          FastAPI · React 18 · Tree-sitter · GraphCodeBERT · CodeT5+ · Radon &amp;
          Lizard · ReportLab PDF
        </div>
        <div className="home-footer-cta">
          <Link to={user ? "/dashboard" : "/register"} className="btn btn-primary">
            {user ? "Go to Dashboard" : "Start Refactoring"}
          </Link>
        </div>
      </footer>
    </div>
  );
}
