# Voix off enregistrée des explications

Voix par défaut : **MeloTTS** (gratuit, hors ligne). **Piper** reste une autre voix gratuite, plus légère, et ElevenLabs une option payante.

Chaque explication lit d'elle-même les pistes `voix/<fr|en>/<scène>.mp3` (ou `.wav`) placées à côté de sa page, et indique le moteur utilisé d'après `CREDITS.txt`.
Pour une scène sans piste, c'est la voix du navigateur qui lit le texte. Le texte de chaque scène est dans `textes.json`.

## MeloTTS (voix par défaut)

MeloTTS (MyShell.ai) est gratuit, hors ligne, et tourne sur le processeur. Il demande **Python 3.11 au plus**, et s'installe donc dans un environnement séparé, `melotts-env`.

### Ce que fait le script

1. **Texte parlé.** `parole.py` réécrit la narration pour la voix, sans toucher aux sous-titres :
   - sigles épelés « à la française » (TP → « té pé », XML → « iks èm èl ») ou dits comme un mot (Iso, Incosé, Jason) ;
   - identifiants de code (`_name` → « underscore name », `@api.depends` → « arobase api point depends ») ;
   - termes anglais écrits pour une prononciation française (GitHub → « guite heub », bean → « bine ») ;
   - heures, pourcentages, unités et symboles ;
   - quelques corrections propres à une scène.
2. **Découpage.** Le texte est coupé en phrases, puis aux « ; » et aux « : », puis à une virgule si un morceau dépasse 160 caractères.
3. **Synthèse.** Chaque morceau est synthétisé à part, débarrassé de ses silences, puis recollé avec une vraie pause : 380 ms après une phrase, 280 après « ; », 220 après « : », 160 à une virgule de coupe. MeloTTS seul enchaînait jusqu'à 500 caractères d'une traite, d'où les phrases mélangées.

`apercu-parole.md` montre tout le texte tel qu'il sera dit. Pour le régénérer (n'importe quel Python) :

```powershell
python generer_voix_melo.py --apercu
```

Pour corriger un mot mal prononcé, ajoutez-le dans `TERMES`, `SIGLES` ou `SCENES` de `parole.py`, puis relancez la génération. Seules les scènes dont le texte parlé change sont refaites, car `<scène>.txt` garde l'empreinte du texte dit.

### Installation (une fois)

```powershell
winget install -e --id Python.Python.3.11
```
```powershell
py -3.11 -m venv "$env:USERPROFILE\melotts-env"
```
```powershell
& "$env:USERPROFILE\melotts-env\Scripts\python.exe" -m pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cpu
```
```powershell
& "$env:USERPROFILE\melotts-env\Scripts\python.exe" -m pip install "numpy<2" git+https://github.com/myshell-ai/MeloTTS.git
```
```powershell
& "$env:USERPROFILE\melotts-env\Scripts\python.exe" -m unidic download
```

Pourquoi ces versions :
- PyTorch 2.5.1, parce que MeloTTS charge ses modèles d'une façon que les versions 2.6 et suivantes refusent par défaut ;
- `numpy<2`, pour la vieille version de librosa qu'il utilise ;
- le dictionnaire japonais (environ 500 Mo), parce que MeloTTS charge toutes ses langues au démarrage, même pour le français.

Le premier lancement télécharge aussi environ 650 Mo de modèles.

### Générer

Depuis ce dossier `outils\voix`. D'abord les deux examens du lundi 4 janvier, en remplaçant les pistes Piper :

```powershell
& "$env:USERPROFILE\melotts-env\Scripts\python.exe" generer_voix_melo.py fr is ir --forcer
```

Puis les autres modules :

```powershell
& "$env:USERPROFILE\melotts-env\Scripts\python.exe" generer_voix_melo.py fr eth cc erp vv al bd
```

Publier :

```powershell
cd ..\.. ; git add -A ; git commit -m "Voix off MeloTTS" ; git push
```

Options :
- `--vitesse 1.1` : 10 % plus lent, pauses comprises ;
- `--forcer` : tout refaire ;
- `--wav` : pas de conversion en MP3 ;
- `--oui` : sans confirmation.

Pendant la génération, le script affiche le temps restant estimé.

Comparer avec Piper : `--comparer fr is ir` refait 3 scènes par module dans `<module>/voix-comparaison/`, sans toucher à la voix du site. La page non listée https://imad13k.github.io/m2gl-revision/comparaison-voix.html les fait écouter côte à côte. Les copies Piper déjà faites sont gardées.

Licences : le code de MeloTTS, le modèle `myshell-ai/MeloTTS-French` et le BERT `dbmdz/bert-base-french-europeana-cased` sont sous licence MIT. Les données d'entraînement de la voix française ne sont pas décrites. Le script écrit un `CREDITS.txt` à côté des pistes, et le pied de page de l'accueil crédite MeloTTS.

## Piper (autre voix gratuite, plus légère)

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

Le script écrit un `CREDITS.txt` dans chaque dossier `voix/<langue>/`. Sans `--forcer`, il n'écrit pas dans un dossier fait par MeloTTS.
Piper lui-même est sous GPL-3.0. Cette licence porte sur le logiciel, pas sur l'audio qu'il produit.

## ElevenLabs (option payante)

`generer_voix.py` fait la même chose avec l'API ElevenLabs. L'offre gratuite permet 10 000 caractères par mois, alors que le français seul en fait environ 41 700.
La clé se passe par `$env:ELEVENLABS_API_KEY`. Voir l'aide en tête du fichier.
