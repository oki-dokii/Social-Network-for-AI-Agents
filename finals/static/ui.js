const $ = (id) => document.getElementById(id);
const text = (id, value) => {
  $(id).textContent = value;
};
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
let current,
  lastStage,
  badRun,
  rejectedInput = false,
  ready = false;
function page() {
  const sections = { desk: "Workspace", agents: "Agents", lab: "Attack lab" };
  const id = Object.hasOwn(sections, location.hash.slice(1))
    ? location.hash.slice(1)
    : "desk";
  for (const key of Object.keys(sections)) {
    $(key).hidden = key !== id;
    document
      .querySelector('a[href="#' + key + '"]')
      .classList.toggle("on", key === id);
  }
  text("title", sections[id]);
  window.scrollTo(0, 0);
}
window.onhashchange = page;
page();
function warn(message) {
  text("warning", message);
  $("warning").hidden = !message;
}
async function post(path, data) {
  warn("");
  rejectedInput = false;
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const result = await response.json();
    if (!response.ok)
      throw Error(
        typeof result.detail === "string"
          ? result.detail
          : "Check the brief and source lengths",
      );
    await refresh();
    return result;
  } catch (error) {
    rejectedInput =
      path === "/run" && error.message.startsWith("Insufficient evidence");
    if (rejectedInput) render(current);
    warn(error.message);
  }
}
$("run").onclick = () =>
  post("/run", {
    brief: $("brief").value,
    sources: $("sources")
      .value.split("\n")
      .filter((s) => s.trim()),
    model: $("engine").value === "yes",
  });
$("stop").onclick = () => post("/stop");
$("join").onclick = () =>
  post(current.cards.Nova ? "/qualify/Nova" : "/register/Nova?sponsor=Scout");
$("cards").onclick = (e) => {
  if (e.target.dataset.route) post(e.target.dataset.route);
};
$("skill").onchange = () => bids(current.run);
function bids(r) {
  const offers = r.bids?.[$("skill").value] || [];
  $("bids").innerHTML = offers.length
    ? "<table><tr><th>Agent</th><th>Match</th><th>Trust</th><th>Seconds</th><th>Load</th><th>Score</th></tr>" +
      offers
        .map(
          (o) =>
            "<tr>" +
            [o.name, o.match, o.trust, o.seconds, o.load, o.score]
              .map((x) => "<td>" + esc(x) + "</td>")
              .join("") +
            "</tr>",
        )
        .join("") +
      "</table>"
    : "Waiting for signed bids.";
}
const fixtures = {
  impersonate: [
    "Stolen name",
    "Delta responds to a challenge issued to Scout (unverified blame stays Δ 0).",
  ],
  impersonate_signed: [
    "Signed spoofing",
    "Delta signs a challenge for Scout with Delta's own key. Delta loses 10; Scout stays untouched.",
  ],
  replay: ["Message replay", "Resubmit a previously accepted signed bid."],
  result: ["Tampered result", "Edit a signed research answer in transit."],
  tamper: ["Tampered bid", "Change a skill score after signing."],
  reviews: [
    "Fake review",
    "Register five Ink aliases to boost Quill. Complete a task with Quill first.",
  ],
  bad: [
    "Bad work",
    "Enroll Mirage, a dishonest supplier. Run a catalog task with normal bidding.",
  ],
};
$("cases").innerHTML = Object.entries(fixtures)
  .map(
    ([id, [heading, help]]) =>
      "<article><h2>" +
      heading +
      "</h2><p>" +
      help +
      '</p><button id="' +
      id +
      '">Run test　↗</button></article>',
  )
  .join("");
for (const [id, [label]] of Object.entries(fixtures)) {
  $(id).onclick = async () => {
    const result = await post("/lab/" + id);
    if (!result) return;
    badRun = result.id;
    text(
      "verdict",
      label +
        " · " +
        (badRun ? "In progress" : result.blocked ? "Blocked" : "Missed"),
    );
    text(
      "reason",
      result.reason || "Watch the live decision log and escrow settlement.",
    );
  };
}
function update(el, html) {
  if (el.dataset.content !== html) {
    el.innerHTML = html;
    el.dataset.content = html;
  }
}
function render(data) {
  current = data;
  const { cards, events, run: r, holds } = data;
  if (!ready) {
    $("brief").value = data.brief;
    $("sources").value = data.sources.join("\n");
    $("engine").options[0].text = "Local model · " + data.model;
    ready = true;
  }
  const running = r.state === "running";
  const online = Object.values(cards).filter(
    (c) => c.enabled && !c.probation,
  ).length;
  text("count", online + " eligible agents");
  $("stop").hidden = !running;
  $("run").disabled = running || !online;
  $("bad").disabled = running;
  text(
    "state",
    rejectedInput ? "INSUFFICIENT EVIDENCE" : r.state?.toUpperCase() || "READY",
  );
  const stages = (!rejectedInput && r.steps) || [
    "Plan",
    "Research",
    "Analyze",
    "Write",
  ];
  const signed = rejectedInput
    ? []
    : r.handoffs?.map((h) => [h.work.body.agent, h]) ||
      Object.entries(r.proofs || {});
  const actor = (skill) =>
    signed.find(([, proof]) => proof.skill === skill)?.[0];
  $("path").innerHTML = stages
    .map((skill, i) => {
      const active = running && r.stage === skill;
      const name = active ? r.agent : actor(skill);
      return (
        '<div class="node ' +
        (active ? "active" : name ? "done" : "") +
        '"><div class="disc">' +
        (name ? esc(name.slice(0, 2)) : "0" + (i + 1)) +
        "</div><b>" +
        esc(skill) +
        "</b>" +
        esc(name || "Pending") +
        "</div>"
      );
    })
    .join("");
  text(
    "status",
    rejectedInput
      ? "No task started. Add relevant source records."
      : running
        ? (r.agent || "Selecting worker") +
          " · " +
          r.stage +
          " · " +
          (r.task.model ? data.model : "Rules")
        : r.history?.[0] || "Start a task to collect bids and see the plan.",
  );
  const locked = Object.values(holds);
  text(
    "stake",
    locked.reduce((a, h) => a + 10 + (h.sponsor ? 5 : 0), 0) + " points held",
  );
  text(
    "stakeLabel",
    locked
      .map(
        (h) =>
          h.name + " · " + h.skill + (h.sponsor ? " with " + h.sponsor : ""),
      )
      .join(" / "),
  );
  const stagesBid = Object.keys(r.bids || {});
  $("skill").hidden = !stagesBid.length;
  const old = $("skill").value;
  update(
    $("skill"),
    stagesBid.map((s) => "<option>" + esc(s) + "</option>").join(""),
  );
  $("skill").value =
    lastStage !== r.stage || !stagesBid.includes(old) ? r.stage : old;
  if (!$("skill").value && stagesBid.length)
    $("skill").value = stagesBid.at(-1);
  lastStage = r.stage;
  bids(r);
  $("answer").hidden = rejectedInput || r.state !== "completed";
  if (r.state === "completed") {
    text(
      "engineUsed",
      r.task.Write.engine +
        "　 /　 " +
        r.task.Write.sources.length +
        " SOURCES",
    );
    text("report", r.task.Write.text);
    update(
      $("proof"),
      "<details><summary>Plan, evidence and signatures</summary>" +
        signed
          .map(
            ([n, p]) =>
              "<p><b>" +
              esc(n + " · " + p.skill + " · checked by " + p.audit.body.agent) +
              "</b><br>" +
              esc(r.task[p.skill].text || r.task[p.skill].goal) +
              "<br>Signature　" +
              esc(p.work.signature.slice(0, 24)) +
              "…</p>",
          )
          .join("") +
        r.task.Write.quotes.map((q) => "<p>" + esc(q) + "</p>").join("") +
        "</details>",
    );
    const author = actor("Write"),
      target = actor("Research");
    $("endorse").hidden = !author || !target;
    text("endorse", author + " endorses " + target);
    $("endorse").onclick = () => post("/reviews/" + author + "/" + target);
  }
  $("join").hidden = !!cards.Nova && !cards.Nova.probation;
  text("join", cards.Nova ? "Run 3 trials" : "Register Nova");
  if (cards.Nova) {
    text(
      "joinTitle",
      cards.Nova.probation ? "Nova · On probation" : "Nova · Qualified",
    );
    text(
      "joinDetail",
      cards.Nova.probation
        ? "20 trust · Trials only. Pass three randomized checks before bidding."
        : "Research specialist · " +
            (cards.Nova.sponsor
              ? "Scout guarantees 5 points."
              : "Eligible for research tasks."),
    );
  }
  update(
    $("cards"),
    Object.keys(cards)
      .sort()
      .map((n) => {
        const c = cards[n];
        return (
          "<article><small>" +
          esc(c.owner) +
          "　 /　 " +
          (!c.enabled
            ? "PAUSED"
            : c.probation
              ? "TRIALS ONLY"
              : r.agent === n
                ? "WORKING"
                : "ENROLLED") +
          "</small><br><b>" +
          esc(n) +
          "</b>" +
          Object.entries(c.scores)
            .map(([s, v]) => "<p>" + esc(s) + "<span>" + v + "</span></p>")
            .join("") +
          "<details><summary>Profile & permissions</summary><code>" +
          esc(c.endpoint) +
          "<br>" +
          esc(c.public) +
          "</code><p>" +
          esc(c.probation ? "Trial" : c.permissions.join(" · ")) +
          '</p></details><button data-route="/agents/' +
          n +
          "/" +
          (c.enabled ? "pause" : "resume") +
          '">' +
          (c.enabled ? "Suspend" : "Resume") +
          "</button></article>"
        );
      })
      .join(""),
  );
  if (badRun === r.id && badRun && !running) {
    const fail = r.rejections?.find(
      (x) => x.agent === "Mirage" && x.reason === "Source text mismatch",
    );
    text("verdict", fail ? "Bad work · Blocked" : "Bad work · Check run");
    text(
      "reason",
      (fail
        ? "Mirage signed a false quote · Trust " +
          fail.before +
          " → " +
          fail.after
        : "No Mirage rejection recorded") +
        " · " +
        r.state,
    );
  }
  if (data.chain) {
    const ok = data.chain.valid;
    text(
      "chainBadge",
      ok
        ? "CHAIN VERIFIED ✓ · " +
            data.chain.length +
            " · " +
            data.chain.head.slice(0, 8)
        : "CHAIN TAMPERED ✗ · #" + data.chain.broken_at,
    );
    $("chainBadge").style.color = ok ? "#106449" : "#b42318";
  }
  update(
    $("events"),
    events
      .map(
        (x) =>
          '<div class="' +
          (/rejected|lost|MISSED/.test(x) ? "bad" : "") +
          '">' +
          esc(x) +
          "</div>",
      )
      .join(""),
  );
}
async function refresh() {
  try {
    render(await (await fetch("/state")).json());
  } catch (e) {
    text("count", "Connection lost");
  }
}
async function poll() {
  await refresh();
  setTimeout(poll, 550);
}
poll();
