# DH_live_mini

Vendored browser engine from
https://github.com/kleinlee/DH_live at commit
`4467e97cd97194c2c54762043cf121c6d313db12`.

`DHLiveMini.wasm`, `js/DHLiveMini.js`, `js/MiniLive2.js`, `js/pako.min.js`,
`common/bs_texture_halfFace.png` and `background/`
are upstream files. `js/MiniLive2.js` is patched: it schedules frames with
an elapsed-time timer, pauses rendering in hidden tabs, steers the male expression
loops through mirrored hold poses in one continuous clip, crossfades expression
changes over 200 ms without traversing unrelated expressions, steps the WASM mouth to the
audible speech position supplied by `bridge.js` (the WASM consumes one 40 ms audio frame per
`_updateBlendShape` call, so one call per rendered frame lagged the voice below 25 FPS), and restores a 64×18
source rectangle at (100, 138) in the 184px model crop over the rendered logo.
This display change was explicitly requested by the owner. Generated mouth
pixels outside that rectangle remain intact. Recheck the bounds when upgrading
the model. The original RAF
scheduler rendered ~3 FPS in local Windows Chrome QA. The timer rendered
~18 FPS in one measurement on the same machine; other measurements were slower.
The WASM model and avatar authorization data are unchanged. `UPSTREAM_README.md` records upstream's MIT
license declaration and separate web avatar authorization notice. Pako's
MIT/Zlib notice remains in its file header.

`assets/01.mp4` and `assets/combined_data.json.gz` are the supplied custom male
avatar, generated locally from the owner's supplied `gemini_generated_video_b403f462.mp4`
(seconds 0–7.1) with the pinned
upstream CPU preparation scripts. The processed video has no audio track and
keeps the original background. Generated authorization data is unchanged.
The original recording is not included; preprocessing tools/checkpoints stay
in ignored local storage. The deployed avatar pair is public, like other frontend assets.

`assets2/01.mp4` and `assets2/combined_data.json.gz` are the supplied custom female
avatar, prepared locally from the owner's `gemini_generated_video_4ad66e78.mp4`
(full 10-second clip) with the same CPU preparation tools. The output is
720×404 at 25 FPS, with 250 landmark entries and 500 forward/reverse frames.
Its original background is retained and its source audio is removed; speech
continues to use DealMind TTS. Generated authorization fields are unchanged.
Source SHA-256: `cbfead1e5cd161972030eb1b6ff275f96a00d3566a8bb3cdefeb765975484f7b`.

All five male expressions share this pair: 178 landmark entries, 356 forward/reverse
frames, 720×404 at 25 FPS. Source marks and generated authorization data are retained.
The previous camera and expression pairs are backed up in ignored local storage;
the most recent previous pair is in `.tmp/dh-live-multi/previous-male/`.

The model still draws its MatesX watermark internally; DealMind restores the
source pixels over it before displaying the result. This local compositor
change does not represent a license granted by MatesX. Upstream's commercial
avatar / logo authorization instructions remain at
https://www.matesx.com/authorized.html.

`index.html`, `avatar.css`, and `bridge.js` are DealMind integration code.
Only existing DealMind TTS audio is passed to this local renderer; no upstream
chat service, microphone, camera, API key, or external runtime CDN is used.
