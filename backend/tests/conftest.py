import pytest
from rest_framework.test import APIClient

from apps.accounts.models import AgentProfile, Department, Team, TeamMembership, User
from apps.sla.models import Calendar, SLAPolicy
from apps.tickets.models import Category

PASSWORD = "Test@2026!pass"


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def department(db):
    return Department.objects.create(name="Finance")


@pytest.fixture
def team(db, department):
    team = Team.objects.create(name="Support N1", email="n1@test.local")
    return team


@pytest.fixture
def category(db, team):
    return Category.objects.create(name="Réseau", default_team=team)


@pytest.fixture
def subcategory(db, category):
    return Category.objects.create(name="VPN", parent=category, default_team=category.default_team)


@pytest.fixture
def calendar(db):
    return Calendar.objects.create(name="Standard", working_days=[0, 1, 2, 3, 4], start_time="09:00", end_time="18:00", is_default=True)


@pytest.fixture
def sla_policies(db, calendar, category):
    SLAPolicy.objects.create(name="Normale", priority="normal", response_minutes=60, resolution_minutes=480, pause_statuses=["pending"], calendar=calendar)
    SLAPolicy.objects.create(name="Critique", priority="critical", response_minutes=15, resolution_minutes=120, pause_statuses=["pending"], calendar=calendar)
    SLAPolicy.objects.create(name="Réseau Haute", priority="high", category=category, response_minutes=20, resolution_minutes=180, pause_statuses=["pending"], calendar=calendar)
    SLAPolicy.objects.create(name="Haute", priority="high", response_minutes=30, resolution_minutes=240, pause_statuses=["pending"], calendar=calendar)


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(email="admin@test.local", password=PASSWORD, first_name="Admin", last_name="Test", role="admin", is_staff=True, is_superuser=True)


@pytest.fixture
def manager_user(db, department):
    return User.objects.create_user(email="manager@test.local", password=PASSWORD, first_name="Manager", last_name="Test", role="support_manager", department=department)


@pytest.fixture
def agent_user(db, team, department):
    user = User.objects.create_user(email="agent@test.local", password=PASSWORD, first_name="Agent", last_name="N1", role="agent_l1", department=department)
    TeamMembership.objects.create(team=team, user=user, is_lead=True)
    AgentProfile.objects.create(user=user, level="N1", availability="available", max_open_tickets=10)
    return user


@pytest.fixture
def agent2_user(db, team, department):
    user = User.objects.create_user(email="agent2@test.local", password=PASSWORD, first_name="Agent2", last_name="N1", role="agent_l1", department=department)
    TeamMembership.objects.create(team=team, user=user)
    AgentProfile.objects.create(user=user, level="N1", availability="available", max_open_tickets=10)
    return user


@pytest.fixture
def requester_user(db, department):
    return User.objects.create_user(email="requester@test.local", password=PASSWORD, first_name="Req", last_name="Test", role="requester", department=department)


@pytest.fixture
def requester2_user(db, department):
    return User.objects.create_user(email="requester2@test.local", password=PASSWORD, first_name="Req2", last_name="Test", role="requester", department=department)


@pytest.fixture
def auditor_user(db):
    return User.objects.create_user(email="auditor@test.local", password=PASSWORD, first_name="Aud", last_name="Test", role="auditor")


def auth_client(user, password=PASSWORD):
    client = APIClient()
    resp = client.post("/api/v1/auth/login/", {"email": user.email, "password": password}, format="json")
    assert resp.status_code == 200, resp.data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
    return client


@pytest.fixture
def admin_client(admin_user):
    return auth_client(admin_user)


@pytest.fixture
def agent_client(agent_user):
    return auth_client(agent_user)


@pytest.fixture
def requester_client(requester_user):
    return auth_client(requester_user)


@pytest.fixture
def auditor_client(auditor_user):
    return auth_client(auditor_user)
