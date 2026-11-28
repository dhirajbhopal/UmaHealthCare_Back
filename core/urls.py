from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .views import (login_api, opd_appointment_list, book_opd_appointment, print_opd_slip)

router = DefaultRouter()

urlpatterns = [
    path("opd/appointments/",opd_appointment_list,name="opd_appointment_list"),
    path("opd/book/",views.book_opd_appointment,name="book_opd_appointment"),
    path("opd/walkin/",views.walkin_opd_appointment,name="walkin_opd_appointment"),
    path("opd/print/<int:appointment_id>/",views.print_opd_slip,name="print_opd_slip"),
    path("opd/print/${appointment.id}/",views.print_opd_slip,name="print_opd_slip"),
    path("login/", login_api, name="login"),
    path("", include(router.urls)),
]
