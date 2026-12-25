import csv
from datetime import timedelta

from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.models import Team
from apps.assets.models import Asset
from apps.changes.models import ChangeRequest
from apps.core.permissions import RBACPermission, user_has_perm
from apps.knowledge.models import Article
from apps.problems.models import Problem
from apps.tickets.models import CSAT, Ticket

OPEN_STATUSES = ["new", "open", "in_progress", "pending"]
RESOLVED_STATUSES = ["resolved", "closed"]


def _parse_filters(request):
    params = request.query_params
    now = timezone.now()
    qs = Ticket.objects.all()
    period = params.get("period", "30d")
    date_from = params.get("date_from")
    date_to = params.get("date_to")
    try:
        if date_from:
            d = timezone.datetime.fromisoformat(date_from)
            qs = qs.filter(created_at__gte=d)
        if date_to:
            d = timezone.datetime.fromisoformat(date_to)
            if d.hour == 0 and d.minute == 0:
                d = d + timedelta(days=1)
            qs = qs.filter(created_at__lt=d)
        if not date_from and not date_to and period != "all":
            days = {"7d": 7, "30d": 30, "90d": 90, "365d": 365}.get(period, 30)
            qs = qs.filter(created_at__gte=now - timedelta(days=days))
    except ValueError:
        pass
    if params.get("team"):
        qs = qs.filter(team_id=params["team"])
    if params.get("priority"):
        qs = qs.filter(priority=params["priority"])
    if params.get("category"):
        qs = qs.filter(Q(category_id=params["category"]) | Q(category__parent_id=params["category"]))
    if params.get("type"):
        qs = qs.filter(type=params["type"])
    return qs, params


def compute_dashboard(request):
    qs, params = _parse_filters(request)
    now = timezone.now()
    total = qs.count()
    by_status = {row["status"]: row["c"] for row in qs.values("status").annotate(c=Count("id"))}
    by_priority = {row["priority"]: row["c"] for row in qs.values("priority").annotate(c=Count("id"))}
    by_type = {row["type"]: row["c"] for row in qs.values("type").annotate(c=Count("id"))}

    open_qs = qs.filter(status__in=OPEN_STATUSES)
    resolved_qs = qs.filter(status__in=RESOLVED_STATUSES)
    resolved_count = resolved_qs.count()

    overdue_qs = qs.filter(
        Q(resolution_breached=True)
        | Q(resolution_due_at__lt=now, resolved_at__isnull=True, status__in=OPEN_STATUSES)
    )
    sla_scope = resolved_qs.filter(sla_policy__isnull=False)
    sla_scope_count = sla_scope.count()
    sla_met = sla_scope.filter(resolution_breached=False).count()
    sla_compliance = round(sla_met * 100 / sla_scope_count, 1) if sla_scope_count else None

    response_scope = qs.filter(first_response_at__isnull=False)
    avg_response_minutes = None
    if response_scope.exists():
        resp_times = [
            (t.first_response_at - t.created_at).total_seconds() / 60.0
            for t in response_scope.only("created_at", "first_response_at")
        ]
        if resp_times:
            avg_response_minutes = round(sum(resp_times) / len(resp_times), 1)

    res_times = [
        (t.resolved_at - t.created_at).total_seconds() / 3600.0
        for t in resolved_qs.filter(resolved_at__isnull=False).only("created_at", "resolved_at")
    ]
    avg_resolution_hours = round(sum(res_times) / len(res_times), 1) if res_times else None

    reopened = qs.filter(reopened_count__gt=0).count()
    reopen_rate = round(reopened * 100 / resolved_count, 1) if resolved_count else 0.0

    csat_qs = CSAT.objects.filter(ticket__in=qs)
    csat_avg = csat_qs.aggregate(a=Avg("score"))["a"]
    csat_avg = round(csat_avg, 2) if csat_avg is not None else None
    csat_count = csat_qs.count()
    csat_rate = round(csat_count * 100 / resolved_count, 1) if resolved_count else 0.0

    resolution_rate = round(resolved_count * 100 / total, 1) if total else 0.0

    kpis = {
        "total": total,
        "open": open_qs.count(),
        "new": by_status.get("new", 0),
        "in_progress": by_status.get("in_progress", 0),
        "pending": by_status.get("pending", 0),
        "resolved": by_status.get("resolved", 0),
        "closed": by_status.get("closed", 0),
        "critical_open": open_qs.filter(priority="critical").count(),
        "critical": by_priority.get("critical", 0),
        "overdue": overdue_qs.count(),
        "sla_breached_total": qs.filter(Q(resolution_breached=True) | Q(response_breached=True)).count(),
        "resolution_rate": resolution_rate,
        "sla_compliance": sla_compliance,
        "first_response_avg_minutes": avg_response_minutes,
        "resolution_avg_hours": avg_resolution_hours,
        "reopen_rate": reopen_rate,
        "csat_avg": csat_avg,
        "csat_count": csat_count,
        "csat_rate": csat_rate,
    }

    # Séries temporelles (par jour)
    period = params.get("period", "30d")
    days_span = {"7d": 7, "30d": 30, "90d": 90}.get(period, 30)
    start = (now - timedelta(days=days_span - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    trend_qs = qs.filter(created_at__gte=start)
    created_by_day = {}
    for t in trend_qs.only("created_at"):
        key = t.created_at.strftime("%Y-%m-%d")
        created_by_day[key] = created_by_day.get(key, 0) + 1
    resolved_by_day = {}
    for t in trend_qs.filter(resolved_at__isnull=False).only("resolved_at"):
        key = t.resolved_at.strftime("%Y-%m-%d")
        resolved_by_day[key] = resolved_by_day.get(key, 0) + 1
    trend = []
    for i in range(days_span):
        day = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        trend.append({"date": day, "created": created_by_day.get(day, 0), "resolved": resolved_by_day.get(day, 0)})

    by_category = [
        {"category": (row["category__name"] or "Sans catégorie"), "count": row["c"]}
        for row in qs.values("category__name").annotate(c=Count("id")).order_by("-c")[:10]
    ]
    by_department = [
        {"department": (row["requester__department__name"] or "Sans département"), "count": row["c"]}
        for row in qs.values("requester__department__name").annotate(c=Count("id")).order_by("-c")[:10]
    ]
    by_agent = []
    for row in qs.exclude(assignee__isnull=True).values(
        "assignee__id", "assignee__first_name", "assignee__last_name", "assignee__email"
    ).annotate(c=Count("id")).order_by("-c")[:12]:
        name = f"{row['assignee__first_name']} {row['assignee__last_name']}".strip() or row["assignee__email"]
        agent_qs = qs.filter(assignee_id=row["assignee__id"])
        by_agent.append({
            "agent_id": row["assignee__id"],
            "agent": name,
            "count": row["c"],
            "open": agent_qs.filter(status__in=OPEN_STATUSES).count(),
            "resolved": agent_qs.filter(status__in=RESOLVED_STATUSES).count(),
        })
    team_workload = []
    for team in Team.objects.filter(is_active=True):
        team_qs = qs.filter(team=team)
        team_workload.append({
            "team_id": team.id,
            "team": team.name,
            "open": team_qs.filter(status__in=OPEN_STATUSES).count(),
            "resolved": team_qs.filter(status__in=RESOLVED_STATUSES).count(),
            "overdue": team_qs.filter(
                Q(resolution_breached=True) | Q(resolution_due_at__lt=now, resolved_at__isnull=True, status__in=OPEN_STATUSES)
            ).count(),
        })
    sla_by_priority = []
    for priority in ["low", "normal", "high", "critical"]:
        p_qs = resolved_qs.filter(priority=priority, sla_policy__isnull=False)
        p_total = p_qs.count()
        p_met = p_qs.filter(resolution_breached=False).count()
        sla_by_priority.append({
            "priority": priority, "total": p_total, "met": p_met,
            "compliance": round(p_met * 100 / p_total, 1) if p_total else None,
        })

    return {
        "generated_at": now.isoformat(),
        "filters": {k: v for k, v in params.items()},
        "kpis": kpis,
        "charts": {
            "trend": trend,
            "by_status": [{"status": k, "count": v} for k, v in by_status.items()],
            "by_priority": [{"priority": p, "count": by_priority.get(p, 0)} for p in ["low", "normal", "high", "critical"]],
            "by_type": [{"type": k, "count": v} for k, v in by_type.items()],
            "by_category": by_category,
            "by_department": by_department,
            "by_agent": by_agent,
            "team_workload": team_workload,
            "sla_by_priority": sla_by_priority,
        },
        "counts": {
            "problems": Problem.objects.count(),
            "changes": ChangeRequest.objects.count(),
            "articles": Article.objects.filter(status="published").count(),
            "assets": Asset.objects.count(),
        },
    }


@api_view(["GET"])
@permission_classes([RBACPermission])
def dashboard_view(request):
    if not user_has_perm(request.user, "report.view"):
        return Response({"detail": "Permission refusée."}, status=403)
    return Response(compute_dashboard(request))


@api_view(["GET"])
@permission_classes([RBACPermission])
def export_view(request):
    if not user_has_perm(request.user, "report.view"):
        return Response({"detail": "Permission refusée."}, status=403)
    fmt = request.query_params.get("export", "csv").lower()
    data = compute_dashboard(request)
    qs, _ = _parse_filters(request)
    tickets = list(
        qs.select_related("category", "requester", "assignee", "team", "category__parent").order_by("-created_at")[:2000]
    )
    headers = ["Numéro", "Titre", "Type", "Priorité", "Statut", "Catégorie", "Demandeur", "Agent", "Équipe",
               "Créé le", "Résolu le", "Délai résolution (h)", "SLA dépassé", "Satisfaction"]
    rows = []
    for t in tickets:
        res_h = round((t.resolved_at - t.created_at).total_seconds() / 3600, 1) if t.resolved_at else ""
        rows.append([
            t.number, t.title, t.get_type_display(), t.get_priority_display(), t.get_status_display(),
            t.category.full_name if t.category else "", t.requester.get_full_name(),
            t.assignee.get_full_name() if t.assignee else "", t.team.name if t.team else "",
            t.created_at.strftime("%Y-%m-%d %H:%M"),
            t.resolved_at.strftime("%Y-%m-%d %H:%M") if t.resolved_at else "",
            res_h, "Oui" if (t.resolution_breached or t.response_breached) else "Non",
            t.satisfaction_score if t.satisfaction_score is not None else "",
        ])
    stamp = timezone.now().strftime("%Y%m%d-%H%M")

    if fmt == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="tickets-{stamp}.csv"'
        response.write("\ufeff")
        writer = csv.writer(response, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)
        return response

    if fmt in ("xlsx", "excel"):
        from io import BytesIO

        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        wb = Workbook()
        ws = wb.active
        ws.title = "Synthèse"
        ws.append(["Indicateur", "Valeur"])
        ws["A1"].font = Font(bold=True)
        ws["B1"].font = Font(bold=True)
        ws["A1"].fill = ws["B1"].fill = PatternFill("solid", fgColor="E0E7FF")
        kpis = data["kpis"]
        labels = [
            ("Total tickets", "total"), ("Ouverts", "open"), ("En cours", "in_progress"),
            ("En attente", "pending"), ("Résolus", "resolved"), ("Fermés", "closed"),
            ("Critiques (total)", "critical"), ("En retard", "overdue"),
            ("Taux de résolution (%)", "resolution_rate"), ("Respect SLA (%)", "sla_compliance"),
            ("Temps moyen 1re réponse (min)", "first_response_avg_minutes"),
            ("Temps moyen résolution (h)", "resolution_avg_hours"),
            ("Taux de réouverture (%)", "reopen_rate"), ("Satisfaction moyenne (/5)", "csat_avg"),
        ]
        for label, key in labels:
            ws.append([label, kpis.get(key)])
        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 18

        ws2 = wb.create_sheet("Tickets")
        ws2.append(headers)
        for cell in ws2[1]:
            cell.font = Font(bold=True)
        for row in rows:
            ws2.append(row)
        for idx, header in enumerate(headers, start=1):
            ws2.column_dimensions[ws2.cell(row=1, column=idx).column_letter].width = max(14, min(45, len(header) + 6))
        ws2.freeze_panes = "A2"

        ws3 = wb.create_sheet("Par catégorie")
        ws3.append(["Catégorie", "Tickets"])
        for item in data["charts"]["by_category"]:
            ws3.append([item["category"], item["count"]])
        for cell in ws3[1]:
            cell.font = Font(bold=True)
        ws3.column_dimensions["A"].width = 34

        buf = BytesIO()
        wb.save(buf)
        response = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="rapport-tickets-{stamp}.xlsx"'
        return response

    if fmt == "pdf":
        from io import BytesIO

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        buf = BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("TitleFr", parent=styles["Title"], fontSize=18, spaceAfter=6)
        h2 = ParagraphStyle("H2Fr", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
        story = [Paragraph("Rapport Helpdesk / ITSM", title_style)]
        story.append(Paragraph(f"Généré le {timezone.now():%d/%m/%Y à %H:%M} — période : {data['filters'].get('period', '30d')}", styles["Normal"]))
        story.append(Spacer(1, 8))
        story.append(Paragraph("Indicateurs clés", h2))
        kpis = data["kpis"]
        kpi_rows = [["Indicateur", "Valeur"]]
        for label, key in [
            ("Total tickets", "total"), ("Ouverts", "open"), ("En cours", "in_progress"),
            ("En attente", "pending"), ("Résolus", "resolved"), ("Fermés", "closed"),
            ("Critiques (total)", "critical"), ("En retard", "overdue"),
            ("Taux de résolution (%)", "resolution_rate"), ("Respect SLA (%)", "sla_compliance"),
            ("Temps moyen 1re réponse (min)", "first_response_avg_minutes"),
            ("Temps moyen résolution (h)", "resolution_avg_hours"),
            ("Taux de réouverture (%)", "reopen_rate"), ("Satisfaction moyenne (/5)", "csat_avg"),
        ]:
            val = kpis.get(key)
            kpi_rows.append([label, "—" if val is None else str(val)])
        table = Table(kpi_rows, colWidths=[9 * cm, 4 * cm])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5F5")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(table)
        story.append(Paragraph("Tickets par catégorie", h2))
        cat_rows = [["Catégorie", "Tickets"]] + [[c["category"], str(c["count"])] for c in data["charts"]["by_category"]]
        cat_table = Table(cat_rows, colWidths=[10 * cm, 3 * cm])
        cat_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5F5")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(cat_table)
        story.append(Paragraph("Charge par équipe", h2))
        team_rows = [["Équipe", "Ouverts", "Résolus", "En retard"]] + [
            [t["team"], str(t["open"]), str(t["resolved"]), str(t["overdue"])] for t in data["charts"]["team_workload"]
        ]
        team_table = Table(team_rows, colWidths=[7 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm])
        team_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5F5")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(team_table)
        doc.build(story)
        response = HttpResponse(buf.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="rapport-tickets-{stamp}.pdf"'
        return response

    return Response({"detail": "Format d'export non supporté (csv, xlsx, pdf)."}, status=400)
