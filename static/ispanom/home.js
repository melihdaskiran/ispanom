(() => {
  const tourControls = document.querySelector(".tour-controls");
  const options = Array.from(tourControls.querySelectorAll("button"), button => ({
    button,
    panel: document.getElementById(button.getAttribute("aria-controls")),
  }));

  function showPanel(selected) {
    for (const option of options) {
      option.button.setAttribute("aria-pressed", String(option === selected));
      option.panel.hidden = option !== selected;
    }
  }

  for (const option of options) {
    option.button.addEventListener("click", () => showPanel(option));
  }
  showPanel(options[0]);
  tourControls.hidden = false;
  document.querySelector(".home-menu").addEventListener("click", event => {
    if (event.target.closest("a")) event.currentTarget.open = false;
  });

  // This preview is local to the page. Moving a card never changes a saved board.
  const lanes = Array.from(document.querySelectorAll(".demo-cards"));
  const preview = document.querySelector(".demo-board");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const status = document.getElementById("demo-status");

  function updateMoves(card) {
    const column = lanes.indexOf(card.parentElement);
    for (const button of card.querySelectorAll("[data-step]")) {
      const next = lanes[column + Number(button.dataset.step)];
      button.disabled = !next;
      const direction = button.dataset.step === "1" ? "Sonraki sütun" : "Önceki sütun";
      const name = next ? next.previousElementSibling.textContent.trim() : direction;
      button.setAttribute("aria-label", card.querySelector("strong").textContent + " → " + name);
    }
    card.querySelector(".preview-moves").hidden = false;
  }

  function moved(card) {
    updateMoves(card);
    const name = card.querySelector("strong").textContent;
    const destination = card.parentElement.previousElementSibling.textContent.trim();
    status.textContent = name + " — " + destination;
    window.ScrollTrigger?.refresh();
  }

  preview.querySelectorAll("[data-task]").forEach(updateMoves);
  preview.addEventListener("click", event => {
    const button = event.target.closest("[data-step]");
    if (!button) return;
    const card = button.closest("[data-task]");
    const index = lanes.indexOf(card.parentElement);
    const next = lanes[index + Number(button.dataset.step)];
    if (!next) return;
    next.append(card);
    moved(card);
    const focusTarget = button.disabled ? card.querySelector("button:enabled") : button;
    focusTarget.focus();
  });

  if (window.Sortable) {
    for (const lane of lanes) {
      Sortable.create(lane, {
        group: "home-demo",
        draggable: "[data-task]",
        filter: "button",
        preventOnFilter: false,
        animation: reducedMotion.matches ? 0 : 160,
        delayOnTouchOnly: true,
        delay: 170,
        ghostClass: "demo-ghost",
        onEnd: event => moved(event.item),
      });
    }
  }

  if (!window.gsap || !window.ScrollTrigger) return;
  gsap.registerPlugin(ScrollTrigger);
  const motion = gsap.matchMedia();
  motion.add("(prefers-reduced-motion: no-preference)", () => {
    gsap.to(".coast-bay", {
      yPercent: 8,
      ease: "none",
      scrollTrigger: { trigger: ".coast", start: "top top", end: "bottom top", scrub: true },
    });
    gsap.from(".task-float", {
      y: 16, opacity: 0, duration: .68, stagger: .08, ease: "power2.out",
    });
  });

  motion.add("(max-width: 760px) and (prefers-reduced-motion: no-preference)", () => {
    for (const column of lanes) {
      gsap.from(column, {
        y: 28,
        ease: "power2.out",
        scrollTrigger: { trigger: column, start: "clamp(top bottom)", end: "top 66%", scrub: true },
      });
    }
  });

  motion.add("(min-width: 761px) and (prefers-reduced-motion: no-preference)", () => {
    const origins = document.querySelectorAll("[data-flight]");
    const coast = document.querySelector(".coast");
    const movers = [];
    for (const origin of origins) {
      const task = origin.querySelector(".task-flight");
      const float = origin.querySelector(".task-float");
      const target = preview.querySelector('[data-task="' + origin.dataset.flight + '"]');
      const initialAngle = gsap.getProperty(task, "rotation");
      const move = gsap.quickTo(float, "x", { duration: .5, ease: "power2.out" });
      const lift = gsap.quickTo(float, "y", { duration: .5, ease: "power2.out" });
      movers.push({ move, lift, direction: Math.sign(initialAngle) });

      // Measure the stationary wrapper so refreshes during a flight stay accurate.
      function displacement(axis) {
        const start = origin.getBoundingClientRect();
        const end = target.getBoundingClientRect();
        if (axis === "x") return end.left + end.width / 2 - start.left - start.width / 2;
        return end.top + end.height / 2 - start.top - start.height / 2;
      }

      const flight = gsap.timeline({
        defaults: { ease: "none" },
        scrollTrigger: {
          trigger: ".home-demo",
          start: "clamp(top bottom)",
          end: "top 18%",
          invalidateOnRefresh: true,
          scrub: true,
        },
      });
      flight.fromTo(task, { x: 0, y: 0, scale: 1, rotation: initialAngle }, {
        x: () => displacement("x"),
        y: () => displacement("y"),
        scale: () => target.offsetWidth / origin.offsetWidth,
        rotation: 0,
        duration: 1,
      }, 0);
      flight.to(origin.querySelectorAll(".task-pointer, .task-sparks"), { opacity: 0, duration: .3 }, 0);
      flight.fromTo(target, { autoAlpha: 0 }, { autoAlpha: 1, duration: .1 }, .9);
      flight.to(task, { opacity: 0, duration: .08 }, .92);
    }

    let tilted = false;
    function moveCards(event) {
      if (event.pointerType === "touch") return;
      const strength = Math.max(0, 1 - window.scrollY / (coast.offsetHeight * .45));
      if (!strength) return;
      tilted = true;
      for (const { move, lift, direction } of movers) {
        move((event.clientX / window.innerWidth - .5) * 25 * direction * strength);
        lift((event.clientY / window.innerHeight - .5) * 19 * direction * strength);
      }
    }
    function resetCards() {
      if (!tilted) return;
      tilted = false;
      for (const { move, lift } of movers) {
        move(0);
        lift(0);
      }
    }
    coast.addEventListener("pointermove", moveCards);
    coast.addEventListener("pointerleave", resetCards);
    window.addEventListener("scroll", resetCards, { passive: true });
    return () => {
      coast.removeEventListener("pointermove", moveCards);
      coast.removeEventListener("pointerleave", resetCards);
      window.removeEventListener("scroll", resetCards);
    };
  });
})();
