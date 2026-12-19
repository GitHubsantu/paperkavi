document.addEventListener("alpine:init", () => {
  Alpine.data("uploadForm", () => ({
    busy: false,
    label: "Add files",
    start() {
      this.busy = true
      this.label = "Uploading and checking files…"
    },
    reset() {
      this.busy = false
      this.label = "Add files"
    },
  }))
})

document.addEventListener("htmx:responseError", () => location.reload())
document.addEventListener("htmx:sendError", () => {
  const message = document.getElementById("refresh-error")
  if (message) message.hidden = false
})
