import random
from dataclasses import dataclass

def params_to_eval(params: dict) -> float:
    """
    Прямая формула сложности. params — dict с rows/cols/ntypes/nptypes/perc/weather/temp.
    Диапазон [0, 1].
    """
    rows = params["rows"]
    cols = params["cols"]
    ntypes = params["ntypes"]
    nptypes = params["nptypes"]
    perc = params["perc"]
    weather = params["weather"]
    temp = params["temp"]

    rows_n = (rows - 10) / 55
    cols_n = (cols - 10) / 55
    ntypes_n = (ntypes - 1) / 24
    nptypes_n = nptypes / 3
    perc_n = perc / 60
    max_rc_n = (max(rows, cols) - 10) / 55
    weather_n = 1.0 if weather else 0.0
    temp_n = 1.0 if temp in ("low", "high") else 0.0

    return (
        0.15 * rows_n * cols_n
        + 0.30 * ntypes_n
        + 0.25 * nptypes_n
        + 0.10 * perc_n * max_rc_n
        + 0.15 * weather_n
        + 0.05 * temp_n
    )
@dataclass
class _Slot:
    name: str
    weight: float
    x: float = 0.0       # нормализованное значение 0..1
    p: float = 0.0       # вероятность выбора (пересчитывается)
    full: bool = False   # x == 1.0


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _p_linear(target: float, t0: float, t1: float) -> float:
    return _clamp((target - t0) / (t1 - t0), 0.0, 1.0)


def _recompute_probs(slots: list[_Slot]) -> None:
    """p_i ∝ weight_i для незаполненных, 0 для заполненных."""
    active = [s for s in slots if not s.full]
    total_w = sum(s.weight for s in active)
    for s in slots:
        if s.full or total_w == 0:
            s.p = 0.0
        else:
            s.p = s.weight / total_w


def eval_to_params(target: float, seed: int | None = None) -> dict:
    """
    Обратная к params_to_eval. Возвращает dict с rows/cols/ntypes/nptypes/perc/weather/temp.

    Стратегия:
    - weather/temp — вероятностное включение p(target), вычитаем вклад из бюджета.
    - rows/cols, ntypes, nptypes, perc — итеративный бюджет:
      на каждом шаге выбираем слот по p ∝ weight (незаполненные),
      вкладываем step бюджета (Δx = step / weight), пересчитываем p.
    """
    target = _clamp(target, 0.0, 1.0)
    rng = random.Random(seed)

    # --- 1. weather / temp: вероятность зависит от исходного target ---
    weather = rng.random() < _p_linear(target, 0.2, 0.6)
    if weather:
        target -= 0.15

    temp = "mid"
    if rng.random() < _p_linear(target, 0.4, 0.8):
        temp = "low"
        target -= 0.05

    target = max(0.0, target)

    # --- 2. итеративный бюджет на непрерывные слоты ---
    slots = [
        _Slot("rows_cols", 0.15),
        _Slot("ntypes", 0.30),
        _Slot("nptypes", 0.25),
        _Slot("perc", 0.10),
    ]
    _recompute_probs(slots)

    step = 0.01          # шаг бюджета
    alpha = 0.15         # «забывание» вероятности выбранного слота

    guard = 0
    max_iter = 10_000
    while target > 1e-9 and any(not s.full for s in slots) and guard < max_iter:
        guard += 1
        active = [s for s in slots if not s.full and s.p > 0]
        if not active:
            break

        total_p = sum(s.p for s in active)
        r = rng.random() * total_p
        acc = 0.0
        chosen = active[-1]
        for s in active:
            acc += s.p
            if r <= acc:
                chosen = s
                break

        # Вклад: step бюджета -> Δx = step / weight
        delta_x = step / chosen.weight
        room = 1.0 - chosen.x
        delta_x = min(delta_x, room)
        used = delta_x * chosen.weight   # фактически потраченный бюджет

        chosen.x += delta_x
        target -= used

        if chosen.x >= 1.0 - 1e-12:
            chosen.x = 1.0
            chosen.full = True
            chosen.p = 0.0
        else:
            chosen.p *= (1.0 - alpha)
        _recompute_probs(slots)

    # --- 3. нормализованные x -> параметры ---
    x = {s.name: s.x for s in slots}

    # rows/cols: A = a * b, a,b ∈ [0,1]. Бюджет x["rows_cols"] = a*b.
    C = x["rows_cols"]  # a*b = C
    if C <= 0:
        a = b = 0.0
    else:
        # a ∈ [C, 1], b = C/a ∈ [C, 1]. Случайно (детерминированно) из [C, 1].
        a = rng.uniform(C, 1.0)
        b = C / a
        # clamp (на случай погрешности)
        a = _clamp(a, 0.0, 1.0)
        b = _clamp(b, 0.0, 1.0)

    rows = int(round(10 + a * 55))
    cols = int(round(10 + b * 55))
    rows = int(_clamp(rows, 10, 65))
    cols = int(_clamp(cols, 10, 65))
    # x_rows_cols = rows_n * cols_n; rows_n = cols_n = sqrt(x)

    ntypes = int(round(1 + x["ntypes"] * 24))
    nptypes = int(round(x["nptypes"] * 3))

    # perc: x_perc = (perc/60) * max_rc_n, max_rc_n = (max(rows,cols)-10)/55
    max_rc_n = (max(rows, cols) - 10) / 55
    if max_rc_n > 0:
        perc = int(round(x["perc"] / max_rc_n * 60))
    else:
        perc = 0
    perc = int(_clamp(perc, 0, 60))

    return {
        "rows": int(_clamp(rows, 10, 65)),
        "cols": int(_clamp(cols, 10, 65)),
        "ntypes": int(_clamp(ntypes, 1, 25)),
        "nptypes": int(_clamp(nptypes, 0, 3)),
        "perc": perc,
        "weather": bool(weather),
        "temp": temp,
    }

def params_to_eval_dict(params: dict) -> float:
    return params_to_eval(params)