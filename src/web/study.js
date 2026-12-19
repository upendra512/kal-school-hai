"use strict";
// Voluntary, on-device comparison of two ways to present the same archived rules.
const modal = $("trial"),
  panel = $("stage");
const scenarios = [
  ["bd24", "2024-01-24", 6],
  ["kn07", "2025-01-09", 6],
  ["bd24", "2024-01-25", 6],
  ["kn07", "2025-01-12", 6],
  ["bd24", "2024-01-27", 10],
  ["kn07", "2025-01-08", 10],
];
let session;
function action(text, click) {
  const el = node("button", text);
  el.onclick = click;
  panel.append(el);
  return el;
}
$("study").onclick = () => {
  modal.showModal();
  panel.replaceChildren(
    node("h2", t("Six quick decisions", "छह छोटे सवाल")),
    node(
      "p",
      t(
        "For adults only. Compare a plain summary with a family card. Assume a regular school. Does the notice confirm a holiday for this child?",
        "केवल वयस्कों के लिए। सामान्य स्कूल के लिए सूचना और कार्ड की तुलना करें। क्या इस बच्चे की छुट्टी की पुष्टि हुई?",
      ),
    ),
    node(
      "p",
      t(
        "Participation is voluntary. Role, language, answers, optional feedback and elapsed times stay in memory. Closing discards them. You decide whether to download and share an anonymous file.",
        "भाग लेना आपकी मर्ज़ी है। भूमिका, भाषा, उत्तर, वैकल्पिक प्रतिक्रिया और समय इस पेज तक सीमित हैं। बंद करने पर ये मिट जाएँगे। फ़ाइल डाउनलोड करना और साझा करना आपकी मर्ज़ी है।",
      ),
    ),
  );
  const group = node("select", "");
  group.setAttribute("aria-label", t("Test sequence", "क्रम"));
  for (const key of ["A", "B", "C", "D"])
    group.add(new Option(t("Sequence ", "क्रम ") + key, key));
  group.selectedIndex = crypto.getRandomValues(new Uint8Array(1))[0] % 4;
  panel.append(
    group,
    node(
      "p",
      t("I consent and will participate as a", "मेरी सहमति है। मेरी भूमिका"),
    ),
  );
  for (const role of ["parent", "teacher", "administrator"])
    action(
      role === "parent"
        ? t("Parent", "अभिभावक")
        : role === "teacher"
          ? t("Teacher", "शिक्षक")
          : t("School administrator", "विद्यालय प्रशासक"),
      () => {
        session = {
          protocol: 2,
          rating: null,
          again: null,
          role,
          id: crypto.randomUUID(),
          language: hi ? "hi" : "en",
          arm: group.value,
          rows: [],
        };
        next();
      },
    );
};
function next() {
  const n = session.rows.length;
  panel.replaceChildren();
  if (n === 6) {
    panel.append(
      node("h2", t("Thank you", "धन्यवाद")),
      node(
        "p",
        t(
          "All six answers are complete. Save results only if you want to share them.",
          "छह उत्तर पूरे हुए। साझा करना चाहें तभी सहेजें।",
        ),
      ),
    );
    for (const [field, question, options] of [
      [
        "rating",
        t("Usefulness · 1 low, 5 high", "उपयोगिता · 1 कम, 5 अधिक"),
        ["1", "2", "3", "4", "5"],
      ],
      [
        "again",
        t("Would you use it again?", "दोबारा उपयोग करेंगे?"),
        [t("Yes", "हाँ"), t("No", "नहीं"), t("Maybe", "शायद")],
      ],
    ]) {
      const label = node("label", question),
        choice = node("select", "");
      choice.add(new Option(t("Optional", "वैकल्पिक"), ""));
      options.forEach((name, i) => choice.add(new Option(name, i + 1)));
      choice.onchange = () => {
        session[field] = choice.value
          ? field === "rating"
            ? +choice.value
            : ["yes", "no", "maybe"][+choice.value - 1]
          : null;
      };
      label.append(choice);
      panel.append(label);
    }
    action(t("Save results", "उत्तर सहेजें"), () => {
      const a = node("a", "");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(session)], { type: "application/json" }),
      );
      a.download = "ksh-study-" + session.id + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    });
    return;
  }
  const arm = "ABCD".indexOf(session.arm);
  const task = [0, 3, 4, 1, 2, 5][n] ^ (arm % 2);
  const [id, day, grade] = scenarios[task];
  const format = (n + Math.floor(arm / 2)) % 2 ? "card" : "plain";
  const d = data.orders.find((x) => x.id === id);
  const code = d.lookup.regular[day]?.[+(grade > 8)] || "outside";
  panel.append(
    node("small", n + 1 + " / 6 · " + sourceName(d)),
    node("h3", fmt(day) + " · " + t("Class ", "कक्षा ") + grade),
  );
  if (format === "plain") {
    panel.append(
      node(
        "p",
        id === "bd24"
          ? t(
              "Classes 1–8 have a holiday on 24 and 27 January 2024. Classes 9–12 may meet online or on campus between 10 am and 3 pm.",
              "कक्षा 1 से 8 का अवकाश 24 और 27 जनवरी 2024 को है। कक्षा 9 से 12 ऑनलाइन या सुबह 10 से दोपहर 3 बजे के बीच स्कूल में चल सकती हैं।",
            )
          : t(
              "Classes 1–8 have a holiday from 7 to 11 January 2025. For senior students without a separate holiday, online classes are preferred, otherwise classes run within 10 am to 3 pm.",
              "कक्षा 1 से 8 का अवकाश 7 से 11 जनवरी 2025 तक है। अलग अवकाश न होने पर बड़ी कक्षाएँ संभव हो तो ऑनलाइन, अन्यथा सुबह 10 से दोपहर 3 के बीच होंगी।",
            ),
      ),
    );
  } else {
    const card = node("article", "");
    card.dataset.code = code;
    card.append(
      node("h2", t(...headlines[code])),
      node("p", t(...data.messages[code])),
    );
    panel.append(card);
  }
  panel.append(
    node(
      "strong",
      t(
        "Is a holiday confirmed for this child?",
        "क्या इस बच्चे की छुट्टी की पुष्टि हुई?",
      ),
    ),
  );
  const start = performance.now();
  for (const [answer, label] of [
    ["yes", t("Yes", "हाँ")],
    ["unknown", t("Not confirmed", "पुष्टि नहीं हुई")],
    ["unsure", t("I’m unsure", "मुझे नहीं पता")],
  ]) {
    action(label, () => {
      session.rows.push({
        task,
        format,
        answer,
        ms: Math.round(performance.now() - start),
      });
      panel.replaceChildren(
        node("p", t("Answer saved in memory.", "उत्तर यहाँ दर्ज हुआ।")),
      );
      action(
        n === 5 ? t("Finish", "समाप्त") : t("Next question", "अगला सवाल"),
        next,
      ).focus();
    });
  }
  panel.scrollTop = 0;
}
$("exitTrial").onclick = () => modal.close();
modal.onclose = () => {
  session = null;
  panel.replaceChildren();
};
