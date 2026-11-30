/* manage-subjects.html - list, search, add, edit and delete subjects.
   Data: /api/subjects, dropdowns from /api/options */

var TYPE_COLOURS = { "Theory": "primary", "Lab": "success", "Theory + Lab": "info" };

// Show only the inputs that fit the chosen type
function showTypeFields() {
  var type = document.getElementById("typeSelect").value;
  document.getElementById("hoursBox").classList.toggle("d-none", type === "Theory + Lab");
  document.getElementById("splitBox").classList.toggle("d-none", type !== "Theory + Lab");
  document.getElementById("labBox").classList.toggle("d-none", type === "Theory");
}

startPage("admin", async function () {
  var options = await api("GET", "/api/options");
  var form = document.querySelector("#addModal .modal-body");
  form.querySelector('[name="department"]').innerHTML = optionsHtml(options.departments);
  form.querySelector('[name="labType"]').innerHTML = optionsHtml(options.labTypes.filter(function (t) {
    return t.value !== "NONE";
  }));
  document.getElementById("typeSelect").addEventListener("change", showTypeFields);

  var page = setupCrud({
    resource: "subjects",
    columns: 6,
    emptyText: "No subjects found.",
    rowCells: function (s) {
      var hours = s.type === "Theory + Lab" ? s.theoryPeriods + " + " + s.labPeriods : s.hoursPerWeek;
      return "<td><b>" + esc(s.code) + "</b></td><td>" + esc(s.name) + '</td><td><span class="badge bg-soft-' +
        TYPE_COLOURS[s.type] + '">' + esc(s.type) + "</span></td><td>" + esc(hours) + "</td><td>" +
        esc(s.department) + "</td>";
    },
    defaults: function () {
      return { code: "", name: "", type: "Theory", hoursPerWeek: 3, theoryPeriods: 2, labPeriods: 2,
               labType: "CLASSROOM", department: options.departments[0] };
    },
    toForm: function (s) {
      return Object.assign({}, s, { labType: s.labType === "NONE" ? "CLASSROOM" : s.labType });
    },
    toBody: function (data) {
      if (data.type === "Theory + Lab") {
        delete data.type;
        delete data.hoursPerWeek;
      } else {
        delete data.theoryPeriods;
        delete data.labPeriods;
      }
      return data;
    },
    onOpen: showTypeFields
  });
  await page.load();
});
