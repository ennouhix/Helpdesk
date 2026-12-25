# 2. User Stories et critères d'acceptation

Format : `En tant que <rôle>, je veux <action> afin de <bénéfice>` + critères d'acceptation (CA).

## Sprint 1 — Authentification, utilisateurs, RBAC
- **US-1.1** En tant qu'utilisateur, je veux me connecter par email/mot de passe pour accéder à la plateforme.
  CA : erreur claire si identifiants invalides ; jetons JWT access+refresh ; session durable via refresh.
- **US-1.2** En tant qu'admin, je veux créer/modifier/désactiver des utilisateurs et assigner un rôle.
  CA : email unique ; mot de passe validé ; rôle parmi les 8 rôles ; actions journalisées.
- **US-1.3** En tant qu'utilisateur, je veux réinitialiser mon mot de passe.
  CA : jeton à durée limitée ; réponse identique que l'email existe ou non.
- **US-1.4** En tant que collaborateur, je ne peux voir que mes tickets. CA : 403/404 sur les tickets d'autrui.
- **US-1.5** En tant qu'auditeur, je veux consulter les tickets et le journal d'audit sans les modifier. CA : écriture refusée (403).

## Sprint 2 — Tickets et workflows
- **US-2.1** Créer un ticket typé (Incident/Demande/Problème/Changement) avec catégorie, priorité, urgence, impact. CA : numéro auto unique ; historique créé ; SLA calculé ; notifications.
- **US-2.2** Consulter les tickets en tableau, liste et kanban. CA : filtres (statut, priorité, type, équipe, agent, catégorie, recherche, retard SLA) ; pagination.
- **US-2.3** Affecter un ticket à un agent/équipe. CA : notification à l'agent ; historique ; SLA de prise en charge.
- **US-2.4** Commenter (public) ou ajouter une note interne. CA : note interne invisible côté portail ; notification.
- **US-2.5** Joindre des fichiers. CA : type/taille contrôlés ; téléchargement authentifié.
- **US-2.6** Fusionner deux tickets ou créer une relation (doublon, lié, bloquant). CA : tickets fusionnés historisés et redirigés.
- **US-2.7** Réouvrir un ticket résolu/fermé. CA : statut repassé à Ouvert ; historique ; SLA recalculé si besoin.

## Sprint 3 — Portail & agents
- **US-3.1** En tant que collaborateur, je crée une demande simple depuis le portail. CA : formulaire court ; ticket visible dans « Mes tickets ».
- **US-3.2** En tant que collaborateur, je suis l'avancement et je commente. CA : états clairs ; dernier commentaire public visible.
- **US-3.3** En tant que collaborateur, j'évalue le support après résolution. CA : note 1–5 + commentaire ; une évaluation par ticket.
- **US-3.4** En tant que responsable, je gère équipes, compétences et disponibilités. CA : charge par agent affichée (tickets ouverts).
- **US-3.5** En tant qu'admin, j'assigne automatiquement un ticket à l'équipe/agent pertinent. CA : équipe par catégorie en priorité, sinon agent disponible le moins chargé.

## Sprint 4 — SLA & notifications
- **US-4.1** Définir des politiques SLA par priorité et/ou catégorie. CA : délais prise en charge/résolution ; calendrier ouvré ; jours fériés.
- **US-4.2** Suspendre le SLA en attente. CA : statut d'attente autorisé ; reprise à la sortie ; temps restant correct.
- **US-4.3** Détecter et alerter les dépassements. CA : tâche planifiée ; drapeaux `breached` ; notification ; KPI respect SLA.
- **US-4.4** Recevoir des notifications in-app et email. CA : liste non lues, marquage lu, préférence email.

## Sprint 5 — Problèmes & changements
- **US-5.1** Créer un problème et y associer des incidents. CA : incidents liés ; détection de récurrence proposée.
- **US-5.2** Documenter cause racine, solution temporaire, solution définitive. CA : erreur connue publiée en KB.
- **US-5.3** Créer une demande de changement Standard/Normal/Urgent. CA : analyse risque/impact, planification, rollback.
- **US-5.4** Approuver un changement (CAB). CA : approbations multiples ; Normal/Urgent approuvé par au moins un approbateur avant planification/exécution ; trace.

## Sprint 6 — Connaissances & parc
- **US-6.1** Rédiger des articles publics/internes avec catégories et tags. CA : recherche full-text ; article interne masqué aux demandeurs.
- **US-6.2** Évaluer l'utilité d'un article. CA : vote unique par utilisateur ; compteur.
- **US-6.3** Gérer les actifs IT. CA : type, n° série unique, affectation, localisation, état, historique ; lien actif↔tickets.
- **US-6.4** Gérer les licences logicielles. CA : nombre de sièges, date d'expiration, alerte.

## Sprint 7 — Dashboard & reporting
- **US-7.1** Visualiser les KPI. CA : total, ouverts, en cours, résolus, critiques, en retard, taux de résolution, respect SLA, TMPR, TMR, réouverture, CSAT.
- **US-7.2** Filtrer par période, équipe, priorité, catégorie et exporter CSV/Excel/PDF. CA : fichiers téléchargeables conformes.

## Sprint 8 — IA
- **US-8.1** Suggérer catégorie, priorité et équipe à la création. CA : suggestions visibles mais modifiables ; acceptation explicite.
- **US-8.2** Proposer des tickets similaires et des articles KB. CA : score de similarité ; liens.
- **US-8.3** Générer un résumé et analyser le sentiment. CA : résumé court ; sentiment positif/neutre/négatif.
- **US-8.4** Assistant conversationnel côté portail. CA : réponses à partir de la KB et des tickets de l'utilisateur.
- **US-8.5** Détecter les incidents récurrents. CA : liste de clusters ≥ 3 tickets proches.

## Sprint 9 — Tests, sécurité, déploiement
- **US-9.1** Lancer la plateforme via Docker Compose. CA : `docker compose up` démarre db, redis, backend, worker, frontend.
- **US-9.2** Exécuter les tests API. CA : `pytest` vert ; E2E Playwright fourni.
