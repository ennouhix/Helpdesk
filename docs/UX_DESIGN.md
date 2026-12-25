# 5. Maquettes et parcours utilisateur

## 5.1 Principes visuels
- Palette neutre (slate/zinc) + un accent unique (indigo). Couleurs sémantiques réservées :
  rouge = critique/retard, ambre = attente/haute, vert = résolu/conforme, bleu = en cours.
- Typographie système (Inter fallback), hiérarchie claire : titre 20–24 px, corps 14 px.
- Carte blanche (sombre en mode nuit), bordure `1px zinc-200`, rayon `10px`, ombre discrète.
- Navigation latérale fixe 240 px, repliable sur mobile (drawer).
- Barre supérieure : recherche globale, bouton « Nouveau ticket », notifications, thème, profil.
- États : squelettes de chargement, messages vides soignés, toasts d'erreur/succès.

## 5.2 Arborescence des pages
| # | Route | Page | Accès |
|---|-------|------|-------|
| 1 | `/login` | Connexion (+ mot de passe oublié) | public |
| 2 | `/` | Dashboard général | agents |
| 3 | `/mes-tickets` | Mes tickets | tous |
| 4 | `/tickets` | Tous les tickets (tableau/liste) | agents, auditeurs |
| 5 | `/tickets/nouveau` | Création de ticket | tous |
| 6 | `/tickets/:id` | Détail ticket (timeline, commentaires, SLA, IA) | selon droits |
| 7 | `/kanban` | Kanban des tickets | agents |
| 8 | `/agents` | Gestion des agents (charge, compétences, dispo) | resp./admin |
| 9 | `/equipes` | Gestion des équipes | resp./admin |
| 10 | `/sla` | Gestion des SLA + calendriers | admin ITSM |
| 11 | `/problemes` | Gestion des problèmes | N2/N3/resp. |
| 12 | `/changements` | Gestion des changements + CAB | N2/N3/resp. |
| 13 | `/connaissances` | Base de connaissances | tous (filtre public) |
| 14 | `/actifs` | Parc informatique | agents |
| 15 | `/rapports` | Reporting et statistiques + exports | resp./admin/auditeur |
| 16 | `/notifications` | Centre de notifications | tous |
| 17 | `/utilisateurs` | Gestion des utilisateurs | admin |
| 18 | `/parametres` | Paramètres généraux (catégories, profil, MFA) | admin / utilisateur |
| 19 | `/portail` | Portail utilisateur | demandeurs (et agents) |
| 20 | `/administration` | Administration et audit | admin/auditeur |

## 5.3 Parcours clés
**Collaborateur** : Login → Portail → « Déclarer un incident » → formulaire court (titre, description,
catégorie, urgence, pièce jointe) → confirmation avec n° de ticket → « Mes tickets » → commente →
après résolution, note 1–5.

**Agent N1** : Login → Dashboard (KPI + charge) → Kanban/Tous les tickets → filtre « Non assignés » →
ouvre un ticket → « Prendre en charge » → commentaire public → passe « En cours » → résout → clôture.
À chaque étape : suggestions IA (catégorie, priorité, KB, similaires) acceptables en un clic.

**Responsable support** : Dashboard → charge par équipe → réaffecte → Rapport export Excel.

**ITSM Admin** : Paramètres → catégories ; Équipes → compétences ; SLA → politiques, calendrier, jours fériés ;
Utilisateurs → rôles ; Administration → audit.

**ITIL Problème** : Problèmes → « Détecter les incidents récurrents » → crée un problème depuis un cluster →
associe les incidents → cause racine + workaround → publie l'erreur connue en KB.

**Change** : Changements → nouveau changement Normal → analyse risque/impact + rollback →
soumission → approbations (CAB) → planification → exécution → clôture.
