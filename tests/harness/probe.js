// Sonde chargee avant les scripts de la page : elle voit a travers les shadow roots et
// note ce que fait le plugin, reconnu a la pile d'appels.
(() => {
  if (window.top !== window || !location.host) return;

  // Session factice : le frontend se connecte sans passer par la page de connexion.
  localStorage.setItem("hassTokens", JSON.stringify({
    access_token: "x",
    refresh_token: "x",
    token_type: "Bearer",
    expires_in: 1800,
    expires: 4102444800000,
    hassUrl: location.origin,
    clientId: location.origin + "/",
    ha_auth_provider: "homeassistant"
  }));
  localStorage.setItem("selectedLanguage", '"fr"');

  const byPlugin = () => (new Error().stack || "").includes("/kiosk-autoscroll.js");
  const round = (value) => Math.round(value * 10) / 10;
  const now = () => performance.now();

  // Execute `before` a chaque appel de `target[name]`, sans rien changer a l'appel.
  const watch = (target, name, before) => {
    const original = target[name];
    target[name] = function (...args) {
      before.apply(this, args);
      return original.apply(this, args);
    };
  };
  const nextFrame = window.requestAnimationFrame.bind(window);

  function* walk(root) {
    if (root.shadowRoot) yield* walk(root.shadowRoot);
    for (const el of root.querySelectorAll("*")) {
      yield el;
      if (el.shadowRoot) yield* walk(el.shadowRoot);
    }
  }

  let dashboard = null;
  let searchedAt = -1000;

  const probe = window.probe = {
    frames: [],     // [temps, vue affichee, position, course] a chaque image
    views: [],      // [temps, vue] a chaque changement de vue affichee
    writes: [],     // [temps, chemin, element, position] ecrits par le plugin
    passes: [],     // temps de chaque image demandee par le plugin
    backs: [],      // temps de chaque retour en arriere (popstate)
    scrollbars: [], // largeurs peintes de la barre de defilement, voir watchScrollbar()
    listeners: 0,   // ecouteurs globaux du plugin encore poses
    blocking: [],   // ceux qui peuvent retarder le defilement du navigateur
    lastInput: 0,   // temps du dernier geste de l'utilisateur

    all: (selector, root = document) => [...walk(root)].filter((el) => el.matches(selector)),
    find(selector, root = document) {
      for (const el of walk(root)) if (el.matches(selector)) return el;
      return null;
    },

    // hui-root du tableau de bord affiche. Recherche espacee : appele a chaque image.
    root() {
      if (dashboard && dashboard.isConnected) return dashboard;
      if (now() - searchedAt < 50) return null;
      searchedAt = now();
      dashboard = probe.find("hui-root");
      return dashboard;
    },
    // Vue reellement affichee : Home Assistant change l'URL quelques images plus tot.
    view() {
      const root = probe.root();
      return root && typeof root._curView === "number" ? root._curView : null;
    },
    max: () => document.scrollingElement.scrollHeight - document.scrollingElement.clientHeight,
    // En bas sur la derniere image notee, a 3 px pres comme pour le plugin
    atBottom() {
      const [, , y, max] = probe.frames[probe.frames.length - 1] || [];
      return max > 100 && y >= max - 3;
    },

    // Meme chose qu'un clic sur un lien de Home Assistant.
    navigate(path) {
      history.pushState(null, "", path);
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    },

    // Centre d'un element, amene a l'ecran : [x, y].
    center(el) {
      el.scrollIntoView({ block: "center", behavior: "instant" });
      const { x, y, width, height } = el.getBoundingClientRect();
      return [Math.round(x + width / 2), Math.round(y + height / 2)];
    },

    // Largeur de la barre de defilement de la page, puis celle d'une barre ordinaire :
    // zero sur les systemes qui la superposent au contenu.
    scrollbar: () => innerWidth - document.documentElement.clientWidth,
    systemScrollbar() {
      const box = document.createElement("div");
      box.style.cssText = "position:absolute;width:99px;height:99px;overflow:scroll";
      document.body.append(box);
      const width = box.offsetWidth - box.clientWidth;
      box.remove();
      return width;
    },
    watchScrollbar() {
      new ResizeObserver(() => probe.scrollbars.push(probe.scrollbar()))
        .observe(document.documentElement);
    }
  };

  watch(Element.prototype, "scrollTo", function (options) {
    if (!byPlugin()) return;
    probe.writes.push([
      round(now()), location.pathname, this.localName,
      options.top === undefined ? options.left : options.top
    ]);
  });
  watch(window, "requestAnimationFrame", () => {
    if (byPlugin()) probe.passes.push(round(now()));
  });
  window.addEventListener("popstate", () => probe.backs.push(round(now())));
  for (const type of ["pointerdown", "wheel", "keydown", "touchstart", "touchend"]) {
    window.addEventListener(type, () => { probe.lastInput = round(now()); },
      { capture: true, passive: true });
  }
  for (const target of [window, document]) {
    watch(target, "addEventListener", (type, _, options) => {
      if (!byPlugin()) return;
      probe.listeners++;
      const passive = options && options.passive;
      if (type === "scroll" || (/^(touch|wheel|pointer)/.test(type) && !passive)) {
        probe.blocking.push(type);
      }
    });
    watch(target, "removeEventListener", () => { if (byPlugin()) probe.listeners--; });
  }

  (function sample() {
    const page = document.scrollingElement;
    const view = page ? probe.view() : null;
    if (view !== null) {
      const time = round(now());
      const last = probe.views[probe.views.length - 1];
      if (!last || last[1] !== view) probe.views.push([time, view]);
      probe.frames.push([time, view, round(page.scrollTop), probe.max()]);
    }
    nextFrame(sample);
  })();
})();
