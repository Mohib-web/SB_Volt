/* ==========================================================================
   SB Volt - app.js (vanilla JavaScript, no frameworks)
   Each feature is a small function that only runs if its element is on the page:
     1. initSearch            - top-bar search filters table rows / cards
     2. initInvoiceModal      - Generate Invoice modal + live total preview
     3. initPaymentForm       - Record Payment: block amounts above the balance
     4. initInventoryModal    - Add / Update item modal
     5. initBookingForm       - new booking: customer card, service lines, live summary
     6. initPlaceholders      - any button with data-placeholder="..." shows that text in a toast
     7. initCharts            - Chart.js charts on the Reports page
     8. initLogin             - login page: show/hide password, empty-field check, spinner
   The server checks every rule again: JavaScript is only for fast feedback.
   ========================================================================== */
(function () {
  "use strict";

  /** 11000 -> "PKR 11,000" (same format as the Jinja `pkr` filter) */
  function pkr(amount) {
    return "PKR " + Math.round(amount).toLocaleString("en-US");
  }

  /** Read a whole number from an input; blank or invalid -> 0 */
  function toInt(input) {
    var n = parseInt(input.value, 10);
    return isNaN(n) ? 0 : n;
  }

  /* 1. SEARCH ------------------------------------------------------------- */
  function initSearch() {
    var input = document.querySelector("[data-search-input]");
    if (!input) return;

    // Rows of searchable tables and searchable cards on this page.
    var items = Array.prototype.slice.call(
      document.querySelectorAll("table[data-searchable] tbody tr, [data-searchable-cards] [data-search-item]")
    );
    var emptyMsg = document.querySelector("[data-empty-message]");

    input.addEventListener("input", function () {
      var term = input.value.trim().toLowerCase();
      var shown = 0;
      items.forEach(function (el) {
        var match = el.textContent.toLowerCase().indexOf(term) !== -1;
        el.hidden = !match;
        if (match) shown++;
      });
      if (emptyMsg) emptyMsg.hidden = shown !== 0;
    });
  }

  /* 2. GENERATE INVOICE MODAL --------------------------------------------- */
  // One modal per page. The button that opens it carries the booking's data
  // (data-invoice-url, data-job-code, data-customer, data-lines-total).
  function initInvoiceModal() {
    var modal = document.getElementById("invoiceModal");
    if (!modal) return;

    var form = modal.querySelector("[data-invoice-form]");
    var discount = form.querySelector("[data-discount]");
    var dueDate = form.querySelector("input[name='due_date']");
    var linesTotal = 0;

    function setText(selector, text) {
      modal.querySelector(selector).textContent = text;
    }

    // Live preview: Lines total - Discount = Invoice total
    function updatePreview() {
      var d = toInt(discount);
      var valid = d >= 0 && d <= linesTotal;
      discount.classList.toggle("is-invalid", !valid);
      discount.setAttribute("aria-invalid", String(!valid));
      setText("[data-preview='lines']", pkr(linesTotal));
      setText("[data-preview='discount']", "- " + pkr(Math.max(d, 0)));
      setText("[data-preview='total']", pkr(Math.max(linesTotal - Math.max(d, 0), 0)));
      return valid;
    }

    // Bootstrap fires show.bs.modal with the clicked button as relatedTarget.
    modal.addEventListener("show.bs.modal", function (event) {
      var btn = event.relatedTarget;
      if (!btn) return;
      linesTotal = parseInt(btn.dataset.linesTotal, 10) || 0;
      form.action = btn.dataset.invoiceUrl;  // POST -> CALL generate_invoice(...) on the server
      setText("[data-field='job-code']", btn.dataset.jobCode);
      setText("[data-field='customer']", btn.dataset.customer);
      discount.value = 0;
      discount.max = linesTotal;
      updatePreview();
    });

    discount.addEventListener("input", updatePreview);

    form.addEventListener("submit", function (event) {
      var ok = updatePreview();
      if (!dueDate.value) {
        dueDate.classList.add("is-invalid");
        ok = false;
      } else {
        dueDate.classList.remove("is-invalid");
      }
      if (!ok) event.preventDefault();   // stay in the modal and show the error
    });
  }

  /* 3. RECORD PAYMENT ----------------------------------------------------- */
  function initPaymentForm() {
    var form = document.querySelector("[data-payment-form]");
    if (!form) return;
    var balance = parseInt(form.dataset.balance, 10) || 0;
    var amount = form.querySelector("input[name='amount']");

    function check() {
      var a = toInt(amount);
      var valid = a >= 1 && a <= balance;   // never more than the balance
      amount.classList.toggle("is-invalid", !valid && amount.value !== "");
      amount.setAttribute("aria-invalid", String(!valid));
      return valid;
    }

    amount.addEventListener("input", check);
    form.addEventListener("submit", function (event) {
      if (!check()) {
        amount.classList.add("is-invalid");
        amount.focus();
        event.preventDefault();
      }
    });
  }

  /* 4. INVENTORY ADD / UPDATE MODAL --------------------------------------- */
  function initInventoryModal() {
    var modal = document.getElementById("itemModal");
    if (!modal) return;
    var form = modal.querySelector("[data-item-form]");
    var title = modal.querySelector("[data-item-title]");

    modal.addEventListener("show.bs.modal", function (event) {
      var raw = event.relatedTarget && event.relatedTarget.dataset.item;
      var item = raw ? JSON.parse(raw) : null;   // empty = Add a new item
      form.reset();
      form.elements.item_id.value = item ? item.id : "";
      title.textContent = item ? "Update " + item.name : "Add item";
      if (item) {
        ["name", "category", "supplier", "stock", "unit", "reorder_level", "unit_cost"].forEach(function (key) {
          form.elements[key].value = item[key];
        });
      }
    });
  }

  /* 5. NEW BOOKING FORM --------------------------------------------------- */
  // Customer address copy + Customer card, repeatable service lines with line
  // totals, and the live Booking summary. The server validates everything again
  // and saves the booking and its lines in one transaction.
  function initBookingForm() {
    var form = document.querySelector("[data-booking-form]");
    if (!form) return;

    var customer = form.querySelector("[data-customer-select]");
    var address = form.querySelector("textarea[name='address']");
    var dateInput = form.querySelector("[data-booking-date]");
    var techSelect = form.querySelector("[data-booking-tech]");
    var linesBox = form.querySelector("[data-lines]");
    var template = form.querySelector("[data-line-template]");
    var linesTotalEl = form.querySelector("[data-lines-total]");
    var sum = function (key) { return document.querySelector("[data-sum='" + key + "']"); };
    var sumLines = document.querySelector("[data-sum-lines]");
    var rowCounter = linesBox.querySelectorAll("[data-line]").length;
    var lastAuto = "";

    /** 4500 -> "PKR 4,500", 4500.5 -> "PKR 4,500.50" */
    function money(n) {
      var whole = Math.round(n * 100) % 100 === 0;
      return "PKR " + n.toLocaleString("en-US", {
        minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2
      });
    }

    function el(tag, className, text) {
      var node = document.createElement(tag);
      if (className) node.className = className;
      if (text !== undefined) node.textContent = text;
      return node;
    }

    // ---- Customer: address + card ----
    function showCustomer() {
      var opt = customer.options[customer.selectedIndex];
      var chosen = opt && opt.value;
      document.querySelector("[data-customer-empty]").hidden = !!chosen;
      document.querySelector("[data-customer-details]").hidden = !chosen;
      if (!chosen) return;
      ["name", "phone", "address", "bookings"].forEach(function (key) {
        document.querySelector("[data-cust='" + key + "']").textContent = opt.dataset[key] || "-";
      });
    }
    customer.addEventListener("change", function () {
      var opt = customer.options[customer.selectedIndex];
      var newAddress = opt ? opt.dataset.address || "" : "";
      // Only overwrite the address if the user hasn't typed their own.
      if (address.value.trim() === "" || address.value === lastAuto) {
        address.value = newAddress;
        lastAuto = newAddress;
      }
      showCustomer();
    });

    // ---- Service lines ----
    function rows() { return Array.prototype.slice.call(linesBox.querySelectorAll("[data-line]")); }

    function readRow(row) {
      var select = row.querySelector("[data-line-service]");
      var opt = select.options[select.selectedIndex];
      var qty = parseInt(row.querySelector("[data-line-qty]").value, 10);
      var priceInput = row.querySelector("[data-line-price]");
      var price = priceInput.value === "" ? parseFloat(opt.dataset.price || "") : parseFloat(priceInput.value);
      return {
        name: select.value ? opt.textContent.trim() : "",
        qty: isNaN(qty) ? 0 : qty,
        price: isNaN(price) ? 0 : price
      };
    }

    function updateTotals() {
      var total = 0;
      var listed = [];
      rows().forEach(function (row) {
        var line = readRow(row);
        var lineTotal = line.name && line.qty > 0 ? line.qty * line.price : 0;
        row.querySelector("[data-line-total]").textContent = money(lineTotal);
        if (line.name) {
          total += lineTotal;
          listed.push(line);
        }
      });
      linesTotalEl.textContent = money(total);
      sum("total").textContent = money(total);

      sumLines.textContent = "";
      if (!listed.length) {
        sumLines.appendChild(el("li", "side-placeholder", "No services yet."));
      }
      listed.forEach(function (line) {
        var li = el("li");
        var what = el("span", "sum-line-name", line.name);
        what.appendChild(el("span", "sum-line-qty", line.qty + " × " + money(line.price)));
        li.appendChild(what);
        li.appendChild(el("span", "num", money(line.qty * line.price)));
        sumLines.appendChild(li);
      });
      // A single row cannot be removed (at least one service is required).
      var all = rows();
      all.forEach(function (row) { row.querySelector("[data-line-remove]").disabled = all.length === 1; });
    }

    function wireRow(row) {
      var select = row.querySelector("[data-line-service]");
      var price = row.querySelector("[data-line-price]");
      // Choosing a service fills in its base price (still editable).
      select.addEventListener("change", function () {
        var opt = select.options[select.selectedIndex];
        price.value = opt.dataset.price || "";
        row.classList.remove("has-error");
        select.classList.remove("is-invalid");
        updateTotals();
      });
      row.querySelector("[data-line-qty]").addEventListener("input", updateTotals);
      price.addEventListener("input", updateTotals);
      row.querySelector("[data-line-remove]").addEventListener("click", function () {
        var next = row.nextElementSibling || row.previousElementSibling;
        row.remove();
        updateTotals();
        if (next) next.querySelector("[data-line-service]").focus();
      });
    }

    rows().forEach(function (row) {
      // After a failed submit the server re-fills the rows; fill empty prices from the list.
      var select = row.querySelector("[data-line-service]");
      var price = row.querySelector("[data-line-price]");
      if (select.value && price.value === "") price.value = select.options[select.selectedIndex].dataset.price || "";
      wireRow(row);
    });

    form.querySelector("[data-line-add]").addEventListener("click", function () {
      var html = template.innerHTML.replace(/__i__/g, "n" + (rowCounter++));
      var holder = document.createElement("div");
      holder.innerHTML = html.trim();
      var row = holder.firstElementChild;
      linesBox.appendChild(row);
      wireRow(row);
      updateTotals();
      row.querySelector("[data-line-service]").focus();
    });

    // ---- Date + technician in the summary ----
    function showDate() {
      var v = dateInput.value;
      if (!v) { sum("date").textContent = "Not set"; return; }
      var d = new Date(v + "T00:00:00");
      sum("date").textContent = isNaN(d) ? v : d.toLocaleDateString("en-GB",
        { weekday: "short", day: "2-digit", month: "short", year: "numeric" });
    }
    function showTech() {
      var opt = techSelect.options[techSelect.selectedIndex];
      var assigned = !!techSelect.value;
      sum("tech").textContent = assigned ? opt.textContent.trim().replace(/\s*\(.*\)$/, "") : "Assign later";
      var status = assigned ? "Confirmed" : "Pending";
      var pill = el("span", "pill pill-" + status.toLowerCase(), status);
      sum("status").textContent = "";
      sum("status").appendChild(pill);
    }
    dateInput.addEventListener("input", showDate);
    techSelect.addEventListener("change", showTech);

    // "Assign" buttons in the Available technicians card pick that technician.
    document.querySelectorAll("[data-pick-tech]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        techSelect.value = btn.dataset.pickTech;
        showTech();
        techSelect.focus();
      });
    });

    showCustomer();
    showDate();
    showTech();
    updateTotals();
  }

  /* 6. PLACEHOLDER BUTTONS (data-placeholder="message" -> toast) ---------- */
  function initPlaceholders() {
    var toastEl = document.getElementById("appToast");
    if (!toastEl || !window.bootstrap) return;
    var toast = new bootstrap.Toast(toastEl, { delay: 4000 });
    var body = toastEl.querySelector("[data-toast-body]");

    document.querySelectorAll("[data-placeholder]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        body.textContent = btn.dataset.placeholder;
        toast.show();
      });
    });
  }

  /* 8. LOGIN: show/hide password, empty-field check, loading spinner ----- */
  // The username and password are checked on the server (user_accounts), which also
  // reads the role and picks the panel. The browser only catches empty fields.
  function initLogin() {
    var form = document.querySelector("[data-login-form]");
    if (!form) return;

    var errorBox = document.getElementById("loginError");
    var errorText = document.querySelector("[data-login-error-text]");
    var username = document.getElementById("username");
    var password = document.getElementById("password");
    var submit = form.querySelector("[data-login-submit]");
    var spinner = form.querySelector("[data-login-spinner]");
    var submitLabel = form.querySelector("[data-login-label]");

    function showError(message, field) {
      errorText.textContent = message;
      errorBox.hidden = false;
      [username, password].forEach(function (el) {
        el.classList.toggle("is-invalid", el === field || (field === "both"));
        el.setAttribute("aria-invalid", String(el === field || field === "both"));
      });
      if (field && field !== "both") field.focus(); else username.focus();
    }

    function clearError() {
      errorBox.hidden = true;
      [username, password].forEach(function (el) {
        el.classList.remove("is-invalid");
        el.removeAttribute("aria-invalid");
      });
    }

    // Show / hide password
    var toggle = form.querySelector("[data-password-toggle]");
    if (toggle) {
      var eye = toggle.querySelector("i");
      toggle.addEventListener("click", function () {
        var show = password.type === "password";
        password.type = show ? "text" : "password";
        toggle.setAttribute("aria-pressed", String(show));
        toggle.setAttribute("aria-label", show ? "Hide password" : "Show password");
        eye.className = show ? "bi bi-eye-slash" : "bi bi-eye";
      });
    }

    [username, password].forEach(function (el) {
      el.addEventListener("input", function () {
        if (!errorBox.hidden) clearError();
      });
    });

    function setLoading(on) {
      submit.disabled = on;
      spinner.hidden = !on;
      submitLabel.textContent = on ? "Signing in..." : "Sign in";
      submit.setAttribute("aria-busy", String(on));
    }

    form.addEventListener("submit", function (e) {
      var error = null;
      var field = null;

      if (!username.value.trim()) { error = "Enter your username."; field = username; }
      else if (!password.value) { error = "Enter your password."; field = password; }

      if (error) {
        e.preventDefault();
        showError(error, field);
        return;
      }
      clearError();
      setLoading(true);
    });

    // Coming back with the browser's Back button must not leave the button stuck.
    window.addEventListener("pageshow", function () { setLoading(false); });
  }

  /* 7. REPORT CHARTS (Chart.js) ------------------------------------------- */
  function initCharts() {
    var dataEl = document.getElementById("chartData");
    if (!dataEl || !window.Chart) return;
    var data = JSON.parse(dataEl.textContent);

    // Flat look: solid bars, light grid, no borders, our fonts and colours.
    var css = getComputedStyle(document.documentElement);
    var color = function (name) { return css.getPropertyValue(name).trim(); };
    Chart.defaults.font.family = "'Open Sans', 'Segoe UI', Arial, sans-serif";
    Chart.defaults.color = color("--sb-text");

    var common = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, border: { display: false } },
        y: { beginAtZero: true, grid: { color: color("--sb-line") }, border: { display: false } }
      }
    };

    var revenueCanvas = document.getElementById("revenueChart");
    if (revenueCanvas) {
      new Chart(revenueCanvas, {
        type: "bar",
        data: {
          labels: data.revenue.map(function (r) { return r.label; }),
          datasets: [{
            label: "Revenue received",
            data: data.revenue.map(function (r) { return r.amount; }),
            backgroundColor: color("--sb-primary"),
            borderRadius: 4,
            maxBarThickness: 46
          }]
        },
        options: Object.assign({}, common, {
          plugins: {
            legend: { display: false },
            tooltip: { callbacks: { label: function (ctx) { return pkr(ctx.parsed.y); } } }
          },
          scales: {
            x: common.scales.x,
            y: Object.assign({}, common.scales.y, {
              ticks: { callback: function (v) { return v >= 1000 ? (v / 1000) + "k" : v; } }
            })
          }
        })
      });
    }

    var techCanvas = document.getElementById("techChart");
    if (techCanvas) {
      new Chart(techCanvas, {
        type: "bar",
        data: {
          labels: data.technicians.map(function (t) { return t.name; }),
          datasets: [{
            label: "Completed jobs",
            data: data.technicians.map(function (t) { return t.count; }),
            backgroundColor: color("--sb-accent"),
            borderRadius: 4,
            maxBarThickness: 46
          }]
        },
        options: Object.assign({}, common, {
          scales: {
            x: common.scales.x,
            y: Object.assign({}, common.scales.y, { ticks: { precision: 0 } })
          }
        })
      });
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initSearch();
    initInvoiceModal();
    initPaymentForm();
    initInventoryModal();
    initBookingForm();
    initPlaceholders();
    initCharts();
    initLogin();
  });
})();
