# * ==============================================================================
# *                    Unit Tests: Audit Orchestrator
# * ==============================================================================

import json
from pathlib import Path

from scripts.audit_orchestrator import (
    audit_a11y_rtl,
    audit_security,
    audit_seo,
    audit_speed,
    main,
    render_markdown,
    run_audit,
)


def _create_mini_repo(tmp_path: Path) -> Path:
    (tmp_path / ".gitignore").write_text(".env\n.auth_secret\n*.db\n", encoding="utf-8")
    (tmp_path / "app").mkdir(parents=True)
    (tmp_path / "app" / "main.py").write_text(
        """
from fastapi import FastAPI
app = FastAPI()
# X-Content-Type-Options X-Frame-Options Content-Security-Policy Referrer-Policy Strict-Transport-Security
# GZipMiddleware
""",
        encoding="utf-8",
    )
    (tmp_path / "config").mkdir(parents=True)
    (tmp_path / "config" / "settings.py").write_text(
        'cors_allowed_origins: list[str] = ["http://localhost:5173"]\n',
        encoding="utf-8",
    )
    (tmp_path / "frontend" / "public").mkdir(parents=True)
    (tmp_path / "frontend" / "public" / "robots.txt").write_text("User-agent: *\n", encoding="utf-8")
    (tmp_path / "frontend" / "public" / "sitemap.xml").write_text("<urlset/>\n", encoding="utf-8")
    (tmp_path / "frontend" / "src" / "pages").mkdir(parents=True)
    (tmp_path / "frontend" / "index.html").write_text(
        """<!doctype html>
<html lang="fa" dir="rtl">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta name="description" content="سامانه تصحیح هوشمند آزمون" />
    <meta property="og:title" content="Exam Grader" />
    <meta property="og:description" content="تصحیح آزمون" />
    <meta property="og:type" content="website" />
    <link rel="canonical" href="https://example.com/" />
    <title>Exam Grader</title>
  </head>
  <body><div id="root"></div></body>
</html>
""",
        encoding="utf-8",
    )
    (tmp_path / "frontend" / "src" / "App.tsx").write_text(
        "import React from 'react'; const P = React.lazy(() => import('./pages/Home'));\n",
        encoding="utf-8",
    )
    (tmp_path / "frontend" / "src" / "pages" / "Home.tsx").write_text(
        "export function Home(){ document.title='خانه'; return <img src='a.png' alt='لوگو' />; }\n",
        encoding="utf-8",
    )
    (tmp_path / "frontend" / "package.json").write_text('{"devDependencies":{"vitest":"1.0"}}', encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM python:3.12\n", encoding="utf-8")
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    return tmp_path


def test_clean_repo_scores_high(tmp_path: Path):
    repo = _create_mini_repo(tmp_path)
    payload = run_audit(repo)
    assert payload["overall_score"] >= 95
    assert payload["overall_grade"] == "A"
    md = render_markdown(payload)
    assert "گزارش ارکستریتور ممیزی Exam Grader" in md


def test_security_detects_secret_and_xss_and_missing_gitignore(tmp_path: Path):
    (tmp_path / "app").mkdir(parents=True)
    (tmp_path / "app" / "bad.py").write_text(
        'api_key = "SUPER_SECRET_HARDCODED_VALUE_1234567890"\nresult = eval("1+1")\n',
        encoding="utf-8",
    )
    (tmp_path / "frontend" / "src").mkdir(parents=True)
    (tmp_path / "frontend" / "src" / "Bad.tsx").write_text(
        "export const X = () => <div dangerouslySetInnerHTML={{__html:'x'}} />;\n",
        encoding="utf-8",
    )
    rep = audit_security(tmp_path)
    rule_ids = {f.rule_id for f in rep.findings}
    assert "SEC-GITIGNORE" in rule_ids
    assert "SEC-HARDCODED-SECRET" in rule_ids
    assert "SEC-PY-EVAL" in rule_ids
    assert "SEC-XSS-DANGEROUS" in rule_ids
    assert rep.score < 50


def test_seo_and_a11y_detect_missing_meta_and_alt(tmp_path: Path):
    (tmp_path / "frontend" / "src" / "pages").mkdir(parents=True)
    (tmp_path / "frontend" / "index.html").write_text(
        "<!doctype html><html><head><title></title></head><body></body></html>",
        encoding="utf-8",
    )
    (tmp_path / "frontend" / "src" / "pages" / "Bad.tsx").write_text(
        "export const P = () => <img src='x.png' />;\n",
        encoding="utf-8",
    )
    seo_rep = audit_seo(tmp_path)
    seo_rules = {f.rule_id for f in seo_rep.findings}
    assert "SEO-NO-TITLE" in seo_rules
    assert "SEO-NO-DESCRIPTION" in seo_rules
    assert "SEO-NO-ROBOTS" in seo_rules

    a11y_rep = audit_a11y_rtl(tmp_path)
    a11y_rules = {f.rule_id for f in a11y_rep.findings}
    assert "A11Y-LANG" in a11y_rules
    assert "A11Y-DIR" in a11y_rules
    assert "A11Y-IMG-ALT" in a11y_rules


def test_speed_detects_large_bundle_and_missing_lazy(tmp_path: Path):
    (tmp_path / "frontend" / "dist" / "assets").mkdir(parents=True)
    (tmp_path / "frontend" / "dist" / "assets" / "index-abc.js").write_bytes(b"a" * (600 * 1024))
    (tmp_path / "frontend" / "src").mkdir(parents=True)
    (tmp_path / "frontend" / "src" / "App.tsx").write_text("export const App = () => null;\n", encoding="utf-8")
    (tmp_path / "frontend" / "index.html").write_text(
        "<link href='https://fonts.googleapis.com/css2?family=Vazirmatn' />",
        encoding="utf-8",
    )
    rep = audit_speed(tmp_path)
    rules = {f.rule_id for f in rep.findings}
    assert "SPD-LARGE-BUNDLE" in rules
    assert "SPD-NO-LAZY-ROUTES" in rules
    assert "SPD-EXTERNAL-FONT" in rules


def test_cli_writes_reports_and_strict_mode(tmp_path: Path):
    out_dir = tmp_path / "out"
    code = main(["--repo-root", str(tmp_path), "--out-dir", str(out_dir), "--strict", "--min-score", "95"])
    assert code == 1
    assert (out_dir / "audit_report.json").exists()
    assert (out_dir / "audit_report.md").exists()
    data = json.loads((out_dir / "audit_report.json").read_text(encoding="utf-8"))
    assert "overall_score" in data
