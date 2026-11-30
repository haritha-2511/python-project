/* workload.html - teaching hours of every faculty compared with their maximum.
   Data: GET /api/workload[?department=], CSV from /api/workload/csv */

function departmentQuery() {
  var dept = document.getElementById("deptFilter").value;
  return dept ? "?department=" + encodeURIComponent(dept) : "";
}

async function loadWorkload() {
  var data = await api("GET", "/api/workload" + departmentQuery());
  var rows = data.faculty;
  var total = rows.reduce(function (sum, w) { return sum + w.total; }, 0);

  setText("statTotal", total);
  setText("statAverage", rows.length ? (total / rows.length).toFixed(1) : 0);
  setText("statOver", data.summary.Overloaded);
  setText("statUnder", data.summary.Underloaded);

  setHtml("workloadRows", rows.map(function (w) {
    return '<tr><td><a href="timetable.html?faculty=' + w.facultyId + '" class="text-decoration-none">' + esc(w.name) +
      "</a></td><td>" + esc(w.department) + '</td><td class="text-center">' + w.theory +
      '</td><td class="text-center">' + w.lab + '</td><td class="text-center"><b>' + w.total +
      '</b></td><td class="text-center">' + w.max + '</td><td style="min-width:120px">' +
      progressBar(w.utilisation, w.status) + '<small class="text-muted">' + w.utilisation + "%</small></td><td>" +
      statusBadge(w.status) + "</td></tr>";
  }).join("") || emptyRow(8, "No faculty in this department."));
}

startPage("admin", async function () {
  var options = await api("GET", "/api/options");
  document.getElementById("deptFilter").innerHTML = optionsHtml(options.departments, "", "All departments");
  on("filterBtn", loadWorkload);
  on("deptFilter", loadWorkload, "change");
  on("csvBtn", function () { download("/api/workload/csv" + departmentQuery()); });
  await loadWorkload();
});
