# 1. Cahier des charges fonctionnel — Plateforme ITSM / Helpdesk

## 1.1 Contexte
Les équipes IT ont besoin d'un point d'entrée unique pour les incidents, demandes de service,
problèmes et changements. La plateforme s'inspire de Zendesk, GLPI et Jira Service Management,
avec un périmètre ITIL 4 maîtrisé (sans complexité inutile).

## 1.2 Objectifs
- Centraliser les tickets (Incident, Demande, Problème, Changement) et leur cycle de vie.
- Offrir un portail self-service aux collaborateurs.
- Piloter les engagements de service (SLA) et la qualité perçue.
- Gérer les équipes, les compétences, le parc IT et la base de connaissances.
- Fournir un tableau de bord décisionnel et des exports.
- Assister les agents par une IA (suggestions validées par un humain).
- Garantir la sécurité : RBAC, JWT, audit, validation, protections web.

## 1.3 Périmètre fonctionnel (11 modules)
| # | Module | Fonction clés |
|---|--------|---------------|
| 1 | Tickets | CRUD, numéro auto `TK-000001`, types, priorité/urgence/impact, workflow, affectation, pièces jointes, commentaires publics/internes, historique, fusion, relations, réouverture, recherche, vues tableau/kanban/liste |
| 2 | Portail utilisateur | Créer incident/demande, suivre ses tickets, commenter, joindre, évaluer le support (CSAT) |
| 3 | Agents & équipes | Comptes agents, équipes, compétences, disponibilité, charge, file d'attente, rôles |
| 4 | SLA | Politiques par priorité/catégorie, calendrier ouvré + jours fériés, suspension en attente, alertes, détection de dépassement, reporting |
| 5 | Problèmes | Incidents récurrents, lien problème/incidents, cause racine, solution temporaire/définitive, base des erreurs connues |
| 6 | Changements | Standard/Normal/Urgent, risque/impact, planification, approbations, CAB, rollback, suivi |
| 7 | Connaissances | Articles publics/internes, catégories, tags, recherche, vote d'utilité |
| 8 | Parc IT | Actifs (PC, imprimantes, serveurs, réseau, logiciels), n° série, affectation, localisation, état, historique, lien tickets |
| 9 | Dashboard & BI | KPI temps réel, graphiques, filtres, export CSV / Excel / PDF |
| 10 | Notifications | In-app + email : création, affectation, statut, commentaire, SLA, résolution |
| 11 | IA | Classification, priorité suggérée, tickets similaires, suggestion d'équipe, solutions KB, résumé, sentiment, assistant, détection de récurrence. Toujours validée par un agent. |

## 1.4 Rôles et permissions (RBAC)
- Super Administrateur : tout.
- Administrateur ITSM : configuration, utilisateurs, équipes, SLA, actifs, audit.
- Responsable Support : pilotage des tickets/équipes, KB, problèmes, changements.
- Agent Support N1/N2/N3 : traitement des tickets, KB, actifs (N3), problèmes/changements (N2/N3).
- Demandeur / Collaborateur : portail, ses tickets uniquement.
- Auditeur : lecture seule sur tickets, audit, rapports.

Permissions granulaires : `ticket.view_all`, `ticket.view_own`, `ticket.create`, `ticket.edit`,
`ticket.assign`, `ticket.merge`, `ticket.close`, `problem.manage`, `change.manage`, `change.approve`,
`kb.view`, `kb.manage`, `asset.view`, `asset.manage`, `sla.manage`, `team.manage`, `user.manage`,
`report.view`, `audit.view`, `ai.use`, `settings.manage`.

## 1.5 Exigences non fonctionnelles
- API REST versionnée `/api/v1/`, documentée OpenAPI (Swagger).
- PostgreSQL, Redis (cache/file Celery), Docker Compose, Nginx.
- Sécurité : mots de passe hashés (PBKDF2), JWT avec rotation, rate limiting login,
  protection injections (ORM), XSS (React échappe, contenu filtré), CSRF, validation DRF,
  contrôle des fichiers (taille, extension, stockage hors webroot), audit trail.
- UX : design épuré, mode clair/sombre, responsive, états de chargement/erreur.

## 1.6 Critères d'acceptation globaux
- Toute fonctionnalité passe par l'API et PostgreSQL (pas de données fictives frontend).
- Chaque modification importante d'un ticket crée une entrée d'historique.
- Un utilisateur ne voit que ce que son rôle autorise.
- Les tests API critiques passent (`pytest`).
