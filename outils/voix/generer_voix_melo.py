# -*- coding: utf-8 -*-
"""
Génère la voix off des explications avec MeloTTS (libre, gratuit, hors ligne, CPU), pour la comparer à Piper.

MeloTTS demande Python 3.11 au plus : il s'installe dans un environnement séparé (voir README.md).
Toutes les commandes se lancent depuis ce dossier outils\\voix, avec le Python de cet environnement :
    $melo = "$env:USERPROFILE\\melotts-env\\Scripts\\python.exe"

    & $melo generer_voix_melo.py --comparer fr is ir   # 3 scènes par module, dans <module>/voix-comparaison/ (rien d'écrasé)
    & $melo generer_voix_melo.py fr is ir --forcer     # remplace la voix du site (voix/fr/) par MeloTTS

Arguments, dans n'importe quel ordre (comme generer_voix_piper.py) :
    fr / en                langues (par défaut : fr ; l'anglais utilise la voix EN-US de MeloTTS)
    is ir eth cc erp vv al bd
                           modules (par défaut : tous)
    --comparer             mode comparaison : seulement quelques scènes par module, écrites dans
                           <module>/voix-comparaison/melo/<langue>/, à côté d'une copie des pistes Piper
                           (<module>/voix-comparaison/piper/<langue>/) ; met à jour la page comparaison-voix.html
    --scenes a,b,c         scènes à comparer (identifiants de textes.json) ; par défaut l'introduction,
                           une scène du milieu et la dernière avant le quiz
    --vitesse X            1.0 = normal, 1.1 = 10 % plus lent, 0.9 = 10 % plus rapide (comme pour Piper)
    --forcer               mode normal : régénère tout, et remplace aussi des pistes faites par un autre moteur (Piper)
    --wav                  garde des .wav au lieu de convertir en .mp3
    --oui                  ne pose pas la question de confirmation
    --limite N             accepté et ignoré

Hors mode comparaison, les pistes vont dans <module>/voix/<langue>/ (celles que lit la page). Si ce dossier a été
fait par Piper, rien n'y est écrit sans --forcer. Le premier lancement télécharge les modèles (environ 650 Mo :
voix française MeloTTS 208 Mo, BERT français 445 Mo) dans le cache Hugging Face de l'utilisateur.
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(os.path.dirname(ICI))
COMPARAISON_JSON = os.path.join(SITE, "comparaison-voix.json")

# fonctions partagées avec le script Piper (prononciation, conversion MP3), qui n'importe que la bibliothèque standard
_spec = importlib.util.spec_from_file_location("generer_voix_piper", os.path.join(ICI, "generer_voix_piper.py"))
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

MELO = {"fr": ("FR", "FR"), "en": ("EN", "EN-US")}  # langue -> (langue MeloTTS, locuteur)
CREDIT = ("Voix off générée avec MeloTTS (https://github.com/myshell-ai/MeloTTS, licence MIT, MyShell.ai), "
          "modèle %s (licence MIT) et BERT %s (licence MIT).\n")
MODELES = {"fr": ("myshell-ai/MeloTTS-French", "dbmdz/bert-base-french-europeana-cased"),
           "en": ("myshell-ai/MeloTTS-English", "bert-base-uncased")}


def lire_arguments(cles_modules):
    langues, modules, scenes, vitesse = [], [], None, 1.0
    comparer = forcer = wav = oui = False
    args, i = sys.argv[1:], 0
    while i < len(args):
        a = args[i].lower()
        if a in ("fr", "en"):
            langues.append(a)
        elif a in cles_modules:
            modules.append(a)
        elif a == "--comparer":
            comparer = True
        elif a == "--scenes" and i + 1 < len(args):
            i += 1
            scenes = [x.strip() for x in args[i].split(",") if x.strip()]
        elif a == "--vitesse" and i + 1 < len(args):
            i += 1
            vitesse = float(args[i].replace(",", "."))
        elif a in ("--limite", "--limit") and i + 1 < len(args):
            i += 1
        elif a == "--forcer":
            forcer = True
        elif a == "--wav":
            wav = True
        elif a in ("--oui", "-y"):
            oui = True
        elif a in ("-h", "--help", "/?"):
            print(__doc__)
            sys.exit(0)
        else:
            sys.exit("Argument inconnu : %s (generer_voix_melo.py --help)." % args[i])
        i += 1
    return langues or ["fr"], modules or list(cles_modules), scenes, vitesse, comparer, forcer, wav, oui


def scenes_a_comparer(m, choix):
    sc = m["scenes"]
    if choix:
        return [s for s in sc if s["id"] in choix]
    sans_quiz = [s for s in sc if s["id"] != "quiz"] or sc
    idx = sorted({0, len(sans_quiz) // 2, len(sans_quiz) - 1})
    return [sans_quiz[i] for i in idx]


def moteur_du_dossier(dossier):
    c = os.path.join(dossier, "CREDITS.txt")
    if not os.path.exists(c):
        return None
    t = open(c, encoding="utf-8").read()
    return "MeloTTS" if "MeloTTS" in t else "Piper" if "Piper" in t else "ElevenLabs" if "ElevenLabs" in t else "autre"


def piste_existante(base):
    for ext in (".mp3", ".wav"):
        if os.path.exists(base + ext):
            return base + ext
    return None


def maj_comparaison(entrees):
    """Ajoute ou remplace les scènes comparées dans comparaison-voix.json (lu par comparaison-voix.html)."""
    data = {"entrees": []}
    if os.path.exists(COMPARAISON_JSON):
        with open(COMPARAISON_JSON, encoding="utf-8") as f:
            data = json.load(f)
    cle = lambda e: (e["slug"], e["lang"], e["id"])
    garde = {cle(e): e for e in data.get("entrees", [])}
    for e in entrees:
        garde[cle(e)] = e
    data["entrees"] = sorted(garde.values(), key=lambda e: (e["ordre"], e["lang"], e["n"]))
    data["maj"] = time.strftime("%Y-%m-%d %H:%M")
    with open(COMPARAISON_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def main():
    with open(os.path.join(ICI, "textes.json"), encoding="utf-8") as f:
        mods = json.load(f)
    langues, choix, scenes_choisies, vitesse, comparer, forcer, wav, oui = lire_arguments([m["key"] for m in mods])

    a_faire, refus = [], []
    for lang in langues:
        for ordre, m in enumerate(mods):
            if m["key"] not in choix:
                continue
            if comparer:
                for s in scenes_a_comparer(m, scenes_choisies):
                    base = os.path.join(SITE, m["slug"], "voix-comparaison", "melo", lang, s["id"])
                    ancien = open(base + ".txt", encoding="utf-8").read() if os.path.exists(base + ".txt") else None
                    if forcer or not piste_existante(base) or ancien != s[lang]:
                        a_faire.append((lang, m, s, base))
                continue
            dossier = os.path.join(SITE, m["slug"], "voix", lang)
            autre = moteur_du_dossier(dossier)
            if autre and autre != "MeloTTS" and not forcer:
                refus.append("%s/voix/%s (fait avec %s)" % (m["slug"], lang, autre))
                continue
            for s in m["scenes"]:
                base = os.path.join(dossier, s["id"])
                ancien = open(base + ".txt", encoding="utf-8").read() if os.path.exists(base + ".txt") else None
                if forcer or not piste_existante(base) or ancien != s[lang]:
                    a_faire.append((lang, m, s, base))

    conv = P.convertisseur(wav)
    print("MeloTTS, %s :" % ("comparaison (dossiers voix-comparaison/, la voix du site ne change pas)" if comparer
                              else "voix du site (dossiers voix/)"))
    for lang in langues:
        for m in mods:
            k = [s for l, mm, s, _ in a_faire if l == lang and mm is m]
            if k:
                print("  %s  %-34s %3d pistes  %6d caractères%s" % (lang, m["title"], len(k), sum(len(s[lang]) for s in k),
                      "  (" + ", ".join(s["id"] for s in k) + ")" if comparer else ""))
    for r in refus:
        print("  ignoré : %s ; ajoutez --forcer pour le remplacer par MeloTTS" % r)
    total = sum(len(s[l]) for l, _, s, _ in a_faire)
    print("Total : %d pistes, %d caractères (environ %d min d'audio)." % (len(a_faire), total, round(total / 15 / 60) if total == 0 else max(1, round(total / 15 / 60))))
    print("Format : %s" % {"ffmpeg": "MP3 64 kb/s (ffmpeg)", "lameenc": "MP3 64 kb/s (lameenc)", "wav": "WAV"}[conv])

    entrees = []
    if comparer:
        # on prépare la page même si toutes les pistes MeloTTS sont déjà là (copie des pistes Piper à jour)
        for lang in langues:
            for ordre, m in enumerate(mods):
                if m["key"] not in choix:
                    continue
                for n, s in enumerate(scenes_a_comparer(m, scenes_choisies)):
                    entrees.append((ordre, n, lang, m, s))
    if not a_faire and not entrees:
        print("Rien à générer.")
        return

    if a_faire:
        try:
            import torch
            from melo.api import TTS
        except ImportError as e:
            sys.exit("MeloTTS n'est pas installé dans ce Python (%s).\n%s\nVoir README.md : il faut l'environnement Python 3.11."
                     % (e, sys.executable))
        if not oui and input("Continuer ? [o/N] ").strip().lower() not in ("o", "oui", "y", "yes"):
            print("Annulé.")
            return
        torch.set_num_threads(max(1, os.cpu_count() or 1))
        charges, debut, erreurs, fait = {}, time.time(), 0, 0
        for lang, m, s, base in a_faire:
            langue_melo, locuteur = MELO[lang]
            if lang not in charges:
                print("Chargement de MeloTTS %s (le premier lancement télécharge les modèles)…" % langue_melo)
                t0 = time.time()
                charges[lang] = TTS(language=langue_melo, device="cpu")
                print("  prêt en %d s" % (time.time() - t0))
            modele = charges[lang]
            t0 = time.time()
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    chemin_tmp = tmp.name
                modele.tts_to_file(P.prononcer(s[lang], lang), modele.hps.data.spk2id[locuteur], chemin_tmp,
                                   speed=1.0 / vitesse, quiet=True)
                with open(chemin_tmp, "rb") as f:
                    donnees = f.read()
                os.remove(chemin_tmp)
                os.makedirs(os.path.dirname(base), exist_ok=True)
                sortie = P.ecrire_audio(donnees, base, conv)
                autre = base + (".wav" if sortie.endswith(".mp3") else ".mp3")
                if os.path.exists(autre):
                    os.remove(autre)
                with open(base + ".txt", "w", encoding="utf-8") as f:
                    f.write(s[lang])
                with open(os.path.join(os.path.dirname(base), "CREDITS.txt"), "w", encoding="utf-8") as f:
                    f.write(CREDIT % MODELES[lang])
                fait += 1
                print("  OK  %s  (%s, %d Ko, %.0f s)" % (os.path.relpath(sortie, SITE).replace("\\", "/"), s["title_" + lang],
                                                       os.path.getsize(sortie) // 1024, time.time() - t0))
            except Exception as e:
                erreurs += 1
                print("  ERREUR %s/%s/%s : %s" % (m["slug"], lang, s["id"], e))
        print("Terminé : %d pistes en %d s%s." % (fait, time.time() - debut,
                                                  "" if not erreurs else ", %d erreur(s) ; relancez pour réessayer" % erreurs))

    if comparer:
        lignes, sans_piper = [], 0
        for ordre, n, lang, m, s in entrees:
            melo = piste_existante(os.path.join(SITE, m["slug"], "voix-comparaison", "melo", lang, s["id"]))
            src = piste_existante(os.path.join(SITE, m["slug"], "voix", lang, s["id"]))
            piper = None
            if src and moteur_du_dossier(os.path.dirname(src)) == "Piper":
                d = os.path.join(SITE, m["slug"], "voix-comparaison", "piper", lang)
                os.makedirs(d, exist_ok=True)
                piper = os.path.join(d, os.path.basename(src))
                shutil.copyfile(src, piper)
                shutil.copyfile(os.path.join(os.path.dirname(src), "CREDITS.txt"), os.path.join(d, "CREDITS.txt"))
            else:
                sans_piper += 1
            rel = lambda p: os.path.relpath(p, SITE).replace("\\", "/") if p else None
            lignes.append({"ordre": ordre, "n": n, "lang": lang, "slug": m["slug"], "module": m["title"], "id": s["id"],
                           "titre": s["title_" + lang], "texte": s[lang], "piper": rel(piper), "melo": rel(melo)})
        maj_comparaison(lignes)
        print("Page de comparaison mise à jour : comparaison-voix.html (%d scènes)." % len(lignes))
        if sans_piper:
            print("  %d scène(s) sans piste Piper : lancez d'abord generer_voix_piper.py pour ces modules." % sans_piper)
    print("Publiez ensuite : cd ..\\.. ; git add -A ; git commit -m \"Comparaison des voix\" ; git push")


if __name__ == "__main__":
    main()
