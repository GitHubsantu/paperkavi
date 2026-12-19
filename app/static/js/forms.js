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

document.addEventListener("htmx:responseError", showRefreshError)
document.addEventListener("htmx:sendError", showRefreshError)
function showRefreshError() {
  const message = document.getElementById("refresh-error")
  if (message) message.hidden = false
}

// Opt in per page. Keep private order details inside the current tab.
let watching = false
let timer
let interval = 15000
function schedule() {
  clearTimeout(timer)
  const watch = document.querySelector("#watch")
  if (!watch || !window.htmx) return
  watch.hidden = false
  watch.setAttribute("aria-pressed", String(watching))
  watch.textContent = watching ? "Stop watching for pickup" : "Watch for pickup on this page"
  if (watching && !document.hidden) {
    timer = setTimeout(() => {
      interval = Math.min(120000, interval * 2)
      document.querySelector("#refresh")?.click()
    }, interval)
  }
}
document.addEventListener("click", event => {
  if (event.target.id === "watch") {
    watching = !watching
    interval = 15000
    schedule()
  }
})
for (const event of ["DOMContentLoaded", "visibilitychange", "htmx:afterSettle", "htmx:sendError", "htmx:responseError"]) {
  document.addEventListener(event, schedule)
}
