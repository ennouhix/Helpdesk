# Helpdesk ITSM — Présentation produit

## En une phrase
Helpdesk ITSM est une plateforme web de gestion des services informatiques (ITSM/ITIL 4) qui centralise incidents, demandes, problèmes, changements, SLA, parc IT, base de connaissances et reporting, pour les équipes support et leurs utilisateurs.

## Pour qui
- **Demandeurs** (collaborateurs) : déclarer un incident, suivre ses tickets, consulter la base de connaissances, noter la résolution.
- **Agents N1/N2/N3** : traiter les tickets, appliquer le workflow, respecter les SLA, consulter le parc IT.
- **Responsable support / administrateur ITSM** : piloter les équipes, les SLA, les problèmes et changements, le reporting.
- **Auditeur** : consulter l'audit et les rapports en lecture seule.

## Fonctionnalités principales
- Tickets : tableau, liste, kanban ; workflow configurable ; commentaires internes/externes ; pièces jointes ; fusion et relations ; réouverture ; historique complet.
- SLA : politiques configurables par priorité, calendriers ouvrés, jours fériés, pause/reprise, alertes et détection de dépassement.
- Problèmes : cause racine, contournement, erreurs connues, détection de récurrence assistée par IA.
- Changements : Standard/Normal/Urgent, évaluation de risque, approbations, CAB, plan de retour arrière.
- Base de connaissances : articles, catégories, recherche, suggestion automatique sur les tickets.
- Parc IT : actifs, licences, affectations, historique.
- Reporting : KPIs, graphiques, exports CSV/Excel/PDF.
- Notifications : in-app et e-mail.
- IA d'assistance : classification, priorité, suggestion d'équipe, tickets similaires, résumé, sentiment, assistant conversationnel (validation humaine).

## Rôles et permissions
8 rôles : administrateur, administrateur ITSM, responsable support, agent N1/N2/N3, demandeur, auditeur. Permissions granulaires par rôle (RBAC), journal d'audit.

## Architecture
- Backend : Django 5 + Django REST Framework + PostgreSQL 16 + Redis + Celery.
- Frontend : React 18 + TypeScript + Tailwind + TanStack Query + React Router + Recharts.
- API documentée (OpenAPI/Swagger), authentification JWT, MFA (TOTP) optionnelle.
- Déploiement : Docker Compose (db, redis, backend, worker, beat, frontend).

## Démarrage rapide
```
cp .env.example .env
docker compose up -d --build
docker compose exec backend python manage.py seed_demo --reset
```
Application : http://localhost:8088 — API/docs : http://localhost:8000/api/docs/

## Comptes de démonstration
Mot de passe commun : `Demo@2026!` (admin, itsm, manager, n1, n2, n3, alice, bruno, chloe, david, auditeur).

## Qualité
- 31 tests automatisés (pytest) sur PostgreSQL.
- Vérifications : TypeScript, build Vite, images Docker, smoke tests Playwright.
- Documentation : cahier des charges, user stories, architecture, modèle de données, UX, backlog, guides utilisateur et administrateur.
