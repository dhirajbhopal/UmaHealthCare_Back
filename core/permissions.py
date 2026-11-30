from rest_framework.permissions import BasePermission

from rest_framework.permissions import BasePermission

class IsAuthorizedHospitalUser(BasePermission):

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        allowed_roles = [
            "admin",
            "superadmin",
            "lab_technician",
            "OPDStaff",
            "BillingStaff",
            "LabStaff",
            "MedicalStore"
            "MedecineInventry"

        ]

        user_role = (getattr(user, "role", "") or "").strip().lower()

        allowed_roles = [role.lower() for role in allowed_roles]

        return (
            user.is_superuser
            or user_role in allowed_roles
        )
