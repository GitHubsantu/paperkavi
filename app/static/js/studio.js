const photo = document.getElementById("photo")
const form = photo.closest("form")
const crop = document.querySelector("#crop-frame rect")

function previewFrame() {
  if (!photo.naturalWidth) return
  const value = name => form.elements.namedItem(name).value
  const ratio = {
    "35x45": 35/45, "25x35": 25/35, square: 1, custom: value("width") / value("height")
  }[value("preset")]
  if (!Number.isFinite(ratio) || ratio <= 0) return
  const scale = Math.min(photo.naturalWidth / ratio, photo.naturalHeight) * 100 / value("zoom")
  const width = scale * ratio / photo.naturalWidth * 100
  const height = scale / photo.naturalHeight * 100
  const left = Math.min(100 - width, Math.max(0, value("centre_x") - width / 2))
  const top = Math.min(100 - height, Math.max(0, value("centre_y") - height / 2))
  for (const [key, number] of Object.entries({x:left, y:top, width, height})) {
    crop.setAttribute(key, String(number))
  }
}
form.addEventListener("input", previewFrame)
photo.addEventListener("load", previewFrame)
previewFrame()
