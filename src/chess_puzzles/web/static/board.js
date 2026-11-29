// Local, dependency-free click-to-move helper for the solve page.
(function () {
  "use strict";

  var board = document.querySelector(".board[data-fen]");
  var form = document.getElementById("move-form");
  var moveInput = document.getElementById("move-input");
  if (!board || !form || !moveInput) {
    return;
  }

  var squares = Array.prototype.slice.call(board.querySelectorAll("[data-square]"));
  var ownColor = board.getAttribute("data-player-color");
  var selected = null;

  function clearSelection() {
    squares.forEach(function (square) {
      square.classList.remove("selected");
    });
    selected = null;
  }

  squares.forEach(function (square) {
    square.addEventListener("click", function () {
      var name = square.getAttribute("data-square");
      var occupied = square.getAttribute("data-piece") === "1";

      if (selected === null) {
        if (!occupied) {
          return;
        }
        selected = name;
        square.classList.add("selected");
        return;
      }
      if (name === selected) {
        clearSelection();
        return;
      }
      if (occupied && square.getAttribute("data-color") === ownColor) {
        clearSelection();
        selected = name;
        square.classList.add("selected");
        return;
      }
      moveInput.value = selected + name;
      form.submit();
    });
  });

  form.addEventListener("submit", function () {
    var text = document.getElementById("text-move");
    if (text && text.value.trim() && !moveInput.value) {
      moveInput.value = text.value.trim();
    }
  });
})();
