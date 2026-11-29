// Local, dependency-free click/drag move helper for the solve page.
// Legal destinations come from the server's data-moves attributes.
(function () {
  "use strict";

  var board = document.querySelector(".board[data-fen]");
  var form = document.getElementById("move-form");
  var moveInput = document.getElementById("move-input");
  var wrap = board ? board.parentElement : null;
  var chooser = document.getElementById("promotion-chooser");
  if (!board || !form || !moveInput) {
    return;
  }

  var squares = Array.prototype.slice.call(board.querySelectorAll("[data-square]"));
  var ownColor = board.getAttribute("data-player-color");
  var selected = null;
  var dragging = null;
  var pendingMove = null;

  function squareByName(name) {
    for (var index = 0; index < squares.length; index += 1) {
      if (squares[index].getAttribute("data-square") === name) {
        return squares[index];
      }
    }
    return null;
  }

  function movesFor(square) {
    return (square.getAttribute("data-moves") || "").split(/\s+/).filter(Boolean);
  }

  function clearHints() {
    squares.forEach(function (square) {
      square.classList.remove("selected", "legal-target", "legal-capture", "drag-over");
      square.removeAttribute("aria-pressed");
    });
  }

  function selectSquare(square) {
    clearHints();
    selected = square.getAttribute("data-square");
    square.classList.add("selected");
    square.setAttribute("aria-pressed", "true");
    movesFor(square).forEach(function (uci) {
      var target = squareByName(uci.slice(2, 4));
      if (!target) {
        return;
      }
      var capture = target.getAttribute("data-piece") === "1";
      target.classList.add(capture ? "legal-capture" : "legal-target");
    });
  }

  function legalMove(from, to) {
    var source = squareByName(from);
    if (!source || source.getAttribute("data-color") !== ownColor) {
      return null;
    }
    var moves = movesFor(source);
    for (var index = 0; index < moves.length; index += 1) {
      if (moves[index].slice(0, 4) === from + to) {
        return moves[index];
      }
    }
    return null;
  }

  function hideChooser() {
    if (chooser) {
      chooser.hidden = true;
    }
    pendingMove = null;
  }

  function submitMove(uci) {
    moveInput.value = uci;
    hideChooser();
    clearHints();
    selected = null;
    if (typeof form.requestSubmit === "function") {
      form.requestSubmit();
    } else {
      form.submit();
    }
  }

  function showChooser(from, to) {
    if (!chooser || !wrap || !squareByName(to)) {
      submitMove(from + to + "q");
      return;
    }
    pendingMove = from + to;
    chooser.hidden = false;
    var wrapRect = wrap.getBoundingClientRect();
    var squareRect = squareByName(to).getBoundingClientRect();
    chooser.style.left = squareRect.left - wrapRect.left + wrap.scrollLeft + "px";
    chooser.style.top = squareRect.bottom - wrapRect.top + wrap.scrollTop + 2 + "px";
    var firstButton = chooser.querySelector("[data-promotion-piece]");
    if (firstButton) {
      firstButton.focus();
    }
  }

  function tryMove(from, to) {
    var uci = legalMove(from, to);
    if (!uci) {
      clearHints();
      selected = null;
      return false;
    }
    if (uci.length === 5) {
      showChooser(from, to);
    } else {
      submitMove(uci);
    }
    return true;
  }

  squares.forEach(function (square) {
    var name = square.getAttribute("data-square");
    square.setAttribute("aria-pressed", "false");

    square.addEventListener("click", function () {
      if (chooser && !chooser.hidden) {
        return;
      }
      var ownPiece = square.getAttribute("data-piece") === "1"
        && square.getAttribute("data-color") === ownColor;
      if (!selected) {
        if (ownPiece) {
          selectSquare(square);
        }
        return;
      }
      if (name === selected) {
        clearHints();
        selected = null;
        return;
      }
      if (ownPiece) {
        selectSquare(square);
        return;
      }
      tryMove(selected, name);
    });

    square.addEventListener("dragstart", function (event) {
      if (square.getAttribute("data-color") !== ownColor) {
        event.preventDefault();
        return;
      }
      dragging = name;
      selectSquare(square);
      if (event.dataTransfer) {
        event.dataTransfer.setData("text/plain", name);
        event.dataTransfer.effectAllowed = "move";
      }
    });

    square.addEventListener("dragover", function (event) {
      if (!dragging || !legalMove(dragging, name)) {
        return;
      }
      event.preventDefault();
      if (event.dataTransfer) {
        event.dataTransfer.dropEffect = "move";
      }
      square.classList.add("drag-over");
    });

    square.addEventListener("dragleave", function () {
      square.classList.remove("drag-over");
    });

    square.addEventListener("drop", function (event) {
      if (!dragging) {
        return;
      }
      event.preventDefault();
      square.classList.remove("drag-over");
      var from = dragging;
      dragging = null;
      tryMove(from, name);
    });

    square.addEventListener("dragend", function () {
      dragging = null;
      squares.forEach(function (item) {
        item.classList.remove("drag-over");
      });
      clearHints();
      selected = null;
    });
  });

  if (chooser) {
    Array.prototype.slice
      .call(chooser.querySelectorAll("[data-promotion-piece]"))
      .forEach(function (button) {
        button.addEventListener("click", function () {
          if (pendingMove) {
            submitMove(pendingMove + button.getAttribute("data-promotion-piece"));
          }
        });
      });
  }

  board.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      hideChooser();
      clearHints();
      selected = null;
    }
  });

  form.addEventListener("submit", function () {
    var text = document.getElementById("text-move");
    if (text && text.value.trim() && !moveInput.value) {
      moveInput.value = text.value.trim();
    }
  });
})();
