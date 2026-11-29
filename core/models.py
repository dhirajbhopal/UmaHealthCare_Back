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
        max_length=150,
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

