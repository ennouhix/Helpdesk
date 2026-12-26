# Audit & refonte professionnelle ITSM — Rapport complet

> Branche Git : `refonte/itsm-professionnelle` (baseline `68867e3`)  
> Périmètre : backend Django/DRF, frontend React/TypeScript/Tailwind, design system, tests de non-régression.  
> Contrainte respectée : aucune réinitialisation de base, aucune suppression de données, aucune route ou sélecteur E2E supprimé.

---

## 1. Méthode

1. **Audit** exhaustif du backend (modèles, vues, serializers, services, permissions, tâches Celery, reporting) et du frontend (pages, hooks, composants, routes, styles, tests E2E).
2. **Plan** priorisé : corrections fonctionnelles/sécurité/données d'abord, puis refonte du design system, puis refonte des pages cœur, puis optimisation et tests.
3. **Exécution** par lots vérifiés : chaque lot backend est compilé dans l'image et validé par `pytest` ; le frontend est validé par `tsc` + `vite build` + Playwright.
4. **Non-régression** : 43 tests API (31 historiques + 12 nouveaux tests de régression) et 7 parcours E2E Playwright.

---

## 2. Constats d'audit et corrections

### 2.1 Critique

| # | Constat | Correction | Preuve |
|---|---------|------------|--------|
| C1 | Affichage du temps SLA restant en **temps calendaire** au lieu du temps ouvré (calendriers, jours fériés, heures ouvrées ignorés) ; valeur figée incohérente en pause. | `sla_state()` calcule le restant en temps ouvré via `business_seconds_between`, négatif si dépassé, figé pendant la pause ; `sweep_sla` calcule le seuil d'alerte (`warn_percent`) en temps ouvré et cible le responsable d'équipe. | `backend/apps/sla/services.py`, `tasks.py`, tests `test_regressions.py` |
| C2 | **Contournement RBAC / IDOR** sur l'annuaire utilisateurs : `UserViewSet` exposait téléphone, MFA, permissions et équipes à tout compte authentifié. | Annuaire accessible avec `UserLightSerializer` (id, nom, email, rôle) pour les non-privilégiés ; actions `agents`/`requesters` protégées ; `is_agent` faux pour `requester`/`auditor`. | `backend/apps/accounts/views.py`, `serializers.py`, `models.py` |
| C3 | **Élévation de privilèges** dans le workflow de changement : n'importe quel `approver_ids` actif pouvait être désigné (y compris un demandeur), auto-approbation possible, double décision possible. | Validation des approbateurs (rôle `change.approve`/`change.manage`), rejet du demandeur et auto-approbation, contrôle que la décision précédente est encore `pending`, `decision` validée, liste `approver_ids` typée. | `backend/apps/changes/views.py`, test `test_change_approval_guards` |
| C4 | **Upload non validé** : extension/taille/signature des pièces jointes non contrôlées côté serveur (XSS stocké / fichiers dangereux). | Validation extension, taille et signature binaire (magic bytes) dans `TicketViewSet` (pièces jointes et commentaires), messages d'erreur 400 explicites. | `backend/apps/tickets/views.py`, test dédié |
| C5 | **Export/Reporting** : filtres de dates non validés (500 sur date invalide), `period` non contrôlé, filtre `agent` absent, agrégats en N+1. | `_parse_filters` valide dates ISO/`AAAA-MM-JJ` (400), `period`, IDs ; filtre `agent` ; `compute_dashboard` agrège en SQL sans N+1 ; `period=all` borné à 366 jours réels ; `by_agent`/`team_workload`/`sla_by_priority` recalculés. | `backend/apps/reports/views.py`, tests reporting |
| C6 | **Fuite de notes internes / pièces jointes internes** vers le demandeur dans le détail ticket. | Sérialisation filtrée par rôle : notes internes et pièces jointes internes masquées pour le demandeur ; `get_queryset` restreint au demandeur pour ses seuls tickets. | `backend/apps/tickets/serializers.py`, `views.py` |

### 2.2 Important

| # | Constat | Correction |
|---|---------|------------|
| I1 | `create_ticket` ne validait pas la cohérence catégorie/sous-catégorie ; tags non normalisés (doublons, espaces, casse) ; warning SLA non cohérent. | `normalize_tags()`, contrôle sous-catégorie, validations dans create/update, audits avec IP. |
| I2 | `assign()` ne permettait pas de désaffecter proprement et acceptait demandeur/auditeur comme agent ; `pick_agent()` chargeait tout en Python. | Sentinelles `UNSET`, `assignee=None` désaffectation, refus demandeur/auditeur, `Count` SQL pour la charge. |
| I3 | **Fusion de tickets** : double fusion possible, audits sans IP, commentaires/pièces jointes non déplacés de façon fiable. | Anti-double fusion, transaction atomique, transfert commentaires/pièces jointes/relations, audit IP. |
| I4 | **Réouverture** : SLA non repris correctement après résolution/réouverture, historique incomplet. | `transition(..., ip)` gère pause/reprise SLA, `reopen` journalisé, refetch détail complet. |
| I5 | **Publication KB d'un problème** créait un doublon à chaque appel. | Publication idempotente : mise à jour de l'article existant lié, statut 201 à la création / 200 à la mise à jour. |
| I6 | Notifications email : erreurs avalées silencieusement (`fail_silently=True`), retour du nombre d'envois erroné. | `fail_silently=False`, logs d'échec, retour du nombre réel d'emails envoyés. |
| I7 | Cache Django non configuré malgré Redis disponible. | `CACHES` Redis (base 1, isolée du broker Celery) avec repli mémoire locale en tests/développement ; vérifié par `cache.set/get`. |
| I8 | Dépendance `redis` incompatible avec `celery==5.4.0` bloquant worker/beat. | `redis==6.2.0` dans `requirements.txt`. |
| I9 | Listes de tickets : N+1 sur demandeur/agent/équipe/catégorie + compteurs absents. | `select_related`/`prefetch_related` complets, annotations `attachment_count`/`comment_count`, détail refetché via `_fetch_detail`. |
| I10 | Pages admin (`Users`, `Agents`, `Teams`) : charge et compteurs calculés en Python. | Annotations `_open_count`, `_in_progress_count`, `_pending_count`, `_resolved_count`, `open_tickets_count`. |

### 2.3 Amélioration (UI/UX & design system)

| # | Constat | Correction |
|---|---------|------------|
| A1 | UI générique (accent indigo, cartes uniformes, faible hiérarchie visuelle). | Nouveau design system **« Atelier »** : palette pétrole/teal (`brand`), sidebar `ink` sombre, canvas chaud `#f4f4ef`, ombres `xs/card/pop`, typographie Inter + tracking serré, composants raffinés. |
| A2 | Dashboard : filtres limités (pas de filtre agent), période peu lisible, graphiques monochromes. | Filtres période segmentés (7j/30j/90j/365j/tout), Équipe, **Agent**, Priorité, Catégorie + reset ; 8 KPI en 2 rangées ; palette graphique cohérente ; barres de progression SLA par priorité. |
| A3 | Fiche ticket dense, peu orientée traitement rapide. | En-tête ticket (n°, badges, titre, actions), bandeau SLA 3 colonnes avec temps ouvré restant et pause, conversation/notes internes, composer repensé, colonne infos/pièces jointes/IA/historique. |
| A4 | Liste tickets sans filtres rapides ni vues lisibles. | Chips de statut rapides (Tous/Actifs/Nouveaux/En cours/En attente/Résolus/Fermés) + bascule SLA dépassé, filtres avancés, vues tableau (min-width maîtrisée) et liste. |
| A5 | Login et portail sans identité visuelle. | Login split-screen éditorial, portail et assistant IA harmonisés ; tous les libellés/placeholders E2E conservés. |
| A6 | Rapports sans filtre agent, couleurs hors palette. | Filtre Agent ajouté, palette alignée sur `#1f7d78`. |

---

## 3. Architecture conservée

Aucune technologie ajoutée ni remplacée :

- **Backend** : Django 5.0.14, DRF 3.15, SimpleJWT, drf-spectacular, PostgreSQL 16, Redis, Celery worker + beat.
- **Frontend** : React 18, TypeScript, Vite 5, Tailwind 3, TanStack Query 5, React Router 6, Recharts, lucide-react, Playwright.
- **Services Docker Compose** : `db`, `redis`, `backend`, `worker`, `beat`, `frontend`, inchangés.
- **Base réelle conservée** : 12 utilisateurs actifs, 4 équipes, 29 tickets, 19 catégories, 5 politiques SLA, 104 notifications, 8 articles, 14 actifs, 96 logs d'audit (aucun reset).

---

## 4. Design system « Atelier »

| Élément | Valeur |
|---|---|
| Primaire `brand` | `#1f7d78` (`brand-600`), `brand-700 #1a6562`, échelle 50→950 |
| Sidebar `ink` | `#0d1f1e` |
| Canvas | `#f4f4ef`, surfaces `paper` blanches, mode sombre `zinc` |
| Sémantique | rouge = critique/retard, ambre = attente/pause, émeraude = résolu/conforme, bleu = en cours, violet = secondaire |
| Typographie | Inter (fallback système), titres 20–22 px tracking serré, corps 13–14 px, mono pour numéros/SLA |
| Rayons / ombres | Cartes `rounded-2xl`, contrôles `rounded-lg/xl`, ombres `xs`, `card`, `pop` |
| Composants (`ui.tsx`) | `Badge`, `StatusBadge` (point coloré), `PriorityBadge`, `TypeBadge`, `Avatar`, `PageHeader`, `EmptyState`, `ErrorState`, `Modal`, `Field`, `Tabs`, `Pagination`, `Skeleton`, `StatCard`, `ProgressBar`, `LoadingBlock` |
| Classes utilitaires (`index.css`) | `.card`, `.card-flat`, `.surface-muted`, `.eyebrow`, `.input`, `.label`, `.btn*`, `.btn-sm`, `.table-base`, `.link`, `.kbd`, `.chip`, `.skeleton`, `.stat-value` |

---

## 5. Résultats des tests

### 5.1 Tests API (pytest, PostgreSQL)

```
docker compose exec -T backend pytest
43 passed, 7 warnings in 59.84s
```

- 31 tests historiques (auth, RBAC, tickets, SLA, problèmes, changements, KB, actifs, IA, exports).
- 12 tests de régression (`backend/tests/test_regressions.py`) : audit/IP, validations update, assign/unassign, annuaire, résolution en pause, SLA ouvré/pause, sweep, dashboard filtres/dates/period all/export, signature upload, auditeur non-agent, publication problème idempotente, garde-fous approbation changement.

### 5.2 Tests E2E Playwright (frontend déployé)

```
cd frontend && E2E_BASE_URL=http://localhost:8088 npm run e2e
7 passed (16.8s)
```

1. Connexion agent et tableau de bord.
2. Création d'un ticket puis prise en charge.
3. Portail demandeur : accès limité et assistant IA.
4. Filtres dashboard (période, équipe, agent, priorité).
5. Administration : utilisateurs, SLA et audit accessibles aux profils autorisés.
6. Auditeur en lecture seule : pas de création ni de prise en charge.
7. Responsive mobile : navigation et absence de débordement horizontal.

### 5.3 Vérifications API manuelles

- Dashboard filtré par agent : `GET /api/v1/reports/dashboard/?period=30d&agent=<id>` → KPI et `by_agent` cohérents.
- Annuaire en demandeur : `GET /api/v1/users/` → 12 entrées, champs limités à `email, id, name, role`.
- Cache Redis : `cache.set('refonte:check','ok')` / `cache.get` → `ok`.

---

## 6. Déploiement & notes techniques

- Environnement hors-ligne (Docker Hub injoignable) : builds via images dérivées locales.
  - Backend : `/tmp/opencode/Dockerfile.overlay` (`FROM helpdesk-backend:latest` + `COPY . /app`), build taguant `helpdesk-backend`, `helpdesk-worker`, `helpdesk-beat`, puis `docker compose up -d --force-recreate backend worker beat`.
  - Frontend : build Vite local (`npm run build`), image dérivée `FROM helpdesk-frontend:latest` + copie de `frontend/dist` dans `/usr/share/nginx/html`, puis `docker compose up -d --force-recreate frontend`.
- `backend`, `worker`, `beat` n'ont pas de bind-mount : toute modification Python exige une reconstruction d'image.
- En environnement connecté, `docker compose up -d --build` reste la procédure nominale.

### URLs

- Application : http://localhost:8088
- API / Swagger : http://localhost:8000/api/docs/
- Healthcheck : http://localhost:8000/api/v1/health/

---

## 7. Points de vigilance restants (non bloquants)

- `ArticleFeedback` : agrégat d'utilité perfectible si volumétrie importante (N+1 potentiel sur les listes d'articles).
- `ChangeRequest` : la notation « standard » auto-approuvée est conservée (règle métier existante) ; les changements normaux passent par le circuit d'approbation durci.
- Les tests E2E créent des tickets réels dans la base de démonstration (comportement attendu, pas de reset).
- Pensez à configurer SMTP en production (`EMAIL_BACKEND`) et à restreindre `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`.


---

## 8. Lot 0 & Lot 1 — recherche globale, préférences, workflow ITIL & incidents majeurs

### 8.1 Lot 0 (quick wins)

| # | Élément | Implémentation | Preuve |
|---|---------|----------------|--------|
| L0.1 | Pagination déterministe | `TicketViewSet` et `AgentProfileViewSet` ordonnés explicitement (`-created_at`, `user__email`). | Plus d'`UnorderedObjectListWarning`. |
| L0.2 | Sidebar rétractable | Repli desktop persistant (`localStorage`), icônes seules, infobulles, bouton `PanelLeftClose/PanelLeftOpen`. | `frontend/src/components/Layout.tsx` |
| L0.3 | Recherche globale | `GET /api/v1/search/?q=` multi-modules (tickets, problèmes, changements, KB, actifs) filtré par permissions et par demandeur ; palette de résultats dans le header. | `backend/apps/core/views.py`, `Layout.tsx`, test `test_global_search_respects_permissions`. |
| L0.4 | Préférences de notification | Modèle `NotificationPreference` (`email_enabled`, `in_app_enabled`, `muted_kinds`), API `GET/PATCH /api/v1/notifications/preferences/`, onglet Paramètres ; respect des préférences dans `notify()`. | migration `notifications/0002`, `Settings.tsx`, test `test_notification_preferences`. |
| L0.5 | Dashboard département & KPI | Filtre `department` (API + UI), ajout `backlog`, `fcr_count`, `fcr_rate` dans les KPI (FCR = résolu en moins de 24 h sans réouverture), libellés MTTA/MTTR. | `reports/views.py`, `Dashboard.tsx`, test `test_dashboard_department_filter`. |

### 8.2 Lot 1 (workflow tickets & incidents)

| # | Élément | Implémentation | Preuve |
|---|---------|----------------|--------|
| L1.1 | Workflow 7 étapes | Statuts `qualification` et `assigned` ajoutés ; transitions étendues ; migration compatible des tickets `open` affectés vers `assigned` (aucune donnée supprimée). | migration `tickets/0002`, `services.VALID_TRANSITIONS`, `test_workflow_qualification_then_assign`. |
| L1.2 | Qualification | Action `POST /tickets/{id}/qualify/` : passage en Qualification + catégorisation/priorité/urgence/impact/équipe/agent. | `TicketViewSet.qualify` |
| L1.3 | Criticité & incident majeur | Champ `criticality`, booléen `is_major`; badge « Incident majeur » et chip de filtre dans la liste. | modèles/serializers/frontend |
| L1.4 | Escalade automatique | Incident critique → `is_major=True`, criticité critique, notification encadrement + responsables d'équipe, journalisation ; idempotente. Action manuelle `POST /tickets/{id}/escalate/`; le sweep SLA escalade aussi les tickets en dépassement. | `services.escalate_ticket`, `sla/tasks.py`, `test_critical_incident_auto_escalates`. |
| L1.5 | Transfert | Action `POST /tickets/{id}/transfer/` (agent cible + note interne), historique, notification ancien/nouveau technicien. | `services.transfer_ticket`, `test_transfer_ticket_between_agents`. |
| L1.6 | Sécurité transitions | Un demandeur ne peut plus déclencher de transition arbitraire (seule la réouverture de son ticket reste permise). | `TicketViewSet.transition` |

### 8.3 Vérifications

- Backend : `pytest` → 49 tests passés (43 existants + 6 nouveaux tests `tests/test_lot01.py`).
- Frontend : `tsc --noEmit` + `npm run build` OK.
- E2E : 7/7 parcours Playwright passés.
- Migrations appliquées sur la base existante ; données conservées (34 tickets présents après migration).

---

## 9. Lot 2 — Catalogue de services & formulaires dynamiques

### 9.1 Modèle & API

| # | Élément | Implémentation | Preuve |
|---|---------|----------------|--------|
| L2.1 | Catalogue | App `catalog` : `ServiceCategory`, `Service` (slug auto, visibilité portail/interne, approbation requise, équipe/catégorie/priorité par défaut, délai indicatif) et `ServiceField` (7 types de champs). API CRUD `/api/v1/catalog/categories/` et `/api/v1/catalog/services/` (filtres catégorie/actif/public/approbation, recherche). | `backend/apps/catalog/`, migrations `catalog/0001`, `test_catalog_crud_and_permissions`. |
| L2.2 | Permissions | `catalog.view` (tous rôles, catalogue filtré : public pour les demandeurs, actifs pour les agents), `catalog.manage` (admin, ITSM admin, manager support) et `service.approve` (mêmes rôles). | `apps/core/permissions.py` |
| L2.3 | Ticket / service | Tickets étendus : `service`, `service_data` (JSON), `approval_status` (none/pending/approved/rejected), `approval_note`, `approved_by`, `approved_at` ; type forcé en `request` lors d'une demande de service ; priorité/équipe/catégorie par défaut héritées du service. | migration `tickets/0003_service_request_fields`. |
| L2.4 | Validation formulaire | Validation serveur `validate_service_data` : champs obligatoires, types (nombre, email, date, liste, case à cocher), taille max ; les clés inconnues sont ignorées ; erreurs 400 détaillées. | `apps/catalog/services.py`, `test_service_request_requires_approval_flow`. |
| L2.5 | Workflow d'approbation | Demande sur service avec validation → `approval_status=pending`, notifications approbateurs + demandeur, historique. Actions `POST /tickets/{id}/approve/` (note optionnelle) et `/reject/` (motif obligatoire, clôture le ticket). Transitions bloquées vers prise en charge/résolution tant que l'approbation est en attente. Notifications et audit à chaque décision. | `apps/tickets/services.py`, `TicketViewSet.approve/reject`, `test_service_request_rejection_and_automatic_service`. |
| L2.6 | Filtres & notifications | Filtres tickets `approval_status`, `service`, `pending_approval` ; type de notification `approval`. | `tickets/filters.py`, `notifications/0003_alter_notification_kind`. |

### 9.2 Frontend

- **Administration — `/catalogue`** : gestion des catégories et services (CRUD, ordre, activation, visibilité portail, approbation requise, équipe/catégorie/priorité par défaut, éditeur de champs dynamiques avec clé technique, type, options, obligatoire, placeholder, aide), accessible via la barre latérale.
- **Portail** : section « Catalogue de services » groupée par catégorie ; ouverture du formulaire dynamique du service (instructions, délai indicatif, mention de validation) et envoi de la demande directement.
- **Nouveau ticket** : sélection d'un service du catalogue pour les demandes, héritant du formulaire dédié ; sélection réservée aux utilisateurs autorisés.
- **Détail ticket** : badge d'approbation, encart « Service demandé » avec les réponses au formulaire, note/valideur, boutons Approuver / Refuser (modales avec note/motif) pour les profils disposant de `service.approve`, actions d'historique ajoutées.
- **Liste des tickets** : badge « À approuver » sur les demandes en attente.
- **Paramètres** : nouvelle catégorie de notifications « Approbations & demandes de service ».

### 9.3 Vérifications

- Backend : `pytest` → **53 tests passés** (49 existants + 4 nouveaux `tests/test_lot2.py`).
- Frontend : `tsc --noEmit` + `npm run build` OK.
- E2E : **8/8** parcours Playwright passés (nouveau parcours catalogue : création catégorie/service avec champ dynamique, puis demande depuis le portail).
- Migrations appliquées sur la base existante ; aucune donnée supprimée.

---

## 10. Lot 3 — Parc informatique & CMDB (dépendances, impact, cycle de vie, alertes)

### 10.1 Modèle & API

| # | Élément | Implémentation | Preuve |
|---|---------|----------------|--------|
| L3.1 | Modèle CMDB | `Asset` enrichi : `criticality` (faible/normale/haute/critique), `vendor`, `retired_at`. Nouveau `AssetRelation` orienté (`depends_on`, `runs_on`, `hosted_on`, `connects_to`, `backed_up_by`) : unicité source+cible+type, contrainte anti auto-référence, index. | migration `assets/0002_asset_cmdb_fields`, `apps/assets/models.py`. |
| L3.2 | API relations & cycle de vie | `GET/POST /api/v1/assets/{id}/relations/`, `DELETE /api/v1/assets/{id}/relations/{rid}/` (contrôle de doublon, auto-référence, **détection de cycles**), `POST /api/v1/assets/{id}/status/` (règles : `in_use` exige une affectation, `retired`/`lost` refusés si tickets ouverts, désaffectation automatique en stock/retrait/perte), `POST /assign/` refusé sur actif retiré/perdu. Historique sur les deux actifs + audit. `status` non modifiable par PATCH direct. | `apps/assets/views.py`, `apps/assets/services.py`. |
| L3.3 | Analyse d'impact | `GET /api/v1/assets/{id}/impact/` : parcours transitif inverse (profondeur max 6) des actifs dépendants, chemin de dépendance, tickets ouverts (hors résolu/fermé) des actifs du périmètre. | `compute_impact`, test `test_asset_cmdb_relations_cycles_impact_and_audit`. |
| L3.4 | Filtres & permissions | Filtres `criticality`, `license_expiring`, `warranty_expiring`, `has_open_tickets`, `location` ; recherche étendue au fournisseur ; annotations SQL `ticket_count`, `open_ticket_count`, `relation_count` (sans N+1). Relations/cycle de vie réservés à `asset.manage`, consultation à `asset.view`. | `AssetViewSet.get_queryset`, tests de permissions. |
| L3.5 | Alertes d'échéance | Tâche Celery beat quotidienne `assets.tasks.notify_asset_expirations` : licences et garanties expirées ou expirant sous 30 jours (hors actifs retirés/perdus), notification `kind="asset"` aux rôles admin/ITSM admin/manager support, déduplication par clé de cache 30 jours. | `apps/assets/tasks.py`, `config/settings.py`, migration `notifications/0004`, test `test_asset_expiry_alerts_deduplicated`. |

### 10.2 Frontend

- **Parc informatique (`/actifs`)** : 5 KPI (dont licences et garanties < 30 j), filtres type / état / criticité / échéance, colonne criticité et compteur de dépendances, badges d'alerte garantie et licence.
- **Fiche actif** : informations complètes (fournisseur, criticité, retrait), panneau **Cycle de vie** (maintenance, retrait, perte, remise en stock/service) avec modale de confirmation et note, panneau **Dépendances CMDB** (liste entrante/sortante, ajout/suppression de relation), bouton **Analyser l'impact** (actifs dépendants, profondeur, chemin, tickets ouverts liés), liste des tickets ouverts liés, historique enrichi (changements d'état, relations).
- **Paramètres** : catégorie de notification « Parc informatique (échéances & garanties) ».
- **Seed de démonstration** : criticité/fournisseur et dépendances CMDB d'exemple (datacenter).

### 10.3 Vérifications

- Backend : `pytest` → **56 tests passés** (53 existants + 3 nouveaux `tests/test_lot3.py`).
- Frontend : `tsc --noEmit` + `npm run build` OK.
- E2E : **9/9** parcours Playwright passés (nouveau parcours parc : création de deux actifs, relation CMDB, analyse d'impact, mise en maintenance).
- Migrations appliquées sur la base existante ; aucune donnée supprimée.

---

## 11. Lot 4 — Email entrant : création de tickets et réponses par email

### 11.1 Modèle & API

| # | Élément | Implémentation | Preuve |
|---|---------|----------------|--------|
| L4.1 | Configuration de la boîte | `InboundEmailConfig` (singleton) : adresse de réception (ex. `support@helpdesk.com`), serveur IMAP (hôte, port, utilisateur, mot de passe, SSL/TLS, dossier), relève activée, domaines expéditeurs autorisés, jeton webhook. Initialisée depuis `INBOUND_EMAIL_*` puis modifiable sans redéploiement. | migration `tickets/0004_inbound_email`, `apps/tickets/models.py`. |
| L4.2 | Journal & déduplication | `InboundEmail` : `message_id` unique, expéditeur, destinataire, objet, action (`ticket_created`, `comment_added`, `ignored`, `failed`), détail, ticket lié. Aucun email n'est traité deux fois. | `InboundEmail.objects.create` + contrainte unique, test de doublon webhook. |
| L4.3 | Création de ticket | `POST /api/v1/inbound/email/` (JSON, formulaire type Mailgun ou brut `message/rfc822`, jeton `X-Inbound-Token` / `?token=`) ou relève IMAP. Nouvel expéditeur → compte demandeur créé (mot de passe inutilisable) ; ticket `source=email` avec titre, description, SLA, pièces jointes contrôlées (extension + taille), historique `email_received`, audit `ticket.created_from_email`, email de confirmation avec `[TK-…]` dans l'objet. | `apps/tickets/inbound_email.py`, `apps/tickets/tasks.py`, `InboundEmailWebhookView`. |
| L4.4 | Réponses & réouverture | Un email dont l'objet (ou le corps) contient `[TK-…]` ajoute un commentaire public si l'expéditeur est le demandeur ou un agent autorisé ; réponse d'un demandeur sur un ticket résolu/fermé → réouverture (`open`, compteur `reopened_count`). Les citations `>` sont retirées. | `ingest_email`, tests `test_inbound_email_raw_mime_attachments_and_resolution_reopen`. |
| L4.5 | Garde-fous | Anti-boucle (adresse du helpdesk et `DEFAULT_FROM_EMAIL`), messages automatiques (`Auto-Submitted`, `Precedence: bulk/list`, `X-Autoreply`, `List-Id`, objets « absence du bureau »), filtre de domaines autorisés, rejet des expéditeurs inconnus sur un ticket existant, pièces jointes non autorisées ignorées, jeton webhook obligatoire. | Tests d'ignorés et de permissions. |
| L4.6 | Relève IMAP (Celery beat) | `apps.tickets.tasks.poll_inbound_email` chaque minute (60 s) : connexion IMAP/SSL, `UNSEEN`, traitement, marquage `\Seen`, `last_polled_at`/`last_error` ; `POST /api/v1/inbound/config/test/` teste la connexion. | `config/settings.py` (`CELERY_BEAT_SCHEDULE`), test `test_poll_inbound_email_imap_task`. |
| L4.7 | Administration | `GET/PATCH /api/v1/inbound/config/` (`settings.manage`), `GET /api/v1/inbound/emails/` (50 derniers), régénération du jeton, audit `inbound_email.config_updated`. | `InboundEmailConfigView`, `InboundEmailListView`. |

### 11.2 Frontend

- **Paramètres > Email entrant** (visible avec `settings.manage`) : adresse de réception et état de la relève IMAP (dernière relève, dernière erreur), bouton **Tester la connexion IMAP**, URL et jeton du webhook avec copie et régénération, formulaire complet de la boîte (adresse, domaines autorisés, IMAP hôte/port/dossier/SSL, utilisateur, mot de passe non réaffiché, relève automatique), journal des 50 derniers emails entrants avec action, ticket cliquable et détail.
- **Sources de tickets** : les tickets créés par email apparaissent dans la liste et le détail avec `source=email` et l'historique `email_received`.

### 11.3 Vérifications

- Backend : `pytest` → **60 tests passés** (56 précédents + 4 nouveaux `tests/test_lot4.py` : webhook + réponses + déduplication + création de demandeur, MIME brut + pièces jointes + réouverture, validation configuration/domaines/test IMAP/permissions, relève IMAP Celery simulée).
- Frontend : `tsc --noEmit` + `npm run build` OK.
- E2E : **10/10** parcours Playwright passés (nouveau parcours email entrant : envoi webhook → ticket créé → journal dans Paramètres → ouverture du ticket).
- Docker : images backend/worker/beat/frontend reconstruites, migrations `tickets/0004_inbound_email` appliquées sur la base existante, health 200, aucune donnée supprimée.
- Documentation : `.env.example`, `docker-compose.yml` (variables `INBOUND_EMAIL_*`), `README.md`, `docs/MODELE_DONNEES.md`, `docs/ARCHITECTURE.md`.
