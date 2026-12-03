/* =========================================================
   app.js - shared code used by every page.
   Each page also has its own small file (js/faculty.js,
   js/timetable.js, ...) that loads and shows that page's data.

   Main helpers:
     api(method, url, body)   talk to the Flask backend (JSON)
     showMessage(text, type)  pop-up in the bottom right corner
     esc(text)                make text safe to put into innerHTML
     startPage(role, fn)      check login, then run the page code
   ========================================================= */


/* ---------------------------------------------------------
   1. Talking to the backend
   api("GET", "/api/faculty")              -> the data
   api("POST", "/api/faculty", {name: ...}) -> the saved row
   If the server says "ok: false" the message is shown in the
   pop-up and the promise fails (so the next lines do not run).
   --------------------------------------------------------- */
async function api(method, url, body) {
  var options = { method: method, headers: {}, credentials: "same-origin" };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  var response;
  try {
    response = await fetch(url, options);
  } catch (e) {
    throw stopError("Cannot reach the server. Is 'python app.py' running?");
  }

  var json = null;
  try { json = await response.json(); } catch (e) { /* not JSON */ }

  // not logged in (or the session ended): go to the login page
  if (response.status === 401 && url !== "/api/login") {
    window.location.href = "index.html";
    throw stopError("Please log in first.", true);
  }
  if (!response.ok || !json || !json.ok) {
    throw stopError((json && json.message) || ("Server error " + response.status));
  }
  if (json.warnings && json.warnings.length) {
    showMessage(json.warnings.join("\n"), "warning");
  }
  return json.data;
}

// An error that has already been shown to the user
function stopError(message, silent) {
  if (!silent) showMessage(message, "error");
  var error = new Error(message);
  error.shown = true;
  return error;
}

// Runs an async function from a click; errors are already shown by api()
function run(fn) {
  return function (event) {
    Promise.resolve(fn(event)).catch(function (error) {
      if (error.shown) return;           // api() already showed the message
      showMessage(error.message, "error");
      console.error(error);              // a real bug in the page code
    });
  };
}

// Connect a click (or other event) to a function: on("saveBtn", saveFaculty)
function on(id, handler, eventName) {
  var element = typeof id === "string" ? document.getElementById(id) : id;
  if (element) element.addEventListener(eventName || "click", run(handler));
}

// CSV downloads are normal links; the login cookie goes with them
function download(url) {
  window.location.href = url;
}


/* ---------------------------------------------------------
   2. Pop-up messages (uses .api-popup from style.css)
   type: "success" (green), "warning" (yellow), "error" (red)
   --------------------------------------------------------- */
var popupTimer = null;

function showMessage(text, type) {
  var box = document.getElementById("apiPopup");
  if (box == null) {
    box = document.createElement("div");
    box.id = "apiPopup";
    box.className = "api-popup";
    document.body.appendChild(box);
  }
  var colours = { success: "#10b981", warning: "#fbbf24", error: "#ef4444" };
  var icons = { success: "bi-check-circle-fill", warning: "bi-exclamation-triangle-fill", error: "bi-x-octagon-fill" };
  type = type || "success";
  box.style.borderLeftColor = colours[type];
  box.innerHTML = '<i class="bi ' + icons[type] + ' me-1"></i> ' + esc(text).replace(/\n/g, "<br>");
  box.classList.add("show");

  clearTimeout(popupTimer);
  popupTimer = setTimeout(function () { box.classList.remove("show"); }, type === "success" ? 3000 : 6000);
}

// Older pages called this. It now just shows what would happen.
function callBackend(api, message) {
  showMessage(message || api, "warning");
}


/* ---------------------------------------------------------
   3. Small helpers for building HTML
   --------------------------------------------------------- */
function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function setText(id, value) {
  var element = document.getElementById(id);
  if (element) element.textContent = value;
}

function setHtml(id, html) {
  var element = document.getElementById(id);
  if (element) element.innerHTML = html;
}

// One table row that spans all columns, e.g. "No faculty yet"
function emptyRow(columns, text) {
  return '<tr><td colspan="' + columns + '" class="text-center text-muted py-4">' + esc(text) + "</td></tr>";
}

// <option> list. items = [{value, label}] or plain strings
function optionsHtml(items, selected, firstLabel) {
  var html = firstLabel ? '<option value="">' + esc(firstLabel) + "</option>" : "";
  items.forEach(function (item) {
    var value = typeof item === "object" ? item.value : item;
    var label = typeof item === "object" ? item.label : item;
    var isSelected = Array.isArray(selected) ? selected.indexOf(value) >= 0 : String(value) === String(selected);
    html += '<option value="' + esc(value) + '"' + (isSelected ? " selected" : "") + ">" + esc(label) + "</option>";
  });
  return html;
}

// Coloured badge for workload status
function statusBadge(status) {
  var colour = { Overloaded: "danger", Optimal: "success", Underloaded: "warning" }[status] || "primary";
  return '<span class="badge bg-soft-' + colour + '">' + esc(status) + "</span>";
}

function progressBar(percent, status) {
  var colour = { Overloaded: "danger", Optimal: "success", Underloaded: "warning" }[status] || "primary";
  var width = Math.min(100, Math.max(0, percent));
  return '<div class="progress"><div class="progress-bar bg-' + colour + '" style="width:' + width + '%"></div></div>';
}

function initials(name) {
  var words = String(name || "").replace(/^(Dr|Mr|Ms|Mrs|Prof)\.?\s+/i, "").split(/\s+/).filter(Boolean);
  return ((words[0] || "?")[0] + (words.length > 1 ? words[words.length - 1][0] : "")).toUpperCase();
}

function shortDay(day) {
  return String(day).slice(0, 3);
}

// "2026-12-01" -> "01-12-2026"
function showDate(isoDate) {
  var parts = String(isoDate).split("-");
  return parts.length === 3 ? parts[2] + "-" + parts[1] + "-" + parts[0] : isoDate;
}

// Today as "YYYY-MM-DD" in the computer's own time zone
function localDate() {
  var d = new Date();
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
}

// Today's weekday from the list of working days, or the first day at the weekend
function todayName(days) {
  var names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  var today = names[new Date().getDay()];
  return days.indexOf(today) >= 0 ? today : days[0];
}


/* ---------------------------------------------------------
   4. Forms inside pop-ups (Bootstrap modals)
   Inputs are found by their name="..." attribute.
   --------------------------------------------------------- */
function readForm(container) {
  var data = {};
  container.querySelectorAll("[name]").forEach(function (input) {
    if (input.multiple) {
      data[input.name] = Array.from(input.selectedOptions).map(function (o) { return o.value; });
    } else if (input.type === "checkbox") {
      data[input.name] = input.checked;
    } else {
      data[input.name] = input.value.trim();
    }
  });
  return data;
}

function fillForm(container, values) {
  container.querySelectorAll("[name]").forEach(function (input) {
    var value = values[input.name];
    if (input.multiple) {
      var chosen = (value || []).map(String);
      Array.from(input.options).forEach(function (o) { o.selected = chosen.indexOf(o.value) >= 0; });
    } else if (input.type === "checkbox") {
      input.checked = !!value;
    } else {
      input.value = value === undefined || value === null ? "" : value;
    }
  });
}

function modal(id) {
  return bootstrap.Modal.getOrCreateInstance(document.getElementById(id));
}


/* ---------------------------------------------------------
   5. Login, logout and the page start-up
   --------------------------------------------------------- */
var currentUser = null;

// Used only on index.html (form onsubmit="return login()")
function login() {
  var username = document.getElementById("username").value.trim();
  var password = document.getElementById("password").value;
  var role = document.getElementById("roleAdmin").checked ? "admin" : "faculty";
  var errorBox = document.getElementById("loginError");
  errorBox.classList.add("d-none");

  fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify({ username: username, password: password, role: role })
  })
    .then(function (response) { return response.json(); })
    .then(function (json) {
      if (json.ok) {
        window.location.href = json.data.role === "admin" ? "admin-dashboard.html" : "faculty-dashboard.html";
      } else {
        errorBox.textContent = json.message;
        errorBox.classList.remove("d-none");
      }
    })
    .catch(function () {
      errorBox.textContent = "Cannot reach the server. Is 'python app.py' running?";
      errorBox.classList.remove("d-none");
    });
  return false; // stops the form from reloading the page
}

function logout(event) {
  event.preventDefault();
  fetch("/api/logout", { method: "POST", credentials: "same-origin" })
    .finally(function () { window.location.href = "index.html"; });
}

// Shows the logged-in user's name in the top bar
function showUser(user, subtitle) {
  var nameBox = document.querySelector(".topbar .text-end");
  if (nameBox) {
    nameBox.innerHTML = "<b>" + esc(user.name) + '</b><br><span class="text-muted">' +
      esc(subtitle || (user.role === "admin" ? "Admin" : "Faculty")) + "</span>";
  }
  var avatar = document.querySelector(".topbar .avatar");
  if (avatar) avatar.textContent = user.role === "admin" ? "AD" : initials(user.name);
}

/* Every page (except the login page) starts with:
     startPage("admin", function (user) { ... load the page ... });
   It checks the login and sends the user to the right place if needed. */
function startPage(role, pageCode) {
  document.addEventListener("DOMContentLoaded", function () {
    // the Logout link in the sidebar
    document.querySelectorAll('.sidebar-footer a[href="index.html"]').forEach(function (link) {
      link.addEventListener("click", logout);
    });

    run(async function () {
      var user = await api("GET", "/api/me");
      if (user.role !== role) {
        window.location.href = user.role === "admin" ? "admin-dashboard.html" : "faculty-dashboard.html";
        return;
      }
      currentUser = user;
      showUser(user);
      await pageCode(user);
    })();
  });
}


/* ---------------------------------------------------------
   6. A simple weekly timetable table (Day x Period)
   Used on the faculty dashboard and on the reports page.
   settings: from /api/settings (days, periods, dayPeriods), or a
             /api/timetable answer (with "week" it also shows the dates)
   cellHtml(slot) -> what to show inside one filled cell
   --------------------------------------------------------- */
function timetableTable(settings, slots, cellHtml) {
  var html = '<table class="table table-bordered text-center small mb-0"><thead><tr><th>Day</th>';
  settings.periods.forEach(function (p) {
    html += "<th>" + esc(p.label) + '<br><small class="fw-normal">' + esc(p.start) + "</small></th>";
  });
  html += "</tr></thead><tbody>";

  settings.days.forEach(function (day) {
    var date = settings.week ? '<br><small class="text-muted">' + esc(showDate(settings.week.dates[day]).slice(0, 5)) + "</small>" : "";
    html += "<tr><td><b>" + esc(shortDay(day)) + "</b>" + date + "</td>";
    settings.periods.forEach(function (p) {
      if (settings.dayPeriods[day].indexOf(p.no) < 0) {
        html += '<td class="table-light"></td>';           // no class at this time on this day
        return;
      }
      var here = slots.filter(function (s) { return s.day === day && s.period === p.no; });
      if (!here.length) {
        html += "<td>-</td>";
      } else {
        var css = here.some(function (s) { return s.clash; }) ? "table-danger" :
                  here.some(function (s) { return s.onLeave; }) ? "table-warning" :
                  here.some(function (s) { return s.isCover; }) ? "table-info" :
                  here[0].slotType === "Library" ? "table-secondary" : "table-primary";
        html += '<td class="' + css + '">' + here.map(cellHtml).join("<hr class='my-1'>") + "</td>";
      }
    });
    html += "</tr>";
  });
  return html + "</tbody></table>";
}


/* ---------------------------------------------------------
   7. toggleMenu()
   On mobile the sidebar is hidden. The menu button (☰)
   calls this to show / hide it.
   --------------------------------------------------------- */
function toggleMenu() {
  document.getElementById("sidebar").classList.toggle("show");
}
