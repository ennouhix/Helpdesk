from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.ai import services as ai
from apps.core.permissions import RBACPermission, user_has_perm


@api_view(["POST"])
@permission_classes([RBACPermission])
def suggest_view(request):
    title = str(request.data.get("title", "")).strip()
    description = str(request.data.get("description", "")).strip()
    if not title and not description:
        return Response({"detail": "Titre ou description requis."}, status=400)
    category = None
    if request.data.get("category"):
        from apps.tickets.models import Category

        category = Category.objects.filter(pk=request.data.get("category")).first()
    return Response(ai.suggest(title, description, category=category))


@api_view(["POST"])
@permission_classes([RBACPermission])
def similar_view(request):
    text = f"{request.data.get('title', '')} {request.data.get('description', '')}".strip()
    return Response({"results": ai.similar_tickets(text, exclude_id=request.data.get("exclude_id"))})


@api_view(["POST"])
@permission_classes([RBACPermission])
def assistant_view(request):
    return Response(ai.assistant(request.data.get("message", ""), request.user))


@api_view(["GET"])
@permission_classes([RBACPermission])
def recurring_view(request):
    if not any(user_has_perm(request.user, p) for p in ["problem.manage", "ticket.view_all", "ai.use"]):
        return Response({"detail": "Permission refusée."}, status=403)
    return Response({"clusters": ai.detect_recurring()})
