from django.urls import path

from . import views

urlpatterns = [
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
