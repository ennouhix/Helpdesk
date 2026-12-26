# 5. Maquettes et parcours utilisateur

## 5.1 Principes visuels — design system « Atelier »
- Palette pétrole/teal : accent unique `brand` (`#1f7d78`, échelle 50→950), sidebar sombre `ink` (`#0d1f1e`), canvas chaud `#f4f4ef`, surfaces blanches (`paper`). Couleurs sémantiques réservées :
  rouge = critique/retard, ambre = attente/pause, vert = résolu/conforme, bleu = en cours, violet = secondaire.
- Typographie Inter (fallback système) : titres 20–22 px à tracking serré, corps 13–14 px, chiffres/n° de tickets en police mono.
- Cartes `rounded-2xl` avec bordure fine, ombres discrètes (`xs`, `card`, `pop`), mode sombre assorti.
- Navigation latérale sombre fixe avec sections, état actif marqué par une barre `brand`, carte utilisateur et déconnexion.
- Barre supérieure collante et translucide : recherche globale (raccourci ⌘K), bouton « Nouveau ticket », notifications, thème, profil.
- Composants du kit (`components/ui.tsx`) : badges à point coloré, boutons/inputs/chips, tabs segmentés, modales, états vides/erreur, squelettes, barres de progression, pagination.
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
