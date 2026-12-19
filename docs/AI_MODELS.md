# Local photo processing

No model downloads at runtime. Basic manual cropping and sheet generation work without OpenCV. The optional scan extra installs OpenCV Python headless 4.14.0.94 from uv.lock. Its data directory includes two Intel-licensed Haar cascades. Use occurs only after the user asks for suggested framing. Model files remain in the package. SHA-256 must match before loading.

|Detector|Origin and terms|SHA-256|
|---|---|---|
|haarcascade_frontalface_default.xml|[OpenCV data](https://github.com/opencv/opencv/tree/4.x/data/haarcascades), Rainer Lienhart, Intel Open Source Computer Vision Library licence in file|0f7d4527844eb514d4a4948e822da90fbb16a34a0bbbbc6adc6498747a5aafb0|
|haarcascade_eye.xml|Same directory, Shameem Hameed, Intel licence in file|71cc64fc305a355dc60067880f6fbbd43dd155bd63ee3844661a1bda34b2fd8c|

Keep the full Intel copyright, licence conditions and disclaimer with source or binary distribution. Do not imply endorsement. Review exact package and notices at each upgrade. No bundled model files in Git.

Detection runs on a grayscale proxy up to 960 pixels with one OpenCV thread in a constrained child. It checks for one frontal face, two plausible eyes and sufficient sharpness. These detectors can miss faces or detect false ones. Training-set representation and demographic accuracy are unverified. The suggested crop can be adjusted or ignored. No face identification or saved facial landmarks. Missing models, ambiguous faces or blur lead to manual framing.

Optional background changes use local GrabCut on a 640-pixel proxy. Inspect hair and clothing. If separation is uncertain, keep the source. No generative edits, reshaping or retouching. Screen background changes for permissibility and never claim certification. Brightness range is limited to 85–115%. Original files remain accessible in the revision history.

The editor subprocess has a 30-second timeout, 512 MiB memory limit and no model fetching. CPU validation used synthetic shapes and mock landmark coordinates only. No real portrait validation. Additional ONNX or MediaPipe models need separate provenance, resource, consent and redistribution review. See [ADR 3](adr/0003-photo.md).
