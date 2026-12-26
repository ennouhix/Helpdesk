import csv
from datetime import datetime, time, timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import Team
from apps.assets.models import Asset
from apps.changes.models import ChangeRequest
from apps.core.permissions import RBACPermission, user_has_perm
from apps.knowledge.models import Article
from apps.problems.models import Problem
from apps.tickets.models import CSAT, Ticket

OPEN_STATUSES = ["new", "qualification", "open", "assigned", "in_progress", "pending"]
RESOLVED_STATUSES = ["resolved", "closed"]
PERIOD_DAYS = {"7d": 7, "30d": 30, "90d": 90, "365d": 365}


def _parse_date_param(value, *, end_of_day=False):
    """Parse une date (AAAA-MM-JJ) ou un datetime ISO en datetime aware."""
    if value in (None, ""):
        return None
    raw = str(value).strip()
    dt = parse_datetime(raw)
    if dt is None:
        d = parse_date(raw)
        if d is None:
            raise ValidationError({"date": f"Date invalide : « {value} » (format attendu AAAA-MM-JJ ou ISO 8601)."})
        dt = datetime.combine(d, time.min)
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    if end_of_day and dt.hour == 0 and dt.minute == 0 and dt.second == 0:
        # Une date de fin sans heure est inclusive (ex. 2026-01-31 couvre tout le 31).
        dt = dt + timedelta(days=1)
    return dt


def _int_param(params, key):
    val = params.get(key)
    if val in (None, ""):
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        raise ValidationError({key: "Identifiant invalide."})


def _parse_filters(request):
    """Applique les filtres période / équipe / agent / priorité / catégorie / type.

    Retourne (queryset, params, date_from, date_to).
    """
    params = request.query_params
    now = timezone.now()
    qs = Ticket.objects.all()
    period = params.get("period", "30d")
    date_from = _parse_date_param(params.get("date_from"))
    date_to = _parse_date_param(params.get("date_to"), end_of_day=True)
    if date_from:
        qs = qs.filter(created_at__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__lt=date_to)
    if not date_from and not date_to and period != "all":
        if period not in PERIOD_DAYS:
            raise ValidationError({"period": "Période invalide (7d, 30d, 90d, 365d ou all)."})
        qs = qs.filter(created_at__gte=now - timedelta(days=PERIOD_DAYS[period]))
    team_id = _int_param(params, "team")
    if team_id is not None:
        qs = qs.filter(team_id=team_id)
    agent_id = _int_param(params, "agent")
    if agent_id is not None:
        qs = qs.filter(assignee_id=agent_id)
    if params.get("priority"):
        qs = qs.filter(priority=params["priority"])
    category_id = _int_param(params, "category")
    if category_id is not None:
        qs = qs.filter(Q(category_id=category_id) | Q(category__parent_id=category_id))
    department_id = _int_param(params, "department")
    if department_id is not None:
        qs = qs.filter(requester__department_id=department_id)
    if params.get("type"):
        qs = qs.filter(type=params["type"])
    return qs, params, date_from, date_to


def _chart_counts(qs, field):
    return {
        row[field]: row["c"]
        for row in qs.values(field).annotate(c=Count("id")).order_by()
    }


def compute_dashboard(request):
    qs, params, date_from, date_to = _parse_filters(request)
    now = timezone.now()
    today = timezone.localdate(now)

    open_q = Q(status__in=OPEN_STATUSES)
    overdue_q = Q(resolution_breached=True) | Q(
        resolution_due_at__lt=now, resolved_at__isnull=True, status__in=OPEN_STATUSES
    )

    agg = qs.aggregate(
        total=Count("id"),
        open=Count("id", filter=open_q),
        new=Count("id", filter=Q(status="new")),
        in_progress=Count("id", filter=Q(status="in_progress")),
        pending=Count("id", filter=Q(status="pending")),
        resolved=Count("id", filter=Q(status="resolved")),
        closed=Count("id", filter=Q(status="closed")),
        critical_open=Count("id", filter=Q(status__in=OPEN_STATUSES, priority="critical")),
        critical=Count("id", filter=Q(priority="critical")),
        overdue=Count("id", filter=overdue_q),
        sla_breached_total=Count("id", filter=Q(resolution_breached=True) | Q(response_breached=True)),
        resolved_count=Count("id", filter=Q(status__in=RESOLVED_STATUSES)),
        sla_scope_count=Count("id", filter=Q(status__in=RESOLVED_STATUSES, sla_policy__isnull=False)),
        sla_met=Count(
            "id", filter=Q(status__in=RESOLVED_STATUSES, sla_policy__isnull=False, resolution_breached=False)
        ),
        reopened=Count("id", filter=Q(reopened_count__gt=0)),
    )
    total = agg["total"]
    resolved_count = agg["resolved_count"]
    sla_scope_count = agg["sla_scope_count"]
    sla_compliance = round(agg["sla_met"] * 100 / sla_scope_count, 1) if sla_scope_count else None

    response_avg = qs.filter(first_response_at__isnull=False).aggregate(
        avg=Avg(ExpressionWrapper(F("first_response_at") - F("created_at"), output_field=DurationField()))
    )["avg"]
    avg_response_minutes = round(response_avg.total_seconds() / 60.0, 1) if response_avg else None

    resolution_avg = qs.filter(status__in=RESOLVED_STATUSES, resolved_at__isnull=False).aggregate(
        avg=Avg(ExpressionWrapper(F("resolved_at") - F("created_at"), output_field=DurationField()))
    )["avg"]
    avg_resolution_hours = round(resolution_avg.total_seconds() / 3600.0, 1) if resolution_avg else None

    reopened = agg["reopened"]
    reopen_rate = round(reopened * 100 / resolved_count, 1) if resolved_count else 0.0
    resolution_rate = round(resolved_count * 100 / total, 1) if total else 0.0
    fcr_count = qs.filter(
        status__in=RESOLVED_STATUSES,
        resolved_at__isnull=False,
        reopened_count=0,
        resolved_at__lte=F("created_at") + timedelta(hours=24),
    ).count()
    fcr_rate = round(fcr_count * 100 / resolved_count, 1) if resolved_count else 0.0

    csat_agg = CSAT.objects.filter(ticket__in=qs).aggregate(avg=Avg("score"), count=Count("id"))
    csat_avg = round(csat_agg["avg"], 2) if csat_agg["avg"] is not None else None
    csat_count = csat_agg["count"]
    csat_rate = round(csat_count * 100 / resolved_count, 1) if resolved_count else 0.0

    by_status = _chart_counts(qs, "status")
    by_priority = _chart_counts(qs, "priority")
    by_type = _chart_counts(qs, "type")

    kpis = {
        "total": total,
        "open": agg["open"],
        "new": agg["new"],
        "in_progress": agg["in_progress"],
        "pending": agg["pending"],
        "resolved": agg["resolved"],
        "closed": agg["closed"],
        "critical_open": agg["critical_open"],
        "critical": agg["critical"],
        "overdue": agg["overdue"],
        "sla_breached_total": agg["sla_breached_total"],
        "backlog": agg["open"],
        "resolution_rate": resolution_rate,
        "fcr_count": fcr_count,
        "fcr_rate": fcr_rate,
        "sla_compliance": sla_compliance,
        "first_response_avg_minutes": avg_response_minutes,
        "resolution_avg_hours": avg_resolution_hours,
        "reopen_rate": reopen_rate,
        "csat_avg": csat_avg,
        "csat_count": csat_count,
        "csat_rate": csat_rate,
    }

    # --- Tendance journalière (bornée à 366 jours) ---
    period = params.get("period", "30d")
    if date_from or date_to:
        start_date = timezone.localtime(date_from).date() if date_from else today - timedelta(days=29)
        end_date = (timezone.localtime(date_to).date() - timedelta(days=1)) if date_to else today
    elif period == "all":
        earliest = qs.order_by("created_at").values_list("created_at", flat=True).first()
        start_date = timezone.localtime(earliest).date() if earliest else today - timedelta(days=29)
        end_date = today
    else:
        days_span = PERIOD_DAYS.get(period, 30)
        end_date = today
        start_date = today - timedelta(days=days_span - 1)
    if start_date > end_date:
        start_date = end_date
    if (end_date - start_date).days > 365:
        start_date = end_date - timedelta(days=365)
    span_days = (end_date - start_date).days + 1
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(start_date, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(end_date + timedelta(days=1), time.min), tz)

    trend_qs = qs.filter(created_at__gte=start_dt, created_at__lt=end_dt)
    created_by_day = {
        row["day"].isoformat(): row["c"]
        for row in trend_qs.annotate(day=TruncDate("created_at")).values("day").annotate(c=Count("id")).order_by()
        if row["day"]
    }
    resolved_by_day = {
        row["day"].isoformat(): row["c"]
        for row in trend_qs.filter(resolved_at__gte=start_dt, resolved_at__lt=end_dt)
        .annotate(day=TruncDate("resolved_at"))
        .values("day")
        .annotate(c=Count("id"))
        .order_by()
        if row["day"]
    }
    trend = []
    for i in range(span_days):
        day = (start_date + timedelta(days=i)).isoformat()
        trend.append({"date": day, "created": created_by_day.get(day, 0), "resolved": resolved_by_day.get(day, 0)})

    by_category = [
        {"category": (row["category__name"] or "Sans catégorie"), "count": row["c"]}
        for row in qs.values("category__name").annotate(c=Count("id")).order_by("-c")[:10]
    ]
    by_department = [
        {"department": (row["requester__department__name"] or "Sans département"), "count": row["c"]}
        for row in qs.values("requester__department__name").annotate(c=Count("id")).order_by("-c")[:10]
    ]

    agent_rows = (
        qs.filter(assignee__isnull=False)
        .values("assignee_id", "assignee__first_name", "assignee__last_name", "assignee__email")
        .annotate(
            total=Count("id"),
            open=Count("id", filter=open_q),
            resolved=Count("id", filter=Q(status__in=RESOLVED_STATUSES)),
        )
        .order_by("-total")[:12]
    )
    by_agent = [
        {
            "agent_id": row["assignee_id"],
            "agent": (
                f"{row['assignee__first_name']} {row['assignee__last_name']}".strip() or row["assignee__email"]
            ),
            "count": row["total"],
            "open": row["open"],
            "resolved": row["resolved"],
        }
        for row in agent_rows
    ]

    team_stats = {
        row["team_id"]: row
        for row in qs.filter(team__isnull=False)
        .values("team_id")
        .annotate(
            open=Count("id", filter=open_q),
            resolved=Count("id", filter=Q(status__in=RESOLVED_STATUSES)),
            overdue=Count("id", filter=overdue_q),
        )
        .order_by()
    }
    team_workload = []
    for team in Team.objects.filter(is_active=True).only("id", "name"):
        stats = team_stats.get(team.id, {})
        team_workload.append({
            "team_id": team.id,
            "team": team.name,
            "open": stats.get("open", 0),
            "resolved": stats.get("resolved", 0),
            "overdue": stats.get("overdue", 0),
        })

    prio_stats = {
        row["priority"]: row
        for row in qs.filter(status__in=RESOLVED_STATUSES, sla_policy__isnull=False)
        .values("priority")
        .annotate(total=Count("id"), met=Count("id", filter=Q(resolution_breached=False)))
        .order_by()
    }
    sla_by_priority = []
    for priority in ["low", "normal", "high", "critical"]:
        stats = prio_stats.get(priority)
        p_total = stats["total"] if stats else 0
        p_met = stats["met"] if stats else 0
        sla_by_priority.append({
            "priority": priority,
            "total": p_total,
            "met": p_met,
            "compliance": round(p_met * 100 / p_total, 1) if p_total else None,
        })

    status_order = ["new", "qualification", "open", "assigned", "in_progress", "pending", "resolved", "closed"]

    return {
        "generated_at": now.isoformat(),
        "filters": {k: v for k, v in params.items()},
        "kpis": kpis,
        "charts": {
            "trend": trend,
            "by_status": [{"status": k, "count": by_status.get(k, 0)} for k in status_order],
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
    qs, _, _, _ = _parse_filters(request)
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
