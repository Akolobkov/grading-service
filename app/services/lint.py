import asyncio
import logging
import os
import tempfile
import xml.etree.ElementTree as ET

from app.models import Submission
from app.lint.explanations import (
    LINT_EXPLANATIONS,
    DEFAULT_EXPLANATION,
    SEVERITY_WEIGHT,
    CATEGORY_WEIGHT,
    DEFAULT_CATEGORY_WEIGHT,
)

logger = logging.getLogger(__name__)

LINT_VERSION = "lint-v0.1-cppcheck"
MAX_LINT_SCORE = 10.0
WEIGHT_FOR_ZERO = 20.0


async def run_cppcheck(code: str, language: str) -> tuple[list[dict], list[str]]:
    """
    Запускает cppcheck на временном файле (stdin + --xml-version=2
    в cppcheck 2.17.1 не работает — пустой/битый XML).
    """
    if language != "cpp":
        return [], [f"unsupported_language:{language}"]

    # tmpfs: /tmp в контейнере — это overlay, но для короткого файла ок.
    # Если хочется быстрее — монтируйте tmpfs на /tmp в docker-compose.
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".cpp", delete=False, dir="/tmp", encoding="utf-8"
        ) as f:
            f.write(code)
            tmp_path = f.name

        try:
            proc = await asyncio.create_subprocess_exec(
                "cppcheck",
                "--enable=warning,style,performance,portability",
                "--xml",
                "--xml-version=2",
                "--std=c++17",
                tmp_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError:
            return [], ["cppcheck_not_installed"]

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=30.0
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return [], ["cppcheck_timeout"]

        # cppcheck: 0 = чисто, 1 = есть findings. Остальное — ошибка.
        if proc.returncode not in (0, 1):
            return [], [
                f"cppcheck_exit:{proc.returncode}:"
                f"{stderr[:500].decode('utf-8', 'replace')}"
            ]

        # Иногда cppcheck пишет в stderr, а XML — в stdout. Если stdout пуст,
        # попробуем stderr (бывает при --xml-version=2 в некоторых версиях).
        # cppcheck 2.17.1: прогресс ("Checking ...") -> stdout, XML -> stderr.
        # Берём тот поток, который начинается с '<' (после strip).
        if stderr.strip().startswith(b"<"):
            xml_bytes = stderr
        elif stdout.strip().startswith(b"<"):
            xml_bytes = stdout
        else:
            # fallback: обрезаем до первого '<' в любом из потоков
            for candidate in (stderr, stdout):
                idx = candidate.find(b"<")
                if idx != -1:
                    xml_bytes = candidate[idx:]
                    break
            else:
                return [], ["cppcheck_no_xml"]

        try:
            root = ET.fromstring(xml_bytes)
        except ET.ParseError as exc:
            return [], [f"cppcheck_parse:{exc}"]
        warnings: list[dict] = []
        errors: list[str] = []

        for err in root.iter("error"):
            rule_id = err.get("id", "unknown")
            severity = err.get("severity", "warning")
            msg = err.get("msg", "")

            line = None
            loc = err.find("location")
            if loc is not None:
                try:
                    line = int(loc.get("line", 0)) or None
                except (ValueError, TypeError):
                    line = None

            if severity == "error":
                norm_sev = "error"
            elif severity == "warning":
                norm_sev = "warning"
            else:
                norm_sev = "note"

            # syntaxError и т.п. — проблема инструмента, не студента
            if rule_id in (
                "syntaxError",
                "unknownMacro",
                "preprocessorErrorDirective",
            ):
                errors.append(f"{rule_id}: {msg}")
                continue

            warnings.append({
                "rule_id": rule_id,
                "severity": norm_sev,
                "line": line,
                "message": msg,
            })

        return warnings, errors

    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def score_lint(warnings: list[dict]) -> tuple[float, dict, list[dict]]:
    total_weight = 0.0
    by_sev: dict[str, int] = {"error": 0, "warning": 0, "note": 0}
    with_expl = 0
    detailed: list[dict] = []

    for w in warnings:
        sev_w = SEVERITY_WEIGHT.get(w["severity"], 1.0)
        cat_w = CATEGORY_WEIGHT.get(w["rule_id"], DEFAULT_CATEGORY_WEIGHT)
        total_weight += sev_w * cat_w

        by_sev[w["severity"]] = by_sev.get(w["severity"], 0) + 1

        expl = LINT_EXPLANATIONS.get(w["rule_id"])
        if expl:
            with_expl += 1
        else:
            expl = DEFAULT_EXPLANATION

        detailed.append({
            "rule_id": w["rule_id"],
            "severity": w["severity"],
            "line": w.get("line"),
            "message": w["message"],
            "explanation": expl["why"],
            "how_to_fix": expl["fix"],
            "has_detailed_explanation": w["rule_id"] in LINT_EXPLANATIONS,
        })

    score = MAX_LINT_SCORE * (1.0 - min(total_weight / WEIGHT_FOR_ZERO, 1.0))
    score = round(score, 2)

    summary = {
        "total": len(warnings),
        "by_severity": by_sev,
        "with_explanation": with_expl,
        "coverage": round(with_expl / len(warnings), 3) if warnings else 1.0,
        "total_weight": round(total_weight, 2),
    }
    return score, summary, detailed


async def grade_lint(db, submission: Submission) -> None:
    warnings, errors = await run_cppcheck(submission.code, submission.language)

    if errors and not warnings:
        # Инструмент не отработал — не врём скором
        submission.lint_score = None
        submission.lint_feedback = {
            "summary": None,
            "warnings": [],
            "errors": errors,
        }
        submission.lint_version = LINT_VERSION
        return

    score, summary, detailed = score_lint(warnings)
    submission.lint_score = score
    submission.lint_feedback = {
        "summary": summary,
        "warnings": detailed,
        "errors": errors,
    }
    submission.lint_version = LINT_VERSION