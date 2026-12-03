
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    User,
    UserLoginInfo,
    OPDAppointment,
    PatientMedicalReport,
    LabTest,
    LabBill,
    LabBillItem,
    MedicineDetail,
    MedicineSaleBill,
    MedicineSellDetail,
    StaffDetail,
)


# =====================================================
# CUSTOM USER ADMIN
# =====================================================

@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):

    list_display = (
        "username",
        "email",
        "mobileno",
        "role",
        "gender",
        "is_staff",
        "is_active",
    )

    search_fields = (
        "username",
        "email",
        "mobileno",
        "role",
    )

    list_filter = (
        "role",
        "gender",
        "is_staff",
        "is_superuser",
        "is_active",
    )

    ordering = ("-id",)

    fieldsets = BaseUserAdmin.fieldsets + (
        ("Additional Information", {
            "fields": (
                "mobileno",
                "gender",
                "role",
                "address",
                "image",
            )
        }),
    )


# =====================================================
# USER LOGIN INFORMATION
# =====================================================

@admin.register(UserLoginInfo)
class UserLoginInfoAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "ip_address",
        "city",
        "region",
        "country",
        "browser",
        "os",
        "device",
        "login_time",
    )

    search_fields = (
        "user__username",
        "user__email",
        "ip_address",
        "city",
        "country",
    )

    list_filter = (
        "country",
        "region",
        "browser",
        "os",
        "login_time",
    )

    readonly_fields = ("login_time",)

    date_hierarchy = "login_time"

    ordering = ("-login_time",)


# =====================================================
# OPD APPOINTMENT / PATIENT
# =====================================================

@admin.register(OPDAppointment)
class OPDAppointmentAdmin(admin.ModelAdmin):

    list_display = (
        "patient_id",
        "patient_name",
        "patient_category",
        "mobile",
        "age",
        "gender",
        "problem",
        "booking_type",
        "token_number",
        "doctor_name",
        "room_number",
        "status",
        "created_at",
    )

    search_fields = (
        "patient_id",
        "patient_name",
        "mobile",
        "token_number",
        "patient_address",
    )

    list_filter = (
        "patient_category",
        "booking_type",
        "gender",
        "problem",
        "status",
        "token_date",
    )

    readonly_fields = (
        "patient_id",
        "created_at",
        "printed_at",
    )

    date_hierarchy = "created_at"

    ordering = ("-id",)


# =====================================================
# PATIENT MEDICAL REPORT
# =====================================================

@admin.register(PatientMedicalReport)
class PatientMedicalReportAdmin(admin.ModelAdmin):

    list_display = (
        "get_patient_id",
        "get_patient_name",
        "investigation",
        "billed_item",
        "result",
        "unit",
        "sample_collection_date",
        "report_date",
        "created_at",
    )

    search_fields = (
        "patient__patient_id",
        "patient__patient_name",
        "patient__mobile",
        "investigation",
        "result",
    )

    list_filter = (
        "sample_collection_date",
        "report_date",
    )

    readonly_fields = ("created_at",)

    date_hierarchy = "report_date"

    ordering = ("-id",)

    @admin.display(description="Patient ID")
    def get_patient_id(self, obj):
        return obj.patient.patient_id

    @admin.display(description="Patient Name")
    def get_patient_name(self, obj):
        return obj.patient.patient_name


# =====================================================
# LAB TEST MASTER
# =====================================================

@admin.register(LabTest)
class LabTestAdmin(admin.ModelAdmin):

    list_display = (
        "test_name",
        "test_code",
        "category",
        "rate",
        "status",
        "created_at",
    )

    search_fields = (
        "test_name",
        "test_code",
        "category",
    )

    list_filter = (
        "category",
        "status",
        "created_at",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = ("test_name",)


# =====================================================
# LAB BILL ITEM INLINE
# =====================================================

class LabBillItemInline(admin.TabularInline):

    model = LabBillItem

    extra = 0

    fields = (
        "test_name",
        "test_code",
        "rate",
        "quantity",
        "discount",
        "total_amount",
    )


# =====================================================
# LAB BILL
# =====================================================

@admin.register(LabBill)
class LabBillAdmin(admin.ModelAdmin):

    list_display = (
        "bill_number",
        "get_patient_id",
        "get_patient_name",
        "bill_date",
        "subtotal",
        "discount",
        "total_amount",
        "paid_amount",
        "due_amount",
        "payment_status",
        "payment_mode",
    )

    search_fields = (
        "bill_number",
        "patient__patient_id",
        "patient__patient_name",
        "patient__mobile",
    )

    list_filter = (
        "payment_status",
        "payment_mode",
        "bill_date",
    )

    readonly_fields = (
        "bill_number",
        "created_at",
        "updated_at",
    )

    date_hierarchy = "bill_date"

    ordering = ("-id",)

    inlines = [LabBillItemInline]

    @admin.display(description="Patient ID")
    def get_patient_id(self, obj):
        return obj.patient.patient_id

    @admin.display(description="Patient Name")
    def get_patient_name(self, obj):
        return obj.patient.patient_name


# =====================================================
# MEDICINE DETAIL / STOCK
# =====================================================

@admin.register(MedicineDetail)
class MedicineDetailAdmin(admin.ModelAdmin):

    list_display = (
        "medicine_code",
        "medicine_name",
        "generic_name",
        "category_type",
        "manufacturer",
        "batch_no",
        "expiry_date",
        "purchase_rate",
        "selling_rate",
        "quantity",
        "minimum_stock",
        "status",
        "created_by",
    )

    search_fields = (
        "medicine_code",
        "medicine_name",
        "generic_name",
        "manufacturer",
        "batch_no",
        "supplier_name",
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

    date_hierarchy = "created_at"

    ordering = ("medicine_name",)


# =====================================================
# MEDICINE SALE BILL INLINE
# =====================================================

class MedicineSellDetailInline(admin.TabularInline):

    model = MedicineSellDetail

    extra = 0

    fields = (
        "medicine",
        "batch_no",
        "quantity",
        "selling_rate",
        "discount",
        "gst_percentage",
        "gst_amount",
        "total_amount",
    )

    readonly_fields = ()


# =====================================================
# MEDICINE SALE BILL
# =====================================================

@admin.register(MedicineSaleBill)
class MedicineSaleBillAdmin(admin.ModelAdmin):

    list_display = (
        "bill_no",
        "sale_date",
        "patient_id",
        "patient_name",
        "patient_mobile",
        "subtotal",
        "gst_amount",
        "discount",
        "grand_total",
        "payment_mode",
        "sold_by",
    )

    search_fields = (
        "bill_no",
        "patient_id",
        "patient_name",
        "patient_mobile",
    )

    list_filter = (
        "payment_mode",
        "sale_date",
    )

    readonly_fields = (
        "bill_no",
        "created_at",
    )

    date_hierarchy = "sale_date"

    ordering = ("-id",)

    inlines = [MedicineSellDetailInline]


# =====================================================
# MEDICINE SELL DETAIL
# =====================================================

@admin.register(MedicineSellDetail)
class MedicineSellDetailAdmin(admin.ModelAdmin):

    list_display = (
        "bill_no",
        "sale_bill",
        "medicine",
        "batch_no",
        "quantity",
        "selling_rate",
        "discount",
        "gst_percentage",
        "gst_amount",
        "total_amount",
        "payment_mode",
        "sold_by",
        "sale_date",
    )

    search_fields = (
        "bill_no",
        "sale_bill__bill_no",
        "medicine__medicine_name",
        "medicine__medicine_code",
        "patient_id",
        "patient_name",
        "patient_mobile",
    )

    list_filter = (
        "payment_mode",
        "sale_date",
        "medicine",
    )

    readonly_fields = (
        "bill_no",
        "created_at",
    )

    date_hierarchy = "sale_date"

    ordering = ("-id",)


# =====================================================
# STAFF DETAIL
# =====================================================

@admin.register(StaffDetail)
class StaffDetailAdmin(admin.ModelAdmin):

    list_display = (
        "staff_id",
        "full_name",
        "gender",
        "mobile_no",
        "email",
        "department",
        "designation",
        "joining_date",
        "salary",
        "employment_type",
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
        "employment_type",
        "status",
        "joining_date",
    )

    readonly_fields = (
        "staff_id",
        "created_at",
        "updated_at",
    )

    date_hierarchy = "joining_date"

    ordering = ("-id",)
