# 0003 · Generic photo sheets and optional framing

Use original photos with manual crop by default. The locally installed OpenCV package provides an optional CPU detector and segmentation path without another model or inference runtime. This avoids a separate asset download on low-memory PCs. The trade-off is weaker landmark accuracy on off-axis, low-light and unusual framing. Defer neural backends until a model has been vetted. Never infer identity.

Generic dimensions use decimal millimetres and the PDF coordinate system of 72 points per inch. The raster DPI controls sampling. Set the PDF placement independently from pixel rounding. A4, 4 × 6 inch and custom sheets support one layout per PDF. A layout exceeding one sheet is refused. Cutting guides use available gaps and margins. The current A4 fit queue cannot guarantee actual-size printing. Route measurement-sensitive jobs through exported PDFs and qualified print settings.
