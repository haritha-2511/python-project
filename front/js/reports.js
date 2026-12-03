/* reports.html - every section / faculty / room timetable, ready to print.
   Data: GET /api/reports?type=, GET /api/settings, CSV from /api/reports/csv */

var settings = null;
var TITLES = { sections: "Section", faculty: "Faculty", rooms: "Room" };
var SEMESTER = "2026-27 (Odd Semester)";

// what to write in one cell for each kind of report
var CELL = {
  sections: function (s) { return s.slotType === "Library" ? "Library" : esc(s.subjectCode) + (s.slotType === "Lab" ? " Lab" : ""); },
  faculty: function (s) { return esc(s.subjectCode) + "<br>" + esc(s.section); },
  rooms: function (s) { return esc(s.subjectCode) + "<br>" + esc(s.section); }
};

async function loadReport() {
  var type = document.getElementById("reportType").value;
  setHtml("reportCards", '<div class="text-muted">Loading...</div>');
  var report = await api("GET", "/api/reports?type=" + type);

  // skip empty timetables (e.g. a lab nobody uses)
  var cards = report.timetables.filter(function (t) { return t.slots.length; }).map(function (t) {
    return '<div class="card mb-3" style="break-inside: avoid"><div class="card-header">' + TITLES[type] + " " +
      esc(t.name) + " · " + SEMESTER + '</div><div class="card-body table-responsive">' +
      timetableTable(settings, t.slots, CELL[type]) + "</div></div>";
  });
  setHtml("reportCards", cards.join("") ||
    '<div class="warn-item">No timetable yet. Open the <a href="timetable.html">Timetable Builder</a> and press <b>Generate timetable</b>.</div>');
}

startPage("admin", async function () {
  settings = await api("GET", "/api/settings");
  on("generateBtn", loadReport);
  on("reportType", loadReport, "change");
  on("csvBtn", function () { download("/api/reports/csv?type=" + document.getElementById("reportType").value); });
  await loadReport();
});
