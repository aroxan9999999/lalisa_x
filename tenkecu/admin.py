from django.contrib import admin
from .models import TennisMatch, VolleyballMatch
from django.utils.safestring import mark_safe

@admin.register(TennisMatch)
class TennisMatchAdmin(admin.ModelAdmin):
    # ═══════════════════════════════════════════════════════════
    #  Список (таблица всех матчей)
    # ═══════════════════════════════════════════════════════════
    list_display = (
        "match_id",
        "w1_name",
        "w2_name",
        "score",
        "current_game_score",
        "w1_odds",
        "w2_odds",
        "match_active",
        "updated_at",
    )

    list_filter = (
        "match_active",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "match_id",
        "w1_name",
        "w2_name",
    )

    ordering = ("-updated_at",)

    list_per_page = 50

    # ═══════════════════════════════════════════════════════════
    #  Детальная страница — ВСЕ поля по группам
    # ═══════════════════════════════════════════════════════════
    fieldsets = (
        # ─── Идентификация ───
        ("🆔 Идентификация", {
            "fields": ("match_id", "url"),
        }),

        # ─── Участники (match_wins ТУТ) ───
        ("👥 Участники", {
            "fields": ("w1_name", "w2_name", "match_wins"),
        }),

        # ─── Коэффициенты (текущие + история) ───
        ("💰 Коэффициенты", {
            "fields": (
                "w1_odds", "w2_odds",
                "start_coefficient",
                "w1_coefficients", "w2_coefficients",
            ),
        }),

        # ─── Стартовое состояние ───
        ("🏁 Стартовое состояние", {
            "fields": ("start_score",),
        }),

        # ─── Текущий счёт ───
        ("📊 Текущий счёт", {
            "fields": (
                "score",
                "current_game_score",
                "full_score_line",
            ),
        }),

        # ─── История сетов ───
        ("🎾 История сетов", {
            "fields": (
                "set1_history",
                "set2_history",
                "set3_history",
                "set4_history",
                "set5_history",
            ),
        }),

        # ─── ATA: уникальные состояния игры ───
        ("★ ATA — уникальные состояния", {
            "fields": ("ata_meta_secret",),
            "description": (
                "Источник правды для всех счётчиков. "
                "Каждая строка = уникальная ситуация "
                "40:0 / 0:40 / 40:15 / 15:40 / 40:40."
            ),
        }),

        # ─── ATA: счётчики ситуаций ───
        ("📈 ATA: счётчики ситуаций (заполняются при парсинге)", {
            "fields": (
                "ata_40_0",
                "ata_0_40",
                "ata_40_15",
                "ata_15_40",
                "ata_40_40",
            ),
        }),

        # ─── Properties: вычисляемые счётчики (read-only) ───
        ("🧮 Properties: вычисляемые счётчики (read-only)", {
            "fields": (
                "w1_40_0_count_display",
                "w2_40_0_count_display",
                "w1_40_15_count_display",
                "w2_40_15_count_display",
                "w1_40_40_count_display",
                "w2_40_40_count_display",
                "unique_game_states_display",
            ),
            "classes": ("collapse",),
            "description": "Считаются на лету из ata_meta_secret.",
        }),

        # ─── ★ Тотал геймов (W1 / W2 / Total) ───
        ("📊 Тотал геймов (заполняется при завершении)", {
            "fields": (
                "w1_total_games",
                "w2_total_games",
                "total_games",
            ),
        }),

        # ─── Зафиксированные min/max коэффициентов (при завершении) ───
        ("💰 Зафиксированные min/max кэфов (при завершении)", {
            "fields": (
                "ata_w1_min_coefficient_fixed",
                "ata_w1_max_coefficient_fixed",
                "ata_w2_min_coefficient_fixed",
                "ata_w2_max_coefficient_fixed",
            ),
        }),

        # ─── Мета (БЕЗ match_wins — он уже в Участниках) ───
        ("ℹ️ Мета", {
            "fields": (
                "match_active",
                "match_start_date",
            ),
        }),

        # ─── Служебное ───
        ("🕐 Служебное", {
            "fields": (
                "created_at",
                "updated_at",
            ),
            "classes": ("collapse",),
        }),
    )

    # ═══════════════════════════════════════════════════════════
    #  Read-only поля
    # ═══════════════════════════════════════════════════════════
    readonly_fields = (
        "created_at",
        "updated_at",
        "match_start_date",
        # Properties (обёртки-отображения)
        "w1_40_0_count_display",
        "w2_40_0_count_display",
        "w1_40_15_count_display",
        "w2_40_15_count_display",
        "w1_40_40_count_display",
        "w2_40_40_count_display",
        "unique_game_states_display",
    )

    # ═══════════════════════════════════════════════════════════
    #  Обёртки для отображения properties в админке
    # ═══════════════════════════════════════════════════════════

    @admin.display(description="W1 40:0 count")
    def w1_40_0_count_display(self, obj):
        return obj.w1_40_0_count

    @admin.display(description="W2 40:0 count (0:40)")
    def w2_40_0_count_display(self, obj):
        return obj.w2_40_0_count

    @admin.display(description="W1 40:15 count")
    def w1_40_15_count_display(self, obj):
        return obj.w1_40_15_count

    @admin.display(description="W2 40:15 count (15:40)")
    def w2_40_15_count_display(self, obj):
        return obj.w2_40_15_count

    @admin.display(description="W1 40:40 count")
    def w1_40_40_count_display(self, obj):
        return obj.w1_40_40_count

    @admin.display(description="W2 40:40 count")
    def w2_40_40_count_display(self, obj):
        return obj.w2_40_40_count

    @admin.display(description="Всего уникальных ситуаций")
    def unique_game_states_display(self, obj):
        return obj.unique_game_states

    # ═══════════════════════════════════════════════════════════
    #  Дополнительные удобства
    # ═══════════════════════════════════════════════════════════
    save_on_top = True
    date_hierarchy = "created_at"
    empty_value_display = "—"




@admin.register(VolleyballMatch)
class VolleyballMatchAdmin(admin.ModelAdmin):
    """
    Админка для волейбольных матчей.
    """

    # ═══════════════════════════════════════════════════════════
    #  СПИСОК МАТЧЕЙ (таблица)
    # ═══════════════════════════════════════════════════════════
    list_display = (
        "match_id",
        "w1_name",
        "w2_name",
        "score",
        "start_score",
        "w1_odds",
        "w2_odds",
        "total_points",
        "w1_total_points",
        "w2_total_points",
        "match_active",
        "match_start_date",
        "updated_at",
    )

    list_filter = (
        "match_active",
        "match_start_date",
        "created_at",
    )

    search_fields = (
        "match_id",
        "w1_name",
        "w2_name",
    )

    ordering = ("-updated_at",)
    list_per_page = 50

    # ═══════════════════════════════════════════════════════════
    #  КАРТОЧКА МАТЧА (внутри)
    # ═══════════════════════════════════════════════════════════
    fieldsets = (
        ("Идентификация", {
            "fields": ("match_id", "url")
        }),
        ("Участники", {
            "fields": ("w1_name", "w2_name")
        }),
        ("Коэффициенты", {
            "fields": (
                "w1_odds",
                "w2_odds",
                "start_coefficient",
                "w1_coefficients",
                "w2_coefficients",
            )
        }),
        ("Счёт и старт", {
            "fields": (
                "start_score",
                "score",
                "full_score_line",
            )
        }),
        ("★ История сетов", {
            "fields": (
                "set1_history_display",
                "set2_history_display",
                "set3_history_display",
                "set4_history_display",
                "set5_history_display",
            ),
            "classes": ("collapse",),
        }),
        ("Итоговые тоталы (при завершении)", {
            "fields": (
                "total_points",
                "w1_total_points",
                "w2_total_points",
            )
        }),
        ("Мета", {
            "fields": (
                "match_active",
                "match_start_date",
                "created_at",
                "updated_at",
            )
        }),
    )

    readonly_fields = (
        "set1_history_display",
        "set2_history_display",
        "set3_history_display",
        "set4_history_display",
        "set5_history_display",
        "created_at",
        "updated_at",
    )

    # ═══════════════════════════════════════════════════════════
    #  КАСТОМНЫЕ ОТОБРАЖЕНИЯ
    # ═══════════════════════════════════════════════════════════

    @admin.display(description="Сет 1")
    def set1_history_display(self, obj):
        return self._render_history_list(obj.set1_history)

    @admin.display(description="Сет 2")
    def set2_history_display(self, obj):
        return self._render_history_list(obj.set2_history)

    @admin.display(description="Сет 3")
    def set3_history_display(self, obj):
        return self._render_history_list(obj.set3_history)

    @admin.display(description="Сет 4")
    def set4_history_display(self, obj):
        return self._render_history_list(obj.set4_history)

    @admin.display(description="Сет 5")
    def set5_history_display(self, obj):
        return self._render_history_list(obj.set5_history)

    @staticmethod
    def _render_history_list(values):
        """Рендер списка строк как <ul><li><code>...</code></li></ul>."""
        values = values or []
        if not values:
            return "— (пока нет снимков)"
        html = '<ul style="margin: 0; padding-left: 1.5em;">'
        for v in values:
            html += f'<li><code>{v}</code></li>'
        html += "</ul>"
        return mark_safe(html)