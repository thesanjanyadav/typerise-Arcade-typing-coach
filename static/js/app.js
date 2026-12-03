/* TypeRise Single-Page Application */
(() => {
  const API = window.TypeRiseAPI;
  const FX = window.TypeRiseFX;

  const state = {
    user: null,
    currentRoute: "/",
    authMode: "login",
    wpmChart: null,
    adminFilter: "all",
    typing: {
      passage: null,
      typedChars: [],
      keystrokes: [],
      startedAt: null,
      finished: false,
      timerHandle: null,
      submitting: false,
    },
  };

  // --- Utilities ---
  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatDate(isoStr) {
    if (!isoStr) return "—";
    const normalized = isoStr.endsWith("Z") ? isoStr : `${isoStr}Z`;
    const date = new Date(normalized);
    if (Number.isNaN(date.getTime())) return isoStr;
    return date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function showToast(message, type = "info") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 3800);
  }

  // --- Theme Toggle ---
  function initTheme() {
    const saved = localStorage.getItem("typerise-theme") || "dark";
    applyTheme(saved);
    document.getElementById("theme-toggle-btn").addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem("typerise-theme", next);
      if (state.currentRoute === "/history" && state.user) {
        loadHistory();
      }
    });
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    document.getElementById("theme-icon").textContent = theme === "dark" ? "☀️" : "🌙";
  }

  // --- Navigation & Auth UI ---
  function renderNavbar() {
    const user = state.user;
    const coinCountEl = document.getElementById("nav-coin-count");
    const proPill = document.getElementById("nav-pro-pill");
    const proDaysEl = document.getElementById("nav-pro-days");
    const adminNav = document.getElementById("nav-admin-link");
    const mobileAdminNav = document.getElementById("mobile-admin-link");
    const authControls = document.getElementById("auth-controls");

    coinCountEl.textContent = user ? String(user.coins) : "0";

    if (user && user.is_pro) {
      proPill.classList.remove("hidden");
      proDaysEl.textContent = `PRO · ${user.pro_days_remaining}d left`;
    } else {
      proPill.classList.add("hidden");
    }

    const isAdmin = Boolean(user && user.is_admin);
    adminNav.classList.toggle("hidden", !isAdmin);
    mobileAdminNav.classList.toggle("hidden", !isAdmin);

    if (user) {
      authControls.innerHTML = `
        <span class="user-chip" title="${escapeHtml(user.email)}">
          <span>${escapeHtml(user.name)}</span>
        </span>
        <button type="button" class="btn btn-ghost btn-sm" id="logout-btn">Log out</button>
      `;
      document.getElementById("logout-btn").addEventListener("click", handleLogout);
    } else {
      authControls.innerHTML = `
        <button type="button" class="btn btn-ghost btn-sm" id="open-login-btn">Log in</button>
        <button type="button" class="btn btn-primary btn-sm" id="open-signup-btn">Sign up</button>
      `;
      document.getElementById("open-login-btn").addEventListener("click", () => openAuthModal("login"));
      document.getElementById("open-signup-btn").addEventListener("click", () => openAuthModal("signup"));
    }
  }

  async function refreshSession() {
    try {
      const data = await API.getSession();
      state.user = data.user;
    } catch {
      state.user = null;
    }
    renderNavbar();
  }

  async function handleLogout() {
    try {
      await API.logout();
      state.user = null;
      renderNavbar();
      showToast("Logged out successfully.", "info");
      if (state.currentRoute === "/admin") {
        navigate("/");
      } else {
        loadRouteData(state.currentRoute);
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // --- Auth Modal ---
  function initAuthModal() {
    const modal = document.getElementById("auth-modal");
    const tabLogin = document.getElementById("tab-login");
    const tabSignup = document.getElementById("tab-signup");
    const form = document.getElementById("auth-form");

    tabLogin.addEventListener("click", () => setAuthMode("login"));
    tabSignup.addEventListener("click", () => setAuthMode("signup"));
    document.getElementById("close-auth-modal").addEventListener("click", closeAuthModal);
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeAuthModal();
    });

    document.querySelectorAll("[data-auth-open]").forEach((btn) => {
      btn.addEventListener("click", () => openAuthModal(btn.getAttribute("data-auth-open")));
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("auth-error-msg");
      errEl.classList.add("hidden");

      const name = document.getElementById("auth-name").value.trim();
      const email = document.getElementById("auth-email").value.trim();
      const password = document.getElementById("auth-password").value;
      const submitBtn = document.getElementById("auth-submit-btn");

      submitBtn.disabled = true;
      try {
        if (state.authMode === "signup") {
          state.user = await API.signup({ name, email, password });
          showToast(`Welcome to TypeRise, ${state.user.name}!`, "success");
        } else {
          state.user = await API.login({ email, password });
          showToast(`Welcome back, ${state.user.name}!`, "success");
        }
        closeAuthModal();
        renderNavbar();
        loadRouteData(state.currentRoute);
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      } finally {
        submitBtn.disabled = false;
      }
    });
  }

  function setAuthMode(mode) {
    state.authMode = mode;
    const isSignup = mode === "signup";
    document.getElementById("tab-login").classList.toggle("active", !isSignup);
    document.getElementById("tab-signup").classList.toggle("active", isSignup);
    document.getElementById("auth-name-field").classList.toggle("hidden", !isSignup);
    document.getElementById("auth-name").required = isSignup;
    document.getElementById("auth-modal-title").textContent = isSignup
      ? "Create your TypeRise account"
      : "Welcome back to TypeRise";
    document.getElementById("auth-submit-btn").textContent = isSignup ? "Create account" : "Log in";
    document.getElementById("auth-error-msg").classList.add("hidden");
  }

  function openAuthModal(mode = "login") {
    setAuthMode(mode);
    document.getElementById("auth-modal").classList.remove("hidden");
    setTimeout(() => {
      const focusId = mode === "signup" ? "auth-name" : "auth-email";
      document.getElementById(focusId).focus();
    }, 30);
  }

  function closeAuthModal() {
    document.getElementById("auth-modal").classList.add("hidden");
  }

  // --- SPA Router ---
  function initRouter() {
    document.querySelectorAll("[data-route]").forEach((el) => {
      el.addEventListener("click", (e) => {
        e.preventDefault();
        navigate(el.getAttribute("data-route"));
      });
    });

    window.addEventListener("popstate", () => {
      applyRoute(window.location.pathname || "/");
    });

    applyRoute(window.location.pathname || "/");
  }

  function navigate(path) {
    if (window.location.pathname !== path) {
      history.pushState({}, "", path);
    }
    applyRoute(path);
  }

  function applyRoute(path) {
    const valid = ["/", "/history", "/store", "/gopro", "/admin"];
    let target = valid.includes(path) ? path : "/";
    if (target === "/admin" && (!state.user || !state.user.is_admin)) {
      target = "/";
      history.replaceState({}, "", "/");
    }
    state.currentRoute = target;

    const viewMap = {
      "/": "view-coach",
      "/history": "view-history",
      "/store": "view-store",
      "/gopro": "view-gopro",
      "/admin": "view-admin",
    };

    Object.entries(viewMap).forEach(([route, id]) => {
      document.getElementById(id).classList.toggle("hidden", route !== target);
      document.getElementById(id).classList.toggle("active", route === target);
    });

    document.querySelectorAll("[data-route]").forEach((el) => {
      el.classList.toggle("active", el.getAttribute("data-route") === target);
    });

    loadRouteData(target);
  }

  function loadRouteData(route) {
    if (route === "/") {
      if (!state.typing.passage) loadRandomPassage();
    } else if (route === "/history") {
      loadHistory();
    } else if (route === "/store") {
      loadStore();
    } else if (route === "/gopro") {
      loadGoPro();
    } else if (route === "/admin") {
      loadAdmin();
    }
  }

  // --- Feature 2: Typing Coach ---
  function initTypingCoach() {
    const arena = document.getElementById("typing-arena");
    const hiddenInput = document.getElementById("typing-hidden-input");

    arena.addEventListener("click", () => hiddenInput.focus());
    hiddenInput.addEventListener("focus", () => arena.classList.add("focused"));
    hiddenInput.addEventListener("blur", () => arena.classList.remove("focused"));

    document.getElementById("new-passage-btn").addEventListener("click", () => loadRandomPassage());
    document.getElementById("restart-passage-btn").addEventListener("click", resetCurrentPassage);
    document.getElementById("res-retry-btn").addEventListener("click", resetCurrentPassage);
    document.getElementById("res-next-btn").addEventListener("click", () => loadRandomPassage());

    hiddenInput.addEventListener("keydown", handleTypingKeydown);
    hiddenInput.addEventListener("input", () => {
      // Clear hidden input so mobile/IME doesn't retain stale buffer
      hiddenInput.value = "";
    });

    // Global keyboard shortcut: typing printable key directly when on Coach view & no modal open
    document.addEventListener("keydown", (e) => {
      if (state.currentRoute !== "/") return;
      if (!document.getElementById("auth-modal").classList.contains("hidden")) return;
      if (!document.getElementById("confirm-modal").classList.contains("hidden")) return;
      if (document.activeElement === hiddenInput) return;
      if (["INPUT", "TEXTAREA", "BUTTON"].includes(document.activeElement?.tagName)) return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key.length === 1) {
        hiddenInput.focus();
        handleTypingKeydown(e);
      }
    });
  }

  async function loadRandomPassage() {
    const skeleton = document.getElementById("passage-skeleton");
    const display = document.getElementById("passage-display");
    skeleton.classList.remove("hidden");
    display.classList.add("hidden");

    try {
      const excludeId = state.typing.passage ? state.typing.passage.id : null;
      const passage = await API.getRandomPassage(excludeId);
      state.typing.passage = passage;
      document.getElementById("passage-category").textContent = passage.category;
      document.getElementById("passage-title").textContent = passage.title;
      resetCurrentPassage();
    } catch (err) {
      showToast(err.message || "Failed to load passage.", "error");
    } finally {
      skeleton.classList.add("hidden");
      display.classList.remove("hidden");
    }
  }

  function resetCurrentPassage() {
    stopTypingTimer();
    const t = state.typing;
    t.typedChars = [];
    t.keystrokes = [];
    t.startedAt = null;
    t.finished = false;
    t.submitting = false;

    document.getElementById("result-card").classList.add("hidden");
    document.getElementById("live-wpm").textContent = "0";
    document.getElementById("live-accuracy").textContent = "100%";
    document.getElementById("live-streak").textContent = "0";
    document.getElementById("live-timer").textContent = "0.0s";
    document.getElementById("typing-progress-fill").style.width = "0%";
    document.getElementById("arena-hint").textContent = "Click here or start typing to begin the timer.";

    renderPassageText();
    document.getElementById("typing-hidden-input").focus();
  }

  function renderPassageText(shakeIndex = -1) {
    const t = state.typing;
    if (!t.passage) return;
    const text = t.passage.text;
    const cursor = t.typedChars.length;
    const display = document.getElementById("passage-display");

    const html = Array.from(text)
      .map((ch, idx) => {
        const safe = escapeHtml(ch);
        if (idx < cursor) {
          const isMatch = t.typedChars[idx] === ch;
          const cls = isMatch
            ? "char correct"
            : `char wrong${idx === shakeIndex ? " wrong-shake" : ""}`;
          return `<span class="${cls}">${safe}</span>`;
        }
        if (idx === cursor && !t.finished) {
          return `<span class="char current">${safe}</span>`;
        }
        return `<span class="char">${safe}</span>`;
      })
      .join("");

    display.innerHTML = html;

    const nextKeyEl = document.getElementById("next-key-label");
    if (cursor < text.length) {
      const nextCh = text[cursor];
      nextKeyEl.textContent = nextCh === " " ? "Space" : nextCh;
    } else {
      nextKeyEl.textContent = "Done";
    }

    const pct = Math.min(100, (cursor / text.length) * 100);
    document.getElementById("typing-progress-fill").style.width = `${pct}%`;
  }

  function handleTypingKeydown(e) {
    const t = state.typing;
    if (!t.passage || t.finished || t.submitting) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;

    if (e.key === "Backspace") {
      e.preventDefault();
      if (t.typedChars.length > 0) {
        t.typedChars.pop();
        renderPassageText();
        updateLiveMetrics();
      }
      return;
    }

    if (e.key.length !== 1) return;
    e.preventDefault();

    if (!t.startedAt) {
      t.startedAt = performance.now();
      document.getElementById("arena-hint").textContent = "Keep going! Mistakes do not block your flow.";
      startTypingTimer();
    }

    const cursor = t.typedChars.length;
    const expected = t.passage.text[cursor];
    const actual = e.key;

    t.typedChars.push(actual);
    t.keystrokes.push({ expected, actual });

    const shakeIndex = actual !== expected ? cursor : -1;
    renderPassageText(shakeIndex);
    updateLiveMetrics();

    if (t.typedChars.length >= t.passage.text.length) {
      completeTypingRun();
    }
  }

  function startTypingTimer() {
    stopTypingTimer();
    state.typing.timerHandle = setInterval(updateLiveMetrics, 100);
  }

  function stopTypingTimer() {
    if (state.typing.timerHandle) {
      clearInterval(state.typing.timerHandle);
      state.typing.timerHandle = null;
    }
  }

  function computeLocalMetrics(elapsedSeconds) {
    const t = state.typing;
    const text = t.passage.text;
    let correctChars = 0;
    for (let i = 0; i < t.typedChars.length; i++) {
      if (t.typedChars[i] === text[i]) correctChars++;
    }

    let correctKeystrokes = 0;
    let currentStreak = 0;
    let longestStreak = 0;
    const mistakes = {};

    for (const k of t.keystrokes) {
      if (k.expected === k.actual) {
        correctKeystrokes++;
        currentStreak++;
        if (currentStreak > longestStreak) longestStreak = currentStreak;
      } else {
        currentStreak = 0;
        const key = k.expected.match(/[a-zA-Z]/) ? k.expected.toLowerCase() : k.expected;
        mistakes[key] = (mistakes[key] || 0) + 1;
      }
    }

    const totalKeystrokes = t.keystrokes.length;
    const wpm = elapsedSeconds > 0 ? Math.round(((correctChars / 5) / (elapsedSeconds / 60)) * 10) / 10 : 0;
    const accuracy = totalKeystrokes > 0 ? Math.round((correctKeystrokes / totalKeystrokes) * 1000) / 10 : 100;

    return {
      wpm,
      accuracy,
      longestStreak,
      currentStreak,
      mistakes,
    };
  }

  function updateLiveMetrics() {
    const t = state.typing;
    if (!t.startedAt) return;
    const elapsed = Math.max(0.1, (performance.now() - t.startedAt) / 1000);
    const m = computeLocalMetrics(elapsed);

    document.getElementById("live-wpm").textContent = String(Math.round(m.wpm));
    document.getElementById("live-accuracy").textContent = `${m.accuracy}%`;
    document.getElementById("live-streak").textContent = String(m.currentStreak);
    document.getElementById("live-timer").textContent = `${elapsed.toFixed(1)}s`;
  }

  async function completeTypingRun() {
    const t = state.typing;
    t.finished = true;
    t.submitting = true;
    stopTypingTimer();

    const durationSeconds = Math.max(0.2, (performance.now() - t.startedAt) / 1000);
    const localMetrics = computeLocalMetrics(durationSeconds);
    document.getElementById("arena-hint").textContent = "Passage complete!";

    if (state.user) {
      try {
        const res = await API.submitAttempt({
          passage_id: t.passage.id,
          duration_seconds: Number(durationSeconds.toFixed(2)),
          typed_text: t.typedChars.join(""),
          keystrokes: t.keystrokes,
        });
        const prevCoins = state.user.coins;
        state.user.coins = res.total_coins;
        renderNavbar();
        renderResultCard(
          {
            wpm: res.attempt.wpm,
            accuracy: res.attempt.accuracy,
            longestStreak: res.attempt.longest_streak,
            duration: res.attempt.duration_seconds,
            mistakes: res.attempt.mistakes,
          },
          res.coins_earned,
          prevCoins,
          res.total_coins
        );
      } catch (err) {
        showToast(err.message, "error");
        renderResultCard(
          {
            wpm: localMetrics.wpm,
            accuracy: localMetrics.accuracy,
            longestStreak: localMetrics.longestStreak,
            duration: Number(durationSeconds.toFixed(2)),
            mistakes: localMetrics.mistakes,
          },
          0,
          0,
          0
        );
      }
    } else {
      renderResultCard(
        {
          wpm: localMetrics.wpm,
          accuracy: localMetrics.accuracy,
          longestStreak: localMetrics.longestStreak,
          duration: Number(durationSeconds.toFixed(2)),
          mistakes: localMetrics.mistakes,
        },
        0,
        0,
        0
      );
    }

    t.submitting = false;
  }

  function renderResultCard(metrics, coinsEarned, prevCoins, newCoins) {
    const card = document.getElementById("result-card");
    card.classList.remove("hidden");

    document.getElementById("res-wpm").textContent = String(metrics.wpm);
    document.getElementById("res-accuracy").textContent = `${metrics.accuracy}%`;
    document.getElementById("res-streak").textContent = String(metrics.longestStreak);
    document.getElementById("res-duration").textContent = `${metrics.duration}s`;

    const mistakesWrap = document.getElementById("res-mistakes-wrap");
    const entries = Object.entries(metrics.mistakes || {}).sort((a, b) => b[1] - a[1]);
    if (entries.length === 0) {
      mistakesWrap.innerHTML = `<span class="status-badge status-approved">✨ Flawless run — zero mistakes!</span>`;
    } else {
      mistakesWrap.innerHTML =
        `<span class="muted-text">Mistakes this run:</span>` +
        entries
          .map(
            ([ch, count]) =>
              `<span class="mistake-chip">${escapeHtml(ch === " " ? "Space" : ch)} × ${count}</span>`
          )
          .join("");
    }

    const coinBanner = document.getElementById("coin-reward-banner");
    const earnedEl = document.getElementById("earned-coins-value");
    const ctaNote = document.getElementById("res-cta-note");

    if (coinsEarned > 0) {
      coinBanner.classList.remove("hidden");
      FX.launchConfetti();
      FX.animateValue(earnedEl, 0, coinsEarned, 650);
      FX.animateValue(document.getElementById("nav-coin-count"), prevCoins, newCoins, 700);
      const pill = document.getElementById("nav-coin-pill");
      pill.classList.add("bump");
      setTimeout(() => pill.classList.remove("bump"), 450);
      ctaNote.classList.add("hidden");
    } else {
      coinBanner.classList.add("hidden");
      if (!state.user) {
        ctaNote.innerHTML = `Sign up or log in to save your typing history and track your WPM progression.`;
        ctaNote.classList.remove("hidden");
      } else if (!state.user.is_pro && metrics.accuracy === 100) {
        ctaNote.innerHTML = `100% accuracy! Upgrade to <strong>TypeRise Pro</strong> to earn coins on spotless runs.`;
        ctaNote.classList.remove("hidden");
      } else {
        ctaNote.classList.add("hidden");
      }
    }

    card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // --- Feature 2b: History View ---
  async function loadHistory() {
    const guestEl = document.getElementById("history-guest-state");
    const contentEl = document.getElementById("history-content");

    if (!state.user) {
      guestEl.classList.remove("hidden");
      contentEl.classList.add("hidden");
      return;
    }

    guestEl.classList.add("hidden");
    contentEl.classList.remove("hidden");

    try {
      const data = await API.getHistory();
      document.getElementById("hist-best-wpm").textContent = String(data.best_wpm);
      document.getElementById("hist-avg-wpm").textContent = String(data.avg_wpm);
      document.getElementById("hist-avg-acc").textContent = `${data.avg_accuracy}%`;
      document.getElementById("hist-total-runs").textContent = String(data.total_attempts);

      renderWpmChart(data.attempts);
      renderTopMistakes(data.top_mistakes);
      renderHistoryTable(data.attempts);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderWpmChart(attempts) {
    const canvas = document.getElementById("wpm-chart");
    if (!canvas || typeof Chart === "undefined") return;

    if (state.wpmChart) {
      state.wpmChart.destroy();
      state.wpmChart = null;
    }

    const chronological = [...attempts].reverse();
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    const gridColor = isLight ? "rgba(15, 23, 42, 0.08)" : "rgba(255, 255, 255, 0.08)";
    const textColor = isLight ? "#475569" : "#94a3b8";

    const ctx = canvas.getContext("2d");
    const grad = ctx.createLinearGradient(0, 0, 0, 240);
    grad.addColorStop(0, "rgba(34, 211, 238, 0.36)");
    grad.addColorStop(1, "rgba(139, 92, 246, 0.02)");

    state.wpmChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: chronological.map((a, idx) => `#${idx + 1}`),
        datasets: [
          {
            label: "WPM",
            data: chronological.map((a) => a.wpm),
            borderColor: "#22D3EE",
            backgroundColor: grad,
            fill: true,
            tension: 0.32,
            pointRadius: 4,
            pointBackgroundColor: "#8B5CF6",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
        },
        scales: {
          x: {
            grid: { color: gridColor },
            ticks: { color: textColor },
          },
          y: {
            beginAtZero: true,
            grid: { color: gridColor },
            ticks: { color: textColor },
          },
        },
      },
    });
  }

  function renderTopMistakes(items) {
    const container = document.getElementById("top-mistakes-list");
    if (!items || items.length === 0) {
      container.innerHTML = `
        <div class="empty-state compact">
          <div class="empty-emoji" aria-hidden="true">🎯</div>
          <h3>Zero recorded mistakes</h3>
          <p>Your mistyped letters will aggregate here as you practice.</p>
        </div>
      `;
      return;
    }

    const maxCount = Math.max(...items.map((i) => i.count), 1);
    container.innerHTML = items
      .map((item) => {
        const widthPct = Math.max(8, Math.round((item.count / maxCount) * 100));
        return `
          <div class="mistake-bar-row">
            <span class="mistake-letter-badge">${escapeHtml(item.letter)}</span>
            <div class="mistake-bar-track">
              <div class="mistake-bar-fill" style="width: ${widthPct}%"></div>
            </div>
            <span class="mistake-count-label">${item.count}</span>
          </div>
        `;
      })
      .join("");
  }

  function renderHistoryTable(attempts) {
    const emptyEl = document.getElementById("history-empty-runs");
    const tableWrap = document.getElementById("history-table-wrap");
    const tbody = document.getElementById("history-table-body");

    if (!attempts || attempts.length === 0) {
      emptyEl.classList.remove("hidden");
      tableWrap.classList.add("hidden");
      return;
    }

    emptyEl.classList.add("hidden");
    tableWrap.classList.remove("hidden");
    tbody.innerHTML = attempts
      .map(
        (a) => `
        <tr>
          <td>${escapeHtml(a.passage_title)}</td>
          <td><strong>${a.wpm}</strong></td>
          <td>${a.accuracy}%</td>
          <td>${a.longest_streak}</td>
          <td>${a.duration_seconds}s</td>
          <td>${a.coins_earned > 0 ? `<span class="price-badge">🪙 +${a.coins_earned}</span>` : "—"}</td>
          <td>${escapeHtml(formatDate(a.created_at))}</td>
        </tr>
      `
      )
      .join("");
  }

  // --- Feature 4: Merch Store ---
  function initStore() {
    document.getElementById("unlock-pro-btn").addEventListener("click", () => {
      navigate("/gopro");
    });
  }

  async function loadStore() {
    try {
      const data = await API.getStoreProducts();
      document.getElementById("store-balance").textContent = String(data.coins);
      const grid = document.getElementById("store-products-grid");
      const lockOverlay = document.getElementById("store-lock-overlay");
      const ordersSection = document.getElementById("orders-section");

      lockOverlay.classList.toggle("hidden", data.is_pro);
      grid.classList.toggle("blurred", !data.is_pro);

      grid.innerHTML = data.products
        .map((p) => {
          const soldOut = p.stock <= 0;
          const cannotAfford = data.coins < p.price_coins;
          return `
            <article class="glass-card product-card">
              <div class="product-emoji" aria-hidden="true">${escapeHtml(p.icon)}</div>
              <div class="product-head">
                <h2 class="product-name">${escapeHtml(p.name)}</h2>
                <span class="price-badge">🪙 ${p.price_coins}</span>
              </div>
              <p class="product-desc">${escapeHtml(p.description)}</p>
              <div class="product-foot">
                <span class="stock-label">${soldOut ? "Out of stock" : `${p.stock} in stock`}</span>
                <button
                  type="button"
                  class="btn btn-primary btn-sm buy-product-btn"
                  data-product-id="${p.id}"
                  ${!data.is_pro || soldOut ? "disabled" : ""}
                >
                  ${soldOut ? "Sold out" : cannotAfford ? "Need more coins" : "Redeem"}
                </button>
              </div>
              ${
                soldOut
                  ? `<div class="sold-out-overlay"><span class="sold-out-tag">Sold out</span></div>`
                  : ""
              }
            </article>
          `;
        })
        .join("");

      grid.querySelectorAll(".buy-product-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = Number(btn.getAttribute("data-product-id"));
          btn.disabled = true;
          try {
            const res = await API.purchaseProduct(id);
            state.user.coins = res.remaining_coins;
            renderNavbar();
            showToast(res.message, "success");
            loadStore();
          } catch (err) {
            showToast(err.message, "error");
            btn.disabled = false;
          }
        });
      });

      if (data.is_pro) {
        ordersSection.classList.remove("hidden");
        const orders = await API.getMyOrders();
        renderOrders(orders);
      } else {
        ordersSection.classList.add("hidden");
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderOrders(orders) {
    const emptyEl = document.getElementById("orders-empty");
    const listEl = document.getElementById("orders-list");
    if (!orders || orders.length === 0) {
      emptyEl.classList.remove("hidden");
      listEl.innerHTML = "";
      return;
    }

    emptyEl.classList.add("hidden");
    listEl.innerHTML = orders
      .map(
        (o) => `
        <div class="order-card">
          <span class="order-emoji" aria-hidden="true">${escapeHtml(o.product_icon)}</span>
          <div>
            <strong>${escapeHtml(o.product_name)}</strong>
            <div class="muted-text">🪙 ${o.coins_spent} coins · ${escapeHtml(formatDate(o.created_at))}</div>
          </div>
        </div>
      `
      )
      .join("");
  }

  // --- Feature 5: Go Pro (Manual UPI QR Flow) ---
  function initGoPro() {
    document.getElementById("payment-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.user) {
        openAuthModal("login");
        showToast("Please log in first to submit your UPI payment.", "info");
        return;
      }

      const btn = document.getElementById("submit-payment-btn");
      const txnId = document.getElementById("pay-txn-id").value.trim();
      const payerName = document.getElementById("pay-payer-name").value.trim();
      const phone = document.getElementById("pay-phone").value.trim();

      btn.disabled = true;
      try {
        await API.submitPayment({
          transaction_id: txnId,
          payer_name: payerName,
          phone,
        });
        showToast("Payment submitted! Admin verification usually takes a few hours.", "success");
        e.target.reset();
        loadGoPro();
      } catch (err) {
        showToast(err.message, "error");
      } finally {
        btn.disabled = false;
      }
    });
  }

  async function loadGoPro() {
    const statusBox = document.getElementById("pro-active-status");
    const expiryDetail = document.getElementById("pro-expiry-detail");
    const loginNote = document.getElementById("payment-login-note");
    const emptyEl = document.getElementById("my-payments-empty");
    const listEl = document.getElementById("my-payments-list");

    try {
      const cfg = await API.getProConfig();
      document.getElementById("pro-price-value").textContent = String(cfg.price_inr);
    } catch {
      // default 100
    }

    if (!state.user) {
      statusBox.classList.add("hidden");
      loginNote.textContent = "Log in or sign up to submit your UPI transaction ID.";
      emptyEl.classList.remove("hidden");
      listEl.innerHTML = "";
      return;
    }

    loginNote.textContent = "Enter your UPI reference / UTR after scanning the QR code.";

    try {
      const data = await API.getMyPayments();
      if (data.is_pro) {
        statusBox.classList.remove("hidden");
        expiryDetail.textContent = `${data.pro_days_remaining} day(s) remaining · Expires ${formatDate(data.pro_expiry)}`;
      } else {
        statusBox.classList.add("hidden");
      }

      if (!data.payments || data.payments.length === 0) {
        emptyEl.classList.remove("hidden");
        listEl.innerHTML = "";
      } else {
        emptyEl.classList.add("hidden");
        listEl.innerHTML = data.payments
          .map(
            (p) => `
            <div class="payment-row-card">
              <div>
                <strong>UTR: ${escapeHtml(p.transaction_id)}</strong>
                <div class="muted-text">₹${p.amount} · Submitted ${escapeHtml(formatDate(p.submitted_at))}</div>
                ${
                  p.rejection_reason
                    ? `<div class="muted-text">Reason: ${escapeHtml(p.rejection_reason)}</div>`
                    : ""
                }
              </div>
              <span class="status-badge status-${escapeHtml(p.status)}">${escapeHtml(p.status)}</span>
            </div>
          `
          )
          .join("");
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // --- Feature 6: Admin Panel ---
  function initAdmin() {
    document.getElementById("admin-refresh-btn").addEventListener("click", loadAdmin);
    document.querySelectorAll("[data-admin-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.adminFilter = btn.getAttribute("data-admin-filter");
        document.querySelectorAll("[data-admin-filter]").forEach((b) => {
          b.classList.toggle("active", b === btn);
        });
        loadAdmin();
      });
    });
  }

  function showConfirmModal({ title, body, showReason = false, confirmLabel = "Confirm" }) {
    return new Promise((resolve) => {
      const modal = document.getElementById("confirm-modal");
      const reasonWrap = document.getElementById("confirm-reason-wrap");
      const reasonInput = document.getElementById("confirm-reason-input");
      const okBtn = document.getElementById("confirm-ok-btn");
      const cancelBtn = document.getElementById("confirm-cancel-btn");
      const closeBtn = document.getElementById("close-confirm-modal");

      document.getElementById("confirm-modal-title").textContent = title;
      document.getElementById("confirm-modal-body").textContent = body;
      reasonWrap.classList.toggle("hidden", !showReason);
      reasonInput.value = "";
      okBtn.textContent = confirmLabel;

      modal.classList.remove("hidden");

      function cleanup(result) {
        modal.classList.add("hidden");
        okBtn.removeEventListener("click", onOk);
        cancelBtn.removeEventListener("click", onCancel);
        closeBtn.removeEventListener("click", onCancel);
        resolve(result);
      }

      function onOk() {
        cleanup({ confirmed: true, reason: reasonInput.value.trim() });
      }
      function onCancel() {
        cleanup({ confirmed: false, reason: "" });
      }

      okBtn.addEventListener("click", onOk);
      cancelBtn.addEventListener("click", onCancel);
      closeBtn.addEventListener("click", onCancel);
    });
  }

  async function loadAdmin() {
    if (!state.user || !state.user.is_admin) return;
    try {
      const allPayments = await API.getAdminPayments("all");
      const pending = allPayments.filter((p) => p.status === "pending");
      const reviewed = allPayments.filter((p) => {
        if (state.adminFilter === "all") return p.status !== "pending";
        return p.status === state.adminFilter;
      });

      document.getElementById("admin-pending-count").textContent = `${pending.length} pending`;
      const pendingEmpty = document.getElementById("admin-pending-empty");
      const pendingWrap = document.getElementById("admin-pending-wrap");
      const pendingBody = document.getElementById("admin-pending-body");

      if (pending.length === 0) {
        pendingEmpty.classList.remove("hidden");
        pendingWrap.classList.add("hidden");
      } else {
        pendingEmpty.classList.add("hidden");
        pendingWrap.classList.remove("hidden");
        pendingBody.innerHTML = pending
          .map(
            (p) => `
            <tr>
              <td>
                <strong>${escapeHtml(p.user_name)}</strong>
                <div class="muted-text">${escapeHtml(p.user_email)}</div>
              </td>
              <td>
                <div>${escapeHtml(p.payer_name)}</div>
                <div class="muted-text">${escapeHtml(p.phone)}</div>
              </td>
              <td><code>${escapeHtml(p.transaction_id)}</code></td>
              <td>₹${p.amount}</td>
              <td>${escapeHtml(formatDate(p.submitted_at))}</td>
              <td>
                <div class="action-btn-group">
                  <button type="button" class="btn btn-sm btn-success admin-approve-btn" data-id="${p.id}" data-txn="${escapeHtml(p.transaction_id)}">
                    Approve
                  </button>
                  <button type="button" class="btn btn-sm btn-danger admin-reject-btn" data-id="${p.id}" data-txn="${escapeHtml(p.transaction_id)}">
                    Reject
                  </button>
                </div>
              </td>
            </tr>
          `
          )
          .join("");

        pendingBody.querySelectorAll(".admin-approve-btn").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const id = Number(btn.getAttribute("data-id"));
            const txn = btn.getAttribute("data-txn");
            const { confirmed } = await showConfirmModal({
              title: "Approve UPI Payment",
              body: `Approve transaction ${txn} and grant 30 days of Pro access?`,
              confirmLabel: "Approve & Grant Pro",
            });
            if (!confirmed) return;
            try {
              await API.approvePayment(id);
              showToast(`Approved payment ${txn}.`, "success");
              await refreshSession();
              loadAdmin();
            } catch (err) {
              showToast(err.message, "error");
            }
          });
        });

        pendingBody.querySelectorAll(".admin-reject-btn").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const id = Number(btn.getAttribute("data-id"));
            const txn = btn.getAttribute("data-txn");
            const { confirmed, reason } = await showConfirmModal({
              title: "Reject UPI Payment",
              body: `Reject transaction ${txn}? The user will see this status on their Go Pro page.`,
              showReason: true,
              confirmLabel: "Reject Payment",
            });
            if (!confirmed) return;
            try {
              await API.rejectPayment(id, reason);
              showToast(`Rejected payment ${txn}.`, "info");
              loadAdmin();
            } catch (err) {
              showToast(err.message, "error");
            }
          });
        });
      }

      const histEmpty = document.getElementById("admin-history-empty");
      const histWrap = document.getElementById("admin-history-wrap");
      const histBody = document.getElementById("admin-history-body");

      if (reviewed.length === 0) {
        histEmpty.classList.remove("hidden");
        histWrap.classList.add("hidden");
      } else {
        histEmpty.classList.add("hidden");
        histWrap.classList.remove("hidden");
        histBody.innerHTML = reviewed
          .map(
            (p) => `
            <tr>
              <td>
                <strong>${escapeHtml(p.user_name)}</strong>
                <div class="muted-text">${escapeHtml(p.user_email)}</div>
              </td>
              <td><code>${escapeHtml(p.transaction_id)}</code></td>
              <td>₹${p.amount}</td>
              <td><span class="status-badge status-${escapeHtml(p.status)}">${escapeHtml(p.status)}</span></td>
              <td>${escapeHtml(p.rejection_reason || "—")}</td>
              <td>${escapeHtml(formatDate(p.reviewed_at))}</td>
            </tr>
          `
          )
          .join("");
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // --- Bootstrap ---
  async function boot() {
    initTheme();
    initAuthModal();
    initTypingCoach();
    initStore();
    initGoPro();
    initAdmin();
    await refreshSession();
    initRouter();
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
