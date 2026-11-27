import random
from datetime import timedelta
from django.utils import timezone
from tenkecu.models import TennisMatch

random.seed(7)

# ─── 20 имён → 100 уникальных пар (без повторов) ───
NAMES = [
    "Մարիա Սակարի", "Ալեքսանդրա Էալա",
    "Իոանիս Քսիլաս", "Ժիլ Արնո Բայի",
    "Ռոբին Բերտրան", "Չեզար Կրետու",
    "Քուլման Վոն", "Յոսուկե Վատանուկի",
    "Ալիսա Օկտյաբրևա", "Մարտա Մատուլա",
    "Ռաֆայել Նադալ", "Նովակ Ջոկովիչ",
    "Կառլոս Ալկարաս", "Դանիիլ Մեդվեդև",
    "Ստեֆանոս Ցիցիպաս", "Կասպեր Ռուուդ",
    "Անդրեյ Ռուբլյով", "Դոմինիկ Թիմ",
    "Յանիկ Սիններ", "Ալեքսանդր Զվերև",
]

# 100 уникальных пар (порядок не важен, но фиксированный)
def pick_pairs(n, names):
    pairs = []
    seen = set()
    attempts = 0
    while len(pairs) < n and attempts < n * 100:
        attempts += 1
        a, b = random.sample(names, 2)
        key = tuple(sorted([a, b]))
        if key in seen:
            continue
        seen.add(key)
        pairs.append((a, b))
    return pairs

PAIRS = pick_pairs(100, NAMES)
print(f"📋 Уникальных пар: {len(PAIRS)}")

INTERESTING = {"40:0", "0:40", "40:15", "15:40", "40:40"}


def gen_set():
    """Один сет: 6:X (X=0..4) или 7:5 / 7:6 / 5:7 / 6:7."""
    if random.random() < 0.15:
        return random.choice(["7:5", "5:7", "7:6", "6:7"])
    if random.random() < 0.5:
        return f"6:{random.randint(0, 4)}"
    return f"{random.randint(0, 4)}:6"


def gen_history(sets):
    """Для каждого сета — 2 снимка: промежуточный и финальный."""
    result = {f"set{i}_history": [] for i in range(1, 6)}
    for i, final in enumerate(sets, start=1):
        a, b = map(int, final.split(":"))
        mid = f"{random.randint(0, a)}:{random.randint(0, b)}"
        result[f"set{i}_history"] = [mid, final] if mid != final else [final]
    return result


def build_data(match_id, w1, w2, is_active, n_sets):
    """Строит dict со всеми полями для TennisMatch."""
    sets = [gen_set() for _ in range(n_sets)]
    hist = gen_history(sets)

    # счёт по сетам (кто сколько взял)
    w1s = w2s = 0
    for s in sets:
        a, b = map(int, s.split(":"))
        if a > b:
            w1s += 1
        else:
            w2s += 1
    score = f"{w1s}:{w2s}"

    sets_str = " ".join(sets)
    game = random.choice(list(INTERESTING))
    full_line = f"{sets_str} | {score} | {game}"

    # ATA: 2-5 случайных + текущий
    ata = []
    for _ in range(random.randint(2, 5)):
        ata.append(f"{sets_str} | {score} | {random.choice(list(INTERESTING))}")
    ata.append(full_line)
    ata = list(dict.fromkeys(ata))

    ata_40_0  = sum(1 for l in ata if l.endswith("| 40:0"))
    ata_0_40  = sum(1 for l in ata if l.endswith("| 0:40"))
    ata_40_15 = sum(1 for l in ata if l.endswith("| 40:15"))
    ata_15_40 = sum(1 for l in ata if l.endswith("| 15:40"))
    ata_40_40 = sum(1 for l in ata if l.endswith("| 40:40"))

    # коэффициенты 2-4 значений
    w1c = [f"{random.uniform(1.1, 4.5):.2f}" for _ in range(random.randint(2, 4))]
    w2c = [f"{random.uniform(1.1, 4.5):.2f}" for _ in range(random.randint(2, 4))]

    return {
        "match_id": match_id,
        "url": f"https://example.test/match/{match_id}",
        "w1_name": w1,
        "w2_name": w2,
        "w1_odds": w1c[-1],
        "w2_odds": w2c[-1],
        "start_coefficient": f"W1: {w1c[0]} | W2: {w2c[0]}",
        "w1_coefficients": w1c,
        "w2_coefficients": w2c,
        "start_score": "0:0",
        "set1_history": hist["set1_history"],
        "set2_history": hist["set2_history"],
        "set3_history": hist["set3_history"],
        "set4_history": [],
        "set5_history": [],
        "score": score,
        "current_game_score": game,
        "full_score_line": full_line,
        "ata_meta_secret": ata,
        "ata_40_0": ata_40_0,
        "ata_0_40": ata_0_40,
        "ata_40_15": ata_40_15,
        "ata_15_40": ata_15_40,
        "ata_40_40": ata_40_40,
        "match_active": is_active,
        "match_start_date": timezone.now() - timedelta(days=random.randint(0, 5)),
        "match_wins": None,
    }


def create_one(match_id, w1, w2, is_active, n_sets):
    """Создаёт один матч. Возвращает объект."""
    data = build_data(match_id, w1, w2, is_active, n_sets)
    m = TennisMatch(**data)
    m.save()

    if not is_active:
        # тоталы из full_score_line
        m.w1_total_games = m.compute_w1_total_games_from_line()
        m.w2_total_games = m.compute_w2_total_games_from_line()
        m.total_games    = m.compute_total_games_from_line()
        # фикс. кэфы
        m.ata_w1_min_coefficient_fixed = m.compute_ata_w1_min_coefficient_fixed()
        m.ata_w1_max_coefficient_fixed = m.compute_ata_w1_max_coefficient_fixed()
        m.ata_w2_min_coefficient_fixed = m.compute_ata_w2_min_coefficient_fixed()
        m.ata_w2_max_coefficient_fixed = m.compute_ata_w2_max_coefficient_fixed()
        m.save()

    return m


# ═══════════════════════════════════════════════════════════
#  СОЗДАНИЕ: 100 live + H2H на каждую
# ═══════════════════════════════════════════════════════════
created = []
base_mid = random.randint(1000000, 9000000)

for i, (w1, w2) in enumerate(PAIRS, start=1):
    # 1. Live-матч
    live_id = f"seed3_{base_mid + i * 100}"
    m = create_one(live_id, w1, w2, True, random.choice([2, 3]))
    created.append(m)
    if i <= 10 or i % 20 == 0:
        print(f"✅ [{i:>3}/100] LIVE     {m.match_id}  {w1} vs {w2}")

    # 2. H2H: 2–3 завершённых на пару
    n_h2h = random.randint(2, 3)
    for j in range(n_h2h):
        a, b = (w1, w2) if random.random() < 0.5 else (w2, w1)
        fin_id = f"seed3_{base_mid + i * 100 + j + 1}"
        m = create_one(fin_id, a, b, False, random.choice([2, 3]))
        created.append(m)

print("\n" + "=" * 60)
print(f"✅ СОЗДАНО: {len(created)} матчей")
print(f"   live     : {sum(1 for m in created if m.match_active)}")
print(f"   finished : {sum(1 for m in created if not m.match_active)}")
print("=" * 60)

# ═══════════════════════════════════════════════════════════
#  ПРОВЕРКА: GLOBAL + H2H по первой паре
# ═══════════════════════════════════════════════════════════
from django.db.models import Min, Max, Q, Count

finished_all = TennisMatch.objects.filter(match_active=False)
g = finished_all.aggregate(
    cnt=Count("id"),
    mn=Min("total_games"), mx=Max("total_games"),
    mn_w1=Min("w1_total_games"), mx_w1=Max("w1_total_games"),
    mn_w2=Min("w2_total_games"), mx_w2=Max("w2_total_games"),
)
print(f"\n🌐 GLOBAL: {g['cnt']} завершённых")
print(f"   total: {g['mn']} / {g['mx']}")
print(f"   w1   : {g['mn_w1']} / {g['mx_w1']}")
print(f"   w2   : {g['mn_w2']} / {g['mx_w2']}")

# H2H для первых 5 пар
print("\n📊 H2H (первые 5 пар):")
for w1, w2 in PAIRS[:5]:
    h = finished_all.filter(
        Q(w1_name=w1, w2_name=w2) | Q(w1_name=w2, w2_name=w1)
    ).aggregate(
        cnt=Count("id"),
        mn=Min("total_games"), mx=Max("total_games"),
        mn_w1=Min("w1_total_games"), mx_w1=Max("w1_total_games"),
        mn_w2=Min("w2_total_games"), mx_w2=Max("w2_total_games"),
    )
    print(f"\n   {w1!r} vs {w2!r}")
    print(f"      матчей: {h['cnt']}")
    print(f"      total : {h['mn']} / {h['mx']}")
    print(f"      w1    : {h['mn_w1']} / {h['mx_w1']}")
    print(f"      w2    : {h['mn_w2']} / {h['mx_w2']}")

# Пример live-матча
print("\n🔍 Пример live-матча:")
ex = TennisMatch.objects.filter(match_active=True).first()
if ex:
    print(f"   {ex.match_id}: {ex.w1_name} vs {ex.w2_name}")
    print(f"   full_score_line : {ex.full_score_line!r}")
    print(f"   set1_history    : {ex.set1_history}")
    print(f"   set2_history    : {ex.set2_history}")
    print(f"   set3_history    : {ex.set3_history}")
    print(f"   ata_meta        : {len(ex.ata_meta_secret)} записей")
    print(f"   ata_40_40       : {ex.ata_40_40}")

# Пример завершённого
print("\n🔍 Пример завершённого:")
ex = TennisMatch.objects.filter(match_active=False).first()
if ex:
    print(f"   {ex.match_id}: {ex.w1_name} vs {ex.w2_name}")
    print(f"   full_score_line : {ex.full_score_line!r}")
    print(f"   total_games     : {ex.total_games}")
    print(f"   w1_total_games  : {ex.w1_total_games}")
    print(f"   w2_total_games  : {ex.w2_total_games}")
    print(f"   from_line       : {ex.compute_total_games_from_line()} "
          f"(w1={ex.compute_w1_total_games_from_line()}, "
          f"w2={ex.compute_w2_total_games_from_line()})")

print("\n✅ ГОТОВО. Открой /tennis/")