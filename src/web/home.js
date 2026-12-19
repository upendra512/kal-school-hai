"use strict";
const $ = (id) => document.getElementById(id);
const portable = !!window.ARCHIVE;
let data,
  doc,
  hi = false,
  seq = 0,
  summary = "",
  playback,
  audioURL,
  request;
const t = (en, hindi) => (hi ? hindi : en);
const node = (tag, text) =>
  Object.assign(document.createElement(tag), { textContent: text });
const fmt = (d) =>
  new Date(d + "T12:00Z").toLocaleDateString(hi ? "hi-IN" : "en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
const school = () => ($("council").checked ? "council" : "regular");
const grades = () => [+$("a").value, +$("b").value].filter(Boolean);
const headlines = {
  holiday: ["Holiday", "छुट्टी"],
  outside: ["Date not covered", "तारीख शामिल नहीं है"],
  overlap: ["Conflicting scope", "दो आदेश लागू हैं"],
  exception: ["Separate order applies", "अलग आदेश लागू है"],
  choice: ["Ask about class mode", "कक्षा कैसे होगी? स्कूल से पूछें"],
  hours: ["Check class hours", "समय की पुष्टि करें"],
  prefer: ["Online if possible", "संभव हो तो ऑनलाइन"],
  online: ["Online · demo", "ऑनलाइन · उदाहरण"],
  campus: ["On campus · demo", "स्कूल में · उदाहरण"],
  fallback: ["On campus · demo", "स्कूल में · उदाहरण"],
  break: ["Winter break listed", "शीतकालीन अवकाश दर्ज है"],
  unknown: ["Check with school", "स्कूल से पुष्टि करें"],
};
const sourceName = (d) =>
  d.name || (hi ? data.districts[d.district] : d.district);
function populate(id) {
  for (const el of document.querySelectorAll("[data-hi]")) {
    el.dataset.en ??= el.textContent;
    el.textContent = t(el.dataset.en, el.dataset.hi);
  }
  document.documentElement.lang = hi ? "hi" : "en";
  $("lang").textContent = t("हिन्दी", "English");
  $("lang").lang = t("hi", "en");
  $("source").replaceChildren();
  for (const [rows, label] of [
    [data.orders, t("District orders", "ज़िला आदेश")],
    [
      data.calendars.filter((d) => d.scope === "school"),
      t("School calendars", "स्कूल कैलेंडर"),
    ],
    [
      data.calendars.filter((d) => d.scope === "region"),
      t("Regional calendars", "क्षेत्रीय कैलेंडर"),
    ],
  ]) {
    const group = document.createElement("optgroup");
    group.label = label;
    for (const d of rows)
      group.append(
        new Option(sourceName(d) + " · " + fmt(d.issued || d.start), d.id),
      );
    $("source").append(group);
  }
  $("source").value = id;
  const priorOther = $("other").value;
  $("other").replaceChildren(
    new Option(t("Choose a second school…", "दूसरा स्कूल चुनें…"), ""),
    ...data.calendars
      .filter((d) => d.scope === "school" && d.id !== id)
      .map((d) => new Option(d.name + " · " + fmt(d.start), d.id)),
  );
  if (priorOther && priorOther !== id) $("other").value = priorOther;
  for (const key of ["a", "b"]) {
    const sel = $(key),
      keep = sel.value || (key === "a" ? 6 : 10);
    sel.replaceChildren();
    if (key === "b") sel.add(new Option(t("None", "नहीं"), 0));
    for (let g = 1; g <= 12; g++)
      sel.add(new Option(t("Class ", "कक्षा ") + g, g));
    sel.value = keep;
  }
}
function choose() {
  doc = [...data.orders, ...data.calendars].find(
    (d) => d.id === $("source").value,
  );
  $("other").value = "";
  for (const opt of $("other").options) opt.hidden = opt.value === doc.id;
  $("otherSlot").hidden = doc.scope !== "school";
  $("day").value = doc.start || doc.dates[0];
  $("council").checked = false;
  $("explicit").checked = $("junior").checked = false;
  $("councilRow").hidden = doc.senior !== "prefer";
  for (const key of ["a", "b"]) $(key).closest("label").hidden = !doc.dates;
  document.querySelector(".fields").classList.toggle("calendar", !doc.dates);
  render();
}
function dates() {
  const days = doc.dates || [doc.start, doc.end];
  const gap =
    doc.id === "bd24"
      ? "2024-01-25"
      : new Date(Date.parse(days.at(-1)) + 86400000).toISOString().slice(0, 10);
  $("shortcuts").replaceChildren();
  for (const day of [...new Set([days[0], gap, days.at(-1)])].sort()) {
    const b = node("button", fmt(day).replace(/\s+\d{4}$/, ""));
    b.setAttribute("aria-pressed", day === $("day").value);
    b.onclick = () => {
      $("day").value = day;
      render();
    };
    $("shortcuts").append(b);
  }
}
function cite(codes) {
  $("proof").hidden = false;
  const box = $("citation");
  box.replaceChildren();
  if (doc.dates) {
    box.append(
      node(
        "p",
        t("Dates covered · ", "लागू तारीखें · ") + doc.dates.map(fmt).join(", "),
      ),
    );
    const keys = new Set(
      codes.map((c) =>
        ["holiday", "outside", "overlap"].includes(c)
          ? "holiday"
          : c === "exception"
            ? c
            : "senior",
      ),
    );
    for (const key of keys) {
      const q = node(
        "blockquote",
        t(
          key === "holiday"
            ? "Clause 1"
            : key === "exception"
              ? "Exception"
              : "Clause 2",
          key === "holiday" ? "बिंदु 1" : key === "exception" ? "अपवाद" : "बिंदु 2",
        ) +
          " · " +
          doc.evidence[key],
      );
      q.lang = "hi";
      box.append(q);
    }
  } else
    box.append(
      node(
        "blockquote",
        "Winter break · " + fmt(doc.start) + " – " + fmt(doc.end),
      ),
    );
  const link = node(
    "a",
    sourceName(doc) +
      " · " +
      t("Original PDF, page ", "मूल पीडीएफ, पृष्ठ ") +
      (doc.page || 1) +
      " ↗",
  );
  link.href = doc.url + "#page=" + (doc.page || 1);
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  box.append(link, node("code", "SHA-256  " + doc.sha256));
}
function stop() {
  window.speechSynthesis?.cancel();
  playback?.pause();
  if (audioURL) URL.revokeObjectURL(audioURL);
  audioURL = null;
}
async function listen(grade, body, words, version, stamp) {
  stop();
  $("feedback").textContent = "";
  if (data.polly && version !== undefined && doc.dates) {
    try {
      const r = await fetch("/api/voice", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...body, grade, version }),
      });
      if (r.status === 409) {
        render();
        return;
      }
      if (!r.ok) throw Error();
      const blob = await r.blob();
      if (seq !== stamp) return;
      audioURL = URL.createObjectURL(blob);
      playback = new Audio(audioURL);
      await playback.play();
      return;
    } catch {
      if (seq !== stamp) return;
    }
  }
  const voice = window.speechSynthesis
    ?.getVoices()
    .find((v) => v.lang.startsWith("hi"));
  if (voice) {
    const phrase = new SpeechSynthesisUtterance(words);
    phrase.lang = "hi-IN";
    phrase.voice = voice;
    phrase.onerror = (e) => {
      if (seq === stamp && e.error !== "canceled")
        $("feedback").textContent = words;
    };
    speechSynthesis.speak(phrase);
  } else
    $("feedback").textContent =
      t("No Hindi voice installed. ", "हिन्दी आवाज़ उपलब्ध नहीं है। ") + words;
}
function calendar(day, source = doc) {
  const applies = day >= source.start && day <= source.end;
  const scope =
    source.scope === "region"
      ? t(
          "Regional calendar only. Confirm local changes.",
          "क्षेत्रीय कैलेंडर है। स्कूल से बदलाव की पुष्टि करें।",
        )
      : t(
          "This school only. Confirm any changes.",
          "केवल इस स्कूल के लिए। बदलाव की पुष्टि करें।",
        );
  const msg = applies
    ? ["The calendar lists winter break.", "कैलेंडर में शीतकालीन अवकाश है।"]
    : [
        "This date falls outside the listed break. No opening is implied.",
        "यह तारीख अवकाश में नहीं है। स्कूल खुलने की पुष्टि करें।",
      ];
  return { code: applies ? "break" : "unknown", msg, scope };
}
async function render() {
  const stamp = ++seq;
  $("revision").hidden = true;
  const other =
    doc.scope === "school" &&
    data.calendars.find((d) => d.id === $("other").value && d.id !== doc.id);
  const sources = other ? [doc, other] : [doc];
  stop();
  request?.abort();
  dates();
  compareForward();
  $("answers").replaceChildren();
  $("proof").hidden = $("actions").hidden = true;
  $("feedback").textContent = "";
  summary = "";
  const day = $("day").value;
  if (!/^\d{4}-\d\d-\d\d$/.test(day)) {
    $("status").textContent = t("Choose a date.", "तारीख चुनें।");
    return;
  }
  const body = {
    id: doc.id,
    school: school(),
    grades: grades(),
    day,
    sha256: doc.sha256,
  };
  let note = t(
      "Offline archive · No school updates",
      "ऑफ़लाइन संग्रह · स्कूल के अपडेट नहीं हैं",
    ),
    notice;
  let codes = doc.dates
    ? grades().map((g) => doc.lookup[school()][day]?.[+(g > 8)] || "outside")
    : sources.map((d) => calendar(day, d).code);
  if (!portable && doc.dates) {
    request = new AbortController();
    $("status").textContent = t(
      "Checking school revision…",
      "स्कूल की सूचना देख रहे हैं…",
    );
    const active = request;
    const timer = setTimeout(() => active.abort(), 4500);
    try {
      const res = await fetch("/api/household", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: request.signal,
      });
      if (stamp !== seq) return;
      if (res.status === 409) {
        $("status").textContent = t(
          "Source changed. Reload to check.",
          "स्रोत बदल गया है। पेज फिर खोलें।",
        );
        return;
      }
      if (!res.ok) throw Error();
      const result = await res.json();
      if (stamp !== seq) return;
      notice = result.notice;
      codes = result.children.map((c) => c.code);
      note = notice.invalidated
        ? t(
            "Source changed · Earlier revision withdrawn",
            "स्रोत बदला · पुराना निर्णय हटाया गया",
          )
        : notice.version
          ? t("Demo school revision ", "उदाहरण स्कूल संशोधन ") + notice.version
          : t("District order only", "केवल ज़िला आदेश");
    } catch {
      if (stamp !== seq) return;
    } finally {
      clearTimeout(timer);
    }
  }
  if (!doc.dates)
    note = other
      ? t(
          "Each calendar applies only to its own school.",
          "हर कैलेंडर केवल उसी स्कूल का है।",
        )
      : calendar(day).scope;
  const relevant =
    doc.dates?.includes(day) &&
    !codes.includes("exception") &&
    !codes.includes("overlap");
  if (doc.dates && !relevant && !notice?.invalidated) {
    note = codes.includes("exception")
      ? t("Council school · separate rule", "परिषदीय विद्यालय · अलग नियम")
      : codes.includes("overlap")
        ? t("Overlapping orders", "एक से अधिक आदेश")
        : t(
            "No schedule for this date in this order",
            "आदेश में इस तारीख की सूचना नहीं है",
          );
  }
  if (notice?.version && !notice.invalidated && relevant) {
    const previous = notice.history[1];
    const change =
      notice.mode === "withdrawn"
        ? t(
            "School timetable withdrawn. Check with the school.",
            "स्कूल की समय-सारणी वापस ली गई। स्कूल से पूछें।",
          )
        : previous
          ? t("Schedule updated", "समय बदला")
          : t("First school schedule", "पहली समय-सारणी");
    const modes = {
      pending: t("Pending", "लंबित"),
      withdrawn: t("Withdrawn", "वापस"),
      online: t("Online", "ऑनलाइन"),
      campus: t("Campus", "स्कूल"),
      fallback: t("Offline fallback", "ऑफ़लाइन विकल्प"),
    };
    const known = previous && previous.sha256 === doc.sha256;
    note += " · " + change;
    $("revision").textContent = [
      change,
      (known ? modes[previous.mode] + " → " : "") + modes[notice.mode],
      new Date(notice.time).toLocaleString(hi ? "hi-IN" : "en-IN", {
        timeZone: "Asia/Kolkata",
      }) + " IST",
    ].join(" · ");
    $("revision").hidden = false;
  }
  $("status").textContent = note + " · " + fmt(day);
  const lines = [
    t("ARCHIVE DEMO · Not a current alert", "अभ्यास · आज की सूचना नहीं"),
    sourceName(doc) + " · " + fmt(day),
    note,
  ];
  codes.forEach((code, i) => {
    const grade = doc.dates ? body.grades[i] : null;
    const record = doc.dates ? doc : sources[i];
    const tag = grade ? t("Class ", "कक्षा ") + grade : record.name;
    const msg = doc.dates ? data.messages[code] : calendar(day, record).msg;
    const title = t(...headlines[code]),
      text = t(...msg);
    const article = node("article", "");
    article.dataset.code = code;
    const label = node("div", "");
    label.className = "meta";
    label.append(node("span", tag), node("span", fmt(day)));
    const tools = node("div", "");
    tools.className = "utils";
    const speak = node("button", "▶  " + t("Listen in Hindi", "हिन्दी में सुनें"));
    speak.onclick = () =>
      listen(
        grade,
        body,
        "अभ्यास। " +
          (data.districts[record.district] || record.name) +
          "। " +
          day +
          "। " +
          (grade ? "कक्षा " + grade + "। " : "") +
          msg[1],
        notice?.version,
        stamp,
      );
    const why = node("button", t("See evidence ↓", "प्रमाण देखें ↓"));
    why.onclick = () => {
      $("proof").open = true;
      $("proof").scrollIntoView({ block: "nearest" });
      $("proof").querySelector("summary").focus({ preventScroll: true });
    };
    tools.append(speak, why);
    article.append(label, node("h2", title), node("p", text), tools);
    $("answers").append(article);
    lines.push(tag + " · " + title + " — " + text);
  });
  lines.push(
    t(
      "Confirm current timings and bus service with the school.",
      "समय और बस की पुष्टि स्कूल से करें।",
    ),
    ...sources.map((d) => d.url),
  );
  summary = lines.join("\n");
  $("actions").hidden = false;
  cite(codes);
  if (other) {
    const link = node(
      "a",
      other.name + " · " + fmt(other.start) + " – " + fmt(other.end) + " ↗",
    );
    link.href = other.url + "#page=" + other.page;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    $("citation").append(
      node("hr", ""),
      link,
      node("code", "SHA-256  " + other.sha256),
    );
  }
}
$("save").onclick = () => {
  if (!summary) return;
  const a = node("a", "");
  const content = [
    t(
      "SAVED EXAMPLE · Does not update. Confirm with school.",
      "सहेजा हुआ उदाहरण · अपने आप नहीं बदलेगा। स्कूल से पूछें।",
    ),
    summary,
    $("revision").hidden ? "" : $("revision").textContent,
    $("citation").innerText || $("citation").textContent,
  ].join("\n");
  a.href = URL.createObjectURL(
    new Blob([content], { type: "text/plain;charset=utf-8" }),
  );
  a.download = "kal-school-hai-" + $("day").value + ".txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(summary);
    $("feedback").textContent = t(
      "Copied with the archive warning.",
      "अभ्यास चेतावनी के साथ कॉपी हुआ।",
    );
  } catch {
    $("feedback").textContent = summary;
  }
};
async function start() {
  $("staff").hidden = portable;
  data = window.ARCHIVE || (await (await fetch("/api/directory")).json());
  populate("bd24");
  $("controls").hidden = false;
  $("source").onchange = choose;
  $("other").onchange = render;
  $("share").hidden = !navigator.share;
  $("share").onclick = async () => {
    try {
      await navigator.share({ text: summary });
    } catch (e) {
      if (e.name !== "AbortError") $("copy").click();
    }
  };
  for (const [i, id] of ["today", "tomorrow"].entries())
    $(id).onclick = () => {
      $("day").value = new Date(Date.now() + 19800000 + i * 86400000)
        .toISOString()
        .slice(0, 10);
      render();
    };
  if (!portable)
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && doc?.dates && !$("trial").open && !$("walk").open)
        render();
    });
  for (const key of ["a", "b", "day", "council"]) $(key).onchange = render;
  $("lang").onclick = () => {
    ++matchSeq;
    $("match").replaceChildren();
    $("localPdf").value = "";
    hi = !hi;
    populate(doc.id);
    render();
  };
  choose();
}
start().catch(() => {
  $("status").textContent =
    "Could not load archive. Please reload. / पेज फिर खोलें।";
});

let matchSeq = 0;
$("localPdf").onchange = async () => {
  const f = $("localPdf").files[0];
  const id = ++matchSeq;
  const box = $("match");
  box.replaceChildren();
  if (!f) return;
  if (f.size > 10 * 1024 * 1024) {
    box.textContent = t(
      "Choose a PDF up to 10 MB.",
      "10 एमबी तक की पीडीएफ चुनें।",
    );
    return;
  }
  try {
    const bytes = new Uint8Array(
      await crypto.subtle.digest("SHA-256", await f.arrayBuffer()),
    );
    if (id !== matchSeq) return;
    const hash = Array.from(bytes, (n) => n.toString(16).padStart(2, "0")).join(
      "",
    );
    const found = [...data.orders, ...data.calendars].find(
      (d) => d.sha256 === hash,
    );
    if (!found) {
      box.textContent = t(
        "No exact match. A scan or edited file can differ. Check the issuer.",
        "सटीक मिलान नहीं मिला। स्कैन या बदली हुई फ़ाइल अलग हो सकती है। जारीकर्ता से पूछें।",
      );
      return;
    }
    const jump = node(
      "button",
      t("Open exact match · ", "मूल दस्तावेज़ देखें · ") +
        sourceName(found) +
        " · " +
        fmt(found.issued || found.start),
    );
    jump.onclick = () => {
      $("source").value = found.id;
      choose();
      $("source").focus();
    };
    box.replaceChildren(jump);
  } catch {
    box.textContent = t(
      "Unable to check locally. No file was sent.",
      "इस डिवाइस पर मिलान नहीं हो सका। कोई फ़ाइल नहीं भेजी गई।",
    );
  }
};

function compareForward() {
  $("forward").hidden = !doc.dates;
  if (!doc.dates) return;
  const all = [];
  for (
    let n = Date.parse(doc.dates[0]);
    n <= Date.parse(doc.dates.at(-1));
    n += 86400000
  )
    all.push(new Date(n).toISOString().slice(0, 10));
  $("explicit").closest("label").hidden = all.length === doc.dates.length;
  const days = $("explicit").checked ? doc.dates : all;
  const upper = $("junior").checked ? 8 : 12;
  const when =
    days.length === 1
      ? fmt(days[0])
      : days.length !== all.length
        ? days.map(fmt).join(t(" and ", " और "))
        : fmt(days[0]) + t(" through ", " से ") + fmt(days.at(-1));
  $("sample").textContent =
    sourceName(doc) +
    t(" · Holiday for classes 1–", " · अवकाश कक्षा 1–") +
    upper +
    " · " +
    when;
  const holder = $("breakdown");
  holder.replaceChildren();
  let unsupported = 0;
  for (const day of days) {
    const groups = doc.lookup[school()][day] || ["outside", "outside"];
    const row = node("div", fmt(day));
    for (const [idx, start, end] of [
      [0, 1, 8],
      [1, 9, 12],
    ]) {
      if (start > upper) continue;
      const ok = groups[idx] === "holiday";
      if (!ok) unsupported += end - start + 1;
      const item = node(
        "span",
        start +
          "–" +
          end +
          " · " +
          (ok ? t("Supported", "पुष्टि") : t("Unconfirmed", "अपुष्ट")),
      );
      if (ok) item.className = "supported";
      row.append(item);
    }
    holder.append(row);
  }
  $("count").textContent = t(
    unsupported +
      " of " +
      days.length * upper +
      " class and date claims unsupported",
    days.length * upper + " में से " + unsupported + " दावों की पुष्टि नहीं हुई",
  );
}
$("explicit").onchange = $("junior").onchange = compareForward;

// A read-only tour. The school-mode change is explicitly simulated.
let step = 0;
function walk() {
  const d = data.orders.find((x) => x.id === "bd24"),
    box = $("walkBody");
  const pages = [
    [
      t("One order, two answers", "एक आदेश, दो जवाब"),
      t(
        "24 January 2024 · A parent checks the same Budaun order for two children.",
        "24 जनवरी 2024 · बदायूँ में दो बच्चों के लिए एक ही आदेश।",
      ),
    ],
    [
      t("Two days became four", "दो दिन से चार कैसे हुए?"),
      t(
        "An example forward says classes 1–12 are closed from 24 to 27 January. Try correcting it.",
        "उदाहरण में कक्षा 1–12 के लिए 24 से 27 जनवरी तक छुट्टी लिखी है। इसे सुधारें।",
      ),
    ],
    [
      t("A year makes a difference", "साल बदलने से क्या होगा?"),
      t(
        "Someone forwards this order for 24 January 2026. Can the family rely on it?",
        "यही आदेश 24 जनवरी 2026 के लिए भेजा गया। क्या यह लागू है?",
      ),
    ],
    [
      t("The timetable changed", "समय-सारणी बदल गई"),
      t(
        "Simulation only. The school revises the senior timetable. The younger child’s order stays the same.",
        "केवल उदाहरण। बड़ी कक्षा की समय-सारणी बदली। छोटी कक्षा का आदेश वही है।",
      ),
    ],
  ];
  $("step").textContent =
    t("ARCHIVE TOUR", "अभ्यास") + "  ·  0" + (step + 1) + " / 04";
  const h = node("h2", pages[step][0]);
  h.id = "walkTitle";
  box.replaceChildren(h, node("p", pages[step][1]));
  const card = (label, code) => {
    const a = node("article", "");
    a.dataset.code = code;
    a.append(
      node("small", label),
      node("h2", t(...headlines[code])),
      node("p", t(...data.messages[code])),
    );
    box.append(a);
    return a;
  };
  if (step === 0) {
    for (const [idx, g] of [6, 10].entries())
      card(t("Class ", "कक्षा ") + g, d.lookup.regular["2024-01-24"][idx]);
    box.append(node("blockquote", d.evidence.holiday));
  } else if (step === 1) {
    let phase = 0;
    const result = node("strong", ""),
      btn = node("button", "");
    const calc = () => {
      const dates = phase
        ? d.dates
        : ["2024-01-24", "2024-01-25", "2024-01-26", "2024-01-27"];
      const total = dates.length * (phase === 2 ? 8 : 12);
      const ok =
        dates.filter((day) => d.lookup.regular[day]?.[0] === "holiday").length *
        8;
      result.textContent =
        total - ok + " / " + total + t(" unsupported claims", " अपुष्ट दावे");
      btn.textContent = [
        t("Fix the dates", "तारीखें सुधारें"),
        t("Limit to classes 1–8", "केवल कक्षा 1–8"),
        t("Reset", "फिर से"),
      ][phase];
    };
    btn.onclick = () => {
      phase = (phase + 1) % 3;
      calc();
    };
    calc();
    box.append(result, btn, node("blockquote", d.evidence.holiday));
  } else if (step === 2) {
    card("2024 → 2026", d.lookup.regular["2026-01-24"]?.[0] || "outside");
    box.append(
      node(
        "strong",
        t(
          "A matching PDF can still be out of date.",
          "मूल पीडीएफ भी पुरानी हो सकती है।",
        ),
      ),
    );
  } else {
    card(t("Class 6", "कक्षा 6"), "holiday");
    const earlier = card(
      t("Class 10 · Revision 1", "कक्षा 10 · संशोधन 1"),
      "online",
    );
    const b = node("button", t("Play school correction", "सुधार देखें"));
    b.onclick = () => {
      earlier.remove();
      b.remove();
      card(t("Class 10 · Revision 2", "कक्षा 10 · संशोधन 2"), "campus");
    };
    box.append(b);
  }
  $("back").disabled = step === 0;
  $("next").textContent =
    step === 3 ? t("Explore the archive", "संग्रह देखें") : t("Next →", "आगे →");
  $("walk").scrollTop = 0;
}
$("tour").onclick = () => {
  step = 0;
  walk();
  $("walk").showModal();
};
$("back").onclick = () => {
  if (step > 0) {
    step--;
    walk();
  }
};
$("next").onclick = () => {
  if (step === 3) $("walk").close();
  else {
    step++;
    walk();
  }
};
$("exitWalk").onclick = () => $("walk").close();
