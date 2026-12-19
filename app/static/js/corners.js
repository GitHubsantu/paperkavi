const surface = document.getElementById("corner-overlay")
const field = document.getElementById("corner-input")
const toggle = document.getElementById("mark-corners")

if (surface && field && toggle) {
  const handles = Array.from(surface.querySelectorAll("circle"))
  const outline = surface.querySelector("polygon")
  const points = [[5, 5], [95, 5], [95, 95], [5, 95]]
  const constrain = value => Math.max(0, Math.min(100, Math.round(value * 10) / 10))
  const draw = () => {
    handles.forEach((handle, i) => {
      handle.setAttribute("cx", points[i][0])
      handle.setAttribute("cy", points[i][1])
    })
    outline.setAttribute("points", points.map(point => point.join(",")).join(" "))
    field.value = points.flat().join(",")
  }

  field.form.addEventListener("reset", () => {
    surface.classList.add("hidden")
    toggle.textContent = "Adjust scan corners"
    toggle.setAttribute("aria-pressed", "false")
    points.splice(0, 4, [5, 5], [95, 5], [95, 95], [5, 95])
  })
  toggle.hidden = false
  toggle.addEventListener("click", () => {
    const enabled = surface.classList.toggle("hidden") === false
    toggle.setAttribute("aria-pressed", String(enabled))
    toggle.textContent = enabled ? "Use automatic corners" : "Adjust scan corners"
    if (enabled) draw()
    else field.value = ""
  })

  handles.forEach((handle, index) => {
    handle.addEventListener("pointerdown", event => handle.setPointerCapture(event.pointerId))
    handle.addEventListener("pointermove", event => {
      if (!handle.hasPointerCapture(event.pointerId)) return
      const rect = surface.getBoundingClientRect()
      points[index] = [
        constrain((event.clientX - rect.left) / rect.width * 100),
        constrain((event.clientY - rect.top) / rect.height * 100)
      ]
      draw()
    })
    handle.addEventListener("keydown", event => {
      const deltas = {ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0]}
      const delta = deltas[event.key]
      if (!delta) return
      event.preventDefault()
      points[index] = points[index].map((value, i) => constrain(value + delta[i]))
      draw()
    })
  })
}
