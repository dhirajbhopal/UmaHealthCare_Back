
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DefaultUserAdmin
from django.utils.html import format_html

from .models import (
    MedicineDetail,
    MedicineSellDetail,
    StaffDetail,
    User,
    UserLoginInfo,
    OPDAppointment,
    PatientMedicalReport,
)

# =====================================================
# CUSTOM USER
# =====================================================

@admin.register(User)
class CustomUserAdmin(DefaultUserAdmin):

    list_display = (
        "username",
        "email",
        "role",
        "mobileno",
        "is_active",
        "is_staff",
        "is_superuser",
    )

    list_filter = (
        "is_active",
        "is_staff",
        "is_superuser",
        "role",
        "gender",
    )

    search_fields = (
        "username",
        "email",
        "first_name",
        "last_name",
        "mobileno",
    )

    ordering = ("email",)

    readonly_fields = (
        "last_login",
        "date_joined",
    )

    fieldsets = (
        (None, {
            "fields": (
                "username",
                "email",
                "password",
            )
        }),
        ("Personal Information", {
            "fields": (
                "first_name",
                "last_name",
                "role",
                "image",
                "address",
                "mobileno",
                "gender",
            )
        }),
        ("Permissions", {
            "fields": (
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),
        ("Important Dates", {
            "fields": (
                "last_login",
                "date_joined",
            )
        }),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "username",
                "email",
                "password1",
                "password2",
                "role",
            ),
        }),
    )


# =====================================================
# USER LOGIN INFO
# =====================================================

@admin.register(UserLoginInfo)
class UserLoginInfoAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "user",
    )

    search_fields = ("user__username", "user__email")
    list_per_page = 25




@admin.register(OPDAppointment)
class OPDAppointmentAdmin(admin.ModelAdmin):
    list_display = (
        "token_number",
        "token_date",
        "patient_id",
        "patient_name",
        "mobile",
        "age",
        "gender",
        "problem",
        "booking_type",
        "doctor_name",
        "room_number",
        "status",
        "printed_at",
        "created_at",
    )

    # Edit these columns directly from the admin table view
    list_editable = (
        "doctor_name",
        "room_number",
        "status",
    )

    list_display_links = ("token_number", "patient_name")

    list_filter = (
        "status",
        "booking_type",
        "gender",
        "problem",
        "token_date",
        "created_at",
    )

    search_fields = (
        "token_number",
        "patient_name",
        "mobile",
        "doctor_name",
        "room_number",
    )

    readonly_fields = ("created_at",)
    date_hierarchy = "token_date"
    ordering = ("id",)
    list_per_page = 25

    fieldsets = (
        (
            "Patient Information",
            {
                "fields": ("patient_name", "mobile", "age", "gender", "problem"),
            },
        ),
        (
            "Appointment Information",
            {
                "fields": ("token_number", "token_date", "booking_type"),
            },
        ),
        (
            "OPD Counter Information",
            {
                "fields": ("doctor_name", "room_number", "status"),
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("printed_at", "created_at"),
            },
        ),
    )

    actions = ["mark_as_printed", "mark_as_pending"]

    @admin.action(description="Mark selected appointments as Printed")
    def mark_as_printed(self, request, queryset):
        now = timezone.now()
        updated = queryset.update(status="Printed", printed_at=now)
        self.message_user(request, f"{updated} appointment(s) marked as Printed.")

    @admin.action(description="Mark selected appointments as Pending")
    def mark_as_pending(self, request, queryset):
        updated = queryset.update(status="Pending")
        self.message_user(request, f"{updated} appointment(s) marked as Pending.")






@admin.register(PatientMedicalReport)
class PatientMedicalReportAdmin(admin.ModelAdmin):

    # Table columns
    list_display = (
        "id",
        "get_patient_id",
        "patient_name",
        "age",
        "referred_by",
        "sample_collection_date",
        "report_date",
        "investigation",
        "result",
        "unit",
        "ref_range",
        "created_at",
    )

    # Search functionality
    search_fields = (
        "patient__patient_id",
        "patient_name",
        "referred_by",
        "investigation",
        "result",
    )

    # Filters
    list_filter = (
        "sample_collection_date",
        "report_date",
        "investigation",
        "created_at",
    )

    # Default sorting
    ordering = (
        "-report_date",
        "-id",
    )

    # Read-only fields
    readonly_fields = (
        "created_at",
    )

    # Records per page
    list_per_page = 25

    # Date hierarchy
    date_hierarchy = "report_date"

    # Display patient ID
    @admin.display(description="Patient ID", ordering="patient__patient_id")
    def get_patient_id(self, obj):
        return obj.patient.patient_id if obj.patient else "-"



# =====================================================
# 1. MEDICINE DETAIL ADMIN
# =====================================================

@admin.register(MedicineDetail)
class MedicineDetailAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "medicine_code",
        "medicine_name",
        "category_type",
        "batch_no",
        "expiry_date",
        "quantity",
        "purchase_rate",
        "selling_rate",
        "status",
    )

    search_fields = (
        "medicine_code",
        "medicine_name",
        "generic_name",
        "batch_no",
        "manufacturer",
    )

    list_filter = (
        "category_type",
        "unit",
        "status",
        "expiry_date",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_per_page = 25


# =====================================================
# 2. MEDICINE SELL DETAIL ADMIN
# =====================================================

@admin.register(MedicineSellDetail)
class MedicineSellDetailAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "bill_no",
        "sale_date",
        "medicine",
        "patient_id",
        "patient_name",
        "quantity",
        "selling_rate",
        "discount",
        "total_amount",
        "payment_mode",
        "sold_by",
    )

    search_fields = (
        "bill_no",
        "patient_id",
        "patient_name",
        "patient_mobile",
        "medicine__medicine_name",
    )

    list_filter = (
        "payment_mode",
        "sale_date",
        "created_at",
    )

    readonly_fields = (
        "bill_no",
        "created_at",
    )

    list_per_page = 25


# =====================================================
# 3. STAFF DETAIL ADMIN
# =====================================================

@admin.register(StaffDetail)
class StaffDetailAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "staff_id",
        "full_name",
        "gender",
        "mobile_no",
        "department",
        "designation",
        "joining_date",
        "employment_type",
        "salary",
        "status",
    )

    search_fields = (
        "staff_id",
        "full_name",
        "mobile_no",
        "email",
        "department",
        "designation",
    )

    list_filter = (
        "gender",
        "department",
        "designation",
        "employment_type",
        "status",
    )

    readonly_fields = (
        "staff_id",
        "created_at",
        "updated_at",
    )

    list_per_page = 25
