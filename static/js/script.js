document.addEventListener("DOMContentLoaded", function () {
  // 1. Mobile Menu Toggle
  const mobileMenuBtn = document.getElementById("mobileMenuBtn");
  const navLinks = document.getElementById("navLinks");

  if (mobileMenuBtn && navLinks) {
    mobileMenuBtn.addEventListener("click", function () {
      navLinks.classList.toggle("active");
    });
  }

  // 2. Auto-dismiss Flash Messages & Manual Close
  const alerts = document.querySelectorAll(".alert");
  alerts.forEach(function (alert) {
    const closeBtn = alert.querySelector(".alert-close");
    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        alert.style.transition = "opacity 0.3s ease, transform 0.3s ease";
        alert.style.opacity = "0";
        alert.style.transform = "translateY(-6px)";
        setTimeout(() => alert.remove(), 300);
      });
    }

    // Auto-dismiss after 5 seconds
    setTimeout(function () {
      if (document.body.contains(alert)) {
        alert.style.transition = "opacity 0.4s ease, transform 0.4s ease";
        alert.style.opacity = "0";
        alert.style.transform = "translateY(-6px)";
        setTimeout(() => alert.remove(), 400);
      }
    }, 5000);
  });

  // 3. Delete & Form Confirmations
  document.addEventListener("submit", function (e) {
    const form = e.target;
    const confirmMsg = form.getAttribute("data-confirm");
    if (confirmMsg) {
      const confirmed = window.confirm(confirmMsg);
      if (!confirmed) {
        e.preventDefault();
        return false;
      }
    }
  });

  // 4. Character Counter for Comment Box
  const commentBox = document.getElementById("commentBox");
  const charCounter = document.getElementById("charCounter");

  if (commentBox && charCounter) {
    const maxChars = parseInt(commentBox.getAttribute("maxlength") || "1000", 10);
    const updateCount = function () {
      const current = commentBox.value.length;
      charCounter.textContent = `${current} / ${maxChars} characters`;
      if (current > maxChars * 0.9) {
        charCounter.style.color = "var(--accent-red)";
      } else {
        charCounter.style.color = "var(--text-muted)";
      }
    };
    commentBox.addEventListener("input", updateCount);
    updateCount();
  }

  // 5. Client-side Form Validation for Registration
  const registerForm = document.getElementById("registerForm");
  if (registerForm) {
    registerForm.addEventListener("submit", function (e) {
      const pw = registerForm.querySelector("input[name='password']");
      const confirmPw = registerForm.querySelector("input[name='confirm_password']");

      if (pw && confirmPw && pw.value !== confirmPw.value) {
        e.preventDefault();
        alert("Passwords do not match. Please verify.");
        confirmPw.focus();
        return false;
      }

      if (pw && pw.value.length < 8) {
        e.preventDefault();
        alert("Password must be at least 8 characters long.");
        pw.focus();
        return false;
      }
    });
  }
});
