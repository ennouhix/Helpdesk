# 4. Modèle de données

## 4.1 Diagramme ERD (Mermaid)
```mermaid
erDiagram
    USER ||--o{ TICKET : "demande par"
    USER ||--o| AGENT_PROFILE : possède
    USER ||--o{ TEAM_MEMBERSHIP : appartient
    TEAM ||--o{ TEAM_MEMBERSHIP : contient
    TEAM ||--o{ TICKET : "assignée à"
    USER ||--o{ TICKET : "assigné à"
    USER }o--o{ SKILL : possède
    DEPARTMENT ||--o{ USER : regroupe

    CATEGORY ||--o{ CATEGORY : "parent de"
    CATEGORY ||--o{ TICKET : classe
    TICKET ||--o{ TICKET_COMMENT : contient
    TICKET ||--o{ TICKET_ATTACHMENT : possède
    TICKET ||--o{ TICKET_HISTORY : trace
    TICKET ||--o{ TICKET_RELATION : lie
    TICKET ||--o{ CSAT : évalué
    TICKET }o--o| PROBLEM : "rattaché à"
    TICKET }o--o| CHANGE_REQUEST : "issu de"
    SERVICE_CATEGORY ||--o{ SERVICE : regroupe
    SERVICE ||--o{ SERVICE_FIELD : definit
    SERVICE ||--o{ TICKET : "demande pour"
    TICKET }o--o{ ASSET : concerne

    SLA_POLICY ||--o{ TICKET : applique
    CALENDAR ||--o{ HOLIDAY : comporte
    CALENDAR ||--o{ SLA_POLICY : règle

    PROBLEM ||--o{ TICKET : "incidents liés"
    PROBLEM ||--o| KNOWN_ERROR : documente
    CHANGE_REQUEST ||--o{ CHANGE_APPROVAL : requiert
    USER ||--o{ CHANGE_APPROVAL : approuve

    KB_CATEGORY ||--o{ ARTICLE : classe
    USER ||--o{ ARTICLE : rédige
    ARTICLE ||--o{ ARTICLE_FEEDBACK : reçoit

    ASSET ||--o{ ASSET_ASSIGNMENT : affecté
    USER ||--o{ ASSET_ASSIGNMENT : détient
    ASSET ||--o{ ASSET_HISTORY : trace
    ASSET ||--o{ ASSET_RELATION : "source de"
    ASSET ||--o{ ASSET_RELATION : "cible de"

    USER ||--o{ NOTIFICATION : reçoit
    USER ||--o{ AUDIT_LOG : réalise
```

## 4.2 Tables principales
### accounts
- **Department** : id, name.
- **User** : id, email(unique), first_name, last_name, password, role, department(FK), phone, job_title, is_active, is_staff, mfa_enabled, last_login.
- **Team** : id, name, description, email, is_active, default_categories(M2M).
- **TeamMembership** : team, user, is_lead.
- **Skill** : id, name ; **User.skills** (M2M).
- **AgentProfile** : user(1:1), level(N1/N2/N3), availability(available/busy/away), max_open_tickets, shift_start, shift_end.

### tickets
- **Category** : id, name, parent(FK self), default_team(FK Team).
- **Ticket** : id, number(unique `TK-000001`), title, description, type, category, subcategory(FK Category), priority, urgency, impact,
  status, requester(FK User), assignee(FK User), team(FK Team), problem(FK Problem), change(FK ChangeRequest),
  created_at, updated_at, first_response_at, resolved_at, closed_at,
  sla_policy(FK), response_due_at, resolution_due_at, sla_paused_at, sla_paused_seconds,
  response_breached, resolution_breached, reopened_count, satisfaction_score, tags(JSON), source, merged_into(FK self),
  criticality(low/normal/high/critical), is_major, service(FK Service, null), service_data(JSON), approval_status(none/pending/approved/rejected),
  approval_note, approved_by(FK User, null), approved_at.
- **TicketComment** : ticket, author, body, is_internal, created_at.
- **TicketAttachment** : ticket, comment(null), uploaded_by, file, filename, content_type, size, created_at.
- **TicketHistory** : ticket, actor, action, field, old_value, new_value, created_at.
- **TicketRelation** : from_ticket, to_ticket, relation_type(duplicate/related/blocked_by/blocks).
- **CSAT** : ticket(1:1), user, score(1-5), comment, created_at.
- **Ticket.assets** : M2M Asset.
- **InboundEmailConfig** (singleton pk=1) : id, address, imap_host, imap_port, imap_user, imap_password, imap_ssl, imap_folder, polling_enabled, allowed_domains, webhook_token, last_polled_at, last_error, updated_at.
- **InboundEmail** : id, message_id(unique, déduplication), sender, sender_name, recipient, subject, ticket(FK Ticket, null), action(ticket_created/comment_added/ignored/failed), detail, created_at.

### sla
- **Calendar** : id, name, timezone, working_days(JSON), start_time, end_time, is_default.
- **Holiday** : calendar, date, name.
- **SLAPolicy** : id, name, priority(null/choice), category(null/FK), response_minutes, resolution_minutes, pause_statuses(JSON), warn_percent, calendar(FK), is_active, priority_order.

### problems
- **Problem** : id, number `PB-xxxx`, title, description, status(identified/known_error/in_progress/resolved/closed), priority,
  root_cause, workaround, permanent_fix, owner, category, created_at, updated_at.
- **KnownError** (dans Problem via champs) + publication KB (Article lié optionnel).

### changes
- **ChangeRequest** : id, number `CH-xxxx`, title, description, change_type(standard/normal/urgent), status(draft/assessment/pending_approval/approved/scheduled/in_progress/completed/failed/cancelled),
  risk_level, impact_description, rollback_plan, implementation_plan, planned_start, planned_end, actual_start, actual_end,
  requester, implementer(FK User), category, created_at, updated_at.
- **ChangeApproval** : change, approver, decision(pending/approved/rejected), comment, decided_at.
- **CABMeeting** : id, date, title, notes, changes(M2M).

### knowledge
- **KBCategory** : id, name, parent, is_public.
- **Article** : id, title, slug, summary, body, category, author, is_public, status(draft/published/archived), tags(JSON), views, helpful_count, not_helpful_count, problem(null/FK Problem), created_at, updated_at.
- **ArticleFeedback** : article, user, is_helpful, created_at (unique article+user).

### assets
- **Asset** : id, asset_tag(unique), name, asset_type(computer/printer/server/network/software/other), manufacturer, model, serial_number(unique, null), status(in_use/in_stock/maintenance/retired/lost), criticality(low/normal/high/critical), vendor, location, assigned_to(FK User, null), department(FK, null), purchase_date, warranty_end, license_key, license_seats, license_expires, notes, retired_at, created_at, updated_at.
- **AssetAssignment** : asset, user, assigned_at, unassigned_at, note.
- **AssetHistory** : asset, actor, action, note, created_at.
- **AssetRelation** : asset(source), related_asset(cible), relation_type(depends_on/runs_on/hosted_on/connects_to/backed_up_by), note, created_by, created_at (unique source+cible+type, pas d'auto-référence, pas de cycle).

### catalog
- **ServiceCategory** : id, name(unique), description, icon, order, is_active, created_at, updated_at.
- **Service** : id, name(unique), slug(unique), category(FK ServiceCategory, null), description, instructions, icon, is_active, is_public, requires_approval, default_team(FK Team, null), default_category(FK Category, null), default_priority, estimated_delivery_days, order, created_at, updated_at.
- **ServiceField** : service(FK Service), key, label, field_type(text/textarea/select/number/date/checkbox/email), required, options(JSON), placeholder, help_text, order (unique service+key).

### notifications / audit
- **Notification** : id, user, title, message, kind(info/ticket/assignment/status/comment/sla/resolution/change/problem/approval/asset), link, is_read, created_at.
- **AuditLog** : id, user, action, entity_type, entity_id, detail(JSON), ip, created_at.

## 4.3 Index
Ticket : (status), (priority), (assignee), (team), (created_at), number unique.
Notification : (user, is_read). AuditLog : (created_at), (entity_type, entity_id).

## 4.4 Numérotation
Séquences atomiques (transaction + select_for_update) : `TK-`, `PB-`, `CH-`.
