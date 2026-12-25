from django.contrib import admin

from apps.accounts.models import AgentProfile, Department, Skill, Team, TeamMembership, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "first_name", "last_name", "role", "department", "is_active")
    list_filter = ("role", "is_active", "department")
    search_fields = ("email", "first_name", "last_name")


class TeamMembershipInline(admin.TabularInline):
    model = TeamMembership
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "is_active")
    inlines = [TeamMembershipInline]


admin.site.register(Department)
admin.site.register(Skill)
admin.site.register(AgentProfile)
