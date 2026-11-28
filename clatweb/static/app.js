/* ClatBook: everything is saved in this browser's localStorage only. */
(function () {
  "use strict";
  var BASE = (window.SITE && window.SITE.base) || "";
  var GAPS = (window.SITE && window.SITE.gaps) || [1, 3, 7, 15, 30];
  var KEYS = ["answers", "read", "days", "vocab", "visits"];

  function load(name) {
    try { return JSON.parse(localStorage.getItem("dpn." + name)) || {}; } catch (e) { return {}; }
  }
  function save(name, value) {
    try { localStorage.setItem("dpn." + name, JSON.stringify(value)); } catch (e) { /* storage full or blocked */ }
  }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function todayISO() {
    var d = new Date();
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  function addDays(iso, n) {
    var d = new Date(iso + "T00:00:00");
    d.setDate(d.getDate() + n);
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  function niceDate(iso) {
    return new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  }

  /* ---------- visits + streak ---------- */
  var visits = load("visits");
  visits[todayISO()] = 1;
  save("visits", visits);
  function streak() {
    var n = 0, d = todayISO();
    while (visits[d]) { n++; d = addDays(d, -1); }
    return n;
  }
  $all(".streak").forEach(function (box) {
    var n = streak();
    box.querySelector(".streak-n").textContent = n;
    box.querySelector(".streak-l").textContent = "day" + (n === 1 ? "" : "s") + " streak 🔥";
    box.hidden = n < 1;
  });

  /* ---------- today's plan (overview page) ---------- */
  function updatePlan() {
    var plan = document.querySelector(".plan");
    if (!plan || !read || !vocab) return;  // not the overview page, or saved progress not loaded yet
    function list(name) { var v = plan.getAttribute("data-" + name); return v ? v.split("|") : []; }
    function count(name, store) { var ids = list(name); return [ids.filter(function (id) { return store[id]; }).length, ids.length]; }
    var parts = {
      india: count("india", read), world: count("world", read), legal: count("legal", answers),
      reading: count("reading", answers), words: count("words", vocab), practice: count("practice", answers)
    };
    parts.stories = [parts.india[0] + parts.world[0], parts.india[1] + parts.world[1]];
    var got = 0, total = 0;
    ["stories", "legal", "reading", "words", "practice"].forEach(function (k) {
      if (parts[k][1]) { got += parts[k][0] / parts[k][1]; total += 1; }
    });
    $all("[data-step]").forEach(function (el) {
      var st = parts[el.dataset.step], out = el.querySelector(".plan-count");
      if (!st || !out) return;
      if (!st[1]) { if (el.tagName === "LI") el.hidden = true; return; }
      out.textContent = st[0] === st[1] ? "✓ Done" : st[0] ? st[0] + " / " + st[1] : (el.tagName === "LI" ? "0 / " + st[1] : "");
      el.classList.toggle("done", st[0] === st[1]);
    });
    var pct = total ? Math.round(100 * got / total) : 0;
    plan.querySelector(".plan-pct").textContent = pct === 100 ? "🎉 100%" : pct + "%";
    plan.querySelector(".plan-bar span").style.width = pct + "%";
  }

  /* ---------- MCQs ---------- */
  var answers = load("answers");

  function showAnswer(mcq, chosen) {
    var correct = mcq.dataset.answer;
    $all(".opt", mcq).forEach(function (b) {
      b.disabled = true;
      if (b.dataset.letter === correct) b.classList.add("correct");
      else if (b.dataset.letter === chosen) b.classList.add("wrong");
    });
    var expl = mcq.querySelector(".mcq-expl");
    if (expl) expl.hidden = false;
  }

  function resetMcq(mcq) {
    $all(".opt", mcq).forEach(function (b) { b.disabled = false; b.classList.remove("correct", "wrong"); });
    var expl = mcq.querySelector(".mcq-expl");
    if (expl) expl.hidden = true;
  }

  function updateScore(quiz) {
    var mcqs = $all(".mcq", quiz), done = 0, right = 0;
    mcqs.forEach(function (m) {
      var a = answers[m.dataset.id];
      if (a) { done++; if (a.ok) right++; }
    });
    var fill = quiz.querySelector(".quiz-bar-fill"), txt = quiz.querySelector(".quiz-bar-text");
    var again = quiz.querySelector(".quiz-reset");
    if (again) again.hidden = done === 0;
    if (fill) fill.style.width = (mcqs.length ? 100 * done / mcqs.length : 0) + "%";
    if (txt) txt.textContent = done + " / " + mcqs.length + " answered";
    var out = quiz.querySelector(".quiz-score");
    if (out) {
      if (done === mcqs.length && mcqs.length) {
        var wrong = done - right, clat = right - 0.25 * wrong, pct = right / mcqs.length;
        var emoji = pct >= 0.8 ? "🏆" : pct >= 0.5 ? "👏" : "💪";
        var note = pct >= 0.8 ? "Outstanding!" : pct >= 0.5 ? "Good work. Review the ones you missed." : "Keep going: read the explanations and try again tomorrow.";
        out.innerHTML = '<span class="qs-emoji">' + emoji + '</span><span><span class="qs-big">' + right + " / " + mcqs.length +
          '</span><br><span class="qs-small">' + note + " CLAT marking (+1, −0.25): " + clat.toFixed(2) + "</span></span>";
        out.hidden = false;
      } else {
        out.hidden = true;
      }
    }
    updatePlan();
  }

  $all(".mcq").forEach(function (mcq) {
    var saved = answers[mcq.dataset.id];
    if (saved) showAnswer(mcq, saved.c);
    $all(".opt", mcq).forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (answers[mcq.dataset.id]) return;
        var chosen = btn.dataset.letter;
        answers[mcq.dataset.id] = { c: chosen, ok: chosen === mcq.dataset.answer, t: todayISO() };
        save("answers", answers);
        showAnswer(mcq, chosen);
        var quiz = mcq.closest(".quiz");
        if (quiz) updateScore(quiz);
      });
    });
  });
  $all(".quiz").forEach(function (quiz) {
    updateScore(quiz);
    var reset = quiz.querySelector(".quiz-reset");
    if (reset) reset.addEventListener("click", function () {
      $all(".mcq", quiz).forEach(function (m) { delete answers[m.dataset.id]; resetMcq(m); });
      save("answers", answers);
      updateScore(quiz);
      quiz.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });

  /* ---------- stories read / days opened ---------- */
  var read = load("read");
  $all(".mark-read").forEach(function (btn) {
    var card = btn.closest(".story");
    function paint() {
      var on = !!read[btn.dataset.id];
      btn.setAttribute("aria-pressed", on);
      btn.textContent = on ? "✓ Read" : "Mark as read";
      if (card) card.classList.toggle("is-read", on);
    }
    paint();
    btn.addEventListener("click", function () {
      if (read[btn.dataset.id]) delete read[btn.dataset.id]; else read[btn.dataset.id] = todayISO();
      save("read", read);
      paint();
      updatePlan();
    });
  });

  var days = load("days");
  var dayEl = document.querySelector(".day[data-day]");
  if (dayEl) { days[dayEl.dataset.day] = days[dayEl.dataset.day] || todayISO(); save("days", days); }
  $all("li[data-day]").forEach(function (li) {
    var mark = li.querySelector(".dl-seen");
    if (mark && days[li.dataset.day]) mark.textContent = "✓";
  });

  /* ---------- vocabulary (spaced repetition) ---------- */
  var vocab = load("vocab");

  function vocabLabel(st) {
    if (!st) return "";
    if (st.step >= GAPS.length) return "Mastered ✓";
    return "Learning · next review " + niceDate(st.next);
  }
  function paintCard(card) {
    var st = vocab[card.dataset.word];
    var label = card.querySelector(".vstate");
    if (label) label.textContent = vocabLabel(st);
    card.classList.toggle("is-mastered", !!(st && st.step >= GAPS.length));
  }
  function rate(word, know) {
    var st = vocab[word] || { step: 0, added: todayISO() };
    if (know) {
      st.step = Math.min(st.step + 1, GAPS.length);
      st.next = addDays(todayISO(), GAPS[Math.min(st.step, GAPS.length) - 1]);
    } else {
      st.step = 0;
      st.next = addDays(todayISO(), 1);
    }
    vocab[word] = st;
    save("vocab", vocab);
  }
  $all(".vocab-card").forEach(function (card) {
    paintCard(card);
    $all("[data-act]", card).forEach(function (btn) {
      btn.addEventListener("click", function () {
        rate(card.dataset.word, btn.dataset.act === "know");
        updatePlan();
        $all('.vocab-card[data-word="' + card.dataset.word.replace(/"/g, '\\"') + '"]').forEach(paintCard);
      });
    });
  });

  var vf = document.getElementById("vocab-filter"), vh = document.getElementById("vocab-hide-mastered");
  function filterVocab() {
    var q = (vf && vf.value || "").trim().toLowerCase(), hide = vh && vh.checked;
    $all(".vocab-all .vocab-card").forEach(function (card) {
      var st = vocab[card.dataset.word];
      var show = (!q || card.textContent.toLowerCase().indexOf(q) >= 0) && !(hide && st && st.step >= GAPS.length);
      card.hidden = !show;
    });
  }
  if (vf) vf.addEventListener("input", filterVocab);
  if (vh) vh.addEventListener("change", filterVocab);

  /* ---------- progress page ---------- */
  var stats = document.getElementById("stats");
  if (stats) {
    var ans = Object.keys(answers).map(function (k) { return answers[k]; });
    var ok = ans.filter(function (a) { return a.ok; }).length;
    var words = Object.keys(vocab).map(function (k) { return vocab[k]; });
    var values = {
      streak: streak(),
      days: Object.keys(days).length,
      read: Object.keys(read).length,
      answered: ans.length,
      accuracy: ans.length ? Math.round(100 * ok / ans.length) + "%" : "–",
      learning: words.filter(function (w) { return w.step < GAPS.length; }).length,
      mastered: words.filter(function (w) { return w.step >= GAPS.length; }).length
    };
    $all("[data-stat]", stats).forEach(function (el) { el.textContent = values[el.dataset.stat]; });

    var dueBox = document.getElementById("due-words");
    fetch(BASE + "/vocab.json").then(function (r) { return r.json(); }).then(function (list) {
      var today = todayISO();
      var due = list.filter(function (w) {
        var st = vocab[w.k];
        return st && st.step < GAPS.length && st.next <= today;
      });
      dueBox.innerHTML = "";
      if (!due.length) {
        var p = document.createElement("p");
        p.className = "muted";
        p.textContent = Object.keys(vocab).length
          ? "Nothing due today. Well done!"
          : "Tap “✓ I know it” on any word to start reviewing it.";
        dueBox.appendChild(p);
        return;
      }
      due.forEach(function (w) {
        var row = document.createElement("div");
        row.className = "due-item";
        var a = document.createElement("a");
        a.href = w.u; a.textContent = w.w;
        var m = document.createElement("span");
        m.className = "muted"; m.textContent = w.m;
        row.appendChild(a); row.appendChild(m);
        dueBox.appendChild(row);
      });
    }).catch(function () { dueBox.textContent = "Could not load the word list."; });

    document.getElementById("export-progress").addEventListener("click", function () {
      var data = {};
      KEYS.forEach(function (k) { data[k] = load(k); });
      var blob = new Blob([JSON.stringify(data)], { type: "application/json" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "prep-progress-" + todayISO() + ".json";
      a.click();
    });
    document.getElementById("import-progress").addEventListener("change", function (e) {
      var file = e.target.files[0];
      if (!file) return;
      file.text().then(function (text) {
        var data = JSON.parse(text);
        KEYS.forEach(function (k) { if (data[k] && typeof data[k] === "object") save(k, data[k]); });
        location.reload();
      }).catch(function () { alert("That file could not be read."); });
    });
    document.getElementById("reset-progress").addEventListener("click", function () {
      if (!confirm("Delete all progress saved on this device?")) return;
      KEYS.forEach(function (k) { localStorage.removeItem("dpn." + k); });
      location.reload();
    });
  }

  /* ---------- search ---------- */
  var sq = document.getElementById("search-q");
  if (sq) {
    var results = document.getElementById("search-results"), count = document.getElementById("search-count");
    var index = null;
    var params = new URLSearchParams(location.search);
    sq.value = params.get("q") || "";
    function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
    function highlight(text, terms) {
      var out = esc(text);
      terms.forEach(function (t) {
        if (t.length < 2) return;
        out = out.replace(new RegExp("(" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig"), "<mark>$1</mark>");
      });
      return out;
    }
    function runSearch() {
      if (!index) return;
      var q = sq.value.trim().toLowerCase();
      var terms = q.split(/\s+/).filter(Boolean);
      results.innerHTML = "";
      if (!terms.length) { count.textContent = ""; return; }
      var hits = index.filter(function (it) {
        var hay = (it.t + " " + it.x + " " + it.k).toLowerCase();
        return terms.every(function (t) { return hay.indexOf(t) >= 0; });
      }).slice(0, 100);
      count.textContent = hits.length + (hits.length === 100 ? "+" : "") + " result" + (hits.length === 1 ? "" : "s");
      hits.forEach(function (it) {
        var li = document.createElement("li");
        li.innerHTML = '<a href="' + esc(it.u) + '">' + highlight(it.t, terms) + "</a>" +
          '<div class="r-meta">' + esc(it.k) + " · " + esc(niceDate(it.d)) + "</div>" +
          (it.x ? "<div>" + highlight(it.x.slice(0, 180), terms) + "</div>" : "");
        results.appendChild(li);
      });
    }
    fetch(BASE + "/search.json").then(function (r) { return r.json(); }).then(function (data) {
      index = data; runSearch();
    });
    sq.addEventListener("input", function () {
      history.replaceState(null, "", "?q=" + encodeURIComponent(sq.value));
      runSearch();
    });
  }

  /* ---------- share ---------- */
  $all(".share").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var data = { title: btn.dataset.title, url: location.href.split("#")[0] };
      if (navigator.share) { navigator.share(data).catch(function () {}); return; }
      if (navigator.clipboard) navigator.clipboard.writeText(data.url).then(function () {
        btn.textContent = "Link copied ✓";
        setTimeout(function () { btn.textContent = "Share today's notes"; }, 2000);
      });
    });
  });

  /* ---------- countdown (kept correct between daily builds) ---------- */
  $all(".countdown[data-exam]").forEach(function (box) {
    var left = Math.round((new Date(box.dataset.exam + "T00:00:00") - new Date(todayISO() + "T00:00:00")) / 86400000);
    if (left < 0) { box.hidden = true; return; }
    box.querySelector(".cd-num").textContent = left;
    box.querySelector(".cd-label").textContent = left === 0 ? box.dataset.name + " is today. All the best!"
      : "day" + (left === 1 ? "" : "s") + " to " + box.dataset.name;
  });
  /* ---------- date picker: go to that day, or offer the nearest days with notes ---------- */
  var published = null;
  function withDays(fn) {
    if (published) return fn(published);
    fetch(BASE + "/days.json").then(function (r) { return r.json(); })
      .then(function (list) { published = list.sort(); fn(published); })
      .catch(function () { fn([]); });
  }
  $all(".date-input").forEach(function (input) {
    var msg = input.closest(".date-pick").querySelector(".date-msg");
    input.addEventListener("change", function () {
      var want = input.value;
      if (!want) return;
      withDays(function (list) {
        if (list.indexOf(want) >= 0) { location.href = BASE + "/day/" + want + "/"; return; }
        var before = list.filter(function (d) { return d < want; }).pop();
        var after = list.filter(function (d) { return d > want; })[0];
        msg.innerHTML = "";
        msg.appendChild(document.createTextNode("No notes for " + niceDate(want) + ". "));
        [[before, "← "], [after, ""]].forEach(function (p) {
          if (!p[0]) return;
          var a = document.createElement("a");
          a.href = BASE + "/day/" + p[0] + "/";
          a.textContent = p[1] + niceDate(p[0]) + (p[1] ? "" : " →");
          msg.appendChild(a); msg.appendChild(document.createTextNode(" "));
        });
      });
    });
  });

  /* ---------- keep the current day tab in view on narrow screens ---------- */
  var tabs = document.querySelector(".day-tabs"), cur = tabs && tabs.querySelector("[aria-current]");
  if (cur) tabs.scrollLeft = cur.offsetLeft - (tabs.clientWidth - cur.offsetWidth) / 2;

  updatePlan();
})();
