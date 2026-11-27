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
    start_coefficient = models.CharField(max_length=50, null=True, blank=True)
    w1_coefficients = models.JSONField(default=list, blank=True)
    w2_coefficients = models.JSONField(default=list, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  Стартовое состояние
    # ═══════════════════════════════════════════════════════════
    start_score = models.CharField(max_length=100, null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  История сетов (уникальные снимки)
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
    current_game_score = models.CharField(max_length=20, null=True, blank=True)
    full_score_line = models.TextField(null=True, blank=True)

    # ═══════════════════════════════════════════════════════════
    #  ★ ГЛАВНОЕ: уникальные состояния игры
    # ═══════════════════════════════════════════════════════════
    ata_meta_secret = models.JSONField(
        default=list, blank=True,
        help_text=(
            'Уникальные полные линии (все сеты + score + game) '
            'для ситуаций 40:0 / 0:40 / 40:15 / 15:40 / 40:40. '
            'Пример: ["3:6 7:6 | 1:1 | 40:40", "4:6 6:4 | 1:1 | 40:0"]'
        )
    )

    # ═══════════════════════════════════════════════════════════
    #  ★ ХРАНИМЫЕ счётчики (кэш)
    # ═══════════════════════════════════════════════════════════

    # ─── По сырым счётам гейма (заполняется при парсинге) ───
    ata_40_0 = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Всего раз был счёт 40:0 (кэш)."
    )
    ata_0_40 = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Всего раз был счёт 0:40 (кэш)."
    )
    ata_40_15 = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Всего раз был счёт 40:15 (кэш)."
    )
    ata_15_40 = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Всего раз был счёт 15:40 (кэш)."
    )
    ata_40_40 = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Всего раз был счёт 40:40 (кэш)."
    )

    # ─── Тотал геймов (заполняется при завершении матча) ───
    total_games = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Сыграно геймов за матч (кэш). Заполняется при завершении."
    )

    # ★ НОВЫЕ ПОЛЯ ТОТАЛОВ
    w1_total_games = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Геймы, выигранные W1 за матч."
    )
    w2_total_games = models.PositiveIntegerField(
        null=True, blank=True, default=None,
        help_text="Геймы, выигранные W2 за матч."
    )

    # ─── Зафиксированные min/max коэффициентов (при завершении) ───
    ata_w1_min_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True, default=None,
        help_text="Минимальный зафиксированный кэф W1 (кэш)."
    )
    ata_w1_max_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True, default=None,
        help_text="Максимальный зафиксированный кэф W1 (кэш)."
    )
    ata_w2_min_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True, default=None,
        help_text="Минимальный зафиксированный кэф W2 (кэш)."
    )
    ata_w2_max_coefficient_fixed = models.DecimalField(
        max_digits=10, decimal_places=3,
        null=True, blank=True, default=None,
        help_text="Максимальный зафиксированный кэф W2 (кэш)."
    )

    # ═══════════════════════════════════════════════════════════
    #  Мета матча
    # ═══════════════════════════════════════════════════════════
    match_active = models.BooleanField(
        default=True, db_index=True,
        help_text="True — матч идёт (live), False — завершён."
    )
    match_start_date = models.DateTimeField(null=True, blank=True)

    match_wins = models.CharField(
        max_length=255, null=True, blank=True, default=None,
        help_text="Информация о победах (строка)."
    )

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
    #  Properties-счётчики (на лету, без обращения к БД)
    # ═══════════════════════════════════════════════════════════
    @property
    def w1_40_0_count(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 40:0"))

    @property
    def w2_40_0_count(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 0:40"))

    @property
    def w1_40_15_count(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 40:15"))

    @property
    def w2_40_15_count(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 15:40"))

    @property
    def w1_40_40_count(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 40:40"))

    @property
    def w2_40_40_count(self) -> int:
        return self.w1_40_40_count

    @property
    def unique_game_states(self) -> int:
        return len(self.ata_meta_secret or [])

    # ═══════════════════════════════════════════════════════════
    #  МЕТОДЫ-ВЫЧИСЛИТЕЛИ
    # ═══════════════════════════════════════════════════════════
    def compute_ata_40_0(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 40:0"))

    def compute_ata_0_40(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 0:40"))

    def compute_ata_40_15(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 40:15"))

    def compute_ata_15_40(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 15:40"))

    def compute_ata_40_40(self) -> int:
        return sum(1 for line in (self.ata_meta_secret or [])
                   if line.endswith("| 40:40"))

    def compute_w1_total_games(self) -> int:
        total = 0
        for h in (self.set1_history, self.set2_history, self.set3_history):
            if not h:
                continue
            try:
                clean = h[-1].split(" [", 1)[0].strip()
                a, b = map(int, clean.split(":"))
                total += a
            except (ValueError, AttributeError, IndexError):
                pass
        return total

    def compute_w2_total_games(self) -> int:
        total = 0
        for h in (self.set1_history, self.set2_history, self.set3_history):
            if not h:
                continue
            try:
                clean = h[-1].split(" [", 1)[0].strip()
                a, b = map(int, clean.split(":"))
                total += b
            except (ValueError, AttributeError, IndexError):
                pass
        return total

    def compute_total_games(self) -> int:
        return self.compute_w1_total_games() + self.compute_w2_total_games()

    # ─── Min/max коэффициентов ───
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
    #  ★ Хелперы для set*_history с game_score
    # ═══════════════════════════════════════════════════════════
    def _get_current_set_index(self, new_sets: dict) -> int:
        last = 0
        for i in range(1, 6):
            if new_sets.get(f"set{i}"):
                last = i
        return last

    @staticmethod
    def _split_game_suffix(val: str):
        if not val:
            return "", None
        if " [" in val and val.endswith("]"):
            base, suffix = val.split(" [", 1)
            return base.strip(), suffix[:-1].strip()
        return val.strip(), None

    # ═══════════════════════════════════════════════════════════
    #  Главный метод обновления
    # ═══════════════════════════════════════════════════════════
    INTERESTING_GAME_SCORES = {"40:0", "0:40", "40:15", "15:40", "40:40"}

    def update_from_parse(self, parsed: dict) -> None:
        self.w1_name = parsed.get("w1_name") or self.w1_name
        self.w2_name = parsed.get("w2_name") or self.w2_name

        self._update_odds(parsed.get("w1_odds"), parsed.get("w2_odds"))

        new_score = parsed.get("score")
        new_game = parsed.get("game_score") or ""

        # 1. Сначала собираем полную строку (все сеты + score + game)
        new_line = self.build_full_line_from_parse(parsed)

        if parsed.get("sets") or parsed.get("score") or parsed.get("game_score"):
            self.full_score_line = new_line
        elif not self.full_score_line:
            self.full_score_line = new_line

        # 2. Обновляем историю сетов ИСКЛЮЧИТЕЛЬНО из этой полной строки
        self._update_sets_history(self.full_score_line, game_score=new_game if new_game != "—" else None)

        if new_score:
            self.score = new_score
        if new_game:
            self.current_game_score = new_game

        if not self.start_score and self.full_score_line:
            self.start_score = self.full_score_line

        if (
                self.full_score_line
                and self.start_score
                and self.start_coefficient
                and "W2" not in self.start_coefficient
        ):
            _w2 = parsed.get("w2_odds")
            if _w2 and _w2 != "—":
                self.start_coefficient += f" | W2: {_w2}"

        if new_game in self.INTERESTING_GAME_SCORES:
            lst = list(self.ata_meta_secret or [])
            if self.full_score_line and self.full_score_line.split("|")[0].strip():
                if self.full_score_line not in lst:
                    lst.append(self.full_score_line)
                    self.ata_meta_secret = lst

        self.ata_40_0 = self.compute_ata_40_0()
        self.ata_0_40 = self.compute_ata_0_40()
        self.ata_40_15 = self.compute_ata_40_15()
        self.ata_15_40 = self.compute_ata_15_40()
        self.ata_40_40 = self.compute_ata_40_40()

        if not self.match_start_date:
            self.match_start_date = timezone.now()

    # ─── helpers ───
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

    # ★ ИЗМЕНЕНО: Теперь строим историю ТОЛЬКО из full_score_line
    def _update_sets_history(self, full_line: str, game_score: str = None) -> None:
        """
        Обновляет историю сетов, беря данные из НАДЕЖНОЙ full_score_line.
        Игнорирует кривые данные от парсера.
        """
        if not full_line:
            return

        parsed = self._parse_full_line(full_line)
        sets_dict = parsed["sets"]
        current_idx = len(sets_dict)

        for i in range(1, 6):
            new_val = sets_dict.get(f"set{i}")
            if not new_val:
                continue

            field = f"set{i}_history"
            history = list(getattr(self, field) or [])

            is_current = (i == current_idx)
            has_game = is_current and game_score and game_score != "—"

            found_idx = None
            for idx, old in enumerate(history):
                old_base, _ = self._split_game_suffix(old)
                if old_base == new_val:
                    found_idx = idx
                    break

            if found_idx is not None:
                if has_game:
                    history[found_idx] = f"{new_val} [{game_score}]"
                    setattr(self, field, history)
                continue

            entry = f"{new_val} [{game_score}]" if has_game else new_val
            history.append(entry)
            setattr(self, field, history)

    def _build_full_line_from_history(self, score, game) -> str:
        parts = []
        for i in range(1, 6):
            history = getattr(self, f"set{i}_history") or []
            if history:
                parts.append(history[-1])
        sets_str = " ".join(parts)
        return f"{sets_str} | {score or ''} | {game or ''}"

    @staticmethod
    def build_full_line_from_parse(parsed: dict) -> str:
        sets = parsed.get("sets") or {}
        parts = []
        for i in range(1, 6):
            val = sets.get(f"set{i}")
            if val:
                parts.append(str(val).strip())
        sets_str = " ".join(parts)

        score = (parsed.get("score") or "").strip()
        game = (parsed.get("game_score") or "").strip()

        return f"{sets_str} | {score} | {game}".strip()

    # ═══════════════════════════════════════════════════════════
    #  ★★★ РАСЧЁТ ТОТАЛОВ ИЗ full_score_line ★★★
    # ═══════════════════════════════════════════════════════════
    @staticmethod
    def _parse_full_line(full_line: str) -> dict:
        result = {"sets": {}, "score": None, "game": None}
        if not full_line:
            return result

        parts = [p.strip() for p in full_line.split("|")]
        if len(parts) >= 1:
            for i, val in enumerate(parts[0].split(), start=1):
                if i > 5:
                    break
                if ":" in val:
                    result["sets"][f"set{i}"] = val
        if len(parts) >= 2:
            result["score"] = parts[1].strip() or None
        if len(parts) >= 3:
            result["game"] = parts[2].strip() or None
        return result

    @staticmethod
    def _sum_games_from_sets(sets: dict) -> tuple:
        w1, w2 = 0, 0
        for i in range(1, 6):
            val = sets.get(f"set{i}")
            if not val:
                continue
            try:
                a, b = map(int, val.split(":"))
                w1 += a
                w2 += b
            except (ValueError, AttributeError):
                pass
        return w1, w2

    def compute_w1_total_games_from_line(self) -> int:
        parsed = self._parse_full_line(self.full_score_line)
        w1, _ = self._sum_games_from_sets(parsed["sets"])
        return w1

    def compute_w2_total_games_from_line(self) -> int:
        parsed = self._parse_full_line(self.full_score_line)
        _, w2 = self._sum_games_from_sets(parsed["sets"])
        return w2

    def compute_total_games_from_line(self) -> int:
        return (
                self.compute_w1_total_games_from_line()
                + self.compute_w2_total_games_from_line()
        )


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