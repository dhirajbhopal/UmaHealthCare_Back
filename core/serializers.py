from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (UserLoginInfo , User , MedicineDetail, MedicineSellDetail,
    MedicineDetail,
    MedicineSellDetail,
    MedicineSaleBill,
    OPDAppointment,
    PatientMedicalReport,
    LabTest,
)
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction

# Automatically fetches your project's active User model (Custom or Default)
User = get_user_model()

class UserLoginInfoSerializer(serializers.ModelSerializer):
    # Allows React to send an integer (ID) for the user field
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())

    class Meta:
        model = UserLoginInfo
        fields = [
            'id',
            'user',
            'ip_address',
            'city',
            'region',
            'country',
            'browser',
            'os',
            'device',
            'created_at'  # Included assuming you have a timestamp field
        ]
        # 'id' and 'created_at' should be read-only so React doesn't have to provide them
        read_only_fields = ['id', 'created_at']

    def validate_ip_address(self, value):
        """
        Optional: Basic sanitation field validation.
        Ensures that if React sends an empty IP string, it defaults nicely.
        """
        if not value or value.strip() == "":
            return "0.0.0.0"
        return value


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()

# medecine stock detail###############

class MedicineDetailSerializer(serializers.ModelSerializer):

    class Meta:
        model = MedicineDetail
        fields = "__all__"
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
        ]



##medecine Counter####

class MedicineCounterSerializer(serializers.ModelSerializer):

    class Meta:
        model = MedicineDetail
        fields = [
            'id',
            'medicine_code',
            'medicine_name',
            'generic_name',
            'category_type',
            'manufacturer',
            'batch_no',
            'expiry_date',
            'unit',
            'selling_rate',
            'gst_percentage',
            'quantity',
            'minimum_stock',
            'status',
        ]


#medecine selling detail###########

class MedicineSaleSerializer(serializers.ModelSerializer):

    medicine_name = serializers.CharField(
        source="medicine.medicine_name",
        read_only=True
    )

    medicine_code = serializers.CharField(
        source="medicine.medicine_code",
        read_only=True
    )

    class Meta:
        model = MedicineSellDetail
        fields = [
            "id",
            "bill_no",
            "sale_date",
            "medicine",
            "medicine_name",
            "medicine_code",
            "patient_id",
            "patient_name",
            "patient_mobile",
            "batch_no",
            "quantity",
            "selling_rate",
            "discount",
            "gst_percentage",
            "gst_amount",
            "total_amount",
            "payment_mode",
            "sold_by",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "bill_no",
            "sale_date",
            "medicine_name",
            "medicine_code",
            "batch_no",
            "selling_rate",
            "gst_percentage",
            "gst_amount",
            "total_amount",
            "sold_by",
            "created_at",
        ]

    def validate(self, attrs):

        quantity = attrs.get("quantity")
        discount = attrs.get("discount", Decimal("0.00"))

        if not quantity or quantity <= 0:
            raise serializers.ValidationError({
                "quantity": "Quantity must be greater than zero."
            })

        if discount < 0:
            raise serializers.ValidationError({
                "discount": "Discount cannot be negative."
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):

        medicine_id = validated_data["medicine"].pk

        # Lock the medicine row during the sale
        medicine = MedicineDetail.objects.select_for_update().get(
            pk=medicine_id
        )

        quantity = validated_data["quantity"]
        discount = validated_data.get(
            "discount",
            Decimal("0.00")
        )

        if not medicine.status:
            raise serializers.ValidationError({
                "medicine": "This medicine is inactive."
            })

        if medicine.is_expired:
            raise serializers.ValidationError({
                "medicine": "This medicine batch has expired."
            })

        if medicine.quantity < quantity:
            raise serializers.ValidationError({
                "quantity": (
                    f"Insufficient stock. Available stock: "
                    f"{medicine.quantity}"
                )
            })

        # Use current stock-entry price and GST
        selling_rate = medicine.selling_rate
        gst_percentage = medicine.gst_percentage

        subtotal = selling_rate * quantity

        # GST is calculated before discount
        gst_amount = (
            subtotal * gst_percentage / Decimal("100")
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        total_before_discount = subtotal + gst_amount

        if discount > total_before_discount:
            raise serializers.ValidationError({
                "discount": (
                    "Discount cannot exceed total amount including GST."
                )
            })

        total_amount = (
            total_before_discount - discount
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        # Reduce batch stock
        medicine.quantity -= quantity
        medicine.save(update_fields=["quantity", "updated_at"])

        # Save sale record
        sale = MedicineSellDetail.objects.create(
            **validated_data,
            batch_no=medicine.batch_no,
            selling_rate=selling_rate,
            gst_percentage=gst_percentage,
            gst_amount=gst_amount,
            total_amount=total_amount,
        )

        return sale



class MedicineSaleItemInputSerializer(serializers.Serializer):

    medicine = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    discount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        default=Decimal("0.00")
    )

    def validate_discount(self, value):
        if value < 0:
            raise serializers.ValidationError(
                "Discount cannot be negative."
            )
        return value


class MedicineSaleBillSerializer(serializers.ModelSerializer):

    items = MedicineSaleItemInputSerializer(
        many=True,
        write_only=True
    )

    bill_items = serializers.SerializerMethodField()

    class Meta:
        model = MedicineSaleBill
        fields = [
            "id",
            "bill_no",
            "sale_date",
            "patient_id",
            "patient_name",
            "patient_mobile",
            "payment_mode",
            "subtotal",
            "gst_amount",
            "discount",
            "grand_total",
            "items",
            "bill_items",
            "sold_by",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "bill_no",
            "sale_date",
            "subtotal",
            "gst_amount",
            "discount",
            "grand_total",
            "bill_items",
            "sold_by",
            "created_at",
        ]

    def get_bill_items(self, obj):
        return MedicineSaleSerializer(
            obj.items.select_related("medicine").all(),
            many=True
        ).data

    def validate(self, attrs):

        items = attrs.get("items", [])

        if not items:
            raise serializers.ValidationError({
                "items": "Add at least one medicine."
            })

        return attrs

    @transaction.atomic
    def create(self, validated_data):

        items_data = validated_data.pop("items")

        request = self.context.get("request")

        patient_id = validated_data.get("patient_id", "")
        patient_name = validated_data.get("patient_name", "")
        patient_mobile = validated_data.get("patient_mobile", "")

        payment_mode = validated_data.get(
            "payment_mode", "Cash"
        )

        # Lock all medicine rows in a consistent order
        medicine_ids = sorted({
            item["medicine"] for item in items_data
        })

        medicines = {
            medicine.pk: medicine
            for medicine in MedicineDetail.objects
            .select_for_update()
            .filter(pk__in=medicine_ids)
            .order_by("pk")
        }

        subtotal = Decimal("0.00")
        total_gst = Decimal("0.00")
        total_discount = Decimal("0.00")
        prepared_items = []

        for item in items_data:

            medicine_id = item["medicine"]
            quantity = item["quantity"]
            discount = item["discount"]

            medicine = medicines.get(medicine_id)

            if not medicine:
                raise serializers.ValidationError({
                    "medicine": f"Medicine ID {medicine_id} not found."
                })

            if not medicine.status:
                raise serializers.ValidationError({
                    "medicine": f"{medicine.medicine_name} is inactive."
                })

            if medicine.is_expired:
                raise serializers.ValidationError({
                    "medicine": f"{medicine.medicine_name} has expired."
                })

            if medicine.quantity < quantity:
                raise serializers.ValidationError({
                    "stock": (
                        f"Insufficient stock for {medicine.medicine_name}. "
                        f"Available: {medicine.quantity}"
                    )
                })

            rate = Decimal(str(medicine.selling_rate))
            gst_percentage = Decimal(str(medicine.gst_percentage))

            line_subtotal = (
                rate * quantity
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            line_gst = (
                line_subtotal * gst_percentage / Decimal("100")
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            # Discount is deducted AFTER GST
            line_before_discount = line_subtotal + line_gst

            if discount > line_before_discount:
                raise serializers.ValidationError({
                    "discount": (
                        f"Discount cannot exceed total including GST "
                        f"for {medicine.medicine_name}."
                    )
                })

            line_total = line_before_discount - discount

            subtotal += line_subtotal
            total_gst += line_gst
            total_discount += discount

            prepared_items.append({
                "medicine": medicine,
                "quantity": quantity,
                "rate": rate,
                "gst_percentage": gst_percentage,
                "gst_amount": line_gst,
                "discount": discount,
                "total_amount": line_total,
            })

        grand_total = (
            subtotal + total_gst - total_discount
        )

        # Create one header and generate ONE bill number
        bill = MedicineSaleBill.objects.create(
            patient_id=patient_id,
            patient_name=patient_name,
            patient_mobile=patient_mobile,
            payment_mode=payment_mode,
            subtotal=subtotal,
            gst_amount=total_gst,
            discount=total_discount,
            grand_total=grand_total,
            sold_by=request.user
        )

        # Create all medicine rows under the same bill number
        for item in prepared_items:

            medicine = item["medicine"]
            quantity = item["quantity"]

            MedicineSellDetail.objects.create(
                sale_bill=bill,
                bill_no=bill.bill_no,
                sale_date=bill.sale_date,
                medicine=medicine,
                patient_id=patient_id,
                patient_name=patient_name,
                patient_mobile=patient_mobile,
                batch_no=medicine.batch_no,
                quantity=quantity,
                selling_rate=item["rate"],
                discount=item["discount"],
                gst_percentage=item["gst_percentage"],
                gst_amount=item["gst_amount"],
                total_amount=item["total_amount"],
                payment_mode=payment_mode,
                sold_by=request.user
            )

            medicine.quantity -= quantity
            medicine.save(update_fields=["quantity"])

        return bill


class MedicineSaleSerializer(serializers.ModelSerializer):

    medicine_name = serializers.CharField(
        source="medicine.medicine_name",
        read_only=True
    )

    medicine_code = serializers.CharField(
        source="medicine.medicine_code",
        read_only=True
    )

    class Meta:
        model = MedicineSellDetail
        fields = [
            "bill_no",
            "sale_date",
            "medicine",
            "medicine_name",
            "medicine_code",
            "patient_id",
            "patient_name",
            "patient_mobile",
            "batch_no",
            "quantity",
            "selling_rate",
            "discount",
            "gst_percentage",
            "gst_amount",
            "total_amount",
            "payment_mode",
            "sold_by",
            "created_at",
        ]

        read_only_fields = fields



class PatientSerializer(serializers.ModelSerializer):

    class Meta:
        model = OPDAppointment
        fields = "__all__"






from rest_framework import serializers
from .models import PatientMedicalReport


class PatientMedicalReportSerializer(serializers.ModelSerializer):

    patient_id = serializers.CharField(
        source="patient.patient_id",
        read_only=True
    )

    patient_name = serializers.CharField(
        source="patient.patient_name",
        read_only=True
    )

    patient_address = serializers.CharField(
        source="patient.patient_address",
        read_only=True
    )

    age = serializers.IntegerField(
        source="patient.age",
        read_only=True
    )

    gender = serializers.CharField(
        source="patient.gender",
        read_only=True
    )

    mobile = serializers.CharField(
        source="patient.mobile",
        read_only=True
    )

    patient_category = serializers.CharField(
        source="patient.patient_category",
        read_only=True
    )

    class Meta:
        model = PatientMedicalReport
        fields = [
            "id",
            "patient_id",
            "patient_category",
            "patient_name",
            "patient_address",
            "age",
            "gender",
            "mobile",
            "lab_report_text",
            "sample_collection_date",
            "report_date",
            "investigation",
            "result",
            "unit",
            "ref_range",
            "created_at",
        ]


#  Lab Test name with payment detail////


class LabTestSerializer(serializers.ModelSerializer):

    class Meta:
        model = LabTest
        fields = [
            "id",
            "test_name",
            "test_code",
            "category",
            "rate",
            "description",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

