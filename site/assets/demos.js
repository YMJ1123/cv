// The hash selects a demo and is shared across languages. Without JS, all
// project descriptions and source links remain visible in the document.
const switches = [...document.querySelectorAll(".demo-links a")];
function selectDemo() {
  const active = switches.find(link => link.hash === location.hash)
    || switches.find(link => link.hasAttribute("aria-current")) || switches[0];
  for (const link of switches) {
    const panel = document.getElementById(link.getAttribute("aria-controls"));
    panel.hidden = link !== active;
    if (link === active) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}
selectDemo();
window.addEventListener("hashchange", selectDemo);

// Divide a sample receipt in whole dollars using the largest remainders.
function setupReceipt() {
  const slider = document.getElementById("total");
  const cells = [...document.querySelectorAll(".share")];
  const prices = cells.map(cell => Number(cell.previousElementSibling.textContent));
  const subtotal = prices.reduce((sum, price) => sum + price, 0);

  function split() {
    const total = slider.valueAsNumber;
    const portions = prices.map((price, index) => ({
      index,
      amount: Math.floor(total * price / subtotal),
      remainder: total * price % subtotal
    }));
    const left = total - portions.reduce((sum, portion) => sum + portion.amount, 0);
    portions.sort((a, b) => b.remainder - a.remainder);
    portions.forEach(({index, amount}, rank) => {
      cells[index].textContent = amount + (rank < left ? 1 : 0);
    });
    slider.nextElementSibling.value = "NT$" + total;
  }
  slider.addEventListener("input", split);
  split();
}

function setupFireflies() {
  const canvas = document.querySelector(".night canvas");
  const ctx = canvas.getContext("2d");
  const slider = document.getElementById("coupling");
  const toggle = document.getElementById("pause");
  const meter = document.getElementById("sync");
  const count = 72;
  let flies, frame, previous;
  let visible = false;
  let playing = !matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Kuramoto mean-field form. The resultant vector length is the order
  // parameter R. Computing its two components avoids an all-pairs loop.
  function draw(dt) {
    let x = 0, y = 0;
    for (const f of flies) {
      x += Math.cos(f.phase) / count;
      y += Math.sin(f.phase) / count;
    }
    const k = slider.valueAsNumber;
    meter.textContent = Math.hypot(x, y).toFixed(2);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const f of flies) {
      const pull = y * Math.cos(f.phase) - x * Math.sin(f.phase);
      f.phase += dt * (f.rate + k * pull);
      const brightness = ((1 + Math.cos(f.phase)) / 2) ** 4;
      ctx.globalAlpha = 0.22 + brightness * 0.78;
      ctx.shadowColor = "#ffdb64";
      ctx.shadowBlur = 2 + 18 * brightness;
      ctx.fillStyle = "#ffe9a3";
      ctx.beginPath();
      ctx.arc(f.x, f.y, 1.7 + brightness * 2, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function tick(now) {
    draw(Math.min((now - previous) / 1000, 0.05));
    previous = now;
    frame = requestAnimationFrame(tick);
  }
  function update() {
    cancelAnimationFrame(frame);
    toggle.textContent = playing ? toggle.dataset.stop : toggle.dataset.start;
    if (playing && visible && !document.hidden) {
      previous = performance.now();
      frame = requestAnimationFrame(tick);
    }
  }
  function showCoupling() {
    slider.nextElementSibling.value = slider.valueAsNumber.toFixed(1);
  }
  function reset() {
    slider.value = slider.defaultValue;
    showCoupling();
    flies = Array.from({length: count}, (_, i) => ({
      phase: Math.random() * 2 * Math.PI,
      rate: 3 + Math.random() * 2,
      x: (i % 12 + 0.18 + Math.random() * 0.64) * canvas.width / 12,
      y: (Math.floor(i / 12) + 0.15 + Math.random() * 0.7) * canvas.height / 6
    }));
    draw(0);
  }
  reset();
  slider.addEventListener("input", showCoupling);
  toggle.addEventListener("click", () => {
    playing = !playing;
    update();
  });
  document.getElementById("restart").addEventListener("click", reset);
  document.addEventListener("visibilitychange", update);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(canvas);
  update();
}

setupReceipt();
setupFireflies();
document.getElementById("demos").classList.add("ready");
