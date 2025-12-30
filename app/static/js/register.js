(function () {
  const btn = document.getElementById("reg-btn");
  if (!btn) return;

  const msg = document.getElementById("reg-msg");
  const countEl = document.getElementById("attendee-count");

  const csrfToken =
    document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

  function setMessage(text, ok) {
    if (!msg) return;
    msg.textContent = text;
    msg.className = ok ? "text-success small" : "text-danger small";
  }

  function setButtonState(registered) {
    if (registered) {
      btn.textContent = "Unregister";
      btn.classList.remove("btn-success");
      btn.classList.add("btn-outline-secondary");
    } else {
      btn.textContent = "Register";
      btn.classList.remove("btn-outline-secondary");
      btn.classList.add("btn-success");
    }
  }

  btn.addEventListener("click", async () => {
    const eventId = btn.getAttribute("data-event-id");
    if (!eventId) {
      setMessage("Missing event id.", false);
      return;
    }

    btn.disabled = true;
    setMessage("", true);

    try {
      const resp = await fetch(`/api/events/${eventId}/toggle_registration`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",

          // Send both common CSRF header names for compatibility
          "X-CSRFToken": csrfToken,
          "X-CSRF-Token": csrfToken,
        },
        credentials: "same-origin",
        body: JSON.stringify({}),
      });

      // Try JSON first; if server returns HTML/plain text, handle gracefully
      let data = {};
      try {
        data = await resp.json();
      } catch (_) {
        data = {};
      }

      if (!resp.ok) {
        // More informative messages by status code
        if (resp.status === 401) {
          setMessage("Please login to register.", false);
        } else if (resp.status === 403) {
          setMessage("Forbidden: you do not have permission for this action.", false);
        } else if (resp.status === 400) {
          setMessage(data.message || "Bad request (possibly missing CSRF token).", false);
        } else {
          setMessage(data.message || `Request failed (HTTP ${resp.status}).`, false);
        }
        return;
      }

      if (!data || data.ok !== true) {
        setMessage((data && data.message) || "Request failed.", false);
        return;
      }

      // Update attendee count if provided
      if (typeof data.attendee_count === "number" && countEl) {
        countEl.textContent = String(data.attendee_count);
      }

      // Update button label/style
      setButtonState(Boolean(data.registered));

      setMessage(data.message || "Updated.", true);
    } catch (e) {
      setMessage("Network error. Please try again.", false);
    } finally {
      btn.disabled = false;
    }
  });
})();
