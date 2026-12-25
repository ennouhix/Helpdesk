# 6. Backlog priorisé (MoSCoW)

## Must (MVP professionnel)
| ID | Élément | Sprint | Priorité |
|----|---------|--------|----------|
| B-01 | Socle Django/DRF/PostgreSQL, settings, Docker | 0 | P0 |
| B-02 | Auth JWT, login, refresh, reset mot de passe, MFA (TOTP) optionnel | 1 | P0 |
| B-03 | RBAC 8 rôles + permissions granulaires + audit | 1 | P0 |
| B-04 | Utilisateurs, départements, équipes, compétences, disponibilités | 1–3 | P0 |
| B-05 | Tickets : CRUD, numérotation, workflow, affectation, historique, commentaires, pièces jointes | 2 | P0 |
| B-06 | Relations, fusion, réouverture, recherche/filtres, vues liste/tableau/kanban | 2 | P0 |
| B-07 | Portail collaborateur + CSAT | 3 | P0 |
| B-08 | Affectation automatique (équipe par catégorie, agent le moins chargé) | 3 | P1 |
| B-09 | Moteur SLA (politiques, calendrier, fériés, pause, dépassement, alertes) | 4 | P0 |
| B-10 | Notifications in-app + email (Celery) | 4 | P0 |
| B-11 | Problèmes + erreurs connues + récurrence | 5 | P0 |
| B-12 | Changements + approbations + CAB | 5 | P0 |
| B-13 | Base de connaissances + feedback | 6 | P0 |
| B-14 | Parc informatique (matériel, logiciels, licences, historique) | 6 | P0 |
| B-15 | Dashboard KPI + graphiques + exports CSV/Excel/PDF | 7 | P0 |
| B-16 | Module IA d'assistance | 8 | P1 |
| B-17 | Tests Pytest + Playwright, Swagger, sécurité | 9 | P0 |
| B-18 | Docker Compose complet, README, guides | 9 | P0 |

## Should
- B-19 : Mode sombre, recherche globale, notifications temps réel (polling).
- B-20 : Étiquettes (tags) et vues sauvegardées.
- B-21 : Lots d'actifs et alerte d'expiration de licence.

## Could
- B-22 : Connexion SSO OIDC.
- B-23 : Intégration LLM externe via `AI_PROVIDER`.
- B-24 : WebSocket temps réel.

## Won't (ce cycle)
- Application mobile native.
- Facturation / centre de coûts.
- Multi-tenant.
