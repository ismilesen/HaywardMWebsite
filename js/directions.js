(() => {
  "use strict";

  function toggleDirections(button) {
    const menu = button.nextElementSibling;

    document.querySelectorAll(".directions-menu").forEach((otherMenu) => {
      if (otherMenu !== menu) otherMenu.classList.remove("show");
    });

    menu.classList.toggle("show");
  }

  document.querySelectorAll(".directions-btn").forEach((button) => {
    button.addEventListener("click", () => toggleDirections(button));
  });

  document.addEventListener("click", (event) => {
    if (!event.target.closest(".directions-dropdown")) {
      document.querySelectorAll(".directions-menu").forEach((menu) => {
        menu.classList.remove("show");
      });
    }
  });
})();
