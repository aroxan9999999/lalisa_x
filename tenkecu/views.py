from django.shortcuts import render, get_object_or_404
from django.db.models import Min, Max, Q, Count
from .models import TennisMatch, VolleyballMatch, HockeyMatch
from django.http import JsonResponse
from django.db.models.functions import Lower


def tennis_list(request):
    """
    Список всех АКТИВНЫХ матчей.
    Для каждого матча — статистика из ЗАВЕРШЁННЫХ матчей тех же игроков (H2H).
    Плюс общая статистика по всей базе завершённых матчей.
    """
    # 1. Live-матчи для списка
    matches = list(
        TennisMatch.objects
        .filter(match_active=True)
        .order_by("-created_at")[:99]
    )

    # 2. Глобальная статистика по ВСЕМ завершённым матчам
    finished = TennisMatch.objects.filter(match_active=False)
    global_stats = finished.aggregate(
        min_total=Min('total_games'),
        max_total=Max('total_games'),
        min_w1=Min('w1_total_games'),
        max_w1=Max('w1_total_games'),
        min_w2=Min('w2_total_games'),
        max_w2=Max('w2_total_games'),
    )
    finished_total = finished.count()

    # 3. Для каждого live-матча — min/max из завершённых H2H этих же игроков
    for m in matches:
        h2h_finished = finished.filter(
            Q(w1_name=m.w1_name, w2_name=m.w2_name) |
            Q(w1_name=m.w2_name, w2_name=m.w1_name)
        )

        stats = h2h_finished.aggregate(
            cnt=Count('id'),
            min_total=Min('total_games'),
            max_total=Max('total_games'),
            min_w1=Min('w1_total_games'),
            max_w1=Max('w1_total_games'),
            min_w2=Min('w2_total_games'),
            max_w2=Max('w2_total_games'),
        )


        m.h2h_count = stats['cnt']
        m.h2h_min_total = stats['min_total']
        m.h2h_max_total = stats['max_total']
        m.h2h_min_w1 = stats['min_w1']
        m.h2h_max_w1 = stats['max_w1']
        m.h2h_min_w2 = stats['min_w2']
        m.h2h_max_w2 = stats['max_w2']

    return render(request, "tennis.html", {
        "matches": matches,
        "total": len(matches),
        "global_stats": global_stats,
        "finished_count": finished_total,
        # ★ full_score_line — доступен в шаблоне как {{ full_score_line }}
        # (для каждого матча — свой, но если нужен "общий" — это последний live-матч)
        "full_score_line": matches[0].full_score_line if matches else None,
    })


def tennis_history(request, match_id):
    """
    JSON для модалки History.

    Берём match по match_id → w1_name, w2_name этого матча.

    Возвращает два НЕ ПЕРЕСЕКАЮЩИХСЯ списка (оба — без фильтра match_active):

    1. h2h — ТОЛЬКО матчи, где участвовали w1 И w2
       (оба, в любом порядке).

    2. matches — ВСЕ матчи, где участвовал w1 ИЛИ w2
       (любой из двух), НО исключая те, что попали в h2h.

    Поиск — по lower() (без учёта регистра).

    Поля каждого матча:
      w1_name, w2_name, start_score,
      start_coefficient, full_score_line.
    """
    current = get_object_or_404(TennisMatch, match_id=match_id)

    w1_lower = (current.w1_name or "").lower()
    w2_lower = (current.w2_name or "").lower()

    # ─── 1. h2h: w1 И w2 (оба, в любом порядке) ───
    h2h_qs = TennisMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower, w2_low=w2_lower) |
        Q(w1_low=w2_lower, w2_low=w1_lower)
    ).order_by("-updated_at")

    # Собираем id матчей, которые попали в h2h — чтобы исключить из matches
    h2h_ids = set(h2h_qs.values_list("id", flat=True))

    # ─── 2. matches: w1 ИЛИ w2, НО НЕ h2h ───
    matches_qs = TennisMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower) | Q(w2_low=w1_lower) |
        Q(w1_low=w2_lower) | Q(w2_low=w2_lower)
    ).exclude(id__in=h2h_ids).order_by("-updated_at")

    def serialize(m):
        return {
            "w1_name": m.w1_name,
            "w2_name": m.w2_name,
            "start_score": m.start_score,
            "start_coefficient": m.start_coefficient,
            "full_score_line": m.full_score_line,
        }

    matches_data = [serialize(m) for m in matches_qs]
    h2h_data = [serialize(m) for m in h2h_qs]

    return JsonResponse({
        "matches": matches_data,
        "total": len(matches_data),
        "h2h": h2h_data,
        "h2h_total": len(h2h_data),
    })


def tennis_history_export(request, match_id):
    """
    JSON для кнопки "Copy All" в модалке History.

    Возвращает два НЕ ПЕРЕСЕКАЮЩИХСЯ списка:
    1. h2h — до 10 последних матчей (по created_at), где w1 И w2.
    2. matches — до 25 последних матчей (по created_at), где w1 ИЛИ w2 (но не h2h).

    Поля каждого матча — все поля модели TennisMatch,
    КРОМЕ url, updated_at, match_active, match_wins.
    """
    current = get_object_or_404(TennisMatch, match_id=match_id)

    w1_lower = (current.w1_name or "").lower()
    w2_lower = (current.w2_name or "").lower()

    # ─── 1. h2h: w1 И w2 (оба, в любом порядке) ───
    h2h_qs = TennisMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower, w2_low=w2_lower) |
        Q(w1_low=w2_lower, w2_low=w1_lower)
    ).order_by("-created_at")  # Сначала самые свежие записи

    # Получаем ID матчей h2h, чтобы исключить их из блока matches
    h2h_ids = set(h2h_qs.values_list("id", flat=True))

    # ─── 2. matches: w1 ИЛИ w2, НО НЕ h2h ───
    matches_qs = TennisMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower) | Q(w2_low=w1_lower) |
        Q(w1_low=w2_lower) | Q(w2_low=w2_lower)
    ).exclude(id__in=h2h_ids).order_by("-created_at")  # Сначала самые свежие записи

    # ★ Считаем ОБЩЕЕ количество (быстрый SQL COUNT)
    total_matches = matches_qs.count()
    total_h2h = h2h_qs.count()

    # ★ Берем только первые 25 и 10 (быстрый SQL LIMIT)
    matches_limited = matches_qs[:25]
    h2h_limited = h2h_qs[:10]

    def serialize(m):
        return {
            "match_id": m.match_id,

            "w1_name": m.w1_name,
            "w2_name": m.w2_name,

            "w1_odds": m.w1_odds,
            "w2_odds": m.w2_odds,
            "start_coefficient": m.start_coefficient,
            "w1_coefficients": m.w1_coefficients,
            "w2_coefficients": m.w2_coefficients,

            "start_score": m.start_score,

            "set1_history": m.set1_history,
            "set2_history": m.set2_history,
            "set3_history": m.set3_history,
            "set4_history": m.set4_history,
            "set5_history": m.set5_history,

            "score": m.score,
            "current_game_score": m.current_game_score,
            "full_score_line": m.full_score_line,

            "ata_meta_secret": m.ata_meta_secret,

            "ata_40_0": m.ata_40_0,
            "ata_0_40": m.ata_0_40,
            "ata_40_15": m.ata_40_15,
            "ata_15_40": m.ata_15_40,
            "ata_40_40": m.ata_40_40,

            "total_games": m.total_games,
            "w1_total_games": m.w1_total_games,
            "w2_total_games": m.w2_total_games,

            "ata_w1_min_coefficient_fixed": (
                float(m.ata_w1_min_coefficient_fixed)
                if m.ata_w1_min_coefficient_fixed is not None else None
            ),
            "ata_w1_max_coefficient_fixed": (
                float(m.ata_w1_max_coefficient_fixed)
                if m.ata_w1_max_coefficient_fixed is not None else None
            ),
            "ata_w2_min_coefficient_fixed": (
                float(m.ata_w2_min_coefficient_fixed)
                if m.ata_w2_min_coefficient_fixed is not None else None
            ),
            "ata_w2_max_coefficient_fixed": (
                float(m.ata_w2_max_coefficient_fixed)
                if m.ata_w2_max_coefficient_fixed is not None else None
            ),

            "match_start_date": (
                m.match_start_date.isoformat()
                if m.match_start_date else None
            ),

            "created_at": (
                m.created_at.isoformat() if m.created_at else None
            ),
        }

    matches_data = [serialize(m) for m in matches_limited]
    h2h_data = [serialize(m) for m in h2h_limited]

    return JsonResponse({
        "matches": matches_data,
        "total": total_matches,                 # Общее количество (например, 1000)
        "returned_matches": len(matches_data),  # Отдано в JSON (25)

        "h2h": h2h_data,
        "h2h_total": total_h2h,                 # Общее количество h2h
        "returned_h2h": len(h2h_data),          # Отдано в JSON (10)
    })




def volleyball_list(request):
    """
    Список всех АКТИВНЫХ волейбольных матчей.
    Для каждого матча — статистика из ЗАВЕРШЁННЫХ матчей тех же команд (H2H).
    Плюс общая статистика по всей базе завершённых матчей.
    """
    # 1. Live-матчи для списка
    matches = list(
        VolleyballMatch.objects
        .filter(match_active=True)
        .order_by("-created_at")[:99]
    )

    # 2. Глобальная статистика по ВСЕМ завершённым матчам
    finished = VolleyballMatch.objects.filter(match_active=False)
    global_stats = finished.aggregate(
        min_total=Min('total_points'),
        max_total=Max('total_points'),
        min_w1=Min('w1_total_points'),
        max_w1=Max('w1_total_points'),
        min_w2=Min('w2_total_points'),
        max_w2=Max('w2_total_points'),
    )
    finished_total = finished.count()

    # 3. Для каждого live-матча — min/max из завершённых H2H этих же команд
    for m in matches:
        h2h_finished = finished.filter(
            Q(w1_name=m.w1_name, w2_name=m.w2_name) |
            Q(w1_name=m.w2_name, w2_name=m.w1_name)
        )

        stats = h2h_finished.aggregate(
            cnt=Count('id'),
            min_total=Min('total_points'),
            max_total=Max('total_points'),
            min_w1=Min('w1_total_points'),
            max_w1=Max('w1_total_points'),
            min_w2=Min('w2_total_points'),
            max_w2=Max('w2_total_points'),
        )

        m.h2h_count = stats['cnt']
        m.h2h_min_total = stats['min_total']
        m.h2h_max_total = stats['max_total']
        m.h2h_min_w1 = stats['min_w1']
        m.h2h_max_w1 = stats['max_w1']
        m.h2h_min_w2 = stats['min_w2']
        m.h2h_max_w2 = stats['max_w2']

    return render(request, "volleyball.html", {
        "matches": matches,
        "total": len(matches),
        "global_stats": global_stats,
        "finished_count": finished_total,
    })


def volleyball_history(request, match_id):
    """
    JSON для модалки History (волейбол).

    Берём match по match_id → w1_name, w2_name этого матча.

    Возвращает два НЕ ПЕРЕСЕКАЮЩИХСЯ списка (оба — без фильтра match_active):

    1. h2h — ТОЛЬКО матчи, где участвовали w1 И w2
       (оба, в любом порядке).

    2. matches — ВСЕ матчи, где участвовал w1 ИЛИ w2
       (любой из двух), НО исключая те, что попали в h2h.

    Поиск — по lower() (без учёта регистра).

    Поля каждого матча:
      w1_name, w2_name, start_score,
      start_coefficient, full_score_line.
    """
    current = get_object_or_404(VolleyballMatch, match_id=match_id)

    w1_lower = (current.w1_name or "").lower()
    w2_lower = (current.w2_name or "").lower()

    # ─── 1. h2h: w1 И w2 (оба, в любом порядке) ───
    h2h_qs = VolleyballMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower, w2_low=w2_lower) |
        Q(w1_low=w2_lower, w2_low=w1_lower)
    ).order_by("-updated_at")

    # Собираем id матчей, которые попали в h2h — чтобы исключить из matches
    h2h_ids = set(h2h_qs.values_list("id", flat=True))

    # ─── 2. matches: w1 ИЛИ w2, НО НЕ h2h ───
    matches_qs = VolleyballMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower) | Q(w2_low=w1_lower) |
        Q(w1_low=w2_lower) | Q(w2_low=w2_lower)
    ).exclude(id__in=h2h_ids).order_by("-updated_at")

    def serialize(m):
        return {
            "w1_name": m.w1_name,
            "w2_name": m.w2_name,
            "start_score": m.start_score,
            "start_coefficient": m.start_coefficient,
            "full_score_line": m.full_score_line,
        }

    matches_data = [serialize(m) for m in matches_qs]
    h2h_data = [serialize(m) for m in h2h_qs]

    return JsonResponse({
        "matches": matches_data,
        "total": len(matches_data),
        "h2h": h2h_data,
        "h2h_total": len(h2h_data),
    })



def volleyball_history_export(request, match_id):
    """
    JSON для кнопки "Copy All" в модалке History (волейбол).

    Возвращает два НЕ ПЕРЕСЕКАЮЩИХСЯ списка:
    1. h2h — до 10 последних матчей (по created_at), где w1 И w2.
    2. matches — до 25 последних матчей (по created_at), где w1 ИЛИ w2 (но не h2h).

    Поля каждого матча — все поля модели VolleyballMatch,
    КРОМЕ url, updated_at, match_active.
    """
    current = get_object_or_404(VolleyballMatch, match_id=match_id)

    w1_lower = (current.w1_name or "").lower()
    w2_lower = (current.w2_name or "").lower()

    # ─── 1. h2h: w1 И w2 (оба, в любом порядке) ───
    h2h_qs = VolleyballMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower, w2_low=w2_lower) |
        Q(w1_low=w2_lower, w2_low=w1_lower)
    ).order_by("-created_at")

    h2h_ids = set(h2h_qs.values_list("id", flat=True))

    # ─── 2. matches: w1 ИЛИ w2, НО НЕ h2h ───
    matches_qs = VolleyballMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower) | Q(w2_low=w1_lower) |
        Q(w1_low=w2_lower) | Q(w2_low=w2_lower)
    ).exclude(id__in=h2h_ids).order_by("-created_at")

    total_matches = matches_qs.count()
    total_h2h = h2h_qs.count()

    matches_limited = matches_qs[:25]
    h2h_limited = h2h_qs[:10]

    def serialize(m):
        return {
            "match_id": m.match_id,

            "w1_name": m.w1_name,
            "w2_name": m.w2_name,

            "w1_odds": m.w1_odds,
            "w2_odds": m.w2_odds,
            "start_coefficient": m.start_coefficient,
            "w1_coefficients": m.w1_coefficients,
            "w2_coefficients": m.w2_coefficients,

            "start_score": m.start_score,

            "set1_history": m.set1_history,
            "set2_history": m.set2_history,
            "set3_history": m.set3_history,
            "set4_history": m.set4_history,
            "set5_history": m.set5_history,

            "score": m.score,
            "full_score_line": m.full_score_line,

            # ★ волейбольные тоталы (вместо total_games и т.д.)
            "total_points": m.total_points,
            "w1_total_points": m.w1_total_points,
            "w2_total_points": m.w2_total_points,

            "match_start_date": (
                m.match_start_date.isoformat()
                if m.match_start_date else None
            ),

            "created_at": (
                m.created_at.isoformat() if m.created_at else None
            ),
        }

    matches_data = [serialize(m) for m in matches_limited]
    h2h_data = [serialize(m) for m in h2h_limited]

    return JsonResponse({
        "matches": matches_data,
        "total": total_matches,
        "returned_matches": len(matches_data),

        "h2h": h2h_data,
        "h2h_total": total_h2h,
        "returned_h2h": len(h2h_data),
    })




def hockey_list(request):
    """
    Список всех АКТИВНЫХ хоккейных матчей.
    Для каждого матча — статистика из ЗАВЕРШЁННЫХ матчей тех же команд (H2H).
    Плюс общая статистика по всей базе завершённых матчей.
    """
    # 1. Live-матчи для списка
    matches = list(
        HockeyMatch.objects
        .filter(match_active=True)
        .order_by("-created_at")[:99]
    )

    # 2. Глобальная статистика по ВСЕМ завершённым матчам
    finished = HockeyMatch.objects.filter(match_active=False)
    global_stats = finished.aggregate(
        min_total=Min('total_goals'),
        max_total=Max('total_goals'),
        min_w1=Min('w1_total_goals'),
        max_w1=Max('w1_total_goals'),
        min_w2=Min('w2_total_goals'),
        max_w2=Max('w2_total_goals'),
    )
    finished_total = finished.count()

    # 3. Для каждого live-матча — min/max из завершённых H2H этих же команд
    for m in matches:
        h2h_finished = finished.filter(
            Q(w1_name=m.w1_name, w2_name=m.w2_name) |
            Q(w1_name=m.w2_name, w2_name=m.w1_name)
        )

        stats = h2h_finished.aggregate(
            cnt=Count('id'),
            min_total=Min('total_goals'),
            max_total=Max('total_goals'),
            min_w1=Min('w1_total_goals'),
            max_w1=Max('w1_total_goals'),
            min_w2=Min('w2_total_goals'),
            max_w2=Max('w2_total_goals'),
        )

        m.h2h_count = stats['cnt']
        m.h2h_min_total = stats['min_total']
        m.h2h_max_total = stats['max_total']
        m.h2h_min_w1 = stats['min_w1']
        m.h2h_max_w1 = stats['max_w1']
        m.h2h_min_w2 = stats['min_w2']
        m.h2h_max_w2 = stats['max_w2']

    return render(request, "hockey.html", {
        "matches": matches,
        "total": len(matches),
        "global_stats": global_stats,
        "finished_count": finished_total,
    })



def hockey_history(request, match_id):
    """
    JSON для модалки History (хоккей).

    Берём match по match_id → w1_name, w2_name этого матча.

    Возвращает два НЕ ПЕРЕСЕКАЮЩИХСЯ списка (оба — без фильтра match_active):

    1. h2h — ТОЛЬКО матчи, где участвовали w1 И w2
       (оба, в любом порядке).

    2. matches — ВСЕ матчи, где участвовал w1 ИЛИ w2
       (любой из двух), НО исключая те, что попали в h2h.

    Поиск — по lower() (без учёта регистра).

    Поля каждого матча:
      w1_name, w2_name, start_score,
      start_coefficient, full_score_line.
    """
    current = get_object_or_404(HockeyMatch, match_id=match_id)

    w1_lower = (current.w1_name or "").lower()
    w2_lower = (current.w2_name or "").lower()

    # ─── 1. h2h: w1 И w2 (оба, в любом порядке) ───
    h2h_qs = HockeyMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower, w2_low=w2_lower) |
        Q(w1_low=w2_lower, w2_low=w1_lower)
    ).order_by("-updated_at")

    # Собираем id матчей, которые попали в h2h — чтобы исключить из matches
    h2h_ids = set(h2h_qs.values_list("id", flat=True))

    # ─── 2. matches: w1 ИЛИ w2, НО НЕ h2h ───
    matches_qs = HockeyMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower) | Q(w2_low=w1_lower) |
        Q(w1_low=w2_lower) | Q(w2_low=w2_lower)
    ).exclude(id__in=h2h_ids).order_by("-updated_at")

    def serialize(m):
        return {
            "w1_name": m.w1_name,
            "w2_name": m.w2_name,
            "start_score": m.start_score,
            "start_coefficient": m.start_coefficient,
            "full_score_line": m.full_score_line,
        }

    matches_data = [serialize(m) for m in matches_qs]
    h2h_data = [serialize(m) for m in h2h_qs]

    return JsonResponse({
        "matches": matches_data,
        "total": len(matches_data),
        "h2h": h2h_data,
        "h2h_total": len(h2h_data),
    })


def hockey_history_export(request, match_id):
    """
    JSON для кнопки "Copy All" в модалке History (хоккей).

    Возвращает два НЕ ПЕРЕСЕКАЮЩИХСЯ списка:
    1. h2h — до 10 последних матчей (по created_at), где w1 И w2.
    2. matches — до 25 последних матчей (по created_at), где w1 ИЛИ w2 (но не h2h).

    Поля каждого матча — все поля модели HockeyMatch,
    КРОМЕ url, updated_at, match_active.
    """
    current = get_object_or_404(HockeyMatch, match_id=match_id)

    w1_lower = (current.w1_name or "").lower()
    w2_lower = (current.w2_name or "").lower()

    # ─── 1. h2h: w1 И w2 (оба, в любом порядке) ───
    h2h_qs = HockeyMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower, w2_low=w2_lower) |
        Q(w1_low=w2_lower, w2_low=w1_lower)
    ).order_by("-created_at")

    h2h_ids = set(h2h_qs.values_list("id", flat=True))

    # ─── 2. matches: w1 ИЛИ w2, НО НЕ h2h ───
    matches_qs = HockeyMatch.objects.annotate(
        w1_low=Lower("w1_name"),
        w2_low=Lower("w2_name"),
    ).filter(
        Q(w1_low=w1_lower) | Q(w2_low=w1_lower) |
        Q(w1_low=w2_lower) | Q(w2_low=w2_lower)
    ).exclude(id__in=h2h_ids).order_by("-created_at")

    total_matches = matches_qs.count()
    total_h2h = h2h_qs.count()

    matches_limited = matches_qs[:25]
    h2h_limited = h2h_qs[:10]

    def serialize(m):
        return {
            "match_id": m.match_id,

            "w1_name": m.w1_name,
            "w2_name": m.w2_name,

            "w1_odds": m.w1_odds,
            "w2_odds": m.w2_odds,
            "start_coefficient": m.start_coefficient,
            "w1_coefficients": m.w1_coefficients,
            "w2_coefficients": m.w2_coefficients,

            "start_score": m.start_score,

            "period1_history": m.period1_history,
            "period2_history": m.period2_history,
            "period3_history": m.period3_history,

            "score": m.score,
            "full_score_line": m.full_score_line,

            # ★ хоккейные тоталы
            "total_goals": m.total_goals,
            "w1_total_goals": m.w1_total_goals,
            "w2_total_goals": m.w2_total_goals,

            "match_start_date": (
                m.match_start_date.isoformat()
                if m.match_start_date else None
            ),

            "created_at": (
                m.created_at.isoformat() if m.created_at else None
            ),
        }

    matches_data = [serialize(m) for m in matches_limited]
    h2h_data = [serialize(m) for m in h2h_limited]

    return JsonResponse({
        "matches": matches_data,
        "total": total_matches,
        "returned_matches": len(matches_data),

        "h2h": h2h_data,
        "h2h_total": total_h2h,
        "returned_h2h": len(h2h_data),
    })