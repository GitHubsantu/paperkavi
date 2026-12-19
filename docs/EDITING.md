# Editing and local conversion

Use disposable synthetic images and PDFs for development. Choose **Preview and edit** in an active cart. Previews are raster images, rendered one page at a time. Operations create new files and invalidate quotes. Compare the new page with its source, undo or download the current version before checkout. Previous versions are retained for owner review after submission. A draft chain is limited to 20 inputs.

## Document tools

- For PDFs enter pages in the order wanted. Use 3,1-2 to move the last page of a three-page file first. Omit pages to remove them from the new version. To split, download an extracted range, undo, then extract the next range. A second PDF can be appended. Rotation applies to the result. Stream compression does not guarantee smaller files.
- For images use a camera where the browser allows it. Enter rectangular edges as percentages of the oriented original. Apply rotation, brightness, contrast, sharpness or grayscale. Create a PDF at 300 dpi or keep a lossless PNG.
- For ID layouts enter box dimensions and position in millimetres. An optional second image fits below the first. The sheet preserves aspect ratio. Review and print a calibration sheet at actual size before relying on measurements. The current queue fits to the device area.
- For automatic perspective correction install the scan extra. Run `uv sync --locked --extra scan` and use `uv run --extra scan python -m app` or append owner for the owner process. The largest supported quadrilateral is a candidate. Coverage describes area, not the probability of correctness. Inspect the result, undo and drag the four corners or use arrow keys or numeric percentages if necessary. Manual crop works without OpenCV.

## Optional desktop executables

Both integrations default off. Use a patched workstation with a low-privilege account and block network access to converter processes. Use absolute executable paths in the environment as shown in .env.example. Restart both web processes. Never point these at a user upload, network volume or an untrusted wrapper.

1. For OCR install a trusted Tesseract executable and authorized local eng, hin or ben trained data. Set PAPERKAVI_TESSERACT. Test a synthetic printed page in each installed language. The editor shows escaped transcription separately. Check the unavailable-language path and a 25-second timeout. Never use extracted text to replace the original.
2. For Office set PAPERKAVI_SOFFICE to the headless-capable LibreOffice executable only in an externally network-restricted environment. The adapter preflights simple DOCX, PPTX and XLSX, rejects encrypted, active, externally linked and unusually large archives, requests a fresh high-security profile with macro execution disabled and limits conversion to 45 seconds. Conversion uses the default print areas. Export to PDF manually for specific spreadsheet ranges. No binary Office input.
3. Compare representative page breaks, fonts and spreadsheet scaling with the authorized source. Verify malformed files, formulas, external references, active content, unavailable tools and timeouts fail safely. Inspect process cleanup after timeout. Verify no outbound traffic or macro activity before permitting use. A fresh profile does not replace OS isolation.

The development machine had neither executable. Automated coverage includes synthetic native edits, missing-tool behavior, archive checks and simulated command invocation. Real OCR and Office layout tests remain open.

For photos open Photo studio from an image. Choose a generic preset or custom size, adjust zoom and centre, then check the sheet capacity. Optional automatic framing requires the scan extra. The PDF becomes the current revision. Review it, download or undo. Keep adequate margins and print at actual size. This application cannot certify official photos.
