# Voix off enregistrée des explications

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

## ElevenLabs (option payante)

`generer_voix.py` fait la même chose avec l'API ElevenLabs. L'offre gratuite permet 10 000 caractères par mois, alors que le français seul en fait environ 41 700.
La clé se passe par `$env:ELEVENLABS_API_KEY`. Voir l'aide en tête du fichier.
