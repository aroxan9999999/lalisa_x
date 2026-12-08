#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VBet Hockey Live Parser → Django (PostgreSQL).
Модель: HockeyMatch (3 периода, total_goals).

Ключевое:
  • start_score   = full_score_line — пишется ОДИН РАЗ (в модели).
  • start_coefficient                — пишется ОДИН РАЗ (в модели).
  • Оба поля появляются в одном save() при первом парсинге,
    где есть и кэфы, и хотя бы один период.
  • Определение завершённых матчей — по двум спискам ID (эталон / текущие).
"""

import os
import sys
import time
import re
import signal
import subprocess        # ★ добавлено для pkill
from datetime import datetime

SETTINGS_MODULE = os.environ.get("DJANGO_SETTINGS_MODULE", "lalisa.settings")


def setup_django():
    try:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", SETTINGS_MODULE)
        import django
        django.setup()
        print(f"✅ Django инициализирован")
    except Exception as e:
        print(f"❌ Ошибка инициализации Django: {e}")
        sys.exit(1)


HockeyMatch = None


def import_models():
    global HockeyMatch
    try:
        from tenkecu.models import HockeyMatch as _HockeyMatch
        HockeyMatch = _HockeyMatch
        print(f"✅ Модель загружена: HockeyMatch")
    except Exception as e:
        print(f"❌ Ошибка импорта HockeyMatch: {e}")
        sys.exit(1)


from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

URL_MAIN = "https://sport.vbet.am/hy/sports/live/event-view/IceHockey"

SEL_ROW = ".sp-new-gamesListRow"
SEL_NAME = ".sp-new-gamesListInfoTeams"
SEL_TEAMS = ".sp-new-gamesListTeamsWrapper"
SEL_ODD = ".marketEventNewOdd"

SEL_SCORE_SETS = ".sp-new-versusScore__sets .sp-new-versusScore__set"
SEL_SCORE_MAIN = ".sp-new-versusScore__main p"

CYCLE_SLEEP = 60
MAX_ITER = 200
CYCLE_THRESHOLD = 5

# ★ Уникальный профиль для ХОККЕЯ — по нему убиваем только свои Chrome
HOCKEY_PROFILE_DIR = "/tmp/chrome_profile_hockey"


# ═══════════════════════════════════════════════════════════
#  Selenium helpers
# ═══════════════════════════════════════════════════════════
def make_driver():
    opts = Options()
    opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    # ★ Уникальный профиль для хоккея — для безопасного pkill
    opts.add_argument(f"--user-data-dir={HOCKEY_PROFILE_DIR}")
    opts.add_experimental_option("prefs", {
        "profile.managed_default_content_settings.images": 2,
        "profile.default_content_setting_values.notifications": 2,
    })
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    try:
        return webdriver.Chrome(options=opts)
    except Exception:
        # ★ Если webdriver.Chrome() упал — процессы уже могли стартовать
        # Убиваем ТОЛЬКО хоккейные Chrome по user-data-dir
        subprocess.run(
            ["pkill", "-9", "-f", HOCKEY_PROFILE_DIR],
            check=False
        )
        raise


def wait_for_list(driver, timeout=20):
    WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, SEL_ROW))
    )


def close_overlays(driver):
    try:
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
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


def click_and_wait_url(driver, row, timeout=5):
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
        try:
            driver.execute_script(
                "arguments[0].scrollIntoView({block:'center', behavior:'instant'});",
                el)
        except Exception:
            pass

        close_overlays(driver)

        if not try_native_click(driver, el):
            continue

        end = time.time() + timeout
        while time.time() < end:
            cur = driver.current_url.rstrip("/")
            if cur != original and cur.startswith(original):
                return driver.current_url
            time.sleep(0.1)

    return None


# ═══════════════════════════════════════════════════════════
#  ПАРСИНГ СТРОКИ ХОККЕЯ
# ═══════════════════════════════════════════════════════════
def parse_hockey_row(row):
    w1, w2 = "—", "—"
    w1o, w2o = "—", "—"
    periods_list = []
    score_str = "—"

    # 1. Имена
    try:
        names = row.find_elements(By.CSS_SELECTOR, SEL_NAME)
        if len(names) >= 1:
            w1 = (names[0].get_attribute("title") or names[0].text or "—").strip()
        if len(names) >= 2:
            w2 = (names[1].get_attribute("title") or names[1].text or "—").strip()
    except Exception:
        pass

    # 2. Кэфы
    try:
        odds = row.find_elements(By.CSS_SELECTOR, SEL_ODD)
        if len(odds) >= 1:
            w1o = (odds[0].text or "—").strip() or "—"
        if len(odds) >= 2:
            w2o = (odds[1].text or "—").strip() or "—"
    except Exception:
        pass

    # 3. Периоды
    try:
        set_blocks = row.find_elements(By.CSS_SELECTOR, SEL_SCORE_SETS)
        for block in set_blocks:
            ps = block.find_elements(By.TAG_NAME, "p")
            if len(ps) >= 2:
                a = (ps[0].text or "").strip()
                b = (ps[1].text or "").strip()
                if a and b:
                    periods_list.append(f"{a}:{b}")
    except Exception:
        pass

    # 4. Общий счёт
    try:
        main_ps = row.find_elements(By.CSS_SELECTOR, SEL_SCORE_MAIN)
        if len(main_ps) >= 2:
            a = (main_ps[0].text or "").strip()
            b = (main_ps[1].text or "").strip()
            if a and b:
                score_str = f"{a}:{b}"
    except Exception:
        pass

    periods_str = " ".join(periods_list)
    full_score_line = f"{periods_str} | {score_str}".strip()

    return {
        "w1_name": w1,
        "w2_name": w2,
        "w1_odds": w1o,
        "w2_odds": w2o,
        "full_score_line": full_score_line,
        "periods_list": periods_list,
    }


# ═══════════════════════════════════════════════════════════
#  СОХРАНЕНИЕ В БД
# ═══════════════════════════════════════════════════════════
def save_to_db(match_data: dict):
    match_id = match_data.get("match_id")
    if not match_id:
        return None, False

    try:
        match, created = HockeyMatch.objects.get_or_create(
            match_id=match_id,
            defaults={
                "w1_name": match_data.get("w1_name") or "—",
                "w2_name": match_data.get("w2_name") or "—",
                "url": match_data.get("url"),
            }
        )
        # Вся логика (start_score, start_coefficient, periods, score) — в модели.
        match.update_from_parse(match_data)
        match.save()
        return match, created
    except Exception as e:
        print(f"      ❌ ошибка сохранения в БД ({match_id}): {e}")
        return None, False


# ═══════════════════════════════════════════════════════════
#  ★ Зачистка зомби-Chrome ТОЛЬКО хоккея (новая функция)
# ═══════════════════════════════════════════════════════════
def cleanup_zombie_chrome():
    """Убивает осиротевшие Chrome ХОККЕЯ от предыдущего запуска."""
    try:
        subprocess.run(
            ["pkill", "-9", "-f", HOCKEY_PROFILE_DIR],
            check=False
        )
    except Exception as e:
        print(f"⚠️ cleanup_zombie_chrome: {e}")


# ═══════════════════════════════════════════════════════════
#  ОДИН ПРОХОД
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
            print("✅ Список загружен")
        except Exception as e:
            print(f"❌ Не дождались списка: {e}")
            return stats

        iteration = 0
        no_new_at_bottom = 0

        while iteration < MAX_ITER:
            iteration += 1

            if not driver.current_url.rstrip("/").startswith(URL_MAIN.rstrip("/")):
                print("⚠️ Ушли со списка — возвращаемся")
                driver.get(URL_MAIN)
                wait_for_list(driver)
                time.sleep(0.5)

            try:
                rows = driver.find_elements(By.CSS_SELECTOR, SEL_ROW)
            except Exception:
                time.sleep(1)
                continue

            if not rows:
                time.sleep(1)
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
                    time.sleep(1)
                else:
                    no_new_at_bottom = 0
                    driver.execute_script("window.scrollBy(0, 500);")
                    time.sleep(0.6)
                continue

            no_new_at_bottom = 0
            num = stats["found"] + 1
            stats["found"] += 1

            data = parse_hockey_row(target_row)

            detail_url = click_and_wait_url(driver, target_row, timeout=5)
            match_id = extract_match_id(detail_url) if detail_url else None

            if match_id:
                data["match_id"] = match_id
                data["url"] = detail_url

                match, created = save_to_db(data)
                processed.add(target_key)
                stats["collected_ids"].add(match_id)

                if match:
                    stats["saved"] += 1
                    if created:
                        stats["created"] += 1
                    else:
                        stats["updated"] += 1

                    print(f"\n[ATC: {num}]")
                    print(f"      W1 name : {data['w1_name']}")
                    print(f"      W2 name : {data['w2_name']}")
                    print(f"      Коэф W1 : {data['w1_odds']}")
                    print(f"      Коэф W2 : {data['w2_odds']}")
                    print(f"      Периоды : {data['periods_list']}")
                    print(f"      FULL    : {data['full_score_line']}")
                    print(f"      🆔 ID   : {match_id}  (saved)")
                else:
                    stats["errors"] += 1
                    print(f"\n[ATC: {num}] ❌ SAVE ERROR")
            else:
                processed.add(target_key)
                stats["errors"] += 1
                print(f"\n[ATC: {num}] ❌ NO ID")

            try:
                driver.back()
                end = time.time() + 5
                while time.time() < end:
                    if driver.current_url.rstrip("/").startswith(URL_MAIN.rstrip("/")):
                        break
                    time.sleep(0.1)
                time.sleep(0.3)
            except Exception:
                try:
                    driver.get(URL_MAIN)
                    wait_for_list(driver)
                except Exception:
                    break

    except Exception as e:
        print(f"💥 Критическая ошибка в run_cycle #{cycle_num}: {e}")

    finally:
        # ★ ГАРАНТИРОВАННОЕ убийство Chrome ТОЛЬКО этого парсера (хоккей)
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
            # ★ FALLBACK: добиваем только хоккейные Chrome по user-data-dir
            try:
                subprocess.run(
                    ["pkill", "-9", "-f", HOCKEY_PROFILE_DIR],
                    check=False
                )
            except Exception:
                pass

    stats["duration"] = (datetime.now() - stats["started_at"]).total_seconds()
    return stats


# ═══════════════════════════════════════════════════════════
#  ЗАВЕРШЕНИЕ МАТЧЕЙ
# ═══════════════════════════════════════════════════════════
def mark_finished_matches(old_ids: set, new_ids: set) -> int:
    finished = old_ids - new_ids
    if not finished:
        print("   ✅ Все матчи ещё активны")
        return 0

    updated_count = 0
    try:
        finished_matches = HockeyMatch.objects.filter(
            match_id__in=finished,
            match_active=True,
        )
        for m in finished_matches:
            try:
                m.match_active = False
                m.compute_totals()
                m.save()
                updated_count += 1
                print(f"      - {m.match_id} закрыт (total={m.total_goals}, "
                      f"w1={m.w1_total_goals}, w2={m.w2_total_goals})")
            except Exception as e:
                print(f"      ⚠️ ошибка закрытия {m.match_id}: {e}")
        print(f"   🏁 Завершено матчей: {updated_count}")
        return updated_count
    except Exception as e:
        print(f"   ❌ Ошибка обновления завершённых: {e}")
        return 0


# ═══════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════
def main():
    setup_django()
    import_models()

    # ★ Зачистка зомби от предыдущего запуска (только хоккей)
    cleanup_zombie_chrome()

    try:
        total = HockeyMatch.objects.count()
        active = HockeyMatch.objects.filter(match_active=True).count()
        print(f"📊 В БД: {total} матчей (active={active})\n")
    except Exception as e:
        print(f"⚠️ Не удалось посчитать записи в БД: {e}")

    set_old_ids = set()
    set_new_ids = set()
    cycle_counter = 0
    cycle = 0

    try:
        while True:
            cycle += 1
            cycle_counter += 1

            print("\n" + "═" * 62)
            print(f"  🔁 ЦИКЛ #{cycle} — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"  📊 Порог: {cycle_counter}/{CYCLE_THRESHOLD}")
            print(f"  📋 old={len(set_old_ids)}  new={len(set_new_ids)}")
            print("═" * 62)

            try:
                stats = run_cycle(cycle)
            except Exception as e:
                print(f"💥 Ошибка в цикле #{cycle}: {e}")
                time.sleep(CYCLE_SLEEP)
                continue

            collected = stats.get("collected_ids", set())
            set_new_ids.update(collected)

            print(f"\n📊 ЦИКЛ #{cycle}: найдено={stats['found']}  "
                  f"новых={stats['created']}  обновл={stats['updated']}  "
                  f"ошибок={stats['errors']}  время={int(stats['duration'])} сек  "
                  f"ID={len(collected)}")

            if cycle_counter >= CYCLE_THRESHOLD:
                print("\n" + "─" * 62)
                print(f"🔄 ПОРОГ {CYCLE_THRESHOLD} ЦИКЛОВ: old={len(set_old_ids)}  new={len(set_new_ids)}")

                if set_old_ids:
                    mark_finished_matches(set_old_ids, set_new_ids)
                else:
                    print("   ℹ️ Первый проход — эталон без сравнения")

                set_old_ids = set_new_ids
                set_new_ids = set()
                cycle_counter = 0
                print(f"   🔄 Новый эталон: {len(set_old_ids)}  Счётчик сброшен.")
                print("─" * 62)

            print(f"\n⏳ Пауза {CYCLE_SLEEP} сек...")
            time.sleep(CYCLE_SLEEP)

    except KeyboardInterrupt:
        print(f"\n\n🛑 Остановлено после {cycle} циклов")
    finally:
        print("\n👋 Работа парсера завершена")


if __name__ == "__main__":
    main()