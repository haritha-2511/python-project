/* manage-rooms.html - list, search, add, edit and delete rooms.
   Data: /api/rooms, lab kinds from /api/options */

function showLabFields() {
  var isLab = document.getElementById("typeSelect").value === "Lab";
  document.getElementById("usesBox").classList.toggle("d-none", !isLab);
}

startPage("admin", async function () {
  var options = await api("GET", "/api/options");
  var labLabels = {};
  options.labTypes.forEach(function (t) { labLabels[t.value] = t.label; });

  var form = document.querySelector("#addModal .modal-body");
  form.querySelector('[name="labUses"]').innerHTML = optionsHtml(options.labTypes.filter(function (t) {
    return t.value !== "NONE" && t.value !== "CLASSROOM";
  }));
  document.getElementById("typeSelect").addEventListener("change", showLabFields);

  var page = setupCrud({
    resource: "rooms",
    columns: 5,
    emptyText: "No rooms found.",
    rowCells: function (r) {
      var uses = r.labUses.map(function (u) { return labLabels[u] || u; }).join(", ");
      return "<td><b>" + esc(r.name) + "</b></td><td>" + esc(r.type) +
        (uses ? '<br><small class="text-muted">' + esc(uses) + "</small>" : "") +
        "</td><td>" + r.capacity + "</td><td>" + esc(r.building || "-") + "</td>";
    },
    defaults: function () {
      return { name: "", type: "Classroom", labUses: [], capacity: 60, building: "" };
    },
    onOpen: showLabFields
  });
  await page.load();
});
