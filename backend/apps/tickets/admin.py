from django.contrib import admin

from apps.tickets.models import (
    CSAT,
    Category,
    Ticket,
    TicketAttachment,
    TicketComment,
    TicketHistory,
    TicketRelation,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "default_team")
    search_fields = ("name",)


class CommentInline(admin.TabularInline):
    model = TicketComment
    extra = 0


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("number", "title", "type", "priority", "status", "assignee", "team", "created_at")
    list_filter = ("type", "priority", "status", "team")
    search_fields = ("number", "title", "description")
    inlines = [CommentInline]


admin.site.register(TicketAttachment)
admin.site.register(TicketHistory)
admin.site.register(TicketRelation)
admin.site.register(CSAT)
