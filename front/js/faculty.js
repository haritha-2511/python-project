/* manage-faculty.html - list, search, add, edit and delete faculty.
   Data: /api/faculty, dropdowns from /api/options and /api/subjects */

startPage("admin", async function () {
  var options = await api("GET", "/api/options");
  var subjects = await api("GET", "/api/subjects");

  var form = document.querySelector("#addModal .modal-body");
  form.querySelector('[name="department"]').innerHTML = optionsHtml(options.departments);
  form.querySelector('[name="subjectIds"]').innerHTML = optionsHtml(subjects.map(function (s) {
    return { value: String(s.id), label: s.code + " - " + s.name + " (" + s.department + ")" };
  }));

  var page = setupCrud({
    resource: "faculty",
    columns: 6,
    emptyText: "No faculty found. Press 'Add faculty' to add one.",
    rowCells: function (f) {
      var login = f.hasLogin ? ' <i class="bi bi-key text-success" title="Can sign in"></i>' : "";
      return "<td><b>" + esc(f.name) + "</b>" + login + '<br><small class="text-muted">' +
        esc(f.email || f.code) + "</small></td><td>" + esc(f.department) + "</td><td>" +
        esc(f.designation || "-") + "</td><td>" + f.maxHours + "</td><td><small>" +
        (f.subjects.length ? esc(f.subjects.join(", ")) : '<span class="text-danger">none</span>') + "</small></td>";
    },
    defaults: function () {
      return { name: "", email: "", department: options.departments[0], designation: "Assistant Professor",
               maxHours: 16, subjectIds: [], password: "" };
    },
    toForm: function (f) {
      return Object.assign({}, f, { subjectIds: f.subjectIds.map(String), password: "" });
    },
    toBody: function (data) {
      if (!data.password) delete data.password;    // empty = keep the old password
      return data;
    },
    onOpen: function (f) {
      setText("passwordHelp", f && f.hasLogin
        ? "This faculty can already sign in. Type a new password only to change it."
        : "Lets this faculty sign in with their email.");
    }
  });
  await page.load();
});
