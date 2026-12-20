const $ = (id) => document.getElementById(id),
  node = (tag, content) => {
    let e = document.createElement(tag);
    e.textContent = content;
    return e;
  };
let boot,
  doc,
  district,
  kind,
  version = 0,
  token = "",
  screen = "editor",
  revision = 0,
  familySeq = 0,
  ready = false;
const modes = {
  withdrawn: "Withdraw school timetable",
  pending: "9–12 · Ask school",
  online: "9–12 · Online",
  campus: "9–12 · Campus window",
  fallback: "9–12 · Offline fallback",
};
const names = { Budaun: "बदायूँ", "Kanpur Nagar": "कानपुर नगर" };
const evidence = {
  overlap:
    "Two archived orders cover this date. Resolve the overlap before sharing.",
  holiday: "Clause 1 grants this class a holiday on this date.",
  outside:
    "The order does not cover this date. Ask the school. No opening or closure is implied.",
  district: "The draft names a different district. Select the right order.",
  exception:
    "The opening paragraph keeps council schools under a separate provision. Ask the school.",
  hours:
    "Clause 2 restricts teaching to the 10 AM–3 PM window. It does not grant this class a holiday.",
  choice:
    "Clause 2 allows online classes or on-site teaching within 10 AM–3 PM. Check the school timetable.",
  prefer:
    "Clause 2 prefers online teaching where possible. Otherwise 10 AM–3 PM, unless another holiday applies.",
};
const val = (id) => $(id).value,
  date = (d) => new Date(d + "T12:00:00Z"),
  format = (d, lg = "en-IN") =>
    date(d).toLocaleDateString(lg, {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
const school = () => val("type");
function warn(s = "") {
  $("error").textContent = s;
  $("error").hidden = !s;
}
async function api(path, data, review = false) {
  const opts = data
    ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      }
    : {};
  if (review && token) opts.headers.Authorization = "Bearer " + token;
  const res = await fetch("/api/" + path, {
    ...opts,
    signal: AbortSignal.timeout(path === "extract" ? 30000 : 8000),
  });
  if (path === "voice" && res.ok) return res.blob();
  const reply = await res.json();
  if (!res.ok && !reply.decision)
    throw Error(reply.error || reply.message || "Request failed. Try again.");
  return reply;
}
function modal(name, html) {
  $("heading").textContent = name;
  $("warning").textContent = "";
  $("detail").innerHTML = html;
  $("modal").showModal();
}
$("close").onclick = () => $("modal").close();
function draft() {
  return {
    id: doc.id,
    school: school(),
    district,
    low: +val("low"),
    high: +val("high"),
    start: val("start"),
    end: val("end"),
    kind,
  };
}
function setDraft(d) {
  district = d.district;
  kind = d.kind;
  for (const key of ["low", "high", "start", "end"]) $(key).value = d[key];
  return check();
}
function defaults(fix) {
  const days = doc.dates;
  return setDraft({
    district: doc.district,
    kind: fix && days.length === 2 ? "pair" : "range",
    start: days[0],
    end: days.at(-1),
    low: 1,
    high: fix ? 8 : 12,
  });
}
function highlight(g, d, status, el) {
  $("matrix").querySelector(".selected")?.classList.remove("selected");
  el.classList.add("selected");
  $("evidence").replaceChildren(
    node("b", "Class " + g + "  /  " + format(d)),
    node("p", evidence[status]),
  );
  if (["overlap", "district"].includes(status)) return;
  const part = status === "outside" ? "holiday" : status;
  const quote = node("q", doc.evidence[part] || doc.evidence.senior);
  quote.lang = "hi";
  const pdf = node("a", " View page 1 ↗");
  pdf.href = doc.url + "#page=1";
  pdf.target = "_blank";
  pdf.rel = "noopener noreferrer";
  $("evidence").append(quote, pdf);
}
function drawMatrix(p, r) {
  $("stamp").className = "badge" + (r.exact ? " good" : "");
  $("stamp").textContent = r.exact
    ? "Matches order"
    : r.unsupported
      ? "Revise draft"
      : "Partial match";
  $("stat").replaceChildren(
    node("strong", r.unsupported + " of " + r.total),
    " claims unsupported",
  );
  $("summary").textContent =
    r.supported +
    " supported  ·  " +
    (r.exact
      ? "Ready for human review"
      : r.unsupported
        ? "Select a cell to inspect its evidence"
        : "Include the full holiday scope to publish");
  const grid = $("matrix");
  grid.replaceChildren();
  grid.style.gridTemplateColumns =
    "42px repeat(" + r.days.length + ",minmax(55px,1fr))";
  grid.append(
    node("b", "Class"),
    ...r.days.map((d) => node("b", format(d).split(" ").slice(0, 2).join(" "))),
  );
  let first, fail;
  r.cells.forEach((row, i) => {
    let g = p.low + i;
    grid.append(node("b", g));
    row.forEach((s, j) => {
      const type =
        s === "holiday"
          ? "ok"
          : ["choice", "hours", "prefer"].includes(s)
            ? "ask"
            : "none";
      let b = node("button", { ok: "✓", ask: "◇", none: "–" }[type]);
      b.className = type;
      b.setAttribute(
        "aria-label",
        "Class " + g + ", " + r.days[j] + ". " + evidence[s],
      );
      b.onclick = () => highlight(g, r.days[j], s, b);
      grid.append(b);
      first ??= b;
      if (type !== "ok") fail ??= b;
    });
  });
  (fail || first).click();
}
async function check() {
  const id = ++revision;
  warn();
  $("verified").checked = false;
  $("decision").hidden = true;
  $("publish").disabled = true;
  $("corrected").disabled = true;
  document
    .querySelectorAll("[data-kind]")
    .forEach((b) => b.classList.toggle("active", b.dataset.kind === kind));
  const p = draft();
  $("district").textContent = district;
  try {
    if (!p.start || !p.end) throw Error("Choose both dates.");
    const period = (lg) =>
      format(p.start, lg) +
      (p.start === p.end
        ? ""
        : (kind === "range"
            ? lg === "hi-IN"
              ? " से "
              : " through "
            : lg === "hi-IN"
              ? " और "
              : " and ") + format(p.end, lg));
    $("hindi").textContent =
      names[district] +
      " में कक्षा " +
      p.low +
      " से " +
      p.high +
      " तक " +
      period("hi-IN") +
      " " +
      (kind === "range" && p.start !== p.end ? "तक" : "को") +
      " छुट्टी।";
    $("english").textContent =
      "Classes " + p.low + "–" + p.high + " closed " + period("en-IN") + ".";
    const r = await api("check", p);
    if (id !== revision) return;
    drawMatrix(p, r);
    $("corrected").disabled = !!r.cells
      .flat()
      .some((code) => ["exception", "overlap", "district"].includes(code));
    $("publish").disabled = false;
  } catch (e) {
    if (id === revision) {
      warn(e.message);
      for (const i of ["stamp", "stat", "summary", "matrix", "evidence"])
        $(i).replaceChildren();
    }
  }
}
function query(g) {
  return { id: doc.id, day: val("day"), school: school(), grade: g };
}
async function selectOrder() {
  const seq = ++familySeq;
  doc = boot.orders.find((d) => d.id === val("doc"));
  $("pdf").href = doc.url;
  $("day").value = doc.dates[0];
  $("mode").replaceChildren(
    ...boot.modes[doc.senior].map((m) => new Option(modes[m], m)),
  );
  version = -1;
  $("version").textContent = "Reading…";
  $("deskState").textContent = "Checking current revision…";
  $("queue").replaceChildren();
  queue(seq);
  await defaults(false);
  const { notice } = await api("family", query(6));
  if (seq !== familySeq) return;
  version = notice.version;
  updateDesk(notice);
  $("version").textContent = "Revision " + version;
  if (boot.modes[doc.senior].includes(notice.mode))
    $("mode").value = notice.mode;
  if (screen === "family") await family();
}
function show(screenName) {
  stopFamilySpeech();
  screen = screenName;
  let f = screen === "family";
  $("desk").hidden = $("editor").hidden = $("review").hidden = f;
  $("family").hidden = !f;
  $("title").textContent = f
    ? "One home, two timetables."
    : "Check before you share.";
  $("subtitle").textContent = f
    ? "See which clause applies to each child in this archived order."
    : "Compare a holiday message with a district order, class by class.";
  $("schoolTab").classList.toggle("active", !f);
  $("familyTab").classList.toggle("active", f);
  warn();
  if (f) family();
  else {
    familySeq++;
    history.replaceState(null, "", location.pathname);
    selectOrder().catch((e) => warn(e.message));
  }
}
function shareURL() {
  const url = new URL(location.href);
  url.hash = new URLSearchParams({
    order: doc.id,
    day: val("day"),
    type: school(),
    a: val("child1"),
    b: val("child2"),
  });
  return url.href;
}
let speechEpoch = 0,
  familyAudio,
  familyAudioURL;
function stopFamilySpeech() {
  speechEpoch++;
  window.speechSynthesis?.cancel();
  familyAudio?.pause();
  if (familyAudioURL) URL.revokeObjectURL(familyAudioURL);
  familyAudioURL = null;
}
async function listen(p, info, button) {
  stopFamilySpeech();
  const epoch = speechEpoch;
  button.disabled = true;
  try {
    if (boot.polly) {
      const blob = await api("voice", p);
      if (epoch !== speechEpoch || !button.isConnected || screen !== "family")
        return;
      familyAudioURL = URL.createObjectURL(blob);
      familyAudio = new Audio(familyAudioURL);
      familyAudio.onended = () => {
        if (epoch === speechEpoch) stopFamilySpeech();
      };
      await familyAudio.play();
    } else {
      const voices = window.speechSynthesis?.getVoices() || [],
        voice = voices.find((v) => v.lang.startsWith("hi"));
      if (!voice)
        throw Error(
          "This device has no Hindi speech voice. The written Hindi answer is shown.",
        );
      const u = new SpeechSynthesisUtterance(info.hi);
      u.lang = "hi-IN";
      u.voice = voice;
      speechSynthesis.cancel();
      speechSynthesis.speak(u);
    }
  } catch (e) {
    if (epoch === speechEpoch) {
      stopFamilySpeech();
      warn(e.message);
    }
  } finally {
    button.disabled = false;
  }
}
let lastSeen = "",
  familyInFlight = 0;
async function family(poll = false) {
  if (poll && familyInFlight) return;
  let seq = ++familySeq;
  familyInFlight = seq;
  const queries = [query(+val("child1")), query(+val("child2"))];
  if (!poll) {
    stopFamilySpeech();
    $("cards").replaceChildren();
    $("history").replaceChildren();
    $("familyStatus").textContent = "Checking the latest revision…";
    history.replaceState(null, "", shareURL());
    lastSeen = "";
  }
  try {
    const { notice, children } = await api("household", {
      ...queries[0],
      grades: queries.map((q) => q.grade),
      sha256: doc.sha256,
    });
    if (seq !== familySeq || screen !== "family") return;
    const stamp = JSON.stringify([
      doc.id,
      notice.version,
      notice.invalidated,
      notice.mode,
    ]);
    if (poll && stamp === lastSeen) return;
    stopFamilySpeech();
    $("cards").replaceChildren();
    children.forEach((info, i) => {
      const box = node("article", "");
      box.className = "child";
      const heading = node(
        "div",
        "Class " + info.grade + " · " + format(info.day),
      );
      heading.className = "eyebrow";
      const h = node("p", info.hi.split("। ").slice(1).join("। "));
      h.lang = "hi";
      const en = node("p", info.en.split("Class " + info.grade + ". ")[1]);
      en.className = "minor";
      const read = node(
        "button",
        boot.polly ? "Listen · Amazon Polly" : "Listen in Hindi",
      );
      read.onclick = () =>
        listen(
          { ...queries[i], version: notice.version, sha256: doc.sha256 },
          info,
          read,
        );
      const tag = node(
        "h3",
        info.code === "holiday"
          ? "Holiday confirmed"
          : ["outside", "exception", "overlap"].includes(info.code)
            ? "Separate confirmation needed"
            : info.code === "online"
              ? "Online · demo schedule"
              : info.code === "campus" || info.code === "fallback"
                ? "On campus · demo schedule"
                : "Check the timetable",
      );
      box.append(heading, tag, h, en, read);
      $("cards").append(box);
    });
    $("familyStatus").textContent =
      (lastSeen && lastSeen !== stamp ? "Updated automatically · " : "") +
      (notice.invalidated
        ? "Source changed. Awaiting review."
        : notice.version
          ? (notice.mode === "withdrawn"
              ? "Timetable withdrawn · Revision "
              : "Demo school revision ") + notice.version
          : "District order only · No school decision yet") +
      " · Historical replay";
    $("history").replaceChildren(
      ...notice.history.map((r) =>
        node(
          "p",
          "Revision " +
            r.version +
            " · " +
            modes[r.mode] +
            " · " +
            new Date(r.time).toLocaleString(),
        ),
      ),
    );
    lastSeen = stamp;
    warn();
  } catch (e) {
    if (seq === familySeq) {
      lastSeen = "";
      stopFamilySpeech();
      $("cards").replaceChildren();
      $("history").replaceChildren();
      $("familyStatus").textContent =
        "Could not confirm the current revision. Retrying…";
      warn(e.message);
    }
  } finally {
    if (familyInFlight === seq) familyInFlight = 0;
  }
}
let attempt;
$("publish").onclick = async () => {
  const id = revision,
    button = $("publish");
  button.disabled = true;
  warn();
  try {
    if (!boot.local && !token)
      throw Error("Sign in as a school reviewer first.");
    if (
      val("mode") === "withdrawn" &&
      !confirm(
        "Withdraw the school timetable? The original district order remains visible.",
      )
    )
      return;
    if (version < 0) throw Error("Reload to read the latest revision.");
    const fields = {
      ...draft(),
      mode: val("mode"),
      demoRole: val("role"),
      reviewed: $("verified").checked,
      sha256: doc.sha256,
      version,
    };
    const signature = JSON.stringify(fields);
    if (attempt?.signature !== signature)
      attempt = { signature, requestId: crypto.randomUUID() };
    const r = await api(
      "review",
      { ...fields, requestId: attempt.requestId },
      true,
    );
    attempt = undefined;
    if (id !== revision) return;
    const area = $("decision");
    area.hidden = false;
    area.className = "";
    if (r.notice) {
      version = r.notice.version;
      updateDesk(r.notice);
      queue(familySeq);
      $("version").textContent = "Revision " + version;
      $("verified").checked = false;
      area.className = "success";
      area.textContent =
        (r.notice.mode === "withdrawn"
          ? "Timetable withdrawn · Revision "
          : "Cedar allowed publication · Revision ") +
        version +
        " saved to " +
        boot.storage +
        ". ";
      let b = node("button", "Open family view →");
      b.onclick = () => show("family");
      area.append(b);
    } else {
      const c = r.checks;
      const reason =
        !c || !c.current
          ? "Stale revision. Reload the order and recheck it."
          : !c.exactScope
            ? "Match the full holiday scope first."
            : !c.reviewed
              ? "Check the PDF and confirm review."
              : !c.modePermitted
                ? "Choose a permitted senior timetable."
                : "Only a reviewer from this district may publish.";
      area.textContent =
        (c ? "Cedar denied publication" : "Write conflict") + " · " + reason;
    }
    area.scrollIntoView({ block: "nearest" });
  } catch (e) {
    warn(e.message);
    $("error").scrollIntoView({ block: "nearest" });
  } finally {
    if (id === revision) button.disabled = false;
  }
};
$("import").onclick = () => {
  modal(
    "Check a forward",
    '<p>Use a public notice without personal data. Files are read for this request only. Compare the extracted fields before approval.</p><input id="file" type="file" accept=".pdf,.jpg,.jpeg,.png"><p id="origin" class="minor"></p><div class="compare"><div><img hidden id="preview" alt="Uploaded public notice"><textarea id="text" maxlength="6000" aria-label="Holiday message"></textarea></div><div id="fields" aria-live="polite">Inspect a public notice to see its dates, district, times and class ranges with the original words.</div></div><p class="minor">Ambiguous or incomplete notices require manual review. Only a supported single January statement can fill a draft.</p><button id="inspect">Inspect fields</button> <button class="primary" id="parse">Compare this message</button>',
  );
  $("text").value = "बदायूँ कक्षा 1 से 12 तक 24 से 27 जनवरी 2024 तक छुट्टी।";
  $("origin").textContent = boot.local
    ? "Local OCR · one page · 2.5 MB limit"
    : boot.bedrock
      ? "Reviewer only · unmatched files go to Amazon Bedrock"
      : "Reviewer only · exact PDF matching";
  if (boot.textract) {
    const label = node(
      "label",
      "Use Amazon Textract for a public English notice (one page).",
    );
    const tick = node("input", "");
    tick.type = "checkbox";
    tick.id = "textract";
    label.prepend(tick);
    $("file").before(label);
  }
  let uncertain = false,
    clipped = false,
    epoch = 0,
    previewUrl;
  const input = $("text"),
    fields = $("fields"),
    preview = $("preview"),
    run = $("inspect");
  $("modal").onclose = () => {
    ++epoch;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
  };
  input.oninput = () => {
    epoch++;
    fields.replaceChildren();
    $("warning").textContent = "";
    $("parse").disabled = !input.value.trim();
  };
  async function inspect() {
    const ticket = ++epoch;
    const result = await api("inspect", {
      id: doc.id,
      text: input.value,
      truncated: clipped,
      uncertain,
    });
    if (ticket !== epoch || input !== $("text")) return;
    fields.replaceChildren(node("strong", "Unverified · compare with the PDF"));
    const labels = {
      year_mismatch: "Different year. An old order cannot confirm a new date.",
      district_mismatch: "District differs from the selected order.",
      check_dates: "Check dates against the order. Some are outside its scope.",
      manual_review: "Enter the facts manually after reading the original.",
      uncertain_ocr:
        "Handwriting or low-confidence reading. Use manual review.",
      incomplete_text: "Incomplete transcription. Use the original document.",
      exception_or_correction:
        "Possible exception or correction. Read the entire notice.",
    };
    for (const code of result.flags)
      fields.append(node("p", labels[code] || code.replaceAll("_", " ")));
    for (const f of result.fields) {
      const b = node("button", f.field + " · " + f.value);
      b.append(node("q", f.quote));
      b.onclick = () => {
        const chars = Array.from(input.value);
        input.focus();
        input.setSelectionRange(
          chars.slice(0, f.start).join("").length,
          chars.slice(0, f.end).join("").length,
        );
      };
      fields.append(b);
    }
    return result;
  }
  run.onclick = () =>
    inspect().catch((e) => ($("warning").textContent = e.message));
  $("parse").onclick = async () => {
    try {
      const result = await inspect();
      if (!result?.candidate) {
        $("warning").textContent =
          "No draft applied. Review flagged fields first.";
        return;
      }
      $("modal").close();
      await setDraft(result.candidate);
    } catch (e) {
      $("warning").textContent = e.message;
    }
  };
  $("file").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const box = $("text"),
      origin = $("origin"),
      button = $("parse"),
      msg = $("warning");
    ++epoch;
    clipped = uncertain = false;
    fields.replaceChildren();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    preview.hidden = true;
    button.disabled = run.disabled = input.disabled = true;
    e.target.disabled = true;
    $("matchOrder")?.remove();
    box.value = "";
    origin.textContent = "Reading file…";
    msg.textContent = "";
    try {
      if (file.size > 2500000)
        throw Error("Choose a file smaller than 2.5 MB.");
      if (["image/jpeg", "image/png"].includes(file.type)) {
        previewUrl = URL.createObjectURL(file);
        preview.src = previewUrl;
        preview.hidden = false;
      }
      const raw = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(",")[1]);
        reader.onerror = reject;
        reader.readAsDataURL(file);
      });
      const r = await api(
        "extract",
        { file: raw, reader: $("textract")?.checked ? "textract" : "default" },
        true,
      );
      if (input !== $("text") || !$("modal").open) return;
      if (r.match) {
        origin.textContent =
          "Exact SHA-256 match to an archived PDF. The draft still needs review.";
        let btn = node("button", "Open matching order");
        btn.id = "matchOrder";
        btn.onclick = () => {
          $("doc").value = r.match;
          $("modal").close();
          selectOrder();
        };
        origin.after(btn);
      } else {
        box.value = r.text;
        clipped = r.truncated;
        uncertain = r.uncertain;
        await inspect();
        origin.textContent =
          r.origin + " · Unverified text. Correct any reading errors.";
      }
    } catch (e) {
      origin.textContent = "";
      msg.textContent = e.message;
    } finally {
      e.target.disabled = run.disabled = input.disabled = false;
      button.disabled = !box.value.trim();
    }
  };
};
$("login").onclick = () => {
  if (token) {
    token = "";
    $("login").textContent = "Staff login";
    return;
  }
  modal(
    "Staff sign in",
    '<p>Use the demo school Cognito account. Credentials go directly to Cognito.</p><label>Username<input id="user" autocomplete="username"></label><label>Password<input id="pass" type="password" autocomplete="current-password"></label><button class="primary" id="signin">Sign in</button>',
  );
  $("signin").onclick = async () => {
    try {
      const res = await fetch(
        "https://cognito-idp." + boot.region + ".amazonaws.com/",
        {
          method: "POST",
          headers: {
            "X-Amz-Target": "AWSCognitoIdentityProviderService.InitiateAuth",
            "Content-Type": "application/x-amz-json-1.1",
          },
          body: JSON.stringify({
            AuthFlow: "USER_PASSWORD_AUTH",
            ClientId: boot.client,
            AuthParameters: { USERNAME: val("user"), PASSWORD: val("pass") },
          }),
        },
      );
      const r = await res.json();
      if (!r.AuthenticationResult?.IdToken)
        throw Error("Sign-in incomplete. Check the staff account or password.");
      token = r.AuthenticationResult.IdToken;
      $("modal").close();
      $("login").textContent = "Sign out";
    } catch (e) {
      $("warning").textContent = e.message;
    } finally {
      $("pass").value = "";
    }
  };
};
$("modal").onclose = () => {
  $("detail").replaceChildren();
};
$("tech").onclick = () => {
  modal(
    "Evidence and permissions",
    '<p>Four historical district orders were reviewed by hand. Each claim is tested against one order. Missing dates never imply that school is open.</p><p id="stack"></p><p class="minor">Original PDF · SHA-256</p><pre id="hash"></pre><h3>Live Cedar policy</h3><pre id="rules"></pre>',
  );
  $("hash").textContent = doc.sha256;
  $("rules").textContent = boot.policy;
  $("stack").textContent =
    "AWS Cedar authorizes school decisions. " +
    boot.storage +
    " stores revisions. " +
    (boot.local
      ? "Demo roles are simulated on this computer."
      : "Cognito verifies reviewer identities.");
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(shareURL());
    $("copy").textContent = "Copied";
    setTimeout(() => ($("copy").textContent = "Copy family link"), 1800);
  } catch {
    modal("Family link", '<textarea id="url" readonly></textarea>');
    $("url").value = shareURL();
  }
};
async function init() {
  boot = await api("boot");
  const h = new URLSearchParams(location.hash.slice(1));
  $("role").hidden = !boot.local;
  $("login").hidden = boot.local;
  $("system").textContent =
    "AWS Cedar  ·  " +
    boot.storage +
    "  ·  " +
    (boot.local ? "Local demo roles" : "AWS Lambda");
  for (const d of boot.orders)
    $("doc").add(new Option(d.district + " · " + format(d.issued), d.id));
  for (const field of ["low", "high", "child1", "child2"])
    for (let i = 1; i <= 12; i++) $(field).add(new Option("Class " + i, i));
  $("child1").value = "6";
  $("child2").value = "10";
  for (const [key, field] of [
    ["a", "child1"],
    ["b", "child2"],
    ["order", "doc"],
    ["type", "type"],
  ])
    if ([...$(field).options].some((o) => o.value === h.get(key)))
      $(field).value = h.get(key);
  await selectOrder();
  ready = true;
  if (h.has("order")) {
    if (/^\d{4}-\d{2}-\d{2}$/.test(h.get("day"))) $("day").value = h.get("day");
    show("family");
  }
}
$("doc").onchange = () => selectOrder().catch((e) => warn(e.message));
$("type").onchange = () => selectOrder().catch((e) => warn(e.message));
for (const key of ["low", "high", "start", "end", "mode", "role"])
  $(key).onchange = () => check();
for (const key of ["day", "child1", "child2"]) $(key).onchange = () => family();
document.querySelectorAll("[data-kind]").forEach(
  (b) =>
    (b.onclick = () => {
      kind = b.dataset.kind;
      check();
    }),
);
$("fix").onclick = () => defaults(true);
$("reset").onclick = () => defaults(false);
$("familyTab").onclick = () => show("family");
$("schoolTab").onclick = () => show("editor");
setInterval(() => {
  if (ready && screen === "family" && !document.hidden) family(true);
}, 6000);
init().catch((e) => warn(e.message));

function stateLabel(n) {
  if (n.invalidated) return "Source changed · review needed";
  if (!n.version) return "Awaiting review";
  if (n.mode === "withdrawn") return "Withdrawn";
  return modes[n.mode] || "Review required";
}
function updateDesk(n) {
  $("deskState").textContent =
    stateLabel(n) +
    (n.time
      ? " · " +
        new Date(n.time).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }) +
        " IST"
      : "");
  const old = val("mode");
  $("mode").replaceChildren(
    ...boot.modes[doc.senior].map((m) => new Option(modes[m], m)),
  );
  if (n.version && !n.invalidated && !["withdrawn", "pending"].includes(n.mode))
    $("mode").add(new Option(modes.withdrawn, "withdrawn"));
  if (boot.modes[doc.senior].includes(old)) $("mode").value = old;
}
let queueTicket = 0;
async function queue(seq) {
  const ticket = ++queueTicket;
  const items = await Promise.all(
    boot.orders.map(async (d) => {
      const b = node("button", d.district + " · " + format(d.issued));
      b.setAttribute("aria-pressed", d.id === doc.id);
      let label = "Unavailable";
      try {
        const { notice } = await api("family", {
          id: d.id,
          school: school(),
          day: d.dates[0],
          grade: 6,
        });
        label = stateLabel(notice) + " · v" + notice.version;
      } catch {}
      b.append(node("small", label));
      b.onclick = () => {
        $("doc").value = d.id;
        selectOrder().catch((e) => warn(e.message));
      };
      return b;
    }),
  );
  if (seq === familySeq && ticket === queueTicket)
    $("queue").replaceChildren(...items);
}
$("audit").onclick = async () => {
  try {
    const log = await api("audit", { id: doc.id, school: school() }, true);
    modal("Review history", "<div id='auditLog'></div>");
    const el = $("auditLog");
    if (log.ledgerVersion != null)
      el.append(
        node("p", "Internal bulletin ledger · Revision " + log.ledgerVersion),
      );
    if (log.invalidated)
      el.append(
        node("strong", "Source changed. Prior schedules are inactive."),
      );
    if (!log.history.length)
      el.append(node("p", "Awaiting the first reviewed decision."));
    for (const r of log.history) {
      el.append(
        node("h3", "Revision " + r.version + " · " + (r.event || "published")),
        node("p", modes[r.mode] + " · " + new Date(r.time).toLocaleString()),
        node(
          "small",
          "Reviewer " +
            (r.actor || "unavailable") +
            " · Source " +
            r.sha256.slice(0, 12),
        ),
      );
    }
  } catch (e) {
    warn(e.message);
  }
};
$("corrected").onclick = async () => {
  const when =
    doc.dates.length <= 2
      ? doc.dates.map((d) => format(d)).join(" and ")
      : format(doc.dates[0]) + " through " + format(doc.dates.at(-1));
  const hiWhen =
    doc.dates.length <= 2
      ? doc.dates.map((d) => format(d, "hi-IN")).join(" और ")
      : format(doc.dates[0], "hi-IN") +
        " से " +
        format(doc.dates.at(-1), "hi-IN");
  const message = [
    "ARCHIVE DEMO • अभ्यास • आज की सूचना नहीं",
    doc.district + " · Order issued " + doc.issued,
    "Classes 1–8 only · Holiday " +
      when +
      ". Check other dates, senior classes and transport with the school.",
    names[doc.district] +
      " · केवल कक्षा 1–8 का अवकाश " +
      hiWhen +
      "। अन्य तारीखों, बड़ी कक्षाओं और बस की जानकारी स्कूल से लें।",
    doc.url,
  ].join("\n");
  modal(
    "Bilingual correction",
    "<textarea id='shareText' readonly aria-label='Correction'></textarea><button id='copyCorrected'>Copy text</button>",
  );
  $("shareText").value = message;
  $("copyCorrected").onclick = async () => {
    try {
      await navigator.clipboard.writeText(message);
      $("copyCorrected").textContent = "Copied";
    } catch {
      $("shareText").select();
    }
  };
};
