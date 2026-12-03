/* crud.js - list / search / add / edit / delete, shared by the four
   "Manage" pages (faculty, subjects, rooms, sections).

   Each page calls setupCrud({...}) with:
     resource   "faculty" -> uses /api/faculty
     columns    number of table columns (for the "empty" row)
     emptyText  shown when the list is empty
     rowCells(item)   HTML for the <td>s of one row (without the buttons)
     defaults()       form values for a new item
     toForm(item)     form values for editing an item   (optional)
     toBody(data, editingId)  turn the form values into the API body (optional)
     onOpen(item)     run after the form is filled      (optional)

   Page HTML needs: #searchBox, #searchBtn, #addBtn, #rows (tbody),
   #addModal with the form inputs, and #saveBtn. */

function setupCrud(config) {
  var items = [];
  var editingId = null;
  var formBox = document.querySelector("#addModal .modal-body");
  var titleBox = document.querySelector("#addModal .modal-title");
  var baseTitle = titleBox.textContent;

  async function load() {
    var search = document.getElementById("searchBox").value.trim();
    var url = "/api/" + config.resource + (search ? "?search=" + encodeURIComponent(search) : "");
    items = await api("GET", url);
    render();
  }

  function render() {
    var html = items.map(function (item) {
      return "<tr>" + config.rowCells(item) +
        '<td class="text-end text-nowrap">' +
        '<button class="btn btn-sm btn-light" data-edit="' + item.id + '" title="Edit"><i class="bi bi-pencil"></i></button> ' +
        '<button class="btn btn-sm btn-light text-danger" data-delete="' + item.id + '" title="Delete"><i class="bi bi-trash"></i></button>' +
        "</td></tr>";
    }).join("");
    setHtml("rows", html || emptyRow(config.columns, config.emptyText));
  }

  function find(id) {
    return items.find(function (item) { return String(item.id) === String(id); });
  }

  function open(item) {
    editingId = item ? item.id : null;
    titleBox.textContent = (item ? "Edit " : "Add ") + baseTitle.toLowerCase();
    fillForm(formBox, item ? (config.toForm ? config.toForm(item) : item) : config.defaults());
    if (config.onOpen) config.onOpen(item);
    modal("addModal").show();
  }

  async function save() {
    var data = readForm(formBox);
    var body = config.toBody ? config.toBody(data, editingId) : data;
    if (editingId) {
      await api("PUT", "/api/" + config.resource + "/" + editingId, body);
    } else {
      await api("POST", "/api/" + config.resource, body);
    }
    modal("addModal").hide();
    showMessage("Saved.", "success");
    await load();
  }

  async function remove(item) {
    var name = item.name || item.code;
    if (!confirm("Delete " + name + "?")) return;
    await api("DELETE", "/api/" + config.resource + "/" + item.id);
    showMessage(name + " deleted.", "success");
    await load();
  }

  // Edit / Delete buttons in the table (one listener for all rows)
  on("rows", function (event) {
    var button = event.target.closest("button");
    if (!button) return;
    if (button.dataset.edit) open(find(button.dataset.edit));
    if (button.dataset.delete) return remove(find(button.dataset.delete));
  });
  on("addBtn", function () { open(null); });
  on("saveBtn", save);
  on("searchBtn", load);
  on("searchBox", function (event) { if (event.key === "Enter") return load(); }, "keydown");

  return { load: load };
}
