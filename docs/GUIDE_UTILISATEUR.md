# Guide utilisateur

## 1. Se connecter
1. Ouvrez l'application et saisissez votre email professionnel et votre mot de passe.
2. Si la MFA est activée sur votre compte, saisissez le code à 6 chiffres de votre application d'authentification.
3. Mot de passe oublié : cliquez sur « Mot de passe oublié ? », saisissez votre email, puis suivez le lien reçu.

## 2. Portail collaborateur (demandeur)
- **Déclarer un incident** : problème qui vous empêche de travailler (panne, logiciel bloqué, VPN HS…).
- **Demande de service** : besoin à traiter (accès, licence, matériel, création de compte…).
- Formulaire : titre clair, description précise (message d'erreur, étapes, impact), catégorie, urgence, impact, pièces jointes (capture d'écran, log, PDF…).
- **Mes tickets** : suivez le statut, répondez aux questions de l'agent, ajoutez des commentaires ou des fichiers.
- **Assistant IA** : posez une question depuis le portail pour obtenir une réponse issue de la base de connaissances ou l'état de vos tickets.
- **Évaluation** : quand un ticket est résolu, notez la qualité du support (1 à 5 étoiles) et laissez un commentaire.
- **Réouverture** : un ticket résolu ou fermé peut être réouvert si le problème persiste.

## 3. Agent de support
- **Dashboard** : indicateurs clés (volume, en retard, respect SLA, temps moyens, satisfaction) et charge des équipes.
- **Tous les tickets / Kanban** : filtrez par statut, priorité, type, équipe, agent, catégorie, retard SLA ou recherche libre. Faites glisser une carte dans le Kanban pour changer son statut.
- **Fiche ticket** :
  - *Prendre en charge* : vous affecte le ticket et le passe « En cours ».
  - *Commentaire public* : visible par le demandeur (déclenche la première réponse SLA).
  - *Note interne* : visible uniquement par les agents.
  - *Mettre en attente* : suspend le SLA si la politique le prévoit.
  - *Résoudre / Fermer* : clôture le suivi ; le demandeur peut évaluer.
  - *Affecter / Auto-assigner* : choisir un agent ou laisser le moteur choisir l'agent disponible le moins chargé.
  - *Fusionner / Relation* : regrouper des tickets similaires ou lier (doublon, bloque, lié…).
  - *Assistance IA* : résumé, sentiment, tickets similaires, articles suggérés, suggestion de catégorie/priorité à appliquer en un clic.
- **SLA** : chaque ticket affiche l'échéance de prise en charge et de résolution, l'état (en pause, dépassé, conforme) et le temps restant.

## 4. Problèmes et changements
- **Problèmes** (N2/N3/Responsable) : créez un problème, associez les incidents, documentez la cause racine, la solution temporaire et la solution définitive, publiez l'erreur connue en KB. Le bouton « Détecter les récurrences » propose des groupes d'incidents similaires.
- **Changements** : créez un changement (Standard, Normal, Urgent), renseignez risques, impact, plan et rollback, soumettez-le aux approbateurs, planifiez-le, démarrez l'exécution puis terminez-le (ou signalez un échec).
- **Approbateurs** : dans un changement en attente, cliquez sur Approuver ou Rejeter avec un commentaire.

## 5. Base de connaissances
- Recherchez par mot-clé ou catégorie, lisez un article, votez « utile / pas utile ».
- Les articles internes ne sont pas visibles par les demandeurs.
- Les rédacteurs (permission `kb.manage`) créent et modifient les articles, choisissent statut (brouillon/publié/archivé) et visibilité (public/interne).

## 6. Parc informatique
- Consultez les actifs (ordinateur, imprimante, serveur, réseau, logiciel), leur état, leur localisation, l'utilisateur affecté, la garantie et l'historique.
- Les gestionnaires affectent ou désaffectent un actif ; l'historique est mis à jour automatiquement.

## 7. Notifications
- Cloche en haut à droite : dernières notifications ; page dédiée pour tout marquer comme lu.
- Cliquez sur une notification pour ouvrir l'élément concerné.

## 8. Bonnes pratiques
- Un ticket = un sujet. Un titre explicite, une description précise.
- Utilisez la note interne pour les échanges techniques à ne pas montrer au demandeur.
- Fermez les tickets résolus après confirmation du demandeur.
- Consultez les suggestions IA, mais validez toujours la catégorie et la priorité.
