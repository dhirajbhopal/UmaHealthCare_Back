
from rest_framework.permissions import BasePermission


class IsOPDStaff(BasePermission):

    message = "You are not authorized to access the OPD counter."

    def has_permission(self, request, view):
        user = request.user

        if not user or not user.is_authenticated:
            return False

        role = str(getattr(user, "role", "")).strip().lower()

        return role in ["admin", "opd staff"]
