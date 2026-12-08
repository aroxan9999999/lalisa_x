from django.db import models
from django.utils import timezone

from django.db import models
from django.utils import timezone


from django.db import models
from django.utils import timezone


class TennisMatch(models.Model):
    # ═══════════════════════════════════════════════════════════
    #  Идентификация
    # ═══════════════════════════════════════════════════════════
    match_id = models.CharField(max_length=50, unique=True, db_index=True)
    url = models.URLField(max_length=2000, null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Участники
    # ═══════════════════════════════════════════════════════════
    w1_name = models.CharField(max_length=255)
    w2_name = models.CharField(max_length=255)

    # ═══════════════════════════════════════════════════════════
    #  Коэффициенты
    # ═══════════════════════════════════════════════════════════
    w1_odds = models.CharField(max_length=20, null=True, blank=True)
    w2_odds = models.CharField(max_length=20, null=True, blank=True)
    start_coefficient = models.CharField(max_length=100, null=True, blank=True)
    w1_coefficients = models.JSONField(default=list, blank=True)
    w2_coefficients = models.JSONField(default=list, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Стартовое состояние
    # ═══════════════════════════════════════════════════════════
    start_score = models.CharField(max_length=100, null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  История сетов
    #  Завершённые сеты: ["6:4"]            — финал, без очков
    #  Активный сет:     ["3:2 [15:40]", ...] — по записи на гейм
    #                                            (очки перезаписываются)
    # ═══════════════════════════════════════════════════════════
    set1_history = models.JSONField(default=list, blank=True)
    set2_history = models.JSONField(default=list, blank=True)
    set3_history = models.JSONField(default=list, blank=True)
    set4_history = models.JSONField(default=list, blank=True)
    set5_history = models.JSONField(default=list, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Текущий счёт
    #  score              = СЧЁТ ПО СЕТАМ (parsed["score"]) — "0:1"
    #  current_game_score = очки активного гейма — "15:40"
    #  full_score_line    = "<все сеты> | <счёт по сетам> | <очки>"
    # ═══════════════════════════════════════════════════════════
    score = models.CharField(max_length=50, null=True, blank=True)
    current_game_score = models.CharField(max_length=20, null=True, blank=True)
    full_score_line = models.TextField(null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  ★ Уникальные состояния игры
    # ═══════════════════════════════════════════════════════════
    ata_meta_secret = models.JSONField(
        default=list, blank=True,
        help_text='Уникальные full_score_line в моменты 40:0/0:40/40:15/15:40/40:40'
    )

    # ═══════════════════════════════════════════════════════════
    #  ★ Кэш-счётчики
    # ═══════════════════════════════════════════════════════════
    ata_40_0  = models.PositiveIntegerField(null=True, blank=True, default=None)
    ata_0_40  = models.PositiveIntegerField(null=True, blank=True, default=None)
    ata_40_15 = models.PositiveIntegerField(null=True, blank=True, default=None)
    ata_15_40 = models.PositiveIntegerField(null=True, blank=True, default=None)
    ata_40_40 = models.PositiveIntegerField(null=True, blank=True, default=None)

    total_games    = models.PositiveIntegerField(null=True, blank=True, default=None)
    w1_total_games = models.PositiveIntegerField(null=True, blank=True, default=None)
    w2_total_games = models.PositiveIntegerField(null=True, blank=True, default=None)

    # ═══════════════════════════════════════════════════════════
    #  Коэффициенты min/max (при завершении)
    # ═══════════════════════════════════════════════════════════
    ata_w1_min_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True, default=None)
    ata_w1_max_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True, default=None)
    ata_w2_min_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True, default=None)
    ata_w2_max_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3, null=True, blank=True, default=None)

    # ═══════════════════════════════════════════════════════════
    #  Мета матча
    # ═══════════════════════════════════════════════════════════
    match_active = models.BooleanField(default=True, db_index=True)
    match_start_date = models.DateTimeField(null=True, blank=True)
    match_wins = models.CharField(max_length=255, null=True, blank=True, default=None)

    # ═══════════════════════════════════════════════════════════
    #  Служебное
    # ═══════════════════════════════════════════════════════════
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tennis_matches"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["match_active"]),
            models.Index(fields=["match_start_date"]),
        ]

    def __str__(self):
        return f"[{self.match_id}] {self.w1_name} vs {self.w2_name}"

    # ═══════════════════════════════════════════════════════════
    #  КОНСТАНТЫ
    # ═══════════════════════════════════════════════════════════
    INTERESTING_GAME_SCORES = {"40:0", "0:40", "40:15", "15:40", "40:40"}

    # ═══════════════════════════════════════════════════════════
    #  Properties (на лету)
    # ═══════════════════════════════════════════════════════════
    @property
    def w1_40_0_count(self) -> int:
        return self.compute_ata_40_0()

    @property
    def w2_40_0_count(self) -> int:
        return self.compute_ata_0_40()

    @property
    def w1_40_15_count(self) -> int:
        return self.compute_ata_40_15()

    @property
    def w2_40_15_count(self) -> int:
        return self.compute_ata_15_40()

    @property
    def w1_40_40_count(self) -> int:
        return self.compute_ata_40_40()

    @property
    def w2_40_40_count(self) -> int:
        return self.compute_ata_40_40()

    @property
    def unique_game_states(self) -> int:
        return len(self.ata_meta_secret or [])

    # ═══════════════════════════════════════════════════════════
    #  Счётчики по ata_meta_secret
    # ═══════════════════════════════════════════════════════════
    def _count_endswith(self, suffix: str) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith(suffix))

    def compute_ata_40_0(self) -> int:
        return self._count_endswith("| 40:0")

    def compute_ata_0_40(self) -> int:
        return self._count_endswith("| 0:40")

    def compute_ata_40_15(self) -> int:
        return self._count_endswith("| 40:15")

    def compute_ata_15_40(self) -> int:
        return self._count_endswith("| 15:40")

    def compute_ata_40_40(self) -> int:
        return self._count_endswith("| 40:40")

    # ═══════════════════════════════════════════════════════════
    #  Тоталы геймов (из set*_history — последняя запись каждого сета)
    # ═══════════════════════════════════════════════════════════
    def compute_w1_total_games(self) -> int:
        total = 0
        for i in range(1, 6):
            history = getattr(self, f"set{i}_history") or []
            if not history:
                continue
            base, _ = self._split_game_suffix(history[-1])
            try:
                a, _ = map(int, base.split(":"))
                total += a
            except (ValueError, AttributeError):
                pass
        return total

    def compute_w2_total_games(self) -> int:
        total = 0
        for i in range(1, 6):
            history = getattr(self, f"set{i}_history") or []
            if not history:
                continue
            base, _ = self._split_game_suffix(history[-1])
            try:
                _, b = map(int, base.split(":"))
                total += b
            except (ValueError, AttributeError):
                pass
        return total

    def compute_total_games(self) -> int:
        return self.compute_w1_total_games() + self.compute_w2_total_games()

    # ═══════════════════════════════════════════════════════════
    #  Min/max коэффициентов
    # ═══════════════════════════════════════════════════════════
    @staticmethod
    def _parse_float_safe(val):
        if val is None:
            return None
        try:
            return float(str(val).strip())
        except (ValueError, TypeError):
            return None

    def _compute_coefficients_min_max(self, coefficients: list):
        nums = [self._parse_float_safe(c) for c in (coefficients or [])]
        nums = [n for n in nums if n is not None]
        if not nums:
            return None, None
        return min(nums), max(nums)

    def compute_ata_w1_min_coefficient_fixed(self):
        mn, _ = self._compute_coefficients_min_max(self.w1_coefficients)
        return mn

    def compute_ata_w1_max_coefficient_fixed(self):
        _, mx = self._compute_coefficients_min_max(self.w1_coefficients)
        return mx

    def compute_ata_w2_min_coefficient_fixed(self):
        mn, _ = self._compute_coefficients_min_max(self.w2_coefficients)
        return mn

    def compute_ata_w2_max_coefficient_fixed(self):
        _, mx = self._compute_coefficients_min_max(self.w2_coefficients)
        return mx

    # ═══════════════════════════════════════════════════════════
    #  ХЕЛПЕРЫ
    # ═══════════════════════════════════════════════════════════
    @staticmethod
    def _split_game_suffix(val: str):
        """'5:7 [40:0]' → ('5:7', '40:0'); '5:7' → ('5:7', None)"""
        if not val:
            return "", None
        if " [" in val and val.endswith("]"):
            base, suffix = val.split(" [", 1)
            return base.strip(), suffix[:-1].strip()
        return val.strip(), None

    @staticmethod
    def _safe_parse_set(val):
        """'5:7' → (5, 7); иначе None"""
        if not val:
            return None
        try:
            a, b = map(int, val.split(":"))
            return a, b
        except (ValueError, AttributeError):
            return None

    # ═══════════════════════════════════════════════════════════
    #  ГЛАВНЫЙ МЕТОД ОБНОВЛЕНИЯ
    # ═══════════════════════════════════════════════════════════
    def update_from_parse(self, parsed: dict) -> None:
        # 1. Имена
        self.w1_name = parsed.get("w1_name") or self.w1_name
        self.w2_name = parsed.get("w2_name") or self.w2_name

        # 2. Коэффициенты
        self._update_odds(parsed.get("w1_odds"), parsed.get("w2_odds"))

        # 3. full_score_line = "<все сеты> | <счёт по сетам> | <очки>"
        new_line = self.build_full_line_from_parse(parsed)
        if new_line:
            self.full_score_line = new_line

        # 4. set*_history
        self._update_sets_history_from_parsed(parsed)

        # 5. score = счёт по сетам, current_game_score = очки
        if parsed.get("score"):
            self.score = parsed["score"]
        if parsed.get("game_score"):
            self.current_game_score = parsed["game_score"]

        # 6. start_score — первый снимок
        if not self.start_score and self.full_score_line:
            self.start_score = self.full_score_line

        # 7. ata_meta_secret на интересных очках
        new_game = parsed.get("game_score")
        if new_game in self.INTERESTING_GAME_SCORES and self.full_score_line:
            lst = list(self.ata_meta_secret or [])
            if self.full_score_line not in lst:
                lst.append(self.full_score_line)
                self.ata_meta_secret = lst

        # 8. Пересчёт кэш-счётчиков
        self.ata_40_0  = self.compute_ata_40_0()
        self.ata_0_40  = self.compute_ata_0_40()
        self.ata_40_15 = self.compute_ata_40_15()
        self.ata_15_40 = self.compute_ata_15_40()
        self.ata_40_40 = self.compute_ata_40_40()

        # 9. Время старта
        if not self.match_start_date:
            self.match_start_date = timezone.now()

    # ═══════════════════════════════════════════════════════════
    #  full_score_line
    #  "<все сеты> | <счёт по сетам> | <очки>"
    #  пример: "5:7 0:0 | 0:1 | 15:40"
    # ═══════════════════════════════════════════════════════════
    @staticmethod
    def build_full_line_from_parse(parsed: dict) -> str:
        sets = parsed.get("sets") or {}
        if not sets:
            return ""

        ordered = []
        for i in range(1, 6):
            val = sets.get(f"set{i}")
            if val:
                ordered.append(str(val).strip())

        if not ordered:
            return ""

        sets_str = " ".join(ordered)
        score = (parsed.get("score") or "").strip()
        game = (parsed.get("game_score") or "").strip()

        return f"{sets_str} | {score} | {game}".strip()

    # ═══════════════════════════════════════════════════════════
    #  set*_history
    #
    #  Завершённые сеты (все, кроме последнего в sets):
    #      ["<геймы>"]                  — один раз, без очков
    #
    #  Активный сет (последний в sets):
    #      ["<геймы> [<очки>]", ...]    — по одной записи на гейм
    #      если гейм уже есть → перезапись очков
    #      если гейм новый   → append
    # ═══════════════════════════════════════════════════════════
    def _update_sets_history_from_parsed(self, parsed: dict) -> None:
        sets = parsed.get("sets") or {}
        if not sets:
            return

        ordered = []
        for i in range(1, 6):
            val = sets.get(f"set{i}")
            if val:
                ordered.append(str(val).strip())

        if not ordered:
            return

        active_set_games = ordered[-1]     # геймы активного сета
        completed        = ordered[:-1]    # завершённые
        game             = (parsed.get("game_score") or "").strip()

        # ─── 1. Завершённые сеты: "<геймы>" (без очков), один раз ───
        for idx, set_score in enumerate(completed, start=1):
            if idx > 5:
                break
            field = f"set{idx}_history"
            history = list(getattr(self, field) or [])

            already = any(
                self._split_game_suffix(h)[0] == set_score
                for h in history
            )
            if not already:
                history.append(set_score)
                setattr(self, field, history)

        # ─── 2. Активный сет: "<геймы> [<очки>]" — одна запись на гейм ───
        active_idx = len(ordered)
        if 1 <= active_idx <= 5:
            field = f"set{active_idx}_history"
            history = list(getattr(self, field) or [])

            has_game = bool(game and game != "—")
            entry_value = (f"{active_set_games} [{game}]"
                           if has_game else active_set_games)

            # ищем запись с базой == active_set_games
            found_idx = None
            for idx, h in enumerate(history):
                base, _ = self._split_game_suffix(h)
                if base == active_set_games:
                    found_idx = idx
                    break

            if found_idx is not None:
                # база есть → перезаписываем очки (если они пришли)
                if has_game:
                    history[found_idx] = entry_value
                    setattr(self, field, history)
            else:
                # базы нет → append новую запись
                history.append(entry_value)
                setattr(self, field, history)

    # ═══════════════════════════════════════════════════════════
    #  Парсер full_score_line (для чтения обратно)
    # ═══════════════════════════════════════════════════════════
    @staticmethod
    def _parse_full_line(full_line: str) -> dict:
        """
        "5:7 3:6 | 0:1 | 40:15"
        → {"all_sets": ["5:7","3:6"], "set_score": "0:1", "game": "40:15"}
        """
        result = {"all_sets": [], "set_score": None, "game": None}
        if not full_line:
            return result

        parts = [p.strip() for p in full_line.split("|")]

        if len(parts) >= 1 and parts[0]:
            for val in parts[0].split():
                if ":" in val:
                    result["all_sets"].append(val)

        if len(parts) >= 2 and parts[1]:
            result["set_score"] = parts[1]

        if len(parts) >= 3 and parts[2]:
            result["game"] = parts[2]

        return result

    # ═══════════════════════════════════════════════════════════
    #  Расчёт тоталов из full_score_line (all_sets — включая активный)
    # ═══════════════════════════════════════════════════════════
    @staticmethod
    def _sum_games_from_sets(all_sets: list) -> tuple:
        w1, w2 = 0, 0
        for val in all_sets:
            pair = TennisMatch._safe_parse_set(val)
            if pair:
                w1 += pair[0]
                w2 += pair[1]
        return w1, w2

    def compute_w1_total_games_from_line(self) -> int:
        parsed = self._parse_full_line(self.full_score_line)
        w1, _ = self._sum_games_from_sets(parsed["all_sets"])
        return w1

    def compute_w2_total_games_from_line(self) -> int:
        parsed = self._parse_full_line(self.full_score_line)
        _, w2 = self._sum_games_from_sets(parsed["all_sets"])
        return w2

    def compute_total_games_from_line(self) -> int:
        return (self.compute_w1_total_games_from_line()
                + self.compute_w2_total_games_from_line())

    # ═══════════════════════════════════════════════════════════
    #  Коэффициенты
    # ═══════════════════════════════════════════════════════════
    def _update_odds(self, w1_odd, w2_odd) -> None:
        if w1_odd and w1_odd != "—":
            if not self.start_coefficient:
                self.start_coefficient = f"W1: {w1_odd}"
            self.w1_odds = w1_odd
            hist = list(self.w1_coefficients or [])
            if w1_odd not in hist:
                hist.append(w1_odd)
                self.w1_coefficients = hist

        if w2_odd and w2_odd != "—":
            if self.start_coefficient and "W2" not in self.start_coefficient:
                self.start_coefficient += f" | W2: {w2_odd}"
            self.w2_odds = w2_odd
            hist = list(self.w2_coefficients or [])
            if w2_odd not in hist:
                hist.append(w2_odd)
                self.w2_coefficients = hist


class VolleyballMatch(models.Model):
    # ═══════════════════════════════════════════════════════════
    #  Идентификация
    # ═══════════════════════════════════════════════════════════
    match_id = models.CharField(max_length=50, unique=True, db_index=True)
    url = models.URLField(max_length=2000, null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Участники
    # ═══════════════════════════════════════════════════════════
    w1_name = models.CharField(max_length=255)
    w2_name = models.CharField(max_length=255)

    # ═══════════════════════════════════════════════════════════
    #  Коэффициенты
    # ═══════════════════════════════════════════════════════════
    w1_odds = models.CharField(max_length=20, null=True, blank=True)
    w2_odds = models.CharField(max_length=20, null=True, blank=True)
    start_coefficient = models.CharField(max_length=50, null=True, blank=True)
    w1_coefficients = models.JSONField(default=list, blank=True)
    w2_coefficients = models.JSONField(default=list, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Стартовое состояние
    # ═══════════════════════════════════════════════════════════
    start_score = models.CharField(max_length=255, null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  История сетов (как в теннисе — 5 отдельных списков)
    # ═══════════════════════════════════════════════════════════
    set1_history = models.JSONField(default=list, blank=True)
    set2_history = models.JSONField(default=list, blank=True)
    set3_history = models.JSONField(default=list, blank=True)
    set4_history = models.JSONField(default=list, blank=True)
    set5_history = models.JSONField(default=list, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Текущий счёт
    # ═══════════════════════════════════════════════════════════
    score = models.CharField(max_length=50, null=True, blank=True)
    full_score_line = models.TextField(null=True, blank=True)

    # ★ Итоговые тоталы (заполняются при завершении)
    total_points = models.PositiveIntegerField(null=True, blank=True, default=None)
    w1_total_points = models.PositiveIntegerField(null=True, blank=True, default=None)
    w2_total_points = models.PositiveIntegerField(null=True, blank=True, default=None)

    # ═══════════════════════════════════════════════════════════
    #  Мета
    # ═══════════════════════════════════════════════════════════
    match_active = models.BooleanField(default=True, db_index=True)
    match_start_date = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "volleyball_matches"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["match_active"]),
            models.Index(fields=["match_start_date"]),
        ]

    def __str__(self):
        return f"[{self.match_id}] {self.w1_name} vs {self.w2_name}"

    # ═══════════════════════════════════════════════════════════
    #  Хелперы для парсинга
    # ═══════════════════════════════════════════════════════════
    def _update_odds(self, w1_odd, w2_odd) -> None:
        if w1_odd and w1_odd not in ("—", "-"):
            if not self.start_coefficient:
                self.start_coefficient = f"W1: {w1_odd}"
            self.w1_odds = w1_odd
            hist = list(self.w1_coefficients or [])
            if w1_odd not in hist:
                hist.append(w1_odd)
                self.w1_coefficients = hist

        if w2_odd and w2_odd not in ("—", "-"):
            # ★ БАГ-ФИКС: проверяем наличие данных по W2, а не подстроку "W2"
            if self.start_coefficient and not self.w2_coefficients:
                self.start_coefficient += f" | W2: {w2_odd}"
            self.w2_odds = w2_odd
            hist = list(self.w2_coefficients or [])
            if w2_odd not in hist:
                hist.append(w2_odd)
                self.w2_coefficients = hist

    def _update_sets_history(self, sets: list) -> None:
        """
        Обновляет историю партий (set1..set5).
        Берёт последний снимок каждой партии.
        """
        for i, val in enumerate(sets[:5], start=1):
            if not val:
                continue
            field = f"set{i}_history"
            history = list(getattr(self, field) or [])
            if val not in history:
                history.append(val)
                setattr(self, field, history)

    def update_from_parse(self, parsed: dict) -> None:
        self.w1_name = parsed.get("w1_name") or self.w1_name
        self.w2_name = parsed.get("w2_name") or self.w2_name
        self.url = parsed.get("url") or self.url

        self._update_odds(parsed.get("w1_odds"), parsed.get("w2_odds"))

        full_line = parsed.get("full_score_line")
        if full_line:
            self.full_score_line = full_line

            # Разбираем "25:16 19:25 25:17 | 2:1"
            # → sets=["25:16", "19:25", "25:17"], score="2:1"
            parts = full_line.split("|")
            sets_part = parts[0].strip() if len(parts) >= 1 else ""
            score_part = parts[1].strip() if len(parts) >= 2 else None

            sets = sets_part.split()

            # Обновляем историю сетов
            self._update_sets_history(sets)

            # Записываем score (обновляется всегда)
            if score_part:
                self.score = score_part

            # ★ БАГ-ФИКС: start_score пишем ТОЛЬКО когда есть хотя бы один сет
            if not self.start_score and sets:
                self.start_score = full_line

        if not self.match_start_date:
            self.match_start_date = timezone.now()

    # ═══════════════════════════════════════════════════════════
    #  Расчёт тоталов (при завершении)
    # ═══════════════════════════════════════════════════════════
    def compute_totals(self) -> None:
        """
        Считает total_points, w1_total_points, w2_total_points
        из ПОСЛЕДНЕГО снимка full_score_line (парсим сеты).
        """
        line = self.full_score_line or ""
        parts = line.split("|")
        if not parts:
            return

        sets_part = parts[0].strip()
        sets = sets_part.split()

        w1_total = 0
        w2_total = 0

        for val in sets:
            try:
                a, b = map(int, val.split(":"))
                w1_total += a
                w2_total += b
            except (ValueError, AttributeError):
                pass

        self.w1_total_points = w1_total
        self.w2_total_points = w2_total
        self.total_points = w1_total + w2_total




class HockeyMatch(models.Model):
    # ═══════════════════════════════════════════════════════════
    #  Идентификация
    # ═══════════════════════════════════════════════════════════
    match_id = models.CharField(max_length=50, unique=True, db_index=True)
    url = models.URLField(max_length=2000, null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Участники
    # ═══════════════════════════════════════════════════════════
    w1_name = models.CharField(max_length=255)
    w2_name = models.CharField(max_length=255)

    # ═══════════════════════════════════════════════════════════
    #  Коэффициенты
    # ═══════════════════════════════════════════════════════════
    w1_odds = models.CharField(max_length=20, null=True, blank=True)
    w2_odds = models.CharField(max_length=20, null=True, blank=True)
    start_coefficient = models.CharField(max_length=50, null=True, blank=True)
    w1_coefficients = models.JSONField(default=list, blank=True)
    w2_coefficients = models.JSONField(default=list, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Стартовое состояние
    # ═══════════════════════════════════════════════════════════
    start_score = models.CharField(max_length=255, null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  История периодов (3 периода в хоккее)
    # ═══════════════════════════════════════════════════════════
    period1_history = models.JSONField(default=list, blank=True)
    period2_history = models.JSONField(default=list, blank=True)
    period3_history = models.JSONField(default=list, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Текущий счёт
    # ═══════════════════════════════════════════════════════════
    score = models.CharField(max_length=50, null=True, blank=True)
    full_score_line = models.TextField(null=True, blank=True)

    # ★ Итоговые тоталы (заполняются при завершении)
    total_goals = models.PositiveIntegerField(null=True, blank=True, default=None)
    w1_total_goals = models.PositiveIntegerField(null=True, blank=True, default=None)
    w2_total_goals = models.PositiveIntegerField(null=True, blank=True, default=None)

    # ═══════════════════════════════════════════════════════════
    #  Мета
    # ═══════════════════════════════════════════════════════════
    match_active = models.BooleanField(default=True, db_index=True)
    match_start_date = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "hockey_matches"
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["match_active"]),
            models.Index(fields=["match_start_date"]),
        ]

    def __str__(self):
        return f"[{self.match_id}] {self.w1_name} vs {self.w2_name}"

    # ═══════════════════════════════════════════════════════════
    #  Хелперы для парсинга
    # ═══════════════════════════════════════════════════════════
    def _update_odds(self, w1_odd, w2_odd) -> None:
        if w1_odd and w1_odd not in ("—", "-"):
            if not self.start_coefficient:
                self.start_coefficient = f"W1: {w1_odd}"
            self.w1_odds = w1_odd
            hist = list(self.w1_coefficients or [])
            if w1_odd not in hist:
                hist.append(w1_odd)
                self.w1_coefficients = hist

        if w2_odd and w2_odd not in ("—", "-"):
            # ★ БАГ-ФИКС: проверяем наличие данных по W2, а не подстроку "W2"
            if self.start_coefficient and not self.w2_coefficients:
                self.start_coefficient += f" | W2: {w2_odd}"
            self.w2_odds = w2_odd
            hist = list(self.w2_coefficients or [])
            if w2_odd not in hist:
                hist.append(w2_odd)
                self.w2_coefficients = hist

    def _update_periods_history(self, periods: list) -> None:
        """
        Обновляет историю периодов (period1..period3).
        Берёт последний снимок каждого периода.
        """
        for i, val in enumerate(periods[:3], start=1):
            if not val:
                continue
            field = f"period{i}_history"
            history = list(getattr(self, field) or [])
            if val not in history:
                history.append(val)
                setattr(self, field, history)

    def update_from_parse(self, parsed: dict) -> None:
        self.w1_name = parsed.get("w1_name") or self.w1_name
        self.w2_name = parsed.get("w2_name") or self.w2_name
        self.url = parsed.get("url") or self.url

        self._update_odds(parsed.get("w1_odds"), parsed.get("w2_odds"))

        full_line = parsed.get("full_score_line")
        if full_line:
            self.full_score_line = full_line

            # Разбираем "2:3 1:1 | 3:4"
            # → periods=["2:3", "1:1"], score="3:4"
            parts = full_line.split("|")
            periods_part = parts[0].strip() if len(parts) >= 1 else ""
            score_part = parts[1].strip() if len(parts) >= 2 else None

            periods = periods_part.split()

            # Обновляем историю периодов
            self._update_periods_history(periods)

            # Записываем score (обновляется всегда)
            if score_part and score_part != "—":
                self.score = score_part

            # ★ start_score пишем ТОЛЬКО когда есть хотя бы один период
            if not self.start_score and periods:
                self.start_score = full_line

        if not self.match_start_date:
            self.match_start_date = timezone.now()

    # ═══════════════════════════════════════════════════════════
    #  Расчёт тоталов (при завершении)
    # ═══════════════════════════════════════════════════════════
    def compute_totals(self) -> None:
        """
        Считает total_goals, w1_total_goals, w2_total_goals
        из ПОСЛЕДНЕГО снимка full_score_line (парсим периоды).
        """
        line = self.full_score_line or ""
        parts = line.split("|")
        if not parts:
            return

        periods_part = parts[0].strip()
        periods = periods_part.split()

        w1_total = 0
        w2_total = 0

        for val in periods:
            try:
                a, b = map(int, val.split(":"))
                w1_total += a
                w2_total += b
            except (ValueError, AttributeError):
                pass

        self.w1_total_goals = w1_total
        self.w2_total_goals = w2_total
        self.total_goals = w1_total + w2_total

def tennis_detail(request, match_id):
    match = get_object_or_404(TennisMatch, match_id=match_id)
    return render(request, "tennis_detail.html", {"match": match})