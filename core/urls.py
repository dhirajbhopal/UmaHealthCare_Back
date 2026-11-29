from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .views import (Signup,login_api, opd_appointment_list, book_opd_appointment, print_opd_slip,PasswordResetAPIView, PasswordResetConfirmAPIView, ChangePasswordAPIView,)

router = DefaultRouter()

urlpatterns = [
    path("opd/appointments/",opd_appointment_list,name="opd_appointment_list"),
    path("opd/book/",views.book_opd_appointment,name="book_opd_appointment"),
    path("opd/walkin/",views.walkin_opd_appointment,name="walkin_opd_appointment"),
    path("opd/print/<int:appointment_id>/",views.print_opd_slip,name="print_opd_slip"),
    path("opd/print/${appointment.id}/",views.print_opd_slip,name="print_opd_slip"),
    path('imageupload/',views.imageupload,name='imageupload'),
    path('signup/',Signup.as_view(),name='Signup'),
    path("login/", login_api, name="login"),
    path("sendotp_api/",views.sendotp_api,name="sendotp_api"),
    path('api/password-reset/', views.PasswordResetAPIView.as_view(), name='password_reset'),
    path('api/reset-password/', views.PasswordResetConfirmAPIView.as_view(), name='reset-password'),
    path('api/change-password/',views.ChangePasswordAPIView.as_view(),),
    path("lab/patient-reports/",views.lab_patient_reports,name="lab_patient_reports"),
    path("lab/create-report/",views.create_lab_report,name="create_lab_report"),
    path("", include(router.urls)),
]
