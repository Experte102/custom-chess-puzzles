/* Task 010 set builder UX. Progressive enhancement only: form remains submittable without JS. */
(function () {
  "use strict";

  function parseThemes(value) {
    return String(value || "")
      .split(/[,\s]+/)
      .map(function (part) { return part.trim(); })
      .filter(function (part, index, arr) { return part.length > 0 && arr.indexOf(part) === index; });
  }

  function syncThemes(form) {
    var hidden = form.querySelector("[data-themes-hidden]");
    if (!hidden) return;
    var selected = [];
    form.querySelectorAll("[data-theme-checkbox]").forEach(function (box) {
      if (box.checked) selected.push(box.value);
    });
    var custom = form.querySelector("[data-custom-themes]");
    parseThemes(custom ? custom.value : "").forEach(function (theme) {
      if (selected.indexOf(theme) === -1) selected.push(theme);
    });
    hidden.value = selected.join(", ");
  }

  function prefillCustom(form) {
    var custom = form.querySelector("[data-custom-themes]");
    var hidden = form.querySelector("[data-themes-hidden]");
    if (!custom || !hidden) return;
    var known = {};
    form.querySelectorAll("[data-theme-checkbox]").forEach(function (box) {
      known[box.value] = true;
    });
    var extras = parseThemes(hidden.value).filter(function (theme) { return !known[theme]; });
    if (extras.length > 0 && !custom.value) custom.value = extras.join(", ");
  }

  function setPressed(groupSelector, activeButton) {
    if (!activeButton) return;
    var group = activeButton.closest("[role='group']");
    if (!group) return;
    group.querySelectorAll(groupSelector).forEach(function (button) {
      button.setAttribute("aria-pressed", button === activeButton ? "true" : "false");
    });
  }

  function syncRatingPressed(form) {
    var min = form.querySelector("#rating_min");
    var max = form.querySelector("#rating_max");
    if (!min || !max) return;
    var minVal = String(min.value || "");
    var maxVal = String(max.value || "");
    form.querySelectorAll("[data-rating-min],[data-rating-max]").forEach(function (button) {
      var bMin = String(button.getAttribute("data-rating-min") || "");
      var bMax = String(button.getAttribute("data-rating-max") || "");
      var match = bMin === minVal && bMax === maxVal;
      button.setAttribute("aria-pressed", match ? "true" : "false");
    });
  }

  function syncValuePressed(form, selector, inputSelector) {
    var input = form.querySelector(inputSelector);
    if (!input) return;
    var val = String(input.value || "");
    form.querySelectorAll(selector).forEach(function (button) {
      var target = String(button.getAttribute(selector.replace("[", "").replace("]", "")) || "");
      button.setAttribute("aria-pressed", target === val ? "true" : "false");
    });
  }

  function randomSeed() {
    if (window.crypto && window.crypto.getRandomValues) {
      var buf = new Uint32Array(1);
      window.crypto.getRandomValues(buf);
      return String(buf[0]);
    }
    return String(Math.floor(Math.random() * 2147483647));
  }

  document.querySelectorAll("[data-set-form]").forEach(function (form) {
    prefillCustom(form);
    syncThemes(form);

    form.querySelectorAll("[data-theme-checkbox]").forEach(function (box) {
      box.addEventListener("change", function () { syncThemes(form); });
    });
    var custom = form.querySelector("[data-custom-themes]");
    if (custom) custom.addEventListener("input", function () { syncThemes(form); });
    form.addEventListener("submit", function () { syncThemes(form); });

    form.querySelectorAll("[data-preset-count]").forEach(function (button) {
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", function () {
        var input = form.querySelector("#count");
        if (input) input.value = button.getAttribute("data-preset-count") || "";
        syncValuePressed(form, "[data-preset-count]", "#count");
      });
    });
    var count = form.querySelector("#count");
    if (count) count.addEventListener("input", function () { syncValuePressed(form, "[data-preset-count]", "#count"); });
    syncValuePressed(form, "[data-preset-count]", "#count");

    form.querySelectorAll("[data-rating-min],[data-rating-max]").forEach(function (button) {
      if (button.hasAttribute("data-preset-count") || button.hasAttribute("data-preset-mastery")) return;
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", function () {
        var min = form.querySelector("#rating_min");
        var max = form.querySelector("#rating_max");
        if (min) min.value = button.getAttribute("data-rating-min") || "";
        if (max) max.value = button.getAttribute("data-rating-max") || "";
        syncRatingPressed(form);
      });
    });
    ["#rating_min", "#rating_max"].forEach(function (id) {
      var input = form.querySelector(id);
      if (input) input.addEventListener("input", function () { syncRatingPressed(form); });
    });
    syncRatingPressed(form);

    form.querySelectorAll("[data-preset-mastery]").forEach(function (button) {
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", function () {
        var input = form.querySelector("#mastery_target");
        if (input) input.value = button.getAttribute("data-preset-mastery") || "";
        syncValuePressed(form, "[data-preset-mastery]", "#mastery_target");
      });
    });
    var mastery = form.querySelector("#mastery_target");
    if (mastery) mastery.addEventListener("input", function () { syncValuePressed(form, "[data-preset-mastery]", "#mastery_target"); });
    syncValuePressed(form, "[data-preset-mastery]", "#mastery_target");

    var random = form.querySelector("[data-random-seed]");
    if (random) random.addEventListener("click", function () {
      var input = form.querySelector("#seed");
      if (input) input.value = randomSeed();
    });
  });
})();
