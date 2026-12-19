import { copyFileSync, mkdirSync } from "node:fs"

const out = "app/static/js/vendor"
mkdirSync(out, { recursive: true })
for (const [file, target] of [
  ["htmx.org/dist/htmx.min.js", "htmx.min.js"],
  ["@alpinejs/csp/dist/cdn.min.js", "alpine-csp.min.js"],
  ["htmx.org/LICENSE", "htmx-LICENSE.txt"],
  ["@vue/reactivity/LICENSE", "vue-LICENSE.txt"],
]) {
  copyFileSync("node_modules/" + file, out + "/" + target)
}
