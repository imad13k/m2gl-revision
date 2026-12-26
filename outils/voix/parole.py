# -*- coding: utf-8 -*-
"""
Texte parlé : prépare la narration d'une scène pour la synthèse vocale (MeloTTS), sans toucher aux sous-titres.

- développe ce qu'une voix lit mal : sigles, identifiants de code, termes anglais, heures, pourcentages, symboles ;
- découpe en morceaux courts (phrases, puis « ; » et « : », puis les phrases trop longues à une virgule),
  chacun suivi d'une pause, pour que les phrases ne se mélangent pas.

Bibliothèque standard seulement. Les tableaux ci-dessous se modifient à la main : si un mot est mal prononcé,
ajoutez-le dans TERMES (ou SIGLES), puis relancez le script : les scènes concernées sont régénérées toutes seules.
Aperçu de tout le texte parlé : python generer_voix_melo.py --apercu   (écrit apercu-parole.md)
"""
import re

VERSION = "parole-1"  # changez-le pour forcer la régénération de toutes les pistes

# pauses (millisecondes) après chaque morceau
PAUSE_PHRASE = 380       # après . ! ?
PAUSE_POINT_VIRGULE = 280
PAUSE_DEUX_POINTS = 220
PAUSE_VIRGULE = 160      # phrase trop longue coupée à une virgule
LONGUEUR_MAX = 160       # au-delà, on coupe à la virgule la plus proche du milieu

# noms des lettres, écrits comme ils se prononcent
LETTRES = {"A": "a", "B": "bé", "C": "cé", "D": "dé", "E": "eu", "F": "èf", "G": "jé", "H": "ache", "I": "i",
           "J": "ji", "K": "ka", "L": "èl", "M": "èm", "N": "ène", "O": "o", "P": "pé", "Q": "ku", "R": "èr",
           "S": "èss", "T": "té", "U": "u", "V": "vé", "W": "double vé", "X": "iks", "Y": "i grec", "Z": "zèd"}

# sigles dits comme un mot, ou autrement qu'en épelant ; tous les autres sigles (2 à 6 majuscules) sont épelés
SIGLES = {
    "INCOSE": "Incosé", "ISO": "Iso", "IEEE": "i triple eu", "HAL": "Hal", "YARN": "Yarne", "JSON": "Jason",
    "SAST": "Saste", "DAST": "Daste", "HEAD": "hède", "ET": "et logique", "OU": "ou logique", "IA": "i a",
    "DOORS": "Dorz", "ARCADIA": "Arcadia", "SAT": "Sate", "UNSAT": "Eunsate", "UNKNOWN": "Eunnone",
}

# termes anglais ou techniques : forme écrite pour une prononciation française (appliqués mot entier, casse exacte)
TERMES = [
    # identifiants composés, avant le découpage camelCase
    ("hibernate.hbm2ddl.auto", "hibernate point ache bé èm deux dé dé èl point auto"),
    ("persistence.xml", "persistence point iks èm èl"), ("odoo.conf", "odoo point conf"),
    ("models.TransientModel", "models point Transient Model"), ("models.Model", "models point Model"),
    ("ir.actions.act_window", "ir point actions point act window"),
    ("rev-parse", "rève parse"), ("t-field", "té field"), ("F1-score", "èf un score"),
    ("Many2one", "Many to one"), ("One2many", "One to many"), ("Many2many", "Many to many"), ("i18n", "i dix-huit ène"),
    ("QWeb", "ku web"), ("MySQL", "Maï èss ku èl"), ("PostgreSQL", "Postgrèss ku èl"), ("NoSQL", "no èss ku èl"),
    ("DBaaS", "dé bé asse"), ("IaaS", "i asse"), ("PaaS", "passe"), ("SaaS", "sasse"), ("CaaS", "casse"), ("FaaS", "fasse"),
    ("JOnAS", "Jonasse"), ("MoSCoW", "Moscou"), ("BibTeX", "bib tèk"), ("EclEmma", "Éclemma"), ("JUnit", "ji unit"),
    ("JBoss", "ji boss"), ("GlassFish", "glass fish"), ("vSphere", "vé sphère"), ("PySpark", "païe spark"),
    ("HBase", "ache base"), ("GitHub", "guite heub"), ("JavaBeans", "java binnes"), ("JavaBean", "java bine"),
    ("OpenERP", "open eu èr pé"), ("Tiny ERP", "taïni eu èr pé"), ("Kubernetes", "kubernétisse"),
    ("Google Scholar", "Gougueul Scolar"), ("Mendeley", "Mendélé"), ("SpringerLink", "Springueur link"),
    ("ScienceDirect", "Science direct"), ("VirtualBox", "virtual box"), ("bare-metal", "bère métal"),
    ("CloudStack", "claoude stack"), ("OpenStack", "open stack"), ("OpenShift", "open chift"),
    ("Oracle Cloud", "Oracle claoude"), ("Mockito", "Mokito"), ("ShoppingCart", "shopping cart"),
    ("PHP-FPM", "pé ache pé èf pé èm"), ("META-INF", "méta inf"), ("FSTBank", "èf èss té bank"),
    ("design patterns", "dizaïne pattèrnes"), ("design pattern", "dizaïne pattèrne"),
    ("open source", "open sourcé"), ("back-end", "bak ènde"), ("front-end", "fronte ènde"),
    ("stateless", "stéïtlesse"), ("stateful", "stéïtfoul"), ("Stateless", "Stéïtlesse"), ("Stateful", "Stéïtfoul"),
    ("callbacks", "colle bakes"), ("callback", "colle bake"), ("NameNode", "nème node"), ("DataNodes", "data nodes"),
    ("DataNode", "data node"), ("MapReduce", "map réduce"), ("SparkSession", "spark session"),
    ("Enterprise", "Entreprise"), ("must, should, could, won't", "must, choude, coude, ouonte"),
    ("commit", "commite"), ("git", "guite"), ("template", "temm plète"), ("wizard", "ouizarde"),
    ("csv", "cé èss vé"), ("t-foreach", "té for each"), ("Xplore", "explore"), ("build", "bilde"),
    ("framework", "frèmouork"), ("bug", "beug"), ("stubs", "steubes"), ("stub", "steube"),
    ("all singles", "ol singueulz"), ("All singles", "Ol singueulz"), ("all pairs", "ol pèrz"), ("All pairs", "Ol pèrz"),
    ("getters", "guetteurs"), ("setters", "setteurs"), ("overwrite", "ovèr raïte"), ("scale-out", "skèle aoute"),
    ("hypercalls", "hyper colles"), ("Hadoop Distributed File System", "Hadoop distribiouted faïle système"),
    ("thenReturn", "then return"), ("thenThrow", "then throw"), ("inOrder", "in order"), ("hashCode", "hash code"),
    ("beans", "binnes"), ("bean", "bine"), ("Bean", "bine"), ("mock", "moque"), ("Mock", "Moque"),
    ("Teams", "Timz"), ("SysML", "Siss èm èl"), ("Teamcenter", "Tim centeur"), ("Codebeamer", "Code bimeur"),
    ("Jama Connect", "Jama connecte"), ("Systems Engineering", "Sistemz ènginiring"), ("Systems Engineer", "Sistemz ènginir"),
    ("Software Engineering", "Softouère ènginiring"), ("aiT", "a i té"), ("model checking", "modèle tchèkigne"),
]

# corrections propres à une scène : (module, scène) -> [(texte écrit, texte parlé)]
SCENES = {
    ("ir", "problem"): [("« Quel est l'impact de l'IA ? » est trop large", "La question « quel est l'impact de l'IA » est trop large")],
    ("is", "formalize"): [("« Le système doit être rapide » ne se vérifie pas", "La phrase « le système doit être rapide » ne se vérifie pas")],
    ("eth", "law"): [("La loi 90-11", "La loi quatre-vingt-dix onze")],
    ("eth", "overview"): [("loi algérienne 90-11", "loi algérienne quatre-vingt-dix onze")],
    ("bd", "overview"): [("salles N002 à N004", "salles ène zéro zéro deux à ène zéro zéro quatre")],
    ("bd", "cmd"): [("hdfs dfs", "ache dé èf èss, dé èf èss,"), ("ls pour", "èl èss pour"), ("mkdir", "make dir"),
                    ("put", "poute"), ("get", "guète"), ("cat pour", "katte pour"), ("rm pour", "èr èm pour")],
    ("cc", "q03"): [("On-premises", "Onne prémisses"), ("Off-premises", "Off prémisses"), ("Premises", "Prémisses")],
    ("cc", "q04"): [("Tenant veut", "Ténante veut"), ("multi-tenancy", "multi ténannecy"), ("un tenant", "un ténante")],
    ("is", "choix"): [("REQ-03", "rèque zéro trois"), ("TEST-03", "test zéro trois")],
    ("vv", "fm-ctl"): [("L'état s4", "L'état èss quatre"), ("L'état initial s1", "L'état initial èss un")],
    ("vv", "fm-industrie"): [("DO-178C", "dé o cent soixante-dix-huit cé"), ("MC/DC", "èm cé dé cé"), ("EN 50128", "eu èn cinquante mille cent vingt-huit")],
}

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def epeler(mot):
    return " ".join(LETTRES.get(c, c) for c in mot.upper())


def _remplacer_termes(t):
    for ecrit, parle in sorted(TERMES, key=lambda x: -len(x[0])):
        t = re.sub(r"(?<![\w.])" + re.escape(ecrit) + r"(?![\w])", parle, t)
    return t


def texte_parle(texte, lang="fr", cle=None):
    t = texte
    for ecrit, parle in SCENES.get(cle, []):
        t = t.replace(ecrit, parle)
    if lang != "fr":
        return re.sub(r"\s+", " ", t.replace("&", " and ").replace("%", " percent")).strip()

    # abréviations et symboles
    t = re.sub(r"\bMme\b\.?", "Madame", t)
    t = re.sub(r"\bM\. (?=[A-ZÀ-Ý])", "Monsieur ", t)
    t = re.sub(r"\bDr\b\.?", "Docteur", t)
    t = re.sub(r"\bPr\b\.?", "Professeur", t)
    t = re.sub(r"\bp\. ex\.", "par exemple", t)
    t = re.sub(r"\bex\. ", "par exemple ", t)
    t = re.sub(r"\betc\.", "et cetera.", t)
    t = re.sub(r"\bc\.-à-d\.", "c'est-à-dire", t)
    t = re.sub(r"\bn° ?", "numéro ", t)
    t = re.sub(r"\s*(?:→|=>)\s*", ", puis ", t)
    t = re.sub(r"\s*[—–]\s*", ", ", t)
    t = t.replace("·", ",").replace("…", ".")
    t = re.sub(r"\s*\(([^)]*)\)", r", \1,", t)
    t = re.sub(r"«\s*([^»]*?)\s*[?!.]?\s*»", r", \1,", t)  # citation : des virgules autour, sans ? ni point
    t = t.replace('"', "").replace("“", "").replace("”", "")
    t = re.sub(r"(\d) ?%", r"\1 pour cent", t)
    t = re.sub(r"\s*&\s*", " et ", t)
    t = re.sub(r"\s\+\s", " plus ", t)
    t = re.sub(r"\s=\s", " égal ", t)
    t = re.sub(r"\s<=?\s", " inférieur à ", t)
    t = re.sub(r"\s>=?\s", " supérieur à ", t)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b",
               lambda m: "%d %s%s" % (int(m.group(1)), MOIS[int(m.group(2)) - 1] if 1 <= int(m.group(2)) <= 12 else m.group(2),
                                     " " + m.group(3) if m.group(3) else ""), t)
    t = re.sub(r"(?<=[a-zà-ÿ])\s*/\s*(?=[a-zà-ÿ])", " ou ", t)

    # termes, puis identifiants de code
    t = _remplacer_termes(t)
    t = re.sub(r"__(\w+?)__", r"\1", t)                       # __init__ -> init
    t = re.sub(r"@(\w+)\.(\w+)", r"arobase \1 point \2", t)   # @api.depends
    t = re.sub(r"@(\w+)", r"arobase \1", t)                   # @Test
    t = re.sub(r"(?<![\w])_(\w)", r"underscore \1", t)        # _name
    t = re.sub(r"(?<=\w)_(?=\w)", " ", t)                     # group_by -> group by
    t = re.sub(r"(?<=[A-Za-z])\.(?=[A-Za-z])", " point ", t)  # models.Model
    t = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", t)           # ManyToOne -> Many To One
    t = _remplacer_termes(t)

    # nombres, heures, unités
    t = re.sub(r"\b1 h (\d\d)\b", r"une heure \1", t)
    t = re.sub(r"\b(\d{1,2}) h (\d\d)\b", r"\1 heures \2", t)
    t = re.sub(r"\b1 h\b", "une heure", t)
    t = re.sub(r"\b(\d{1,2}) h\b", r"\1 heures", t)
    t = re.sub(r"\b(\d+) ?Mo\b", r"\1 mégaoctets", t)
    t = re.sub(r"\b(\d+) ?Go\b", r"\1 gigaoctets", t)
    t = re.sub(r"\b(\d+) ?Ko\b", r"\1 kilooctets", t)
    t = re.sub(r"\b([A-Z]{1,3})-?(\d+)\b",                     # EX-01, F1, V2, A4
               lambda m: epeler(m.group(1)) + " " + re.sub(r"^0+(?=\d)", lambda z: "zéro " * len(z.group(0)), m.group(2)), t)
    t = re.sub(r"\b0(\d)\b", r"zéro \1", t)                    # polycopié 04
    t = re.sub(r"(?<=\d)-(?=\d)", " ", t)                      # 90-11
    t = re.sub(r"(?<=\d)-(?=[a-zà-ÿ])", " ", t)                # 2-chemins

    # sigles et lettres isolées (pas « L' », « D' »…)
    t = re.sub(r"\b[A-Z]{2,6}\b", lambda m: SIGLES.get(m.group(0), epeler(m.group(0))), t)
    t = re.sub(r"\b([A-HJ-Z])\b(?!['’])", lambda m: LETTRES[m.group(1)], t)
    t = re.sub(r"(?<![\w'’])I\b(?!['’])", "i", t)

    # ponctuation propre
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s+([,.;:!?])", lambda m: " " + m.group(1) if m.group(1) in ";:!?" else m.group(1), t)
    t = re.sub(r",\s*,", ",", t)
    t = re.sub(r",\s*([.;:!?])", r"\1", t)
    t = re.sub(r"^\s*,\s*", "", t)
    t = re.sub(r"([.!?])\s*,\s*", r"\1 ", t)
    t = t.strip()
    if t and t[-1] not in ".!?":
        t += "."
    return t[0].upper() + t[1:] if t else t


def _couper_long(morceau):
    """Coupe un morceau trop long à la virgule la plus proche du milieu (récursif)."""
    if len(morceau) <= LONGUEUR_MAX:
        return [morceau]
    milieu = len(morceau) // 2
    virgules = [m.start() for m in re.finditer(r", (?!\d)", morceau) if 25 < m.start() < len(morceau) - 25]
    if not virgules:
        return [morceau]
    i = min(virgules, key=lambda p: abs(p - milieu))
    return _couper_long(morceau[:i] + ",") + _couper_long(morceau[i + 2:])


def segments(texte, lang="fr", cle=None):
    """Liste de (morceau à dire, pause en ms après lui)."""
    t = texte_parle(texte, lang, cle)
    phrases = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=\S)", t) if p.strip()]
    out = []
    for p in phrases:
        parties = []
        for k, pv in enumerate(re.split(r"\s*;\s*", p)):
            sous = re.split(r"\s*:\s*", pv)
            # « : » ne coupe que si les deux côtés sont assez longs ; sinon il devient une virgule
            if len(sous) == 2 and len(sous[0]) >= 25 and len(sous[1]) >= 25:
                parties.append((sous[0] + ",", PAUSE_DEUX_POINTS))
                parties.append((sous[1], PAUSE_POINT_VIRGULE))
            else:
                parties.append((", ".join(sous), PAUSE_POINT_VIRGULE))
        if parties:
            parties[-1] = (parties[-1][0], PAUSE_PHRASE)
        for k, (txt, pause) in enumerate(parties):
            if k < len(parties) - 1 and not txt.endswith(","):
                txt = txt.rstrip(".") + ","
            bouts = _couper_long(txt)
            for j, b in enumerate(bouts):
                out.append((b, PAUSE_VIRGULE if j < len(bouts) - 1 else pause))
    if out:
        out[-1] = (out[-1][0], 0)
    return out


def empreinte(texte, lang="fr", cle=None):
    """Ce qui est gardé dans <scène>.txt : si le texte parlé ou les règles changent, la piste est refaite."""
    return VERSION + "\n" + "\n".join("%d|%s" % (p, s) for s, p in segments(texte, lang, cle)) + "\n"
