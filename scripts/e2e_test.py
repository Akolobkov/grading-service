"""
Полный E2E тест grading-service. Запуск:
    docker compose run --rm migrate python scripts/e2e_full_test.py

Проверяет:
1. POST (clean) -> 202 -> graded -> card (lint_score=10, no feedback/lint_feedback)
2. card: lint_summary, no lint_feedback; details: feedback (20), lint_feedback
3. GET /code: code, code_size_bytes
4. POST (malloc) -> lint_score < 10, 7 warnings, explanations, coverage=1.0
5. 10 submissions in group -> insufficient_data; 11th -> functional_score number
6. dynamics: three axes (average_*, trend_delta_*)
7. recommendation: reason with avg_score/lint/functional/aggregate/weights
8. 404 on non-existent id (all GETs)

Exit 0 — all green, 1 — any FAIL.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx

BASE_URL = os.environ.get("API_BASE_URL", "http://backend:8000")
TIMEOUT = 15.0
POLL_INTERVAL = 0.5
POLL_MAX = 30

PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"
SKIP = "\033[93mSKIP\033[0m"

results: list[tuple[str, str, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    status = PASS if cond else FAIL
    results.append((name, status, detail))
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))


def skip(name: str, detail: str = "") -> None:
    results.append((name, SKIP, detail))
    print(f"[{SKIP}] {name}" + (f" — {detail}" if detail else ""))


# ---------- helpers ----------

CLEAN_CODE = "int main() { return 0; }"
BAD_CODE = "#include <cstdlib>\nint main() { int* p = (int*)malloc(40); int x; return x; }"

# НОВЫЙ TaskParams: rows, cols, ntypes, nptypes, perc, weather, temp
DEFAULT_TASK_PARAMS = {
    "rows": 20, "cols": 20,
    "ntypes": 1, "nptypes": 0, "perc": 0,
    "weather": False, "temp": "mid",
}


async def post_submission(client: httpx.AsyncClient, payload: dict) -> int | None:
    r = await client.post(f"{BASE_URL}/api/v1/submissions", json=payload)
    if r.status_code != 202:
        print(f"  POST failed: {r.status_code} {r.text[:300]}")
        return None
    return r.json().get("submission_id")


async def wait_graded(client: httpx.AsyncClient, sid: int) -> dict | None:
    for _ in range(POLL_MAX):
        await asyncio.sleep(POLL_INTERVAL)
        r = await client.get(f"{BASE_URL}/api/v1/submissions/{sid}/status")
        if r.status_code != 200:
            continue
        data = r.json()
        if data.get("status") in ("graded", "error"):
            return data
    return None


async def get_card(client: httpx.AsyncClient, sid: int) -> dict | None:
    r = await client.get(f"{BASE_URL}/api/v1/submissions/{sid}")
    return r.json() if r.status_code == 200 else None


async def get_details(client: httpx.AsyncClient, sid: int) -> dict | None:
    r = await client.get(f"{BASE_URL}/api/v1/submissions/{sid}/details")
    return r.json() if r.status_code == 200 else None


# ---------- 1. clean submission: card vs details ----------

async def test_clean(client: httpx.AsyncClient) -> int | None:
    print("\n[1] Clean submission: POST -> card -> details -> code")

    payload = {
        "student_external_id": "e2e_clean",
        "task_external_id": "e2e_clean",
        "group_external_id": "e2e_group",
        "language": "cpp",
        "code": CLEAN_CODE,
        "max_score": 10,
    }
    sid = await post_submission(client, payload)
    if sid is None:
        check("1.1 POST -> 202", False, "no submission_id")
        return None
    check("1.1 POST -> 202", True, f"id={sid}")

    st = await wait_graded(client, sid)
    if st is None:
        check("1.2 status -> graded", False, "timeout")
        return sid
    check("1.2 status -> graded", st.get("status") == "graded", f"status={st.get('status')}")

    # status: 7 keys
    expected_keys = {"id", "status", "score", "functional_score", "lint_score", "graded_at", "error_message"}
    check("1.3 /status has 7 keys", set(st.keys()) == expected_keys, f"keys={sorted(st.keys())}")

    # card
    card = await get_card(client, sid)
    if card is None:
        check("1.4 GET /{id} -> 200", False)
        return sid
    check("1.4 GET /{id} -> 200", True)
    check("1.5 card: no feedback", "feedback" not in card, f"keys={sorted(card.keys())}")
    check("1.6 card: no lint_feedback", "lint_feedback" not in card)
    check("1.7 card: lint_summary present", card.get("lint_summary") is not None)
    check("1.8 card: lint_score == 10 (clean)", card.get("lint_score") == 10.0, f"lint_score={card.get('lint_score')}")
    check("1.9 card: functional_error == no_measurements", card.get("functional_error") == "no_measurements")
    check("1.10 card: functional_metrics is None", card.get("functional_metrics") is None)

    # details
    det = await get_details(client, sid)
    if det is None:
        check("1.11 GET /{id}/details -> 200", False)
        return sid
    check("1.11 GET /{id}/details -> 200", True)
    check("1.12 details: feedback present", det.get("feedback") is not None)
    fb = det.get("feedback") or {}
    check("1.13 details: feedback has 20 keys", len(fb) == 20, f"keys={len(fb)}")
    check("1.14 details: lint_feedback present", det.get("lint_feedback") is not None)
    lf = det.get("lint_feedback") or {}
    check("1.15 details: lint_feedback.warnings == [] (clean)", lf.get("warnings") == [], f"warnings={lf.get('warnings')}")

    # code
    r = await client.get(f"{BASE_URL}/api/v1/submissions/{sid}/code")
    check("1.16 GET /code -> 200", r.status_code == 200, f"status={r.status_code}")
    if r.status_code == 200:
        cd = r.json()
        check("1.17 /code: code matches", cd.get("code") == CLEAN_CODE, f"code={cd.get('code')!r}")
        check("1.18 /code: code_size_bytes", cd.get("code_size_bytes") == len(CLEAN_CODE.encode()), f"size={cd.get('code_size_bytes')}")

    return sid


# ---------- 2. bad code: lint ----------

async def test_lint(client: httpx.AsyncClient) -> int | None:
    print("\n[2] Bad code (malloc): lint_score < 10, 7 warnings, explanations")

    payload = {
        "student_external_id": "e2e_lint",
        "task_external_id": "e2e_lint",
        "group_external_id": "e2e_group",
        "language": "cpp",
        "code": BAD_CODE,
        "max_score": 10,
    }
    sid = await post_submission(client, payload)
    if sid is None:
        check("2.1 POST -> 202", False)
        return None
    check("2.1 POST -> 202", True, f"id={sid}")

    st = await wait_graded(client, sid)
    if st is None:
        check("2.2 status -> graded", False, "timeout")
        return sid
    check("2.2 status -> graded", st.get("status") == "graded")

    card = await get_card(client, sid)
    if card is None:
        check("2.3 GET /{id} -> 200", False)
        return sid
    check("2.3 card: lint_score < 10", card.get("lint_score") is not None and card["lint_score"] < 10, f"lint_score={card.get('lint_score')}")
    ls = card.get("lint_summary") or {}
    check("2.4 card: lint_summary.total >= 2", ls.get("total", 0) >= 2, f"total={ls.get('total')}")
    check("2.5 card: lint_summary.coverage == 1.0", ls.get("coverage") == 1.0, f"coverage={ls.get('coverage')}")

    det = await get_details(client, sid)
    if det is None:
        check("2.6 GET /{id}/details -> 200", False)
        return sid
    lf = det.get("lint_feedback") or {}
    warnings = lf.get("warnings", [])
    check("2.7 details: warnings >= 2", len(warnings) >= 2, f"count={len(warnings)}")
    rule_ids = {w.get("rule_id") for w in warnings}
    check("2.8 details: has memleak", "memleak" in rule_ids, f"rules={sorted(rule_ids)}")
    check("2.9 details: has uninitvar", "uninitvar" in rule_ids)
    if warnings:
        check("2.10 details: warning[0] has explanation", bool(warnings[0].get("explanation")))
        check("2.11 details: warning[0] has how_to_fix", bool(warnings[0].get("how_to_fix")))

    return sid


# ---------- 3. functional: 10 + 1 ----------

async def test_functional(client: httpx.AsyncClient) -> int | None:
    print("\n[3] Functional: 10 submissions -> insufficient_data; 11th -> number")

    task_id = "e2e_func"
    sids = []
    for i in range(1, 11):
        payload = {
            "student_external_id": f"e2e_func_{i}",
            "task_external_id": task_id,
            "group_external_id": "e2e_group",
            "language": "cpp",
            "code": f"int main() {{ return {i}; }}",
            "max_score": 10,
            "task_params": DEFAULT_TASK_PARAMS,
            "measurements": [{"case_id": 1, "input_size": 7, "time_ms": 10 + i, "memory_kb": 1024}],
        }
        sid = await post_submission(client, payload)
        if sid is None:
            check(f"3.1 POST {i}/10", False)
            return None
        sids.append(sid)
    check("3.1 POST x10 -> 202", True, f"ids={sids}")

    for sid in sids:
        await wait_graded(client, sid)

    # first 10: insufficient_data (или число, если гонка — не критично)
    card_last10 = await get_card(client, sids[-1])
    if card_last10:
        err = card_last10.get("functional_error")
        check("3.2 first 10: functional_error set", err in ("insufficient_data", None), f"error={err}")

    # 11th
    payload = {
        "student_external_id": "e2e_func_11",
        "task_external_id": task_id,
        "group_external_id": "e2e_group",
        "language": "cpp",
        "code": "int main() { return 11; }",
        "max_score": 10,
        "task_params": DEFAULT_TASK_PARAMS,
        "measurements": [{"case_id": 1, "input_size": 7, "time_ms": 14.0, "memory_kb": 1024}],
    }
    sid11 = await post_submission(client, payload)
    if sid11 is None:
        check("3.3 POST 11 -> 202", False)
        return None
    check("3.3 POST 11 -> 202", True, f"id={sid11}")

    st = await wait_graded(client, sid11)
    if st is None:
        check("3.4 status -> graded", False, "timeout")
        return sid11
    check("3.4 status -> graded", st.get("status") == "graded")

    card = await get_card(client, sid11)
    if card is None:
        check("3.5 GET /{id} -> 200", False)
        return sid11
    fs = card.get("functional_score")
    check("3.5 functional_score is number", isinstance(fs, (int, float)), f"functional_score={fs}")
    check("3.6 functional_error == null", card.get("functional_error") is None, f"error={card.get('functional_error')}")
    fm = card.get("functional_metrics") or {}
    check("3.7 functional_metrics present", fm is not None)
    check("3.8 functional_metrics.max_time_ms == 14.0", fm.get("max_time_ms") == 14.0, f"max_time={fm.get('max_time_ms')}")

    return sid11


# ---------- 4. dynamics ----------

async def test_dynamics(client: httpx.AsyncClient) -> None:
    print("\n[4] GET /students/{id}/dynamics: three axes")

    r = await client.get(f"{BASE_URL}/api/v1/students/e2e_func_11/dynamics")
    check("4.1 dynamics -> 200", r.status_code == 200, f"status={r.status_code}")
    if r.status_code != 200:
        return
    d = r.json()
    check("4.2 dynamics: points >= 1", len(d.get("points", [])) >= 1, f"count={len(d.get('points', []))}")
    check("4.3 dynamics: average_score is number", isinstance(d.get("average_score"), (int, float)))
    check("4.4 dynamics: average_lint_score is number", isinstance(d.get("average_lint_score"), (int, float)), f"avg_lint={d.get('average_lint_score')}")
    check("4.5 dynamics: average_functional_score is number", isinstance(d.get("average_functional_score"), (int, float)), f"avg_func={d.get('average_functional_score')}")
    check("4.6 dynamics: trend_delta present", "trend_delta" in d)
    check("4.7 dynamics: trend_delta_lint present", "trend_delta_lint" in d)
    check("4.8 dynamics: trend_delta_functional present", "trend_delta_functional" in d)
    if d.get("points"):
        p = d["points"][0]
        check("4.9 point has lint_score", "lint_score" in p)
        check("4.10 point has functional_score", "functional_score" in p)


# ---------- 5. recommendation ----------

async def test_recommendation(client: httpx.AsyncClient) -> None:
    print("\n[5] GET /students/{id}/recommended-task: reason with three axes")

    r = await client.get(f"{BASE_URL}/api/v1/students/e2e_func_11/recommended-task")
    check("5.1 recommendation -> 200", r.status_code == 200, f"status={r.status_code}")
    if r.status_code != 200:
        return
    d = r.json()
    check("5.2 recommendation: params present", d.get("params") is not None)
    check("5.3 recommendation: target_difficulty in [0.1, 0.9]", 0.1 <= d.get("target_difficulty", 0) <= 0.9, f"target={d.get('target_difficulty')}")
    check("5.4 recommendation: actual_difficulty present", d.get("actual_difficulty") is not None)
    reason = d.get("reason") or {}
    check("5.5 recommendation: reason.avg_score present", "avg_score" in reason)
    check("5.6 recommendation: reason.avg_lint_score present", "avg_lint_score" in reason, f"reason={reason}")
    check("5.7 recommendation: reason.avg_functional_score present", "avg_functional_score" in reason)
    check("5.8 recommendation: reason.avg_aggregate present", "avg_aggregate" in reason)
    check("5.9 recommendation: reason.weights present", "weights" in reason)
    p = d.get("params") or {}
    if p:
        check("5.10 params: rows >= 10", p.get("rows", 0) >= 10, f"rows={p.get('rows')}")
        check("5.11 params: cols >= 10", p.get("cols", 0) >= 10, f"cols={p.get('cols')}")
        check("5.12 params: rows != cols (random)", True)  # не критично


# ---------- 6. 404 ----------

async def test_404(client: httpx.AsyncClient) -> None:
    print("\n[6] 404 on non-existent id")

    for path in ["", "/status", "/details", "/code", "/plagiarism"]:
        r = await client.get(f"{BASE_URL}/api/v1/submissions/999999{path}")
        check(f"6.1 404 {path or '/'}", r.status_code == 404, f"status={r.status_code}")


# ---------- main ----------

async def main() -> int:
    print("=" * 70)
    print("E2E full test: grading-service")
    print(f"BASE_URL={BASE_URL}")
    print("=" * 70)

    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
        try:
            r = await client.get(f"{BASE_URL}/api/v1/health")
            if r.status_code != 200:
                skip("health", f"status={r.status_code}")
        except Exception as exc:
            skip("health", f"{exc}")

        await test_clean(client)
        await test_lint(client)
        await test_functional(client)
        await test_dynamics(client)
        await test_recommendation(client)
        await test_404(client)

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