"""Jeu de données de démonstration : python manage.py seed_demo [--reset]

Comptes créés (mot de passe : Demo@2026!) :
  admin@helpdesk.local      Super Administrateur
  itsm@helpdesk.local       Administrateur ITSM
  manager@helpdesk.local    Responsable Support
  n1@helpdesk.local         Agent Support N1
  n2@helpdesk.local         Agent Support N2
  n3@helpdesk.local         Agent Support N3
  agent2@helpdesk.local     Agent Support N1 (supplémentaire)
  auditeur@helpdesk.local   Auditeur
  alice@helpdesk.local      Demandeur (Finance)
  bruno@helpdesk.local      Demandeur (Production)
  chloe@helpdesk.local      Demandeur (RH)
"""
import random
from datetime import date, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import AgentProfile, Department, Skill, Team, TeamMembership, User
from apps.assets.models import Asset, AssetAssignment, AssetHistory, AssetRelation
from apps.changes.models import CABMeeting, ChangeApproval, ChangeRequest
from apps.knowledge.models import Article, KBCategory
from apps.notifications.models import Notification
from apps.problems.models import Problem
from apps.sla.models import Calendar, Holiday, SLAPolicy
from apps.tickets import services as ticket_services
from apps.tickets.models import Category, CSAT, Ticket, TicketComment, TicketRelation

PASSWORD = "Demo@2026!"


class Command(BaseCommand):
    help = "Crée le jeu de données de démonstration (idempotent sauf --reset)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Supprime les données existantes avant de réinitialiser.")

    @transaction.atomic
    def handle(self, *args, **options):
        if Ticket.objects.exists() and not options["reset"]:
            self.stdout.write(self.style.WARNING("Données déjà présentes. Utilisez --reset pour réinitialiser."))
            return
        if options["reset"]:
            self._reset()

        random.seed(42)
        now = timezone.now()

        # ---------- Départements & compétences ----------
        dept_names = ["Direction", "Finance", "Ressources Humaines", "Production", "Commercial", "IT"]
        departments = {name: Department.objects.get_or_create(name=name)[0] for name in dept_names}
        skill_names = ["Réseau", "Windows", "macOS", "Linux", "Office 365", "ERP", "Impression", "Téléphonie", "Sécurité"]
        skills = {name: Skill.objects.get_or_create(name=name)[0] for name in skill_names}

        # ---------- Équipes ----------
        team_specs = [
            ("Support N1", "support-n1@helpdesk.local", "Prise en charge initiale et résolution rapide."),
            ("Support N2", "support-n2@helpdesk.local", "Expertise applicative et poste de travail."),
            ("Infrastructure N3", "infra-n3@helpdesk.local", "Serveurs, réseau et systèmes critiques."),
            ("Applications Métier", "apps@helpdesk.local", "ERP, CRM et applications métier."),
        ]
        teams = {}
        for name, email, desc in team_specs:
            team = Team.objects.get_or_create(name=name, defaults={"email": email, "description": desc})[0]
            teams[name] = team

        # ---------- Utilisateurs ----------
        users = {}

        def make_user(email, first, last, role, dept=None, title="", skill_list=None, team=None, level="N1", lead=False, availability="available"):
            user = User.objects.filter(email=email).first()
            if not user:
                user = User.objects.create_user(email=email, password=PASSWORD, first_name=first, last_name=last, role=role,
                                                department=departments.get(dept) if dept else None, job_title=title)
            user.skills.set([skills[s] for s in (skill_list or [])])
            users[email] = user
            if role != "requester":
                profile, _ = AgentProfile.objects.get_or_create(user=user)
                profile.level = level
                profile.availability = availability
                profile.max_open_tickets = 15
                profile.shift_start = time(8, 30)
                profile.shift_end = time(17, 30)
                profile.save()
                if team:
                    TeamMembership.objects.get_or_create(team=teams[team], user=user, defaults={"is_lead": lead})
            return user

        admin = make_user("admin@helpdesk.local", "Sophie", "Martin", "admin", "IT", "Super Administratrice", ["Réseau", "Sécurité"], "Infrastructure N3", "N3", True)
        itsm_admin = make_user("itsm@helpdesk.local", "Karim", "Benali", "itsm_admin", "IT", "Administrateur ITSM", ["Windows", "Office 365"], "Support N2", "N2", True)
        manager = make_user("manager@helpdesk.local", "Laura", "Dupont", "support_manager", "IT", "Responsable Support", ["Réseau", "ERP"], "Support N2", "N2", True)
        n1 = make_user("n1@helpdesk.local", "Thomas", "Petit", "agent_l1", "IT", "Technicien N1", ["Windows", "Impression"], "Support N1", "N1", True)
        agent2 = make_user("agent2@helpdesk.local", "Inès", "Moreau", "agent_l1", "IT", "Technicienne N1", ["Windows", "Office 365"], "Support N1", "N1")
        n2 = make_user("n2@helpdesk.local", "Julien", "Roux", "agent_l2", "IT", "Technicien N2", ["Windows", "macOS", "ERP"], "Support N2", "N2")
        n3 = make_user("n3@helpdesk.local", "Nadia", "Leroy", "agent_l3", "IT", "Ingénieur N3", ["Linux", "Réseau", "Sécurité"], "Infrastructure N3", "N3")
        auditor = make_user("auditeur@helpdesk.local", "Paul", "Girard", "auditor", "Direction", "Auditeur interne")
        alice = make_user("alice@helpdesk.local", "Alice", "Fontaine", "requester", "Finance", "Contrôleuse de gestion")
        bruno = make_user("bruno@helpdesk.local", "Bruno", "Chevalier", "requester", "Production", "Chef d'équipe production")
        chloe = make_user("chloe@helpdesk.local", "Chloé", "Lambert", "requester", "Ressources Humaines", "Assistante RH")
        david = make_user("david@helpdesk.local", "David", "Sanchez", "requester", "Commercial", "Commercial grands comptes")

        # ---------- Calendriers & jours fériés ----------
        cal_std, _ = Calendar.objects.get_or_create(name="Standard 9h-18h", defaults={"working_days": [0, 1, 2, 3, 4], "start_time": time(9, 0), "end_time": time(18, 0), "is_default": True})
        cal_24, _ = Calendar.objects.get_or_create(name="Support 24/7", defaults={"working_days": [0, 1, 2, 3, 4, 5, 6], "start_time": time(0, 0), "end_time": time(23, 59), "is_default": False})
        year = timezone.now().year
        for cal in (cal_std, cal_24):
            for d, label in [(date(year, 1, 1), "Jour de l'an"), (date(year, 5, 1), "Fête du travail"),
                             (date(year, 12, 25), "Noël"), (date(year + 1, 1, 1), "Jour de l'an")]:
                Holiday.objects.get_or_create(calendar=cal, date=d, defaults={"name": label})

        # ---------- Catégories ----------
        parent_specs = [
            ("Réseau", "Support N2", ["VPN", "Wi-Fi", "Internet & DNS"]),
            ("Matériel", "Support N1", ["Poste de travail", "Imprimante", "Périphériques"]),
            ("Logiciels", "Support N2", ["Suite bureautique", "Applications métier", "Système d'exploitation"]),
            ("Accès & Comptes", "Support N1", ["Mot de passe", "Création de compte", "Droits d'accès"]),
            ("Messagerie", "Support N2", ["Boîte mail", "Outlook / Exchange"]),
        ]
        cats = {}
        for parent_name, team_name, sub_names in parent_specs:
            parent = Category.objects.get_or_create(name=parent_name, parent=None, defaults={"default_team": teams[team_name]})[0]
            cats[parent_name] = parent
            for sub_name in sub_names:
                child = Category.objects.get_or_create(name=sub_name, parent=parent, defaults={"default_team": teams[team_name]})[0]
                cats[f"{parent_name}/{sub_name}"] = child

        # ---------- Politiques SLA ----------
        sla_specs = [
            ("SLA Critique 24/7", "critical", None, 15, 240, cal_24),
            ("SLA Haute priorité", "high", None, 30, 480, cal_std),
            ("SLA Normale", "normal", None, 60, 1440, cal_std),
            ("SLA Basse", "low", None, 240, 2880, cal_std),
            ("SLA Réseau Haute priorité", "high", cats["Réseau"], 15, 240, cal_24),
        ]
        for name, priority, category, resp, reso, cal in sla_specs:
            SLAPolicy.objects.get_or_create(name=name, defaults={
                "priority": priority, "category": category, "response_minutes": resp, "resolution_minutes": reso,
                "pause_statuses": ["pending"], "warn_percent": 80, "calendar": cal, "is_active": True,
            })

        # ---------- Tickets de démonstration ----------
        ticket_seed = [
            # (title, description, type, category, priority, urgency, impact, requester, status, team, assignee, days_ago, csat)
            ("Impossible de se connecter au VPN", "Depuis ce matin, le client VPN affiche une erreur d'authentification et je ne peux plus accéder aux dossiers partagés. Message : « authentication failed ».", "incident", "Réseau/VPN", "high", "high", "high", alice, "resolved", "Infrastructure N3", n3, 12, 5),
            ("VPN très lent sur tous les postes du site", "Plusieurs collègues signalent que la connexion VPN est extrêmement lente depuis la mise à jour du routeur. Latence élevée et débit réduit.", "incident", "Réseau/VPN", "high", "high", "high", david, "in_progress", "Infrastructure N3", n3, 6, None),
            ("Échec d'authentification VPN après changement de mot de passe", "Mon mot de passe a été changé hier et depuis le VPN refuse la connexion avec une erreur d'authentification.", "incident", "Réseau/VPN", "high", "high", "normal", bruno, "resolved", "Infrastructure N3", n3, 5, 4),
            ("VPN : déconnexions répétées toutes les 10 minutes", "La session VPN se coupe toutes les 10 minutes, impossible de travailler correctement. Le problème est apparu après la mise à jour.", "incident", "Réseau/VPN", "critical", "high", "high", chloe, "open", "Infrastructure N3", None, 1, None),
            ("Wi-Fi instable dans le bâtiment B", "Le Wi-Fi se déconnecte régulièrement dans les bureaux du 2e étage du bâtiment B.", "incident", "Réseau/Wi-Fi", "normal", "normal", "normal", alice, "in_progress", "Support N2", n2, 4, None),
            ("Imprimante du 2e étage bloquée : bourrage papier", "L'imprimante du couloir du 2e affiche un bourrage papier permanent, même après retrait de la feuille.", "incident", "Matériel/Imprimante", "normal", "normal", "low", chloe, "resolved", "Support N1", n1, 9, 4),
            ("L'imprimante réseau n'imprime plus (spouleur bloqué)", "Les impressions restent en file d'attente et l'imprimante réseau n'affiche aucune erreur. Le spouleur semble bloqué.", "incident", "Matériel/Imprimante", "normal", "normal", "low", bruno, "resolved", "Support N1", agent2, 8, 3),
            ("Imprimante du service comptabilité ne répond pas", "Impossible d'imprimer les états financiers : l'imprimante réseau ne répond pas, travaux bloqués dans la file.", "incident", "Matériel/Imprimante", "high", "high", "normal", alice, "open", "Support N1", None, 0, None),
            ("Écran noir au démarrage du poste", "Mon ordinateur affiche un écran noir au démarrage, le voyant clignote. Je ne peux pas travailler.", "incident", "Matériel/Poste de travail", "high", "high", "high", david, "in_progress", "Support N1", n1, 3, None),
            ("Clavier sans fil ne répond plus", "Les piles ont été changées mais le clavier sans fil ne répond toujours pas.", "incident", "Matériel/Périphériques", "low", "low", "low", david, "resolved", "Support N1", agent2, 11, 4),
            ("Demande d'installation de Microsoft Project", "Bonjour, j'aurais besoin de Microsoft Project pour le suivi des projets du trimestre.", "request", "Logiciels/Suite bureautique", "normal", "normal", "normal", alice, "in_progress", "Support N2", n2, 2, None),
            ("Outlook ne se lance plus : erreur de profil", "Outlook affiche « Impossible d'ouvrir votre ensemble de dossiers par défaut » depuis la mise à jour de ce matin.", "incident", "Messagerie/Outlook / Exchange", "high", "high", "high", chloe, "resolved", "Support N2", n2, 7, 4),
            ("Boîte mail saturée : impossible de recevoir", "Ma boîte mail est pleine et je ne reçois plus aucun email. Merci d'augmenter le quota.", "incident", "Messagerie/Boîte mail", "normal", "normal", "normal", bruno, "open", "Support N2", None, 1, None),
            ("Demande de réinitialisation de mot de passe", "J'ai oublié mon mot de passe Windows et je suis bloqué. Merci de le réinitialiser.", "request", "Accès & Comptes/Mot de passe", "normal", "normal", "high", david, "resolved", "Support N1", n1, 2, 5),
            ("Création de compte pour un nouvel arrivant", "Un nouveau collaborateur arrive lundi dans l'équipe commerciale. Merci de créer son compte et ses accès (messagerie, ERP).", "request", "Accès & Comptes/Création de compte", "normal", "normal", "normal", alice, "open", "Support N1", agent2, 3, None),
            ("Demande de droits sur le serveur de fichiers Finance", "Merci de donner les droits en lecture au groupe Finance sur le dossier \\\\srv-files\\Finance\\Budget.", "request", "Accès & Comptes/Droits d'accès", "normal", "normal", "normal", alice, "pending", "Support N1", n1, 4, None),
            ("Erreur 500 sur l'ERP lors de la validation des factures", "L'ERP affiche une erreur 500 lorsque je valide une facture fournisseur. Bloquant pour la clôture.", "incident", "Logiciels/Applications métier", "critical", "high", "high", bruno, "in_progress", "Applications Métier", manager, 1, None),
            ("Demande d'évolution : champ commentaire sur l'ERP", "Souhait d'ajouter un champ commentaire libre sur les bons de commande de l'ERP.", "request", "Logiciels/Applications métier", "low", "low", "low", david, "new", "Applications Métier", None, 0, None),
            ("Suite bureautique : activation Office demandée", "Office affiche un message « produit non activé » sur mon poste.", "incident", "Logiciels/Suite bureautique", "normal", "normal", "normal", chloe, "resolved", "Support N2", n2, 10, 4),
            ("Déclaration d'un problème récurrent VPN", "Encore une fois le VPN ne fonctionne plus, c'est inadmissible, cela arrive chaque semaine.", "problem", "Réseau/VPN", "high", "high", "normal", david, "resolved", "Infrastructure N3", n3, 14, 2),
            ("PC portable très lent après mise à jour", "Mon ordinateur portable est devenu très lent depuis la mise à jour Windows, les applications mettent plusieurs minutes à s'ouvrir.", "incident", "Matériel/Poste de travail", "normal", "normal", "normal", bruno, "resolved", "Support N1", n1, 13, 3),
            ("Demande de remplacement de souris", "Ma souris déraille, le clic gauche ne fonctionne plus qu'une fois sur deux.", "request", "Matériel/Périphériques", "low", "low", "low", alice, "closed", "Support N1", agent2, 16, 5),
            ("Problème de synchronisation OneDrive", "Les fichiers OneDrive ne se synchronisent plus depuis hier soir, icône rouge sur le poste.", "incident", "Logiciels/Suite bureautique", "normal", "normal", "normal", david, "pending", "Support N2", n2, 5, None),
            ("Demande d'accès en lecture à la base de reporting", "Merci de m'accorder un accès lecture au serveur de reporting pour les tableaux de bord financiers.", "request", "Accès & Comptes/Droits d'accès", "normal", "normal", "normal", alice, "new", "Support N2", None, 0, None),
            ("Téléphone IP sans tonalité", "Le poste téléphonique du bureau 214 n'a plus de tonalité depuis ce matin.", "incident", "Matériel/Périphériques", "normal", "normal", "normal", chloe, "resolved", "Support N1", n1, 6, 4),
            ("Demande de licence Adobe Acrobat Pro", "Besoin d'une licence Adobe Acrobat Pro pour éditer les contrats clients.", "request", "Logiciels/Suite bureautique", "low", "low", "low", david, "pending", "Support N2", n2, 7, None),
            ("Erreur de connexion à l'application de paie", "Impossible de me connecter à l'application de paie : message d'identifiants invalides alors que le mot de passe est correct.", "incident", "Logiciels/Applications métier", "high", "high", "normal", chloe, "open", "Applications Métier", None, 0, None),
            ("Mise à jour du serveur de fichiers", "Installation des correctifs de sécurité sur le serveur de fichiers, redémarrage planifié hors heures ouvrées.", "change", "Réseau/Internet & DNS", "normal", "normal", "normal", n3, "closed", "Infrastructure N3", n3, 15, None),
            ("Déploiement du nouveau client VPN", "Déploiement du nouveau client VPN sur les postes nomades pour corriger les déconnexions.", "change", "Réseau/VPN", "high", "normal", "high", n3, "open", "Infrastructure N3", n3, 2, None),
        ]

        status_flow = {
            "new": [],
            "open": ["open"],
            "in_progress": ["open", "in_progress"],
            "pending": ["open", "in_progress", "pending"],
            "resolved": ["open", "in_progress", "resolved"],
            "closed": ["open", "in_progress", "resolved", "closed"],
        }
        comment_pool = [
            "Bonjour, je confirme le problème, cela impacte toute l'équipe.",
            "Merci pour votre signalement, nous prenons en charge votre demande.",
            "Pouvez-vous préciser le message d'erreur exact et joindre une capture d'écran ?",
            "Le problème est toujours présent malgré le redémarrage.",
            "Nous avons identifié la cause, une correction est en cours.",
            "C'est résolu de mon côté, merci pour la réactivité !",
        ]
        tickets = []
        for idx, spec in enumerate(ticket_seed):
            (title, desc, ttype, cat_key, priority, urgency, impact, requester, final_status, team_name, assignee, days_ago, csat) = spec
            category = cats.get(cat_key)
            ticket = ticket_services.create_ticket(
                requester=requester, title=title, description=desc, type=ttype,
                category=category, priority=priority, urgency=urgency, impact=impact,
                team=teams[team_name], assignee=None, source="agent" if requester.role != "requester" else "portal",
                created_at=now - timedelta(days=days_ago, hours=random.randint(1, 6)),
                actor=requester,
            )
            if assignee:
                ticket.assignee = assignee
                ticket.save(update_fields=["assignee"])
            steps = status_flow.get(final_status, [])
            # historique complet par transition
            current_hour = 1
            for step in steps:
                ticket.refresh_from_db()
                actor = assignee or n1
                try:
                    ticket_services.transition(ticket, step, actor)
                except Exception:
                    ticket.status = step
                    ticket.save(update_fields=["status"])
                ticket.refresh_from_db()
                ticket.history.filter(action__in=["status_changed", "reopened"]).order_by("-id").first()
                ticket.created_at = ticket.created_at  # no-op
            ticket.refresh_from_db()
            update_fields = []
            if assignee and final_status not in ("new", "open"):
                # première réponse ~ 1-3 h après création
                ticket.first_response_at = ticket.created_at + timedelta(hours=random.randint(1, 3))
                update_fields.append("first_response_at")
            if final_status in ("resolved", "closed") and ticket.resolved_at:
                # résoudre dans les délais pour la majorité (2 dépassements volontaires)
                created = ticket.created_at
                if idx in (6, 21):
                    ticket.resolution_breached = True
                    ticket.resolved_at = created + timedelta(hours=60)
                else:
                    ticket.resolved_at = created + timedelta(hours=random.randint(2, 20))
                    ticket.resolution_breached = False
                ticket.closed_at = ticket.resolved_at + timedelta(hours=2) if final_status == "closed" else None
                update_fields += ["resolved_at", "closed_at", "resolution_breached"]
            if final_status == "closed" and csat:
                CSAT.objects.get_or_create(ticket=ticket, defaults={"user": requester, "score": csat, "comment": "Merci pour la prise en charge."})
                ticket.satisfaction_score = csat
                update_fields.append("satisfaction_score")
            if update_fields:
                ticket.save(update_fields=update_fields)
            tickets.append(ticket)

        # Commentaires et notes internes sur quelques tickets
        for ticket in tickets[:12]:
            TicketComment.objects.create(ticket=ticket, author=ticket.requester, body=random.choice(comment_pool[:4]), is_internal=False)
            if ticket.assignee:
                TicketComment.objects.create(ticket=ticket, author=ticket.assignee, body=random.choice(comment_pool[1:]), is_internal=False)
                TicketComment.objects.create(ticket=ticket, author=ticket.assignee, body="Note interne : vérifier l'historique des interventions sur le poste.", is_internal=True)

        # Relations
        TicketRelation.objects.get_or_create(from_ticket=tickets[1], to_ticket=tickets[0], relation_type="related", defaults={"created_by": n3})
        TicketRelation.objects.get_or_create(from_ticket=tickets[3], to_ticket=tickets[1], relation_type="related", defaults={"created_by": n3})

        # ---------- Problèmes ----------
        prob_vpn = Problem.objects.create(
            number="PB-0001", title="Instabilité du service VPN (déconnexions / authentifications échouées)",
            description="Plusieurs incidents récurrents concernent le client VPN : erreurs d'authentification et déconnexions intempestives depuis la mise à jour du routeur.",
            status="known_error", priority="high", category=cats["Réseau"], owner=n3, created_by=n3,
            root_cause="Le routeur VPN a été mis à jour avec un firmware introduisant une fuite de session sur les tunnels IPsec.",
            workaround="Redémarrer le service VPN sur le concentrateur et demander aux utilisateurs de se reconnecter.",
        )
        prob_print = Problem.objects.create(
            number="PB-0002", title="Bourrages et blocages récurrents sur les imprimantes réseau",
            description="Trois incidents d'impression bloquée ont été signalés sur des imprimantes réseau différentes.",
            status="investigating", priority="normal", category=cats["Matériel"], owner=n2, created_by=n2,
            root_cause="", workaround="Vider la file d'impression et redémarrer le service spouleur.",
        )
        for t in [tickets[0], tickets[1], tickets[2], tickets[3]]:
            t.problem = prob_vpn
            t.save(update_fields=["problem"])
        for t in [tickets[5], tickets[6], tickets[7]]:
            t.problem = prob_print
            t.save(update_fields=["problem"])

        # ---------- Changements ----------
        cab = CABMeeting.objects.create(title="CAB hebdomadaire", date=now + timedelta(days=3), notes="Revue des changements planifiés.", created_by=manager)
        ch1 = ChangeRequest.objects.create(
            number="CH-0001", title="Mise à jour du firmware du concentrateur VPN",
            description="Application du correctif firmware corrigeant la fuite de session IPsec identifiée dans le problème PB-0001.",
            change_type="normal", status="scheduled", risk_level="medium",
            risk_analysis="Risque d'interruption de 15 minutes pour les utilisateurs nomades sur la plage planifiée.",
            impact_description="Impact sur tous les utilisateurs du VPN (environ 120 personnes) pendant 15 minutes.",
            implementation_plan="1. Sauvegarde de la configuration.\n2. Application du firmware.\n3. Tests de connexion VPN.\n4. Communication aux utilisateurs.",
            rollback_plan="Restaurer la sauvegarde de configuration et réinstaller le firmware précédent (durée estimée : 20 minutes).",
            planned_start=now + timedelta(days=5, hours=2), planned_end=now + timedelta(days=5, hours=4),
            requester=n3, implementer=n3, category=cats["Réseau"], cab_meeting=cab,
        )
        ChangeApproval.objects.create(change=ch1, approver=manager, decision="approved", comment="OK pour la plage du samedi.", decided_at=now - timedelta(days=1))
        ChangeApproval.objects.create(change=ch1, approver=itsm_admin, decision="approved", comment="Validé.", decided_at=now - timedelta(days=1))
        ch2 = ChangeRequest.objects.create(
            number="CH-0002", title="Déploiement du nouveau client VPN",
            description="Déploiement du nouveau client VPN sur les postes nomades pour corriger les déconnexions répétées.",
            change_type="normal", status="pending_approval", risk_level="high",
            risk_analysis="Risque de compatibilité avec les anciens profils VPN.",
            impact_description="Environ 80 postes nomades, déploiement progressif par service.",
            implementation_plan="Déploiement via l'outil de gestion de parc, vague 1 : IT, vague 2 : Finance, vague 3 : Commercial.",
            rollback_plan="Désinstaller le nouveau client et réinstaller l'ancienne version via le catalogue logiciel.",
            planned_start=now + timedelta(days=10), planned_end=now + timedelta(days=12),
            requester=n3, implementer=n3, category=cats["Réseau"], cab_meeting=cab,
        )
        ChangeApproval.objects.create(change=ch2, approver=manager, decision="pending")
        ChangeApproval.objects.create(change=ch2, approver=itsm_admin, decision="pending")
        ch3 = ChangeRequest.objects.create(
            number="CH-0003", title="Redémarrage planifié du serveur de fichiers",
            description="Installation des correctifs de sécurité et redémarrage du serveur de fichiers.",
            change_type="standard", status="completed", risk_level="low",
            risk_analysis="Changement standard déjà réalisé plusieurs fois sans incident.",
            impact_description="Indisponibilité de 10 minutes des partages de fichiers.",
            implementation_plan="Fenêtre du mercredi 22h-23h.",
            rollback_plan="Restauration du snapshot de la VM en cas d'échec.",
            planned_start=now - timedelta(days=4), planned_end=now - timedelta(days=4, hours=-2),
            actual_start=now - timedelta(days=4), actual_end=now - timedelta(days=4, hours=-2),
            requester=n3, implementer=n3, category=cats["Réseau"],
        )
        tickets[27].change = ch3
        tickets[27].save(update_fields=["change"])
        tickets[28].change = ch2
        tickets[28].save(update_fields=["change"])

        # ---------- Base de connaissances ----------
        kb_cats = {name: KBCategory.objects.get_or_create(name=name)[0] for name in ["Réseau & VPN", "Messagerie", "Matériel", "Logiciels", "Procédures IT", "FAQ"]}
        articles = [
            ("Comment se connecter au VPN de l'entreprise", "Guide pas à pas de connexion au client VPN.", "1. Ouvrez le client VPN.\n2. Saisissez votre identifiant (prénom.nom) et votre mot de passe.\n3. Validez le code MFA si demandé.\n4. Vérifiez que l'icône VPN indique « Connecté ».\n\nEn cas d'échec, vérifiez que votre mot de passe n'a pas été modifié récemment, puis réessayez.", "Réseau & VPN", True, ["vpn", "connexion", "guide"], 5),
            ("VPN : que faire en cas d'erreur d'authentification ?", "Vérifier le mot de passe, le cache d'identifiants et le service.", "Si le VPN affiche « authentication failed » :\n\n1. Vérifiez que vous utilisez votre mot de passe de compte domaine (pas le code PIN).\n2. Si votre mot de passe a changé récemment, reconnectez-vous d'abord au poste sur le réseau interne.\n3. Supprimez les identifiants enregistrés dans Windows (Gestionnaire d'identifiants).\n4. Redémarrez le client VPN.\n\nSi le problème persiste, déclarez un incident en précisant l'heure exacte et le message d'erreur.", "Réseau & VPN", True, ["vpn", "authentification", "mot de passe"], 3),
            ("Résoudre un bourrage papier sur l'imprimante réseau", "Procédure de déblocage et redémarrage du spouleur.", "1. Annulez le travail en cours sur le panneau de l'imprimante.\n2. Ouvrez les capots et retirez le papier coincé.\n3. Éteignez puis rallumez l'imprimante.\n4. Sur le poste : ouvrez « Services » et redémarrez « Spouleur d'impression ».\n5. Relancez un test d'impression.", "Matériel", True, ["imprimante", "bourrage", "spouleur"], 2),
            ("Réinitialiser son mot de passe Windows", "Procédure en libre-service via le portail.", "Vous pouvez réinitialiser votre mot de passe :\n\n1. Sur l'écran de connexion, cliquez sur « Mot de passe oublié ».\n2. Ou utilisez le portail Helpdesk : « Mot de passe oublié » sur la page de connexion.\n3. Suivez le lien reçu par email.\n\nSi vous n'avez plus accès à votre boîte mail, contactez le support N1.", "Procédures IT", True, ["mot de passe", "réinitialisation", "windows"], 2),
            ("Configurer Outlook sur un nouveau poste", "Ajout d'un compte Microsoft 365 dans Outlook.", "1. Ouvrez Outlook, cliquez sur « Fichier » puis « Ajouter un compte ».\n2. Saisissez votre adresse email professionnelle.\n3. Laissez Outlook détecter les paramètres automatiquement.\n4. Authentifiez-vous via la fenêtre Microsoft 365.", "Messagerie", True, ["outlook", "messagerie", "configuration"], 1),
            ("Procédure interne : gestion des incidents majeurs", "Rôles, communication et escalade en cas d'incident majeur.", "Un incident majeur est déclaré lorsqu'un service critique est indisponible pour plus de 30 % des utilisateurs.\n\n1. L'agent N1 qualifie l'incident majeur et alerte le responsable support.\n2. Le responsable support ouvre une cellule de crise et communique toutes les 30 minutes.\n3. Un problème et un changement sont créés si nécessaire.\n4. Le post-mortem est rédigé sous 5 jours ouvrés.", "Procédures IT", False, ["incident majeur", "procédure", "escalade"], 1),
            ("Matrice d'escalade N1 / N2 / N3", "Quand et comment escalader un ticket.", "Escalade vers N2 : après 30 minutes sans résolution sur un incident haute priorité, ou dès que le sujet touche une application métier.\n\nEscalade vers N3 : infrastructure, serveurs, réseau cœur, sécurité.\n\nToute escalade est tracée par une note interne dans le ticket.", "Procédures IT", False, ["escalade", "n1", "n2", "n3"], 0),
            ("FAQ : comment déclarer un incident ?", "Questions fréquentes sur le portail utilisateur.", "Rendez-vous sur le portail Helpdesk, cliquez sur « Déclarer un incident », remplissez le titre, la description et l'urgence. Vous pouvez joindre une capture d'écran. Un numéro de ticket vous est communiqué immédiatement et vous êtes notifié à chaque étape.", "FAQ", True, ["faq", "portail", "ticket"], 0),
        ]
        for title, summary, body, cat_name, is_public, tags, _ in articles:
            Article.objects.get_or_create(title=title, defaults={
                "summary": summary, "body": body, "category": kb_cats[cat_name], "author": itsm_admin,
                "is_public": is_public, "status": "published", "tags": tags, "views": random.randint(10, 120),
                "helpful_count": random.randint(2, 20), "not_helpful_count": random.randint(0, 3),
            })

        # ---------- Parc informatique ----------
        asset_specs = [
            ("PC-ALICE-01", "Ordinateur portable Dell Latitude 5540", "computer", "Dell", "Latitude 5540", "DL5540-AL-001", "in_use", "Siège - 3e étage", alice, "Finance"),
            ("PC-BRUNO-01", "Ordinateur portable HP EliteBook 840", "computer", "HP", "EliteBook 840 G10", "HP840-BR-002", "in_use", "Site production", bruno, "Production"),
            ("PC-CHLOE-01", "Ordinateur portable Lenovo ThinkPad T14", "computer", "Lenovo", "ThinkPad T14", "LN14-CH-003", "in_use", "Siège - 2e étage", chloe, "Ressources Humaines"),
            ("PC-DAVID-01", "Ordinateur portable Dell XPS 13", "computer", "Dell", "XPS 13", "DLXPS-DA-004", "in_use", "Siège - 1er étage", david, "Commercial"),
            ("PC-STOCK-05", "Ordinateur portable Dell Latitude 5440 (stock)", "computer", "Dell", "Latitude 5440", "DL5440-ST-005", "in_stock", "Magasin IT", None, None),
            ("IMP-2E-01", "Imprimante réseau HP LaserJet M428", "printer", "HP", "LaserJet M428", "HPM428-2E-001", "in_use", "Siège - 2e étage", None, None),
            ("IMP-COMPTA-01", "Imprimante multifonction Canon iR2625", "printer", "Canon", "iR2625", "CN2625-CO-002", "maintenance", "Siège - 3e étage", None, "Finance"),
            ("SRV-FILES-01", "Serveur de fichiers Windows Server 2022", "server", "Dell", "PowerEdge R650", "DLR650-SF-001", "in_use", "Datacenter salle A", None, "IT"),
            ("SRV-ERP-01", "Serveur applicatif ERP", "server", "HPE", "ProLiant DL380 Gen10", "HP380-ERP-002", "in_use", "Datacenter salle A", None, "IT"),
            ("SW-CORE-01", "Switch cœur Cisco Catalyst 9300", "network", "Cisco", "Catalyst 9300", "C9300-SW-001", "in_use", "Datacenter salle A", None, "IT"),
            ("FW-EDGE-01", "Pare-feu Fortinet FortiGate 100F", "network", "Fortinet", "FortiGate 100F", "FG100F-ED-001", "in_use", "Datacenter salle A", None, "IT"),
            ("LIC-M365", "Microsoft 365 E3 (licences)", "software", "Microsoft", "Microsoft 365 E3", None, "in_use", "Contrat cloud", None, "IT"),
            ("LIC-ADOBE", "Adobe Acrobat Pro DC (licences)", "software", "Adobe", "Acrobat Pro DC", None, "in_use", "Contrat cloud", None, None),
            ("LIC-PROJECT", "Microsoft Project Plan 3", "software", "Microsoft", "Project Plan 3", None, "in_use", "Contrat cloud", None, None),
        ]
        assets = []
        for idx, (tag, name, atype, maker, model, serial, status, loc, user, dept) in enumerate(asset_specs):
            asset, created = Asset.objects.get_or_create(asset_tag=tag, defaults={
                "name": name, "asset_type": atype, "manufacturer": maker, "model": model,
                "serial_number": serial, "status": status, "location": loc, "assigned_to": user,
                "vendor": maker, "criticality": "critical" if atype in ("server", "network") else "normal",
                "department": departments.get(dept) if dept else None,
                "purchase_date": date(year - 1, 3, 15) + timedelta(days=idx * 20),
                "warranty_end": date(year + 1, 3, 15) + timedelta(days=idx * 20),
            })
            if atype == "software":
                asset.license_seats = 250 if tag == "LIC-M365" else 25
                asset.license_expires = date(year, 12, 31)
                asset.license_key = f"XXXXX-XXXXX-XXXXX-{idx:04d}"
                asset.save()
            if created:
                AssetHistory.objects.create(asset=asset, actor=admin, action="created", note=f"Actif créé : {name}")
                if user:
                    AssetAssignment.objects.create(asset=asset, user=user, note="Affectation initiale")
                    AssetHistory.objects.create(asset=asset, actor=admin, action="assigned", note=f"Affecté à {user.get_full_name()}")
            assets.append(asset)
        # dépendances CMDB de démonstration
        by_tag = {a.asset_tag: a for a in assets}
        for source, target, rtype, note in [
            ("SRV-FILES-01", "SW-CORE-01", "depends_on", "Réseau cœur du datacenter"),
            ("SRV-ERP-01", "SW-CORE-01", "depends_on", "Réseau cœur du datacenter"),
            ("SW-CORE-01", "FW-EDGE-01", "connects_to", "Passerelle de sortie"),
            ("LIC-M365", "SRV-ERP-01", "runs_on", "Intégration annuaire"),
        ]:
            if source in by_tag and target in by_tag:
                AssetRelation.objects.get_or_create(
                    asset=by_tag[source], related_asset=by_tag[target], relation_type=rtype,
                    defaults={"note": note, "created_by": admin},
                )
        # liens actifs <-> tickets
        tickets[8].assets.add(assets[3])   # écran noir -> PC David
        tickets[5].assets.add(assets[5])   # imprimante -> IMP-2E-01
        tickets[6].assets.add(assets[5])
        tickets[3].assets.add(assets[10])  # VPN -> pare-feu

        # ---------- Notifications de bienvenue ----------
        for user in [admin, manager, n3, alice]:
            Notification.objects.get_or_create(user=user, title="Bienvenue sur Helpdesk ITSM",
                                              defaults={"message": "Le jeu de données de démonstration est prêt.", "kind": "info", "link": "/"})

        self.stdout.write(self.style.SUCCESS(
            f"Démo créée : {User.objects.count()} utilisateurs, {Ticket.objects.count()} tickets, "
            f"{Category.objects.count()} catégories, {Team.objects.count()} équipes, "
            f"{Problem.objects.count()} problèmes, {ChangeRequest.objects.count()} changements, "
            f"{Article.objects.count()} articles, {Asset.objects.count()} actifs."
        ))
        self.stdout.write(f"Mot de passe de tous les comptes de démonstration : {PASSWORD}")

    def _reset(self):
        """Supprime les données métier et les comptes de démo (pas les tables)."""
        Ticket.objects.all().delete()
        Problem.objects.all().delete()
        ChangeRequest.objects.all().delete()
        CABMeeting.objects.all().delete()
        Article.objects.all().delete()
        KBCategory.objects.all().delete()
        Asset.objects.all().delete()
        SLAPolicy.objects.all().delete()
        Category.objects.all().delete()
        Calendar.objects.all().delete()
        Notification.objects.all().delete()
        for user in User.objects.all():
            if user.email.endswith("@helpdesk.local"):
                user.delete()
        Team.objects.all().delete()
        Department.objects.all().delete()
        Skill.objects.all().delete()
        self.stdout.write("Données précédentes supprimées.")
