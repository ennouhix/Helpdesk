"""CMDB : dépendances, détection de cycles et analyse d'impact."""
from collections import deque

from apps.assets.models import AssetRelation

MAX_IMPACT_DEPTH = 6
OPEN_TICKET_EXCLUDED = ["resolved", "closed"]


def would_create_cycle(asset_id, related_asset_id):
    """Une relation asset -> related_asset crée un cycle si related_asset peut déjà atteindre asset."""
    stack = [related_asset_id]
    seen = set()
    while stack:
        current = stack.pop()
        if current == asset_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        stack.extend(
            AssetRelation.objects.filter(asset_id=current).values_list("related_asset_id", flat=True)
        )
    return False


def compute_impact(asset):
    """Actifs impactés si `asset` tombe en panne (transitivement, via les relations entrantes)."""
    from apps.tickets.models import Ticket
    from apps.tickets.serializers import TicketListSerializer

    rows = []
    visited = {asset.id}
    queue = deque([(asset.id, 0, [asset.asset_tag])])
    while queue:
        current_id, depth, path = queue.popleft()
        if depth >= MAX_IMPACT_DEPTH:
            continue
        relations = AssetRelation.objects.filter(related_asset_id=current_id).select_related("asset", "asset__department")
        for rel in relations:
            if rel.asset_id in visited:
                continue
            visited.add(rel.asset_id)
            new_path = path + [rel.asset.asset_tag]
            rows.append({
                "asset": rel.asset,
                "depth": depth + 1,
                "relation_type": rel.relation_type,
                "relation_label": rel.get_relation_type_display(),
                "path": new_path,
            })
            queue.append((rel.asset_id, depth + 1, new_path))

    asset_ids = [asset.id] + [r["asset"].id for r in rows]
    tickets = (
        Ticket.objects.filter(assets__id__in=asset_ids)
        .exclude(status__in=OPEN_TICKET_EXCLUDED)
        .distinct()
        .select_related("requester", "assignee", "team", "category", "service")
        .order_by("-created_at")
    )
    tickets_data = TicketListSerializer(tickets, many=True).data
    impacted_assets = [
        {
            "id": r["asset"].id,
            "asset_tag": r["asset"].asset_tag,
            "name": r["asset"].name,
            "asset_type": r["asset"].asset_type,
            "status": r["asset"].status,
            "criticality": r["asset"].criticality,
            "depth": r["depth"],
            "relation_type": r["relation_type"],
            "relation_label": r["relation_label"],
            "path": r["path"],
        }
        for r in rows
    ]
    return {
        "asset": {
            "id": asset.id,
            "asset_tag": asset.asset_tag,
            "name": asset.name,
            "criticality": asset.criticality,
        },
        "impacted_assets": impacted_assets,
        "open_tickets": tickets_data,
        "impacted_asset_count": len(impacted_assets),
        "open_ticket_count": len(tickets_data),
    }
