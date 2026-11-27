from django.urls import path
from . import views

app_name = "tenkecu"

urlpatterns = [
    path("tennis/5648321799456", views.tennis_list, name="tennis_list"),
    path("voleyball/564444447777714111447777445", views.volleyball_list, name="voleyball_list"),
    path("hockey/54654561321564477498789789789756423145465460004548974000000", views.hockey_list, name="hockey_list"),
    path("tennis/history/<str:match_id>/", views.tennis_history, name="tennis_history"),
    path("tennis/history-export/<str:match_id>/", views.tennis_history_export, name="tennis_history_export",),
    path("volleyball/history/<str:match_id>/", views.volleyball_history, name="volleyball_history"),
    path( "volleyball/history-export/<str:match_id>/", views.volleyball_history_export, name="volleyball_history_export"),
    path("hockey/history/<str:match_id>/", views.hockey_history, name="hockey_history"),
    path("hockey/history-export/<str:match_id>/", views.hockey_history_export, name="hockey_history_export"),
]