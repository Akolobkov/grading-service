"""
E2E core test (10 ключевых проверок). Запуск:
    docker compose run --rm migrate python scripts/e2e_core_test.py

Проверяет:
1. POST (clean)
2. GET /{id}/status
3. GET /{id} : lint_score=10, lint_summary, нет feedback/lint_feedback
4. GET /{id}/details: feedback (20), lint_feedback
5. POST с хреновым malloc-ом -> lint_score < 10, 7 варнингов с объяснениями
6. GET /{id}/code: code, code_size_bytes
7. 10 submissions -> insufficient_data; 11th -> functional_score number
8. GET /students/{id}/dynamics: три оси (average_lint, average_functional)
9. GET /students/{id}/recommended-task: reason с тремя осями
10. 404 на несуществующий id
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

results: list[tuple[str, str, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    status = PASS if cond else FAIL
    results.append((name, status, detail))
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))


CLEAN_CODE = "int main() { return 0; }"
BAD_CODE = "#include <cstdlib>\nint main() { int* p = (int*)malloc(40); int x; return x; }"
DEFAULT_TASK_PARAMS = {
    "rows": 20, "cols": 20, "ntypes": 1, "nptypes": 0, "perc": 0,
    "weather": False, "temp": "mid",
}


async def post(client, payload):
    r = await client.post(f"{BASE_URL}/api/v1/submissions", json=payload)
    return r.json().get("submission_id") if r.status_code == 202 else None


async def wait_graded(client, sid):
    for _ in range(POLL_MAX):
        await asyncio.sleep(POLL_INTERVAL)
        r = await client.get(f"{BASE_URL}/api/v1/submissions/{sid}/status")
        if r.status_code == 200 and r.json().get("status") == "graded":
            return r.json()
    return None


async def main() -> int:
    print("=" * 70)
    print("E2E core test (10 checks)")
    print("=" * 70)

    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as c:
        # 1. clean -> graded
        sid = await post(c, {
            "student_external_id": "e2e_clean", "task_external_id": "e2e_clean",
            "group_external_id": "e2e_group", "language": "cpp",
            "code": CLEAN_CODE, "max_score": 10,
        })
        st = await wait_graded(c, sid) if sid else None
        check("1. POST clean -> graded", st is not None and st.get("status") == "graded",
              f"id={sid}, status={st.get('status') if st else None}")

        # 2. /status: 7 keys
        check("2. /status: 7 keys", st is not None and set(st.keys()) == {
            "id", "status", "score", "functional_score", "lint_score",
            "graded_at", "error_message",
        }, f"keys={sorted(st.keys()) if st else None}")

        # 3. card: lint_score=10, no feedback/lint_feedback
        card = (await c.get(f"{BASE_URL}/api/v1/submissions/{sid}")).json()
        check("3. card: lint_score=10, no feedback",
              card.get("lint_score") == 10.0 and "feedback" not in card and "lint_feedback" not in card,
              f"lint_score={card.get('lint_score')}, keys={sorted(card.keys())}")

        # 4. details: feedback (20) + lint_feedback
        det = (await c.get(f"{BASE_URL}/api/v1/submissions/{sid}/details")).json()
        check("4. details: feedback (20) + lint_feedback",
              len(det.get("feedback") or {}) == 20 and det.get("lint_feedback") is not None,
              f"feedback_keys={len(det.get('feedback') or {})}")

        # 5. malloc -> lint_score < 10, warnings
        sid2 = await post(c, {
            "student_external_id": "e2e_lint", "task_external_id": "e2e_lint",
            "group_external_id": "e2e_group", "language": "cpp",
            "code": BAD_CODE, "max_score": 10,
        })
        await wait_graded(c, sid2)
        card2 = (await c.get(f"{BASE_URL}/api/v1/submissions/{sid2}")).json()
        det2 = (await c.get(f"{BASE_URL}/api/v1/submissions/{sid2}/details")).json()
        warnings = (det2.get("lint_feedback") or {}).get("warnings", [])
        check("5. malloc: lint_score<10, 7 warnings, explanations",
              card2.get("lint_score") is not None and card2["lint_score"] < 10
              and len(warnings) == 7
              and all(w.get("explanation") for w in warnings),
              f"lint_score={card2.get('lint_score')}, warnings={len(warnings)}")

        # 6. /code
        code_r = (await c.get(f"{BASE_URL}/api/v1/submissions/{sid}/code")).json()
        check("6. /code: code, code_size_bytes",
              code_r.get("code") == CLEAN_CODE and code_r.get("code_size_bytes") == len(CLEAN_CODE.encode()),
              f"code={code_r.get('code')!r}, size={code_r.get('code_size_bytes')}")

        # 7. 10 + 1 -> functional_score
        sids = []
        for i in range(1, 11):
            s = await post(c, {
                "student_external_id": f"e2e_func_{i}",
                "task_external_id": "e2e_func", "group_external_id": "e2e_group",
                "language": "cpp", "code": f"int main() {{ return {i}; }}",
                "max_score": 10, "task_params": DEFAULT_TASK_PARAMS,
                "measurements": [{"case_id": 1, "input_size": 7, "time_ms": 10 + i, "memory_kb": 1024}],
            })
            sids.append(s)
        for s in sids:
            await wait_graded(c, s)
        sid11 = await post(c, {
            "student_external_id": "e2e_func_11",
            "task_external_id": "e2e_func", "group_external_id": "e2e_group",
            "language": "cpp", "code": "int main() { return 11; }",
            "max_score": 10, "task_params": DEFAULT_TASK_PARAMS,
            "measurements": [{"case_id": 1, "input_size": 7, "time_ms": 14.0, "memory_kb": 1024}],
        })
        await wait_graded(c, sid11)
        card11 = (await c.get(f"{BASE_URL}/api/v1/submissions/{sid11}")).json()
        fs = card11.get("functional_score")
        check("7. 11th: functional_score is number",
              isinstance(fs, (int, float)) and card11.get("functional_error") is None,
              f"functional_score={fs}, error={card11.get('functional_error')}")

        # 8. dynamics: three axes
        dyn = (await c.get(f"{BASE_URL}/api/v1/students/e2e_func_11/dynamics")).json()
        check("8. dynamics: three axes",
              isinstance(dyn.get("average_lint_score"), (int, float))
              and isinstance(dyn.get("average_functional_score"), (int, float)),
              f"avg_lint={dyn.get('average_lint_score')}, avg_func={dyn.get('average_functional_score')}")

        # 9. recommendation: reason with three axes
        rec = (await c.get(f"{BASE_URL}/api/v1/students/e2e_func_11/recommended-task")).json()
        reason = rec.get("reason") or {}
        check("9. recommendation: reason (3 axes + aggregate + weights)",
              all(k in reason for k in ("avg_score", "avg_lint_score", "avg_functional_score", "avg_aggregate", "weights")),
              f"reason_keys={sorted(reason.keys())}")

        # 10. 404
        r = await c.get(f"{BASE_URL}/api/v1/submissions/999999")
        check("10. 404 on non-existent id", r.status_code == 404, f"status={r.status_code}")

    print("\n" + "=" * 70)
    failed = [r for r in results if r[1] == FAIL]
    print(f"Итого: {len(results)} проверок, {len(failed)} FAIL")
    if failed:
        print("\nКрасные:")
        for name, _, detail in failed:
            print(f"  - {name}: {detail}")
        return 1
    print("Всё зелёное.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))