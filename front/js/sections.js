/* manage-sections.html - list, search, add, edit and delete sections.
   Data: /api/sections, dropdowns from /api/options, /api/rooms, /api/subjects */

startPage("admin", async function () {
  var options = await api("GET", "/api/options");
  var rooms = await api("GET", "/api/rooms");
  var subjects = await api("GET", "/api/subjects");

  var form = document.querySelector("#addModal .modal-body");
  form.querySelector('[name="department"]').innerHTML = optionsHtml(options.departments);
  form.querySelector('[name="homeRoomId"]').innerHTML = optionsHtml(
    rooms.filter(function (r) { return r.type === "Classroom"; })
         .map(function (r) { return { value: String(r.id), label: r.name + " (" + r.capacity + " seats)" }; }),
    "", "Any free classroom");
  form.querySelector('[name="subjectIds"]').innerHTML = optionsHtml(subjects.map(function (s) {
    return { value: String(s.id), label: s.code + " - " + s.name };
  }));

  var page = setupCrud({
    resource: "sections",
    columns: 7,
    emptyText: "No sections found.",
    rowCells: function (s) {
      return "<td><b>" + esc(s.name) + "</b></td><td>" + esc(s.department) + "</td><td>" + s.year +
        "</td><td>" + s.strength + "</td><td>" + esc(s.homeRoom || "-") + '</td><td><small>' +
        esc(s.subjects.join(", ")) + '<br><span class="text-muted">' + s.theoryPeriods + " theory + " +
        s.labPeriods + " lab hrs / week</span></small></td>";
    },
    defaults: function () {
      return { name: "", department: options.departments[0], year: "1", strength: 60, homeRoomId: "", subjectIds: [] };
    },
    toForm: function (s) {
      return Object.assign({}, s, { year: String(s.year), homeRoomId: String(s.homeRoomId || ""),
                                    subjectIds: s.subjectIds.map(String) });
    },
    toBody: function (data, editingId) {
      // new section with no subjects chosen: the backend uses the department's usual list
      if (!editingId && !data.subjectIds.length) delete data.subjectIds;
      return data;
    }
  });
  await page.load();
});
