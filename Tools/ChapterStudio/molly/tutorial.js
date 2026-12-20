/*
 * Molly's tutorial engine for the game tools (Case Studio, XOX Chapter Studio).
 * openspec change molly-gamedev-tutorials, spec tool-tutorial.
 *
 * CANONICAL COPY: C:\DEV\school-info-app\local\gamedev-tutorial\tutorial.js.
 * The copies in the tool repos are written by `npm run gamedev:tutorial-sync`
 * there; edit this one, then sync. Plain script, no imports or exports: it
 * runs as Case Studio's private editor source (a classic script) and is
 * bundled by Chapter Studio's esbuild. Styles live in tutorial.css (the
 * tools' CSP allows no inline <style>; element.style is allowed).
 *
 *   MollyTutorial.start({ script, adapter, tool })
 *
 * adapter (one per tool, talks to that tool's own Firestore):
 *   clip(id)                    -> Promise<{ hash, mime, b64 } | null>
 *   ask({ conversationId, text, block, step }) -> Promise
 *   watch(conversationId, cb)   -> unsubscribe; cb([{ id, role: "member"|"molly", text, at }])
 *   watchStatus(cb)             -> unsubscribe; cb(lastHeartbeatMillis | null)
 *
 * Nothing here writes a tool's own data: the only writes are the adapter's
 * questions and this browser's localStorage progress.
 */
(function (root) {
  "use strict";

  var CHECKPOINT_TEXT = "Anything you need to ask about this so far before we continue?";
  var CHECKPOINT_ID = "checkpoint";
  var OFFLINE_AFTER_MS = 2 * 60 * 1000;
  var MAX_QUESTION = 1000;
  var MAX_STEP_TEXT = 700;
  var ID = /^[a-z0-9][a-z0-9-]{0,47}$/;

  /* ---------- pure parts (tested in school-info-app/local/test) ---------- */

  /** Problems with a script, [] when it is fine. `doc`: also check each target resolves. */
  function validateScript(script, doc) {
    var errors = [];
    if (!script || typeof script !== "object") return ["script is not an object"];
    if (!Number.isInteger(script.version) || script.version < 1) errors.push("version must be a positive integer");
    if (typeof script.tool !== "string" || !script.tool) errors.push("tool is missing");
    var safe = Array.isArray(script.safeClicks) ? script.safeClicks : [];
    if (!Array.isArray(script.blocks) || script.blocks.length === 0) return errors.concat("blocks must be a non-empty list");
    var seen = {};
    script.blocks.forEach(function (b, bi) {
      var where = "block " + (bi + 1);
      if (!b || !ID.test(b.id || "")) errors.push(where + ": bad id");
      else if (seen[b.id]) errors.push(where + ": duplicate id " + b.id);
      else seen[b.id] = true;
      if (typeof b.title !== "string" || !b.title.trim()) errors.push(where + ": title is missing");
      if (!Array.isArray(b.steps) || b.steps.length === 0) return errors.push(where + ": has no steps");
      b.steps.forEach(function (s, si) {
        var w = where + " step " + (si + 1);
        if (!s || !ID.test(s.id || "") || s.id === CHECKPOINT_ID) errors.push(w + ": bad id");
        else if (seen[s.id]) errors.push(w + ": duplicate id " + s.id);
        else seen[s.id] = true;
        if (typeof s.text !== "string" || !s.text.trim()) errors.push(w + ": text is missing");
        else if (s.text.length > MAX_STEP_TEXT) errors.push(w + ": text is over " + MAX_STEP_TEXT + " characters");
        if (typeof s.target !== "string" || !s.target) errors.push(w + ": target is missing");
        if (s.open) {
          if (s.open.click && safe.indexOf(s.open.click) < 0) errors.push(w + ": open.click " + s.open.click + " is not in safeClicks");
          if (!s.open.click && !s.open.details) errors.push(w + ": open needs click or details");
        }
        if (doc && s.target && !find(doc, s.target, s.label)) errors.push(w + ": target " + s.target + (s.label ? ' "' + s.label + '"' : "") + " not found");
      });
    });
    return errors;
  }

  /** The element a step points at: the first match whose trimmed text equals `label`, when given. */
  function find(doc, selector, label) {
    var list;
    try {
      list = doc.querySelectorAll(selector);
    } catch (e) {
      return null;
    }
    for (var i = 0; i < list.length; i++) if (!label || (list[i].textContent || "").trim() === label) return list[i];
    return null;
  }

  /** SHA-256 of the text, first 16 hex: the narration build's hashOf. */
  function textHash(text) {
    var bytes = new TextEncoder().encode(text);
    return root.crypto.subtle.digest("SHA-256", bytes).then(function (buf) {
      return Array.prototype.map.call(new Uint8Array(buf), function (x) {
        return ("0" + x.toString(16)).slice(-2);
      }).join("").slice(0, 16);
    });
  }

  /** Which position to open at, from saved progress: { block, resumable }. */
  function startPosition(script, saved) {
    var done = saved && Number.isInteger(saved.doneBlocks) ? saved.doneBlocks : 0;
    if (done <= 0 || done >= script.blocks.length) return { block: 0, resumable: false };
    return { block: done, resumable: true };
  }

  /** The position after `pos` ({ block, step, phase: "step"|"checkpoint"|"done" }). */
  function nextPosition(script, pos) {
    if (pos.phase === "step") {
      if (pos.step + 1 < script.blocks[pos.block].steps.length) return { block: pos.block, step: pos.step + 1, phase: "step" };
      return { block: pos.block, step: pos.step, phase: "checkpoint" };
    }
    if (pos.phase === "checkpoint") {
      if (pos.block + 1 < script.blocks.length) return { block: pos.block + 1, step: 0, phase: "step" };
      return { block: pos.block, step: pos.step, phase: "done" };
    }
    return pos;
  }

  /** The position before `pos`; the first step stays put. */
  function previousPosition(script, pos) {
    if (pos.phase === "checkpoint") return { block: pos.block, step: script.blocks[pos.block].steps.length - 1, phase: "step" };
    if (pos.phase === "step" && pos.step > 0) return { block: pos.block, step: pos.step - 1, phase: "step" };
    if (pos.phase === "step" && pos.block > 0) return { block: pos.block - 1, step: 0, phase: "checkpoint" };
    return pos;
  }

  var isOffline = function (heartbeat, now) {
    return !heartbeat || now - heartbeat > OFFLINE_AFTER_MS;
  };

  var newConversationId = function () {
    return "h-" + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  };

  /* ---------- the page ---------- */

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function btn(label, cls, action) {
    var b = el("button", cls, label);
    b.type = "button";
    b.onclick = action;
    return b;
  }
  var visible = function (e) {
    return e && e.getClientRects().length > 0 && !e.closest("[hidden]");
  };

  var running = null;

  function start(options) {
    if (running) running.stop();
    var script = options.script;
    var adapter = options.adapter;
    var errors = validateScript(script);
    if (errors.length) {
      console.warn("tutorial script invalid", errors.length);
      return null;
    }
    var key = "molly.tutorial." + script.tool;
    var load = function () {
      try {
        return JSON.parse(localStorage.getItem(key) || "{}");
      } catch (e) {
        return {};
      }
    };
    var save = function (patch) {
      try {
        var cur = load();
        for (var k in patch) cur[k] = patch[k];
        localStorage.setItem(key, JSON.stringify(cur));
      } catch (e) {
        /* storage blocked: progress lasts until the tab closes */
      }
    };

    var spot = el("div", "mt-spot");
    var panel = el("div", "mt-panel");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", "Tutorial with Molly");
    document.body.append(spot, panel);
    var audio = new Audio();
    var audioUrl = null;
    var conversationId = newConversationId();
    var unwatch = null;
    var unstatus = null;
    var heartbeat = null;
    var statusTimer = null;
    var target = null;
    var pos = null;
    var chatState = { messages: [], pending: 0 };

    function stopAudio() {
      audio.pause();
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      audioUrl = null;
    }

    function play(id, text) {
      stopAudio();
      if (load().muted) return;
      var want = id;
      Promise.all([adapter.clip(id), textHash(text)]).then(function (r) {
        var clip = r[0];
        if (!running || want !== currentClipId()) return;
        if (!clip || clip.hash !== r[1]) return; // missing or out of date: text only
        var bin = atob(clip.b64);
        var bytes = new Uint8Array(bin.length);
        for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        audioUrl = URL.createObjectURL(new Blob([bytes], { type: clip.mime || "audio/mpeg" }));
        audio.src = audioUrl;
        audio.play().catch(function () {});
      }).catch(function () {});
    }
    function currentClipId() {
      if (!pos) return null;
      return pos.phase === "checkpoint" ? CHECKPOINT_ID : pos.phase === "step" ? script.blocks[pos.block].steps[pos.step].id : null;
    }

    function place() {
      if (!target || !visible(target)) {
        spot.hidden = true;
        return;
      }
      var r = target.getBoundingClientRect();
      // Keep the panel off the thing it explains: a target on the right sends it left.
      if (root.innerWidth > 640) panel.classList.toggle("mt-left", r.left + r.width / 2 > root.innerWidth / 2);
      spot.hidden = false;
      spot.style.top = r.top - 6 + "px";
      spot.style.left = r.left - 6 + "px";
      spot.style.width = r.width + 12 + "px";
      spot.style.height = r.height + 12 + "px";
    }

    function aim(step) {
      target = find(document, step.target, step.label);
      if (!visible(target) && step.open) {
        if (step.open.details) {
          var d = find(document, step.open.details);
          if (d && d.tagName === "DETAILS") d.open = true;
        } else if (step.open.click) {
          var c = find(document, step.open.click, step.open.label);
          if (c) c.click();
        }
        target = find(document, step.target, step.label);
      }
      if (visible(target)) target.scrollIntoView({ block: "center", behavior: "smooth" });
      else {
        console.info("tutorial target not shown", step.id);
        target = null;
      }
      place();
      setTimeout(place, 350); // after the smooth scroll
    }

    function header(title, sub) {
      var h = el("div", "mt-head");
      h.append(el("div", "mt-eyebrow", sub), el("h2", "mt-title", title));
      var mute = btn(load().muted ? "Sound off" : "Sound on", "mt-mute", function () {
        var m = !load().muted;
        save({ muted: m });
        mute.textContent = m ? "Sound off" : "Sound on";
        mute.setAttribute("aria-pressed", String(m));
        if (m) stopAudio();
        else if (pos && pos.phase !== "done") play(currentClipId(), pos.phase === "checkpoint" ? CHECKPOINT_TEXT : script.blocks[pos.block].steps[pos.step].text);
      });
      mute.setAttribute("aria-pressed", String(Boolean(load().muted)));
      h.append(mute, btn("×", "mt-close", api.stop));
      h.lastChild.setAttribute("aria-label", "Close the tutorial");
      return h;
    }

    function renderOffer(block) {
      target = null;
      place();
      panel.replaceChildren(header("Welcome back", "Tutorial"), el("p", "mt-text", "You finished " + block + " of " + script.blocks.length + " parts last time."));
      var nav = el("div", "mt-nav");
      nav.append(
        btn("Start over", "", function () {
          save({ doneBlocks: 0 });
          go({ block: 0, step: 0, phase: "step" });
        }),
        btn("Resume at block " + (block + 1), "mt-primary", function () {
          go({ block: block, step: 0, phase: "step" });
        }),
      );
      panel.append(nav);
    }

    function renderStep() {
      var b = script.blocks[pos.block];
      var s = b.steps[pos.step];
      aim(s);
      panel.replaceChildren(header(b.title, "Part " + (pos.block + 1) + " of " + script.blocks.length + " · step " + (pos.step + 1) + " of " + b.steps.length), el("p", "mt-text", s.text));
      var nav = el("div", "mt-nav");
      var back = btn("Back", "", function () {
        go(previousPosition(script, pos));
      });
      back.disabled = pos.block === 0 && pos.step === 0;
      nav.append(back, btn("Next", "mt-primary", function () {
        go(nextPosition(script, pos));
      }));
      panel.append(nav);
      play(s.id, s.text);
    }

    function renderChat(box) {
      var list = box.querySelector(".mt-messages");
      list.replaceChildren();
      chatState.messages.forEach(function (m) {
        var row = el("div", "mt-msg mt-" + m.role);
        row.append(el("b", "", m.role === "molly" ? "Molly" : "You"), el("span", "", m.text));
        list.append(row);
      });
      var waiting = chatState.messages.filter(function (m) {
        return m.role === "member";
      }).length > chatState.messages.filter(function (m) {
        return m.role === "molly";
      }).length;
      if (waiting) list.append(el("div", "mt-msg mt-wait", "Molly is thinking…"));
      list.scrollTop = list.scrollHeight;
      box.querySelector(".mt-offline").hidden = !isOffline(heartbeat, Date.now());
    }

    function renderCheckpoint() {
      var b = script.blocks[pos.block];
      target = null;
      place();
      save({ doneBlocks: Math.max(load().doneBlocks || 0, pos.block + 1) });
      panel.replaceChildren(header(b.title, "Part " + (pos.block + 1) + " of " + script.blocks.length + " · questions"), el("p", "mt-text", CHECKPOINT_TEXT));
      var box = el("div", "mt-chat");
      var offline = el("p", "mt-offline", "Molly is offline right now, your question will wait for her.");
      var list = el("div", "mt-messages");
      list.setAttribute("aria-live", "polite");
      var form = el("form", "mt-ask");
      var input = el("textarea");
      input.maxLength = MAX_QUESTION;
      input.rows = 2;
      input.placeholder = "Ask Molly about this part…";
      input.setAttribute("aria-label", "Your question for Molly");
      var send = el("button", "", "Send");
      send.type = "submit";
      form.append(input, send);
      form.onsubmit = function (e) {
        e.preventDefault();
        var text = input.value.trim().slice(0, MAX_QUESTION);
        if (!text) return;
        send.disabled = true;
        adapter.ask({ conversationId: conversationId, text: text, block: b.id, step: b.steps[b.steps.length - 1].id }).then(function () {
          input.value = "";
        }, function () {
          offline.hidden = false;
          offline.textContent = "That didn't send. Check your connection and try again.";
        }).then(function () {
          send.disabled = false;
        });
      };
      input.onkeydown = function (e) {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          form.requestSubmit();
        }
      };
      box.append(offline, list, form);
      var nav = el("div", "mt-nav");
      nav.append(btn("Back", "", function () {
        go(previousPosition(script, pos));
      }), btn(pos.block + 1 < script.blocks.length ? "Continue" : "Finish", "mt-primary", function () {
        go(nextPosition(script, pos));
      }));
      panel.append(box, nav);
      if (!unwatch) unwatch = adapter.watch(conversationId, function (messages) {
        chatState.messages = messages.slice().sort(function (a, x) {
          return a.at - x.at;
        });
        var live = panel.querySelector(".mt-chat");
        if (live) renderChat(live);
      });
      renderChat(box);
      play(CHECKPOINT_ID, CHECKPOINT_TEXT);
    }

    function renderDone() {
      target = null;
      place();
      stopAudio();
      save({ doneBlocks: 0 });
      panel.replaceChildren(header("All done", "Tutorial"), el("p", "mt-text", "That's the whole tour. The tool is all yours, and you can start the tutorial again any time."));
      var nav = el("div", "mt-nav");
      nav.append(btn("Close", "mt-primary", api.stop));
      panel.append(nav);
    }

    function go(next) {
      pos = next;
      panel.classList.add("mt-open");
      panel.classList.toggle("mt-chatting", pos.phase === "checkpoint");
      if (pos.phase === "step") renderStep();
      else if (pos.phase === "checkpoint") renderCheckpoint();
      else renderDone();
    }

    function onKey(e) {
      if (e.key === "Escape") api.stop();
    }
    function onMove() {
      place();
    }

    var api = {
      stop: function () {
        if (running !== api) return;
        running = null;
        stopAudio();
        if (unwatch) unwatch();
        if (unstatus) unstatus();
        clearInterval(statusTimer);
        document.removeEventListener("keydown", onKey, true);
        root.removeEventListener("resize", onMove);
        root.removeEventListener("scroll", onMove, true);
        spot.remove();
        panel.remove();
      },
      position: function () {
        return pos;
      },
    };
    running = api;
    document.addEventListener("keydown", onKey, true);
    root.addEventListener("resize", onMove);
    root.addEventListener("scroll", onMove, true);
    unstatus = adapter.watchStatus(function (at) {
      heartbeat = at;
      var live = panel.querySelector(".mt-chat");
      if (live) renderChat(live);
    });
    statusTimer = setInterval(function () {
      var live = panel.querySelector(".mt-chat");
      if (live) renderChat(live);
    }, 30000);

    var first = startPosition(script, load());
    if (first.resumable) {
      panel.classList.add("mt-open");
      renderOffer(first.block);
    } else go({ block: 0, step: 0, phase: "step" });
    return api;
  }

  root.MollyTutorial = {
    CHECKPOINT_TEXT: CHECKPOINT_TEXT,
    CHECKPOINT_ID: CHECKPOINT_ID,
    MAX_QUESTION: MAX_QUESTION,
    validateScript: validateScript,
    find: find,
    textHash: textHash,
    startPosition: startPosition,
    nextPosition: nextPosition,
    previousPosition: previousPosition,
    isOffline: isOffline,
    start: start,
    /** Close a running tutorial (a tool calls this when access is revoked or the user signs out). */
    stop: function () {
      if (running) running.stop();
    },
  };
})(typeof window !== "undefined" ? window : globalThis);
