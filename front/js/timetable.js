/* timetable.html - view, generate and edit the weekly timetable.
   Data: GET /api/timetable?section= | faculty= | room=  [&week=YYYY-MM-DD]
         POST /api/timetable, PUT / DELETE /api/timetable/<id>
         POST /api/timetable/generate
   With a week date the grid shows that real week: dates, staff on leave and their cover.
   Without it, the plain weekly pattern is shown.
   The page can be opened as timetable.html?section=CSE-A&week=2026-12-01 (or faculty= / room=). */

var lists = { section: [], faculty: [], room: [] };
var subjects = [];
var workload = {};        // facultyId -> workload row
var view = null;          // the last loaded /api/timetable answer
var editing = null;       // {id, day, period} of the cell being edited

var VIEW_LABELS = { section: "Timetable", faculty: "Faculty timetable", room: "Room timetable" };

startPage("admin", async function () {
  await loadLists();
  chooseFromAddress();
  var params = new URLSearchParams(window.location.search);
  document.getElementById("weekDate").value = params.has("week") ? params.get("week") : localDate();
  on("weekDate", loadTimetable, "change");
  on("prevWeek", function () { return moveWeek(-7); });
  on("nextWeek", function () { return moveWeek(7); });
  on("patternBtn", function () {
    document.getElementById("weekDate").value = "";
    return loadTimetable();
  });
  on("viewBy", function () { fillViewItems(); return loadTimetable(); }, "change");
  on("loadBtn", loadTimetable);
  on("viewItem", loadTimetable, "change");
  on("csvBtn", function () {
    download("/api/timetable/csv?" + document.getElementById("viewBy").value + "=" +
             encodeURIComponent(document.getElementById("viewItem").value));     // the weekly pattern
  });
  on("generateBtn", generateTimetable);
  on("grid", clickCell);
  on("saveBtn", saveSlot);
  on("removeBtn", removeSlot);
  on(document.querySelector('#slotForm [name="sectionId"]'), fillSubjectOptions, "change");
  on(document.querySelector('#slotForm [name="subjectId"]'), fillFacultyOptions, "change");
  await loadTimetable();
});


/* ---------- lists for the dropdowns ---------- */
async function loadLists() {
  var results = await Promise.all([
    api("GET", "/api/sections"), api("GET", "/api/faculty"), api("GET", "/api/rooms"),
    api("GET", "/api/subjects"), api("GET", "/api/workload")
  ]);
  lists.section = results[0];
  lists.faculty = results[1];
  lists.room = results[2];
  subjects = results[3];
  workload = {};
  results[4].faculty.forEach(function (w) { workload[w.facultyId] = w; });

  var form = document.getElementById("slotForm");
  form.querySelector('[name="sectionId"]').innerHTML = optionsHtml(lists.section.map(function (s) {
    return { value: String(s.id), label: s.name };
  }));
  form.querySelector('[name="roomId"]').innerHTML = optionsHtml(lists.room.map(function (r) {
    return { value: String(r.id), label: r.name + " (" + r.type + ", " + r.capacity + " seats)" };
  }));
}

function fillViewItems(selected) {
  var kind = document.getElementById("viewBy").value;
  document.getElementById("viewItem").innerHTML = optionsHtml(lists[kind].map(function (item) {
    return { value: String(item.id), label: item.name };
  }), typeof selected === "string" ? selected : "");
}

// timetable.html?faculty=Ms.%20Priya%20Venkatesh -> choose that faculty
function chooseFromAddress() {
  var params = new URLSearchParams(window.location.search);
  var kinds = ["section", "faculty", "room"];
  for (var i = 0; i < kinds.length; i++) {
    var wanted = params.get(kinds[i]);
    if (!wanted) continue;
    var match = lists[kinds[i]].find(function (item) {
      return String(item.id) === wanted || item.name.toLowerCase() === wanted.toLowerCase();
    });
    if (match) {
      document.getElementById("viewBy").value = kinds[i];
      fillViewItems(String(match.id));
      return;
    }
  }
  fillViewItems();
}


/* ---------- show the timetable ---------- */
function weekValue() {
  return document.getElementById("weekDate").value;
}

// Move the week picker by a number of days (it starts at today when empty)
function moveWeek(days) {
  var input = document.getElementById("weekDate");
  var start = input.value ? new Date(input.value + "T00:00:00") : new Date();
  start.setDate(start.getDate() + days);
  input.value = start.getFullYear() + "-" + String(start.getMonth() + 1).padStart(2, "0") + "-" +
                String(start.getDate()).padStart(2, "0");
  return loadTimetable();
}

async function loadTimetable() {
  var kind = document.getElementById("viewBy").value;
  var id = document.getElementById("viewItem").value;
  if (!id) {
    setHtml("grid", '<tr><td class="day">Nothing to show. Add some ' + kind + "s first.</td></tr>");
    return;
  }
  var week = weekValue();
  view = await api("GET", "/api/timetable?" + kind + "=" + encodeURIComponent(id) +
                          (week ? "&week=" + week : ""));
  var when = view.week ? " · Week " + showDate(view.week.start) + " to " + showDate(view.week.end) : " · Weekly pattern";
  setText("gridTitle", VIEW_LABELS[kind] + " - " + view.name + when +
          (view.slots.length ? "" : "  (empty - press 'Generate timetable' or click a cell to add a class)"));
  document.getElementById("weekLegend").classList.toggle("d-none", !view.week);
  drawGrid();
  await drawClashes();
  drawHours();
}

function cellText(slot) {
  if (slot.slotType === "Library") return "<b>Library</b>" + esc(slot.section) + "<br>" + esc(slot.room);
  var lab = slot.slotType === "Lab" ? " Lab" : "";
  if (slot.isCover) {
    return "<b>" + esc(slot.subjectCode) + lab + "</b>" + esc(slot.section) + " · " + esc(slot.room) +
      '<br><span class="tag bg-soft-info">Cover for ' + esc(slot.coverFor) + "</span>";
  }
  var lines = {
    section: [slot.faculty, slot.room],
    faculty: [slot.section, slot.room],
    room: [slot.section, slot.faculty]
  }[view.view];
  var html = "<b>" + esc(slot.subjectCode) + lab + (slot.clash ? " ⚠" : "") + "</b>" + esc(lines[0]) + "<br>" + esc(lines[1]);
  if (slot.onLeave) {
    html += slot.substituteId
      ? '<br><span class="tag bg-soft-warning">' + esc(slot.faculty) + " on leave · cover: " + esc(slot.substitute) + "</span>"
      : '<br><span class="tag bg-soft-danger">' + esc(slot.faculty) + " on leave · needs cover</span>";
  }
  return html;
}

function cellClass(here) {
  if (!here.length) return "";
  if (here.some(function (s) { return s.clash; })) return "clash";
  if (here.some(function (s) { return s.onLeave && !s.substituteId; })) return "leave-open";
  if (here.some(function (s) { return s.onLeave; })) return "leave-covered";
  if (here.some(function (s) { return s.isCover; })) return "cover-duty";
  return "filled";
}

function drawGrid() {
  var html = "<tr><th></th>";
  view.periods.forEach(function (p) {
    html += "<th>" + esc(p.label) + "<small>" + esc(p.start) + "</small></th>";
  });
  html += "</tr>";

  view.days.forEach(function (day) {
    var date = view.week ? "<small>" + esc(showDate(view.week.dates[day]).slice(0, 5)) + "</small>" : "";
    html += '<tr><td class="day">' + esc(shortDay(day)) + date + "</td>";
    view.periods.forEach(function (p) {
      if (view.dayPeriods[day].indexOf(p.no) < 0) {
        html += '<td class="day text-muted fw-normal" title="No class at this time">-</td>';
        return;
      }
      var here = view.slots.filter(function (s) { return s.day === day && s.period === p.no; });
      // a cover class belongs to another teacher's timetable, so clicking it adds nothing here
      var own = here.filter(function (s) { return s.id; });
      html += '<td class="' + cellClass(here) + '" data-day="' + esc(day) + '" data-period="' + p.no + '"' +
        (own.length ? ' data-slot="' + own[0].id + '"' : "") +
        (here.length && !own.length ? " data-cover" : "") + ">" +
        here.map(cellText).join("<hr class='my-1'>") + "</td>";
    });
    html += "</tr>";
  });
  setHtml("grid", html);
}

async function drawClashes() {
  var report = await api("GET", "/api/clashes");
  var shown = {};
  view.slots.forEach(function (s) { shown[s.id] = true; });
  var mine = report.clashes.filter(function (c) {
    return c.slotIds.some(function (id) { return shown[id]; });
  });
  if (mine.length) {
    setHtml("clashPanel", mine.map(function (c) {
      return '<div class="clash-item">' + esc(c.details) + "</div>";
    }).join(""));
  } else {
    setHtml("clashPanel", '<div class="ok-item mb-0">No clashes here.' +
      (report.clashCount ? " (" + report.clashCount + ' elsewhere - see the <a href="clashes.html">Clash Report</a>)' : "") +
      "</div>");
  }
}

function drawHours() {
  if (view.view === "faculty") {
    var w = workload[view.id];
    setHtml("hoursPanel", w ? "<b>" + w.total + " of " + w.max + " hours</b> " + statusBadge(w.status) +
      '<div class="mt-2">' + progressBar(w.utilisation, w.status) + "</div>" : "");
    return;
  }
  if (!view.subjectHours) {
    setHtml("hoursPanel", '<span class="text-muted">Choose "View by Section" to see subject hours.</span>');
    return;
  }
  setHtml("hoursPanel", view.subjectHours.map(function (h) {
    var percent = h.required ? Math.round(h.assigned * 100 / h.required) : 100;
    // more than required is fine: the generator fills free periods with extra theory classes
    var colour = h.assigned === h.required ? "success" : h.assigned > h.required ? "info" : "warning";
    return esc(h.subjectCode) + ' <span class="float-end">' + h.assigned + " / " + h.required + "</span>" +
      '<div class="progress mb-2"><div class="progress-bar bg-' + colour + '" style="width:' +
      Math.min(100, percent) + '%"></div></div>';
  }).join("") || '<span class="text-muted">This section has no subjects.</span>');
}


/* ---------- add / edit / remove one class ---------- */
function clickCell(event) {
  var cell = event.target.closest("td[data-day]");
  if (!cell) return;
  if (cell.hasAttribute("data-cover")) {
    showMessage("This is a cover class for this week. Change it on the Staff Leave page.", "warning");
    return;
  }
  var slot = cell.dataset.slot && view.slots.find(function (s) { return String(s.id) === cell.dataset.slot; });
  var day = cell.dataset.day;
  var period = Number(cell.dataset.period);
  editing = { id: slot ? slot.id : null, day: day, period: period };

  var form = document.getElementById("slotForm");
  var values;
  if (slot) {
    values = { sectionId: slot.sectionId, subjectId: slot.subjectId, facultyId: slot.facultyId, roomId: slot.roomId };
  } else {
    var section = view.view === "section" ? view.id : lists.section[0] && lists.section[0].id;
    var sectionRow = lists.section.find(function (s) { return s.id === Number(section); });
    values = {
      sectionId: section,
      facultyId: view.view === "faculty" ? view.id : "",
      roomId: view.view === "room" ? view.id : (sectionRow ? sectionRow.homeRoomId : "")
    };
  }
  form.querySelector('[name="sectionId"]').value = String(values.sectionId || "");
  fillSubjectOptions(values.subjectId);
  fillFacultyOptions(values.facultyId);
  form.querySelector('[name="roomId"]').value = String(values.roomId || "");

  setText("slotTitle", (slot ? "Edit class - " : "Add class - ") + day + ", Period " + period);
  document.getElementById("removeBtn").classList.toggle("d-none", !slot);
  modal("slotModal").show();
}

// Subjects of the chosen section (plus the current one, if it is not in the list)
function fillSubjectOptions(selected) {
  var form = document.getElementById("slotForm");
  var section = lists.section.find(function (s) { return String(s.id) === form.querySelector('[name="sectionId"]').value; });
  var ids = section ? section.subjectIds : [];
  var list = subjects.filter(function (s) { return ids.indexOf(s.id) >= 0 || s.id === Number(selected); });
  form.querySelector('[name="subjectId"]').innerHTML = optionsHtml(list.map(function (s) {
    return { value: String(s.id), label: s.code + " - " + s.name + " (" + s.type + ")" };
  }), typeof selected === "number" || typeof selected === "string" ? String(selected) : "");
  fillFacultyOptions();
}

// All faculty; the ones who can teach the chosen subject come first
function fillFacultyOptions(selected) {
  var form = document.getElementById("slotForm");
  var select = form.querySelector('[name="facultyId"]');
  var keep = typeof selected === "number" || typeof selected === "string" ? String(selected) : select.value;
  var subjectId = Number(form.querySelector('[name="subjectId"]').value);
  var sorted = lists.faculty.slice().sort(function (a, b) {
    var canA = a.subjectIds.indexOf(subjectId) >= 0 ? 0 : 1;
    var canB = b.subjectIds.indexOf(subjectId) >= 0 ? 0 : 1;
    return canA - canB || a.name.localeCompare(b.name);
  });
  select.innerHTML = optionsHtml(sorted.map(function (f) {
    var w = workload[f.id];
    var hours = w ? " (" + w.total + "/" + w.max + " hrs)" : "";
    var tick = f.subjectIds.indexOf(subjectId) >= 0 ? "✓ " : "";
    return { value: String(f.id), label: tick + f.name + hours };
  }), keep);
}

async function saveSlot() {
  var body = readForm(document.getElementById("slotForm"));
  body.day = editing.day;
  body.period = editing.period;
  if (editing.id) {
    await api("PUT", "/api/timetable/" + editing.id, body);
  } else {
    await api("POST", "/api/timetable", body);
  }
  modal("slotModal").hide();
  showMessage("Class saved.", "success");
  await refresh();
}

async function removeSlot() {
  if (!confirm("Remove this class from the timetable?")) return;
  await api("DELETE", "/api/timetable/" + editing.id);
  modal("slotModal").hide();
  showMessage("Class removed.", "success");
  await refresh();
}

async function refresh() {
  var answer = await api("GET", "/api/workload");
  workload = {};
  answer.faculty.forEach(function (w) { workload[w.facultyId] = w; });
  await loadTimetable();
}


/* ---------- build the whole timetable automatically ---------- */
async function generateTimetable() {
  if (!confirm("Generate a new timetable for ALL sections?\n\nThis replaces the current timetable, " +
               "including classes added or changed by hand.")) return;
  var button = document.getElementById("generateBtn");
  var oldText = button.innerHTML;
  button.disabled = true;
  button.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Generating...';
  try {
    var result = await api("POST", "/api/timetable/generate");
    var lines = ["Timetable generated: " + result.savedPeriods + " periods saved."];
    if (result.unallocated.length) {
      lines.push(result.unallocated.length + " section-subjects have no faculty, e.g. " +
                 result.unallocated[0].section + " " + result.unallocated[0].code + ": " + result.unallocated[0].reason + ".");
    }
    if (result.problems.length) lines.push(result.problems.length + " problems, e.g. " + result.problems[0] + ".");
    showMessage(lines.join("\n"), result.unallocated.length || result.problems.length ? "warning" : "success");
    await refresh();
  } finally {
    button.disabled = false;
    button.innerHTML = oldText;
  }
}
