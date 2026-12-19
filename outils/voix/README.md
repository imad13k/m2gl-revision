# Voix off enregistrée des explications

Deux moteurs gratuits : **Piper** (par défaut, léger) et **MeloTTS** (à comparer : page `comparaison-voix.html`). ElevenLabs reste une option payante.

Chaque explication lit d'elle-même les pistes `voix/<fr|en>/<scène>.mp3` (ou `.wav`) placées à côté de sa page.
Pour une scène sans piste, c'est la voix du navigateur qui lit le texte. Le texte de chaque scène est dans `textes.json`.

## Piper (recommandé : gratuit, hors ligne, sans limite)

Commandes PowerShell, à lancer depuis ce dossier :

```powershell
cd C:\Users\BIOSTAR\Documents\m2gl-revision\outils\voix
```

1. Installer Piper (une fois) :

   ```powershell
   pip install piper-tts
   ```

2. Télécharger les voix (une fois, environ 60 Mo chacune) dans `piper-voix\`. Ce dossier n'est pas publié.

   ```powershell
   python -m piper_tts.download_voices fr_FR-siwis-medium en_GB-cori-medium --data-dir piper-voix
   ```

   Vous pouvez aussi les télécharger à la main depuis https://huggingface.co/rhasspy/piper-voices : il faut le fichier `.onnx` **et** le `.onnx.json` de chaque voix, à mettre dans `outils\voix\piper-voix\`.
   - `fr/fr_FR/siwis/medium/` : `fr_FR-siwis-medium.onnx` et `.onnx.json`
   - `en/en_GB/cori/medium/` : `en_GB-cori-medium.onnx` et `.onnx.json`
   - voix d'homme en français : `fr/fr_FR/upmc/medium/` (`fr_FR-upmc-medium`, locuteur « pierre »)

3. Générer (ici : français, les deux examens du lundi 4 janvier) :

   ```powershell
   python generer_voix_piper.py fr is ir
   ```

   Le script affiche ce qu'il va générer et demande confirmation. Options :
   - `--voix pierre` : voix d'homme ;
   - `--vitesse 1.1` : 10 % plus lent ;
   - `--forcer` : tout refaire, par exemple après un changement de voix ;
   - `--wav` : pas de conversion en MP3.

   Une piste déjà générée n'est refaite que si son texte change.

4. Publier :

   ```powershell
   cd ..\.. ; git add -A ; git commit -m "Voix off Piper" ; git push
   ```

La conversion en MP3 (64 kb/s, environ 25 Mo pour tout le français) passe par ffmpeg s'il est installé. Sinon, `pip install lameenc` suffit. Sans l'un ou l'autre, le script écrit des `.wav`, environ 5 fois plus lourds, que la page lit aussi.

### Voix et licences (d'après les fiches des modèles)

Les pistes sont publiées sur un site public : choisissez une voix dont la licence le permet.

| Option | Modèle | Voix | Licence du jeu de données | Pour ce site |
|---|---|---|---|---|
| `siwis` (défaut FR) | fr_FR-siwis-medium | femme | CC BY 4.0 | oui, avec crédit |
| `pierre` | fr_FR-upmc-medium | homme | CC BY-SA 4.0 | oui, avec crédit |
| `jessica` | fr_FR-upmc-medium | femme | CC BY-SA 4.0 | oui, avec crédit |
| `tom` | fr_FR-tom-medium | homme | AGPLv3 | incertain pour de l'audio publié |
| `cori` (défaut EN) | en_GB-cori-medium | femme | CC BY 4.0 (NVIDIA Hi-Fi TTS) | oui, avec crédit |
| `lessac` | en_US-lessac-medium | femme | licence de recherche Lessac / Blizzard 2013 | à éviter |

Le script écrit un `CREDITS.txt` dans chaque dossier `voix/<langue>/`, et le pied de page du site crédite Piper et les voix.
Piper lui-même est sous GPL-3.0. Cette licence porte sur le logiciel, pas sur l'audio qu'il produit.

## MeloTTS (deuxième voix gratuite, à comparer avec Piper)

MeloTTS (MyShell.ai) tourne aussi hors ligne et sur le processeur. Il est plus lourd que Piper : environ 3 Go installés, plus environ 650 Mo de modèles téléchargés au premier lancement. Il est aussi plus lent.

**Il ne s'installe pas avec Python 3.13.** Ses dépendances figées (`tokenizers 0.13.3`, `fugashi 1.3.0`) n'existent pour Windows que jusqu'à Python 3.11. Il faut donc installer Python 3.11 à côté de 3.13 et créer un environnement séparé, sans toucher au reste.

1. Python 3.11, à côté de 3.13 (une fois) :

   ```powershell
   winget install -e --id Python.Python.3.11
   ```

2. Environnement séparé, dans votre dossier personnel :

   ```powershell
   py -3.11 -m venv "$env:USERPROFILE\melotts-env"
   ```

3. PyTorch pour processeur, version 2.5.1. MeloTTS charge ses modèles d'une façon que les versions 2.6 et suivantes refusent par défaut.

   ```powershell
   & "$env:USERPROFILE\melotts-env\Scripts\python.exe" -m pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cpu
   ```

4. MeloTTS (depuis GitHub ; `numpy<2` pour sa vieille version de librosa) :

   ```powershell
   & "$env:USERPROFILE\melotts-env\Scripts\python.exe" -m pip install "numpy<2" git+https://github.com/myshell-ai/MeloTTS.git
   ```

5. Dictionnaire japonais exigé au démarrage, même pour le français (environ 500 Mo) :

   ```powershell
   & "$env:USERPROFILE\melotts-env\Scripts\python.exe" -m unidic download
   ```

6. Comparaison : 3 scènes par module, sans rien écraser. Les pistes vont dans `<module>/voix-comparaison/`, et la page `comparaison-voix.html` est mise à jour.

   ```powershell
   & "$env:USERPROFILE\melotts-env\Scripts\python.exe" generer_voix_melo.py --comparer fr is ir
   ```

7. Publier, puis écouter https://imad13k.github.io/m2gl-revision/comparaison-voix.html :

   ```powershell
   cd ..\.. ; git add -A ; git commit -m "Comparaison des voix" ; git push
   ```

Si MeloTTS l'emporte, `generer_voix_melo.py fr is ir --forcer` remplace la voix du site. Sans `--forcer`, le script n'écrit jamais dans un dossier `voix/` fait par Piper, et inversement.

Licences : le code de MeloTTS, le modèle `myshell-ai/MeloTTS-French` et le BERT `dbmdz/bert-base-french-europeana-cased` sont sous licence MIT. Les données d'entraînement de la voix française ne sont pas décrites. Le script écrit un `CREDITS.txt` à côté des pistes.

## ElevenLabs (option payante)

`generer_voix.py` fait la même chose avec l'API ElevenLabs. L'offre gratuite permet 10 000 caractères par mois, alors que le français seul en fait environ 41 700.
La clé se passe par `$env:ELEVENLABS_API_KEY`. Voir l'aide en tête du fichier.
