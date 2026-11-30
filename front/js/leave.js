/* leave.html - mark staff leave and arrange cover (substitutes).
   Data: GET /api/substitutes?facultyId=&date=
         GET / POST /api/leaves, DELETE /api/leaves/<id>
         GET / PUT /api/leaves/<id>/cover

   Two ways to fill the "Classes to cover" card:
     * new leave:   choose faculty + date, "Find substitutes", then "Save leave"
     * saved leave: "Arrange cover" in the Recent leave list, then "Save cover" */

var REASON_COLOURS = { "Sick leave": "danger", "Casual leave": "warning", "On duty": "info" };
var plan = null;          // the classes shown in the card
var coverLeave = null;    // the saved leave whose cover is being arranged (or null)

function reasonBadge(reason) {
  return '<span class="badge bg-soft-' + (REASON_COLOURS[reason] || "primary") + '">' + esc(reason) + "</span>";
}

function chosenForm() {
  return {
    facultyId: document.getElementById("leaveFaculty").value,
    date: document.getElementById("leaveDate").value,
    reason: document.getElementById("leaveReason").value
  };
}

// One row per class, with a dropdown of the faculty who are free then
function drawClasses(classes, emptyText, preselectFirst) {
  document.getElementById("coverFooter").classList.toggle("d-none", !coverLeave);
  if (!classes.length) {
    setHtml("subRows", emptyRow(3, emptyText));
    return;
  }
  setHtml("subRows", classes.map(function (c) {
    var choices = c.candidates.map(function (p) {
      var notes = [];
      if (p.canTeach) notes.push("teaches " + c.subjectCode);
      notes.push(p.load + "/" + p.max + " hrs");
      if (p.coverThisWeek) notes.push(p.coverThisWeek + " cover this week");
      return { value: String(p.id), label: p.name + " (" + notes.join(", ") + ")" };
    });
    var selected = c.substituteId ? String(c.substituteId) : (preselectFirst && choices.length ? choices[0].value : "");
    return "<tr><td>P" + c.period + '<br><small class="text-muted">' + esc(c.timing) + "</small></td><td>" +
      esc(c.subjectCode) + " · " + esc(c.section) + '<br><small class="text-muted">' + esc(c.room) + "</small></td>" +
      '<td><select class="form-select form-select-sm" data-section-id="' + c.sectionId + '" data-period="' + c.period + '">' +
      optionsHtml(choices, selected, choices.length ? "No substitute" : "Nobody is free") + "</select></td></tr>";
  }).join(""));
}

function chosenSubstitutes() {
  var list = [];
  document.querySelectorAll("#subRows select").forEach(function (select) {
    if (select.value) {
      list.push({ sectionId: Number(select.dataset.sectionId), period: Number(select.dataset.period),
                  substituteId: Number(select.value) });
    }
  });
  return list;
}

function resetCard() {
  plan = null;
  coverLeave = null;
  setText("subTitle", "Classes to cover & substitutes");
  drawClasses([], 'Choose a faculty and a date, then press "Find substitutes".');
}

/* ---------- new leave ---------- */
async function findSubstitutes() {
  var form = chosenForm();
  if (!form.facultyId || !form.date) {
    showMessage("Choose a faculty and a date first.", "warning");
    return;
  }
  var answer = await api("GET", "/api/substitutes?facultyId=" + form.facultyId + "&date=" + form.date);
  if (answer.leaveId) {
    // leave is already saved for that day: arrange its cover instead
    await openCover(answer.leaveId);
    showMessage("Leave is already saved for that day. You can change its cover here.", "warning");
    return;
  }
  coverLeave = null;
  plan = answer;
  setText("subTitle", "Classes to cover - " + plan.faculty + ", " + plan.day + " " + showDate(plan.date));
  drawClasses(plan.classes, plan.faculty + " has no classes on " + plan.day + ". Nothing to cover.", true);
}

async function saveLeave() {
  var form = chosenForm();
  if (!form.facultyId || !form.date) {
    showMessage("Choose a faculty and a date first.", "warning");
    return;
  }
  // use the substitutes only if they were found for this same faculty and date
  form.substitutes = plan && !coverLeave && String(plan.facultyId) === form.facultyId && plan.date === form.date
    ? chosenSubstitutes() : [];
  var leave = await api("POST", "/api/leaves", form);
  showMessage("Leave saved for " + leave.faculty + " on " + showDate(leave.date) + ".", "success");
  resetCard();
  await loadLeaves();
}

/* ---------- cover for saved leave ---------- */
async function openCover(leaveId) {
  var answer = await api("GET", "/api/leaves/" + leaveId + "/cover");
  coverLeave = answer.leave;
  plan = answer;
  setText("subTitle", "Arrange cover - " + coverLeave.faculty + ", " + coverLeave.day + " " + showDate(coverLeave.date));
  drawClasses(answer.classes, coverLeave.faculty + " has no classes on " + coverLeave.day + ". Nothing to cover.", false);
  document.getElementById("subTitle").scrollIntoView({ behavior: "smooth", block: "center" });
}

async function saveCover() {
  var leave = await api("PUT", "/api/leaves/" + coverLeave.id + "/cover", { substitutes: chosenSubstitutes() });
  showMessage("Cover saved: " + leave.covered + " of " + leave.classes + " classes covered.",
              leave.uncovered ? "warning" : "success");
  resetCard();
  await loadLeaves();
}

/* ---------- recent leave list ---------- */
function coverCell(l) {
  if (!l.classes) return '<small class="text-muted">No classes that day</small>';
  var names = l.substitutes.map(function (s) {
    return "P" + s.period + " " + esc(s.section) + ": " + esc(s.substitute);
  }).join("<br>");
  var past = l.date < localDate();
  var badge = !l.uncovered
    ? '<span class="badge bg-soft-success">All ' + l.classes + " covered</span>"
    : past
      ? '<span class="badge text-bg-light">Past · ' + l.covered + " of " + l.classes + " covered</span>"
      : '<span class="badge bg-soft-danger">' + l.uncovered + " of " + l.classes + " need cover</span>";
  return badge + (names ? '<br><small>' + names + "</small>" : "");
}

async function loadLeaves() {
  var leaves = await api("GET", "/api/leaves");
  setHtml("leaveRows", leaves.slice(0, 30).map(function (l) {
    var arrange = l.classes && l.date >= localDate()
      ? '<button class="btn btn-sm btn-light" data-cover="' + l.id + '" title="Arrange cover"><i class="bi bi-people"></i></button> '
      : "";
    return "<tr><td>" + esc(l.faculty) + "</td><td>" + esc(showDate(l.date)) + '<br><small class="text-muted">' +
      esc(l.day) + "</small></td><td>" + reasonBadge(l.reason) + "</td><td>" + coverCell(l) +
      '</td><td class="text-nowrap">' + arrange + '<button class="btn btn-sm btn-light text-danger" data-cancel="' +
      l.id + '" title="Cancel this leave"><i class="bi bi-x-lg"></i></button></td></tr>';
  }).join("") || emptyRow(5, "No leave recorded."));
}

async function clickLeaveRow(event) {
  var button = event.target.closest("button");
  if (!button) return;
  if (button.dataset.cover) return openCover(button.dataset.cover);
  if (button.dataset.cancel && confirm("Cancel this leave? Its cover is removed too.")) {
    await api("DELETE", "/api/leaves/" + button.dataset.cancel);
    showMessage("Leave cancelled.", "success");
    if (coverLeave && String(coverLeave.id) === button.dataset.cancel) resetCard();
    await loadLeaves();
  }
}

startPage("admin", async function () {
  var faculty = await api("GET", "/api/faculty");
  document.getElementById("leaveFaculty").innerHTML = optionsHtml(faculty.map(function (f) {
    return { value: String(f.id), label: f.name + " (" + f.department + ")" };
  }), "", "Choose faculty");
  document.getElementById("leaveDate").value = localDate();

  on("findBtn", findSubstitutes);
  on("saveBtn", saveLeave);
  on("saveCoverBtn", saveCover);
  on("cancelCoverBtn", resetCard);
  on("leaveRows", clickLeaveRow);
  await loadLeaves();

  // leave.html?cover=12 opens the cover of that leave (link from the dashboard)
  var coverId = new URLSearchParams(window.location.search).get("cover");
  if (coverId) await openCover(coverId);
});
