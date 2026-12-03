# hod-remake

Améliorer le rendu de **Heart of Darkness** (PS1, Amazing Studio, 1998) avec des décors agrandis par IA, joués via [hode](https://github.com/usineur/hode), la réécriture libre du moteur par Gregory Montoir.

Aucune donnée du jeu n'est fournie : il faut son propre disque PS1.

## Contenu

- `tools/hode` : sous-module, fork de hode (branche `psx-hd`) avec :
  - `--dump-backgrounds=DOSSIER` : extrait tous les décors PS1 et les overlays d'animation en PNG ;
  - `hd_backgrounds=DOSSIER` (section `[display]` de `hode.ini`) : remplace les décors par leur version HD.
- `tools/psxiso.py` : extrait les fichiers d'une image disque PS1 (`.bin` MODE2/2352).
- `hode.ini.example` : configuration de départ.

## Utilisation (macOS, Apple Silicon)

```sh
git clone --recursive https://github.com/martinfrouin/hod-remake.git && cd hod-remake
brew install sdl2 sdl2_image

# 1. Extraire les données du jeu depuis les deux disques
mkdir -p data/psx
python3 tools/psxiso.py "Disc 1.bin" extract data/psx .lvl .mst .dax .dem
python3 tools/psxiso.py "Disc 2.bin" extract data/psx .lvl .mst .dax .dem

# 2. Compiler hode et extraire les décors
make -C tools/hode CXXFLAGS=-O2
mkdir -p work/bg_orig && (cd tools/hode && ./hode --datapath=../../data/psx --dump-backgrounds=../../work/bg_orig)

# 3. Agrandir x4 avec Real-ESRGAN (realesrgan-ncnn-vulkan, modèle realesrgan-x4plus)
realesrgan-ncnn-vulkan -i work/bg_orig -o work/bg_hd -n realesrgan-x4plus -m <dossier models> -f png

# 4. Jouer
cp hode.ini.example tools/hode/hode.ini
cd tools/hode && ./hode --datapath=../../data/psx --savepath=../../data
```

Les cinématiques (`.STR`) ne sont pas jouées par hode avec les données PS1.
