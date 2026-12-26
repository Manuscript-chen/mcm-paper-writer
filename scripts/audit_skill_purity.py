"""Zero-Exemption Purity, Template-Coverage, Script-Source, and API-Integrity Auditor for mcm-paper-writer.

Scans SKILL.md, all references/**/*.md, all templates (.tex/.cls/.sty/.typ/.bst/.csl/.yaml/.yml),
and all scripts/*.py with ZERO skip-row hacks:
  1. Zero CJK character pollution in English skill body (YAML frontmatter trigger keywords exempt)
  2. Zero Tier-1 AI cliches, hype buzzwords, or informal contractions anywhere in Skill Markdown
     (banned lexical lists belong strictly in scripts/audit_mcm_paper.py, never in Skill Markdown)
  3. Zero hardcoded contest-year digits, single-paper proper nouns, or local private paths
     inside rule/section/track docs, templates, and scripts/*.py source code
     (only validation-record.md, observation-notes.md, sample-registry.md, and LICENSE log corpus years)
  4. Suspicious threshold tolerance / broad alphabet exemption scan across all scripts/*.py
     (matches parent academic-writing-skill-builder auditor strength)
  5. Zero broken relative markdown links
  6. 100% API-to-Docs consistency: every documented toolkit function exists in scripts/*.py
  7. Lean doc-length guard (<= 160 lines for SKILL.md, <= 155 lines for reference docs)
  8. Python syntax compilation check on all scripts/*.py
"""

import os
import pathlib
import py_compile
import re
import sys

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_EXTS = {".tex", ".cls", ".sty", ".typ", ".bst", ".csl", ".yaml", ".yml"}

BANNED_PROSE = re.compile(
    r"\b("
    r"delve\w*|underscor\w*|bolster\w*|foster\w*|harness\w*|spearhead\w*|garner\w*|"
    r"unveil\w*|unravel\w*|illuminat\w*|elucidat\w*|catalyz\w*|elevat(?:e|es|ing)|"
    r"streamlin(?:e|es|ing)|orchestrat\w*|redefin\w*|transcend\w*|"
    r"pivotal|paramount|seamless\w*|meticulous\w*|intricate|nuanced|multifaceted|"
    r"holistic|burgeoning|unprecedented|ever-evolving|groundbreaking|cutting-edge|"
    r"transformative|profound\w*|remarkable|remarkably|formidable|indispensable|"
    r"tapestry|cornerstone|linchpin|myriad|plethora|endeavor\w*|testament|hallmark|bedrock|"
    r"game-?changer|revolutionary|mind-?blowing|jaw-?dropping|supercharge|unleash|rockstar|silver\s+bullet|magic\s+wand"
    r")\b",
    re.I,
)
CONTRACTIONS = re.compile(
    r"\b(don't|doesn't|didn't|won't|can't|isn't|aren't|it's|we're|you'll|that's)\b",
    re.I,
)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
RE_YEAR = re.compile(r"(?<!\d)20[1-3]\d(?!\d)")
SINGLE_PAPER_NOUNS = re.compile(
    r"\b(Juneau|Baltimore|Great\s+Lakes|Jiuzhaigou|Lamprey|Wordle|Archard|Flanders|Colorado\s+River|"
    r"Sandcastle|Huskies|Sunshine\s+Company|Hook\s+Line|Fun\s+in\s+the\s+Sun|Mendenhall|Key\s+Bridge|"
    r"Wimbledon|Paris\s+Olympics|Moses-Saunders)\b",
    re.I,
)
PRIVATE_PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\Users\\|/Users/[A-Za-z0-9_.-]+/|/home/[A-Za-z0-9_.-]+/|\.agents[/\\]skills[/\\])",
    re.I,
)
RE_SUSPICIOUS_TOL = re.compile(
    r"(?:[<>]=?[^#\n]*?(?:-\s*0\.0\d+|\+\s*0\.0\d+)|"
    r"(?:min_|max_|floor|ceil|limit|threshold|grace|tol)[a-zA-Z0-9_]*\s*[-+]\s*0\.0\d+|"
    r"\b(?:ascii_" r"lowercase|ascii_" r"letters|abcdefghij" r"klmnopqrstuvwxyz)\b)"
)


def main() -> int:
    errors = []
    warnings = []
    md_files = []
    tpl_files = []
    py_files = []

    for root, _, files in os.walk(SKILL_ROOT):
        if any(part in {".git", "__pycache__", ".venv", "venv"} for part in pathlib.Path(root).parts):
            continue
        for fn in sorted(files):
            fp = os.path.join(root, fn)
            ext = os.path.splitext(fn)[1].lower()
            if ext == ".md":
                md_files.append(fp)
            elif ext in TEMPLATE_EXTS:
                tpl_files.append(fp)
            elif ext == ".py":
                py_files.append(fp)
                try:
                    py_compile.compile(fp, doraise=True)
                except py_compile.PyCompileError as exc:
                    errors.append(f"[PY_SYNTAX] {fn}: {exc}")

    # Collect all defined Python functions & methods in scripts/*.py
    defined_funcs = set()
    scripts_dir = os.path.join(SKILL_ROOT, "scripts")
    if os.path.isdir(scripts_dir):
        for fn in os.listdir(scripts_dir):
            if fn.endswith(".py"):
                src = open(os.path.join(scripts_dir, fn), encoding="utf-8").read()
                defined_funcs.update(re.findall(r"(?m)^\s*def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", src))

    # Audit ALL template files for year or private-path leakage
    for tp in tpl_files:
        rel = os.path.relpath(tp, SKILL_ROOT)
        for idx, line in enumerate(pathlib.Path(tp).read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if RE_YEAR.search(line):
                errors.append(f"[TEMPLATE_YEAR] {rel}:{idx} -> {line.strip()}")
            if PRIVATE_PATH_RE.search(line):
                errors.append(f"[TEMPLATE_PRIVATE_PATH] {rel}:{idx} -> {line.strip()}")

    # Audit ALL Python scripts source text for years, private paths, and suspicious tolerances/exemptions
    for py in py_files:
        rel = os.path.relpath(py, SKILL_ROOT)
        lines = pathlib.Path(py).read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, line in enumerate(lines, 1):
            if RE_YEAR.search(line):
                errors.append(f"[SCRIPT_YEAR] {rel}:{idx} -> {line.strip()}")
            if PRIVATE_PATH_RE.search(line):
                errors.append(f"[SCRIPT_PRIVATE_PATH] {rel}:{idx} -> {line.strip()}")
            if RE_SUSPICIOUS_TOL.search(line):
                warnings.append(f"[EXEMPTION_REVIEW] {rel}:{idx} suspicious tolerance/alphabet exemption -> {line.strip()}")

    for fp in md_files:
        rel = os.path.relpath(fp, SKILL_ROOT)
        text = pathlib.Path(fp).read_text(encoding="utf-8")
        lines = text.splitlines()
        base_name = os.path.basename(fp)
        is_year_exempt = base_name in {"validation-record.md", "observation-notes.md", "sample-registry.md", "LICENSE"}

        # 1. Verify every documented toolkit function call exists in scripts/*.py
        for fm in re.finditer(r"`((?:build|plot|export|render|audit|apply|save|place|label|fetch|frame|add|lonlat|hatch|geodesic|draw)_[a-zA-Z0-9_]+)\(\)`", text):
            fn_name = fm.group(1)
            if fn_name not in defined_funcs:
                errors.append(f"Documented script function `{fn_name}()` in {rel} not found in scripts/*.py")

        # 1b. Zero stale year-pinned skill/template name residue outside factual logs
        if not is_year_exempt and re.search(r"mcm[-_](?:19|20)\d{2}[-_]paper", text, re.I):
            errors.append(f"Stale year-pinned skill/template name residue in {rel}")

        # 2. Strip YAML frontmatter ONLY for SKILL.md (frontmatter name/description)
        body = text
        if rel == "SKILL.md" and text.startswith("---"):
            parts = text.split("---", 2)
            if len(parts) == 3:
                body = parts[2]

        if CJK_RE.search(body):
            errors.append(f"CJK character pollution in English skill body: {rel}")

        # 3. Zero-exemption banned AI-ese / hype / contraction check across ALL Skill prose
        bz = BANNED_PROSE.findall(body)
        if bz:
            errors.append(f"Banned AI-ese or hype vocabulary in {rel}: {sorted(set(bz))[:6]}")

        ct = CONTRACTIONS.findall(body)
        if ct:
            errors.append(f"Informal contractions in {rel}: {sorted(set(ct))[:5]}")

        # 4. Zero year, single-paper proper-noun, or private-path leakage outside factual observation/validation logs
        if PRIVATE_PATH_RE.search(body):
            errors.append(f"Private local path leaked into {rel}")
        if not is_year_exempt:
            yrs = RE_YEAR.findall(body)
            if yrs:
                errors.append(f"Specific year residual in general rule file {rel}: {sorted(set(yrs))[:6]}")
            sp = SINGLE_PAPER_NOUNS.findall(body)
            if sp:
                errors.append(f"Single-paper proper noun residual in general rule file {rel}: {sorted(set(sp))[:6]}")

        # 5. Relative markdown link check
        for lm in re.finditer(r"\[[^\]]+\]\((\./|\.\./)([^)#]+)\)", text):
            target = os.path.normpath(os.path.join(os.path.dirname(fp), lm.group(1) + lm.group(2)))
            if not os.path.exists(target):
                errors.append(f"Broken link in {rel}: {lm.group(1) + lm.group(2)}")

        # 6. Lean length guard (<= 160 lines SKILL.md, <= 155 lines references)
        limit = 160 if rel == "SKILL.md" else 155
        if len(lines) > limit:
            warnings.append(f"{rel} has {len(lines)} lines (> {limit} line lean target)")

    print(
        f"[SKILL PURITY AUDIT] Checked {len(md_files)} markdown files, {len(tpl_files)} template(s), "
        f"and {len(py_files)} Python scripts."
    )
    for w in warnings:
        print(f"  [WARN] {w}")
    for e in errors:
        print(f"  [FAIL] {e}")
    if errors:
        print(f"[RESULT] FAILED ({len(errors)} errors)")
        return 1
    print(f"[RESULT] PASSED with 0 errors ({len(warnings)} warnings).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
