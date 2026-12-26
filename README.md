# Helpdesk ITSM — plateforme de gestion de tickets ITIL 4

Application ITSM / Helpdesk professionnelle : incidents, demandes, problèmes, changements,
SLA, parc informatique, base de connaissances, notifications, IA d'assistance et reporting.
Backend Django REST + PostgreSQL + Redis/Celery, frontend React + TypeScript + Tailwind, déploiement Docker Compose.

## 1. Fonctionnalités

| Module | Contenu |
|---|---|
| Tickets | Numérotation auto `TK-000001`, 4 types, priorité/urgence/impact, criticité & incidents majeurs, workflow `Nouveau → Qualification → Ouvert → Affecté → En cours → En attente → Résolu → Fermé`, escalade/transfert, réouverture, affectation, commentaires publics / notes internes, pièces jointes contrôlées, historique complet, relations, fusion, recherche multicritère, vues tableau / liste / kanban |
| Portail | Libre-service collaborateur : déclarer un incident ou une demande, **catalogue de services** avec formulaires dynamiques, suivre ses tickets, commenter, joindre, évaluer le support (CSAT 1–5), assistant IA, articles publics |
| Catalogue de services | Catégories & services, formulaire dynamique par service (texte, liste, nombre, date, case à cocher, email), équipe/catégorie/priorité par défaut, visibilité portail ou interne, circuit de validation (approbation/refus motivé) avant traitement |
| Agents & équipes | Profils N1/N2/N3, disponibilités, charge vs capacité, compétences, équipes, responsables d'équipe, file d'attente non assignée, affectation automatique |
| SLA | Politiques par priorité / catégorie, calendriers ouvrés, jours fériés, suspension en attente, alertes avant échéance, détection des dépassements (Celery beat + bouton manuel), reporting |
| Problèmes | Analyse des causes racines, solution temporaire / définitive, association d'incidents, détection automatique des récurrences, publication d'erreurs connues en KB |
| Changements | Standard / Normal / Urgent, analyse risques & impacts, plan d'implémentation, rollback, soumission, approbations CAB, planification, exécution, compte rendu |
| Connaissances | Articles publics ou internes, brouillons, catégories, tags, recherche, compteur de vues, votes d'utilité |
| Parc IT / CMDB | Ordinateurs, imprimantes, serveurs, réseau, logiciels/licences (sièges, expiration), criticité & cycle de vie contrôlé (stock, service, maintenance, retrait, perte), dépendances CMDB sans cycle, analyse d'impact transitive (actifs + tickets ouverts), affectations, historique, alertes quotidiennes licences/garanties, lien actif ↔ tickets |
| Dashboard & BI | 12+ KPI, graphiques interactifs, filtres période/équipe/agent/priorité/catégorie/type, exports CSV, Excel et PDF |
| Email entrant | Boîte support (dossier IMAP dédié relevé chaque minute ou webhook HTTP à jeton) : chaque email reçu crée un ticket (`source=email`), les réponses contenant le numéro `[TK-…]` ajoutent un commentaire (réouverture auto si résolu/fermé), pièces jointes contrôlées, création auto du compte demandeur, anti-boucle / anti-réponse automatique / déduplication par Message-ID, confirmation email au demandeur, journal et configuration dans Paramètres > Email entrant |
| Notifications | In-app + email (Celery) : création, affectation, statut, commentaire, SLA, résolution, changement, approbation, échéances parc |
| IA | Classification et priorité suggérées, tickets similaires (TF-IDF), suggestion d'équipe, articles KB, résumé, sentiment, assistant conversationnel, détection des incidents récurrents — **toujours validés par un agent** |
| Sécurité | 8 rôles RBAC et permissions granulaires, JWT avec rotation + blacklist, MFA TOTP optionnelle, réinitialisation de mot de passe, throttling, audit trail, validation DRF, protections XSS/CSRF/injection, upload contrôlé |

## 2. Architecture

```
Navigateur ──> Nginx (frontend) ──/──> React SPA (build Vite)
                        └──/api/──> Gunicorn ──> Django REST Framework
                                             ├── PostgreSQL 16
                                             ├── Redis (broker + cache)
                                             └── Celery worker + beat (emails, SLA)
```
Détails : [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Modèle de données / ERD : [docs/MODELE_DONNEES.md](docs/MODELE_DONNEES.md).

## 3. Démarrage rapide — Docker Compose

```bash
cp .env.example .env            # adaptez SECRET_KEY et les mots de passe
docker compose up -d --build    # db, redis, backend, worker, beat, frontend
docker compose exec backend python manage.py seed_demo
```

- Application : **http://localhost:8088**
- API Swagger : **http://localhost:8000/api/docs/** (ou `/api/docs/` via Nginx)
- Healthcheck : `/api/v1/health/`

## 4. Comptes de démonstration

Mot de passe unique : **`Demo@2026!`**

| Email | Rôle |
|---|---|
| `admin@helpdesk.local` | Super Administrateur |
| `itsm@helpdesk.local` | Administrateur ITSM |
| `manager@helpdesk.local` | Responsable Support |
| `n1@helpdesk.local`, `agent2@helpdesk.local` | Agents N1 |
| `n2@helpdesk.local` | Agent N2 |
| `n3@helpdesk.local` | Agent N3 |
| `alice@helpdesk.local`, `bruno@helpdesk.local`, `chloe@helpdesk.local`, `david@helpdesk.local` | Demandeurs |
| `auditeur@helpdesk.local` | Auditeur (lecture seule) |

Le jeu de démo crée ~29 tickets (dont récurrences VPN et imprimantes), 2 problèmes, 3 changements, 8 articles KB, 14 actifs, des SLA, des notifications et des évaluations CSAT.

## 5. Développement local (sans Docker pour l'app)

Prérequis : Python 3.12, Node 18+, PostgreSQL et Redis (ou les conteneurs `db`/`redis`).

```bash
# Backend
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt
export POSTGRES_HOST=localhost POSTGRES_PORT=5432

cd backend
../.venv/bin/python manage.py migrate
../.venv/bin/python manage.py seed_demo --reset
../.venv/bin/python manage.py runserver 0.0.0.0:8000
# Celery (dans 2 autres terminaux, avec CELERY_TASK_ALWAYS_EAGER=0)
celery -A config worker -l info
celery -A config beat -l info

# Frontend
cd frontend && npm install && npm run dev   # http://localhost:5173 (proxy /api → :8000)
```

## 6. Tests

```bash
# Tests API / unitaires (PostgreSQL requis)
cd backend && pytest                      # 60 tests : auth, RBAC, tickets, SLA, problèmes, changements, KB, actifs, catalogue, email entrant, IA, exports, régressions…
# Tests E2E Playwright (application démarrée sur E2E_BASE_URL)
cd frontend && npx playwright install chromium && E2E_BASE_URL=http://localhost:8088 npm run e2e
```

## 7. Arborescence

```
├── backend/
│   ├── config/                # settings, urls, celery
│   ├── apps/
│   │   ├── core/              # RBAC, pagination, utils, seed_demo
│   │   ├── accounts/          # User, Team, AgentProfile, Skills, Auth JWT, MFA
│   │   ├── tickets/           # Category, Ticket, Comment, Attachment, History, Relation, CSAT + services
│   │   ├── sla/               # Calendar, Holiday, SLAPolicy, moteur ouvrе, tâche sweep_sla
│   │   ├── problems/          # Problem (cause racine, workaround, erreur connue)
│   │   ├── changes/           # ChangeRequest, ChangeApproval, CABMeeting
│   │   ├── knowledge/         # KBCategory, Article, ArticleFeedback
│   │   ├── assets/            # Asset, AssetAssignment, AssetHistory
│   │   ├── notifications/     # Notification + tasks email
│   │   ├── audit/             # AuditLog
│   │   ├── ai/                # Moteur local (classification, TF-IDF, résumé, sentiment, assistant)
│   │   └── reports/           # Dashboard KPI + exports CSV/XLSX/PDF
│   └── tests/                 # Pytest
├── frontend/
│   ├── src/pages/             # 20 pages (Login, Dashboard, Portail, Tickets, Kanban, SLA, …)
│   ├── src/components/        # Layout, UI kit
│   ├── src/lib/               # api, auth, hooks, utils, toast
│   └── e2e/                   # Playwright
├── docs/                      # Cahier des charges, user stories, architecture, ERD, UX, backlog, guides
├── docker-compose.yml
└── .env.example
```

## 8. Documentation

- [Cahier des charges](docs/CAHIER_DES_CHARGES.md)
- [User Stories & critères d'acceptation](docs/USER_STORIES.md)
- [Architecture technique](docs/ARCHITECTURE.md)
- [Modèle de données & ERD](docs/MODELE_DONNEES.md)
- [Maquettes & parcours utilisateur](docs/UX_DESIGN.md)
- [Backlog priorisé](docs/BACKLOG.md)
- [Guide utilisateur](docs/GUIDE_UTILISATEUR.md)
- [Guide administrateur](docs/GUIDE_ADMINISTRATEUR.md)
- [Audit & refonte professionnelle — rapport complet](docs/AUDIT_REFONTE.md)
- API interactive : `/api/docs/` (OpenAPI 3 généré par drf-spectacular)

## 9. Notes de sécurité pour la production

- Définir un `SECRET_KEY` long et aléatoire, `DEBUG=0`, `ALLOWED_HOSTS` et `CORS_ALLOWED_ORIGINS` restreints.
- Servir en HTTPS (terminaison TLS devant Nginx) et activer les cookies sécurisés.
- Configurer un backend SMTP réel pour les emails (par défaut : console).
- Email entrant : renseigner le serveur IMAP dans **Paramètres > Email entrant** (ou via `INBOUND_EMAIL_*`), ou brancher un relais sur `POST /api/v1/inbound/email/` avec le jeton affiché. Restreindre les domaines expéditeurs autorisés ; en production, servir le webhook en HTTPS.
- Sauvegarder le volume PostgreSQL `pgdata` et le volume `media` (pièces jointes).
- L'IA locale est volontairement sans dépendance externe ; pour brancher un LLM, réimplémenter `apps/ai/services.py` derrière `AI_PROVIDER`.
