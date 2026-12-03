/* settings.html - periods (time slots) and working days. Read-only for now.
   Data: GET /api/settings */

var ALL_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

startPage("admin", async function () {
  var settings = await api("GET", "/api/settings");

  // a break row goes after the period it follows
  var breakAfter = {};
  settings.breaks.forEach(function (b) { breakAfter[b.afterPeriod] = b.label; });

  setHtml("periodRows", settings.periods.map(function (p) {
    var days = settings.days.filter(function (d) { return settings.dayPeriods[d].indexOf(p.no) >= 0; });
    var dayText = days.length === settings.days.length ? "All days" : days.map(shortDay).join(", ");
    var row = "<tr><td>" + esc(p.label) + '</td><td><input type="time" class="form-control form-control-sm" value="' +
      esc(p.start) + '" disabled></td><td><input type="time" class="form-control form-control-sm" value="' +
      esc(p.end) + '" disabled></td><td><small>' + esc(dayText) + "</small></td></tr>";
    if (breakAfter[p.no]) {
      row += '<tr class="table-light"><td colspan="4" class="small text-muted"><i class="bi bi-cup-hot me-1"></i>' +
        esc(breakAfter[p.no]) + "</td></tr>";
    }
    return row;
  }).join(""));

  setHtml("dayList", ALL_DAYS.map(function (day) {
    var working = settings.days.indexOf(day) >= 0;
    return '<div class="form-check"><input class="form-check-input" type="checkbox" disabled' +
      (working ? " checked" : "") + "> " + esc(day) +
      (working ? ' <small class="text-muted">(' + settings.dayPeriods[day].length + " periods)</small>" : "") + "</div>";
  }).join(""));
});
