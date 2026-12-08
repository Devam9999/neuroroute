# Reproduce the editable presentation

The package includes prepared public-safe assets and complete source content. It does not require a backend, database or model credential.

```powershell
cd presentation
npm install
node --check build_presentation.js
node build_presentation.js
python finalize_package.py
powershell -ExecutionPolicy Bypass -File render_powerpoint.ps1
```

Node.js and PptxGenJS 4.0.1 / qrcode 1.5.4 generate the editable deck. The optional finalization step uses Python and lxml to format native notes and add source notes outside chart ranges. PowerPoint 16 is required for the supplied Windows PDF/render script; it opens the deck without a presentation window, exports PDF and creates 25 PNGs. It does not change application files. PDF export is a real PowerPoint export.

For a clean environment install the required free tools before rebuilding. Python helpers use Pillow for asset/contact-sheet preparation, lxml for OOXML, pypdf for PDF checks and OpenCV for QR decoding. The prepared assets make prepare_assets.py optional; it expects the original repository screenshots if recropping is needed.

Edit owner identity fields directly in PowerPoint or in build_presentation.js. Edit content.json to change the talk and speaker cues. Change native chart values in PowerPoint through Edit Data or replace assets/evidence.json and rebuild. Keep the simulation and measurement caveats whenever values are reused.

Building overwrites the generated output in this presentation directory. It does not overwrite the NeuroRoute application or README. The source directory's private .build tooling, installed node_modules, temporary files and databases are intentionally excluded from the ZIP. No paid service or API call is required.
