# 3. Architecture technique

## 3.1 Vue d'ensemble
```
Navigateur ──HTTPS──> Nginx ──/──> React SPA (build statique)
                       └─/api/──> Gunicorn ──> Django REST Framework
                                        ├──> PostgreSQL 16
                                        ├──> Redis (cache, file Celery)
                                        └──> Celery worker + beat (SLA, emails)
```

## 3.2 Choix et justifications
- **Django 5 + DRF** : ORM sûr (anti-injection SQL), admin, validation, écosystème mature.
- **JWT (SimpleJWT)** : auth stateless adaptée SPA + API, rotation des jetons, blacklist.
- **PostgreSQL 16** : intégrité relationnelle, index, `JSONField` natif pour métadonnées IA.
- **Redis + Celery** : tâches planifiées (détection SLA, alertes email, alertes échéances du parc, relève IMAP de la boîte email entrante) hors requête HTTP.
- **React 18 + TypeScript + Vite** : typage, build rapide, HMR.
- **Tailwind CSS + composants type Shadcn UI** (Radix-free, CVA) : design cohérent sans surcharge.
- **TanStack Query** : cache serveur, invalidation après mutation.
- **React Router 6**, **Recharts** pour les graphiques, **lucide-react** pour les icônes.
- **drf-spectacular** : OpenAPI 3 / Swagger UI sur `/api/docs/`.
- Pas de dérogation à la stack demandée : elle couvre tous les besoins.

## 3.3 Découpage backend (apps Django par domaine)
| App | Responsabilités |
|-----|-----------------|
| `accounts` | User(email), Role, Team, TeamMembership, Skill, AgentProfile, auth JWT, reset password |
| `tickets` | Category, Ticket, Comment, Attachment, History, Relation, CSAT, workflow, services, demande de service, email entrant (InboundEmailConfig, InboundEmail, webhook, relève IMAP Celery) |
| `catalog` | ServiceCategory, Service, ServiceField, formulaires dynamiques, approbation |
| `assets` | Asset (CMDB : criticité, fournisseur, cycle de vie), AssetRelation (dépendances sans cycle), AssetAssignment, AssetHistory, analyse d'impact, alertes licences/garanties (Celery beat) |
| `sla` | SLAPolicy, Calendar, Holiday, calcul des échéances, tâche de balayage |
| `problems` | Problem, KnownError, lien incidents, récurrence |
| `changes` | ChangeRequest, Approbation, tâche CAB |
| `knowledge` | Article, catégorie KB, tags, feedback |
| `assets` | Asset (matériel/logiciel), affectation, historique |
| `notifications` | Notification in-app, email Celery, préférences par utilisateur |
| `audit` | Journal d'actions (middleware + service) |
| `ai` | Moteur de suggestions (lexique + similarité TF-IDF cosinus), assistant, résumé, sentiment |
| `reports` | Agrégats dashboard, exports CSV/Excel/PDF |
| `core` | Réglages de base, permissions RBAC, pagination, mixins |

## 3.4 RBAC
`core/permissions.py` : table `ROLE_PERMISSIONS` (rôle → ensemble de codes). `RBACPermission`
lit `view.perm_map` (`action → code`) ; les méthodes d'action personnalisées déclarent
`Permission('code')`. Super Admin possède `*`. Le queryset des tickets est filtré par
`ticket.view_own` quand l'utilisateur n'a pas `ticket.view_all`.

## 3.5 Workflow de ticket
Statuts : `new → open → in_progress → pending → resolved → closed`, réouverture `resolved/closed → open`.
Transitions validées par `tickets/services.py:transition()`. Chaque transition journalise
`TicketHistory`, met à jour SLA (pause/reprise/1re réponse), envoie des notifications.

## 3.6 Moteur SLA
1. À la création : choix de la politique (priorité + catégorie la plus spécifique, sinon priorité, sinon défaut).
2. Échéance = ajout de N minutes ouvrées depuis la date de création (calendrier + jours fériés).
3. Première réponse publique d'un agent ⇒ `first_response_at`, calcul prise en charge.
4. Passage en statut d'attente autorisé ⇒ gel du compteur ; sortie ⇒ décalage des échéances.
5. Celery beat (`sweep_sla`) : marque `breached`, envoie une alerte avant échéance (80 %) et en cas de dépassement.
6. Email entrant : Celery beat (`poll_inbound_email`, chaque minute) relève les messages du dossier IMAP dédié configuré (dédupliqués par Message-ID) et les transmet à `inbound_email.ingest_email` ; le même traitement est exposé par `POST /api/v1/inbound/email/` (jeton partagé). Un email avec `[TK-…]` complète le ticket, sinon un ticket `source=email` est créé et une confirmation est envoyée au demandeur.

## 3.7 IA (assistance, jamais décision)
Moteur local sans dépendance externe : classification par mots-clés pondérés, priorité par
signaux d'urgence, similarité TF-IDF cosinus, suggestion KB, extraction de phrases pour le résumé,
lexique de sentiment, assistant par intention + recherche KB/tickets. Architecture extensible :
`ai/services.py` expose des fonctions remplaçables par un LLM (variable `AI_PROVIDER`).

## 3.8 Sécurité
- Hash PBKDF2, validation de mot de passe Django, JWT 30 min / refresh 7 j, rotation + blacklist.
- Throttling DRF (anonyme, user, login).
- CORS restreint, en-têtes de sécurité Nginx (CSP, X-Content-Type-Options, X-Frame-Options).
- Upload : extensions whitelist, taille max 10 Mo, stockage hors webroot, téléchargement via API authentifiée.
- Validation systématique par serializers DRF ; ORM paramétré ; audit des actions sensibles.

## 3.9 Déploiement
`docker-compose.yml` : `db` (postgres:16), `redis`, `backend` (gunicorn + migrate + collectstatic),
`worker` (celery), `beat` (celery beat), `frontend` (Nginx servant le build + proxy `/api`).
