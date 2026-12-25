"""Module IA d'assistance (moteur local, sans dépendance externe).

Toutes les suggestions sont indicatives : l'agent garde la décision finale.
Architecture remplaçable : brancher un LLM dans `AI_PROVIDER` en réimplémentant ces fonctions.
"""
import math
import re
import unicodedata
from collections import Counter

from django.conf import settings

STOPWORDS = {
    "le", "la", "les", "un", "une", "des", "de", "du", "et", "ou", "a", "au", "aux", "en", "sur",
    "pour", "par", "avec", "sans", "dans", "est", "sont", "ai", "j", "je", "tu", "il", "elle", "on",
    "nous", "vous", "ils", "elles", "me", "mon", "ma", "mes", "ton", "ta", "tes", "son", "sa", "ses",
    "ce", "cet", "cette", "ces", "que", "qui", "quoi", "ne", "pas", "plus", "mais", "donc", "car",
    "se", "sa", "y", "d", "l", "s", "n", "c", "qu", "aucun", "tres", "tout", "tous", "toute",
    "merci", "bonjour", "svp", "please", "help", "aide", "besoin", "faire", "suis", "peux", "pouvez",
    "mon", "poste", "ordinateur", "probleme", "problem", "issue", "bug", "erreur",
}

# Lexique de classification : catégorie -> mots-clés pondérés
CATEGORY_LEXICON = {
    "reseau": {"vpn": 3, "wifi": 3, "wi-fi": 3, "internet": 3, "reseau": 3, "network": 3, "connexion": 2,
               "dns": 3, "ip": 2, "proxy": 2, "latence": 2, "debit": 2, "switch": 2, "routeur": 3, "ping": 2},
    "materiel": {"ecran": 3, "clavier": 3, "souris": 3, "imprimante": 3, "impression": 3, "batterie": 2,
                 "disque": 2, "ssd": 2, "ram": 2, "carte": 2, "claquement": 3, "ne demarre": 3, "panne": 2,
                 "surchauffe": 2, "ventilateur": 2, "chargeur": 2, "cable": 2, "casque": 2, "webcam": 2},
    "logiciel": {"application": 2, "logiciel": 3, "software": 3, "installer": 2, "installation": 2, "plantage": 3,
                 "crash": 3, "licence": 3, "office": 2, "excel": 2, "word": 2, "outlook": 2, "erp": 2,
                 "mise a jour": 2, "update": 2, "version": 1, "driver": 2, "pilote": 2, "teams": 2},
    "acces": {"mot de passe": 3, "password": 3, "compte": 2, "bloque": 2, "verrouille": 3, "acces": 3,
              "droit": 2, "permission": 2, "droits": 2, "mfa": 3, "authentification": 3, "active directory": 3,
              "ad": 1, "session": 2, "login": 3, "connexion refusee": 3, "otp": 2},
    "messagerie": {"email": 3, "mail": 2, "messagerie": 3, "boite": 2, "smtp": 3, "reception": 2,
                   "envoi": 2, "spam": 3, "microsoft 365": 3, "exchange": 3, "signature": 2},
    "compte": {"creation": 2, "nouveau collaborateur": 3, "arrivee": 2, "onboarding": 3, "habilitations": 3,
               "demande d acces": 3, "badge": 2, "annuaire": 2},
    "application metier": {"erp": 3, "crm": 3, "sap": 3, "facturation": 3, "paie": 3, "sage": 3,
                           "metier": 2, "report": 2, "tableau de bord": 1},
}

URGENCY_KEYWORDS = {
    "critical": {"bloque": 3, "bloquant": 3, "blocage": 3, "total": 2, "toute": 2, "tous": 2, "urgence": 3,
                 "impossible": 2, "arret": 3, "production": 3, "panne generale": 4, "plus aucun": 3, "critique": 3},
    "high": {"rapidement": 2, "urgent": 3, "des que possible": 2, "perturbe": 2, "important": 2,
             "eleve": 2, "immediat": 3, "retard": 2, "bloque partiellement": 2},
    "low": {"quand possible": -2, "pas presse": -2, "mineur": -2, "cosmetique": -2, "eventuellement": -1},
}

POSITIVE_WORDS = {"merci", "super", "parfait", "rapide", "excellent", "efficace", "genial", "content",
                  "satisfait", "bravo", "nickel", "impeccable", "agreable", "clair", "professionnel"}
NEGATIVE_WORDS = {"insupportable", "jamais", "encore", "ralenti", "lent", "nul", "inadmissible", "agace",
                  "colere", "probleme", "panne", "bloque", "bloquant", "urgent", "impossible", "toujours",
                  "mauvais", "decu", "inutile", "plainte", "reclamation", "absurde", "honte"}


def strip_accents(text):
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c))


def tokenize(text):
    text = strip_accents(str(text or "")).lower()
    words = re.findall(r"[a-z0-9]+", text)
    # garde aussi les bigrammes utiles (ex. "mot de passe" -> "mot", "passe")
    return [w for w in words if len(w) > 2 and w not in STOPWORDS]


def _norm_phrase(phrase):
    return strip_accents(phrase).lower().strip()


def _count_lexicon(text, lexicon):
    norm = _norm_phrase(text)
    tokens = Counter(tokenize(text))
    score = 0
    for word, weight in lexicon.items():
        if " " in word:
            if word in norm:
                score += weight * 2
        elif tokens.get(word):
            score += weight * min(tokens[word], 3)
    return score


def classify_all(text):
    """Retourne tous les libellés de catégorie triés par score décroissant."""
    scores = {cat: _count_lexicon(text, lex) for cat, lex in CATEGORY_LEXICON.items()}
    return sorted([(cat, s) for cat, s in scores.items() if s > 0], key=lambda x: x[1], reverse=True)


def classify(text):
    """Retourne (libellé de catégorie, score) le plus probable."""
    ranked = classify_all(text)
    if not ranked:
        return None, 0
    return ranked[0]


def suggest_priority(title, description, urgency=None, impact=None):
    text = f"{title} {description}"
    scores = {level: _count_lexicon(text, lex) for level, lex in URGENCY_KEYWORDS.items()}
    if urgency == "high":
        scores["high"] += 2
    if impact == "high":
        scores["high"] += 2
    if urgency == "low" and impact == "low":
        scores["low"] += 2
    if scores["critical"] >= 3:
        return "critical", "Mots-clés de blocage total / production détectés."
    if scores["high"] >= 2:
        return "high", "Signaux d'urgence ou d'impact élevé détectés."
    if scores["low"] > 0 and scores["high"] <= 0:
        return "low", "Demande sans urgence particulière."
    return "normal", "Aucun signal d'urgence fort."


def _tfidf_vectors(docs):
    """docs : liste de (key, text). Retourne vecteurs tf-idf et idf."""
    tokenized = {key: tokenize(text) for key, text in docs}
    df = Counter()
    for toks in tokenized.values():
        for t in set(toks):
            df[t] += 1
    n = max(len(tokenized), 1)
    idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
    vectors = {}
    for key, toks in tokenized.items():
        tf = Counter(toks)
        vec = {t: (1 + math.log(c)) * idf.get(t, 1.0) for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        vectors[key] = {t: v / norm for t, v in vec.items()}
    return vectors, idf


def _cosine(v1, v2):
    if not v1 or not v2:
        return 0.0
    common = set(v1) & set(v2)
    return sum(v1[t] * v2[t] for t in common)


def rank_by_similarity(query, items, text_getter, limit=5, threshold=0.05):
    """items : queryset/liste d'objets ; retourne [(objet, score)] trié."""
    items = list(items)
    if not items or not query:
        return []
    docs = [("__query__", query)] + [(str(i.pk), text_getter(i)) for i in items]
    vectors, _ = _tfidf_vectors(docs)
    qv = vectors["__query__"]
    scored = []
    for item in items:
        score = _cosine(qv, vectors[str(item.pk)])
        if score >= threshold:
            scored.append((item, round(score, 3)))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]


def find_category(label):
    from apps.tickets.models import Category

    if not label:
        return None
    cats = list(Category.objects.select_related("parent", "default_team").all())
    label_norm = _norm_phrase(label)
    for cat in cats:
        name = _norm_phrase(cat.name)
        if name == label_norm or label_norm in name or name in label_norm:
            return cat
    # correspondance par mots-clés du lexique avec le nom des catégories
    for cat in cats:
        tokens = set(tokenize(cat.name))
        if tokens and tokens & set(tokenize(label)):
            return cat
    return None


def suggest(title, description="", category=None):
    """Suggestion complète pour la création d'un ticket."""
    from apps.tickets.models import Category

    text = f"{title} {description}"
    label, score = None, 0
    suggested_category = None
    for cand_label, cand_score in classify_all(text):
        found = find_category(cand_label)
        if found:
            label, score, suggested_category = cand_label, cand_score, found
            break
    if not suggested_category:
        # repli : catégorie existante la plus proche du texte (similarité TF-IDF)
        cats = list(Category.objects.select_related("default_team").all())
        ranked = rank_by_similarity(text, cats, lambda c: f"{c.name} {c.description}", limit=1, threshold=0.01)
        if ranked:
            suggested_category = ranked[0][0]
            label = _norm_phrase(suggested_category.name)
            score = 1
    confidence = min(0.95, round(0.45 + 0.08 * score, 2)) if suggested_category else 0
    priority, reason = suggest_priority(title, description)
    team = suggested_category.default_team if suggested_category else None
    if not team and suggested_category and suggested_category.parent_id:
        team = suggested_category.parent.default_team
    return {
        "category": {"id": suggested_category.id, "name": suggested_category.full_name, "label": label} if suggested_category else None,
        "subcategory": None,
        "confidence": confidence,
        "priority": priority,
        "priority_reason": reason,
        "team": {"id": team.id, "name": team.name} if team else None,
        "source": "local-lexicon+tfidf",
        "provider": settings.AI_PROVIDER,
        "disclaimer": "Suggestion automatique — à valider par un agent.",
    }


def similar_tickets(title, description="", exclude_id=None, limit=5):
    from apps.tickets.models import Ticket

    qs = Ticket.objects.exclude(status__in=["closed"]).exclude(merged_into__isnull=False).select_related("category")
    if exclude_id:
        qs = qs.exclude(pk=exclude_id)
    qs = qs.order_by("-created_at")[:500]
    ranked = rank_by_similarity(f"{title} {description}", qs, lambda t: f"{t.title} {t.description}", limit=limit, threshold=0.12)
    return [
        {
            "id": t.id, "number": t.number, "title": t.title, "status": t.status,
            "priority": t.priority, "score": score,
            "category": t.category.full_name if t.category else None,
        }
        for t, score in ranked
    ]


def suggest_articles(title, description="", limit=3):
    from apps.knowledge.models import Article

    qs = Article.objects.filter(status="published").select_related("category")[:300]
    ranked = rank_by_similarity(f"{title} {description}", qs, lambda a: f"{a.title} {a.summary} {a.body} {' '.join(a.tags or [])}", limit=limit, threshold=0.08)
    return [
        {"id": a.id, "title": a.title, "category": a.category.name if a.category else None,
         "is_public": a.is_public, "score": score, "summary": a.summary[:200]}
        for a, score in ranked
    ]


def summarize(text, max_sentences=2):
    text = (text or "").strip()
    if not text:
        return ""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    if not sentences:
        return text[:300]
    chosen = sentences[:max_sentences]
    summary = " ".join(chosen)
    if len(summary) > 400:
        summary = summary[:397].rstrip() + "…"
    return summary


def sentiment(text):
    tokens = Counter(tokenize(text))
    pos = sum(1 for t in tokens if t in POSITIVE_WORDS)
    neg = sum(1 for t in tokens if t in NEGATIVE_WORDS)
    score = pos - neg
    if score > 0:
        label = "positive"
    elif score < 0:
        label = "negative"
    else:
        label = "neutral"
    return {"label": label, "score": score, "positive_hits": pos, "negative_hits": neg}


def ticket_insights(ticket, user=None):
    from apps.core.permissions import user_has_perm

    text_comments = " ".join(c.body for c in ticket.comments.all().order_by("created_at")[:20])
    requester_text = f"{ticket.description} {text_comments}"
    insights = {
        "summary": summarize(f"{ticket.description}\n{text_comments}", max_sentences=2),
        "sentiment": sentiment(requester_text),
        "similar_tickets": similar_tickets(ticket.title, ticket.description, exclude_id=ticket.pk, limit=4),
        "suggested_articles": suggest_articles(ticket.title, ticket.description, limit=3),
        "suggestion": suggest(ticket.title, ticket.description),
    }
    can_see_internal = user is None or user_has_perm(user, "ticket.view_all")
    if not can_see_internal:
        insights["suggested_articles"] = [a for a in insights["suggested_articles"] if a["is_public"]]
    return insights


def detect_recurring(min_cluster=3, days=90):
    """Détecte les clusters d'incidents similaires (candidats Problème)."""
    from django.utils import timezone

    from apps.tickets.models import Ticket

    since = timezone.now() - timezone.timedelta(days=days)
    tickets = list(
        Ticket.objects.filter(created_at__gte=since, type__in=["incident", "problem"], merged_into__isnull=True)
        .select_related("category", "category__parent", "team")
        .order_by("-created_at")[:600]
    )
    if len(tickets) < min_cluster:
        return []
    docs = [(str(t.pk), f"{t.title} {t.description}") for t in tickets]
    vectors, _ = _tfidf_vectors(docs)
    parent = {str(t.pk): str(t.pk) for t in tickets}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    token_sets = {str(t.pk): set(tokenize(f"{t.title} {t.description}")) for t in tickets}

    def similarity(a, b):
        key_a, key_b = str(a.pk), str(b.pk)
        same_cat = bool(a.category_id and a.category_id == b.category_id)
        cos = _cosine(vectors[key_a], vectors[key_b])
        ta, tb = token_sets[key_a], token_sets[key_b]
        jaccard = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
        score = 0.55 * cos + 0.45 * jaccard + (0.30 if same_cat else 0.0)
        return score, same_cat

    for i, a in enumerate(tickets):
        for b in tickets[i + 1:]:
            score, same_cat = similarity(a, b)
            if score >= (0.32 if same_cat else 0.50):
                union(str(a.pk), str(b.pk))

    groups = {}
    for t in tickets:
        groups.setdefault(find(str(t.pk)), []).append(t)
    clusters = []
    for members in groups.values():
        if len(members) < min_cluster:
            continue
        sample = members[0]
        cat = sample.category.full_name if sample.category else None
        avgs = sum(_cosine(vectors[str(members[0].pk)], vectors[str(m.pk)]) for m in members[1:]) / max(len(members) - 1, 1)
        clusters.append({
            "title": f"Récurrence — {sample.title[:80]}",
            "category": cat,
            "size": len(members),
            "similarity": round(avgs, 2),
            "suggested_priority": "high" if len(members) >= 5 else "normal",
            "ticket_ids": [m.id for m in members],
            "tickets": [
                {"id": m.id, "number": m.number, "title": m.title, "status": m.status, "priority": m.priority, "created_at": m.created_at}
                for m in members[:12]
            ],
        })
    clusters.sort(key=lambda c: c["size"], reverse=True)
    return clusters[:20]


def assistant(message, user):
    """Assistant conversationnel : intention + recherche KB + tickets de l'utilisateur."""
    from apps.tickets.models import Ticket

    text = (message or "").strip()
    norm = _norm_phrase(text)
    reply = {"answer": "", "links": [], "suggestions": [], "intent": "fallback"}
    if not text:
        reply["answer"] = "Posez-moi une question sur votre matériel, un logiciel ou vos tickets."
        return reply

    if any(w in norm for w in ["bonjour", "salut", "bonsoir", "hello"]):
        reply["intent"] = "greeting"
        reply["answer"] = "Bonjour ! Je peux vous aider à trouver une solution dans la base de connaissances, suivre vos tickets ou vous guider pour déclarer un incident."
        reply["suggestions"] = ["Comment déclarer un incident ?", "Où en est mon ticket ?", "Problème de VPN"]
        return reply

    if any(w in norm for w in ["declarer", "creer un ticket", "nouveau ticket", "signaler", "ouvrir un ticket"]) or ("comment" in norm and "ticket" in norm):
        reply["intent"] = "how_to_create"
        reply["answer"] = "Pour déclarer un incident, ouvrez le portail, cliquez sur « Nouveau ticket », décrivez le problème (titre, description, urgence) et joignez une capture d'écran si possible. Un numéro de ticket vous est attribué immédiatement."
        reply["links"] = [{"label": "Nouveau ticket", "url": "/tickets/nouveau"}, {"label": "Portail", "url": "/portail"}]
        return reply

    if any(w in norm for w in ["mon ticket", "mes tickets", "ou en est", "suivi", "statut de mon"]):
        reply["intent"] = "my_tickets"
        tickets = Ticket.objects.filter(requester=user).exclude(status__in=["closed"]).order_by("-created_at")[:5]
        if tickets:
            lines = [f"{t.number} — {t.title} ({dict(Ticket.STATUS_CHOICES).get(t.status, t.status)})" for t in tickets]
            reply["answer"] = "Voici vos tickets en cours :\n" + "\n".join(lines)
            reply["links"] = [{"label": f"{t.number}", "url": f"/tickets/{t.id}"} for t in tickets[:3]]
        else:
            reply["answer"] = "Vous n'avez aucun ticket en cours. Vous pouvez en créer un depuis le portail."
            reply["links"] = [{"label": "Nouveau ticket", "url": "/tickets/nouveau"}]
        return reply

    if any(w in norm for w in ["sla", "delai", "engagement", "prise en charge"]):
        reply["intent"] = "sla"
        reply["answer"] = "Les délais de prise en charge et de résolution dépendent de la priorité et de la catégorie du ticket. Vous pouvez consulter l'échéance SLA de chaque ticket dans sa fiche détaillée."
        return reply

    # Recherche KB
    articles = suggest_articles(text, text, limit=3)
    if articles:
        reply["intent"] = "kb"
        public = articles
        reply["answer"] = "Voici les articles les plus pertinents de la base de connaissances :"
        reply["links"] = [{"label": a["title"], "url": f"/connaissances/{a['id']}"} for a in public]
        reply["suggestions"] = ["Créer un ticket", "Mes tickets en cours"]
        return reply

    # Repli : classification et conseils
    category_label, _ = classify(text)
    reply["intent"] = "ask_ticket"
    reply["answer"] = (
        "Je n'ai pas trouvé d'article correspondant. Je peux vous aider à préparer un ticket"
        + (f" dans la catégorie « {category_label} »" if category_label else "")
        + ". Décrivez le problème et cliquez sur « Nouveau ticket » pour le transmettre au support."
    )
    reply["links"] = [{"label": "Nouveau ticket", "url": "/tickets/nouveau"}]
    return reply
