# The Detour · Le Détour
**CONSTITUTION Ω v8.8.8 ∞   /   R3.18**　•　04:35　•　English & français québécois

[**▶ Animated editions · Versions animées　—　4K, HD, 9∶16**](animation/)

[English · 4K](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/e9677d6863d88fcf2d0fdd3ee4931163ea4461bc/film-omega/animation/output/prints/The-Detour-EN-4K.mp4)　/　[Français québécois · 4K](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/e9677d6863d88fcf2d0fdd3ee4931163ea4461bc/film-omega/animation/output/prints/The-Detour-FR-QC-4K.mp4)　/　[Poster · Affiche](animation/The-Detour-Poster.png)

---

## Earlier illustrated edition · Première version illustrée

![The Detour · Le Détour](images/33.png)

*Every window in the city shines except one. Pip has a spare light.*

*Toutes les fenêtres de la ville brillent, sauf une. Pip a une lumière de rechange.*

| Edition | English | Français québécois |
|---|---|---|
| 4K · 04:35 | [Film](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/2e2159bd60046fa1b85a83ba6b691b9c4693fda0/film-omega/screening/Constitution-Omega-EN-4K.mp4) · [Subtitles](screening/Constitution-Omega-EN-4K.srt) | [Film](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/2e2159bd60046fa1b85a83ba6b691b9c4693fda0/film-omega/screening/Constitution-Omega-FR-QC-4K.mp4) · [Sous-titres](screening/Constitution-Omega-FR-QC-4K.srt) |
| HD · 00:30 | [Trailer](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/2e2159bd60046fa1b85a83ba6b691b9c4693fda0/film-omega/screening/Trailer-EN.mp4) | [Bande-annonce](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/2e2159bd60046fa1b85a83ba6b691b9c4693fda0/film-omega/screening/Trailer-FR-QC.mp4) |
| 9∶16 · 00:24 | [Vertical](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/2e2159bd60046fa1b85a83ba6b691b9c4693fda0/film-omega/screening/Vertical-EN.mp4) | [Format vertical](https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/2e2159bd60046fa1b85a83ba6b691b9c4693fda0/film-omega/screening/Vertical-FR-QC.mp4) |

The files can be downloaded for offline viewing. Enable the embedded subtitle track in your player or open the matching SRT. Each feature includes fourteen chapters.

Les films se téléchargent pour un visionnement hors ligne. Activez les sous-titres dans votre lecteur ou ouvrez le fichier SRT correspondant. Chaque film comporte quatorze chapitres.

[Chapter guide · Guide](screening/Chapters.md)　/　[434 references · Index](screening/Index-R318.csv)　/　[Source notes · Repères](Notes.md)　/　[Poster · Affiche](images/53.png)

[Descriptive transcript](Transcript-EN.md)　/　[Transcription descriptive](Transcript-FR.md)　/　[Screening record · Contrôle](Review.md)

### Production

This is an illustrated film with held compositions and direct cuts. The pictures remain still. No rigs, image warping, interpolation or animated overlays. The 48 widescreen images are original 1672 × 941 paintings scaled to fit the UHD frame using Lanczos resampling and a minimal edge crop. The vertical cut uses three separate 941 × 1672 paintings. The title is bilingual. The story is fiction. The last image of the book shows the pen capped.

The English and Québec French narrations and the original orchestral score come from the earlier *Last Window* productions. The recordings are synthetic. The voices share the original mix with the score. This edit retains the English change of voice on the final question. The new sound edit creates room for the offer, three taps and the passage of the train. The two channels carry centred dialogue and spatial effects. The audio sources are 24 kHz mono extracts, and the final encodes are 48 kHz stereo AAC. The script is an introduction. Wording and examples differ slightly between the narrations.

Les images fixes sont montées en plans successifs, sans déformation ni animation artificielle. Les narrations de synthèse et la musique originale proviennent des deux versions de *Last Window*. Le nouveau montage sonore fait entendre les branches, les trois petits coups et le passage du train. Les deux narrations adaptent le récit à leur langue. Les peintures de 1672 × 941 pixels sont agrandies proportionnellement pour les copies UHD.

### Edit and reproduce

Run these commands from this folder with FFmpeg, ffprobe, libx264, Python 3.12 and NumPy. Use a clean copy so the checksum list contains only the new exports.

```sh
python3 negative.py
python3 release.py
(cd screening && sha256sum -c SHA256SUMS)
```

- [cut.txt](cut.txt) gives the frame-accurate in-points in seconds and the IDs of the [paintings](images). The final line is the exclusive endpoint.
- [negative.py](negative.py) produces a single picture track. [sound.py](sound.py) edits the [recordings and source subtitles](audio). [guide.py](guide.py) updates the chapter links from the [documentary map](edition/map-source.csv).
- [release.py](release.py) makes both prints and four short cuts. It decodes every frame and compares a reduced RGB sample with the corresponding source. It decodes the soundtrack, checks correlations by second, and compares the embedded captions against the timed text. It also exports proof sheets and two short verification reels containing excerpts from the actual feature soundtracks.
- [Results](screening/Verification.json) · [SHA-256](screening/SHA256SUMS) · [Picture job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52869140515) · [Final verification](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52870132980). Encoding builds and platforms can affect byte-level reproducibility.
- [Folio register](Folio-check.csv) · [Comparison logic](compare.mjs). The source PDFs and reader are separate publications. Source document digests in the film kit are inherited from the documentary edition.

**Unsigned review only.** The film leaves the Constitution unchanged. No adoption, Financial Genesis or operational acceptance.

**Projet non signé.** La Constitution demeure inchangée. Aucune adoption, aucune Genèse financière, aucune acceptation opérationnelle.
