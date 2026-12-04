from django.http import JsonResponse
from django.views import View
from django.contrib.auth.hashers import make_password
from django.contrib.auth.hashers import check_password
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.core.files.base import ContentFile
from django.utils.decorators import method_decorator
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
from .models import (MedicineDetail,
    MedicineSellDetail,
    MedicineSaleBill,
    LabTest,
    OPDAppointment,
    LabTest,
    LabBill,
    LabBillItem,
    OPDAppointment,PatientMedicalReport,
    User, UserLoginInfo,
    )

from .serializers import (MedicineDetailSerializer,
    MedicineCounterSerializer, MedicineSaleSerializer,
     MedicineSaleBillSerializer,
    MedicineSaleSerializer,
    PatientSerializer,
    UserLoginInfoSerializer, 
    PatientMedicalReportSerializer,
    PatientSerializer,
    LabTestSerializer,
    )

User = get_user_model()

from datetime import datetime
from django.db import connection, transaction, DatabaseError , IntegrityError
from django.utils import timezone
from rest_framework.decorators import (api_view,permission_classes,authentication_classes,)
from rest_framework.response import Response
import threading
from rest_framework_simplejwt.authentication import JWTAuthentication
from .permissions import IsAuthorizedHospitalUser
from django.utils.dateparse import parse_date
from rest_framework import status
import logging
from decimal import Decimal, InvalidOperation
from rest_framework import viewsets, filters
from rest_framework.permissions import AllowAny
from rest_framework import viewsets, filters
logger = logging.getLogger(__name__)
OPD_TOKEN_LOCK = threading.Lock()




# =====================================================
# OPD APPOINTMENT FUNCTIONS
# Compatible with final OPDAppointment model
# =====================================================

def create_opd_appointment(data, booking_type):

    patient_name = str(data.get("patient_name", "")).strip()
    patient_address = str(data.get("patient_address", "")).strip()
    mobile = str(data.get("mobile", "")).strip()
    gender = str(data.get("gender", "")).strip()
    problem = str(data.get("problem", "")).strip()

    try:
        age = int(data.get("age"))
    except (TypeError, ValueError):
        return None, "Please enter a valid age."

    if not patient_name:
        return None, "Patient name is required."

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
    prefix = f"UMA-APP-{date_code}-"
    lock_name = f"opd_token_{date_code}"

    mysql_lock = False
    sqlite_lock = False

    try:

        if connection.vendor == "sqlite":

            sqlite_lock = OPD_TOKEN_LOCK.acquire(timeout=15)

            if not sqlite_lock:
                return None, "Token generation is busy. Please try again."

        elif connection.vendor == "mysql":

            with connection.cursor() as cursor:
                cursor.execute("SELECT GET_LOCK(%s, 15)", [lock_name])
                result = cursor.fetchone()

            if not result or result[0] != 1:
                return None, "Token generation is busy. Please try again."

            mysql_lock = True

        with transaction.atomic():

            existing_tokens = OPDAppointment.objects.filter(
                token_date=today,
                token_number__startswith=prefix
            ).values_list("token_number", flat=True)

            valid_numbers = []

            for existing_token in existing_tokens:
                try:
                    number = int(existing_token.rsplit("-", 1)[-1])
                    valid_numbers.append(number)
                except (ValueError, TypeError, AttributeError):
                    continue

            next_number = max(valid_numbers, default=0) + 1
            token_number = f"{prefix}{next_number:04d}"

            appointment = OPDAppointment.objects.create(
                patient_category="OPD",
                patient_name=patient_name,
                patient_address=patient_address,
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

        logger.exception("OPD TOKEN ERROR")

        return None, "Unable to generate token. Please try again."

    finally:

        if mysql_lock:
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT RELEASE_LOCK(%s)", [lock_name])
            except DatabaseError:
                pass

        if sqlite_lock:
            OPD_TOKEN_LOCK.release()


def opd_appointment_response(appointment):

    return {
        "id": appointment.id,
        "patient_id": appointment.patient_id,
        "patient_category": appointment.patient_category,
        "patient_name": appointment.patient_name,
        "patient_address": appointment.patient_address,
        "mobile": appointment.mobile,
        "age": appointment.age,
        "gender": appointment.gender,
        "problem": appointment.problem,
        "booking_type": appointment.booking_type,
        "token_number": appointment.token_number,
        "token_date": (
            str(appointment.token_date)
            if appointment.token_date else None
        ),
        "doctor_name": appointment.doctor_name,
        "room_number": appointment.room_number,
        "status": appointment.status,
        "printed_at": (
            appointment.printed_at.isoformat()
            if appointment.printed_at else None
        ),
    }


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
        "appointment": opd_appointment_response(appointment)
    }, status=status.HTTP_201_CREATED)


# -------------------------------------------------
# WALK-IN OPD APPOINTMENT
# POST /api/opd/walkin/
# -------------------------------------------------

@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def walkin_opd_appointment(request):

    appointment, error = create_opd_appointment(
        request.data,
        "Walk-in"
    )

    if error:
        return Response(
            {"error": error},
            status=status.HTTP_400_BAD_REQUEST
        )

    return Response({
        "message": "Walk-in OPD patient registered successfully.",
        "appointment": opd_appointment_response(appointment)
    }, status=status.HTTP_201_CREATED)


# -------------------------------------------------
# PRINT OPD SLIP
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
                id=appointment_id,
                patient_category="OPD"
            )

            # Generate OPD Patient ID only once.
            # External IDs are generated only by Lab Billing.
            if not appointment.patient_id:
                appointment.patient_id = (
                    f"UMA-OPD-{uuid.uuid4().hex[:9].upper()}"
                )

            appointment.doctor_name = doctor_name
            appointment.room_number = room_number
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
            "appointment": opd_appointment_response(appointment),
            "opd_fee": 100,
        }, status=status.HTTP_200_OK)

    except IntegrityError:
        logger.exception("OPD PATIENT ID ERROR")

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
        patient_category="OPD",
        token_date=today
    ).order_by("id")

    data = [
        opd_appointment_response(item)
        for item in appointments
    ]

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
            UMA HEALTHCARE HOSPITAL PVT. LTD.
            </h1>

            <hr>

            Hello Admin,<br><br>

            One New User has registered.<br><br>

            User Email :-
            <b>{email}</b>

            <br><br>

            Visit :
            <span style='color:red'>
            https://dhirajpatel.pythonanywhere.com/admin/login/?next=/admin/login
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

            msg['From'] = "UMA HEALTHCARE ADMIN"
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
            UMA HEALTHCARE HOSPITAL PVT. LTD.
            </h1>

            <hr>

            Hello {email},<br><br>

            Your Registration is Successful.<br><br>

            User ID :-
            <b>{email}</b>

            <br><br>

            Visit :
            <span style='color:red'>
            https://umahealthcare.in/login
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

            msg['From'] = "UMA HEALTHCARE ADMIN"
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
        UMA HEALTHCARE HOSPITAL PVT. LTD.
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

        msg['From'] = "UMA HEALTHCARE ADMIN"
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
                f"http://umahealthcare.in/"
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


# medecine entry///////////

@api_view(['GET', 'POST'])
@permission_classes([IsAuthorizedHospitalUser])
def medicine_newentry(request):

    if request.method == 'GET':
        medicines = MedicineDetail.objects.all()
        serializer = MedicineDetailSerializer(medicines, many=True)
        return Response(serializer.data)

    if request.method == 'POST':

        data = request.data.copy()

        # Validate medicine code
        medicine_code = str(data.get('medicine_code', '')).strip()

        if MedicineDetail.objects.filter(
            medicine_code=medicine_code
        ).exists():
            return Response({
                'medicine_code': [
                    f'Medicine code {medicine_code} already exists.'
                ]
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validate selling rate
        raw_rate = data.get('selling_rate', 0)

        try:
            selling_rate = Decimal(
                str(raw_rate).strip().replace(',', '')
            )

            if not selling_rate.is_finite():
                raise InvalidOperation

            if selling_rate < 0 or selling_rate >= Decimal('100000000'):
                return Response({
                    'selling_rate': [
                        'Selling rate must be between 0 and 99999999.99.'
                    ]
                }, status=status.HTTP_400_BAD_REQUEST)

            data['selling_rate'] = selling_rate.quantize(
                Decimal('0.01')
            )

        except (InvalidOperation, ValueError, TypeError):
            return Response({
                'selling_rate': [
                    f'Invalid selling rate: {raw_rate}'
                ]
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = MedicineDetailSerializer(data=data)

        if serializer.is_valid():
            serializer.save(created_by=request.user)
            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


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



class PatientViewSet(viewsets.ModelViewSet):

    queryset = OPDAppointment.objects.all().order_by("-id")
    serializer_class = PatientSerializer
    permission_classes = [IsAuthorizedHospitalUser]

    filter_backends = [filters.SearchFilter]

    search_fields = [
        "patient_id",
        "patient_name",
        "patient_address",
        "age",
        "doctor_name",
        "mobile",
    ]



# =====================================================
# LAB PATIENT SEARCH
# GET /api/lab/patient-search/?search=keyword&category=OPD
# =====================================================
@api_view(["GET"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_patient_search(request):

    search = request.GET.get("search", "").strip()
    category = request.GET.get("category", "").strip()

    # Minimum 2 characters
    if len(search) < 2:
        return Response([], status=status.HTTP_200_OK)

    # Search directly from Patient Database
    patients = OPDAppointment.objects.all()

    # Category filter
    if category:
        patients = patients.filter(
            patient_category__iexact=category
        )

    # Search by Patient ID, Name or Mobile
    patients = patients.filter(
        Q(patient_id__icontains=search) |
        Q(patient_name__icontains=search) |
        Q(mobile__icontains=search)
    ).order_by("-id")[:20]

    data = []

    for patient in patients:

        data.append({
            "patient_id": patient.patient_id,
            "patient_name": patient.patient_name,
            "patient_category": patient.patient_category,
            "age": patient.age,
            "gender": patient.gender,
            "mobile": patient.mobile,
            "patient_address": patient.patient_address,
            "problem": patient.problem,
            "doctor_name": patient.doctor_name,
        })

    return Response(data, status=status.HTTP_200_OK)


# ============================================================
# 2. PATIENT REPORT HISTORY + PENDING BILL TESTS
# GET /api/lab/patient-reports/?patient_id=...
# ============================================================

@api_view(["GET"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_patient_reports(request):

    patient_id = request.GET.get("patient_id", "").strip()

    if not patient_id:
        return Response(
            {"error": "Patient ID is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    patient = OPDAppointment.objects.filter(
        patient_id=patient_id
    ).first()

    if not patient:
        return Response(
            {"error": "Patient not found."},
            status=status.HTTP_404_NOT_FOUND
        )

    # Already reported test IDs
    reported_item_ids = PatientMedicalReport.objects.filter(
        billed_item__isnull=False
    ).values_list("billed_item_id", flat=True)

    # Only pending tests from this patient's paid bills
    bill_items = LabBillItem.objects.filter(
        bill__patient_id=patient_id,
        bill__payment_status="Paid"
    ).exclude(
        id__in=reported_item_ids
    ).select_related(
        "bill"
    ).order_by(
        "bill__id", "id"
    )

    billed_tests = []

    for item in bill_items:
        billed_tests.append({
            "id": item.id,
            "billed_item_id": item.id,
            "bill_id": item.bill.id,
            "bill_number": item.bill.bill_number,
            "test_name": item.test_name,
            "test_code": item.test_code,
            "rate": str(item.rate),
            "quantity": item.quantity,
        })

    # Existing report history
    reports = PatientMedicalReport.objects.filter(
        patient=patient
    ).select_related(
        "billed_item",
        "billed_item__bill"
    ).order_by("-report_date", "-id")

    report_data = []

    for report in reports:
        bill_number = None

        if report.billed_item_id:
            bill_number = report.billed_item.bill.bill_number

        report_data.append({
            "id": report.id,
            "billed_item_id": report.billed_item_id,
            "bill_number": bill_number,
            "investigation": report.investigation,
            "result": report.result,
            "unit": report.unit,
            "ref_range": report.ref_range,
            "lab_report_text": report.lab_report_text,
            "sample_collection_date": (
                report.sample_collection_date.isoformat()
            ),
            "report_date": report.report_date.isoformat(),
            "created_at": report.created_at,
        })

    return Response({
        "patient": {
            "patient_id": patient.patient_id,
            "patient_name": patient.patient_name,
            "patient_category": patient.patient_category,
            "age": patient.age,
            "gender": patient.gender,
            "mobile": patient.mobile,
            "patient_address": patient.patient_address,
            "problem": patient.problem,
        },
        "billed_tests": billed_tests,
        "reports": report_data,
    }, status=status.HTTP_200_OK)


# ============================================================
# 3. CREATE LAB REPORT
# POST /api/lab/create-report/
# ============================================================

@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def create_lab_report(request):

    patient_id = str(
        request.data.get("patient_id", "")
    ).strip()

    billed_item_id = request.data.get("billed_item_id")

    sample_collection_date = parse_date(
        str(request.data.get("sample_collection_date", ""))
    )

    report_date = parse_date(
        str(request.data.get("report_date", ""))
    )

    result = str(
        request.data.get("result", "")
    ).strip()

    unit = str(
        request.data.get("unit", "")
    ).strip()

    ref_range = str(
        request.data.get("ref_range", "")
    ).strip()

    lab_report_text = str(
        request.data.get("lab_report_text", "")
    ).strip()

    # ---------------- VALIDATION ----------------

    if not patient_id:
        return Response(
            {"error": "Patient ID is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not billed_item_id:
        return Response(
            {"error": "Please select a billed lab test."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not sample_collection_date or not report_date:
        return Response(
            {"error": "Valid sample collection date and report date are required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if report_date < sample_collection_date:
        return Response(
            {"error": "Report date cannot be earlier than sample collection date."},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not result:
        return Response(
            {"error": "Test result is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    patient = OPDAppointment.objects.filter(
        patient_id=patient_id
    ).first()

    if not patient:
        return Response(
            {"error": "Patient not found."},
            status=status.HTTP_404_NOT_FOUND
        )

    # ---------------- SAVE REPORT ----------------

    try:
        with transaction.atomic():

            # Lock the selected test row to prevent simultaneous duplicate reports
            billed_item = LabBillItem.objects.select_for_update().filter(
                id=billed_item_id,
                bill__patient_id=patient_id,
                bill__payment_status="Paid"
            ).select_related(
                "bill"
            ).first()

            if not billed_item:
                return Response(
                    {
                        "error": (
                            "This test does not belong to this patient's "
                            "paid lab bill, or it is unavailable."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Check whether this exact bill test already has a report
            if PatientMedicalReport.objects.filter(
                billed_item=billed_item
            ).exists():

                return Response(
                    {
                        "error": (
                            "Report for this test and bill number "
                            "has already been generated."
                        )
                    },
                    status=status.HTTP_409_CONFLICT
                )

            report = PatientMedicalReport.objects.create(
                patient=patient,
                billed_item=billed_item,
                lab_report_text=lab_report_text,
                sample_collection_date=sample_collection_date,
                report_date=report_date,
                investigation=billed_item.test_name,
                result=result,
                unit=unit,
                ref_range=ref_range
            )

        return Response(
            {
                "message": "Medical report saved successfully.",
                "report_id": report.id,
                "bill_number": billed_item.bill.bill_number,
                "investigation": billed_item.test_name,
                "billed_item_id": billed_item.id,
            },
            status=status.HTTP_201_CREATED
        )

    except IntegrityError:
        return Response(
            {
                "error": (
                    "A report for this bill test already exists. "
                    "Please refresh the patient details."
                )
            },
            status=status.HTTP_409_CONFLICT
        )

    except Exception as e:
        print("LAB REPORT CREATE ERROR:", str(e))

        return Response(
            {"error": "Unable to save medical report."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )




# =====================================================
# CREATE LAB REPORT API
# POST /api/lab/create-report/
# =====================================================

@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_create_report(request):

    patient_type = str(
        request.data.get("patient_type", "OPD")
    ).strip().lower()

    # -------------------------------------------------
    # VALIDATE PATIENT TYPE
    # -------------------------------------------------

    if patient_type not in ["opd", "external"]:
        return Response({
            "error": "Invalid patient type."
        }, status=status.HTTP_400_BAD_REQUEST)

    # -------------------------------------------------
    # COPY REQUEST DATA
    # -------------------------------------------------

    report_data = request.data.copy()

    if patient_type == "opd":

        patient_id = str(
            request.data.get("patient_id", "")
        ).strip()

        if not patient_id:
            return Response({
                "error": "Patient ID is required for OPD patient."
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            patient = OPDAppointment.objects.get(
                patient_id=patient_id
            )
        except OPDAppointment.DoesNotExist:
            return Response({
                "error": "Patient not found. Please check Patient ID."
            }, status=status.HTTP_404_NOT_FOUND)

        report_data["patient_type"] = "OPD"

    else:
        # External / Walk-in patient
        # No OPD Patient ID or lookup is required.

        patient = None
        report_data["patient_type"] = "External"

        # Ensure patient ID is not passed to the serializer
        report_data["patient"] = None

    # -------------------------------------------------
    # SERIALIZER VALIDATION
    # -------------------------------------------------

    serializer = PatientMedicalReportSerializer(
        data=report_data
    )

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    data = serializer.validated_data

    # -------------------------------------------------
    # DUPLICATE VALIDATION
    # -------------------------------------------------

    duplicate_query = PatientMedicalReport.objects.filter(
        sample_collection_date=data["sample_collection_date"],
        investigation__iexact=data["investigation"]
    )

    if patient_type == "opd":

        duplicate_query = duplicate_query.filter(
            patient=patient,
            patient_type="OPD"
        )

    else:

        duplicate_query = duplicate_query.filter(
            patient__isnull=True,
            patient_type="External",
            patient_name__iexact=data.get("patient_name", ""),
            mobile_no=data.get("mobile_no", "")
        )

    if duplicate_query.exists():
        return Response({
            "error": (
                "This investigation report already exists "
                "for this patient and sample date."
            )
        }, status=status.HTTP_400_BAD_REQUEST)

    # -------------------------------------------------
    # SAVE REPORT
    # -------------------------------------------------

    report = serializer.save(
        patient=patient,
        patient_type="OPD" if patient_type == "opd" else "External"
    )

    return Response({
        "message": "Medical report saved successfully.",
        "report": PatientMedicalReportSerializer(report).data
    }, status=status.HTTP_201_CREATED)



# =====================================================
# CREATE LAB REPORT API
# POST /api/lab/create-report/
# =====================================================

@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_create_report(request):

    patient_id = str(
        request.data.get("patient_id", "")
    ).strip()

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

    investigation = str(
        request.data.get("investigation", "")
    ).strip()

    result = str(
        request.data.get("result", "")
    ).strip()

    unit = str(
        request.data.get("unit", "")
    ).strip()

    ref_range = str(
        request.data.get("ref_range", "")
    ).strip()

    lab_report_text = str(
        request.data.get("lab_report_text", "")
    ).strip()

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

    # Prevent duplicate investigation for the same patient
    # on the same sample collection date.
    duplicate_exists = PatientMedicalReport.objects.filter(
        patient=patient,
        sample_collection_date=sample_collection_date,
        investigation__iexact=investigation
    ).exists()

    if duplicate_exists:
        return Response(
            {
                "error": (
                    "This investigation report already exists "
                    "for this patient and sample date."
                )
            },
            status=status.HTTP_400_BAD_REQUEST
        )

    report = PatientMedicalReport.objects.create(
        patient=patient,
        lab_report_text=lab_report_text,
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
            "patient_category": patient.patient_category,
            "patient_name": patient.patient_name,
            "patient_address": patient.patient_address,
            "mobile": patient.mobile,
            "age": patient.age,
            "gender": patient.gender,
            "lab_report_text": report.lab_report_text,
            "sample_collection_date": str(
                report.sample_collection_date
            ),
            "report_date": str(report.report_date),
            "investigation": report.investigation,
            "result": report.result,
            "unit": report.unit,
            "ref_range": report.ref_range,
        }
    }, status=status.HTTP_201_CREATED)


# =====================================================
# LAB TEST MASTER
# GET /api/lab/tests/
# =====================================================

@api_view(["GET"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_test_list(request):

    tests = LabTest.objects.filter(
        is_active=True
    ).order_by("test_name")

    data = []

    for test in tests:
        data.append({
            "id": test.id,
            "test_name": test.test_name,
            "test_code": test.test_code,
            "category": test.category,
            "rate": str(test.rate),
        })

    return Response(data, status=status.HTTP_200_OK)


# ==========================================================
# CREATE LAB BILL API
# POST /api/lab/create-bill/
# ==========================================================

@api_view(["POST"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_create_bill(request):

    try:
        data = request.data

        # --------------------------------------------------
        # 1. BASIC INPUT
        # --------------------------------------------------

        patient_category = str(
            data.get("patient_category", "OPD")
        ).strip()

        patient_id = str(
            data.get("patient_id", "")
        ).strip()

        patient_name = str(
            data.get("patient_name", "")
        ).strip()

        patient_address = str(
            data.get("patient_address", "")
        ).strip()

        mobile = str(
            data.get("mobile", "")
        ).strip()

        age = data.get("age")
        gender = str(data.get("gender", "")).strip()

        items = data.get("items", [])

        if patient_category not in ["OPD", "External"]:
            return Response(
                {"error": "Invalid patient category."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not isinstance(items, list) or not items:
            return Response(
                {"error": "Please select at least one lab test."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # --------------------------------------------------
        # 2. DECIMAL CONVERSION
        # --------------------------------------------------

        def to_decimal(value, field_name):

            try:
                amount = Decimal(str(value or "0"))

                if not amount.is_finite():
                    raise InvalidOperation

                if amount < 0:
                    raise ValueError

                return amount.quantize(Decimal("0.01"))

            except (InvalidOperation, ValueError, TypeError):
                raise ValueError(
                    f"Invalid amount for {field_name}."
                )

        # --------------------------------------------------
        # 3. DATABASE TRANSACTION
        # --------------------------------------------------

        with transaction.atomic():

            patient = None

            # ==============================================
            # 3A. EXISTING OPD / EXTERNAL PATIENT
            # ==============================================

            if patient_id:

                patient = (
                    OPDAppointment.objects
                    .select_for_update()
                    .filter(
                        patient_id__iexact=patient_id,
                        patient_category=patient_category
                    )
                    .first()
                )

                if not patient:
                    return Response(
                        {
                            "error": "Patient not found. Please check Patient ID."
                        },
                        status=status.HTTP_404_NOT_FOUND
                    )

            # ==============================================
            # 3B. NEW WALK-IN / EXTERNAL PATIENT
            # ==============================================

            else:

                if patient_category != "External":
                    return Response(
                        {
                            "error": "Patient ID is required for OPD patients."
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if not patient_name:
                    return Response(
                        {
                            "error": "Patient name is required."
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Create new external patient
                patient = OPDAppointment.objects.create(
                    patient_category="External",
                    patient_name=patient_name,
                    patient_address=patient_address,
                    mobile=mobile,
                    age=age if age not in [None, ""] else None,
                    gender=gender,
                    booking_type="Walk-in",
                )

                # Generate External Patient ID
                patient.generate_external_patient_id()

                patient.refresh_from_db()

                if not patient.patient_id:
                    raise ValueError(
                        "External Patient ID could not be generated."
                    )

            # ==============================================
            # 4. PREPARE LAB TEST ITEMS
            # ==============================================

            prepared_items = []

            subtotal = Decimal("0.00")
            item_discount_total = Decimal("0.00")

            for item in items:

                test_id = item.get("test_id")

                if not test_id:
                    raise ValueError(
                        "Test ID is missing in selected items."
                    )

                # IMPORTANT:
                # LabTest model has status field, not is_active.
                test = LabTest.objects.filter(
                    id=test_id,
                    status=True
                ).first()

                if not test:
                    raise ValueError(
                        f"Lab test not found or inactive. Test ID: {test_id}"
                    )

                quantity = int(item.get("quantity", 1))

                if quantity <= 0:
                    raise ValueError(
                        f"Invalid quantity for {test.test_name}."
                    )

                rate = to_decimal(
                    test.rate,
                    "test rate"
                )

                item_discount = to_decimal(
                    item.get("discount", 0),
                    "item discount"
                )

                gross_amount = (
                    rate * quantity
                ).quantize(Decimal("0.01"))

                if item_discount > gross_amount:
                    raise ValueError(
                        f"Discount cannot exceed test amount for {test.test_name}."
                    )

                item_total = (
                    gross_amount - item_discount
                ).quantize(Decimal("0.01"))

                subtotal += gross_amount
                item_discount_total += item_discount

                prepared_items.append({
                    "test_name": test.test_name,
                    "test_code": test.test_code,
                    "rate": rate,
                    "quantity": quantity,
                    "discount": item_discount,
                    "total_amount": item_total,
                })

            # ==============================================
            # 5. BILL CALCULATION
            # ==============================================

            bill_discount = to_decimal(
                data.get("bill_discount", 0),
                "bill discount"
            )

            total_discount = (
                item_discount_total + bill_discount
            ).quantize(Decimal("0.01"))

            if total_discount > subtotal:
                raise ValueError(
                    "Total discount cannot exceed subtotal."
                )

            total_amount = (
                subtotal - total_discount
            ).quantize(Decimal("0.01"))

            paid_amount = to_decimal(
                data.get("paid_amount", 0),
                "paid amount"
            )

            if paid_amount > total_amount:
                raise ValueError(
                    "Paid amount cannot exceed total bill amount."
                )

            due_amount = (
                total_amount - paid_amount
            ).quantize(Decimal("0.01"))

            if paid_amount == 0:
                payment_status = "Pending"

            elif due_amount == 0:
                payment_status = "Paid"

            else:
                payment_status = "Partial"

            # ==============================================
            # 6. PAYMENT DETAILS
            # ==============================================

            payment_mode = str(
                data.get("payment_mode", "Cash")
            ).strip()

            valid_payment_modes = [
                "Cash",
                "UPI",
                "Card",
                "Bank Transfer",
                "Other",
            ]

            if payment_mode not in valid_payment_modes:
                raise ValueError("Invalid payment mode.")

            payment_date = (
                timezone.now() if paid_amount > 0 else None
            )

            remarks = str(
                data.get("remarks", "")
            ).strip()

            # ==============================================
            # 7. CREATE MAIN BILL
            # ==============================================

            bill = LabBill.objects.create(
                patient=patient,

                subtotal=subtotal,
                discount=total_discount,
                total_amount=total_amount,

                paid_amount=paid_amount,
                due_amount=due_amount,

                payment_status=payment_status,
                payment_mode=payment_mode,

                payment_date=payment_date,

                remarks=remarks,
            )

            # ==============================================
            # 8. CREATE BILL ITEMS
            # ==============================================

            bill_items = []

            for item in prepared_items:

                bill_items.append(
                    LabBillItem(
                        bill=bill,
                        test_name=item["test_name"],
                        test_code=item["test_code"],
                        rate=item["rate"],
                        quantity=item["quantity"],
                        discount=item["discount"],
                        total_amount=item["total_amount"],
                    )
                )

            LabBillItem.objects.bulk_create(bill_items)

            # ==============================================
            # 9. SUCCESS RESPONSE
            # ==============================================

            return Response(
                {
                    "success": True,
                    "message": "Lab bill generated successfully.",

                    "bill": {
                        "id": bill.id,
                        "bill_number": bill.bill_number,
                        "bill_date": bill.bill_date,

                        "patient_id": patient.patient_id,
                        "patient_category": patient.patient_category,
                        "patient_name": patient.patient_name,
                        "mobile": patient.mobile,
                        "age": patient.age,
                        "gender": patient.gender,
                        "patient_address": patient.patient_address,

                        "subtotal": str(bill.subtotal),
                        "discount": str(bill.discount),
                        "total_amount": str(bill.total_amount),

                        "paid_amount": str(bill.paid_amount),
                        "due_amount": str(bill.due_amount),

                        "payment_status": bill.payment_status,
                        "payment_mode": bill.payment_mode,
                        "payment_date": bill.payment_date,
                        "remarks": bill.remarks,

                        "items": [
                            {
                                "test_name": item["test_name"],
                                "test_code": item["test_code"],
                                "rate": str(item["rate"]),
                                "quantity": item["quantity"],
                                "discount": str(item["discount"]),
                                "total_amount": str(item["total_amount"]),
                            }
                            for item in prepared_items
                        ],
                    }
                },
                status=status.HTTP_201_CREATED
            )

    except ValueError as e:

        return Response(
            {"error": str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )

    except Exception:

        logger.exception("Lab bill generation failed")

        return Response(
            {
                "error": "Unable to generate lab bill. Please check the server error log."
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


#Lab Bill History///


@api_view(["GET"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_patient_billing_history(request):
    """Return all lab bills and their items for one selected patient."""
    patient_id = str(request.query_params.get("patient_id", "")).strip()

    if not patient_id:
        return Response(
            {"error": "Patient ID is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    bills = (
        LabBill.objects
        .filter(patient__patient_id__iexact=patient_id)
        .select_related("patient")
        .prefetch_related("items")
        .order_by("-bill_date", "-id")
    )

    result = []
    for bill in bills:
        result.append({
            "id": bill.id,
            "bill_number": bill.bill_number,
            "bill_date": bill.bill_date,
            "patient_id": bill.patient.patient_id,
            "patient_name": bill.patient.patient_name,
            "patient_category": bill.patient.patient_category,
            "subtotal": str(bill.subtotal),
            "discount": str(bill.discount),
            "total_amount": str(bill.total_amount),
            "paid_amount": str(bill.paid_amount),
            "due_amount": str(bill.due_amount),
            "payment_status": bill.payment_status,
            "payment_mode": bill.payment_mode,
            "payment_date": bill.payment_date,
            "remarks": bill.remarks,
            "items": [
                {
                    "id": item.id,
                    "test_name": item.test_name,
                    "test_code": item.test_code,
                    "rate": str(item.rate),
                    "quantity": item.quantity,
                    "discount": str(item.discount),
                    "total_amount": str(item.total_amount),
                }
                for item in bill.items.all()
            ],
        })

    return Response({"success": True, "bills": result}, status=status.HTTP_200_OK)


# =====================================================
# LAB TEST MASTER LIST + CREATE
# GET  /api/lab/tests/
# POST /api/lab/tests/
# =====================================================

@api_view(["GET", "POST"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_test_list(request):

    if request.method == "GET":

        tests = LabTest.objects.all().order_by("test_name")

        # Billing Counter में केवल Active Tests दिखाने के लिए
        active_only = request.GET.get("active")

        if active_only == "true":
            tests = tests.filter(status=True)

        serializer = LabTestSerializer(tests, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)

    elif request.method == "POST":

        serializer = LabTestSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


# =====================================================
# LAB TEST MASTER UPDATE + DELETE
# GET    /api/lab/tests/1/
# PUT    /api/lab/tests/1/
# PATCH  /api/lab/tests/1/
# DELETE /api/lab/tests/1/
# =====================================================

@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthorizedHospitalUser])
def lab_test_detail(request, pk):

    try:
        test = LabTest.objects.get(pk=pk)

    except LabTest.DoesNotExist:
        return Response(
            {"error": "Lab Test not found."},
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == "GET":

        serializer = LabTestSerializer(test)
        return Response(serializer.data)

    elif request.method in ["PUT", "PATCH"]:

        serializer = LabTestSerializer(
            test,
            data=request.data,
            partial=(request.method == "PATCH")
        )

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    elif request.method == "DELETE":

        test.delete()

        return Response(
            {"message": "Lab Test deleted successfully."},
            status=status.HTTP_200_OK
        )