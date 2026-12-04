
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .models import MedicineDetail, MedicineSellDetail
from .views import (Signup,login_api, opd_appointment_list, book_opd_appointment, print_opd_slip,PasswordResetAPIView,
 PasswordResetConfirmAPIView, ChangePasswordAPIView, medicine_detail, 
 MedicineDetailViewSet, MedicineSaleViewSet, MedicineSaleBillViewSet,
 lab_test_list,lab_patient_search,lab_create_bill, PatientViewSet,
lab_test_list, lab_test_detail,
 )


router = DefaultRouter()

# Medicine Management + Sale Counter
router.register(
    r"medicines",
    MedicineDetailViewSet,
    basename="medicines"
)

# Medicine Sales
router.register(
    r"medicine-sales",
    MedicineSaleViewSet,
    basename="medicine-sales"
)

router.register(
    r"medicine-sale-bills",
    MedicineSaleBillViewSet,
    basename="medicine-sale-bills"
)

router.register(r"patients", PatientViewSet, basename="patients")


urlpatterns = [

    # OPD Management
    path("opd/appointments/", views.opd_appointment_list, name="opd_appointment_list"),
    path("opd/book/", views.book_opd_appointment, name="book_opd_appointment"),
    path("opd/walkin/", views.walkin_opd_appointment, name="walkin_opd_appointment"),
    path("opd/print/<int:appointment_id>/", views.print_opd_slip, name="print_opd_slip"),

    # Image Upload
    path("imageupload/", views.imageupload, name="imageupload"),

    # Authentication
    path("signup/", views.Signup.as_view(), name="Signup"),
    path("login/", views.login_api, name="login"),
    path("sendotp_api/", views.sendotp_api, name="sendotp_api"),

    # Password Management
    path("api/password-reset/", views.PasswordResetAPIView.as_view(), name="password_reset"),
    path("api/reset-password/", views.PasswordResetConfirmAPIView.as_view(), name="reset-password"),
    path("api/change-password/", views.ChangePasswordAPIView.as_view()),

    # Laboratory
    path("lab/patient-search/",views.lab_patient_search,name="lab-patient-search"),
    path("lab/patient-reports/", views.lab_patient_reports, name="lab_patient_reports"),
    path("lab/create-report/", views.create_lab_report, name="create_lab_report"),

     # Medicine Management
    path('medicines/',views.medicine_newentry,name='medicine-newentry'),
    path( 'medicines/<int:pk>/', views.medicine_detail, name='medicine-detail'),
    path('medicines/counter/', views.medicine_counter, name='medicine-counter'),

        # Lab Billing Counter
    path("lab/tests/", lab_test_list,name="lab-test-list"),

    path(
        "lab/create-bill/",
        lab_create_bill,
        name="lab-create-bill"
    ),
    path(
    "lab/patient-billing-history/",
    views.lab_patient_billing_history,
    name="lab-patient-billing-history"
),
    path("lab/tests/", lab_test_list, name="lab-test-list"),
    path("lab/tests/<int:pk>/", lab_test_detail, name="lab-test-detail"),




    # Medicine Management
    path("", include(router.urls)),

]
