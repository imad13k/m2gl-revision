# -*- coding: utf-8 -*-
"""
Génère la voix off des explications avec MeloTTS (libre, gratuit, hors ligne, CPU) : la voix par défaut du site.

Chaque scène est préparée par parole.py (sigles, code, termes anglais, heures… écrits pour être bien lus),
puis dite morceau par morceau : chaque phrase, et chaque partie séparée par « ; » ou « : », est synthétisée à part,
débarrassée de ses silences, puis recollée avec une vraie pause (380 ms après une phrase, 280 après « ; »,
220 après « : », 160 dans une phrase longue coupée à une virgule). Les phrases ne se mélangent plus.

MeloTTS demande Python 3.11 au plus : il s'installe dans un environnement séparé (voir README.md).
Commandes à lancer depuis ce dossier outils\\voix, avec le Python de cet environnement :
    & "$env:USERPROFILE\\melotts-env\\Scripts\\python.exe" generer_voix_melo.py fr is ir --forcer
    & "$env:USERPROFILE\\melotts-env\\Scripts\\python.exe" generer_voix_melo.py fr eth cc erp vv al bd
Sans MeloTTS (n'importe quel Python) :
    python generer_voix_melo.py --apercu           # écrit apercu-parole.md : tout le texte tel qu'il sera dit

Arguments, dans n'importe quel ordre (comme generer_voix_piper.py) :
    fr / en                langues (par défaut : fr ; l'anglais utilise la voix EN-US de MeloTTS)
    is ir eth cc erp vv al bd
                           modules (par défaut : tous)
    --forcer               régénère tout, et remplace aussi des pistes faites par un autre moteur (Piper)
    --vitesse X            1.0 = normal, 1.1 = 10 % plus lent, 0.9 = 10 % plus rapide (les pauses suivent)
    --comparer             seulement 3 scènes par module, dans <module>/voix-comparaison/melo/<langue>/,
                           à côté d'une copie des pistes Piper ; met à jour la page comparaison-voix.html
    --scenes a,b,c         scènes à comparer (identifiants de textes.json)
    --apercu               écrit apercu-parole.md (texte parlé de chaque scène, découpage et pauses) et s'arrête
    --wav                  garde des .wav au lieu de convertir en .mp3
    --oui                  ne pose pas la question de confirmation
    --limite N             accepté et ignoré

Une piste n'est refaite que si son texte parlé change (ou les règles de parole.py) : <scène>.txt garde
l'empreinte du texte dit. Le premier lancement télécharge les modèles (environ 650 Mo : voix française
MeloTTS 208 Mo, BERT français 445 Mo) dans le cache Hugging Face de l'utilisateur.
"""
import array
import importlib.util
import io
import json
import os
import shutil
import sys
import time
import wave

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(os.path.dirname(ICI))
COMPARAISON_JSON = os.path.join(SITE, "comparaison-voix.json")


def _charger(nom):
    spec = importlib.util.spec_from_file_location(nom, os.path.join(ICI, nom + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P = _charger("generer_voix_piper")  # conversion MP3 (ffmpeg, lameenc ou WAV)
PAROLE = _charger("parole")          # texte parlé, découpage, pauses

MELO = {"fr": ("FR", "FR"), "en": ("EN", "EN-US")}  # langue -> (langue MeloTTS, locuteur)
CREDIT = ("Voix off générée avec MeloTTS (https://github.com/myshell-ai/MeloTTS, licence MIT, MyShell.ai), "
          "modèle %s (licence MIT) et BERT %s (licence MIT).\n")
MODELES = {"fr": ("myshell-ai/MeloTTS-French", "dbmdz/bert-base-french-europeana-cased"),
           "en": ("myshell-ai/MeloTTS-English", "bert-base-uncased")}
SEUIL = 0.012       # amplitude sous laquelle on considère que c'est du silence (sur 1.0)
MARGE_MS = 25       # silence gardé avant et après chaque morceau


def lire_arguments(cles_modules):
    langues, modules, scenes, vitesse = [], [], None, 1.0
    comparer = forcer = wav = oui = apercu = False
    args, i = sys.argv[1:], 0
    while i < len(args):
        a = args[i].lower()
        if a in ("fr", "en"):
            langues.append(a)
        elif a in cles_modules:
            modules.append(a)
        elif a == "--comparer":
            comparer = True
        elif a == "--apercu":
            apercu = True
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
    return langues or ["fr"], modules or list(cles_modules), scenes, vitesse, comparer, forcer, wav, oui, apercu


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


def a_refaire(base, empreinte, forcer):
    if forcer or not piste_existante(base) or not os.path.exists(base + ".txt"):
        return True
    return open(base + ".txt", encoding="utf-8").read() != empreinte


# ---------- audio : MeloTTS rend des flottants ; on travaille ensuite en PCM 16 bits mono ----------

def en_pcm16(audio):
    """Tableau de flottants (numpy ou liste) -> array('h')."""
    if hasattr(audio, "astype"):
        import numpy as np
        a = np.clip(np.asarray(audio, dtype=np.float32).reshape(-1), -1.0, 1.0)
        return array.array("h", (a * 32767).astype("<i2").tobytes())
    return array.array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in audio))


def rogner(pcm, taux):
    """Enlève le silence au début et à la fin d'un morceau, en gardant une petite marge."""
    seuil, marge = int(SEUIL * 32767), int(taux * MARGE_MS / 1000)
    debut, fin = 0, len(pcm)
    while debut < fin and abs(pcm[debut]) < seuil:
        debut += 1
    while fin > debut and abs(pcm[fin - 1]) < seuil:
        fin -= 1
    if debut >= fin:
        return array.array("h")
    return pcm[max(0, debut - marge):min(len(pcm), fin + marge)]


def assembler(morceaux, taux):
    """morceaux : liste de (array('h'), pause_ms). Renvoie un fichier WAV complet (bytes)."""
    tout = array.array("h")
    for pcm, pause in morceaux:
        tout.extend(pcm)
        if pause:
            tout.extend(array.array("h", bytes(2 * int(taux * pause / 1000))))
    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taux)
        w.writeframes(tout.tobytes())
    return tampon.getvalue()


def ecrire_apercu(mods, choix, langues):
    lignes = ["# Texte parlé (aperçu généré par generer_voix_melo.py --apercu)", "",
              "Chaque ligne est un morceau dit d'une traite ; le nombre entre crochets est la pause qui suit (ms).",
              "Pour corriger une prononciation, modifiez parole.py (TERMES, SIGLES ou SCENES).", ""]
    for lang in langues:
        for m in mods:
            if m["key"] not in choix:
                continue
            lignes.append("## %s (%s)" % (m["title"], lang))
            for s in m["scenes"]:
                lignes += ["", "### %s · `%s`" % (s["title_" + lang], s["id"]), "", "> " + s[lang], ""]
                lignes += ["- [%d] %s" % (p, t) for t, p in PAROLE.segments(s[lang], lang, (m["key"], s["id"]))]
            lignes.append("")
    chemin = os.path.join(ICI, "apercu-parole.md")
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lignes) + "\n")
    print("Aperçu écrit : %s" % chemin)


def maj_comparaison(entrees):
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
    langues, choix, scenes_choisies, vitesse, comparer, forcer, wav, oui, apercu = lire_arguments([m["key"] for m in mods])
    if apercu:
        ecrire_apercu(mods, choix, langues)
        return

    a_faire, refus = [], []
    for lang in langues:
        for m in mods:
            if m["key"] not in choix:
                continue
            if comparer:
                dossier, liste = os.path.join(SITE, m["slug"], "voix-comparaison", "melo", lang), scenes_a_comparer(m, scenes_choisies)
            else:
                dossier, liste = os.path.join(SITE, m["slug"], "voix", lang), m["scenes"]
                autre = moteur_du_dossier(dossier)
                if autre and autre != "MeloTTS" and not forcer:
                    refus.append("%s/voix/%s (fait avec %s)" % (m["slug"], lang, autre))
                    continue
            for s in liste:
                base = os.path.join(dossier, s["id"])
                emp = PAROLE.empreinte(s[lang], lang, (m["key"], s["id"]))
                if a_refaire(base, emp, forcer):
                    a_faire.append((lang, m, s, base, emp))

    conv = P.convertisseur(wav)
    print("MeloTTS, %s :" % ("comparaison (dossiers voix-comparaison/, la voix du site ne change pas)" if comparer
                              else "voix du site (dossiers voix/)"))
    for lang in langues:
        for m in mods:
            k = [s for l, mm, s, _, _ in a_faire if l == lang and mm is m]
            if k:
                n = sum(len(PAROLE.segments(s[lang], lang, (m["key"], s["id"]))) for s in k)
                print("  %s  %-34s %3d pistes  %4d morceaux  %6d caractères" % (lang, m["title"], len(k), n,
                                                                              sum(len(s[lang]) for s in k)))
    for r in refus:
        print("  ignoré : %s ; ajoutez --forcer pour le remplacer par MeloTTS" % r)
    total = sum(len(s[l]) for l, _, s, _, _ in a_faire)
    minutes = total / 14 / 60
    print("Total : %d pistes, %d caractères (environ %d min d'audio ; compter à peu près autant de minutes de calcul"
          " sur un processeur de bureau, à vérifier sur la première scène)." % (len(a_faire), total, round(minutes)))
    print("Format : %s" % {"ffmpeg": "MP3 64 kb/s (ffmpeg)", "lameenc": "MP3 64 kb/s (lameenc)", "wav": "WAV"}[conv])

    entrees = []
    if comparer:
        for lang in langues:
            for ordre, m in enumerate(mods):
                if m["key"] in choix:
                    entrees += [(ordre, n, lang, m, s) for n, s in enumerate(scenes_a_comparer(m, scenes_choisies))]
    if not a_faire and not entrees:
        print("Rien à générer : tout est déjà à jour.")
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
        for numero, (lang, m, s, base, emp) in enumerate(a_faire, 1):
            langue_melo, locuteur = MELO[lang]
            if lang not in charges:
                print("Chargement de MeloTTS %s (le premier lancement télécharge les modèles)…" % langue_melo)
                t0 = time.time()
                charges[lang] = TTS(language=langue_melo, device="cpu")
                print("  prêt en %d s" % (time.time() - t0))
            modele = charges[lang]
            taux = modele.hps.data.sampling_rate
            spk = modele.hps.data.spk2id[locuteur]
            t0 = time.time()
            try:
                morceaux = []
                for texte, pause in PAROLE.segments(s[lang], lang, (m["key"], s["id"])):
                    audio = modele.tts_to_file(texte, spk, None, speed=1.0 / vitesse, quiet=True)
                    morceaux.append((rogner(en_pcm16(audio), taux), int(pause * vitesse)))
                os.makedirs(os.path.dirname(base), exist_ok=True)
                sortie = P.ecrire_audio(assembler(morceaux, taux), base, conv)
                autre = base + (".wav" if sortie.endswith(".mp3") else ".mp3")
                if os.path.exists(autre):
                    os.remove(autre)
                with open(base + ".txt", "w", encoding="utf-8", newline="\n") as f:
                    f.write(emp)
                with open(os.path.join(os.path.dirname(base), "CREDITS.txt"), "w", encoding="utf-8") as f:
                    f.write(CREDIT % MODELES[lang])
                fait += 1
                ecoule = time.time() - debut
                reste = ecoule / numero * (len(a_faire) - numero)
                print("  OK  %s  (%s, %d morceaux, %d Ko, %.0f s ; reste environ %d min)" % (
                    os.path.relpath(sortie, SITE).replace("\\", "/"), s["title_" + lang], len(morceaux),
                    os.path.getsize(sortie) // 1024, time.time() - t0, round(reste / 60)))
            except Exception as e:  # une scène ratée n'arrête pas les autres
                erreurs += 1
                print("  ERREUR %s/%s/%s : %s" % (m["slug"], lang, s["id"], e))
        print("Terminé : %d pistes en %d min%s." % (fait, round((time.time() - debut) / 60),
                                                    "" if not erreurs else ", %d erreur(s) ; relancez pour réessayer" % erreurs))

    if comparer:
        lignes, sans_piper = [], 0
        rel = lambda p: os.path.relpath(p, SITE).replace("\\", "/") if p else None
        for ordre, n, lang, m, s in entrees:
            melo = piste_existante(os.path.join(SITE, m["slug"], "voix-comparaison", "melo", lang, s["id"]))
            src = piste_existante(os.path.join(SITE, m["slug"], "voix", lang, s["id"]))
            d = os.path.join(SITE, m["slug"], "voix-comparaison", "piper", lang)
            piper = piste_existante(os.path.join(d, s["id"]))  # copie déjà faite : on la garde
            if src and moteur_du_dossier(os.path.dirname(src)) == "Piper":
                os.makedirs(d, exist_ok=True)
                piper = os.path.join(d, os.path.basename(src))
                shutil.copyfile(src, piper)
                shutil.copyfile(os.path.join(os.path.dirname(src), "CREDITS.txt"), os.path.join(d, "CREDITS.txt"))
            if not piper:
                sans_piper += 1
            lignes.append({"ordre": ordre, "n": n, "lang": lang, "slug": m["slug"], "module": m["title"], "id": s["id"],
                           "titre": s["title_" + lang], "texte": s[lang], "piper": rel(piper), "melo": rel(melo)})
        maj_comparaison(lignes)
        print("Page de comparaison mise à jour : comparaison-voix.html (%d scènes)." % len(lignes))
        if sans_piper:
            print("  %d scène(s) sans piste Piper à comparer." % sans_piper)
    print("Publiez ensuite : cd ..\\.. ; git add -A ; git commit -m \"Voix off MeloTTS\" ; git push")


if __name__ == "__main__":
    main()
