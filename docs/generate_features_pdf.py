#!/usr/bin/env python3
"""Génère docs/PRESENTATION_FONCTIONNALITES.pdf (présentation complète des fonctions)."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

BASE_DIR = Path(__file__).resolve().parent
OUTPUT = BASE_DIR / "PRESENTATION_FONCTIONNALITES.pdf"
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")

pdfmetrics.registerFont(TTFont("DV", FONT_DIR / "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-Bold", FONT_DIR / "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DV-Italic", FONT_DIR / "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DV-BoldItalic", FONT_DIR / "DejaVuSans-BoldOblique.ttf"))
pdfmetrics.registerFont(TTFont("DV-Mono", FONT_DIR / "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-Bold", italic="DV-Italic", boldItalic="DV-BoldItalic")

TEAL = colors.HexColor("#1f7d78")
TEAL_DARK = colors.HexColor("#145956")
TEAL_LIGHT = colors.HexColor("#e6f2f1")
INK = colors.HexColor("#0d1f1e")
INK_SOFT = colors.HexColor("#143a37")
CANVAS = colors.HexColor("#f4f4ef")
PAPER = colors.HexColor("#ffffff")
ZINC = colors.HexColor("#52525b")
ZINC_LIGHT = colors.HexColor("#e4e4e7")
AMBER = colors.HexColor("#b45309")
AMBER_BG = colors.HexColor("#fef3c7")
RED = colors.HexColor("#b91c1c")
RED_BG = colors.HexColor("#fee2e2")
BLUE = colors.HexColor("#1d4ed8")
BLUE_BG = colors.HexColor("#dbeafe")
GREEN = colors.HexColor("#15803d")
GREEN_BG = colors.HexColor("#dcfce7")

PAGE_W, PAGE_H = A4
MARGIN_X = 17 * mm
TOP = 23 * mm
BOTTOM = 18 * mm

# --------------------------------------------------------------------------- styles
ss = getSampleStyleSheet()
S = {}
S["H1"] = ParagraphStyle(
    "H1", fontName="DV-Bold", fontSize=18, leading=22, textColor=INK,
    spaceBefore=4, spaceAfter=4, keepWithNext=True,
)
S["H2"] = ParagraphStyle(
    "H2", fontName="DV-Bold", fontSize=11.5, leading=15, textColor=TEAL_DARK,
    spaceBefore=9, spaceAfter=3, keepWithNext=True,
)
S["H3"] = ParagraphStyle(
    "H3", fontName="DV-Bold", fontSize=10, leading=13, textColor=INK,
    spaceBefore=6, spaceAfter=2, keepWithNext=True,
)
S["Body"] = ParagraphStyle(
    "Body", fontName="DV", fontSize=9.3, leading=13.4, textColor=colors.HexColor("#27272a"),
    spaceAfter=5, alignment=TA_LEFT,
)
S["BodySmall"] = ParagraphStyle(
    "BodySmall", parent=S["Body"], fontSize=8.3, leading=11.5,
)
S["Lead"] = ParagraphStyle(
    "Lead", parent=S["Body"], fontSize=10, leading=14.6, textColor=INK_SOFT, spaceAfter=8,
)
S["Bullet"] = ParagraphStyle(
    "Bullet", parent=S["Body"], leftIndent=13, bulletIndent=3, spaceAfter=2.2,
)
S["TableHead"] = ParagraphStyle(
    "TableHead", fontName="DV-Bold", fontSize=8.3, leading=10.8, textColor=PAPER,
)
S["TableCell"] = ParagraphStyle(
    "TableCell", fontName="DV", fontSize=8.4, leading=11.4, textColor=colors.HexColor("#27272a"),
)
S["TableCellBold"] = ParagraphStyle(
    "TableCellBold", fontName="DV-Bold", fontSize=8.4, leading=11.4, textColor=INK,
)
S["TableCellMono"] = ParagraphStyle(
    "TableCellMono", fontName="DV-Mono", fontSize=8.0, leading=11, textColor=INK,
)
S["CalloutTitle"] = ParagraphStyle(
    "CalloutTitle", fontName="DV-Bold", fontSize=8.8, leading=12, textColor=INK, spaceAfter=1.5,
)
S["CalloutBody"] = ParagraphStyle(
    "CalloutBody", fontName="DV", fontSize=8.7, leading=12.2, textColor=colors.HexColor("#27272a"),
)
S["CoverKicker"] = ParagraphStyle(
    "CoverKicker", fontName="DV-Bold", fontSize=9.5, leading=13, textColor=colors.HexColor("#8ad3cd"),
)
S["CoverTitle"] = ParagraphStyle(
    "CoverTitle", fontName="DV-Bold", fontSize=38, leading=44, textColor=PAPER,
)
S["CoverSub"] = ParagraphStyle(
    "CoverSub", fontName="DV", fontSize=21, leading=27, textColor=colors.HexColor("#8ad3cd"),
)
S["CoverText"] = ParagraphStyle(
    "CoverText", fontName="DV", fontSize=10.5, leading=16, textColor=colors.HexColor("#d7e7e5"),
)
S["TOCTitle"] = ParagraphStyle(
    "TOCTitle", fontName="DV-Bold", fontSize=17, leading=22, textColor=INK, spaceAfter=8,
)
S["TOC1"] = ParagraphStyle(
    "TOC1", fontName="DV", fontSize=9.8, leading=15.5, textColor=colors.HexColor("#27272a"),
)

# --------------------------------------------------------------------------- helpers
def esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def P(text, style="Body"):
    return Paragraph(text, S[style])


def H1(text):
    number, title = text.split(" ", 1)
    table = Table(
        [[Paragraph(f"<font color='#1f7d78'>{esc(number)}</font>&nbsp;&nbsp;{esc(title)}", S["H1"])]],
        colWidths=[PAGE_W - 2 * MARGIN_X],
    )
    table.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, -1), 1.2, TEAL),
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
    ]))
    # Le paragraphe interne porte le style H1 pour le sommaire/plan.
    return table


def H2(text):
    return Paragraph(esc(text), S["H2"])


def H3(text):
    return Paragraph(esc(text), S["H3"])


def Bullets(items, style="Bullet"):
    return [Paragraph(item, S[style], bulletText="•") for item in items]


def Numbered(items):
    out = []
    for i, item in enumerate(items, 1):
        st = ParagraphStyle(f"num{i}", parent=S["Bullet"], leftIndent=17, bulletIndent=1)
        out.append(Paragraph(item, st, bulletText=f"{i}."))
    return out


def TableBox(headers, rows, widths, mono_cols=()):
    data = [[Paragraph(esc(h), S["TableHead"]) for h in headers]]
    for row in rows:
        cells = []
        for idx, cell in enumerate(row):
            st = "TableCellMono" if idx in mono_cols else "TableCell"
            cells.append(Paragraph(cell, S[st]))
        data.append(cells)
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("TEXTCOLOR", (0, 0), (-1, 0), PAPER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5.5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, ZINC_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, ZINC_LIGHT),
    ]
    for r in range(1, len(data)):
        if r % 2 == 0:
            style.append(("BACKGROUND", (0, r), (-1, r), CANVAS))
    t.setStyle(TableStyle(style))
    return t


def Callout(title, body, tone="teal"):
    palette = {
        "teal": (TEAL_LIGHT, TEAL),
        "amber": (AMBER_BG, AMBER),
        "red": (RED_BG, RED),
        "blue": (BLUE_BG, BLUE),
        "green": (GREEN_BG, GREEN),
    }
    bg, border = palette[tone]
    data = [[Paragraph(esc(title), S["CalloutTitle"])], [Paragraph(body, S["CalloutBody"])]]
    t = Table(data, colWidths=[PAGE_W - 2 * MARGIN_X])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
        ("TOPPADDING", (0, 1), (-1, 1), 0),
    ]))
    return t


def Cards(items):
    """Grille de mini-cartes (titre, description) sur 2 colonnes."""
    cells = []
    for title, desc, tone in items:
        palette = {
            "teal": (TEAL_LIGHT, TEAL_DARK),
            "amber": (AMBER_BG, AMBER),
            "blue": (BLUE_BG, BLUE),
            "green": (GREEN_BG, GREEN),
            "red": (RED_BG, RED),
            "neutral": (CANVAS, INK),
        }
        bg, fg = palette[tone]
        inner = Table(
            [[Paragraph(f"<b>{esc(title)}</b>", ParagraphStyle("ct", parent=S["Body"], fontSize=9.2, leading=12, textColor=fg, spaceAfter=2))],
             [Paragraph(desc, ParagraphStyle("cd", parent=S["Body"], fontSize=8.3, leading=11.4, spaceAfter=0))]],
            colWidths=[(PAGE_W - 2 * MARGIN_X - 10) / 2 - 8],
        )
        inner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("BOTTOMPADDING", (0, -1), (-1, -1), 7),
            ("TOPPADDING", (0, 1), (-1, 1), 0),
        ]))
        cells.append(inner)
    rows = []
    for i in range(0, len(cells), 2):
        left = cells[i]
        right = cells[i + 1] if i + 1 < len(cells) else ""
        rows.append([left, right])
    t = Table(rows, colWidths=[(PAGE_W - 2 * MARGIN_X) / 2, (PAGE_W - 2 * MARGIN_X) / 2], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def SpacerH(h=4):
    return Spacer(1, h * mm)


def PageBreakSafe():
    from reportlab.platypus import PageBreak
    return PageBreak()


# --------------------------------------------------------------------------- doc template
class HelpdeskDoc(BaseDocTemplate):
    def __init__(self, filename, **kwargs):
        BaseDocTemplate.__init__(
            self, filename, pagesize=A4,
            leftMargin=MARGIN_X, rightMargin=MARGIN_X,
            topMargin=TOP, bottomMargin=BOTTOM,
            title="Helpdesk ITSM — Présentation des fonctionnalités",
            author="Helpdesk ITSM",
            subject="Présentation fonctionnelle de la plateforme ITSM",
            **kwargs,
        )
        cover_frame = Frame(0, 0, PAGE_W, PAGE_H, id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        content_frame = Frame(
            MARGIN_X, BOTTOM, PAGE_W - 2 * MARGIN_X, PAGE_H - TOP - BOTTOM, id="content",
            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
        )
        self.addPageTemplates([
            PageTemplate(id="cover", frames=[cover_frame], onPage=self._draw_cover),
            PageTemplate(id="content", frames=[content_frame], onPage=self._draw_content_page),
        ])

    def _draw_cover(self, canv, doc):
        canv.saveState()
        canv.setFillColor(INK)
        canv.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
        # bandes graphiques
        canv.setFillColor(TEAL)
        canv.rect(0, PAGE_H - 9, PAGE_W, 9, fill=1, stroke=0)
        canv.setFillColor(colors.HexColor("#12302e"))
        canv.circle(PAGE_W - 45 * mm, PAGE_H - 88 * mm, 74 * mm, fill=1, stroke=0)
        canv.setFillColor(colors.HexColor("#102a28"))
        canv.circle(PAGE_W - 68 * mm, PAGE_H - 62 * mm, 46 * mm, fill=1, stroke=0)
        canv.restoreState()

    def _draw_content_page(self, canv, doc):
        canv.saveState()
        # Header
        canv.setFillColor(INK)
        canv.setFont("DV-Bold", 7.8)
        canv.drawString(MARGIN_X, PAGE_H - 12.5 * mm, "HELPDESK ITSM")
        canv.setFillColor(ZINC)
        canv.setFont("DV", 7.8)
        canv.drawString(MARGIN_X + 25 * mm, PAGE_H - 12.5 * mm, "Présentation des fonctionnalités")
        canv.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 12.5 * mm, "Version 1.0 · Décembre 2026")
        canv.setStrokeColor(ZINC_LIGHT)
        canv.setLineWidth(0.5)
        canv.line(MARGIN_X, PAGE_H - 15 * mm, PAGE_W - MARGIN_X, PAGE_H - 15 * mm)
        # Footer
        canv.setStrokeColor(ZINC_LIGHT)
        canv.line(MARGIN_X, 12.5 * mm, PAGE_W - MARGIN_X, 12.5 * mm)
        canv.setFont("DV", 7.5)
        canv.setFillColor(ZINC)
        canv.drawString(MARGIN_X, 8.5 * mm, "Document fonctionnel — Helpdesk ITSM")
        canv.drawRightString(PAGE_W - MARGIN_X, 8.5 * mm, f"Page {doc.page}")
        canv.restoreState()

    def afterFlowable(self, flowable):
        # Table H1 : premier paragraphe avec style H1 -> entrée de sommaire.
        if isinstance(flowable, Table):
            try:
                inner = flowable._cellvalues[0][0]
            except Exception:
                return
            if isinstance(inner, Paragraph) and inner.style.name == "H1":
                text = inner.getPlainText().replace("\u00a0", " ")
                key = f"h{self.seq.nextf('heading')}"
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(text, key, level=0, closed=False)
                self.notify("TOCEntry", (0, text, self.page, key))


# --------------------------------------------------------------------------- content
story = []

# ---------------- COVER
cover = []
cover.append(Spacer(1, 52 * mm))
cover.append(Paragraph("DOCUMENT FONCTIONNEL · PLATEFORME ITSM / ITIL 4", S["CoverKicker"]))
cover.append(Spacer(1, 5 * mm))
cover.append(Paragraph("Helpdesk ITSM", S["CoverTitle"]))
cover.append(Spacer(1, 2 * mm))
cover.append(Paragraph("Présentation des fonctionnalités", S["CoverSub"]))
cover.append(Spacer(1, 7 * mm))
cover.append(Paragraph(
    "La plateforme complète pour centraliser le support informatique :<br/>"
    "incidents, demandes, problèmes, changements, SLA, parc IT,<br/>"
    "base de connaissances, email entrant, IA d'assistance et reporting.",
    S["CoverText"],
))
cover.append(Spacer(1, 12 * mm))

modules = [
    "Tickets & workflow", "Portail & catalogue", "SLA & calendriers", "Problèmes",
    "Changements & CAB", "Base de connaissances", "Parc IT & CMDB", "Email entrant",
    "Notifications", "Assistant IA", "Dashboard & exports", "Sécurité & audit",
]
chip_w, chip_h, gap = 50 * mm, 9 * mm, 4 * mm
start_x = 52 * mm
start_y = 104 * mm
chip = Table([[""]], colWidths=[1])
for idx, name in enumerate(modules):
    col = idx % 3
    row = idx // 3
    x = start_x + col * (chip_w + gap)
    y = start_y - row * (chip_h + gap)
    bg = colors.HexColor("#163b38") if idx % 2 == 0 else colors.HexColor("#1b4542")
    chip_style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#2a615c")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ])
    t = Table([[Paragraph(esc(name), ParagraphStyle("chip", fontName="DV-Bold", fontSize=7.8, leading=10, textColor=colors.HexColor("#e2f4f2")))]], colWidths=[chip_w])
    t.setStyle(chip_style)
    cover.append(Spacer(1, 0))  # no-op
    # positionnement absolu via un flowable dessiné
    class Chip:
        pass

# Les chips sont dessinés directement en fond de page via un flowable personnalisé.
from reportlab.platypus import Flowable


class CoverChips(Flowable):
    def __init__(self, items, width, height):
        Flowable.__init__(self)
        self.items = items
        self.width = width
        self.height = height

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        canv = self.canv
        chip_w, chip_h, gap = 50 * mm, 9 * mm, 4 * mm
        start_x = 0
        start_y = self.height - chip_h
        for idx, name in enumerate(self.items):
            col = idx % 3
            row = idx // 3
            x = start_x + col * (chip_w + gap)
            y = start_y - row * (chip_h + gap)
            bg = colors.HexColor("#163b38") if idx % 2 == 0 else colors.HexColor("#1b4542")
            canv.setFillColor(bg)
            canv.roundRect(x, y, chip_w, chip_h, 2.2 * mm, fill=1, stroke=0)
            canv.setStrokeColor(colors.HexColor("#2a615c"))
            canv.setLineWidth(0.5)
            canv.roundRect(x, y, chip_w, chip_h, 2.2 * mm, fill=0, stroke=1)
            canv.setFillColor(colors.HexColor("#e2f4f2"))
            canv.setFont("DV-Bold", 7.7)
            canv.drawString(x + 8, y + 3.0 * mm, name)


cover.append(CoverChips(modules, PAGE_W - 2 * 30 * mm, 59 * mm))
cover.append(Spacer(1, 70 * mm))
cover.append(Paragraph(
    "Version 1.0 &nbsp;·&nbsp; Décembre 2026 &nbsp;·&nbsp; Django REST · PostgreSQL · Redis / Celery · React · Docker Compose",
    ParagraphStyle("CoverFoot", fontName="DV", fontSize=8, leading=12, textColor=colors.HexColor("#9fbfbc")),
))
story.extend(cover)
story.append(NextPageTemplate("content"))
story.append(PageBreakSafe())

# ---------------- ABOUT + TOC
story.append(Paragraph("À propos de ce document", S["TOCTitle"]))
story.append(P("Ce document présente l'ensemble des fonctionnalités offertes par <b>Helpdesk ITSM</b>, "
               "application web professionnelle de gestion des services informatiques alignée sur les bonnes pratiques ITIL 4. "
               "Il s'adresse aux décideurs, aux équipes support et aux administrateurs qui souhaitent comprendre le périmètre "
               "fonctionnel de la solution, ses rôles, ses intégrations et ses garanties de sécurité."))
story.append(P("Helpdesk ITSM couvre le cycle de vie complet d'une demande : réception (portail, email, téléphone), "
               "qualification, affectation, traitement, respect des SLA, résolution, clôture, évaluation de la satisfaction, "
               "et capitalisation dans la base de connaissances. Il ajoute la gestion des problèmes, des changements, du parc "
               "informatique (CMDB), l'assistance par intelligence artificielle et le pilotage par indicateurs."))
story.append(Callout(
    "Ce que vous trouverez dans ce document",
    "Une synthèse par domaine : tickets et workflow ITIL, portail et catalogue de services, SLA, problèmes et changements, "
    "base de connaissances, parc informatique et CMDB, email entrant, notifications, IA d'assistance, reporting et exports, "
    "expérience utilisateur, administration, architecture et sécurité.",
    "teal",
))
story.append(SpacerH(5))
story.append(Paragraph("Sommaire", S["TOCTitle"]))
toc = TableOfContents()
toc.levelStyles = [S["TOC1"]]
toc.dotsMinLevel = 0
story.append(toc)
story.append(PageBreakSafe())

# ---------------- 1. VUE D'ENSEMBLE
story.append(H1("1. Vue d'ensemble"))
story.append(P("Helpdesk ITSM est une plateforme centralisée de support et de gestion des services. Du collaborateur qui déclare "
               "une panne jusqu'au responsable qui suit les engagements de service, chaque profil dispose d'une interface adaptée "
               "à ses missions et de droits strictement limités à son périmètre.", "Lead"))
story.append(H2("1.1 Bénéfices clés"))
story.append(Cards([
    ("Support unifié", "Tickets, emails, portail et catalogue de services réunis dans une seule file de traitement.", "teal"),
    ("Pilotage par les SLA", "Échéances de prise en charge et de résolution calculées sur des calendriers ouvrés, alertes et dépassements.", "blue"),
    ("Processus ITIL 4", "Workflow complet en 8 statuts, gestion des problèmes, des changements et des incidents majeurs.", "teal"),
    ("Vision système (CMDB)", "Parc informatique, dépendances entre actifs et analyse d'impact avant incident ou changement.", "green"),
    ("Expérience utilisateur", "Portail libre-service, catalogue avec formulaires dynamiques, assistant IA et suivi transparent.", "blue"),
    ("Sécurité et traçabilité", "8 rôles RBAC, JWT + MFA optionnelle, journal d'audit et contrôle des pièces jointes.", "amber"),
]))
story.append(SpacerH(1))
story.append(H2("1.2 Profils utilisateurs"))
story.append(TableBox(
    ["Profil", "Utilisation principale"],
    [
        ["<b>Demandeur / collaborateur</b>", "Déclarer un incident ou une demande depuis le portail ou le catalogue, suivre ses tickets, répondre, joindre des fichiers, rouvrir, évaluer le support (CSAT)."],
        ["<b>Agent N1 / N2 / N3</b>", "Prendre en charge et traiter les tickets, commenter, appliquer les transitions du workflow, consulter le parc, résoudre et clôturer."],
        ["<b>Responsable support</b>", "Superviser les équipes, la charge et les SLA, réaffecter, gérer problèmes et changements, exploiter les rapports."],
        ["<b>Administrateur ITSM</b>", "Configurer SLA, équipes, catégories, catalogue de services, utilisateurs, email entrant et consulter l'audit."],
        ["<b>Auditeur</b>", "Consulter les tickets, les rapports et le journal d'audit en lecture seule, sans capacité de modification."],
    ],
    [4.2 * cm, PAGE_W - 2 * MARGIN_X - 4.2 * cm],
))
story.append(SpacerH(4))
story.append(H2("1.3 Périmètre fonctionnel"))
story.append(TableBox(
    ["Domaine", "Fonctions fournies"],
    [
        ["Tickets", "8 statuts, 4 types, priorité / urgence / impact, criticité, incidents majeurs, vues tableau / liste / kanban, fusion, relations, pièces jointes, historique."],
        ["Portail & catalogue", "Libre-service 7j/7, catalogue de services, formulaires dynamiques (7 types de champs), circuit d'approbation, CSAT."],
        ["SLA", "Politiques par priorité et catégorie, calendriers ouvrés, jours fériés, pause / reprise, alertes, conformité."],
        ["Problèmes & changements", "Analyse des causes racines, erreurs connues, détection des récurrences, changements standard / normal / urgent, CAB."],
        ["Connaissances", "Base d'articles publics ou internes, catégories, tags, recherche, votes d'utilité, suggestion contextuelle."],
        ["Parc & CMDB", "Actifs, licences, affectations, cycle de vie, dépendances, analyse d'impact transitive, alertes d'échéance."],
        ["Email entrant", "Création automatique de tickets depuis une boîte IMAP dédiée ou un webhook, réponses par email, réouverture, journal."],
        ["Notifications", "Notification in-app et emails réels à chaque étape (statut, commentaire, résolution…), préférences par utilisateur."],
        ["IA d'assistance", "Classification, priorité, équipe, tickets similaires, articles, résumé, sentiment, assistant conversationnel."],
        ["Reporting", "12+ indicateurs, graphiques interactifs, filtres multi-dimensions, exports CSV, Excel et PDF."],
    ],
    [3.6 * cm, PAGE_W - 2 * MARGIN_X - 3.6 * cm],
))
story.append(SpacerH(3))
story.append(H2("1.4 Parcours type d'un ticket"))
story.extend(Numbered([
    "<b>Réception</b> : le ticket arrive depuis le portail, le catalogue, l'email, l'agent ou l'assistant IA.",
    "<b>Qualification</b> : catégorisation, priorité, urgence, impact, équipe et criticité.",
    "<b>Affectation</b> : manuelle, transfert ou affectation automatique à l'agent le moins chargé.",
    "<b>Traitement</b> : commentaires publics, notes internes, pièces jointes, pause éventuelle du SLA.",
    "<b>Résolution & clôture</b> : résolution, notification du demandeur, fermeture après confirmation.",
    "<b>Suivi</b> : évaluation CSAT, réouverture si besoin, capitalisation en base de connaissances.",
]))
story.append(PageBreakSafe())

# ---------------- 2. ROLES & SECURITE
story.append(H1("2. Rôles, accès et sécurité"))
story.append(P("La plateforme applique un contrôle d'accès basé sur les rôles (RBAC) : chaque rôle dispose d'un ensemble précis de "
               "permissions, contrôlé côté API et reflété dans l'interface.", "Lead"))
story.append(H2("2.1 Les 8 rôles"))
story.append(TableBox(
    ["Rôle", "Périmètre"],
    [
        ["<b>Super Administrateur</b>", "Accès complet à toutes les fonctions, y compris utilisateurs, paramètres, suppression et audit."],
        ["<b>Administrateur ITSM</b>", "Configuration complète : SLA, calendriers, équipes, catalogue, catégories, parc, email entrant, audit."],
        ["<b>Responsable Support</b>", "Supervision des tickets et équipes, agents, problèmes, changements, catalogue, rapports et paramètres."],
        ["<b>Agent Support N1</b>", "Traitement des tickets, commentaires, transitions, affectation, IA, consultation du parc et des rapports."],
        ["<b>Agent Support N2</b>", "Comme N1 + gestion des problèmes, changements, base de connaissances et actifs."],
        ["<b>Agent Support N3</b>", "Comme N2 + approbation des changements, réunions CAB et gestion des calendriers."],
        ["<b>Demandeur</b>", "Portail, catalogue, création et suivi de ses propres tickets, commentaires, pièces jointes, réouverture, CSAT, KB publique."],
        ["<b>Auditeur</b>", "Lecture seule des tickets, problèmes, changements, actifs, rapports, base de connaissances et journal d'audit."],
    ],
    [3.9 * cm, PAGE_W - 2 * MARGIN_X - 3.9 * cm],
))
story.append(SpacerH(4))
story.append(H2("2.2 Authentification et gestion des comptes"))
story.extend(Bullets([
    "<b>Connexion email / mot de passe</b> avec jetons <b>JWT</b> (access + refresh), rotation et liste noire des refresh tokens.",
    "<b>MFA TOTP optionnelle</b> : code à 6 chiffres d'une application d'authentification (Google Authenticator, etc.).",
    "<b>Mot de passe oublié</b> : envoi d'un lien de réinitialisation par email.",
    "<b>Throttling</b> des requêtes d'authentification pour limiter les tentatives abusives.",
    "<b>Sessions</b> : déconnexion, rafraîchissement automatique, contrôle de l'utilisateur actif.",
]))
story.append(H2("2.3 Permissions granulaires et audit"))
story.append(P("Les permissions sont vérifiées sur chaque endpoint et masquent ou autorisent les actions dans l'interface. "
               "Exemples : <font name='DV-Mono'>ticket.view_all</font>, <font name='DV-Mono'>ticket.transition</font>, "
               "<font name='DV-Mono'>ticket.assign</font>, <font name='DV-Mono'>problem.manage</font>, "
               "<font name='DV-Mono'>change.approve</font>, <font name='DV-Mono'>asset.manage</font>, "
               "<font name='DV-Mono'>sla.manage</font>, <font name='DV-Mono'>catalog.manage</font>, "
               "<font name='DV-Mono'>service.approve</font>, <font name='DV-Mono'>settings.manage</font>, "
               "<font name='DV-Mono'>audit.view</font>."))
story.append(P("Chaque action sensible est enregistrée dans le <b>journal d'audit</b> : connexion, création et modification de tickets, "
               "transitions, affectations, approbations, modifications de paramètres, action sur les actifs, ingestion d'emails. "
               "Chaque entrée précise l'acteur, l'action, l'entité concernée, les détails et l'adresse IP."))
story.append(Callout(
    "Protections techniques",
    "Validation systématique des données par DRF, protection XSS / CSRF / injection SQL, en-têtes de sécurité, contrôle des "
    "pièces jointes (extensions autorisées et taille maximale), jetons et secrets stockés hors du code, cloisonnement des "
    "données du demandeur à ses propres tickets.",
    "amber",
))
story.append(PageBreakSafe())

# ---------------- 3. TICKETS
story.append(H1("3. Gestion des tickets"))
story.append(P("Le module Tickets est le cœur de la plateforme : il orchestre la réception, le suivi et la résolution de toutes les "
               "demandes, avec un workflow ITIL complet et des outils de collaboration pour les agents.", "Lead"))
story.append(H2("3.1 Caractéristiques des tickets"))
story.append(TableBox(
    ["Élément", "Description"],
    [
        ["Numérotation", "Automatique et unique au format <font name='DV-Mono'>TK-000001</font>."],
        ["Types", "Incident, Demande, Problème, Changement."],
        ["Priorité", "Basse, Normale, Haute, Critique."],
        ["Urgence / Impact", "Bas, Normal, Élevé (matrice de priorisation)."],
        ["Criticité", "Faible, Modérée, Élevée, Critique ; sert au pilotage et aux incidents majeurs."],
        ["Champs liés", "Catégorie et sous-catégorie, demandeur, assigné, équipe, service du catalogue, réponses de formulaire, tags, actifs, problème, changement."],
        ["Origine", "Portail, Agent, Assistant IA, Email."],
        ["Dates suivies", "Création, première réponse, résolution, clôture, échéances SLA, réouvertures."],
    ],
    [3.3 * cm, PAGE_W - 2 * MARGIN_X - 3.3 * cm],
))
story.append(SpacerH(4))
story.append(H2("3.2 Workflow ITIL en 8 statuts"))
story.append(TableBox(
    ["Statut", "Rôle dans le processus"],
    [
        ["<b>Nouveau</b>", "Ticket reçu, pas encore pris en charge."],
        ["<b>Qualification</b>", "Analyse initiale : catégorie, priorité, urgence, impact, équipe, criticité."],
        ["<b>Ouvert</b>", "Ticket validé et ouvert au traitement."],
        ["<b>Assigné</b>", "Un agent est désigné pour le traiter."],
        ["<b>En cours</b>", "Travail actif de l'agent ; la première réponse SLA est déclenchée par un commentaire public."],
        ["<b>En attente</b>", "Attente d'information tierce ; le SLA peut être suspendu selon la politique."],
        ["<b>Résolu</b>", "Solution apportée ; le demandeur est notifié et peut évaluer ou rouvrir."],
        ["<b>Fermé</b>", "Clôture définitive ; réouverture possible vers Ouvert."],
    ],
    [3.2 * cm, PAGE_W - 2 * MARGIN_X - 3.2 * cm],
))
story.append(SpacerH(3))
story.append(P("Les transitions autorisées sont contrôlées par le serveur. Un demandeur ne peut pas changer arbitrairement le statut : "
               "seule la réouverture de son propre ticket lui est permise."))
story.append(H2("3.3 Actions et collaboration"))
story.append(Cards([
    ("Prise en charge & transfert", "Affectation à un agent, transfert avec note interne, auto-affectation à l'agent disponible le moins chargé.", "teal"),
    ("Commentaires & notes", "Commentaire public visible du demandeur (déclenche la première réponse SLA) ou note interne réservée aux agents.", "blue"),
    ("Pièces jointes", "Ajout de fichiers contrôlés (extension et taille), téléchargement sécurisé selon les droits.", "green"),
    ("Relations & fusion", "Lien entre tickets (doublon, bloque, lié…), fusion d'un ticket dans un autre, réouverture.", "amber"),
    ("Incidents majeurs", "Passage automatique en incident majeur pour un incident critique, escalade de l'encadrement et des responsables d'équipe, action manuelle d'escalade.", "red"),
    ("Historique complet", "Chronologie horodatée de toutes les actions : création, statut, affectation, commentaires, SLA, email, escalade.", "neutral"),
]))
story.append(SpacerH(1))
story.append(H2("3.4 Vues et recherche"))
story.extend(Bullets([
    "<b>Vue tableau / liste</b> : filtres par statut, priorité, type, équipe, agent, catégorie, criticité, retard SLA, approbation en attente, service, source, tags ; recherche libre ; tri et pagination.",
    "<b>Vue Kanban</b> : colonnes par statut, déplacement des cartes pour changer l'étape du ticket.",
    "<b>Mes tickets</b> : espace personnel du demandeur avec suivi, commentaires, pièces jointes et évaluation.",
    "<b>Détail ticket</b> : timeline, fil de commentaires, panneau SLA, panneau IA, relations, pièces jointes, actifs liés, service demandé.",
]))
story.append(H2("3.5 Évaluation de la satisfaction (CSAT)"))
story.append(P("Lorsqu'un ticket est résolu, le demandeur peut attribuer une note de 1 à 5 étoiles et laisser un commentaire. "
               "Ces évaluations alimentent les indicateurs de satisfaction du tableau de bord."))
story.append(PageBreakSafe())

# ---------------- 4. PORTAIL & CATALOGUE
story.append(H1("4. Portail libre-service et catalogue de services"))
story.append(P("Le portail permet aux collaborateurs de trouver de l'aide et de déclarer leurs demandes en autonomie, sans attendre "
               "un appel ou un email. Le catalogue de services structure les demandes récurrentes avec des formulaires dédiés.", "Lead"))
story.append(H2("4.1 Portail collaborateur"))
story.extend(Bullets([
    "<b>Déclarer un incident</b> : formulaire court (titre, description, catégorie, urgence, impact, pièces jointes).",
    "<b>Demander un service</b> : sélection d'un service du catalogue avec son formulaire dynamique et son délai indicatif.",
    "<b>Mes tickets</b> : suivi du statut, réponses aux questions de l'agent, ajout de commentaires et de fichiers.",
    "<b>Assistant IA</b> : réponse aux questions à partir de la base de connaissances et de l'état des tickets.",
    "<b>Base de connaissances publique</b> : articles de dépannage accessibles sans être agent.",
    "<b>Évaluation CSAT</b> et <b>réouverture</b> des tickets résolus ou fermés si le problème persiste.",
]))
story.append(H2("4.2 Catalogue de services"))
story.append(P("Le catalogue regroupe les services par catégories et permet de paramétrer, pour chaque service :"))
story.append(TableBox(
    ["Élément", "Description"],
    [
        ["Catégorie & ordre", "Classement des services, affichage groupé sur le portail."],
        ["Visibilité", "Portail (visible des demandeurs) ou interne (agents uniquement)."],
        ["Formulaire dynamique", "Champs propres au service : 7 types disponibles (texte court, texte long, liste déroulante, nombre, date, case à cocher, email) avec clé technique, libellé, options, placeholder, aide et caractère obligatoire."],
        ["Valeurs par défaut", "Équipe, catégorie, priorité et type « Demande » hérités automatiquement à la création du ticket."],
        ["Approbation requise", "Circuit de validation avant traitement : boutons Approuver / Refuser (motif obligatoire), blocage des transitions tant que l'approbation est en attente."],
        ["Délai indicatif", "Information affichée au demandeur sur la durée de traitement."],
        ["Instructions", "Consignes complémentaires affichées dans le formulaire de demande."],
    ],
    [3.5 * cm, PAGE_W - 2 * MARGIN_X - 3.5 * cm],
))
story.append(SpacerH(3))
story.append(Callout(
    "Validation côté serveur",
    "Les réponses aux formulaires sont validées : champs obligatoires, types (nombre, date, email, liste, case à cocher), "
    "longueur maximale. Les clés inconnues sont ignorées et les erreurs sont renvoyées de façon détaillée. Chaque demande "
    "conserve les réponses dans le ticket (encart « Service demandé »).",
    "teal",
))
story.append(SpacerH(4))
story.append(H2("4.3 Cycle d'une demande de service"))
story.extend(Numbered([
    "Le demandeur choisit un service dans le catalogue du portail.",
    "Il complète le formulaire dynamique et envoie sa demande.",
    "Si le service exige une approbation, le ticket passe en <b>attente d'approbation</b> ; les valideurs sont notifiés.",
    "En cas de refus motivé, le ticket est clôturé et le demandeur informé. En cas d'acceptation, le traitement démarre.",
    "L'équipe et la priorité par défaut sont appliquées, le SLA est calculé et le ticket suit le workflow habituel.",
    "Le demandeur suit l'avancement, peut commenter puis évaluer la satisfaction.",
]))
story.append(PageBreakSafe())

# ---------------- 5. SLA
story.append(H1("5. SLA et pilotage du support"))
story.append(P("Les engagements de service (SLA) sont calculés en temps ouvré, à partir de calendriers configurables, et surveillés en "
               "continu pour anticiper les retards.", "Lead"))
story.append(H2("5.1 Politiques de SLA"))
story.extend(Bullets([
    "Politiques définies par <b>priorité</b> et/ou <b>catégorie</b>, avec ordre de priorité d'application.",
    "Deux engagements : <b>délai de prise en charge</b> (première réponse) et <b>délai de résolution</b>.",
    "Statuts de pause configurables (ex. En attente) : le temps restant est gelé puis repris.",
    "Seuil d'alerte avant échéance (ex. 80 % du temps écoulé) et calcul des dépassements.",
    "Application automatique à la création du ticket et recalcul en cas de réouverture.",
]))
story.append(H2("5.2 Calendriers ouvrés"))
story.extend(Bullets([
    "Jours travaillés, horaires de début et de fin, fuseau horaire.",
    "Jours fériés paramétrables par calendrier.",
    "Calendrier par défaut et affectation d'un calendrier à chaque politique SLA.",
    "Calcul des échéances uniquement sur les plages ouvrées, avec gestion des pauses.",
]))
story.append(H2("5.3 Alertes et dépassements"))
story.extend(Bullets([
    "<b>Suivi en temps réel</b> sur la fiche ticket : temps restant, état (conforme, en pause, en retard) et badges visuels.",
    "<b>Tâche planifiée Celery</b> : balayage périodique des échéances, marquage des dépassements, alertes avant échéance.",
    "<b>Escalade automatique</b> des tickets en dépassement de SLA critique.",
    "<b>Bouton manuel</b> de vérification des SLA et <b>rapport de conformité</b> par priorité.",
]))
story.append(Callout(
    "Indicateurs SLA",
    "Taux de respect des SLA, nombre de tickets en retard, répartition des dépassements par priorité, temps moyen de première "
    "réponse (MTTA), temps moyen de résolution (MTTR), nombre de tickets rouverts et taux de réouverture.",
    "blue",
))
story.append(PageBreakSafe())

# ---------------- 6. PROBLEMES & CHANGEMENTS
story.append(H1("6. Gestion des problèmes et des changements"))
story.append(P("Au-delà du traitement des incidents, la plateforme industrialise la résolution des causes profondes et la maîtrise "
               "des modifications de l'environnement informatique.", "Lead"))
story.append(H2("6.1 Gestion des problèmes"))
story.extend(Bullets([
    "Numérotation dédiée <font name='DV-Mono'>PB-xxxx</font>, statut (identifié, erreur connue, en cours, résolu, clos).",
    "Documentation structurée : <b>cause racine</b>, <b>solution temporaire (workaround)</b>, <b>solution définitive</b>.",
    "Association des incidents liés au problème et suivi de leur résolution.",
    "Propriétaire du problème, catégorie, priorité, historique et audit.",
    "<b>Détection automatique des récurrences</b> : analyse des incidents similaires et proposition de création d'un problème.",
    "Publication de l'<b>erreur connue</b> sous forme d'article dans la base de connaissances.",
]))
story.append(H2("6.2 Gestion des changements"))
story.append(TableBox(
    ["Élément", "Description"],
    [
        ["Numérotation", "Format <font name='DV-Mono'>CH-xxxx</font>."],
        ["Types", "Standard, Normal, Urgent."],
        ["Statuts", "Brouillon, évaluation, en attente d'approbation, approuvé, planifié, en cours, terminé, échoué, annulé."],
        ["Analyse", "Niveau de risque, impact, plan d'implémentation, plan de retour arrière (rollback)."],
        ["Planification", "Dates et heures prévues et réelles, implémenteur, demandeur, catégorie."],
        ["Approbations", "Décisions individuelles (Approuvé / Refusé / En attente) avec commentaire, réunions CAB."],
        ["Compte rendu", "Résultat d'exécution, échec éventuel, tickets et actifs liés."],
    ],
    [3.2 * cm, PAGE_W - 2 * MARGIN_X - 3.2 * cm],
))
story.append(SpacerH(4))
story.append(H2("6.3 Processus de changement et CAB"))
story.extend(Numbered([
    "Création du changement (Standard, Normal ou Urgent) avec analyse des risques et plan de rollback.",
    "Soumission aux approbateurs ; réunions <b>CAB</b> (Change Advisory Board) pour planifier et décider.",
    "Approbation ou rejet avec commentaire ; le changement passe en « Approuvé » ou reste en attente.",
    "Planification puis démarrage de l'exécution ; suivi des dates prévues et réelles.",
    "Clôture (terminé) ou déclaration d'échec ; notification des parties prenantes et traçabilité complète.",
]))
story.append(PageBreakSafe())

# ---------------- 7. CONNAISSANCES
story.append(H1("7. Base de connaissances"))
story.append(P("La base de connaissances capitalise les procédures et solutions pour réduire les sollicitations et accélérer les "
               "résolutions grâce à l'assistance IA.", "Lead"))
story.append(Cards([
    ("Articles structurés", "Titre, contenu, catégorie, tags, auteur, statut (brouillon, publié, archivé) et public cible.", "teal"),
    ("Visibilité maîtrisée", "Articles publics accessibles aux demandeurs ou internes réservés aux agents.", "blue"),
    ("Recherche & consultation", "Recherche par mot-clé, filtre par catégorie, compteur de vues, lecture sur le portail et en interne.", "green"),
    ("Feedback d'utilité", "Votes « utile / pas utile » pour identifier les articles à améliorer.", "amber"),
    ("Erreurs connues", "Publication directe d'un problème qualifié en article d'erreur connue.", "teal"),
    ("Suggestion IA", "Articles pertinents proposés automatiquement sur la fiche ticket selon son contenu.", "blue"),
]))
story.append(SpacerH(2))
story.append(P("Les rédacteurs disposant de la permission <font name='DV-Mono'>kb.manage</font> créent, modifient, publient ou archivent "
               "les articles et gèrent les catégories. Tout utilisateur peut consulter les articles autorisés par son rôle."))
story.append(SpacerH(3))
story.append(Callout(
    "Promesse",
    "Une base unique, toujours à jour, consultable par les collaborateurs en autonomie, les agents en situation de traitement et "
    "l'assistant IA pour répondre instantanément aux questions récurrentes.",
    "green",
))
story.append(PageBreakSafe())

# ---------------- 8. PARC & CMDB
story.append(H1("8. Parc informatique et CMDB"))
story.append(P("Le module Parc informatique offre une vision complète du patrimoine IT et de ses dépendances : unique source de "
               "vérité pour évaluer l'impact d'une panne ou préparer un changement.", "Lead"))
story.append(H2("8.1 Inventaire des actifs"))
story.append(TableBox(
    ["Élément", "Description"],
    [
        ["Types d'actifs", "Ordinateur, imprimante, serveur, équipement réseau, logiciel / licence, autre."],
        ["États", "En service, en stock, en maintenance, retiré, perdu."],
        ["Criticité", "Faible, normale, haute, critique."],
        ["Informations", "Étiquette unique, nom, fabricant, modèle, numéro de série, fournisseur, localisation, service / département, utilisateur affecté."],
        ["Cycle de vie", "Date d'achat, fin de garantie, clé de licence, nombre de sièges, expiration de licence, date de retrait, notes."],
        ["Financial / support", "Alertes d'expiration de garantie et de licence (30 jours avant et une fois expiré)."],
    ],
    [3.3 * cm, PAGE_W - 2 * MARGIN_X - 3.3 * cm],
))
story.append(SpacerH(4))
story.append(H2("8.2 CMDB : dépendances et analyse d'impact"))
story.extend(Bullets([
    "Relations orientées entre actifs : <b>dépend de</b>, <b>s'exécute sur</b>, <b>hébergé sur</b>, <b>connecté à</b>, <b>sauvegardé par</b>.",
    "Contrôles d'intégrité : pas de doublon, pas d'auto-référence, <b>détection des cycles</b>.",
    "Liste des dépendances entrantes et sortantes sur la fiche actif.",
    "<b>Analyse d'impact</b> : parcours transitif inverse (profondeur maximale 6) des actifs dépendants, chemin de dépendance et tickets ouverts liés au périmètre.",
]))
story.append(H2("8.3 Cycle de vie et affectations"))
story.extend(Bullets([
    "Affectation à un utilisateur ou désaffectation, avec contrôle de cohérence (un actif en service exige une affectation).",
    "Transitions : mise en maintenance, remise en stock, remise en service, retrait, perte, avec note et confirmation.",
    "Refus de retrait / perte si des tickets ouverts sont liés à l'actif ; désaffectation automatique vers stock / retrait.",
    "Historique complet des changements d'état, affectations et relations, journalisé dans l'audit.",
]))
story.append(H2("8.4 Alertes et reporting du parc"))
story.extend(Bullets([
    "Tâche quotidienne d'alerte sur les garanties et licences expirées ou expirant sous 30 jours (hors actifs retirés ou perdus).",
    "Déduplication des notifications (une alerte par actif et par période de 30 jours).",
    "Filtres par type, état, criticité, localisation, échéance de garantie ou de licence, présence de tickets ouverts.",
    "Indicateurs : nombre d'actifs, actifs en service, maintenances, licences / garanties à échéance, tickets ouverts liés.",
]))
story.append(PageBreakSafe())

# ---------------- 9. EMAIL ENTRANT
story.append(H1("9. Email entrant : créer et suivre un ticket par email"))
story.append(P("La plateforme transforme une boîte email de support en file de tickets vivante : chaque email reçu crée un ticket, "
               "et les réponses sont ajoutées au ticket existant. Deux canaux sont disponibles : la relève IMAP automatique et le "
               "webhook HTTP.", "Lead"))
story.append(H2("9.1 Deux modes de réception"))
story.append(TableBox(
    ["Canal", "Fonctionnement"],
    [
        ["<b>Relève IMAP</b>", "Connexion sécurisée (SSL/TLS) à un dossier dédié de la boîte support. Toutes les 60 secondes, une tâche Celery lit les messages du dossier, les traite puis les marque comme lus. Un verrou distribué empêche deux relevés simultanés."],
        ["<b>Webhook HTTP</b>", "Endpoint <font name='DV-Mono'>POST /api/v1/inbound/email/</font> protégé par jeton partagé (<font name='DV-Mono'>X-Inbound-Token</font> ou <font name='DV-Mono'>?token=</font>). Accepte du JSON, un formulaire type Mailgun ou un message brut <font name='DV-Mono'>message/rfc822</font>."],
    ],
    [3.0 * cm, PAGE_W - 2 * MARGIN_X - 3.0 * cm],
))
story.append(SpacerH(4))
story.append(H2("9.2 Traitement d'un email"))
story.extend(Numbered([
    "Analyse du message : expéditeur, nom, objet, corps (texte prioritaire, conversion HTML en texte sinon), pièces jointes.",
    "Vérification des garde-fous : adresse du helpdesk, messages automatiques, listes de diffusion, domaines autorisés.",
    "Recherche d'une référence <font name='DV-Mono'>[TK-xxxxxx]</font> dans l'objet puis dans le corps.",
    "<b>Nouveau ticket</b> : le demandeur est identifié par son email ; s'il est inconnu, un compte demandeur est créé automatiquement (sans mot de passe utilisable). Le ticket est créé avec la source « Email », le SLA appliqué, les pièces jointes contrôlées et l'historique.",
    "Un <b>email de confirmation</b> est envoyé au demandeur avec le numéro du ticket et son lien ; il lui suffit de répondre en conservant <font name='DV-Mono'>[TK-xxxxxx]</font>.",
    "<b>Réponse</b> : un commentaire public est ajouté au ticket si l'expéditeur est le demandeur ou un agent autorisé ; les citations <font name='DV-Mono'>&gt;</font> sont nettoyées. Si le ticket était résolu ou fermé, il est automatiquement rouvert.",
]))
story.append(H2("9.3 Garde-fous et sécurité"))
story.append(Cards([
    ("Anti-boucle", "Les messages émis par l'adresse de réception ou l'adresse d'envoi du helpdesk sont ignorés.", "red"),
    ("Anti-réponses auto", "En-têtes Auto-Submitted, Precedence (bulk / list), X-Autoreply, List-Id et objets « absence du bureau » filtrés.", "amber"),
    ("Déduplication", "Chaque email est identifié par son Message-ID unique ; un message n'est jamais traité deux fois.", "teal"),
    ("Domaines autorisés", "Liste blanche optionnelle des domaines expéditeurs pour les nouveaux tickets.", "blue"),
    ("Expéditeur contrôlé", "Un expéditeur inconnu ne peut pas commenter un ticket existant.", "amber"),
    ("Pièces jointes", "Extensions autorisées et taille maximale contrôlées ; les fichiers refusés sont ignorés sans bloquer le message.", "green"),
]))
story.append(SpacerH(2))
story.append(H2("9.4 Administration et journal"))
story.extend(Bullets([
    "Onglet <b>Paramètres > Email entrant</b> : adresse de réception, domaines autorisés, serveur IMAP (hôte, port, dossier, SSL/TLS), utilisateur, mot de passe (jamais réaffiché), activation du relevé automatique.",
    "Bouton <b>Tester la connexion IMAP</b>, affichage de la dernière relève et de la dernière erreur.",
    "URL et jeton du webhook avec copie en un clic et régénération sécurisée.",
    "<b>Journal des emails entrants</b> : date, expéditeur, objet, action (ticket créé, commentaire ajouté, ignoré, échoué), ticket cliquable et détail.",
]))
story.append(Callout(
    "Recommandation d'exploitation",
    "Utiliser une boîte dédiée ou un libellé / dossier filtré dédié au helpdesk, jamais la boîte de réception d'une messagerie "
    "personnelle. Renseigner les domaines expéditeurs autorisés en production.",
    "amber",
))
story.append(PageBreakSafe())

# ---------------- 10. NOTIFICATIONS
story.append(H1("10. Notifications"))
story.append(P("Demandeurs et agents sont informés en temps réel, dans l'application et par email, des événements qui les concernent, "
               "avec un lien direct vers le ticket ou l'élément concerné.", "Lead"))
story.append(H2("10.1 Canaux"))
story.append(Cards([
    ("Notifications in-app", "Cloche en temps réel, compteur de non-lues, page dédiée, marquage comme lu, navigation directe vers l'élément.", "teal"),
    ("Emails réels", "Envoi via SMTP (Gmail, OVH, serveur d'entreprise…) avec lien complet vers le ticket dans le corps du message.", "blue"),
    ("Préférences utilisateur", "Activation / désactivation des notifications in-app et email, et masquage fin par type d'événement.", "green"),
    ("Événements couverts", "Création, affectation, changement de statut, commentaire, SLA, résolution, problème, changement, approbation, échéances du parc.", "amber"),
]))
story.append(SpacerH(2))
story.append(H2("10.2 Notification du demandeur à chaque étape"))
story.append(TableBox(
    ["Étape / action", "Notification reçue par le demandeur"],
    [
        ["Confirmation d'un email entrant", "Email de confirmation avec numéro <font name='DV-Mono'>[TK-xxxxxx]</font> et lien vers le ticket."],
        ["Changement de statut / d'étape", "Email « Mise à jour de votre ticket » indiquant le nouveau statut + notification in-app."],
        ["Résolution ou clôture", "Email « Ticket TK-xxxxxx résolu / fermé » avec lien vers le ticket."],
        ["Réouverture", "Notification de mise à jour du statut."],
        ["Commentaire public d'un agent", "Email « Nouvelle réponse à votre ticket » + notification in-app."],
        ["Demande de service nécessitant validation", "Email d'information sur l'attente d'approbation puis sur la décision."],
    ],
    [4.4 * cm, PAGE_W - 2 * MARGIN_X - 4.4 * cm],
))
story.append(SpacerH(3))
story.append(P("Chaque notification in-app comporte un titre, un message, un type, un lien et un état lu / non lu. Les emails contiennent "
               "le message et l'URL complète du ticket (par exemple <font name='DV-Mono'>http://localhost:8088/tickets/47</font>) afin "
               "d'être ouverts directement depuis la messagerie."))
story.append(H2("10.3 Centre de notifications"))
story.extend(Bullets([
    "Page dédiée avec historique complet, filtres et action « tout marquer comme lu ».",
    "Préférences accessibles depuis les paramètres de l'utilisateur.",
    "Types de notifications : information, ticket, affectation, statut, commentaire, SLA, résolution, changement, problème, approbation, parc informatique.",
]))
story.append(PageBreakSafe())

# ---------------- 11. IA
story.append(H1("11. Intelligence artificielle d'assistance"))
story.append(P("Un moteur d'IA local (sans dépendance à un service externe) assiste les agents et les demandeurs. Toutes les suggestions "
               "sont indicatives : l'humain garde le contrôle et valide chaque décision.", "Lead"))
story.append(H2("11.1 Aide à la qualification et au routage"))
story.extend(Bullets([
    "<b>Classification automatique</b> : suggestion de catégorie et de type pour un nouveau ticket.",
    "<b>Priorité suggérée</b> : aide à l'évaluation de l'urgence et de l'impact.",
    "<b>Suggestion d'équipe</b> : orientation vers l'équipe la plus pertinente selon le contenu.",
    "<b>Incidents similaires</b> : recherche TF-IDF dans l'historique des tickets pour repérer doublons et cas connus.",
    "<b>Articles de connaissances</b> : proposition des articles utiles à partir de la question.",
]))
story.append(H2("11.2 Aide au traitement"))
story.extend(Bullets([
    "<b>Résumé automatique</b> d'un ticket ou d'une conversation pour gagner du temps.",
    "<b>Analyse de sentiment</b> : détection d'un ton mécontent ou d'une urgence particulière.",
    "<b>Assistant conversationnel</b> : réponses aux questions des utilisateurs et des agents à partir de la base de connaissances et des données accessibles.",
    "<b>Détection des incidents récurrents</b> : regroupement des tickets similaires pour créer un problème et lancer une analyse de cause racine.",
    "Application en un clic d'une suggestion de catégorie, priorité ou équipe sur la fiche ticket.",
]))
story.append(SpacerH(2))
story.append(Callout(
    "Principe de validation humaine",
    "L'IA ne modifie jamais silencieusement un ticket : elle propose, l'agent décide. Chaque suggestion est affichée dans un panneau "
    "dédié de la fiche ticket et son application est tracée dans l'historique et l'audit.",
    "teal",
))
story.append(SpacerH(4))
story.append(H2("11.3 Bénéfices"))
story.append(Cards([
    ("Gain de temps", "Qualification et routage accélérés, réponses de premier niveau plus rapides.", "teal"),
    ("Réduction des doublons", "Tickets similaires et récurrences détectés avant la création de doublons.", "blue"),
    ("Capitalisation", "Chaque résolution enrichit la base de connaissances et améliore les suggestions.", "green"),
    ("Souveraineté", "Fonctionnement local, aucune donnée envoyée à un service d'IA tiers.", "amber"),
]))
story.append(PageBreakSafe())

# ---------------- 12. DASHBOARD & REPORTING
story.append(H1("12. Tableau de bord, reporting et exports"))
story.append(P("Le pilotage du support repose sur un tableau de bord interactif et un module de rapports partagé, avec des filtres "
               "multi-dimensions et des exports professionnels.", "Lead"))
story.append(H2("12.1 Indicateurs clés"))
story.append(TableBox(
    ["Indicateur", "Signification"],
    [
        ["Volume total, ouverts, nouveaux, en cours, en attente, résolus, fermés", "Répartition du portefeuille de tickets par statut."],
        ["Backlog", "Nombre de tickets encore ouverts à traiter."],
        ["Critiques et critiques ouverts", "Tickets de priorité / criticité élevée et leur état."],
        ["En retard / SLA dépassé", "Tickets hors délai et cumul des dépassements SLA."],
        ["Respect des SLA", "Pourcentage de tickets résolus dans les délais."],
        ["MTTA / MTTR", "Temps moyen de première réponse et de résolution."],
        ["Taux de résolution", "Part des tickets résolus ou fermés."],
        ["FCR (First Contact Resolution)", "Tickets résolus en moins de 24 h sans réouverture, en nombre et en taux."],
        ["Taux de réouverture", "Part des tickets rouverts après résolution."],
        ["Satisfaction (CSAT)", "Note moyenne, nombre et taux d'avis."],
    ],
    [5.2 * cm, PAGE_W - 2 * MARGIN_X - 5.2 * cm],
))
story.append(SpacerH(4))
story.append(H2("12.2 Graphiques et filtres"))
story.extend(Bullets([
    "Évolution des créations / résolutions (tendance), répartition par statut, priorité, type, catégorie, équipe et agent.",
    "Respect des SLA par priorité, charge et performance des équipes, performance par agent.",
    "Filtres combinables : <b>période</b> (date de début / fin), <b>équipe</b>, <b>agent</b>, <b>priorité</b>, <b>catégorie</b>, <b>type</b>, <b>département</b>.",
    "Mise à jour à la demande, état de chargement et états vides gérés.",
]))
story.append(H2("12.3 Exports"))
story.extend(Bullets([
    "<b>CSV</b> : idéal pour retraitement tableur.",
    "<b>Excel (.xlsx)</b> : synthèse des KPI et tableaux de détail.",
    "<b>PDF</b> : rapport mis en forme prêt à partager avec les indicateurs et la période filtrée.",
    "Les exports respectent les filtres actifs et les permissions de l'utilisateur.",
]))
story.append(H2("12.4 Tableau de bord et vues"))
story.append(P("Le tableau de bord centralise les cartes KPI, les graphiques de tendance et de répartition, ainsi que la charge des "
               "équipes. Chaque profil autorisé (<font name='DV-Mono'>report.view</font>) dispose des mêmes filtres, y compris le "
               "filtre par département."))
story.append(PageBreakSafe())

# ---------------- 13. RECHERCHE & UX
story.append(H1("13. Recherche globale et expérience utilisateur"))
story.append(H2("13.1 Recherche globale multi-modules"))
story.append(P("Accessible depuis la barre supérieure (raccourci <b>Ctrl / ⌘ + K</b>), la recherche globale interroge simultanément "
               "les <b>tickets</b>, <b>problèmes</b>, <b>changements</b>, <b>articles de connaissances</b> et <b>actifs</b>. Les "
               "règles de permission sont respectées : un demandeur ne voit que ses propres tickets, un auditeur uniquement ce que "
               "son rôle autorise. Les résultats s'affichent dans une palette dédiée avec navigation directe."))
story.append(H2("13.2 Design system « Atelier »"))
story.extend(Bullets([
    "Palette pétrole / teal cohérente, sidebar sombre, canvas clair et surfaces blanches, <b>mode sombre</b> assorti.",
    "Typographie lisible, numéros de tickets en police monospace, badges à point coloré, statuts et priorités codifiés par couleur.",
    "Cartes, tableaux, onglets, modales, formulaires, pagination, infobulles et composants homogènes.",
    "États de chargement (squelettes), états vides soignés, messages d'erreur explicites et toasts de confirmation.",
]))
story.append(H2("13.3 Navigation et ergonomie"))
story.extend(Bullets([
    "Sidebar rétractable (repli mémorisé), navigation organisée par domaines, fil d'Ariane et barre supérieure collante.",
    "Barre supérieure : recherche globale, bouton <b>Nouveau ticket</b>, cloche de notifications, bascule de thème, profil.",
    "Interface <b>responsive</b> : utilisable sur ordinateur, tablette et mobile sans débordement horizontal.",
    "20 pages couvrant tous les parcours : connexion, dashboard, portail, mes tickets, tous les tickets, création, détail, kanban, agents, équipes, SLA, catalogue, problèmes, changements, connaissances, actifs, rapports, notifications, utilisateurs, administration, paramètres.",
]))
story.append(H2("13.4 Accessibilité et confort"))
story.extend(Bullets([
    "Libellés associés aux champs, focus visibles, contrastes soignés, tailles de cible adaptées.",
    "Raccourcis clavier pour la recherche, échappement des modales, navigation au clavier dans les formulaires.",
    "Messages d'erreur champ par champ renvoyés par l'API et affichés dans l'interface.",
]))
story.append(PageBreakSafe())

# ---------------- 14. ADMINISTRATION
story.append(H1("14. Administration et paramétrage"))
story.append(P("Les administrateurs pilotent la plateforme sans redéploiement, depuis des écrans dédiés et sécurisés.", "Lead"))
story.append(TableBox(
    ["Espace d'administration", "Fonctions"],
    [
        ["Utilisateurs", "Création, modification, activation / désactivation, attribution des rôles, réinitialisation de mot de passe."],
        ["Agents & compétences", "Profils N1 / N2 / N3, disponibilités, capacité, compétences, charge courante vs capacité."],
        ["Équipes", "Création d'équipes, membres, responsables d'équipe, affectation des tickets et files d'attente."],
        ["Catégories", "Arborescence de catégories et sous-catégories (réseau, logiciel, matériel, etc.)."],
        ["SLA", "Politiques par priorité et catégorie, calendriers ouvrés, jours fériés, statuts de pause, seuils d'alerte."],
        ["Catalogue de services", "Catégories de services, services, formulaires dynamiques, visibilité, approbation, valeurs par défaut."],
        ["Paramètres généraux", "Profil utilisateur, MFA, préférences de notification, catégories, départements & compétences, email entrant."],
        ["Administration & audit", "Journal d'audit filtrable (acteur, action, entité, période), consultation en lecture seule pour l'auditeur."],
    ],
    [4.0 * cm, PAGE_W - 2 * MARGIN_X - 4.0 * cm],
))
story.append(SpacerH(4))
story.append(H2("14.1 Réglages opérationnels"))
story.extend(Bullets([
    "Affectation automatique des tickets aux agents disponibles selon la charge.",
    "Notifications configurables par l'utilisateur et par type d'événement.",
    "Boîte email entrante modifiable à chaud : adresse, IMAP, domaines autorisés, jeton webhook, relève automatique.",
    "Tâches planifiées : détection SLA, alertes d'échéance du parc, relève email.",
    "Seed de démonstration (<font name='DV-Mono'>seed_demo</font>) pour peupler un environnement de test avec tickets, problèmes, changements, articles, actifs, SLA et CSAT.",
]))
story.append(PageBreakSafe())

# ---------------- 15. ARCHITECTURE
story.append(H1("15. Architecture et intégrations"))
story.append(P("La solution repose sur une architecture moderne, conteneurisée et documentée, pensée pour la production.", "Lead"))
story.append(TableBox(
    ["Couche", "Technologies"],
    [
        ["Backend", "Python 3.12, Django 5, Django REST Framework, drf-spectacular (OpenAPI / Swagger), Celery, Redis, PostgreSQL 16."],
        ["Frontend", "React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, Recharts, icônes Lucide."],
        ["Temps réel & tâches", "Celery worker + Celery beat : emails, balayage SLA, alertes parc, relève IMAP ; Redis pour broker, cache et verrous."],
        ["Déploiement", "Docker Compose : db, redis, backend (Gunicorn), worker, beat, frontend (Nginx). Variables d'environnement documentées."],
        ["API", "API REST versionnée <font name='DV-Mono'>/api/v1/</font>, documentation interactive Swagger sur <font name='DV-Mono'>/api/docs/</font>, healthcheck."],
        ["Stockage", "Pièces jointes et médias filtrés, base PostgreSQL, migrations versionnées et compatibles avec les données existantes."],
    ],
    [3.2 * cm, PAGE_W - 2 * MARGIN_X - 3.2 * cm],
))
story.append(SpacerH(4))
story.append(H2("15.1 Points d'intégration"))
story.extend(Bullets([
    "<b>Email entrant</b> : relève IMAP ou webhook HTTP à jeton pour connecter un relais SMTP / fournisseur.",
    "<b>Email sortant</b> : SMTP configurable (Gmail, OVH, serveur interne) pour confirmations et notifications.",
    "<b>Webhooks / API</b> : API REST documentée pour intégrer annuaires, outils de supervision, portails métier.",
    "<b>Exports</b> : CSV, Excel et PDF pour alimenter les outils de pilotage.",
]))
story.append(H2("15.2 Modèle de données"))
story.append(P("Le modèle couvre les utilisateurs, équipes, agents, tickets, commentaires, pièces jointes, historique, relations, CSAT, "
               "SLA et calendriers, problèmes, changements et approbations, réunions CAB, base de connaissances, actifs et relations "
               "CMDB, notifications et préférences, audit, catalogue de services et champs dynamiques, configuration et journal "
               "d'emails entrants. Le schéma complet est décrit dans <font name='DV-Mono'>docs/MODELE_DONNEES.md</font>."))
story.append(PageBreakSafe())

# ---------------- 16. QUALITE & DEMARRAGE
story.append(H1("16. Qualité, déploiement et prise en main"))
story.append(H2("16.1 Garanties de qualité"))
story.append(Cards([
    ("Tests backend", "Suite pytest sur PostgreSQL : authentification, RBAC, tickets, SLA, catalogue, problèmes, changements, actifs, CMDB, email entrant, IA, exports.", "teal"),
    ("Tests E2E", "Parcours Playwright sur l'application réelle : connexion, ticket, portail, filtres, administration, auditeur, responsive, catalogue, CMDB, email entrant.", "blue"),
    ("Build & typage", "Vérification TypeScript stricte (<font name='DV-Mono'>tsc --noEmit</font>) et build de production Vite.", "green"),
    ("Déploiement maîtrisé", "Images Docker reproductibles, migrations appliquées sans perte de données, healthchecks.", "amber"),
]))
story.append(SpacerH(2))
story.append(H2("16.2 Démarrage rapide"))
story.append(P("Prérequis : Docker et Docker Compose. Depuis le dossier du projet :"))
code_style = ParagraphStyle("Code", fontName="DV-Mono", fontSize=8.2, leading=12.5, textColor=colors.HexColor("#d7e7e5"))
code_rows = [
    [Paragraph("cp .env.example .env              # adapter les secrets", code_style)],
    [Paragraph("docker compose up -d --build      # db, redis, backend, worker, beat, frontend", code_style)],
    [Paragraph("docker compose exec backend python manage.py seed_demo", code_style)],
]
code_box = Table(code_rows, colWidths=[PAGE_W - 2 * MARGIN_X])
code_box.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), INK),
    ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ("TOPPADDING", (0, 0), (-1, -1), 3),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ("ROUNDEDCORNERS", [3, 3, 3, 3]),
]))
story.append(code_box)
story.append(SpacerH(2))
story.extend(Bullets([
    "Application web : <font name='DV-Mono'>http://localhost:8088</font> (adaptable).",
    "API interactive Swagger : <font name='DV-Mono'>http://localhost:8000/api/docs/</font>.",
    "Healthcheck : <font name='DV-Mono'>/api/v1/health/</font>.",
]))
story.append(H2("16.3 Comptes de démonstration"))
story.append(P("Mot de passe commun : <font name='DV-Mono'><b>Demo@2026!</b></font>"))
story.append(TableBox(
    ["Email", "Rôle"],
    [
        ["admin@helpdesk.local", "Super Administrateur"],
        ["itsm@helpdesk.local", "Administrateur ITSM"],
        ["manager@helpdesk.local", "Responsable Support"],
        ["n1@helpdesk.local, agent2@helpdesk.local", "Agents N1"],
        ["n2@helpdesk.local / n3@helpdesk.local", "Agents N2 / N3"],
        ["alice@helpdesk.local, bruno@helpdesk.local, chloe@helpdesk.local, david@helpdesk.local", "Demandeurs"],
        ["auditeur@helpdesk.local", "Auditeur (lecture seule)"],
    ],
    [8.0 * cm, PAGE_W - 2 * MARGIN_X - 8.0 * cm],
))
story.append(SpacerH(3))
story.append(P("Le jeu de démonstration crée des tickets variés, des récurrences exploitables par l'IA, des problèmes, des changements, "
               "des articles de connaissances, des actifs et dépendances CMDB, des politiques SLA, des notifications et des "
               "évaluations CSAT.", "BodySmall"))
story.append(SpacerH(5))
story.append(Callout(
    "En synthèse",
    "Helpdesk ITSM réunit tout le nécessaire pour professionnaliser le support informatique : un processus ITIL complet, "
    "une expérience collaborateur moderne, l'automatisation par email, l'assistance IA, la vision du parc et des dépendances, "
    "et un pilotage par les indicateurs — le tout dans une plateforme sécurisée, testée et documentée.",
    "teal",
))

# --------------------------------------------------------------------------- build
doc = HelpdeskDoc(str(OUTPUT))
doc.multiBuild(story)
print(f"PDF généré : {OUTPUT} ({OUTPUT.stat().st_size / 1024:.1f} Ko)")
