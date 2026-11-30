/* clashes.html - double bookings and warnings for the whole timetable.
   Data: GET /api/clashes */

var CLASH_BADGES = { "Faculty clash": "Faculty", "Room clash": "Room", "Section clash": "Section" };

async function loadClashes() {
  var report = await api("GET", "/api/clashes");
  var count = function (type) { return report.clashes.filter(function (c) { return c.type === type; }).length; };

  setText("statFaculty", count("Faculty clash"));
  setText("statRoom", count("Room clash"));
  setText("statSection", count("Section clash"));
  setText("statWarnings", report.warningCount);

  setHtml("clashRows", report.clashes.map(function (c) {
    // "Fix" opens the timetable of the faculty / room / section involved
    return '<tr><td><span class="badge text-bg-danger">' + esc(CLASH_BADGES[c.type]) + "</span></td><td>" +
      esc(c.day) + "</td><td>P" + c.period + "</td><td>" + esc(c.details) + '</td><td><a class="btn btn-sm btn-light" href="timetable.html?' +
      c.kind + "=" + c.id + '">Fix</a></td></tr>';
  }).join("") || emptyRow(5, "No clashes. Every faculty, room and section has at most one class at a time."));

  setHtml("warningList", report.warnings.map(function (w) {
    return '<div class="warn-item"><b>' + esc(w.type) + "</b> - " + esc(w.details) + "</div>";
  }).join("") || '<div class="ok-item mb-0">No warnings.</div>');
}

startPage("admin", async function () {
  on("recheckBtn", async function () {
    await loadClashes();
    showMessage("Checked again.", "success");
  });
  await loadClashes();
});
