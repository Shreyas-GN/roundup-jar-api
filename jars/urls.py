from django.urls import path

from jars.views.jar_views import JarCreateView, JarDetailView, JarSummaryView, TransactionView

urlpatterns = [
    path("", JarCreateView.as_view(), name="jar-create"),
    path("<int:jar_id>/", JarDetailView.as_view(), name="jar-detail"),
    path("<int:jar_id>/transact/", TransactionView.as_view(), name="jar-transact"),
    path("<int:jar_id>/summary/", JarSummaryView.as_view(), name="jar-summary"),
]
