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

class OPDAppointment(models.Model):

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

    # Patient Information
    patient_id = models.CharField(
        max_length=30,
        unique=True,
        null=True,
        blank=True,
        editable=False
    )

    patient_name = models.CharField(max_length=150)
    mobile = models.CharField(max_length=15)

    age = models.PositiveSmallIntegerField()

    gender = models.CharField(
        max_length=10,
        choices=GENDER_CHOICES
    )

    problem = models.CharField(
        max_length=50,
        choices=TREATMENT_CHOICES
    )

    # Appointment Information
    booking_type = models.CharField(
        max_length=10,
        choices=BOOKING_TYPES,
        default="Online"
    )

    token_number = models.CharField(
        max_length=30,
        unique=True
    )

    token_date = models.DateField(
        default=timezone.localdate
    )

    # OPD Counter Information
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

    # Date and Time
    printed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        db_table = "opd_appointments"
        ordering = ["id"]

    def __str__(self):
        return (
            f"{self.patient_id or 'New Patient'} - "
            f"{self.token_number} - {self.patient_name}"
        )


##Report  model##########################

class PatientMedicalReport(models.Model):

    # Patient Information
    patient = models.ForeignKey(
        OPDAppointment,
        on_delete=models.PROTECT,
        related_name="medical_reports",
        to_field="patient_id"
    )

    patient_name = models.CharField(max_length=150)

    age = models.PositiveSmallIntegerField()

    referred_by = models.CharField(
        max_length=1500,
        blank=True
    )

    # Report Information
    sample_collection_date = models.DateField()

    report_date = models.DateField()

    investigation = models.CharField(max_length=300)

    result = models.CharField(max_length=300)

    unit = models.CharField(max_length=100, blank=True)

    ref_range = models.CharField(max_length=100, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "patient_medical_reports"
        ordering = ["-report_date", "-id"]

    def __str__(self):
        return (
            f"{self.patient.patient_id} - "
            f"{self.investigation}"
        )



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

    category_type = models.CharField(
    max_length=20,
    choices=[
        ("Tablet", "Tablet"),
        ("Capsule", "Capsule"),
        ("Syrup", "Syrup"),
        ("Cream", "Cream"),
        ("Other", "Other"),
    ],
    default="Tablet"
    )

    manufacturer = models.CharField(
        max_length=150,
        blank=True
    )

    batch_no = models.CharField(max_length=100)

    expiry_date = models.DateField()

    unit = models.CharField(
        max_length=30,
        choices=[
        ("PCS", "PCS"),
        ("Mtr", "Mtr"),
        ("Kg", "Kg"),
        ("Pkt", "Pkt"),
        ("Strip", "Strip"),
        ("Box", "Box"),
        ("Other", "Other"),
    ],
        default="PCS"
    )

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

class MedicineSellDetail(models.Model):

    bill_no = models.CharField(
        max_length=10,
        unique=True,
        editable=False
    )

    sale_date = models.DateTimeField(
        default=timezone.now
    )

    medicine = models.ForeignKey(
        MedicineDetail,
        on_delete=models.PROTECT,
        related_name="sales"
    )

    patient_id = models.CharField(
        max_length=50,
        blank=True
    )

    patient_name = models.CharField(
        max_length=150,
        blank=True
    )

    patient_mobile = models.CharField(
        max_length=15,
        blank=True
    )

    batch_no = models.CharField(max_length=100)

    quantity = models.PositiveIntegerField()

    selling_rate = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    discount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    gst_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=18
    )

    gst_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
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

    # AUTO GENERATE BILL NUMBER
    def save(self, *args, **kwargs):

        if not self.bill_no:

            super().save(*args, **kwargs)

            self.bill_no = f"UMA{self.pk:07d}"

            super().save(update_fields=["bill_no"])

        else:
            super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.bill_no} - {self.medicine.medicine_name}"



class MedicineSaleBill(models.Model):

    bill_no = models.CharField(
        max_length=10,
        unique=True,
        editable=False
    )

    sale_date = models.DateTimeField(default=timezone.now)

    patient_id = models.CharField(max_length=50, blank=True)
    patient_name = models.CharField(max_length=150, blank=True)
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
            self.bill_no = f"UMA{self.pk:07d}"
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

    email = models.EmailField(
        blank=True,
        null=True
    )

    address = models.CharField(max_length=100, blank=True)

    department = models.CharField(
        max_length=100,
        choices=[
            ("Administration", "Administration"),
            ("OPD", "OPD"),
            ("Emergency", "Emergency"),
            ("Pharmacy", "Pharmacy"),
            ("Laboratory", "Laboratory"),
            ("Nursing", "Nursing"),
            ("Accounts", "Accounts"),
            ("Other", "Other"),
        ]
    )

    designation = models.CharField(
        max_length=100,
        choices=[
            ("Doctor", "Dcotor"),
            ("Nurse", "Nurse"),
            ("Ward Boy", "Ward Boy"),
            ("Staff", "Staff"),
            ("Cleaner", "Cleaner"),
            ("Other", "Other"),
        ]
    )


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
