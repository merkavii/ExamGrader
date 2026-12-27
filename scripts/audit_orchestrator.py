# * ==============================================================================
# *                    Exam Grader Audit Orchestrator
# * ==============================================================================
# ? اجرای موازی و تکرارپذیر ممیزی‌های Security، SEO، Load Speed، Quality و A11y/RTL
# ? بدون نیاز به دانلود ابزارهای سنگین. خروجی: Markdown (فارسی) + JSON ساختاریافته.
#
# Usage:
#   python scripts/audit_orchestrator.py
#   python scripts/audit_orchestrator.py --with-tests --with-build --strict
#   python scripts/audit_orchestrator.py --out-dir reports --url http://127.0.0.1:8000

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import gzip
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Callable
from urllib.error import URLError
from urllib.request import urlopen

SEVERITY_PENALTY: dict[str, int] = {
    "critical": 22,
    "high": 12,
    "medium": 6,
    "low": 2,
    "info": 0,
}
SEVERITY_ORDER: dict[str, int] = {
    "critical": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
    "info": 4,
}
CATEGORY_WEIGHTS: dict[str, float] = {
    "security": 0.30,
    "speed": 0.25,
    "quality": 0.20,
    "seo": 0.15,
    "a11y_rtl": 0.10,
}
CATEGORY_LABELS_FA: dict[str, str] = {
    "security": "امنیت (Security)",
    "seo": "سئو (SEO)",
    "speed": "سرعت و عملکرد (Load Speed)",
    "quality": "کیفیت کد و تست (Quality)",
    "a11y_rtl": "دسترسی‌پذیری و RTL (A11y/RTL)",
}
SEVERITY_LABELS_FA: dict[str, str] = {
    "critical": "بحرانی",
    "high": "بالا",
    "medium": "متوسط",
    "low": "پایین",
    "info": "اطلاع",
}

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "exports",
    ".venv",
    "venv",
}


@dataclass
class Finding:
    category: str
    severity: str  # critical | high | medium | low | info
    rule_id: str
    title: str
    detail: str
    recommendation: str
    file: str | None = None
    line: int | None = None


@dataclass
class CategoryReport:
    category: str
    label: str
    score: int
    findings: list[Finding] = field(default_factory=list)
    metrics: dict[str, object] = field(default_factory=dict)
    duration_ms: int = 0


def _score_from_findings(findings: list[Finding]) -> int:
    penalty = sum(SEVERITY_PENALTY.get(f.severity, 0) for f in findings)
    return max(0, min(100, 100 - penalty))


def _grade_letter(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 55:
        return "D"
    return "F"


def _iter_source_files(root: Path, suffixes: tuple[str, ...]) -> list[Path]:
    files: list[Path] = []
    if not root.exists():
        return files
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def _rel(path: Path, repo_root: Path) -> str:
    try:
        return str(path.relative_to(repo_root)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _read_text_safe(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


class _HeadHTMLInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.html_attrs: dict[str, str] = {}
        self.meta_tags: list[dict[str, str]] = []
        self.link_tags: list[dict[str, str]] = []
        self.in_title = False
        self.title = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "html":
            self.html_attrs = attr_map
        elif t == "meta":
            self.meta_tags.append(attr_map)
        elif t == "link":
            self.link_tags.append(attr_map)
        elif t == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data.strip()


# * ==============================================================================
# *                           1. Security Auditor
# * ==============================================================================

_DANGEROUS_PY_PATTERNS: list[tuple[str, str, str, re.Pattern[str]]] = [
    ("SEC-PY-EVAL", "high", "استفاده از eval/exec", re.compile(r"\b(?:eval|exec)\s*\(")),
    ("SEC-PY-PICKLE", "high", "استفاده از pickle.loads ناامن", re.compile(r"\bpickle\.loads?\s*\(")),
    ("SEC-PY-SHELL", "high", "اجرای subprocess با shell=True", re.compile(r"shell\s*=\s*True")),
    ("SEC-PY-VERIFY", "high", "غیرفعال‌سازی بررسی SSL (verify=False)", re.compile(r"verify\s*=\s*False")),
]
_DANGEROUS_TS_PATTERNS: list[tuple[str, str, str, re.Pattern[str]]] = [
    ("SEC-XSS-DANGEROUS", "high", "استفاده از dangerouslySetInnerHTML", re.compile(r"dangerouslySetInnerHTML")),
    ("SEC-XSS-INNERHTML", "high", "انتساب مستقیم innerHTML", re.compile(r"\.innerHTML\s*=")),
    ("SEC-JS-EVAL", "high", "استفاده از eval/new Function", re.compile(r"\b(?:eval\s*\(|new\s+Function\s*\()")),
]
_SECRET_RE = re.compile(
    r"""(?i)(?:api[_-]?key|secret[_-]?key|password|token)\s*[:=]\s*["']([A-Za-z0-9_\-/+=]{20,})["']"""
)


def audit_security(repo_root: Path, **_: object) -> CategoryReport:
    started = time.perf_counter()
    findings: list[Finding] = []
    metrics: dict[str, object] = {}

    # 1. Check .gitignore hygiene
    gitignore = _read_text_safe(repo_root / ".gitignore")
    for pattern, label in [
        (".env", "فایل .env"),
        (".auth_secret", "فایل .auth_secret"),
        (".db", "فایل‌های دیتابیس SQLite"),
    ]:
        if pattern not in gitignore:
            findings.append(
                Finding(
                    category="security",
                    severity="high",
                    rule_id="SEC-GITIGNORE",
                    title=f"{label} در .gitignore لیست نشده است",
                    detail=f"الگوی `{pattern}` در `.gitignore` دیده نشد.",
                    recommendation=f"الگوی مناسب برای {label} را به `.gitignore` اضافه کنید.",
                    file=".gitignore",
                )
            )

    # 2. Check security headers & middleware in app/main.py
    main_py = _read_text_safe(repo_root / "app" / "main.py")
    if main_py:
        for hdr, desc in [
            ("X-Content-Type-Options", "جلوگیری از MIME sniffing"),
            ("X-Frame-Options", "جلوگیری از Clickjacking"),
            ("Content-Security-Policy", "محدودسازی منابع و کاهش ریسک XSS"),
            ("Referrer-Policy", "کنترل نشت آدرس مبدا"),
            ("Strict-Transport-Security", "اجبار HTTPS در محیط واقعی (HSTS)"),
        ]:
            if hdr.lower() not in main_py.lower():
                findings.append(
                    Finding(
                        category="security",
                        severity="medium" if hdr != "Strict-Transport-Security" else "low",
                        rule_id=f"SEC-HDR-{hdr.upper().replace('-', '_')}",
                        title=f"هدر امنیتی {hdr} تنظیم نشده است",
                        detail=f"در `app/main.py` اثری از تنظیم `{hdr}` ({desc}) پیدا نشد.",
                        recommendation=f"یک Middleware سبک برای افزودن هدر `{hdr}` به پاسخ‌ها اضافه کنید.",
                        file="app/main.py",
                    )
                )
        if "GZipMiddleware" not in main_py:
            metrics["gzip_configured"] = False
        else:
            metrics["gzip_configured"] = True

    # 3. Check auth hardening markers
    settings_py = _read_text_safe(repo_root / "config" / "settings.py")
    if re.search(r'cors_allowed_origins[^=\n]*=\s*\[\s*["\']\*["\']\s*\]', settings_py):
        findings.append(
            Finding(
                category="security",
                severity="high",
                rule_id="SEC-CORS-WILDCARD",
                title="CORS پیش‌فرض روی * تنظیم شده است",
                detail="اجازه به همه originها ریسک امنیتی دارد.",
                recommendation="لیست دامنه‌های مجاز را صریحاً محدود کنید.",
                file="config/settings.py",
            )
        )

    # 4. Scan Python & TS/TSX files for dangerous patterns and hardcoded secrets
    py_files = [
        f
        for f in _iter_source_files(repo_root, (".py",))
        if not _rel(f, repo_root).startswith("tests/")
        and _rel(f, repo_root) != "scripts/audit_orchestrator.py"
    ]
    ts_files = _iter_source_files(repo_root / "frontend" / "src", (".ts", ".tsx", ".js", ".jsx"))
    metrics["scanned_py_files"] = len(py_files)
    metrics["scanned_ts_files"] = len(ts_files)

    for path in py_files:
        text = _read_text_safe(path)
        for lineno, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            for rule_id, sev, title, pat in _DANGEROUS_PY_PATTERNS:
                if pat.search(line):
                    findings.append(
                        Finding(
                            category="security",
                            severity=sev,
                            rule_id=rule_id,
                            title=title,
                            detail=f"الگوی حساس در خط {lineno}: `{stripped[:100]}`",
                            recommendation="از جایگزین امن‌تر و بدون اجرای کد/دستور پویا استفاده کنید.",
                            file=_rel(path, repo_root),
                            line=lineno,
                        )
                    )
            if _SECRET_RE.search(line) and "example" not in line.lower() and "your_" not in line.lower():
                findings.append(
                    Finding(
                        category="security",
                        severity="critical",
                        rule_id="SEC-HARDCODED-SECRET",
                        title="احتمال وجود کلید/رمز هاردکدشده در کد",
                        detail=f"در خط {lineno} رشته‌ای شبیه کلید امنیتی دیده شد (مقدار پنهان شد).",
                        recommendation="مقدار حساس را به متغیر محیطی منتقل کنید و کلید قبلی را تغییر دهید.",
                        file=_rel(path, repo_root),
                        line=lineno,
                    )
                )

    for path in ts_files:
        text = _read_text_safe(path)
        for lineno, line in enumerate(text.splitlines(), start=1):
            for rule_id, sev, title, pat in _DANGEROUS_TS_PATTERNS:
                if pat.search(line):
                    findings.append(
                        Finding(
                            category="security",
                            severity=sev,
                            rule_id=rule_id,
                            title=title,
                            detail=f"در خط {lineno}: `{line.strip()[:100]}`",
                            recommendation="متن را با کامپوننت‌های امن React رندر یا با DOMPurify پاک‌سازی کنید.",
                            file=_rel(path, repo_root),
                            line=lineno,
                        )
                    )

    # 5. CSV formula injection check
    grading_py = _read_text_safe(repo_root / "app" / "routers" / "grading.py")
    has_csv_sanitization = (
        "_sanitize_csv_cell" in grading_py
        or 'startswith(("=", "+", "-", "@"' in grading_py
        or 'in ("=", "+", "-", "@"' in grading_py
    )
    if "csv.writer" in grading_py and not has_csv_sanitization:
        findings.append(
            Finding(
                category="security",
                severity="low",
                rule_id="SEC-CSV-INJECTION",
                title="احتمال CSV Formula Injection در خروجی اکسل/CSV",
                detail="نام دانش‌آموز یا فیلدهای متنی قبل از نوشتن در CSV از نظر شروع با `= + - @` پاک‌سازی نمی‌شوند.",
                recommendation="اگر مقدار متنی با `=`, `+`, `-`, `@` شروع شد، قبلش یک `'` اضافه کنید.",
                file="app/routers/grading.py",
            )
        )

    # 6. Check auth token storage in frontend
    auth_hits = [
        _rel(p, repo_root)
        for p in ts_files
        if "localStorage" in _read_text_safe(p) and "token" in _read_text_safe(p).lower()
    ]
    if auth_hits:
        findings.append(
            Finding(
                category="security",
                severity="medium",
                rule_id="SEC-TOKEN-LOCALSTORAGE",
                title="ذخیره توکن احراز هویت در localStorage",
                detail=f"توکن در `{auth_hits[0]}` داخل `localStorage` نگهداری می‌شود (آسیب‌پذیر در برابر XSS).",
                recommendation="در نسخه Production از کوکی `HttpOnly; Secure; SameSite=Lax` همراه با CSP استفاده کنید.",
                file=auth_hits[0],
            )
        )

    # 7. Check unauthenticated CSV/file/upload protections marker
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return CategoryReport(
        category="security",
        label=CATEGORY_LABELS_FA["security"],
        score=_score_from_findings(findings),
        findings=findings,
        metrics=metrics,
        duration_ms=elapsed_ms,
    )


# * ==============================================================================
# *                              2. SEO Auditor
# * ==============================================================================


def audit_seo(repo_root: Path, **_: object) -> CategoryReport:
    started = time.perf_counter()
    findings: list[Finding] = []
    metrics: dict[str, object] = {}

    index_path = repo_root / "frontend" / "index.html"
    public_dir = repo_root / "frontend" / "public"
    if not index_path.exists():
        findings.append(
            Finding(
                category="seo",
                severity="critical",
                rule_id="SEO-NO-INDEX",
                title="فایل frontend/index.html یافت نشد",
                detail="ساختار پایه HTML فرانت‌اند پیدا نشد.",
                recommendation="وجود `frontend/index.html` را بررسی کنید.",
                file="frontend/index.html",
            )
        )
        return CategoryReport(
            category="seo",
            label=CATEGORY_LABELS_FA["seo"],
            score=0,
            findings=findings,
            metrics=metrics,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    inspector = _HeadHTMLInspector()
    inspector.feed(_read_text_safe(index_path))

    metrics["title"] = inspector.title
    metrics["lang"] = inspector.html_attrs.get("lang", "")
    metrics["dir"] = inspector.html_attrs.get("dir", "")

    if not inspector.title:
        findings.append(
            Finding(
                category="seo",
                severity="high",
                rule_id="SEO-NO-TITLE",
                title="تگ <title> خالی یا مفقود است",
                detail="صفحه بدون عنوان در نتایج جست‌وجو نمایش داده می‌شود.",
                recommendation="یک `<title>` واضح و توصیفی فارسی قرار دهید.",
                file="frontend/index.html",
            )
        )

    meta_names = {m.get("name", "").lower(): m.get("content", "") for m in inspector.meta_tags}
    meta_props = {m.get("property", "").lower(): m.get("content", "") for m in inspector.meta_tags}
    link_rels = {l.get("rel", "").lower() for l in inspector.link_tags}

    if not meta_names.get("description"):
        findings.append(
            Finding(
                category="seo",
                severity="high",
                rule_id="SEO-NO-DESCRIPTION",
                title="تگ <meta name='description'> تعریف نشده است",
                detail="موتورهای جست‌وجو و پیش‌نمایش لینک توضیح مشخصی ندارند.",
                recommendation="یک `meta description` بین ۱۲۰ تا ۱۶۰ کاراکتر اضافه کنید.",
                file="frontend/index.html",
            )
        )

    if not meta_names.get("viewport"):
        findings.append(
            Finding(
                category="seo",
                severity="high",
                rule_id="SEO-NO-VIEWPORT",
                title="تگ viewport مفقود است",
                detail="برای سازگاری موبایل و امتیاز SEO حیاتی است.",
                recommendation="`<meta name='viewport' content='width=device-width, initial-scale=1.0' />` را اضافه کنید.",
                file="frontend/index.html",
            )
        )

    missing_og = [k for k in ("og:title", "og:description", "og:type") if not meta_props.get(k)]
    if missing_og:
        findings.append(
            Finding(
                category="seo",
                severity="medium",
                rule_id="SEO-NO-OG",
                title="تگ‌های Open Graph کامل نیستند",
                detail=f"تگ‌های مفقود: {', '.join(missing_og)}",
                recommendation="تگ‌های `og:title`، `og:description`، `og:type` و `og:image` را اضافه کنید.",
                file="frontend/index.html",
            )
        )

    if "canonical" not in link_rels:
        findings.append(
            Finding(
                category="seo",
                severity="low",
                rule_id="SEO-NO-CANONICAL",
                title="لینک canonical تعریف نشده است",
                detail="در نسخه آنلاین، canonical از ایندکس شدن URLهای تکراری جلوگیری می‌کند.",
                recommendation="پس از اتصال دامنه، `<link rel='canonical' href='...' />` اضافه کنید.",
                file="frontend/index.html",
            )
        )

    if not (public_dir / "robots.txt").exists():
        findings.append(
            Finding(
                category="seo",
                severity="medium",
                rule_id="SEO-NO-ROBOTS",
                title="فایل robots.txt وجود ندارد",
                detail="مسیرهای خصوصی پنل معلم و دانش‌آموز برای ربات‌ها مشخص نشده‌اند.",
                recommendation="فایل `frontend/public/robots.txt` را بسازید و مسیرهای خصوصی را Disallow کنید.",
                file="frontend/public/robots.txt",
            )
        )

    if not (public_dir / "sitemap.xml").exists():
        findings.append(
            Finding(
                category="seo",
                severity="low",
                rule_id="SEO-NO-SITEMAP",
                title="فایل sitemap.xml وجود ندارد",
                detail="برای صفحات عمومی (صفحه معرفی/ورود) نقشه سایت وجود ندارد.",
                recommendation="پس از ساخت صفحه Landing عمومی، `sitemap.xml` اضافه کنید.",
                file="frontend/public/sitemap.xml",
            )
        )

    # Check dynamic document.title updates across pages, hooks, or App.tsx
    page_files = _iter_source_files(repo_root / "frontend" / "src" / "pages", (".tsx", ".ts"))
    hook_files = _iter_source_files(repo_root / "frontend" / "src" / "hooks", (".tsx", ".ts"))
    app_tsx_text = _read_text_safe(repo_root / "frontend" / "src" / "App.tsx")
    title_updates = sum(1 for p in page_files if "document.title" in _read_text_safe(p))
    has_central_title_hook = (
        any("document.title" in _read_text_safe(p) for p in hook_files)
        or "document.title" in app_tsx_text
        or "RouteTitleSync" in app_tsx_text
    )
    metrics["pages_count"] = len(page_files)
    metrics["pages_updating_title"] = title_updates
    metrics["has_central_title_hook"] = has_central_title_hook
    if page_files and title_updates == 0 and not has_central_title_hook:
        findings.append(
            Finding(
                category="seo",
                severity="medium",
                rule_id="SEO-STATIC-TITLE",
                title="عنوان صفحه (document.title) در مسیرهای مختلف تغییر نمی‌کند",
                detail="همه صفحات SPA با یک `<title>` ثابت نمایش داده می‌شوند.",
                recommendation="یک هوک کوچک `usePageTitle` بسازید تا عنوان تب و تاریخچه مرورگر در هر صفحه دقیق باشد.",
                file="frontend/src/App.tsx",
            )
        )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return CategoryReport(
        category="seo",
        label=CATEGORY_LABELS_FA["seo"],
        score=_score_from_findings(findings),
        findings=findings,
        metrics=metrics,
        duration_ms=elapsed_ms,
    )


# * ==============================================================================
# *                        3. Load Speed & Performance
# * ==============================================================================


def audit_speed(
    repo_root: Path,
    server_url: str | None = None,
    **_: object,
) -> CategoryReport:
    started = time.perf_counter()
    findings: list[Finding] = []
    metrics: dict[str, object] = {}

    # 1. Inspect built assets in frontend/dist/assets
    assets_dir = repo_root / "frontend" / "dist" / "assets"
    if assets_dir.exists():
        js_files = sorted(assets_dir.glob("*.js"))
        css_files = sorted(assets_dir.glob("*.css"))
        total_js = sum(p.stat().st_size for p in js_files)
        total_css = sum(p.stat().st_size for p in css_files)
        largest_js = max(js_files, key=lambda p: p.stat().st_size, default=None)
        largest_js_bytes = largest_js.stat().st_size if largest_js else 0
        largest_js_gzip = (
            len(gzip.compress(largest_js.read_bytes())) if largest_js else 0
        )

        metrics["dist_js_count"] = len(js_files)
        metrics["dist_js_kb"] = round(total_js / 1024, 1)
        metrics["dist_css_kb"] = round(total_css / 1024, 1)
        metrics["largest_js_kb"] = round(largest_js_bytes / 1024, 1)
        metrics["largest_js_gzip_kb"] = round(largest_js_gzip / 1024, 1)

        if largest_js_bytes > 500 * 1024:
            findings.append(
                Finding(
                    category="speed",
                    severity="high",
                    rule_id="SPD-LARGE-BUNDLE",
                    title=f"باندل اصلی JavaScript بسیار بزرگ است ({round(largest_js_bytes / 1024, 1)} KB)",
                    detail=f"فایل `{largest_js.name if largest_js else ''}` حجم فشرده‌نشده بالای ۵۰۰KB دارد (gzip: {round(largest_js_gzip / 1024, 1)} KB).",
                    recommendation="با `React.lazy` + `Suspense` صفحات را Split کنید و `manualChunks` را در `vite.config.ts` برای Recharts/Radix تنظیم کنید.",
                    file="frontend/src/App.tsx",
                )
            )
    else:
        findings.append(
            Finding(
                category="speed",
                severity="info",
                rule_id="SPD-NO-DIST",
                title="پوشه frontend/dist برای اندازه‌گیری حجم باندل موجود نیست",
                detail="برای سنجش دقیق حجم JS/CSS خروجی را با `--with-build` یا `npm run build` بسازید.",
                recommendation="اسکریپت را با `--with-build` اجرا کنید.",
            )
        )

    # 2. Check React.lazy code splitting
    app_tsx = _read_text_safe(repo_root / "frontend" / "src" / "App.tsx")
    has_lazy = "React.lazy" in app_tsx or "lazy(" in app_tsx
    metrics["uses_code_splitting"] = has_lazy
    if app_tsx and not has_lazy:
        findings.append(
            Finding(
                category="speed",
                severity="high",
                rule_id="SPD-NO-LAZY-ROUTES",
                title="مسیریابی فرانت‌اند فاقد Code Splitting است",
                detail="همه ۲۳ صفحه برنامه در بارگذاری اولیه با هم دانلود می‌شوند.",
                recommendation="صفحات را با `React.lazy(() => import(...))` و `<Suspense>` بارگذاری تنبل کنید.",
                file="frontend/src/App.tsx",
            )
        )

    # 3. Check external Google Fonts dependency
    index_html = _read_text_safe(repo_root / "frontend" / "index.html")
    if "fonts.googleapis.com" in index_html:
        findings.append(
            Finding(
                category="speed",
                severity="medium",
                rule_id="SPD-EXTERNAL-FONT",
                title="بارگذاری فونت از CDN خارجی (fonts.googleapis.com)",
                detail="روی اینترنت ایران ممکن است باعث تاخیر Render-blocking یا لود نشدن فونت وزیرمتن شود.",
                recommendation="فونت `Vazirmatn` (نسخه `woff2`) را در پروژه self-host کنید.",
                file="frontend/index.html",
            )
        )

    # 4. Check FastAPI GZip compression
    main_py = _read_text_safe(repo_root / "app" / "main.py")
    if main_py and "GZipMiddleware" not in main_py:
        findings.append(
            Finding(
                category="speed",
                severity="medium",
                rule_id="SPD-NO-GZIP",
                title="فشرده‌سازی پاسخ‌ها (GZipMiddleware) در FastAPI فعال نیست",
                detail="پاسخ‌های JSON بزرگ (لیست نتایج/سؤالات/تصاویر) بدون فشرده‌سازی ارسال می‌شوند.",
                recommendation="`app.add_middleware(GZipMiddleware, minimum_size=1024)` را اضافه کنید.",
                file="app/main.py",
            )
        )

    # 5. Check polling intervals in frontend
    src_files = _iter_source_files(repo_root / "frontend" / "src", (".ts", ".tsx"))
    fast_polls: list[str] = []
    for path in src_files:
        text = _read_text_safe(path)
        for match in re.finditer(r"refetchInterval\s*:\s*(\d+)", text):
            if int(match.group(1)) <= 15000:
                fast_polls.append(f"{_rel(path, repo_root)} ({match.group(1)}ms)")
    metrics["fast_polling_hooks"] = fast_polls
    if fast_polls:
        findings.append(
            Finding(
                category="speed",
                severity="low",
                rule_id="SPD-FAST-POLLING",
                title="Polling کوتاه‌مدت در فرانت‌اند دیده شد",
                detail="موارد: " + "، ".join(fast_polls[:5]),
                recommendation="بازه Polling را روی `30000ms+` یا فقط هنگام فعال بودن تب (`refetchIntervalInBackground: false`) بگذارید.",
            )
        )

    # 6. Optional live API latency probe
    if server_url:
        health_url = f"{server_url.rstrip('/')}/health"
        try:
            t0 = time.perf_counter()
            with urlopen(health_url, timeout=3) as resp:  # noqa: S310
                _ = resp.read()
                code = resp.status
            latency_ms = int((time.perf_counter() - t0) * 1000)
            metrics["health_status"] = code
            metrics["health_latency_ms"] = latency_ms
            if latency_ms > 300:
                findings.append(
                    Finding(
                        category="speed",
                        severity="medium",
                        rule_id="SPD-SLOW-HEALTH",
                        title=f"زمان پاسخ /health بالا است ({latency_ms}ms)",
                        detail="اندپوینت سلامت باید بسیار سریع (زیر ۱۰۰ms) پاسخ دهد.",
                        recommendation="مصرف CPU یا اتصالات مسدودکننده هنگام درخواست را بررسی کنید.",
                    )
                )
        except (URLError, OSError) as err:
            metrics["health_error"] = str(err)[:120]

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return CategoryReport(
        category="speed",
        label=CATEGORY_LABELS_FA["speed"],
        score=_score_from_findings(findings),
        findings=findings,
        metrics=metrics,
        duration_ms=elapsed_ms,
    )


# * ==============================================================================
# *                     4. Code Quality & Reliability
# * ==============================================================================


def audit_quality(
    repo_root: Path,
    with_tests: bool = False,
    **_: object,
) -> CategoryReport:
    started = time.perf_counter()
    findings: list[Finding] = []
    metrics: dict[str, object] = {}

    # 1. Check bare except blocks in backend
    py_files = [
        f
        for f in _iter_source_files(repo_root, (".py",))
        if not _rel(f, repo_root).startswith("tests/")
    ]
    bare_excepts = 0
    for path in py_files:
        text = _read_text_safe(path)
        for lineno, line in enumerate(text.splitlines(), start=1):
            if re.match(r"^\s*except\s*:", line):
                bare_excepts += 1
                findings.append(
                    Finding(
                        category="quality",
                        severity="medium",
                        rule_id="QUAL-BARE-EXCEPT",
                        title="استفاده از except: بدون نوع خطا",
                        detail=f"خط {lineno} همه خطاها حتی KeyboardInterrupt را می‌گیرد.",
                        recommendation="نوع خطا را صریح مشخص کنید (مثلاً `except ValueError:`).",
                        file=_rel(path, repo_root),
                        line=lineno,
                    )
                )
    metrics["bare_except_count"] = bare_excepts

    # 2. Check Dockerfile / CI workflow existence
    if not (repo_root / "Dockerfile").exists():
        findings.append(
            Finding(
                category="quality",
                severity="medium",
                rule_id="QUAL-NO-DOCKER",
                title="فایل Dockerfile وجود ندارد",
                detail="راه‌اندازی تکرارپذیر و Deploy استاندارد بدون Docker دشوارتر است.",
                recommendation="یک `Dockerfile` و `docker-compose.yml` برای Backend + Frontend + Postgres بسازید.",
                file="Dockerfile",
            )
        )
    if not (repo_root / ".github" / "workflows").exists():
        findings.append(
            Finding(
                category="quality",
                severity="low",
                rule_id="QUAL-NO-CI",
                title="پایپلاین CI (GitHub Actions) تنظیم نشده است",
                detail="تست‌ها و build فرانت‌اند موقع push به‌صورت خودکار اجرا نمی‌شوند.",
                recommendation="یک workflow سبک برای اجرای `pytest`، `eslint`، `vite build` و همین ارکستریتور اضافه کنید.",
                file=".github/workflows",
            )
        )

    # 3. Check frontend test runner presence
    pkg_json = _read_text_safe(repo_root / "frontend" / "package.json")
    if pkg_json and "vitest" not in pkg_json and "playwright" not in pkg_json and "jest" not in pkg_json:
        findings.append(
            Finding(
                category="quality",
                severity="medium",
                rule_id="QUAL-NO-FE-TESTS",
                title="تست خودکار فرانت‌اند (Vitest/Playwright) پیکربندی نشده است",
                detail="در `frontend/package.json` فقط `lint` و `build` وجود دارد.",
                recommendation="حداقل برای جریان‌های بحرانی (ورود، آزمون، ثبت کارنامه) تست Vitest یا Playwright اضافه کنید.",
                file="frontend/package.json",
            )
        )

    # 4. Optional pytest execution
    if with_tests:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/", "-q", "--tb=no"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        metrics["pytest_exit_code"] = proc.returncode
        last_line = (proc.stdout.strip().splitlines() or [""])[-1]
        metrics["pytest_summary"] = last_line
        if proc.returncode != 0:
            findings.append(
                Finding(
                    category="quality",
                    severity="critical",
                    rule_id="QUAL-PYTEST-FAILED",
                    title="برخی تست‌های بک‌اند شکست خوردند",
                    detail=f"خلاصه pytest: `{last_line}`",
                    recommendation="با اجرای `python -m pytest tests/ --tb=short` خطاها را برطرف کنید.",
                )
            )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return CategoryReport(
        category="quality",
        label=CATEGORY_LABELS_FA["quality"],
        score=_score_from_findings(findings),
        findings=findings,
        metrics=metrics,
        duration_ms=elapsed_ms,
    )


# * ==============================================================================
# *                     5. Accessibility & Persian RTL
# * ==============================================================================


def audit_a11y_rtl(repo_root: Path, **_: object) -> CategoryReport:
    started = time.perf_counter()
    findings: list[Finding] = []
    metrics: dict[str, object] = {}

    index_path = repo_root / "frontend" / "index.html"
    inspector = _HeadHTMLInspector()
    if index_path.exists():
        inspector.feed(_read_text_safe(index_path))
    if inspector.html_attrs.get("lang", "").lower() != "fa":
        findings.append(
            Finding(
                category="a11y_rtl",
                severity="high",
                rule_id="A11Y-LANG",
                title="صفت lang='fa' روی <html> تنظیم نشده است",
                detail="صفحه‌خوان‌ها زبان محتوا را درست تشخیص نمی‌دهند.",
                recommendation="`<html lang='fa' dir='rtl'>` را تنظیم کنید.",
                file="frontend/index.html",
            )
        )
    if inspector.html_attrs.get("dir", "").lower() != "rtl":
        findings.append(
            Finding(
                category="a11y_rtl",
                severity="high",
                rule_id="A11Y-DIR",
                title="صفت dir='rtl' روی <html> تنظیم نشده است",
                detail="چیدمان راست‌به‌چپ فارسی به‌درستی اعمال نمی‌شود.",
                recommendation="`<html lang='fa' dir='rtl'>` را تنظیم کنید.",
                file="frontend/index.html",
            )
        )

    tsx_files = _iter_source_files(repo_root / "frontend" / "src", (".tsx",))
    imgs_without_alt = 0
    physical_dir_classes = 0
    img_re = re.compile(r"<img\b(?![^>]*\balt=)[^>]*>", re.IGNORECASE)
    phys_re = re.compile(r"\b(?:ml|mr|pl|pr)-\d+\b|\btext-left\b|\btext-right\b")

    for path in tsx_files:
        text = _read_text_safe(path)
        missing_alt_hits = img_re.findall(text)
        if missing_alt_hits:
            imgs_without_alt += len(missing_alt_hits)
            findings.append(
                Finding(
                    category="a11y_rtl",
                    severity="medium",
                    rule_id="A11Y-IMG-ALT",
                    title=f"{len(missing_alt_hits)} تصویر بدون صفت alt در یک فایل",
                    detail="تصاویر بدون `alt` برای صفحه‌خوان‌ها و SEO نامشخص هستند.",
                    recommendation="برای تصاویر معنادار `alt` توصیفی و برای تزئینی `alt=''` قرار دهید.",
                    file=_rel(path, repo_root),
                )
            )
        physical_dir_classes += len(phys_re.findall(text))

    metrics["imgs_without_alt"] = imgs_without_alt
    metrics["physical_direction_class_hits"] = physical_dir_classes
    if physical_dir_classes > 25:
        findings.append(
            Finding(
                category="a11y_rtl",
                severity="low",
                rule_id="RTL-PHYSICAL-CLASSES",
                title=f"{physical_dir_classes} کلاس جهت فیزیکی (ml-/mr-/pl-/pr-/text-left/right) دیده شد",
                detail="استفاده زیاد از کلاس‌های فیزیکی به‌جای منطقی (`ms-`/`me-`/`ps-`/`pe-`/`text-start`) می‌تواند در RTL/دوزبانه خطای چیدمان بسازد.",
                recommendation="تدریجاً کلاس‌های فیزیکی را با معادل منطقی Tailwind جایگزین کنید.",
                file="frontend/src",
            )
        )

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return CategoryReport(
        category="a11y_rtl",
        label=CATEGORY_LABELS_FA["a11y_rtl"],
        score=_score_from_findings(findings),
        findings=findings,
        metrics=metrics,
        duration_ms=elapsed_ms,
    )


# * ==============================================================================
# *                     Orchestrator & Report Renderers
# * ==============================================================================


def run_audit(
    repo_root: Path,
    *,
    with_tests: bool = False,
    with_build: bool = False,
    server_url: str | None = None,
) -> dict[str, object]:
    if with_build:
        subprocess.run(
            ["npm", "run", "build"],
            cwd=repo_root / "frontend",
            capture_output=True,
            text=True,
            shell=(sys.platform == "win32"),
            check=False,
        )

    auditors: list[Callable[..., CategoryReport]] = [
        audit_security,
        audit_seo,
        audit_speed,
        audit_quality,
        audit_a11y_rtl,
    ]
    reports_by_key: dict[str, CategoryReport] = {}
    with ThreadPoolExecutor(max_workers=len(auditors)) as pool:
        futures = {
            pool.submit(
                fn,
                repo_root,
                with_tests=with_tests,
                server_url=server_url,
            ): fn.__name__
            for fn in auditors
        }
        for future in as_completed(futures):
            report = future.result()
            reports_by_key[report.category] = report

    ordered = [reports_by_key[k] for k in CATEGORY_WEIGHTS if k in reports_by_key]
    overall_score = round(
        sum(r.score * CATEGORY_WEIGHTS[r.category] for r in ordered)
    )
    all_findings = sorted(
        (f for r in ordered for f in r.findings),
        key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), f.category, f.rule_id),
    )

    counts = {sev: 0 for sev in ("critical", "high", "medium", "low", "info")}
    for finding in all_findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "overall_score": overall_score,
        "overall_grade": _grade_letter(overall_score),
        "severity_counts": counts,
        "categories": [asdict(r) for r in ordered],
        "findings": [asdict(f) for f in all_findings],
    }


def render_markdown(payload: dict[str, object]) -> str:
    lines: list[str] = [
        "# گزارش ارکستریتور ممیزی Exam Grader",
        "",
        f"- **تاریخ اجرا (UTC):** `{payload['generated_at']}`",
        f"- **امتیاز کل:** **{payload['overall_score']} / 100** (رتبه `{payload['overall_grade']}`)",
        "",
        "## امتیاز بخش‌ها",
        "",
        "| حوزه | امتیاز | تعداد یافته | زمان (ms) |",
        "| --- | :---: | :---: | :---: |",
    ]
    for cat in payload["categories"]:  # type: ignore[union-attr]
        lines.append(
            f"| {cat['label']} | **{cat['score']}/100** | {len(cat['findings'])} | {cat['duration_ms']} |"
        )

    counts = payload["severity_counts"]
    lines.extend(
        [
            "",
            "## خلاصه شدت مشکلات",
            "",
            f"- بحرانی: **{counts['critical']}** | بالا: **{counts['high']}** | متوسط: **{counts['medium']}** | پایین: **{counts['low']}** | اطلاع: **{counts['info']}**",  # type: ignore[index]
            "",
            "## فهرست اولویت‌بندی‌شده یافته‌ها",
            "",
        ]
    )

    findings = payload["findings"]
    if not findings:
        lines.append("هیچ موردی یافت نشد.")
    else:
        for idx, f in enumerate(findings, start=1):  # type: ignore[arg-type]
            sev = SEVERITY_LABELS_FA.get(f["severity"], f["severity"])
            loc = ""
            if f.get("file"):
                loc = f" (`{f['file']}{':' + str(f['line']) if f.get('line') else ''}`)"
            lines.append(f"{idx}. **[{sev}] {f['title']}**{loc}")
            lines.append(f"   - توضیح: {f['detail']}")
            lines.append(f"   - راهکار: {f['recommendation']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exam Grader Audit Orchestrator")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--out-dir", default="reports")
    parser.add_argument("--with-tests", action="store_true", help="Run pytest as part of quality audit")
    parser.add_argument("--with-build", action="store_true", help="Run frontend build before speed audit")
    parser.add_argument("--url", default=None, help="Optional running API base URL to probe /health latency")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on critical findings or score < threshold")
    parser.add_argument("--min-score", type=int, default=70)
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = repo_root / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    payload = run_audit(
        repo_root,
        with_tests=args.with_tests,
        with_build=args.with_build,
        server_url=args.url,
    )
    json_path = out_dir / "audit_report.json"
    md_path = out_dir / "audit_report.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_markdown(payload), encoding="utf-8")

    print(f"Overall Score: {payload['overall_score']}/100 ({payload['overall_grade']})")
    print(f"JSON: {json_path}")
    print(f"Markdown: {md_path}")

    if args.strict:
        has_critical = payload["severity_counts"]["critical"] > 0  # type: ignore[index]
        below_min = payload["overall_score"] < args.min_score  # type: ignore[operator]
        if has_critical or below_min:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
