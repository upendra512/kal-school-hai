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
function calendar(day) {
  const applies = day >= doc.start && day <= doc.end;
  const scope =
    doc.scope === "region"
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
    : [calendar(day).code];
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
  if (!doc.dates) note = calendar(day).scope;
  $("status").textContent = note + " · " + fmt(day);
  const lines = [
    t("ARCHIVE DEMO · Not a current alert", "अभ्यास · आज की सूचना नहीं"),
    sourceName(doc) + " · " + fmt(day),
    note,
  ];
  codes.forEach((code, i) => {
    const grade = doc.dates ? body.grades[i] : null;
    const tag = grade
      ? t("Class ", "कक्षा ") + grade
      : t("Whole calendar", "कैलेंडर");
    const msg = doc.dates ? data.messages[code] : calendar(day).msg;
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
          (data.districts[doc.district] || doc.name) +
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
    doc.url,
  );
  summary = lines.join("\n");
  $("actions").hidden = false;
  cite(codes);
}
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
