---
name: media
description: Práce s médii na Markových strojích, lokálně a bez cloudu – střih videa (ffmpeg, MLT/Kdenlive), zvuk (sox, ffmpeg, LSP pluginy), render a animace v Blenderu bez okna, export z FreeCADu a jeho render v Blenderu, motion grafika (manim, glaxnimate, synfig) a generování obrázků, hudby, videa, předčítání a přepisu přes Studio na Chytrolinu (MCP server studio). Použij, když má agent stříhat, převádět, renderovat, animovat, dělat titulky nebo něco vygenerovat.
---

# Média lokálně: střih, zvuk, Blender, FreeCAD, generování

Všechno běží na Markových strojích, nic v cloudu. Nástroje jsou na notebooku `fedora` (ověř `hostname`); jejich seznam s verzemi a pasti jsou v `/home/marek/Projekty/media-nastroje/README.md`. Kontrola, že je vše na místě: `/home/marek/Projekty/media-nastroje/instalace.sh kontrola`.

## Kdy co

| Úkol | Nástroj |
|---|---|
| převod, ořez, spojení, titulky do obrazu, normalizace hlasitosti, stabilizace | `ffmpeg` (filtry `subtitles`, `loudnorm`, `vidstab*`, `xfade`, `afftdn`, `arnndn`) |
| střih s více stopami, přechody, projekt pro Kdenlive | MLT: `melt-7` (ne `melt`), projekt `.mlt` nebo `.kdenlive` je XML |
| zvukové úpravy | `sox`, `ffmpeg`; studiové efekty LSP: `-af "lv2=p=http\\\\://lsp-plug.in/plugins/lv2/compressor_mono"` |
| 3D render, animace, fotorealistický výstup | Blender bez okna (níže) |
| model z FreeCADu: export, import, analýza (FEM přes CalculiX `ccx`) | `FreeCADCmd` (níže) |
| motion grafika z kódu (texty, schémata, grafy) | `manim` (`manim -qh scena.py Trida`) |
| 2D vektorová animace | `glaxnimate soubor -o vystup -f <formát>` (Lottie, SVG, WebP, GIF, video), `synfig` |
| obrázek, hudba, video, předčítání, přepis na text (titulky SRT) | Studio přes MCP `studio` (níže) |

Dočasné soubory jen v `/tmp/<úloha>/` a po kroku `rm -rf /tmp/<úloha>`. Výsledek pro Marka ulož mimo `/tmp` a napiš celou cestu.

## Blender a FreeCAD jsou Flatpaky

- Spouštění: `flatpak run --command=blender org.blender.Blender -b …` a `flatpak run --command=FreeCADCmd org.freecad.FreeCAD skript.py`.
- **Flatpak nevidí hostitelský `/tmp`.** Pracovní složku v `/tmp` přidej při každém spuštění: `flatpak run --filesystem=/tmp/<úloha> …`. Domovská složka je vidět.
- **Cesty ke skriptům piš absolutní**, Flatpak má jiný pracovní adresář (relativní cesta skončí „could not be opened“).
- Blender je z Flathubu (5.3). Cycles vidí jen procesor (chybí HIP); na grafice běží EEVEE.

### Render v Blenderu

```bash
flatpak run --filesystem=/tmp/<úloha> --command=blender org.blender.Blender -b \
  --python /cesta/skript.py -- <argumenty skriptu>
```

Hotový skript na render sítí OBJ (záběr se nastaví sám na celý model, lak, studiové pozadí se stínem, AgX):
`/home/marek/Projekty/media-nastroje/skripty/blender-render.py -- <složka s .obj> <výstup.png> [motor=eevee|cycles] [pozadi=studio|hdri|pruhledne] [vzorky=64] [sirka=1600] [vyska=900] [hdri=studio]`.
**Výchozí je EEVEE na grafice.** Naměřeno 13. 12. 2026 na křídle (1,7 mil. trojúhelníků, 1600×900): EEVEE 64 vzorků 4–7 s, Cycles na procesoru 128 vzorků 203 s; Marek vzhled obou hodnotí jako stejný. Cycles jen na výslovné přání.

Vlastní scéna: skript v Pythonu (`bpy`) začni `bpy.ops.wm.read_factory_settings(use_empty=True)`, nastav `scene.render.engine`, `scene.render.filepath` a skonči `bpy.ops.render.render(write_still=True)` (animace: `animation=True`, výstup video přes `scene.render.image_settings`). HDRI dodávaná s Blenderem: `/app/blender/*/datafiles/studiolights/world/*.exr` (city, courtyard, forest, interior, night, studio, sunrise, sunset).

### FreeCAD → Blender

1. Export dílů do OBJ (FreeCAD z Flathubu neumí glTF, OCCT bez RapidJSON):
   `FC_VSTUP=/cesta/model.FCStd FC_VYSTUP=/tmp/<úloha> flatpak run --filesystem=/tmp/<úloha> --command=FreeCADCmd org.freecad.FreeCAD /home/marek/Projekty/media-nastroje/skripty/freecad-do-obj.py`
   (volitelně `FC_OBJEKTY="A,B"`, `FC_ODCHYLKA_MM=0.3`). Jednotky mm, osa Z nahoru.
2. Render skriptem výše.

Analýzy ve FreeCADu skriptem v `FreeCADCmd` (modul `Fem`, řešič `ccx` je ve Flatpaku). CFD (doplněk CfdOF) potřebuje OpenFOAM v2512 z podman obrazu `docker.io/mmcker/cfdof-openfoam:latest`; CfdOF zatím není nastavený.

## Studio na Chytrolinu (MCP `studio`)

- Nástroje: `studio_navod(generator)` → návod, limity a převod polí; `studio_uloha(generator, parametry, predlohy)`; `studio_stav(id, cekat_s≤25)`; `studio_zrus(id)`; `studio_vysledky`. Začni `studio_navod`, limity nepiš natvrdo.
- Vstupní soubor (obrázek, zvuk, video k přepisu) se přes MCP neposílá: `curl --data-binary @soubor -H "Authorization: Bearer $CHYTROLIN_TOKEN" http://100.72.90.235:3100/api/predlohy` (obrázky) nebo `/api/nahravky` (zvuk, video); vrácené `id` dej do `predlohy`. Výsledek stáhni z vrácené URL stejnou hlavičkou. Token nikdy nevypisuj.
- **Obrázek, hudba a video jsou výroba:** zadání (prompt, parametry) nejdřív ukaž Markovi celé a počkej na jeho ano. Předčítání a přepis běží na procesoru.
- Grafiku Chytrolinu sdílí jazykový model a generování: obrázek, hudba nebo video vyhodí načtený chatový model. Negeneruj, když na Chytrolinu pracuje OpenCode.
- **OpenCode (model na Chytrolinu) generátory obrázku, hudby a videa nevolá:** vyhodil by z paměti sám sebe. Používá místní nástroje na notebooku (ffmpeg, MLT, sox, Blender, FreeCAD, manim); ze Studia jen předčítání a přepis (procesor). Generování obrazu, hudby a videa přenechá Claude Code nebo Codexu.
- Video ze Studia je jen soukromé (licence MiniMax H3 vylučuje EU), nezveřejňovat.
