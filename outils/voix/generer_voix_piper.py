# -*- coding: utf-8 -*-
"""
Génère la voix off des explications animées avec Piper (synthèse vocale libre, gratuite, hors ligne) :
une piste par scène, sans limite de caractères ni clé.

Installation (une seule fois, PowerShell) :
    pip install piper-tts
    python -m piper_tts.download_voices fr_FR-siwis-medium en_GB-cori-medium --data-dir piper-voix

Utilisation, depuis ce dossier outils\\voix :
    python generer_voix_piper.py fr is ir          # français, Ingénierie des systèmes + Initiation à la recherche
    python generer_voix_piper.py fr                # français, tous les modules
    python generer_voix_piper.py                   # français + anglais, tous les modules

Arguments, dans n'importe quel ordre :
    fr / en                langues (par défaut : les deux)
    is ir eth cc erp vv al bd
                           modules (par défaut : tous) : is = Ingénierie des systèmes, ir = Initiation à la recherche,
                           eth = Éthique, cc = Cloud, erp = ERP Odoo, vv = Validation et vérification,
                           al = Architectures logicielles (EJB), bd = Big Data
    --voix NOM             voix française : siwis (femme, par défaut), pierre (homme), jessica (femme), tom (homme)
                           ou anglaise : cori (femme, par défaut), lessac (femme) ; plusieurs : --voix pierre --voix cori
    --vitesse X            1.0 = normal, 1.1 = 10 % plus lent, 0.9 = 10 % plus rapide (défaut 1.0)
    --forcer               régénère aussi les pistes déjà à jour (par exemple après un changement de voix),
                           et remplace des pistes faites par un autre moteur (MeloTTS, ElevenLabs)
    --wav                  garde des fichiers .wav (la page les lit aussi) au lieu de convertir en .mp3
    --oui                  ne pose pas la question de confirmation
    --limite N             accepté et ignoré (sert au script ElevenLabs ; Piper n'a pas de limite)

Les voix (.onnx + .onnx.json) se placent dans outils\\voix\\piper-voix\\ (ce dossier n'est pas publié).
Résultat : <module>/voix/<fr|en>/<scène>.mp3 dans le dossier du site, lu tout seul par la page ;
la voix du navigateur prend le relais pour les pistes absentes. Seules les pistes absentes, ou dont le
texte a changé dans textes.json, sont (re)générées : le texte utilisé est gardé à côté, dans <scène>.txt.
Conversion en MP3 : ffmpeg s'il est installé, sinon le module Python lameenc, sinon fichiers .wav.
Ensuite, publiez les nouveaux fichiers (git add, commit, push) pour qu'ils apparaissent sur le site.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave

ICI = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(os.path.dirname(ICI))
DOSSIER_VOIX = os.path.join(ICI, "piper-voix")

# nom court -> (langue, modèle Piper, locuteur, licence du jeu de données d'après la fiche du modèle)
VOIX = {
    "siwis":   ("fr", "fr_FR-siwis-medium", None, "CC BY 4.0 (corpus SIWIS)"),
    "pierre":  ("fr", "fr_FR-upmc-medium", "pierre", "CC BY-SA 4.0 (corpus UPMC Pierre)"),
    "jessica": ("fr", "fr_FR-upmc-medium", "jessica", "CC BY-SA 4.0 (corpus UPMC Jessica)"),
    "tom":     ("fr", "fr_FR-tom-medium", None, "AGPLv3 (modèle Tjiho/French-tts-model-piper)"),
    "cori":    ("en", "en_GB-cori-medium", None, "CC BY 4.0 (Hi-Fi TTS, NVIDIA)"),
    "lessac":  ("en", "en_US-lessac-medium", None, "licence de recherche Lessac/Blizzard 2013 : à éviter pour un site public"),
}
PAR_DEFAUT = {"fr": "siwis", "en": "cori"}

# petites corrections de prononciation (le texte gardé dans <scène>.txt reste celui de textes.json)
PRONONCIATION = {
    "fr": [(r"\bMme\b", "Madame"), (r"\bM\. (?=[A-Z])", "Monsieur "), (r"\bDr\b\.?", "Docteur"),
           (r"\bTP\b", "T P"), (r"\bTD\b", "T D"), (r"\bQCM\b", "Q C M"), (r"\bERP\b", "E R P"),
           (r"\bEJB\b", "E J B"), (r"\bJEE\b", "J E E"), (r"\bHDFS\b", "H D F S"), (r"\bV&V\b", "V et V"),
           (r"\bIaaS\b", "I a a S"), (r"\bPaaS\b", "P a a S"), (r"\bSaaS\b", "S a a S"), (r"\s*→\s*", ", puis "),
           (r"(\d) h (\d\d)", r"\1 heures \2"), (r"(\d) h\b", r"\1 heures"), (r"\bp\. ex\.", "par exemple")],
    "en": [(r"\bMme\b", "Madam"), (r"\bM\. (?=[A-Z])", "Mister "), (r"\s*→\s*", ", then ")],
}


def lire_arguments(cles_modules):
    langues, modules, voix, vitesse = [], [], {}, 1.0
    forcer = wav = oui = False
    args, i = sys.argv[1:], 0
    while i < len(args):
        a = args[i].lower()
        if a in ("fr", "en"):
            langues.append(a)
        elif a in cles_modules:
            modules.append(a)
        elif a == "--voix" and i + 1 < len(args):
            i += 1
            nom = args[i].lower()
            if nom not in VOIX:
                sys.exit("Voix inconnue : %s. Choix : %s." % (args[i], ", ".join(VOIX)))
            voix[VOIX[nom][0]] = nom
        elif a == "--vitesse" and i + 1 < len(args):
            i += 1
            vitesse = float(args[i].replace(",", "."))
        elif a in ("--limite", "--limit") and i + 1 < len(args):
            i += 1  # sans objet pour Piper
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
            sys.exit("Argument inconnu : %s (python generer_voix_piper.py --help)." % args[i])
        i += 1
    langues = langues or ["fr", "en"]
    voix = {l: voix.get(l, PAR_DEFAUT[l]) for l in langues}
    return langues, modules or list(cles_modules), voix, vitesse, forcer, wav, oui


def chemin_modele(modele):
    onnx = os.path.join(DOSSIER_VOIX, modele + ".onnx")
    return onnx if os.path.exists(onnx) and os.path.exists(onnx + ".json") else None


def convertisseur(wav):
    if wav:
        return "wav"
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    try:
        import lameenc  # noqa: F401
        return "lameenc"
    except ImportError:
        return "wav"


def prononcer(texte, lang):
    for motif, rempl in PRONONCIATION[lang]:
        texte = re.sub(motif, rempl, texte)
    return texte


def ecrire_audio(donnees_wav, chemin_sans_ext, conv):
    """donnees_wav : fichier WAV complet en mémoire. Écrit .mp3 (ou .wav) et renvoie le chemin écrit."""
    if conv == "wav":
        sortie = chemin_sans_ext + ".wav"
        with open(sortie, "wb") as f:
            f.write(donnees_wav)
        return sortie
    sortie = chemin_sans_ext + ".mp3"
    if conv == "ffmpeg":
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(donnees_wav)
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name, "-ac", "1", "-b:a", "64k", sortie], check=True)
        finally:
            os.remove(tmp.name)
        return sortie
    import lameenc
    with wave.open(io.BytesIO(donnees_wav), "rb") as w:
        taux, canaux, pcm = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    enc = lameenc.Encoder()
    enc.set_bit_rate(64)
    enc.set_in_sample_rate(taux)
    enc.set_channels(canaux)
    enc.set_quality(2)
    with open(sortie, "wb") as f:
        f.write(enc.encode(pcm) + enc.flush())
    return sortie


def main():
    with open(os.path.join(ICI, "textes.json"), encoding="utf-8") as f:
        mods = json.load(f)
    langues, choix, voix, vitesse, forcer, wav, oui = lire_arguments([m["key"] for m in mods])

    a_faire = []
    for lang in langues:
        for m in mods:
            if m["key"] not in choix:
                continue
            credits = os.path.join(SITE, m["slug"], "voix", lang, "CREDITS.txt")
            if not forcer and os.path.exists(credits) and "Piper" not in open(credits, encoding="utf-8").read():
                print("  ignoré : %s/voix/%s a été fait avec un autre moteur ; ajoutez --forcer pour le remplacer par Piper"
                      % (m["slug"], lang))
                continue
            for s in m["scenes"]:
                base = os.path.join(SITE, m["slug"], "voix", lang, s["id"])
                txt = base + ".txt"
                ancien = open(txt, encoding="utf-8").read() if os.path.exists(txt) else None
                existe = os.path.exists(base + ".mp3") or os.path.exists(base + ".wav")
                if forcer or not existe or ancien != s[lang]:
                    a_faire.append((lang, m, s, base))

    conv = convertisseur(wav)
    print("Pistes à générer avec Piper :")
    for lang in langues:
        for m in mods:
            k = sum(1 for l, mm, _, _ in a_faire if l == lang and mm is m)
            n = sum(len(s[lang]) for l, mm, s, _ in a_faire if l == lang and mm is m)
            if k:
                print("  %s  %-34s %3d pistes  %6d caractères" % (lang, m["title"], k, n))
    total = sum(len(s[l]) for l, _, s, _ in a_faire)
    print("Total : %d pistes, %d caractères (environ %d min d'audio)." % (len(a_faire), total, round(total / 15 / 60)))
    if not a_faire:
        print("Rien à générer : tout est déjà à jour (ajoutez --forcer pour tout refaire).")
        return

    manquants = []
    for lang in sorted({l for l, _, _, _ in a_faire}):
        nom = voix[lang]
        _, modele, locuteur, licence = VOIX[nom]
        ok = chemin_modele(modele)
        print("Voix %s : %s (%s%s) · licence : %s%s" % (lang, nom, modele, ", locuteur " + locuteur if locuteur else "",
                                                       licence, "" if ok else "  ← FICHIERS ABSENTS"))
        if not ok:
            manquants.append(modele)
    print("Format : %s" % {"ffmpeg": "MP3 64 kb/s (ffmpeg)", "lameenc": "MP3 64 kb/s (lameenc)",
                           "wav": "WAV (plus lourd ; installez ffmpeg ou « pip install lameenc » pour du MP3)"}[conv])
    if manquants:
        print("\nVoix à télécharger dans %s :" % DOSSIER_VOIX)
        print("  python -m piper_tts.download_voices %s --data-dir piper-voix" % " ".join(manquants))
        sys.exit(1)

    try:
        from piper_tts import PiperVoice, SynthesisConfig
    except ImportError:
        try:
            from piper import PiperVoice, SynthesisConfig  # piper-tts avant 1.9
        except ImportError:
            sys.exit("Piper n'est pas installé : pip install piper-tts")

    if not oui and input("Continuer ? [o/N] ").strip().lower() not in ("o", "oui", "y", "yes"):
        print("Annulé.")
        return

    charges = {}
    debut, erreurs, fait = time.time(), 0, 0
    for lang, m, s, base in a_faire:
        nom = voix[lang]
        _, modele, locuteur, _ = VOIX[nom]
        if modele not in charges:
            print("Chargement de %s…" % modele)
            charges[modele] = PiperVoice.load(chemin_modele(modele))
        pv = charges[modele]
        reglages = {"length_scale": vitesse, "sentence_silence": 0.35}
        if locuteur:
            reglages["speaker_id"] = pv.config.speaker_id_map[locuteur]
        try:
            tampon = io.BytesIO()
            with wave.open(tampon, "wb") as w:
                pv.synthesize_wav(prononcer(s[lang], lang), w, syn_config=SynthesisConfig(**reglages))
            os.makedirs(os.path.dirname(base), exist_ok=True)
            sortie = ecrire_audio(tampon.getvalue(), base, conv)
            autre = base + (".wav" if sortie.endswith(".mp3") else ".mp3")
            if os.path.exists(autre):
                os.remove(autre)  # une seule version par scène
            with open(base + ".txt", "w", encoding="utf-8") as f:
                f.write(s[lang])
            fait += 1
            print("  OK  %s/voix/%s/%s  (%s, %d Ko)" % (m["slug"], lang, os.path.basename(sortie), s["title_" + lang],
                                                       os.path.getsize(sortie) // 1024))
        except Exception as e:  # une scène ratée n'arrête pas les autres
            erreurs += 1
            print("  ERREUR %s/%s/%s : %s" % (m["slug"], lang, s["id"], e))

    # crédits des voix, exigés par les licences CC BY / CC BY-SA
    for lang in sorted({l for l, _, _, _ in a_faire}):
        _, modele, locuteur, licence = VOIX[voix[lang]]
        for m in mods:
            d = os.path.join(SITE, m["slug"], "voix", lang)
            if os.path.isdir(d):
                with open(os.path.join(d, "CREDITS.txt"), "w", encoding="utf-8") as f:
                    f.write("Voix off générée avec Piper (https://github.com/OHF-voice/piper1-gpl), modèle %s%s.\n"
                            "Jeu de données de la voix : %s. Fiche : https://huggingface.co/rhasspy/piper-voices\n"
                            % (modele, ", locuteur " + locuteur if locuteur else "", licence))

    print("Terminé : %d pistes en %d s%s." % (fait, time.time() - debut,
                                              "" if not erreurs else ", %d erreur(s) ; relancez pour réessayer" % erreurs))
    print("Publiez ensuite : cd ..\\.. ; git add -A ; git commit -m \"Voix off Piper\" ; git push")


if __name__ == "__main__":
    main()
