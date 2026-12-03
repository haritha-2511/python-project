/* admin-dashboard.html - numbers, clash alerts, workload and today's classes.
   Data: GET /api/dashboard */

var SHOW_TODAY = 12;      // how many of today's classes to list
var SHOW_WORKLOAD = 8;    // how many faculty to list (busiest first)

startPage("admin", async function () {
  var data = await api("GET", "/api/dashboard");

  setText("statFaculty", data.counts.faculty);
  setText("statSubjects", data.counts.subjects);
  setText("statClasses", data.counts.classesPerWeek);
  setText("statClashes", data.counts.clashes);

  // clash alerts
  setText("clashBadge", data.clashes.length);
  if (!data.clashes.length) {
    setHtml("clashList", data.counts.classesPerWeek
      ? '<div class="ok-item"><i class="bi bi-check-circle me-1"></i>No clashes in the timetable.</div>'
      : '<div class="warn-item">The timetable is empty. Open the <a href="timetable.html">Timetable Builder</a> and press <b>Generate timetable</b>.</div>');
  } else {
    setHtml("clashList", data.clashes.slice(0, 5).map(function (c) {
      return '<div class="clash-item"><b>' + esc(c.type) + "</b> - " + esc(c.details) + "</div>";
    }).join("") + (data.clashes.length > 5 ? '<div class="small text-muted">and ' + (data.clashes.length - 5) + " more</div>" : ""));
  }

  // workload: busiest first
  var rows = data.workload.slice().sort(function (a, b) { return b.utilisation - a.utilisation; });
  setHtml("workloadRows", rows.length ? rows.slice(0, SHOW_WORKLOAD).map(function (w) {
    return "<tr><td>" + esc(w.name) + '</td><td style="width:45%">' + progressBar(w.utilisation, w.status) +
      "</td><td>" + w.total + " / " + w.max + " hrs</td></tr>";
  }).join("") : emptyRow(3, "No faculty yet. Add them on the Faculty page."));

  // classes this week that still need a substitute, grouped by leave
  setText("coverBadge", data.coverNeeded.length);
  if (!data.coverNeeded.length) {
    setHtml("coverList", '<div class="ok-item mb-0"><i class="bi bi-check-circle me-1"></i>Every class this week has a teacher.</div>');
  } else {
    var byLeave = {};
    data.coverNeeded.forEach(function (s) {
      (byLeave[s.leaveId] = byLeave[s.leaveId] || []).push(s);
    });
    setHtml("coverList", Object.keys(byLeave).map(function (leaveId) {
      var list = byLeave[leaveId];
      var first = list[0];
      return '<div class="warn-item"><b>' + esc(first.faculty) + "</b> - " + esc(first.day) + " " +
        esc(showDate(first.date)) + ": " + list.length + " class" + (list.length > 1 ? "es" : "") +
        ' <a href="leave.html?cover=' + leaveId + '" class="float-end">Arrange cover</a></div>';
    }).join(""));
  }

  // today's classes (staff on leave are marked)
  var today = data.today;
  // classes affected by leave first, so they are never hidden below the list limit
  today.classes.sort(function (a, b) {
    return (b.onLeave ? 1 : 0) - (a.onLeave ? 1 : 0) || a.period - b.period;
  });
  setText("todayTitle", "Today (" + today.day + " " + showDate(today.date) + ")");
  if (!today.classes.length) {
    setHtml("todayList", '<div class="text-muted small py-2">No classes on ' + esc(today.day) + ".</div>");
  } else {
    setHtml("todayList", today.classes.slice(0, SHOW_TODAY).map(function (s) {
      var teacher = esc(s.faculty);
      if (s.onLeave) {
        teacher = s.substituteId
          ? '<s>' + teacher + "</s> " + esc(s.substitute) + ' <span class="tag bg-soft-warning">cover</span>'
          : '<s>' + teacher + '</s> <span class="tag bg-soft-danger">on leave, needs cover</span>';
      }
      return '<div class="class-item"><div class="slot">P' + s.period + "</div><div><b>" + esc(s.subjectCode) +
        "</b> · " + esc(s.section) + '<br><small class="text-muted">' + teacher + " · " + esc(s.room) +
        "</small></div></div>";
    }).join("") + (today.classes.length > SHOW_TODAY
      ? '<div class="small text-muted py-2">and ' + (today.classes.length - SHOW_TODAY) +
        ' more - see the <a href="timetable.html">Timetable Builder</a></div>' : ""));
  }
});
