from django.http import JsonResponse
from django.views import View
from django.contrib.auth.hashers import make_password
from django.contrib.auth.hashers import check_password
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.core.files.base import ContentFile
from django.utils.decorators import method_decorator
from core.models import User, UserLoginInfo
from django.contrib.auth.models import User
from rest_framework import serializers
from django.db.models import Sum
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from .utils import get_client_ip, get_geo_info, get_device_info
from rest_framework.authtoken.models import Token
from django.views.decorators.http import require_POST
from rest_framework.authentication import TokenAuthentication
import json
import json
import uuid
import os
import base64
import random
import string
import smtplib
from django.db import transaction
from django.contrib.auth import authenticate, login, logout
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from rest_framework.decorators import action
import qrcode
from io import BytesIO
from rest_framework.views import APIView
from django.http import HttpResponse
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.http import (urlsafe_base64_encode,urlsafe_base64_decode)
from django.utils.encoding import force_bytes
from rest_framework import viewsets
from django.db import IntegrityError
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from django.contrib.auth import get_user_model
from datetime import datetime
from .serializers import UserLoginInfoSerializer
from rest_framework.decorators import api_view
from rest_framework import status
from decimal import Decimal, ROUND_HALF_UP
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from django.middleware.csrf import get_token
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.core.files.images import get_image_dimensions
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from rest_framework.permissions import IsAuthenticated
from .models import MedicineDetail, MedicineSellDetail,MedicineSaleBill
from .serializers import (MedicineDetailSerializer, 
    MedicineCounterSerializer, MedicineSaleSerializer,
     MedicineSaleBillSerializer,
    MedicineSaleSerializer,
    PatientSerializer
    )

User = get_user_model()

from datetime import datetime
from django.db import connection, transaction, DatabaseError , IntegrityError
from django.utils import timezone
from rest_framework.decorators import (api_view,permission_classes,authentication_classes,)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import OPDAppointment,PatientMedicalReport
import threading
from rest_framework_simplejwt.authentication import JWTAuthentication
from .permissions import IsAuthorizedHospitalUser
from django.utils.dateparse import parse_date
from rest_framework import status
import logging

from rest_framework import viewsets, filters
from rest_framework.permissions import AllowAny
from rest_framework import viewsets, filters
from .serializers import PatientSerializer
logger = logging.getLogger(__name__)
OPD_TOKEN_LOCK = threading.Lock()



# -------------------------------------------------
# COMMON TOKEN GENERATOR
# Online and Walk-in use the same daily sequence
# -------------------------------------------------

def create_opd_appointment(data, booking_type):

    patient_name = str(data.get("patient_name", "")).strip()
    mobile = str(data.get("mobile", "")).strip()
    gender = str(data.get("gender", "")).strip()
    problem = str(data.get("problem", "")).strip()

    try:
        age = int(data.get("age"))
    except (TypeError, ValueError):
        return None, "Please enter a valid age."

    if not patient_name or not mobile:
        return None, "Patient name and mobile number are required."

    if not mobile.isdigit() or not 10 <= len(mobile) <= 15:
        return None, "Enter a valid mobile number."

    if not 0 <= age <= 120:
        return None, "Age must be between 0 and 120."

    if gender not in dict(OPDAppointment.GENDER_CHOICES):
        return None, "Please select a valid gender."

    if problem not in dict(OPDAppointment.TREATMENT_CHOICES):
        return None, "Please select a valid problem."

    if booking_type not in dict(OPDAppointment.BOOKING_TYPES):
        return None, "Invalid booking type."

    today = timezone.localdate()
    date_code = today.strftime("%Y%m%d")
    prefix = f"OPD-{date_code}-"
    lock_name = f"opd_token_{date_code}"

    mysql_lock = False
    sqlite_lock = False

    try:

        # SQLite lock
        if connection.vendor == "sqlite":

            sqlite_lock = OPD_TOKEN_LOCK.acquire(timeout=15)

            if not sqlite_lock:
                return None, "Token generation is busy. Please try again."

        # MySQL database lock
        elif connection.vendor == "mysql":

            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT GET_LOCK(%s, 15)",
                    [lock_name]
                )
                result = cursor.fetchone()

            if not result or result[0] != 1:
                return None, "Token generation is busy. Please try again."

            mysql_lock = True

        with transaction.atomic():

            existing_tokens = (
                OPDAppointment.objects
                .filter(
                    token_date=today,
                    token_number__startswith=prefix
                )
                .values_list("token_number", flat=True)
            )

            valid_numbers = []

            for existing_token in existing_tokens:
                try:
                    number = int(
                        existing_token.rsplit("-", 1)[-1]
                    )
                    valid_numbers.append(number)
                except (ValueError, TypeError, AttributeError):
                    continue

            next_number = max(valid_numbers, default=0) + 1

            token_number = f"{prefix}{next_number:04d}"

            appointment = OPDAppointment.objects.create(
                patient_name=patient_name,
                mobile=mobile,
                age=age,
                gender=gender,
                problem=problem,
                booking_type=booking_type,
                token_number=token_number,
                token_date=today,
            )

        return appointment, None

    except (DatabaseError, ValueError, IntegrityError) as e:

        print("OPD TOKEN ERROR:", repr(e))

        return None, "Unable to generate token. Please try again."

    finally:

        if mysql_lock:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT RELEASE_LOCK(%s)",
                        [lock_name]
                    )
            except DatabaseError:
                pass

        if sqlite_lock:
            OPD_TOKEN_LOCK.release()


# -------------------------------------------------
# PUBLIC ONLINE BOOKING
# POST /api/opd/book/
# -------------------------------------------------

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def book_opd_appointment(request):

    appointment, error = create_opd_appointment(
        request.data,
        "Online"
    )

    if error:
        return Response(
            {"error": error},
            status=status.HTTP_400_BAD_REQUEST
        )

    return Response({
        "message": "Appointment booked successfully.",
        "appointment": {
            "id": appointment.id,
            "patient_id": appointment.patient_id,
            "patient_name": appointment.patient_name,
            "mobile": appointment.mobile,
            "age": appointment.age,
            "gender": appointment.gender,
            "problem": appointment.problem,
            "token_number": appointment.token_number,
            "token_date": str(appointment.token_date),
            "booking_type": appointment.booking_type,
            "status": appointment.status,
        }
    }, status=status.HTTP_201_CREATED)


# -------------------------------------------------
# WALK-IN OPD APPOINTMENT
# POST /api/opd/walkin/
# -------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def walkin_opd_appointment(request):

    appointment, error_message = create_opd_appointment(
        request.data,
        "Walk-in"
    )

    if error_message:
        return Response(
            {"detail": error_message},
            status=status.HTTP_400_BAD_REQUEST
        )

    return Response({
        "message": "Walk-in patient registered successfully.",
        "appointment": {
            "id": appointment.id,
            "patient_id": appointment.patient_id,
            "patient_name": appointment.patient_name,
            "mobile": appointment.mobile,
            "age": appointment.age,
            "gender": appointment.gender,
            "problem": appointment.problem,
            "booking_type": appointment.booking_type,
            "token_number": appointment.token_number,
            "token_date": str(appointment.token_date),
            "doctor_name": appointment.doctor_name,
            "room_number": appointment.room_number,
            "status": appointment.status,
        }
    }, status=status.HTTP_201_CREATED)


# -------------------------------------------------
# STAFF OPD MANAGEMENT AND PRINTING
# POST /api/opd/print/<appointment_id>/
# -------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def print_opd_slip(request, appointment_id):

    doctor_name = str(
        request.data.get("doctor_name", "")
    ).strip()

    room_number = str(
        request.data.get("room_number", "")
    ).strip()

    if not doctor_name:
        return Response(
            {"detail": "Please assign a doctor."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not room_number:
        return Response(
            {"detail": "Please assign a room number."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:

        with transaction.atomic():

            appointment = get_object_or_404(
                OPDAppointment.objects.select_for_update(),
                id=appointment_id
            )

            # Generate Patient ID only once
            if not appointment.patient_id:

                appointment.patient_id = (
                    f"PAT-{uuid.uuid4().hex[:12].upper()}"
                )

            # Assign doctor and room
            appointment.doctor_name = doctor_name
            appointment.room_number = room_number

            # Update print status
            appointment.status = "Printed"
            appointment.printed_at = timezone.now()

            appointment.save(
                update_fields=[
                    "patient_id",
                    "doctor_name",
                    "room_number",
                    "status",
                    "printed_at",
                ]
            )

        return Response({
            "message": "OPD slip prepared successfully.",
            "appointment": {
                "id": appointment.id,
                "patient_id": appointment.patient_id,
                "patient_name": appointment.patient_name,
                "mobile": appointment.mobile,
                "age": appointment.age,
                "gender": appointment.gender,
                "problem": appointment.problem,
                "booking_type": appointment.booking_type,
                "token_number": appointment.token_number,
                "token_date": str(appointment.token_date),
                "doctor_name": appointment.doctor_name,
                "room_number": appointment.room_number,
                "status": appointment.status,
                "printed_at": appointment.printed_at,
            },
            "opd_fee": 100,
        }, status=status.HTTP_200_OK)

    except IntegrityError as e:

        print("PATIENT ID ERROR:", repr(e))

        return Response(
            {"detail": "Unable to generate Patient ID. Please try again."},
            status=status.HTTP_400_BAD_REQUEST
        )


# -------------------------------------------------
# OPD APPOINTMENT LIST
# GET /api/opd/appointments/
# -------------------------------------------------

@api_view(["GET"])
@permission_classes([IsAuthorizedHospitalUser])
def opd_appointment_list(request):

    today = timezone.localdate()

    appointments = OPDAppointment.objects.filter(
        token_date=today
    ).order_by("id")

    data = []

    for item in appointments:

        data.append({
            "id": item.id,
            "patient_id": item.patient_id,
            "patient_name": item.patient_name,
            "mobile": item.mobile,
            "age": item.age,
            "gender": item.gender,
            "problem": item.problem,
            "booking_type": item.booking_type,
            "token_number": item.token_number,
            "token_date": str(item.token_date),
            "doctor_name": item.doctor_name,
            "room_number": item.room_number,
            "status": item.status,
            "printed_at": item.printed_at,
        })

    return Response(data, status=status.HTTP_200_OK)


# ==========================================
# SIGNUP API
# ==========================================

@method_decorator(csrf_exempt, name='dispatch')
class Signup(View):

    def post(self, request):

        try:
            data = json.loads(request.body)

            email = data.get("email")

            # CHECK EMAIL EXISTS
            if User.objects.filter(email=email).exists():
                return JsonResponse({
                    "success": False,
                    "message": "Email already registered"
                }, status=400)

            # CREATE USER
            user = User.objects.create(
                username=data.get("username"),
                mobileno=data.get("mobileno"),
                email=email,
                first_name=data.get("first_name"),
                last_name=data.get("last_name"),
                gender=data.get("gender"),
                address=data.get("address"),
                password=make_password(data.get("password"))
            )

            # =========================
            # ADMIN MAIL
            # =========================

            admin_message = f"""
            <html>
            <body>
            <h1 style='color:red'>
            PATEL JAN KALYAN SEVA SAMITI
            </h1>

            <hr>

            Hello Admin,<br><br>

            One New User has registered.<br><br>

            User Email :-
            <b>{email}</b>

            <br><br>

            Visit :
            <span style='color:red'>
            https://pjkss.pythonanywhere.com/admin/login/?next=/admin/login
            </span>

            <br><br>

            Thanks
            </body>
            </html>
            """

            smtp = smtplib.SMTP(
                host='smtp.gmail.com',
                port=587
            )

            smtp.starttls()

            smtp.login(
                "umahealthcarepvtltd@gmail.com",
                "vjcdpwcxymhxzhvz"
            )

            msg = MIMEMultipart()

            msg['From'] = "PJKSS ADMIN"
            msg['To'] = "dhirajpatel08@gmail.com"
            msg['Subject'] = "New Registration"

            msg.attach(
                MIMEText(admin_message, 'html')
            )

            smtp.send_message(msg)

            smtp.quit()

            # =========================
            # USER SUCCESS MAIL
            # =========================

            user_message = f"""
            <html>
            <body>

            <h1 style='color:red'>
            PATEL JAN KALYAN SEVA SAMITI
            </h1>

            <hr>

            Hello {email},<br><br>

            Your Registration is Successful.<br><br>

            User ID :-
            <b>{email}</b>

            <br><br>

            Visit :
            <span style='color:red'>
            https://pjkss.com/login
            </span>

            <br><br>

            Thanks

            </body>
            </html>
            """

            smtp = smtplib.SMTP(
                host='smtp.gmail.com',
                port=587
            )

            smtp.starttls()

            smtp.login(
                "umahealthcarepvtltd@gmail.com",
                "vjcdpwcxymhxzhvz"
            )

            msg = MIMEMultipart()

            msg['From'] = "PJKSS ADMIN"
            msg['To'] = email
            msg['Subject'] = "Registration Successful"

            msg.attach(
                MIMEText(user_message, 'html')
            )

            smtp.send_message(msg)

            smtp.quit()

            return JsonResponse({
                "success": True,
                "message": "Registration successful",
                "user_id": user.id
            }, status=201)

        except IntegrityError:

            return JsonResponse({
                "success": False,
                "message": "Email already exists"
            }, status=400)

        except Exception as e:

            return JsonResponse({
                "success": False,
                "message": str(e)
            }, status=500)


# ==========================================
# GENERATE OTP
# ==========================================

def generateOTP(n):

    range_start = 10 ** (n - 1)

    range_end = (10 ** n) - 1

    return random.randint(
        range_start,
        range_end
    )


# ==========================================
# SEND MAIL FUNCTION
# ==========================================

def sendmail(email, otp):

    try:

        message = f"""
        <html>
        <body>

        <h1 style='color:red'>
        PATEL JAN KALYAN SEVA SAMITI
        </h1>

        <hr>

        Hello {email},<br><br>

        Please enter OTP to complete registration.

        <br><br>

        Your OTP is :
        <span style='color:red'>
        {otp}
        </span>

        <br><br>

        Please don't share OTP with anyone.

        <br><br>

        Thanks

        </body>
        </html>
        """

        smtp = smtplib.SMTP(
            host='smtp.gmail.com',
            port=587
        )

        smtp.starttls()

        smtp.login(
            "umahealthcarepvtltd@gmail.com",
            "vjcdpwcxymhxzhvz"
        )

        msg = MIMEMultipart()

        msg['From'] = "PJKSS ADMIN"
        msg['To'] = email
        msg['Subject'] = "Registration OTP"

        msg.attach(
            MIMEText(message, 'html')
        )

        smtp.send_message(msg)

        smtp.quit()

        return True

    except Exception as e:

        print(e)

        return False


# ==========================================
# SEND OTP API
# ==========================================

@csrf_exempt
def sendotp_api(request):

    if request.method != "POST":

        return JsonResponse({
            "success": False,
            "message": "POST method required"
        })

    try:

        data = json.loads(request.body)

        email = data.get("email")

        if not email:

            return JsonResponse({
                "success": False,
                "message": "Email required"
            })

        otp = generateOTP(6)

        check = sendmail(email, otp)

        if check:

            request.session['loginotp'] = otp

            return JsonResponse({
                "success": True,
                "message": "OTP Sent Successfully",
                "otp": otp
            })

        else:

            return JsonResponse({
                "success": False,
                "message": "OTP Sending Failed"
            })

    except Exception as e:

        return JsonResponse({
            "success": False,
            "message": str(e)
        })



# =========================================
# LOGIN API WITH SESSION + TOKEN
# =========================================

@csrf_exempt
@require_POST
def login_api(request):
    try:
        data = json.loads(request.body or "{}")

        email = data.get("email", "").strip()
        password = data.get("password", "")

        if not email or not password:
            return JsonResponse({
                "success": False,
                "message": "Email and password are required."
            }, status=400)

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return JsonResponse({
                "success": False,
                "message": "Invalid email or password."
            }, status=401)

        if not user.is_active or not user.check_password(password):
            return JsonResponse({
                "success": False,
                "message": "Invalid email or password."
            }, status=401)

        # Existing Django Session Login
        user.backend = "django.contrib.auth.backends.ModelBackend"
        login(request, user)

        # Generate or get API Token
        token, created = Token.objects.get_or_create(user=user)

        return JsonResponse({
            "success": True,
            "message": "Login successful.",
            "token": token.key,
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "role": getattr(user, "role", ""),
                "mobileno": getattr(user, "mobileno", ""),
                "gender": getattr(user, "gender", ""),
                "address": getattr(user, "address", ""),
                "image": user.image.url if getattr(user, "image", None) else None
            }
        })

    except json.JSONDecodeError:
        return JsonResponse({
            "success": False,
            "message": "Invalid JSON data."
        }, status=400)

    except Exception as e:
        return JsonResponse({
            "success": False,
            "message": str(e)
        }, status=500)


# =========================================
# LOGOUT API
# =========================================

def logout_api(request):

    logout(request)

    return JsonResponse({
        "success": True,
        "message": "Logout successful"
    })


# =========================================
# IMAGE UPLOAD API
# =========================================

@csrf_exempt
def imageupload(request):

    try:

        # USER ID
        user_id = request.POST.get("user_id")

        # IMAGE FILE
        image = request.FILES.get("image")

        if not user_id:

            return JsonResponse({
                "success": False,
                "message": "User ID missing"
            })

        if not image:

            return JsonResponse({
                "success": False,
                "message": "Image missing"
            })

        # GET USER
        user = User.objects.get(id=user_id)

        # DELETE OLD IMAGE
        if user.image:

            old_image_path = user.image.path

            if os.path.isfile(old_image_path):

                os.remove(old_image_path)

        # SAVE NEW IMAGE
        user.image = image

        user.save()

        return JsonResponse({

            "success": True,

            "message": "Image uploaded successfully",

            "image_url": user.image.url

        })

    except Exception as e:

        print(e)

        return JsonResponse({

            "success": False,

            "error": str(e)

        })


# =========================================
# API Profile data view
# =========================================

def profile_api(request):

    if not request.user.is_authenticated:

        return JsonResponse({
            "success": False,
            "message": "User Not Logged In"
        })

    user = request.user

    return JsonResponse({
        "success": True,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "mobileno": user.mobileno,
            "gender": user.gender,
            "address": user.address,
            "image": user.image.url if user.image else None
        }
    })


# =========================================
# LOGIN HISTORY API
# =========================================
# user loaction
@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    ip = get_client_ip(request)
    geo = get_geo_info(ip)
    device = get_device_info(request)

    UserLoginInfo.objects.create(
        user=user,
        ip_address=ip,
        city=geo.get('city'),
        region=geo.get('region'),
        country=geo.get('country'),
        browser=device.get('browser'),
        os=device.get('os'),
        device=device.get('device')
    )


# =========================================
# HOME API
# =========================================

class HomeApi(View):

    def get(self, request):

        data = updates.objects.all().order_by('-id').values()

        return JsonResponse({
            "success": True,
            "updates": list(data)
        })



#Password rest email api views###


class PasswordResetAPIView(APIView):

    def post(self, request):

        email = request.data.get('email')

        try:
            user = User.objects.get(email=email)

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)

            reset_link = (
                f"http://pjkss.com/"
                f"reset-password/{uid}/{token}/"
            )

            send_mail(
                'Password Reset',
                f'Click this link to reset password:\n{reset_link}',
                'yourgmail@gmail.com',
                [email],
                fail_silently=False,
            )

            return Response({
                'message': 'Password reset link sent successfully'
            })

        except User.DoesNotExist:
            return Response({
                'error': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)


class PasswordResetConfirmAPIView(APIView):

    def post(self, request):

        uid = request.data.get('uid')
        token = request.data.get('token')
        password = request.data.get('password')

        try:
            user_id = urlsafe_base64_decode(uid).decode()
            user = User.objects.get(pk=user_id)

            if default_token_generator.check_token(user, token):
                user.set_password(password)
                user.save()

                return Response({
                    'message': 'Password changed successfully'
                })

            return Response({
                'error': 'Invalid token'
            }, status=400)

        except Exception:
            return Response({
                'error': 'Something went wrong'
            }, status=400)

#Password rest manually api views###

class ChangePasswordAPIView(APIView):

    def post(self, request):

        email = request.data.get("email")
        old_password = request.data.get("old_password")
        new_password = request.data.get("new_password")

        try:

            user = User.objects.get(email=email)

            # CHECK OLD PASSWORD
            if not user.check_password(old_password):

                return Response({
                    "success": False,
                    "message": "Old password is incorrect"
                })

            # CHANGE PASSWORD
            user.set_password(new_password)
            user.save()

            return Response({
                "success": True,
                "message": "Password changed successfully"
            })

        except User.DoesNotExist:

            return Response({
                "success": False,
                "message": "User not found"
            })



@api_view(["GET"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_patient_reports(request):
    """
    Search patient by Patient ID and return patient details
    with all previously saved medical reports.
    """
    patient_id = request.query_params.get("patient_id", "").strip()

    if not patient_id:
        return Response(
            {"error": "Please enter Patient ID."},
            status=status.HTTP_400_BAD_REQUEST
        )

    patient = OPDAppointment.objects.filter(
        patient_id__iexact=patient_id
    ).first()

    if not patient:
        return Response(
            {"error": "Patient not found. Please check Patient ID."},
            status=status.HTTP_404_NOT_FOUND
        )

    reports = PatientMedicalReport.objects.filter(
        patient=patient
    ).order_by("-report_date", "-id")

    report_data = [
        {
            "id": report.id,
            "patient_id": report.patient.patient_id,
            "patient_name": report.patient_name,
            "age": report.age,
            "referred_by": report.referred_by,
            "sample_collection_date": report.sample_collection_date,
            "report_date": report.report_date,
            "investigation": report.investigation,
            "result": report.result,
            "unit": report.unit,
            "ref_range": report.ref_range,
        }
        for report in reports
    ]

    return Response({
        "patient": {
            "patient_id": patient.patient_id,
            "patient_name": patient.patient_name,
            "age": patient.age,
            "mobile": patient.mobile,
            "doctor_name": patient.doctor_name,
            "room_number": patient.room_number,
        },
        "reports": report_data
    }, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def create_lab_report(request):
    """
    Save a new medical investigation/report for an existing patient.
    No Django authentication or role checking is applied.
    """
    patient_id = str(request.data.get("patient_id", "")).strip()

    if not patient_id:
        return Response(
            {"error": "Patient ID is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    patient = OPDAppointment.objects.filter(
        patient_id__iexact=patient_id
    ).first()

    if not patient:
        return Response(
            {"error": "Patient not found. Please check Patient ID."},
            status=status.HTTP_404_NOT_FOUND
        )

    sample_collection_date = parse_date(
        str(request.data.get("sample_collection_date", "")).strip()
    )
    report_date = parse_date(
        str(request.data.get("report_date", "")).strip()
    )

    investigation = str(request.data.get("investigation", "")).strip()
    result = str(request.data.get("result", "")).strip()

    referred_by = str(request.data.get("referred_by", "")).strip()
    unit = str(request.data.get("unit", "")).strip()
    ref_range = str(request.data.get("ref_range", "")).strip()

    if not sample_collection_date:
        return Response(
            {"error": "Valid Sample Collection Date is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not report_date:
        return Response(
            {"error": "Valid Report Date is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if report_date < sample_collection_date:
        return Response(
            {"error": "Report Date cannot be before Sample Collection Date."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not investigation:
        return Response(
            {"error": "Investigation is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not result:
        return Response(
            {"error": "Result is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    report = PatientMedicalReport.objects.create(
        patient=patient,
        patient_name=patient.patient_name,
        age=patient.age,
        referred_by=referred_by,
        sample_collection_date=sample_collection_date,
        report_date=report_date,
        investigation=investigation,
        result=result,
        unit=unit,
        ref_range=ref_range,
    )

    return Response({
        "message": "Medical report saved successfully.",
        "report": {
            "id": report.id,
            "patient_id": patient.patient_id,
            "patient_name": report.patient_name,
            "age": report.age,
            "referred_by": report.referred_by,
            "sample_collection_date": report.sample_collection_date,
            "report_date": report.report_date,
            "investigation": report.investigation,
            "result": report.result,
            "unit": report.unit,
            "ref_range": report.ref_range,
        }
    }, status=status.HTTP_201_CREATED)





@api_view(['GET', 'POST'])
@permission_classes([IsAuthorizedHospitalUser])
def medicine_newentry(request):

    if request.method == 'GET':
        medicines = MedicineDetail.objects.all()
        serializer = MedicineDetailSerializer(medicines, many=True)
        return Response(serializer.data)

    elif request.method == 'POST':
        serializer = MedicineDetailSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(created_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthorizedHospitalUser])
def medicine_detail(request, pk):

    try:
        medicine = MedicineDetail.objects.get(pk=pk)
    except MedicineDetail.DoesNotExist:
        return Response(
            {"error": "Medicine not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == 'GET':
        serializer = MedicineDetailSerializer(medicine)
        return Response(serializer.data)

    elif request.method in ['PUT', 'PATCH']:
        serializer = MedicineDetailSerializer(
            medicine,
            data=request.data,
            partial=(request.method == 'PATCH')
        )

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    elif request.method == 'DELETE':
        medicine.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)



class MedicineCounterViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = MedicineCounterSerializer

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthorizedHospitalUser]

    queryset = MedicineDetail.objects.filter(
        status=True
    ).order_by("medicine_name")

    @action(detail=False, methods=["get"])
    def search(self, request):

        search_text = request.query_params.get("q", "").strip()

        queryset = self.get_queryset()

        if search_text:
            queryset = queryset.filter(
                Q(medicine_name__icontains=search_text) |
                Q(medicine_code__icontains=search_text) |
                Q(generic_name__icontains=search_text) |
                Q(batch_no__icontains=search_text)
            )

        serializer = self.get_serializer(
            queryset,
            many=True
        )

        return Response(serializer.data)


class MedicineSaleViewSet(viewsets.ModelViewSet):

    serializer_class = MedicineSaleSerializer

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthorizedHospitalUser]

    http_method_names = [
        "get",
        "post",
        "head",
        "options",
    ]

    queryset = MedicineSellDetail.objects.select_related(
        "medicine",
        "sold_by"
    ).all()

    def get_queryset(self):

        queryset = super().get_queryset()

        bill_no = self.request.query_params.get("bill_no")

        if bill_no:
            queryset = queryset.filter(
                bill_no__icontains=bill_no
            )

        return queryset

    def perform_create(self, serializer):

        serializer.save(
            sold_by=self.request.user
        )




class MedicineDetailViewSet(viewsets.ModelViewSet):

    queryset = MedicineDetail.objects.all().order_by("medicine_name")
    serializer_class = MedicineDetailSerializer

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthorizedHospitalUser]

    # Medicine Sale Counter
    @action(detail=False, methods=["get"], url_path="counter")
    def counter(self, request):

        search_text = request.query_params.get("q", "").strip()

        queryset = MedicineDetail.objects.filter(
            status=True
        ).order_by("medicine_name")

        if search_text:
            queryset = queryset.filter(
                Q(medicine_name__icontains=search_text) |
                Q(medicine_code__icontains=search_text) |
                Q(generic_name__icontains=search_text) |
                Q(batch_no__icontains=search_text)
            )

        serializer = MedicineCounterSerializer(
            queryset,
            many=True
        )

        return Response(serializer.data)



@api_view(['GET'])
@permission_classes([IsAuthorizedHospitalUser])
def medicine_counter(request):

    try:
        search_text = request.query_params.get('q', '').strip()

        medicines = MedicineDetail.objects.filter(
            status=True
        )

        if search_text:

            medicines = medicines.filter(
                Q(medicine_name__icontains=search_text) |
                Q(medicine_code__icontains=search_text) |
                Q(generic_name__icontains=search_text) |
                Q(batch_no__icontains=search_text)
            )

        medicines = medicines.order_by('medicine_name')

        serializer = MedicineCounterSerializer(
            medicines,
            many=True
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )

    except Exception as e:

        logger.exception("Medicine counter search error")

        return Response(
            {
                "error": "Medicine search failed",
                "details": str(e)
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )




class MedicineSaleBillViewSet(viewsets.ModelViewSet):

    serializer_class = MedicineSaleBillSerializer

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthorizedHospitalUser]

    http_method_names = [
        "get",
        "post",
        "head",
        "options",
    ]

    queryset = MedicineSaleBill.objects.select_related(
        "sold_by"
    ).prefetch_related(
        "items__medicine"
    ).all()

    def perform_create(self, serializer):
        serializer.save()


class MedicineSaleViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = MedicineSaleSerializer

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthorizedHospitalUser]

    queryset = MedicineSellDetail.objects.select_related(
        "medicine",
        "sold_by",
        "sale_bill"
    ).all()

    def get_queryset(self):

        queryset = super().get_queryset()

        bill_no = self.request.query_params.get("bill_no")

        if bill_no:
            queryset = queryset.filter(bill_no__icontains=bill_no)

        return queryset


class MedicineSaleBillViewSet(viewsets.ModelViewSet):

    serializer_class = MedicineSaleBillSerializer

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthorizedHospitalUser]

    http_method_names = [
        "get",
        "post",
        "head",
        "options",
    ]

    queryset = MedicineSaleBill.objects.select_related(
        "sold_by"
    ).prefetch_related(
        "items__medicine"
    ).all()

    def perform_create(self, serializer):
        serializer.save()




class PatientViewSet(viewsets.ModelViewSet):

    queryset = OPDAppointment.objects.all().order_by("-id")
    serializer_class = PatientSerializer
    permission_classes = [AllowAny]

    filter_backends = [filters.SearchFilter]

    search_fields = [
        "patient_id",
        "patient_name",
        "age",
        "doctor_name",
        "mobile",
    ]