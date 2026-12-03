"""
Запуск:
    docker compose run --rm migrate python scripts/smoke_functional_lint.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
SKIP = "\033[93mSKIP\033[0m"

results: list[tuple[str, str, str]] = []  # (name, status, detail)


def check(name: str, condition: bool, detail: str = "") -> None:
    status = PASS if condition else FAIL
    results.append((name, status, detail))
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))


def skip(name: str, detail: str = "") -> None:
    results.append((name, SKIP, detail))
    print(f"[{SKIP}] {name}" + (f" — {detail}" if detail else ""))


# ---------- 1. cppcheck ----------

def test_cppcheck_installed() -> None:
    import shutil
    import subprocess

    path = shutil.which("cppcheck")
    if not path:
        check("cppcheck installed", False, "not found in PATH")
        return
    try:
        out = subprocess.check_output(
            ["cppcheck", "--version"], stderr=subprocess.STDOUT, text=True
        ).strip()
        check("cppcheck installed", True, out)
    except Exception as exc:
        check("cppcheck installed", False, str(exc))


# ---------- 2. run_cppcheck + score_lint ----------

BAD_CODE = """#include <cstdlib>
int main() {
    int* p = (int*)malloc(sizeof(int) * 10);
    int x;
    return x;
}
"""

CLEAN_CODE = "int main() { return 0; }\n"


async def test_lint_bad_code() -> None:
    from app.services.lint import run_cppcheck, score_lint

    warnings, errors = await run_cppcheck(BAD_CODE, "cpp")
    check(
        "lint: bad code -> warnings >= 2",
        len(warnings) >= 2,
        f"warnings={len(warnings)}, errors={errors}",
    )
    check(
        "lint: bad code -> errors == []",
        errors == [],
        f"errors={errors}",
    )

    rule_ids = {w["rule_id"] for w in warnings}
    check(
        "lint: bad code contains memleak",
        "memleak" in rule_ids,
        f"rule_ids={sorted(rule_ids)}",
    )
    check(
        "lint: bad code contains uninitvar",
        "uninitvar" in rule_ids,
        f"rule_ids={sorted(rule_ids)}",
    )

    score, summary, detailed = score_lint(warnings)
    check(
        "lint: bad code score < 10",
        score < 10.0,
        f"score={score}, total_weight={summary.get('total_weight')}",
    )
    check(
        "lint: bad code summary.total == len(warnings)",
        summary["total"] == len(warnings),
        f"total={summary['total']}, len={len(warnings)}",
    )
    check(
        "lint: bad code has explanations",
        all(w.get("explanation") for w in detailed),
        "all detailed have explanation",
    )


async def test_lint_clean_code() -> None:
    from app.services.lint import run_cppcheck, score_lint

    warnings, errors = await run_cppcheck(CLEAN_CODE, "cpp")
    check(
        "lint: clean code -> errors == []",
        errors == [],
        f"errors={errors}",
    )
    score, summary, _ = score_lint(warnings)
    check(
        "lint: clean code score == 10",
        score == 10.0,
        f"score={score}, warnings={len(warnings)}",
    )


async def test_lint_unsupported_language() -> None:
    from app.services.lint import run_cppcheck

    warnings, errors = await run_cppcheck("print(1)", "python")
    check(
        "lint: unsupported language -> error",
        warnings == [] and any("unsupported_language" in e for e in errors),
        f"warnings={warnings}, errors={errors}",
    )


# ---------- 3. functional: чистые функции ----------

def test_aggregate() -> None:
    from app.services.functional import _aggregate

    m = [
        {"time_ms": 12.3, "memory_kb": 1024, "input_size": 7},
        {"time_ms": 15.1, "memory_kb": 1100, "input_size": 7},
    ]
    max_time, max_mem, input_size = _aggregate(m)
    check("functional: _aggregate max_time", max_time == 15.1, f"got {max_time}")
    check("functional: _aggregate max_mem", max_mem == 1100, f"got {max_mem}")
    check("functional: _aggregate input_size (same)", input_size == 7, f"got {input_size}")

    m2 = [
        {"time_ms": 10, "memory_kb": 1024, "input_size": 7},
        {"time_ms": 20, "memory_kb": 1024, "input_size": 10},
    ]
    _, _, input_size2 = _aggregate(m2)
    check(
        "functional: _aggregate input_size (different) -> None",
        input_size2 is None,
        f"got {input_size2}",
    )


def test_complexity_hint() -> None:
    from app.services.functional import _complexity_hint

    lin = [
        {"time_ms": 10, "input_size": 10},
        {"time_ms": 20, "input_size": 20},
        {"time_ms": 30, "input_size": 30},
    ]
    check("functional: _complexity_hint linear", _complexity_hint(lin) == "linear",
          f"got {_complexity_hint(lin)}")

    quad = [
        {"time_ms": 10, "input_size": 10},
        {"time_ms": 40, "input_size": 20},
        {"time_ms": 90, "input_size": 30},
    ]
    check("functional: _complexity_hint quadratic", _complexity_hint(quad) == "quadratic",
          f"got {_complexity_hint(quad)}")

    one = [{"time_ms": 10, "input_size": 10}]
    check("functional: _complexity_hint unknown (1 point)", _complexity_hint(one) == "unknown",
          f"got {_complexity_hint(one)}")


def test_score_from_thresholds() -> None:
    from app.services.functional import _score_from_thresholds

    check("functional: score at p50 == 10", _score_from_thresholds(10, 10, 20) == 10.0,
          f"got {_score_from_thresholds(10, 10, 20)}")
    check("functional: score at p90 == 0", _score_from_thresholds(20, 10, 20) == 0.0,
          f"got {_score_from_thresholds(20, 10, 20)}")
    check("functional: score below p50 == 10", _score_from_thresholds(5, 10, 20) == 10.0,
          f"got {_score_from_thresholds(5, 10, 20)}")
    check("functional: score above p90 == 0", _score_from_thresholds(25, 10, 20) == 0.0,
          f"got {_score_from_thresholds(25, 10, 20)}")
    mid = _score_from_thresholds(15, 10, 20)
    check("functional: score mid == 5", mid == 5.0, f"got {mid}")


# ---------- 4. E2E через API ----------

async def test_e2e_api(base_url: str) -> None:
    import httpx

    payload = {
        "student_external_id": "smoke_e2e",
        "task_external_id": "smoke_e2e",
        "group_external_id": "smoke",
        "language": "cpp",
        "code": BAD_CODE,
        "max_score": 10,
        "task_params": {"ntypes": 1, "size": 7, "weather": True, "temp": "low"},
        "measurements": [
            {"case_id": 1, "input_size": 7, "time_ms": 12.3, "memory_kb": 1024},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            r = await client.post(f"{base_url}/api/v1/submissions", json=payload)
            if r.status_code != 202:
                check("e2e: POST -> 202", False, f"status={r.status_code}, body={r.text[:200]}")
                return
            check("e2e: POST -> 202", True, f"id={r.json().get('submission_id')}")
            sid = r.json()["submission_id"]

            # ждём graded (до 10 секунд)
            for _ in range(20):
                await asyncio.sleep(0.5)
                g = await client.get(f"{base_url}/api/v1/submissions/{sid}")
                if g.status_code != 200:
                    continue
                data = g.json()
                if data.get("status") == "graded":
                    check("e2e: GET -> graded", True, "")
                    check(
                        "e2e: lint_score is not None",
                        data.get("lint_score") is not None,
                        f"lint_score={data.get('lint_score')}",
                    )
                    check(
                        "e2e: lint_feedback has warnings",
                        bool(data.get("lint_feedback", {}).get("warnings")),
                        f"total={data.get('lint_feedback', {}).get('summary', {}).get('total')}",
                    )
                    check(
                        "e2e: functional_metrics not None",
                        data.get("functional_metrics") is not None,
                        f"metrics={data.get('functional_metrics')}",
                    )
                    return
            check("e2e: GET -> graded", False, "timeout after 10s")
    except Exception as exc:
        skip("e2e: API", f"API unavailable: {exc}")


# ---------- 5. Сценарии «сломалось» ----------

async def test_failure_modes() -> None:
    """
    Проверяем, что при сбоях мы получаем понятные ошибки, а не молчаливый 10/0.
    """
    from app.services.functional import grade_functional
    from app.services.lint import grade_lint
    from app.models import Submission

    # 5.1: functional без measurements -> no_measurements
    s = Submission()
    s.id = 1
    s.measurements = None
    s.task_external_id = "x"
    s.task_size = 7
    try:
        await grade_functional(None, s)
        check(
            "failure: functional no_measurements -> functional_error",
            s.functional_error == "no_measurements",
            f"functional_error={s.functional_error}",
        )
        check(
            "failure: functional no_measurements -> score is None",
            s.functional_score is None,
            f"functional_score={s.functional_score}",
        )
    except Exception as exc:
        check("failure: functional no_measurements", False, f"raised {exc}")

    # 5.2: functional с битыми measurements -> invalid_measurements
    s2 = Submission()
    s2.id = 2
    s2.measurements = [{"wrong": "shape"}]
    s2.task_external_id = "x"
    s2.task_size = 7
    try:
        await grade_functional(None, s2)
        check(
            "failure: functional invalid_measurements -> functional_error",
            s2.functional_error == "invalid_measurements",
            f"functional_error={s2.functional_error}",
        )
    except Exception as exc:
        check("failure: functional invalid_measurements", False, f"raised {exc}")

    # 5.3: lint с unsupported language -> errors, не падение
    s3 = Submission()
    s3.id = 3
    s3.code = "print(1)"
    s3.language = "python"
    try:
        await grade_lint(None, s3)
        check(
            "failure: lint unsupported language -> errors, score None",
            s3.lint_score is None and s3.lint_feedback["errors"],
            f"score={s3.lint_score}, errors={s3.lint_feedback.get('errors')}",
        )
    except Exception as exc:
        check("failure: lint unsupported language", False, f"raised {exc}")


# ---------- main ----------

async def main() -> int:
    print("=" * 70)
    print("Smoke test: functional + lint scoring")
    print("=" * 70)

    print("\n[1] cppcheck")
    test_cppcheck_installed()

    print("\n[2] lint: run_cppcheck + score_lint")
    await test_lint_bad_code()
    await test_lint_clean_code()
    await test_lint_unsupported_language()

    print("\n[3] functional: чистые функции")
    test_aggregate()
    test_complexity_hint()
    test_score_from_thresholds()

    print("\n[4] E2E через API")
    base_url = os.environ.get("API_BASE_URL", "http://backend:8000")
    await test_e2e_api(base_url)

    print("\n[5] сценарии «сломалось»")
    await test_failure_modes()

    print("\n" + "=" * 70)
    failed = [r for r in results if r[1] == FAIL]
    skipped = [r for r in results if r[1] == SKIP]
    print(f"Итого: {len(results)} проверок, {len(failed)} FAIL, {len(skipped)} SKIP")
    if failed:
        print("\nКрасные:")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    print("Всё зелёное.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))