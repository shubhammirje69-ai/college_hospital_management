/* CHMS Client-Side Interactions: Sidebar, Toasts, Confirm Dialogs, Loading States */

document.addEventListener("DOMContentLoaded", () => {
  // Sidebar toggle (desktop collapse / mobile drawer)
  const sidebarToggle = document.getElementById("sidebarToggleBtn");
  const mobileBackdrop = document.getElementById("mobileSidebarBackdrop");

  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", () => {
      if (window.innerWidth < 992) {
        document.body.classList.toggle("sidebar-mobile-open");
      } else {
        document.body.classList.toggle("sidebar-collapsed");
        try {
          localStorage.setItem(
            "chms_sidebar_collapsed",
            document.body.classList.contains("sidebar-collapsed") ? "1" : "0"
          );
        } catch (e) {}
      }
    });
  }

  if (mobileBackdrop) {
    mobileBackdrop.addEventListener("click", () => {
      document.body.classList.remove("sidebar-mobile-open");
    });
  }

  try {
    if (
      window.innerWidth >= 992 &&
      localStorage.getItem("chms_sidebar_collapsed") === "1"
    ) {
      document.body.classList.add("sidebar-collapsed");
    }
  } catch (e) {}

  // Initialize Bootstrap toasts
  document.querySelectorAll(".toast").forEach((toastEl) => {
    const toast = new bootstrap.Toast(toastEl, { delay: 5000 });
    toast.show();
  });

  // Loading indicator on submit buttons
  document.querySelectorAll("form[data-loading]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector('button[type="submit"], input[type="submit"]');
      if (btn && !btn.dataset.submitted) {
        btn.dataset.submitted = "1";
        if (btn.tagName === "BUTTON") {
          btn.dataset.origHtml = btn.innerHTML;
          btn.innerHTML =
            '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Processing...';
        }
        btn.disabled = true;
      }
    });
  });

  // Confirmation dialogs for sensitive actions
  document.querySelectorAll("[data-confirm]").forEach((el) => {
    el.addEventListener("click", (ev) => {
      const msg = el.getAttribute("data-confirm") || "Are you sure you want to proceed?";
      if (!window.confirm(msg)) {
        ev.preventDefault();
      }
    });
  });
});
