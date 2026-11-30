/* faculty-dashboard.html - the logged-in faculty's own timetable, workload and leave.
   Data: GET /api/faculty/<id>, /api/workload/<id>, /api/timetable?faculty=<id>&week=<date>,
         GET / POST /api/leaves, DELETE /api/leaves/<id>
   The timetable is shown for a real week, so days on leave and extra cover classes appear. */

var me = null;          // the logged-in user
var weekDate = null;    // any date in the week shown on "My Timetable"

function greetingWord() {
  var hour = new Date().getHours();
  return hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
}

function addDays(isoDate, days) {
  var d = new Date(isoDate + "T00:00:00");
  d.setDate(d.getDate() + days);
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
}

// One class in "Today's classes"
function todayItem(s) {
  var note = "";
  if (s.isCover) note = ' <span class="tag bg-soft-info">cover for ' + esc(s.coverFor) + "</span>";
  if (s.onLeave) {
    note = s.substituteId
      ? ' <span class="tag bg-soft-warning">on leave · ' + esc(s.substitute) + " covers</span>"
      : ' <span class="tag bg-soft-danger">on leave · no cover yet</span>';
  }
  return '<div class="class-item"' + (s.onLeave ? ' style="opacity:.6"' : "") + '><div class="slot">P' + s.period +
    "</div><div><b>" + esc(s.subjectCode) + (s.slotType === "Lab" ? " Lab" : "") + "</b> · " + esc(s.section) + note +
    '<br><small class="text-muted">' + esc(s.room) + " · " + esc(s.timing) + "</small></div></div>";
}

// One cell in "My Timetable"
function myCell(s) {
  var html = esc(s.subjectCode) + (s.slotType === "Lab" ? " Lab" : "") + "<br>" + esc(s.section) +
    '<br><small class="text-muted">' + esc(s.room) + "</small>";
  if (s.isCover) html += '<br><span class="tag bg-soft-info">cover for ' + esc(s.coverFor) + "</span>";
  if (s.onLeave) html += '<br><span class="tag bg-soft-warning">on leave' + (s.substitute ? " · " + esc(s.substitute) : "") + "</span>";
  return html;
}

async function loadMyTimetable() {
  var timetable = await api("GET", "/api/timetable?faculty=" + me.facultyId + "&week=" + weekDate);
  setText("weekLabel", "Week " + showDate(timetable.week.start) + " to " + showDate(timetable.week.end));
  setHtml("myTimetable", timetable.slots.length
    ? timetableTable(timetable, timetable.slots, myCell)
    : '<div class="text-muted">No classes yet. The timetable has not been generated.</div>');
  return timetable;
}

async function loadMyData() {
  weekDate = localDate();
  var results = await Promise.all([
    api("GET", "/api/faculty/" + me.facultyId),
    api("GET", "/api/workload/" + me.facultyId),
    loadMyTimetable()
  ]);
  var profile = results[0], work = results[1], timetable = results[2];

  // top bar and greeting
  showUser(me, profile.designation || "Faculty");
  setText("deptName", "Department: " + profile.department);
  setText("greeting", greetingWord() + ", " + me.name + " 👋");

  // today: own classes (marked if on leave) and classes covered for others
  var today = todayName(timetable.days);
  var todays = timetable.slots.filter(function (s) { return s.day === today; })
                              .sort(function (a, b) { return a.period - b.period; });
  var teaching = todays.filter(function (s) { return !s.onLeave; });
  var onLeaveToday = todays.some(function (s) { return s.onLeave; });

  var freeCount = Object.keys(work.freePeriods).reduce(function (n, day) { return n + work.freePeriods[day].length; }, 0);
  var subjectCodes = {};
  work.subjectWise.forEach(function (s) { subjectCodes[s.subjectCode] = true; });
  setText("statHours", work.total);
  setText("statToday", teaching.length);
  setText("statSubjects", Object.keys(subjectCodes).length);
  setText("statFree", freeCount);

  setText("todayTitle", "Today's classes (" + today + " " + showDate(timetable.week.dates[today]) + ")" +
          (onLeaveToday ? " - you are on leave" : ""));
  setHtml("todayList", todays.map(todayItem).join("") ||
          '<div class="text-muted small py-2">No classes on ' + esc(today) + ".</div>");

  // my workload
  setHtml("myWorkload", "<b>" + work.total + " of " + work.max + " hours</b> used this week " +
    '<span class="ms-2">' + statusBadge(work.status) + "</span>" +
    '<div class="mt-2">' + progressBar(work.utilisation, work.status) + "</div>" +
    '<div class="small text-muted mt-2">Theory ' + work.theory + " hrs · Lab " + work.lab + " hrs · " +
    work.freeHours + " free hours in the week" +
    (work.coverThisWeek ? " · " + work.coverThisWeek + " cover class" + (work.coverThisWeek > 1 ? "es" : "") +
      " for absent colleagues this week" : "") + "</div>");
  setHtml("subjectRows", work.subjectWise.map(function (s) {
    return "<tr><td>" + esc(s.subjectCode) + " " + esc(s.subjectName) + "</td><td>" + esc(s.section) +
      '</td><td class="text-end">' + s.hours + (s.labHours ? ' <small class="text-muted">(' + s.labHours + " lab)</small>" : "") +
      "</td></tr>";
  }).join("") || emptyRow(3, "No classes assigned yet."));
}

async function loadMyLeaves() {
  var leaves = await api("GET", "/api/leaves");
  setHtml("myLeaves", leaves.map(function (l) {
    var subs = l.substitutes.map(function (s) {
      return "P" + s.period + " " + esc(s.section) + ": " + esc(s.substitute);
    }).join("<br>");
    var status = !l.classes ? "No classes that day"
      : l.uncovered ? l.covered + " of " + l.classes + " covered" : "All " + l.classes + " covered";
    return "<tr><td>" + esc(showDate(l.date)) + '<br><small class="text-muted">' + esc(l.day) + "</small></td><td>" +
      esc(l.reason) + "</td><td><small>" + esc(status) + (subs ? "<br>" + subs : "") + "</small></td>" +
      '<td><button class="btn btn-sm btn-light text-danger" data-cancel="' + l.id + '" title="Cancel"><i class="bi bi-x-lg"></i></button></td></tr>';
  }).join("") || emptyRow(4, "No leave applied."));
}

async function applyLeave() {
  var date = document.getElementById("leaveDate").value;
  if (!date) {
    showMessage("Choose a date.", "warning");
    return;
  }
  await api("POST", "/api/leaves", { date: date, reason: document.getElementById("leaveReason").value });
  showMessage("Leave applied. The office will arrange cover for your classes.", "success");
  await loadMyLeaves();
  await loadMyTimetable();
}

async function cancelLeave(event) {
  var button = event.target.closest("button[data-cancel]");
  if (!button || !confirm("Cancel this leave?")) return;
  await api("DELETE", "/api/leaves/" + button.dataset.cancel);
  showMessage("Leave cancelled.", "success");
  await loadMyLeaves();
  await loadMyTimetable();
}

startPage("faculty", async function (user) {
  me = user;
  document.getElementById("leaveDate").value = localDate();
  on("leaveBtn", applyLeave);
  on("myLeaves", cancelLeave);
  on("prevWeek", function () { weekDate = addDays(weekDate, -7); return loadMyTimetable(); });
  on("nextWeek", function () { weekDate = addDays(weekDate, 7); return loadMyTimetable(); });
  on("csvBtn", function () { download("/api/timetable/csv?faculty=" + me.facultyId); });
  await loadMyData();
  await loadMyLeaves();
});
