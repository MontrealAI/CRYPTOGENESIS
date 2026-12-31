# Screening record · Feuille de contrôle

[English and French program](README.md)　/　[Machine-readable results](screening/Verification.json)　/　[SHA-256](screening/SHA256SUMS)

The deliverables were encoded separately from the source PDFs. No files on main, Pages or Releases were changed for this film. All six files use H.264, AAC stereo and embedded timed text. The [projection log](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52870132980) records all six exports. Frame counts include the holds.

| Print | Time | Size | Decoded | Captions | Min. 1 s audio correlation | Peak |
|---|---|---|---:|---:|---:|---:|
| Constitution-Omega-EN-4K.mp4 | 275s | 3840 × 2160 | 6600 | 63 | 0.99836 | -2.06 dBFS |
| Constitution-Omega-FR-QC-4K.mp4 | 275s | 3840 × 2160 | 6600 | 65 | 0.99916 | -2.62 dBFS |
| Trailer-EN.mp4 | 30s | 1920 × 1080 | 720 | 6 | 0.99965 | -2.07 dBFS |
| Trailer-FR-QC.mp4 | 30s | 1920 × 1080 | 720 | 6 | 0.99957 | -3.84 dBFS |
| Vertical-EN.mp4 | 24s | 1080 × 1920 | 576 | 4 | 0.99979 | -2.07 dBFS |
| Vertical-FR-QC.mp4 | 24s | 1080 × 1920 | 576 | 4 | 0.99983 | -4.12 dBFS |

## What was checked

1. Read back the video descriptors, compare the chapter count and boundaries, and decode all 15,792 frames. Convert each decoded frame and source painting to a common 64 × 36 RGB sample, or 36 × 64 for the vertical program. Require agreement with the correct painting on each frame and a visible change at the edit boundaries. The largest per-frame mean absolute difference across the masters was 6.357 on the 0 to 255 scale. This low-resolution test detects misplaced scenes and blank frames. It cannot certify individual pixels or fine detail.
2. Extract audio from the final MP4 files. Compare both channels to the intended edits at 24 kHz, including every second. Check for decoded peak overflow, timing and duration. The sampled peaks in this table are measured on the downsampled audio. They differ from true peak. Check the text and timing of 148 embedded subtitle cues against the source edits. Maximum measured mux timing discrepancy was 0 ms. This measures the timed-text transfer. It does not evaluate the voice performance.
3. Inspect the [feature](screening/Constitution-Omega-EN-4K-frames.jpg), [trailer](screening/Trailer-EN-frames.jpg) and [vertical](screening/Vertical-EN-frames.jpg) contact sheets extracted from the delivered English pictures. The four exposures of the vertical cut return to the opening window before the final title. Listen to the narrative source recordings and the new edits in [English](screening/QC-EN.wav) and [Québec French](screening/QC-FR-QC.wav). The listening reels join three non-contiguous excerpts, so the boundaries between excerpts are abrupt. The audio checks in the table cover the continuous prints.
4. [Check the film references](Notes.md). The 434 entries group related material thematically. A bank of cases, a picture of a lock and a narrator’s description are all documentary material. None of them exercises a real protocol or establishes qualification.

## Contrôle des copies

Décodage intégral des six films. Chaque image a été comparée à une version réduite du tableau attendu. La piste sonore a été comparée seconde par seconde au montage de référence. Les sous-titres intégrés reprennent les textes et les minutages des fichiers SRT. Un examen des planches de contact et une écoute des raccords complètent ces mesures. Ces vérifications techniques ne constituent pas une projection en temps réel de chaque copie, une validation juridique, une adoption ou une mise en service.

## Public copies

All six MP4 downloads from [the pinned public commit](https://github.com/MontrealAI/CRYPTOGENESIS/tree/2e2159bd60046fa1b85a83ba6b691b9c4693fda0/film-omega/screening) were fetched without credentials and compared byte for byte against a fresh checkout. The 21 entries in SHA256SUMS were also verified on that checkout. [Independent readback job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52871599772).

Un autre environnement a téléchargé les six fichiers publics sans authentification. Chacun est identique, octet pour octet, à la copie du dépôt. Les 21 fichiers du manifeste correspondent à leurs empreintes SHA-256.

## Listening levels · Niveaux sonores

The [independent run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52871599772) also measured the delivered 48 kHz audio with FFmpeg’s EBU R128 filter and true-peak oversampling. The elementary video stream hashes matched within each language pair. Each pair has identical encoded pictures. Audio, subtitle and chapter data are localized.

| Program | Integrated loudness EN / FR | True peak EN / FR |
|---|---|---|
| UHD | −19.4 / −19.0 LUFS | −2.0 / −2.6 dBTP |
| Trailer | −19.4 / −19.1 LUFS | −2.1 / −3.8 dBTP |
| Vertical | −19.3 / −19.1 LUFS | −2.1 / −4.1 dBTP |

Pour chacun des trois montages, l’empreinte de la piste vidéo est identique dans les deux langues. Les mesures de sonie intégrée et de crête vraie portent sur les fichiers livrés.
