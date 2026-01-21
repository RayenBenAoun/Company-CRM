import json
from datetime import timedelta
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.utils.dateparse import parse_datetime
from .models import Event

from datetime import timedelta

from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.utils import timezone

from .models import Department, Task, Meeting


def _department_status(dept, today):
    overdue = Task.objects.filter(
        department=dept,
        deadline__lt=today,
        status__in=["todo", "in_progress", "review"]
    ).count()

    due_today = Task.objects.filter(
        department=dept,
        deadline=today
    ).count()

    if overdue >= 3:
        return ("critical", f"{overdue} overdue")
    if overdue >= 1:
        return ("issues", f"{overdue} overdue")
    return ("normal", f"{due_today} due today")


def _nav_departments_enriched(today):
    items = []
    for d in Department.objects.all().order_by("name"):
        status_code, kpi_text = _department_status(d, today)
        d.status_code = status_code
        d.kpi_text = kpi_text
        items.append(d)
    return items


@login_required
def dashboard(request):
    today = timezone.localdate()
    week_end = today + timedelta(days=7)

    # placeholders for now
    active_projects = 0
    headcount = 0
    risk_level = "🟡"

    tasks_due_today = Task.objects.filter(deadline=today).order_by("priority")
    overdue_tasks = Task.objects.filter(
        deadline__lt=today,
        status__in=["todo", "in_progress", "review"]
    ).order_by("deadline")

    meetings_today = Meeting.objects.filter(date=today).order_by("start_time")

    # Alerts (trim + meaningful)
    alerts = []
    if overdue_tasks.exists():
        top = overdue_tasks.first()
        days_late = (today - top.deadline).days
        alerts.append({
            "severity": "high" if days_late >= 7 else "medium",
            "message": f"Top overdue: [{top.department.name}] {top.title} ({days_late} day(s) late)"
        })

    for m in meetings_today[:3]:
        alerts.append({
            "severity": "low",
            "message": f"Meeting: [{m.department.name}] {m.title} at {m.start_time}"
        })

    # Upcoming feed (next 7 days): meetings + tasks
    upcoming = []

    upcoming_meetings = Meeting.objects.filter(
        date__range=[today, week_end]
    ).order_by("date", "start_time")[:20]

    upcoming_tasks = Task.objects.filter(
        deadline__range=[today, week_end]
    ).order_by("deadline", "priority")[:20]

    for m in upcoming_meetings:
        upcoming.append({
            "kind": "meeting",
            "title": m.title,
            "department": m.department.name,
            "subtitle": f"{m.start_time}",
            "when": str(m.date),
            "day": m.date.strftime("%a"),
        })

    for t in upcoming_tasks:
        upcoming.append({
            "kind": "task",
            "title": t.title,
            "department": t.department.name,
            "subtitle": f"{t.get_status_display()} • {t.get_priority_display()}",
            "when": str(t.deadline),
            "day": t.deadline.strftime("%a"),
        })

    # Sort upcoming by date string (simple MVP)
    # If you want perfect sorting later, we’ll store real datetime values in dict.
    upcoming = sorted(upcoming, key=lambda x: (x["when"], x["kind"]))

    context = {
        "today": today,
        "nav_departments": _nav_departments_enriched(today),

        "cash_position": "—",
        "runway_months": "—",
        "active_projects": active_projects,
        "headcount": headcount,
        "risk_level": risk_level,

        "tasks_due_today": tasks_due_today,
        "overdue_tasks": overdue_tasks,
        "meetings_today": meetings_today,

        "alerts": alerts,
        "upcoming": upcoming,
    }

    return render(request, "crm/dashboard.html", context)


@login_required
def department_view(request, department_id):
    today = timezone.localdate()
    department = get_object_or_404(Department, id=department_id)

    tasks_today = Task.objects.filter(department=department, deadline=today)
    ongoing = Task.objects.filter(department=department, status__in=["in_progress", "review"])
    overdue = Task.objects.filter(
        department=department,
        deadline__lt=today,
        status__in=["todo", "in_progress", "review"]
    )
    meetings_today = Meeting.objects.filter(department=department, date=today).order_by("start_time")

    context = {
        "today": today,
        "nav_departments": _nav_departments_enriched(today),

        "department": department,
        "tasks_today": tasks_today,
        "ongoing": ongoing,
        "overdue": overdue,
        "meetings_today": meetings_today,
    }
    return render(request, "crm/department.html", context)


@login_required
def calendar_view(request):
    today = timezone.localdate()
    week_end = today + timedelta(days=7)

    meetings = Meeting.objects.filter(date__range=[today, week_end]).order_by("date", "start_time")
    tasks = Task.objects.filter(deadline__range=[today, week_end]).order_by("deadline")

    context = {
        "today": today,
        "nav_departments": _nav_departments_enriched(today),
        "meetings": meetings,
        "tasks": tasks,
    }
    return render(request, "crm/calendar.html", context)


@login_required
def mining_intel(request):
    today = timezone.localdate()
    context = {
        "nav_departments": _nav_departments_enriched(today),
    }
    return render(request, "crm/mining_intel.html", context)

@login_required
def calendar_view(request):
    today = timezone.localdate()
    context = {
        "today": today,
        "nav_departments": _nav_departments_enriched(today),
        "departments": Department.objects.all().order_by("name"),
    }
    return render(request, "crm/calendar.html", context)


@login_required
def events_feed(request):
    """
    FullCalendar calls this with ?start=...&end=...
    Return events as JSON.
    """
    start = request.GET.get("start")
    end = request.GET.get("end")
    if not start or not end:
        return HttpResponseBadRequest("Missing start/end")

    start_dt = parse_datetime(start)
    end_dt = parse_datetime(end)
    if not start_dt or not end_dt:
        return HttpResponseBadRequest("Bad datetime format")

    qs = Event.objects.filter(start__lt=end_dt, start__gte=start_dt).select_related("department")

    events = []
    for e in qs:
        events.append({
            "id": e.id,
            "title": e.title,
            "start": e.start.isoformat(),
            "end": e.end.isoformat() if e.end else None,
            "allDay": e.all_day,
            "extendedProps": {
                "department": e.department.name if e.department else "",
                "department_id": e.department.id if e.department else None,
                "description": e.description,
                "location": e.location,
                "event_type": e.event_type,
            }
        })

    return JsonResponse(events, safe=False)


@login_required
@require_http_methods(["POST"])
def event_create(request):
    """
    Create event from JSON body.
    """
    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        return HttpResponseBadRequest("Invalid JSON")

    title = (data.get("title") or "").strip()
    start = parse_datetime(data.get("start") or "")
    end = parse_datetime(data.get("end") or "") if data.get("end") else None
    all_day = bool(data.get("all_day", False))
    dept_id = data.get("department_id")
    description = data.get("description", "")
    location = data.get("location", "")
    event_type = data.get("event_type", "meeting")

    if not title or not start:
        return HttpResponseBadRequest("title and start required")

    dept = Department.objects.filter(id=dept_id).first() if dept_id else None

    ev = Event.objects.create(
        title=title,
        start=start,
        end=end,
        all_day=all_day,
        department=dept,
        description=description,
        location=location,
        event_type=event_type,
    )

    return JsonResponse({"ok": True, "id": ev.id})


@login_required
@require_http_methods(["POST"])
def event_update(request, event_id):
    """
    Update event fields (drag/drop + modal edit)
    """
    ev = get_object_or_404(Event, id=event_id)

    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        return HttpResponseBadRequest("Invalid JSON")

    if "title" in data:
        ev.title = (data["title"] or "").strip()

    if "start" in data:
        s = parse_datetime(data["start"])
        if not s:
            return HttpResponseBadRequest("Bad start datetime")
        ev.start = s

    if "end" in data:
        if data["end"]:
            e = parse_datetime(data["end"])
            if not e:
                return HttpResponseBadRequest("Bad end datetime")
            ev.end = e
        else:
            ev.end = None

    if "all_day" in data:
        ev.all_day = bool(data["all_day"])

    if "department_id" in data:
        dept_id = data["department_id"]
        ev.department = Department.objects.filter(id=dept_id).first() if dept_id else None

    if "description" in data:
        ev.description = data["description"] or ""

    if "location" in data:
        ev.location = data["location"] or ""

    if "event_type" in data:
        ev.event_type = data["event_type"] or "meeting"

    ev.save()
    return JsonResponse({"ok": True})


@login_required
@require_http_methods(["POST"])
def event_delete(request, event_id):
    ev = get_object_or_404(Event, id=event_id)
    ev.delete()
    return JsonResponse({"ok": True})
