from django.urls import path

from . import history, live, team, timers, views

urlpatterns = [
    path("zaman/", timers.timer, name="timer"),
    path("panolar/<int:board_id>/gecmis/", history.board_history, name="board_history"),
    path("canli/", live.events, name="events"),
    path("alanlar/", team.spaces, name="spaces"),
    path("alanlar/<int:pk>/", team.space_detail, name="space"),
    path("alanlar/<int:pk>/davet/", team.invite, name="invite"),
    path("alanlar/<int:pk>/uye/<int:member_id>/", team.change_member, name="member"),
    path("alanlar/<int:pk>/paylas/", team.share, name="share"),
    path("davet/<int:pk>/", team.respond, name="respond"),
    path("bildirimler/", team.inbox, name="inbox"),
    path("dosya/<int:pk>/", team.download, name="download"),
    path("panolar/<int:board_id>/kart/<int:pk>/yorum/", team.post_activity, name="post_activity"),
    path("", views.home, name="home"),
    path("panolar/", views.board_index, name="board_index"),
    path("panolar/<int:board_id>/favori/", views.favorite_board, name="board_favorite"),
    path("panolar/yeni/", views.BoardCreate.as_view(), name="board_create"),
    path("panolar/ornek/", views.demo_board, name="demo_board"),
    path("panolar/<int:board_id>/", views.board_detail, name="board_detail"),
    path("panolar/<int:board_id>/duzenle/", views.BoardEdit.as_view(), name="board_edit"),
    path("panolar/<int:board_id>/sil/", views.BoardDelete.as_view(), name="board_delete"),
    path("panolar/<int:board_id>/sutun/yeni/", views.ColumnCreate.as_view(), name="column_create"),
    path("panolar/<int:board_id>/sutun/<int:pk>/duzenle/", views.ColumnEdit.as_view(), name="column_edit"),
    path("panolar/<int:board_id>/sutun/<int:pk>/sil/", views.ColumnDelete.as_view(), name="column_delete"),
    path("panolar/<int:board_id>/sutun/<int:pk>/tasi/", views.move_column, name="column_move"),
    path("panolar/<int:board_id>/sutun/<int:column_id>/kart/yeni/", views.CardCreate.as_view(), name="card_create"),
    path("panolar/<int:board_id>/kart/<int:pk>/duzenle/", views.CardEdit.as_view(), name="card_edit"),
    path("panolar/<int:board_id>/kart/<int:pk>/sil/", views.CardDelete.as_view(), name="card_delete"),
    path("panolar/<int:board_id>/kart/tasi/", views.move_card, name="card_move"),
]
