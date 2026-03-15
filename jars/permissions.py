from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from jars.models import Jar


class IsJarOwner(BasePermission):
    """
    Grants access only if the requesting user owns the jar.

    Without this, sequential jar IDs are an open IDOR vector — any
    authenticated user could read another user's jar by incrementing the ID.
    """

    message = "You do not have permission to access this jar."

    def has_object_permission(self, request: Request, view, obj: Jar) -> bool:
        return obj.user == request.user
