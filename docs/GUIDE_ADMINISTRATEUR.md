# Guide administrateur

## 1. Premiers pas en production
1. Copiez `.env.example` en `.env`, définissez `SECRET_KEY`, `POSTGRES_PASSWORD`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`.
2. `docker compose up -d --build`
3. `docker compose exec backend python manage.py seed_demo` (démo) **ou** créez votre compte admin :
   `docker compose exec backend python manage.py createsuperuser` (un superutilisateur a le rôle `admin`).
4. Pour un SMTP réel, configurez `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` et les variables `EMAIL_*`.

## 2. Rôles et permissions (RBAC)
| Rôle | Droits principaux |
|---|---|
| Super Administrateur (`admin`) | Toutes les permissions (`*`) |
| Administrateur ITSM (`itsm_admin`) | Utilisateurs, équipes, SLA, catégories, actifs, KB, problèmes, changements, rapports, audit |
| Responsable Support (`support_manager`) | Pilotage tickets/agents/équipes, KB, problèmes, changements (approbation), actifs, rapports, audit |
| Agent N1/N2/N3 | Tickets (voir, créer, modifier, affecter, commenter, fusionner), KB, actifs ; N2/N3 : problèmes, changements, KB ; N3 : approbation de changements |
| Demandeur (`requester`) | Son portail, ses tickets uniquement, commenter, joindre, réouvrir, évaluer |
| Auditeur (`auditor`) | Lecture seule : tickets, KB, actifs, rapports, audit, changements/problèmes |

La matrice exacte est dans `backend/apps/core/permissions.py` (`ROLE_PERMISSIONS`). Chaque action API est contrôlée par `RBACPermission` + `perm_map`.

## 3. Utilisateurs et sécurité
- **Utilisateurs** : créer (email unique, mot de passe validé), changer le rôle, le département, désactiver (jamais de suppression physique). Un admin ne peut pas se désactiver lui-même.
- **MFA** : chaque utilisateur peut activer une MFA TOTP dans Paramètres → Sécurité.
- **Sessions** : JWT access 60 min, refresh 7 jours avec rotation et blacklist ; la déconnexion blackliste le refresh.
- **Journal d'audit** : Administration & audit — connexions (succès/échec), changements de rôle, tickets, SLA, changements, actifs, exports.

## 4. Configuration du service
### Équipes & agents
- Équipes : nom, description, email, membres (dont responsable « lead »), catégories par défaut.
- Agents : niveau N1/N2/N3, disponibilité (disponible/occupé/absent), capacité max de tickets ouverts, compétences.
- **Affectation automatique** : à la création (cases « affectation automatique » ou bouton « Auto-assigner »), l'équipe par défaut de la catégorie est choisie, puis l'agent **disponible** le moins chargé dont la charge < capacité.

### Catégories
Dans Paramètres → Catégories : catégorie principale, sous-catégorie (un seul niveau), équipe par défaut. Les catégories alimentent l'affectation automatique, le SLA et les statistiques.

### SLA
Page SLA & calendriers :
- **Calendriers** : jours ouvrés, plage horaire, fuseau, jours fériés. Un calendrier par défaut est utilisé si aucune politique n'en fixe.
- **Politiques** : priorité et/ou catégorie ciblée, délai de prise en charge et de résolution (minutes ouvrées), suspension en statut « En attente », seuil d'alerte (%).
- **Sélection** : la politique la plus spécifique gagne (catégorie > priorité seule > défaut).
- **Dépassements** : tâche Celery beat `sweep_sla` toutes les 5 minutes (+ bouton « Vérifier les SLA maintenant »). Elle marque `response_breached` / `resolution_breached`, crée une entrée d'historique et notifie l'agent.
- **Reporting** : taux de respect SLA par priorité dans Dashboard / Rapports.

## 5. Processus ITIL
- **Problèmes** : détection des récurrences (clustering TF-IDF sur 90 jours, min. 3 tickets), création d'un problème depuis un cluster, analyse, publication en KB.
- **Changements** : Standard (approuvé automatiquement), Normal/Urgent (approbation par approbateurs désignés ou par défaut responsables support/admin). Rejet ⇒ statut Rejeté. CAB : réunions planifiables.
- **Workflow ticket** : `new → open → in_progress → pending → resolved → closed`, réouverture `resolved/closed → open`. Les transitions invalides sont refusées (HTTP 400).

## 6. Sauvegardes et exploitation
- Volumes : `pgdata` (base), `media` (pièces jointes), `redisdata`. Sauvegardez `pgdata` + `media`.
- Santé : `GET /api/v1/health/` ; journaux : `docker compose logs -f backend worker beat`.
- Tâches : `worker` (emails) et `beat` (SLA). En développement, `CELERY_TASK_ALWAYS_EAGER=1` exécute les tâches de manière synchrone.
- Limites d'upload : 10 Mo par fichier, extensions autorisées dans `ATTACHMENT_ALLOWED_EXTENSIONS` (settings).
- API : `/api/docs/` (Swagger), `/api/schema/` (OpenAPI). Admin Django : `/admin/`.

## 7. Dépannage
| Symptôme | Piste |
|---|---|
| Emails non reçus | Backend email console par défaut ; configurer SMTP ou consulter `docker compose logs backend` |
| SLA non mis à jour | Vérifier `worker`/`beat` ; sinon bouton de balayage manuel |
| 401 en boucle | Jeton expiré et refresh blacklisté : reconnectez-vous |
| 403 sur une action | Permission manquante pour le rôle — voir matrice RBAC |
| Migrations | `docker compose exec backend python manage.py migrate` |
