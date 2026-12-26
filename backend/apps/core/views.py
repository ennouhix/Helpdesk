from django.db import connection
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.core.permissions import RBACPermission, user_has_perm


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        db_ok = True
    except Exception:
        db_ok = False
    return Response({"status": "ok" if db_ok else "degraded", "database": db_ok})


@api_view(["GET"])
@permission_classes([RBACPermission])
def global_search(request):
    """Recherche globale multi-modules, filtrée selon les permissions de l'utilisateur."""
    user = request.user
    query = (request.query_params.get("q") or "").strip()
    if len(query) < 2:
        return Response({
            "query": query, "total": 0,
            "tickets": [], "problems": [], "changes": [], "articles": [], "assets": [],
        })
    limit = max(1, min(int(request.query_params.get("limit") or 5), 10))
    result = {"query": query, "tickets": [], "problems": [], "changes": [], "articles": [], "assets": []}

    if user_has_perm(user, "ticket.view_all") or user_has_perm(user, "ticket.view_own"):
        from apps.tickets.models import Ticket

        qs = Ticket.objects.filter(merged_into__isnull=True).select_related("requester")
        if not user_has_perm(user, "ticket.view_all"):
            qs = qs.filter(requester=user)
        for t in qs.filter(Q(number__icontains=query) | Q(title__icontains=query) | Q(description__icontains=query))[:limit]:
            result["tickets"].append({
                "id": t.id, "number": t.number, "title": t.title, "status": t.status,
                "priority": t.priority, "url": f"/tickets/{t.id}",
            })

    if user_has_perm(user, "problem.view") or user_has_perm(user, "problem.manage"):
        from apps.problems.models import Problem

        for p in Problem.objects.filter(Q(number__icontains=query) | Q(title__icontains=query) | Q(description__icontains=query))[:limit]:
            result["problems"].append({
                "id": p.id, "number": p.number, "title": p.title, "status": p.status, "url": "/problemes",
            })

    if user_has_perm(user, "change.view") or user_has_perm(user, "change.manage"):
        from apps.changes.models import ChangeRequest

        for c in ChangeRequest.objects.filter(Q(number__icontains=query) | Q(title__icontains=query) | Q(description__icontains=query))[:limit]:
            result["changes"].append({
                "id": c.id, "number": c.number, "title": c.title, "status": c.status, "url": "/changements",
            })

    if user_has_perm(user, "kb.view") or user_has_perm(user, "kb.manage"):
        from apps.knowledge.models import Article

        qs = Article.objects.all()
        if user_has_perm(user, "kb.manage"):
            qs = qs.exclude(status="archived")
        else:
            qs = qs.filter(status="published", is_public=True)
        for a in qs.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(body__icontains=query))[:limit]:
            result["articles"].append({"id": a.id, "title": a.title, "url": f"/connaissances?article={a.id}"})

    if user_has_perm(user, "asset.view"):
        from apps.assets.models import Asset

        for a in Asset.objects.filter(
            Q(asset_tag__icontains=query) | Q(name__icontains=query) | Q(serial_number__icontains=query)
        )[:limit]:
            result["assets"].append({
                "id": a.id, "asset_tag": a.asset_tag, "name": a.name, "asset_type": a.asset_type, "url": "/actifs",
            })

    result["total"] = sum(len(result[k]) for k in ("tickets", "problems", "changes", "articles", "assets"))
    return Response(result)
