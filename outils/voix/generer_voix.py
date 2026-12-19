# -*- coding: utf-8 -*-
"""
Génère la voix off ElevenLabs des explications animées du site (une piste MP3 par scène).
Option payante : la méthode recommandée est Piper, gratuite et sans limite (generer_voix_piper.py, voir README.md).

Utilisation (PowerShell, depuis ce dossier outils\\voix) :
    $env:ELEVENLABS_API_KEY = "votre_clé"            # la clé reste dans cette fenêtre PowerShell
    python generer_voix.py fr is ir --limite 9000    # français, deux modules, 9 000 caractères au plus
    python generer_voix.py fr                        # français, tous les modules
    python generer_voix.py                           # français + anglais, tous les modules (≈ 78 600 caractères)

Arguments, dans n'importe quel ordre :
    fr / en                langues (par défaut : les deux)
    is ir eth cc erp vv al bd
                           modules (par défaut : tous) :
                           is = Ingénierie des systèmes, ir = Initiation à la recherche, eth = Éthique,
                           cc = Cloud, erp = ERP Odoo, vv = Validation et vérification,
                           al = Architectures logicielles (EJB), bd = Big Data
    --limite N             s'arrête avant de dépasser N caractères (les scènes suivantes gardent la voix du navigateur)

Options (variables d'environnement facultatives) :
    ELEVENLABS_VOICE_ID    identifiant d'une voix (par défaut : George, la même que pour GL 311)
    ELEVENLABS_MODEL       modèle (par défaut : eleven_multilingual_v2)

Résultat : <module>/voix/<fr|en>/<scène>.mp3 dans le dossier du site. La page lit ces pistes toute seule
et garde la voix du navigateur pour celles qui manquent. Seules les pistes absentes, ou dont le texte a
changé dans textes.json, sont (re)générées : le texte utilisé est gardé à côté, dans <scène>.txt.
Le script affiche le nombre de caractères et demande confirmation avant d'envoyer quoi que ce soit.
Ensuite, publiez les nouveaux fichiers (git add, commit, push) pour qu'ils apparaissent sur le site.
"""
import json
import os
import sys
import urllib.error
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(os.path.dirname(ICI))
API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"
VOIX_PAR_DEFAUT = "JBFqnCBsd6RMkjVDRZzb"  # « George », voix premade d'ElevenLabs


def lire_arguments(cles_modules):
    langues, modules, limite = [], [], None
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        a = args[i].lower()
        if a in ("fr", "en"):
            langues.append(a)
        elif a in cles_modules:
            modules.append(a)
        elif a in ("--limite", "--limit") and i + 1 < len(args):
            i += 1
            limite = int(args[i].replace(" ", "").replace("_", ""))
        else:
            sys.exit("Argument inconnu : %s (voir l'aide en tête du fichier)." % args[i])
        i += 1
    return langues or ["fr", "en"], modules or list(cles_modules), limite


def main():
    with open(os.path.join(ICI, "textes.json"), encoding="utf-8") as f:
        mods = json.load(f)
    par_cle = {m["key"]: m for m in mods}
    langues, choix, limite = lire_arguments([m["key"] for m in mods])

    # ce qui manque ou a changé, dans l'ordre des examens puis des scènes
    a_faire = []
    for lang in langues:
        for cle in [m["key"] for m in mods if m["key"] in choix]:
            m = par_cle[cle]
            for s in m["scenes"]:
                chemin = os.path.join(SITE, m["slug"], "voix", lang, s["id"] + ".mp3")
                txt = chemin[:-4] + ".txt"
                ancien = open(txt, encoding="utf-8").read() if os.path.exists(txt) else None
                if not os.path.exists(chemin) or ancien != s[lang]:
                    a_faire.append((lang, m, s, chemin))

    if limite is not None:
        garde, total = [], 0
        for x in a_faire:
            n = len(x[2][x[0]])
            if total + n > limite:
                break
            garde.append(x)
            total += n
        a_faire = garde

    print("Caractères à générer, par module :")
    for lang in langues:
        for m in mods:
            n = sum(len(s[lang]) for l, mm, s, _ in a_faire if l == lang and mm is m)
            k = sum(1 for l, mm, s, _ in a_faire if l == lang and mm is m)
            if k:
                print("  %s  %-34s %3d pistes  %6d caractères" % (lang, m["title"], k, n))
    total = sum(len(s[lang]) for lang, m, s, _ in a_faire)
    print("Total : %d pistes, %d caractères (offre gratuite ElevenLabs : 10 000 caractères par mois)." % (len(a_faire), total))
    if not a_faire:
        print("Rien à générer : tout est déjà à jour.")
        return

    cle = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not cle:
        sys.exit('Clé absente. Dans PowerShell : $env:ELEVENLABS_API_KEY = "votre_clé" puis relancez.')
    voix = os.environ.get("ELEVENLABS_VOICE_ID", VOIX_PAR_DEFAUT).strip()
    modele = os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2").strip()
    print("Voix : %s | modèle : %s" % (voix, modele))
    if input("Continuer ? [o/N] ").strip().lower() not in ("o", "oui", "y", "yes"):
        print("Annulé, rien n'a été envoyé.")
        return

    erreurs = 0
    for lang, m, s, chemin in a_faire:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        corps = json.dumps({
            "text": s[lang],
            "model_id": modele,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.15, "use_speaker_boost": True},
        }).encode("utf-8")
        req = urllib.request.Request(API.format(voice=voix), data=corps, method="POST", headers={
            "xi-api-key": cle,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        })
        try:
            with urllib.request.urlopen(req, timeout=120) as rep:
                audio = rep.read()
            with open(chemin, "wb") as f:
                f.write(audio)
            with open(chemin[:-4] + ".txt", "w", encoding="utf-8") as f:
                f.write(s[lang])
            print("  OK  %s/voix/%s/%s.mp3  (%s, %d Ko)" % (m["slug"], lang, s["id"], s["title_" + lang], len(audio) // 1024))
        except urllib.error.HTTPError as e:
            erreurs += 1
            detail = e.read().decode("utf-8", "replace")[:300]
            print("  ERREUR %s/%s/%s : HTTP %d %s" % (m["slug"], lang, s["id"], e.code, detail))
            if e.code in (401, 403):
                sys.exit("Clé refusée par ElevenLabs : vérifiez-la, puis relancez.")
            if e.code == 429 or "quota" in detail.lower():
                sys.exit("Quota ou limite atteint : relancez plus tard, les fichiers déjà créés sont gardés.")
        except urllib.error.URLError as e:
            erreurs += 1
            print("  ERREUR %s/%s/%s : %s" % (m["slug"], lang, s["id"], e.reason))

    print("Terminé%s." % ("" if not erreurs else " avec %d erreur(s) ; relancez pour réessayer" % erreurs))
    print("Publiez ensuite les nouveaux fichiers : git add -A ; git commit -m \"Voix off\" ; git push")


if __name__ == "__main__":
    main()
