from django.conf import settings
from django.db import models
import os
import datetime
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser, AbstractBaseUser
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import models, transaction 
from django.db.models import Max
from pathlib import Path
from django.db.models import Q
from decimal import Decimal
import uuid

# Create your models here.

def filepathadmin(req,filename):
    old_filename = filename
    timeNow = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    filename= "%s%s" % (timeNow,old_filename)
    return os.path.join('uploads/',filename)
  


class CustomUserManager(BaseUserManager):
    def create_user(self, email, password, **extra_fields):
        email = self.normalize_email(email)

        user = self.model(email=email, **extra_fields)

        user.set_password(password)

        user.save()

        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser has to have is_staff being True")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser has to have is_superuser being True")

        return self.create_user(email=email, password=password, **extra_fields)



class User(AbstractUser):
    username = models.CharField(max_length=50, unique=True, blank=False ,null=False)
    email = models.EmailField(unique=True,null=False)
    #image=models.ImageField(upload_to=filepathadmin,null=True,blank=True,default='staticfiles/images/PATEL_LOGO.png')
    mobileno=models.CharField(max_length=15,null=True,blank=True)
    gender=models.CharField(max_length=15,null=True,blank=True)
    role=models.CharField(max_length=30,null=True,blank=True)
    address=models.CharField(max_length=200,null=True,blank=True)
    objects = CustomUserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]
    image = models.ImageField(
        upload_to='uploads/',
        blank=True,
        null=True,
        default='staticfiles/images/PATEL_LOGO.png'
    )


    def __str__(self):
        return self.username



class UserLoginInfo(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    ip_address = models.GenericIPAddressField()
    city = models.CharField(max_length=100, blank=True, null=True)
    region = models.CharField(max_length=100, blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    browser = models.CharField(max_length=100, blank=True, null=True)
    os = models.CharField(max_length=100, blank=True, null=True)
    device = models.CharField(max_length=100, blank=True, null=True)
    login_time = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.ip_address}"

##OPD appointment model##########################


from django.db import models, transaction
from django.utils import timezone


class OPDAppointment(models.Model):

    PATIENT_CATEGORY_CHOICES = [
        ("OPD", "OPD Patient"),
        ("External", "External Patient"),
    ]

    BOOKING_TYPES = [
        ("Online", "Online"),
        ("Walk-in", "Walk-in"),
    ]

    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]

    TREATMENT_CHOICES = [
        ("Full Body PAIN", "Full Body PAIN"),
        ("Breathing & Heart Issues", "Breathing & Heart Issues"),
        ("Injuries & Bleeding", "Injuries & Bleeding"),
        ("Illnesses & Infections", "Illnesses & Infections"),
        ("Neurological & Sudden Changes", "Neurological & Sudden Changes"),
        ("Road Accident", "Road Accident"),
        ("Falling From Height", "Falling From Height"),
        ("Pregnancy", "Pregnancy"),
        ("Delivery", "Delivery"),
    ]

    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Printed", "Printed"),
    ]

    # Patient Category
    patient_category = models.CharField(
        max_length=20,
        choices=PATIENT_CATEGORY_CHOICES,
        default="OPD",
        db_index=True
    )

    # Common Patient ID
    patient_id = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True,
        editable=False,
        db_index=True
    )

    # Patient Details
    patient_name = models.CharField(max_length=150)

    patient_address = models.CharField(
        max_length=300,
        blank=True
    )

    mobile = models.CharField(
        max_length=15,
        blank=True,
        db_index=True
    )

    age = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES,
        blank=True
    )

    # OPD Details
    problem = models.CharField(
        max_length=100,
        choices=TREATMENT_CHOICES,
        blank=True
    )

    booking_type = models.CharField(
        max_length=10,
        choices=BOOKING_TYPES,
        default="Online",
        blank=True
    )

    token_number = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True
    )

    token_date = models.DateField(
        default=timezone.localdate,
        null=True,
        blank=True
    )

    doctor_name = models.CharField(
        max_length=150,
        blank=True
    )

    room_number = models.CharField(
        max_length=30,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Pending"
    )

    printed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "opd_appointments"
        ordering = ["id"]

    def generate_external_patient_id(self):
        """
        Call this method ONLY from Lab Billing bill-generation
        process after creating a new External patient.
        """

        if self.patient_category != "External":
            raise ValueError("Only External patients can receive EXT IDs.")

        if self.patient_id:
            return self.patient_id

        with transaction.atomic():
            patient = OPDAppointment.objects.select_for_update().get(pk=self.pk)

            if not patient.patient_id:
                patient.patient_id = f"EXT{patient.pk:06d}"
                patient.save(update_fields=["patient_id"])

            self.patient_id = patient.patient_id

        return self.patient_id

    def __str__(self):
        return (
            f"{self.patient_id or 'New Patient'} - "
            f"{self.patient_name}"
        )

#///lAB Medical report/////////////

class PatientMedicalReport(models.Model):

    # Mandatory Patient ForeignKey
    patient = models.ForeignKey(
        OPDAppointment,
        on_delete=models.PROTECT,
        related_name="medical_reports",
        to_field="patient_id"
     )

    # Report Details
    billed_item = models.OneToOneField(
        "LabBillItem",
        on_delete=models.PROTECT,
        related_name="medical_report",
        null=True,
        blank=True
        )

    lab_report_text = models.TextField(
        blank=True
    )

    sample_collection_date = models.DateField()

    report_date = models.DateField()

    investigation = models.CharField(
        max_length=300
    )

    result = models.CharField(
        max_length=300
    )

    unit = models.CharField(
        max_length=100,
        blank=True
    )

    ref_range = models.CharField(
        max_length=100,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "patient_medical_reports"
        ordering = ["-report_date", "-id"]

    def __str__(self):
        return (
            f"{self.patient.patient_id} - "
            f"{self.patient.patient_name} - "
            f"{self.investigation}"
        )

#C LAb test items///
class LabBillItem(models.Model):

    bill = models.ForeignKey(
        "LabBill",
        on_delete=models.CASCADE,
        related_name="items"
    )

    test_name = models.CharField(max_length=200)

    test_code = models.CharField(
        max_length=50,
        blank=True
    )

    rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00")
    )

    quantity = models.PositiveIntegerField(default=1)

    discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00")
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "lab_bill_items"
        ordering = ["id"]

    def __str__(self):
        return f"{self.test_name} - {self.bill.bill_number}"


#//lab bill paymnet////
class LabBill(models.Model):

    PAYMENT_STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Partial", "Partial"),
        ("Paid", "Paid"),
    ]

    PAYMENT_MODE_CHOICES = [
        ("Cash", "Cash"),
        ("UPI", "UPI"),
        ("Card", "Card"),
    ]

    bill_number = models.CharField(
        max_length=30,
        unique=True,
        blank=True,
        editable=False
    )

    # OPD / External patient linking
    patient = models.ForeignKey(
        "OPDAppointment",
        to_field="patient_id",
        on_delete=models.PROTECT,
        related_name="lab_bills"
    )

    bill_date = models.DateTimeField(default=timezone.now)

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )

    discount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )

    paid_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )

    due_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00")
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="Pending"
    )

    payment_mode = models.CharField(
        max_length=30,
        choices=PAYMENT_MODE_CHOICES,
        default="Cash"
    )

    payment_date = models.DateTimeField(
        null=True,
        blank=True
    )

    remarks = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "lab_bills"
        ordering = ["-id"]

    def save(self, *args, **kwargs):
        if not self.bill_number:
            super().save(*args, **kwargs)
            self.bill_number = f"UMA-LB-{self.pk:07d}"
            return super().save(update_fields=["bill_number"])

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.bill_number} - {self.patient.patient_name}"



# =====================================================
# 1. MEDICINE DETAIL / STOCK ENTRY
# =====================================================

class MedicineDetail(models.Model):

    medicine_code = models.CharField(
        max_length=50,
        unique=True
    )

    medicine_name = models.CharField(max_length=300)

    generic_name = models.CharField(
        max_length=300,
        blank=True
    )

    category_type = models.CharField(max_length=20,)

    manufacturer = models.CharField(max_length=150,blank=True)

    batch_no = models.CharField(max_length=100)

    expiry_date = models.DateField()

    unit = models.CharField(max_length=30,)

    purchase_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    selling_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    gst_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=18
    )

    quantity = models.PositiveIntegerField(default=0)

    minimum_stock = models.PositiveIntegerField(default=10)

    supplier_name = models.CharField(
        max_length=200,
        blank=True
    )

    status = models.BooleanField(default=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="medicine_entries"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "medicine_detail"
        ordering = ["medicine_name"]

    def __str__(self):
        return f"{self.medicine_name} - {self.batch_no}"

    @property
    def is_expired(self):
        return self.expiry_date < timezone.localdate()


# =====================================================
# 2. MEDICINE SELL DETAIL
# =====================================================

class MedicineSaleBill(models.Model):

    bill_no = models.CharField(
        max_length=20,
        unique=True,
        editable=False
    )

    sale_date = models.DateTimeField(default=timezone.now)

    patient_id = models.CharField(max_length=50, blank=True)
    patient_name = models.CharField(max_length=150, blank=True)
    patient_address = models.CharField(max_length=300, blank=True)
    patient_mobile = models.CharField(max_length=15, blank=True)

    payment_mode = models.CharField(
        max_length=20,
        choices=[
            ("Cash", "Cash"),
            ("UPI", "UPI"),
            ("Card", "Card"),
            ("Online", "Online"),
            ("Credit", "Credit"),
        ],
        default="Cash"
    )

    subtotal = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )

    gst_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )

    discount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )

    grand_total = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )

    sold_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="medicine_sale_bills"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "medicine_sale_bill"
        ordering = ["-id"]

    def save(self, *args, **kwargs):
        if not self.bill_no:
            super().save(*args, **kwargs)
            self.bill_no = f"UMA-MB-{self.pk:07d}"
            super().save(update_fields=["bill_no"])
        else:
            super().save(*args, **kwargs)

    def __str__(self):
        return self.bill_no


### Medecine sales bill################

class MedicineSellDetail(models.Model):

    sale_bill = models.ForeignKey(
        MedicineSaleBill,
        on_delete=models.PROTECT,
        related_name="items",
        null=True,
        blank=True
    )

    # Non-unique now: all rows in one bill share the same number
    bill_no = models.CharField(
        max_length=10,
        editable=False,
        db_index=True
    )

    sale_date = models.DateTimeField(default=timezone.now)

    medicine = models.ForeignKey(
        MedicineDetail,
        on_delete=models.PROTECT,
        related_name="sales"
    )

    patient_id = models.CharField(max_length=50, blank=True)
    patient_name = models.CharField(max_length=150, blank=True)
    patient_address = models.CharField(max_length=300, blank=True)
    patient_mobile = models.CharField(max_length=15, blank=True)

    batch_no = models.CharField(max_length=100)

    quantity = models.PositiveIntegerField()

    selling_rate = models.DecimalField(
        max_digits=10, decimal_places=2
    )

    discount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0
    )

    gst_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=18
    )

    gst_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0
    )

    total_amount = models.DecimalField(
        max_digits=12, decimal_places=2
    )

    payment_mode = models.CharField(
        max_length=20,
        choices=[
            ("Cash", "Cash"),
            ("UPI", "UPI"),
            ("Card", "Card"),
            ("Online", "Online"),
            ("Credit", "Credit"),
        ],
        default="Cash"
    )

    sold_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="medicine_sales"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "medicine_sell_detail"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.bill_no} - {self.medicine.medicine_name}"



### Staff Detail################


class StaffDetail(models.Model):

    staff_id = models.CharField(
        max_length=20,
        unique=True,
        editable=False
    )

    full_name = models.CharField(max_length=150)

    gender = models.CharField(
        max_length=10,
        choices=[
            ("Male", "Male"),
            ("Female", "Female"),
        ]
    )

    date_of_birth = models.DateField(
        null=True,
        blank=True
    )

    mobile_no = models.CharField(max_length=15, unique=True)

    email = models.EmailField(blank=True,null=True)

    address = models.CharField(max_length=100, blank=True)

    department = models.CharField(max_length=100)

    designation = models.CharField(max_length=100)


    qualification = models.CharField(
        max_length=150,
        blank=True
    )

    joining_date = models.DateField()

    salary = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        default=0
    )

    employment_type = models.CharField(
        max_length=20,
        choices=[
            ("Permanent", "Permanent"),
            ("Contract", "Contract"),
            ("Temporary", "Temporary"),
        ],
        default="Permanent"
    )

    status = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "staff_detail"
        ordering = ["-id"]

    def save(self, *args, **kwargs):
        if not self.staff_id:
            super().save(*args, **kwargs)
            self.staff_id = f"STF{self.pk:06d}"
            super().save(update_fields=["staff_id"])
        else:
            super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.staff_id} - {self.full_name}"


class LabTest(models.Model):

    test_name = models.CharField(max_length=200)
    test_code = models.CharField(max_length=50, unique=True)
    category = models.CharField(max_length=100, blank=True)

    rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00")
    )

    description = models.TextField(blank=True)
    status = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "lab_tests"
        ordering = ["test_name"]

    def __str__(self):
        return f"{self.test_name} ({self.test_code})"