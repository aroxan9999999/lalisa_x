#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VBet Tennis Live Parser → Django (PostgreSQL).
"""

import os
import sys
import time
import re
import signal
import subprocess
from datetime import datetime

# ═══════════════════════════════════════════════════════════
#  1. DJANGO SETUP
# ═══════════════════════════════════════════════════════════
SETTINGS_MODULE = os.environ.get("DJANGO_SETTINGS_MODULE", "lalisa.settings")


def setup_django():
    try:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", SETTINGS_MODULE)
        import django
        django.setup()
        print(f"✅ Django инициализирован: {os.environ['DJANGO_SETTINGS_MODULE']}")
    except Exception as e:
        print(f"❌ Ошибка инициализации Django: {e}")
        print(f"   Проверь DJANGO_SETTINGS_MODULE={SETTINGS_MODULE}")
        sys.exit(1)


TennisMatch = None


def import_models():
    global TennisMatch
    try:
        from tenkecu.models import TennisMatch as _TennisMatch
        TennisMatch = _TennisMatch
        print(f"✅ Модель загружена: TennisMatch")
    except Exception as e:
        print(f"❌ Ошибка импорта TennisMatch: {e}")
        print(f"   Убедись, что 'tennis' в INSTALLED_APPS и миграции выполнены")
        sys.exit(1)


# ═══════════════════════════════════════════════════════════
#  2. Selenium
# ═══════════════════════════════════════════════════════════
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options


URL_MAIN = "https://sport.vbet.am/hy/sports/live/event-view/Tennis"

SEL_ROW    = ".sp-new-gamesListRow"
SEL_NAME   = ".sp-new-gamesListInfoTeams"
SEL_TEAMS  = ".sp-new-gamesListTeamsWrapper"
SEL_ODD    = ".marketEventNewOdd"

SEL_SCORE_BLOCK = ".sp-new-gameInfoCard__tableBlock--periods"
SEL_COLUMN      = ".sp-new-gameInfoCard__tableBody .sp-new-gameInfoCard__tableColumn"
SEL_VALUE       = ".sp-new-gameInfoCard__tableValue"

CYCLE_SLEEP     = 30
MAX_ITER        = 200
CYCLE_THRESHOLD = 5

TENNIS_PROFILE_DIR = "/tmp/chrome_profile_tennis"


# ═══════════════════════════════════════════════════════════
#  3. Selenium helpers
# ═══════════════════════════════════════════════════════════

def make_driver():
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument(f"--user-data-dir={TENNIS_PROFILE_DIR}")
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    try:
        return webdriver.Chrome(options=opts)
    except Exception:
        subprocess.run(["pkill", "-9", "-f", TENNIS_PROFILE_DIR], check=False)
        raise


def wait_for_list(driver, timeout=20):
    WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, SEL_ROW))
    )


def close_overlays(driver):
    try:
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        time.sleep(0.3)
    except Exception:
        pass


def extract_match_id(url):
    if not url:
        return None
    try:
        clean = url.split("?")[0].rstrip("/")
        last = clean.split("/")[-1]
        m = re.match(r"^(\d+)-", last)
        if m:
            return m.group(1)
        m2 = re.search(r"(\d+)", last)
        if m2:
            return m2.group(1)
    except Exception:
        pass
    return None


def row_key(row):
    try:
        els = row.find_elements(By.CSS_SELECTOR, SEL_NAME)
        if len(els) < 2:
            return None
        w1 = (els[0].get_attribute("title") or els[0].text or "").strip()
        w2 = (els[1].get_attribute("title") or els[1].text or "").strip()
        if not w1 and not w2:
            return None
        return (w1, w2)
    except Exception:
        return None


def get_row_info(row):
    w1, w2, w1o, w2o = "—", "—", "—", "—"
    try:
        names = row.find_elements(By.CSS_SELECTOR, SEL_NAME)
        if len(names) >= 1:
            w1 = (names[0].get_attribute("title") or names[0].text or "—").strip()
        if len(names) >= 2:
            w2 = (names[1].get_attribute("title") or names[1].text or "—").strip()
    except Exception:
        pass
    try:
        odds = row.find_elements(By.CSS_SELECTOR, SEL_ODD)
        if len(odds) >= 1:
            w1o = (odds[0].text or "—").strip() or "—"
        if len(odds) >= 2:
            w2o = (odds[1].text or "—").strip() or "—"
    except Exception:
        pass
    return w1, w2, w1o, w2o


def try_native_click(driver, el):
    try:
        el.click()
        return True
    except Exception:
        pass
    try:
        driver.execute_script("arguments[0].click();", el)
        return True
    except Exception:
        pass
    try:
        driver.execute_script("""
            var el = arguments[0];
            var r = el.getBoundingClientRect();
            var x = r.left + r.width / 2;
            var y = r.top + r.height / 2;
            ['pointerdown','mousedown','pointerup','mouseup','click']
              .forEach(function(t){
                el.dispatchEvent(new MouseEvent(t, {
                    bubbles: true, cancelable: true, clientX: x, clientY: y
                }));
              });
        """, el)
        return True
    except Exception:
        return False


def click_and_wait_url(driver, row, timeout=15):
    original = driver.current_url.rstrip("/")

    candidates = []
    try:
        names = row.find_elements(By.CSS_SELECTOR, SEL_NAME)
        if names:
            candidates.append(("name(W1)", names[0]))
    except Exception:
        pass
    try:
        teams = row.find_elements(By.CSS_SELECTOR, SEL_TEAMS)
        if teams:
            candidates.append(("teams_wrapper", teams[0]))
    except Exception:
        pass
    candidates.append(("row", row))

    for label, el in candidates:
        print(f"      клик по: {label}")
        try:
            driver.execute_script(
                "arguments[0].scrollIntoView({block:'center', behavior:'instant'});",
                el)
            time.sleep(0.4)
        except Exception:
            pass

        close_overlays(driver)

        if not try_native_click(driver, el):
            print(f"      ⚠️ click не удался ({label})")
            continue

        end = time.time() + timeout
        while time.time() < end:
            cur = driver.current_url.rstrip("/")
            if cur != original and cur.startswith(original):
                return driver.current_url
            time.sleep(0.3)

        print(f"      ⚠️ URL не изменился после клика по {label}")

    return None


def parse_match_details(driver, timeout=12):
    """
    Возвращает:
        {
            "sets":       {"set1": "5:7", "set2": "0:0"},  # все сеты, последний = активный
            "score":      "0:1",                            # СЧЁТ ПО СЕТАМ
            "game_score": "15:40",                          # очки активного гейма
        }
    """
    data = {"sets": {}, "score": None, "game_score": None}
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, SEL_SCORE_BLOCK))
        )
    except Exception:
        print("      ⚠️ таблица score не появилась")
        return data

    try:
        block = driver.find_element(By.CSS_SELECTOR, SEL_SCORE_BLOCK)
        columns = block.find_elements(By.CSS_SELECTOR, SEL_COLUMN)

        set_num = 0
        for col in columns:
            classes = col.get_attribute("class") or ""
            values = col.find_elements(By.CSS_SELECTOR, SEL_VALUE)
            texts = []
            for v in values:
                t = (v.text or "").strip()
                if t:
                    texts.append(t)
            if len(texts) < 2:
                continue
            p1, p2 = texts[0], texts[1]
            if "--score" in classes:
                data["score"] = f"{p1}:{p2}"
            elif "--stat" in classes:
                data["game_score"] = f"{p1}:{p2}"
            else:
                set_num += 1
                data["sets"][f"set{set_num}"] = f"{p1}:{p2}"
    except Exception as e:
        print(f"      ❌ ошибка парсинга таблицы: {e}")
    return data


# ═══════════════════════════════════════════════════════════
#  4. Сохранение в БД
# ═══════════════════════════════════════════════════════════
def save_to_db(match_data: dict):
    match_id = match_data.get("match_id")
    if not match_id:
        print(f"      ⚠️ нет match_id — пропускаем сохранение")
        return None, False

    try:
        match, created = TennisMatch.objects.get_or_create(
            match_id=match_id,
            defaults={
                "w1_name": match_data.get("w1_name") or "—",
                "w2_name": match_data.get("w2_name") or "—",
                "url": match_data.get("url"),
            }
        )

        # ★ FIX 3: компактный DEBUG вместо 12 строк
        print(f"      ┌── {match_id} ──")
        print(f"      │ IN : sets={match_data.get('sets')!r} "
              f"score={match_data.get('score')!r} "
              f"game={match_data.get('game_score')!r}")

        match.update_from_parse(match_data)

        print(f"      │ OUT: line={match.full_score_line!r}")
        print(f"      │      set1={match.set1_history!r} "
              f"set2={match.set2_history!r} set3={match.set3_history!r}")
        print(f"      │      meta={match.ata_meta_secret!r}")
        print(f"      │      ata_40:0={match.ata_40_0} "
              f"ata_0:40={match.ata_0_40} "
              f"ata_40:15={match.ata_40_15} "
              f"ata_15:40={match.ata_15_40} "
              f"ata_40:40={match.ata_40_40}")
        print(f"      └──────────────────")

        match.save(update_fields=[
            "w1_name", "w2_name", "url",
            "w1_odds", "w2_odds", "start_coefficient",
            "w1_coefficients", "w2_coefficients",
            "start_score",
            "set1_history", "set2_history", "set3_history",
            "set4_history", "set5_history",
            "score", "current_game_score", "full_score_line",
            "ata_meta_secret",
            "ata_40_0", "ata_0_40", "ata_40_15", "ata_15_40", "ata_40_40",
            "match_start_date",
            "updated_at",
        ])
        return match, created
    except Exception as e:
        print(f"      ❌ ошибка сохранения в БД ({match_id}): {e}")
        return None, False


# ═══════════════════════════════════════════════════════════
#  4.5 Зачистка зомби-Chrome
# ═══════════════════════════════════════════════════════════
def cleanup_zombie_chrome():
    try:
        subprocess.run(["pkill", "-9", "-f", TENNIS_PROFILE_DIR], check=False)
    except Exception as e:
        print(f"⚠️ cleanup_zombie_chrome: {e}")


# ═══════════════════════════════════════════════════════════
#  5. Один проход по матчам
# ═══════════════════════════════════════════════════════════
def run_cycle(cycle_num: int) -> dict:
    stats = {
        "cycle": cycle_num,
        "found": 0,
        "saved": 0,
        "created": 0,
        "updated": 0,
        "errors": 0,
        "started_at": datetime.now(),
        "duration": 0,
        "collected_ids": set(),
    }

    driver = None
    processed = set()

    try:
        driver = make_driver()
        print(f"🌐 Открываем: {URL_MAIN}")
        driver.get(URL_MAIN)

        try:
            wait_for_list(driver)
            print("✅ Список матчей загружен")
        except Exception as e:
            print(f"❌ Не дождались списка матчей: {e}")
            return stats

        for _ in range(4):
            driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(1)
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(0.75)

        iteration = 0
        no_new_at_bottom = 0

        while iteration < MAX_ITER:
            iteration += 1

            if not driver.current_url.rstrip("/").startswith(URL_MAIN.rstrip("/")):
                print("⚠️ Ушли со списка — возвращаемся")
                driver.get(URL_MAIN)
                wait_for_list(driver)
                time.sleep(1)

            try:
                rows = driver.find_elements(By.CSS_SELECTOR, SEL_ROW)
            except Exception as e:
                print(f"⚠️ Не удалось получить rows: {e}")
                time.sleep(1.5)
                continue

            if not rows:
                time.sleep(1.5)
                continue

            target_row = None
            target_key = None
            for r in rows:
                k = row_key(r)
                if k and k not in processed:
                    target_row = r
                    target_key = k
                    break

            if target_row is None:
                pos = driver.execute_script(
                    "return {y:window.scrollY, vh:window.innerHeight, "
                    "t:document.body.scrollHeight};"
                )
                if pos["y"] + pos["vh"] >= pos["t"] - 20:
                    no_new_at_bottom += 1
                    if no_new_at_bottom >= 3:
                        print("🏁 Конец списка")
                        break
                    time.sleep(2)
                else:
                    no_new_at_bottom = 0
                    driver.execute_script("window.scrollBy(0, 400);")
                    time.sleep(1.5)
                continue

            no_new_at_bottom = 0
            num = stats["found"] + 1
            stats["found"] += 1

            try:
                w1, w2, w1o, w2o = get_row_info(target_row)
                print(f"\n[{num}]")
                print(f"      W1 name : {w1}")
                print(f"      W2 name : {w2}")
                print(f"      Коэф W1 : {w1o}")
                print(f"      Коэф W2 : {w2o}")
            except Exception as e:
                print(f"      ⚠️ ошибка чтения row info: {e}")
                processed.add(target_key)
                stats["errors"] += 1
                continue

            try:
                detail_url = click_and_wait_url(driver, target_row, timeout=15)
            except Exception as e:
                print(f"      ❌ ошибка клика: {e}")
                processed.add(target_key)
                stats["errors"] += 1
                continue

            match_id = extract_match_id(detail_url) if detail_url else None

            match_data = {
                "match_id": match_id,
                "w1_name": w1,
                "w2_name": w2,
                "w1_odds": w1o,
                "w2_odds": w2o,
                "url": detail_url,
                "sets": {},
                "score": None,
                "game_score": None,
            }

            if detail_url:
                try:
                    score_data = parse_match_details(driver, timeout=12)
                    match_data.update(score_data)
                    print("      ★ RAW score_data =", score_data)
                except Exception as e:
                    print(f"      ❌ ошибка parse_match_details: {e}")
                    score_data = {"sets": {}, "score": None, "game_score": None}

                print(f"      🆔 ID     : {match_id}")
                if score_data["sets"]:
                    print("      Сеты    : " + "  ".join(
                        f"{k}={v}" for k, v in score_data["sets"].items()))
                if score_data["score"]:
                    print(f"      Score   : {score_data['score']}")
                if score_data["game_score"]:
                    print(f"      Очки    : {score_data['game_score']}")

                match, created = save_to_db(match_data)
                processed.add(target_key)

                if match_id:
                    stats["collected_ids"].add(match_id)

                if match:
                    stats["saved"] += 1
                    if created:
                        stats["created"] += 1
                        print(f"      💾 CREATE: {match}")
                    else:
                        stats["updated"] += 1
                        print(
                            f"      💾 UPDATE: {match}  "
                            f"(ata_states={match.unique_game_states}, "
                            f"w1_40:0={match.w1_40_0_count}, "
                            f"w1_40:40={match.w1_40_40_count})"
                        )
                else:
                    stats["errors"] += 1
            else:
                processed.add(target_key)
                print(f"      ❌ URL не получен")
                stats["errors"] += 1

            try:
                driver.back()
                wait_for_list(driver, timeout=20)
                time.sleep(1.0)
            except Exception as e:
                print(f"      back error: {e} — перехожу по URL")
                try:
                    driver.get(URL_MAIN)
                    wait_for_list(driver, timeout=20)
                except Exception as e2:
                    print(f"      ❌ не удалось вернуться на список: {e2}")
                    break

    except Exception as e:
        print(f"💥 Критическая ошибка в run_cycle #{cycle_num}: {e}")

    finally:
        if driver:
            pid = None
            try:
                pid = driver.service.process.pid
            except Exception:
                pid = None
            try:
                driver.quit()
            except Exception:
                pass
            if pid:
                try:
                    os.kill(pid, signal.SIGKILL)
                except Exception:
                    pass
            try:
                subprocess.run(["pkill", "-9", "-f", TENNIS_PROFILE_DIR], check=False)
            except Exception:
                pass

    stats["duration"] = (datetime.now() - stats["started_at"]).total_seconds()
    return stats


# ═══════════════════════════════════════════════════════════
#  6. Обновление завершённых матчей в БД
# ═══════════════════════════════════════════════════════════
def mark_finished_matches(old_ids: set, new_ids: set) -> int:
    finished = old_ids - new_ids
    if not finished:
        print("   ✅ Все матчи из эталона ещё активны")
        return 0

    updated_count = 0

    try:
        finished_matches = TennisMatch.objects.filter(
            match_id__in=finished,
            match_active=True,
        )

        for m in finished_matches:
            try:
                print(f"\n   ─── [{m.match_id}] {m.w1_name} vs {m.w2_name}")
                print(f"       full_score_line : {m.full_score_line!r}")
                print(f"       ata_meta_secret : {m.ata_meta_secret!r}")
                print(f"       set1_history[-1]: {m.set1_history[-1] if m.set1_history else None!r}")
                print(f"       set2_history[-1]: {m.set2_history[-1] if m.set2_history else None!r}")
                print(f"       set3_history[-1]: {m.set3_history[-1] if m.set3_history else None!r}")
                print(f"       set4_history[-1]: {m.set4_history[-1] if m.set4_history else None!r}")
                print(f"       set5_history[-1]: {m.set5_history[-1] if m.set5_history else None!r}")

                # ★ FIX 1: новые ключи all_sets / set_score (было sets / score)
                parsed_line = m._parse_full_line(m.full_score_line)
                print(f"       _parse_full_line → all_sets={parsed_line['all_sets']!r} "
                      f"set_score={parsed_line['set_score']!r} "
                      f"game={parsed_line['game']!r}")

                m.match_active = False

                m.w1_total_games = m.compute_w1_total_games_from_line()
                m.w2_total_games = m.compute_w2_total_games_from_line()
                m.total_games = m.compute_total_games_from_line()

                m.ata_w1_min_coefficient_fixed = m.compute_ata_w1_min_coefficient_fixed()
                m.ata_w1_max_coefficient_fixed = m.compute_ata_w1_max_coefficient_fixed()
                m.ata_w2_min_coefficient_fixed = m.compute_ata_w2_min_coefficient_fixed()
                m.ata_w2_max_coefficient_fixed = m.compute_ata_w2_max_coefficient_fixed()

                m.ata_40_0  = m.compute_ata_40_0()
                m.ata_0_40  = m.compute_ata_0_40()
                m.ata_40_15 = m.compute_ata_40_15()
                m.ata_15_40 = m.compute_ata_15_40()
                m.ata_40_40 = m.compute_ata_40_40()

                m.save(update_fields=[
                    "match_active",
                    "w1_total_games", "w2_total_games", "total_games",
                    "ata_w1_min_coefficient_fixed", "ata_w1_max_coefficient_fixed",
                    "ata_w2_min_coefficient_fixed", "ata_w2_max_coefficient_fixed",
                    "ata_40_0", "ata_0_40", "ata_40_15", "ata_15_40", "ata_40_40",
                    "updated_at",
                ])

                print(f"       FROM_LINE: w1={m.w1_total_games}, "
                      f"w2={m.w2_total_games}, total={m.total_games}")
                print(f"       OLD      : w1={m.compute_w1_total_games()}, "
                      f"w2={m.compute_w2_total_games()}, "
                      f"total={m.compute_total_games()}")
                print(f"       match_active → {m.match_active}  (saved OK)")

                updated_count += 1

            except Exception as e:
                print(f"      ⚠️ ошибка закрытия {m.match_id}: {e}")

        print(f"\n   🏁 Завершено матчей: {updated_count}")
        return updated_count

    except Exception as e:
        print(f"   ❌ Ошибка обновления завершённых: {e}")
        return 0


# ═══════════════════════════════════════════════════════════
#  7. Главный цикл
# ═══════════════════════════════════════════════════════════
def main():
    setup_django()
    import_models()

    cleanup_zombie_chrome()

    try:
        total = TennisMatch.objects.count()
        active = TennisMatch.objects.filter(match_active=True).count()
        print(f"📊 В БД сейчас: {total} матчей (active={active})\n")
    except Exception as e:
        print(f"⚠️ Не удалось посчитать записи в БД: {e}")
        print(f"   Возможно, миграции не выполнены: python manage.py migrate\n")

    # ★ FIX 2: last_cycle_ids вместо накопления в set_new_ids
    set_old_ids     = set()    # эталон (снимок на пороге)
    last_cycle_ids  = set()    # ID из ПОСЛЕДНЕГО цикла
    cycle_counter   = 0
    cycle           = 0

    try:
        while True:
            cycle += 1
            cycle_counter += 1

            print("\n" + "═" * 62)
            print(f"  🔁 ЦИКЛ #{cycle} — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"  📊 Счётчик порога: {cycle_counter}/{CYCLE_THRESHOLD}")
            print(f"  📋 set_old_ids: {len(set_old_ids)}  |  "
                  f"last_cycle_ids: {len(last_cycle_ids)}")
            print("═" * 62)

            try:
                stats = run_cycle(cycle)
            except Exception as e:
                print(f"💥 Ошибка в цикле #{cycle}: {e}")
                print(f"⏳ Пауза {CYCLE_SLEEP} сек перед повтором...")
                time.sleep(CYCLE_SLEEP)
                continue

            collected = stats.get("collected_ids", set())
            last_cycle_ids = collected     # ★ ВСЕГДА = только текущий цикл

            print(f"\n📊 ЦИКЛ #{cycle} ЗАВЕРШЁН:")
            print(f"   Найдено:    {stats['found']}")
            print(f"   Сохранено:  {stats['saved']}")
            print(f"   ├─ новых:  {stats['created']}")
            print(f"   └─ обновл.: {stats['updated']}")
            print(f"   Ошибок:     {stats['errors']}")
            print(f"   Длительность: {int(stats['duration'])} сек")
            print(f"   ID в цикле: {len(collected)}")

            if cycle_counter >= CYCLE_THRESHOLD:
                print("\n" + "─" * 62)
                print(f"🔄 ДОСТИГНУТ ПОРОГ {CYCLE_THRESHOLD} ЦИКЛОВ")
                print(f"   Эталон (старый): {len(set_old_ids)} ID")
                print(f"   Последний цикл:  {len(last_cycle_ids)} ID")

                if set_old_ids:
                    mark_finished_matches(set_old_ids, last_cycle_ids)
                else:
                    print("   ℹ️ Первый проход — эталон создаётся без сравнения")

                set_old_ids = set(last_cycle_ids)   # ★ новый эталон
                cycle_counter = 0
                print(f"\n   🔄 Новый эталон: {len(set_old_ids)} ID")
                print(f"   Счётчик сброшен: 0/{CYCLE_THRESHOLD}")
                print("─" * 62)

            print(f"\n⏳ Пауза {CYCLE_SLEEP} сек до следующего цикла...")
            time.sleep(CYCLE_SLEEP)

    except KeyboardInterrupt:
        print(f"\n\n🛑 Остановлено пользователем после {cycle} циклов")
        print(f"   set_old_ids (эталон): {len(set_old_ids)}")
        print(f"   last_cycle_ids (текущий): {len(last_cycle_ids)}")
    finally:
        print("\n👋 Работа парсера завершена")


if __name__ == "__main__":
    main()