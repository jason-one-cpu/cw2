(() => {
  function isOverflowing(el) {
    // 对 clamped 元素判断是否溢出（允许 1px 误差）
    return el.scrollHeight > el.clientHeight + 1;
  }

  function updateClampButton(btn, target) {
    // 初始按钮文案
    btn.setAttribute("aria-expanded", "false");
    btn.textContent = btn.dataset.moreLabel || "More";

    // 仅当确实发生溢出时才显示按钮
    // 用 requestAnimationFrame 确保布局计算完成
    requestAnimationFrame(() => {
      btn.hidden = !isOverflowing(target);
    });
  }

  function initClampToggles() {
    const buttons = document.querySelectorAll(".js-toggle-clamp");
    buttons.forEach((btn) => {
      const targetId = btn.dataset.target;
      const target = document.getElementById(targetId);
      if (!target) return;

      updateClampButton(btn, target);

      btn.addEventListener("click", () => {
        const expanded = btn.getAttribute("aria-expanded") === "true";
        const moreLabel = btn.dataset.moreLabel || "More";
        const lessLabel = btn.dataset.lessLabel || "Less";

        if (expanded) {
          target.classList.add("clamp-2");
          target.classList.remove("clamp-off");
          btn.setAttribute("aria-expanded", "false");
          btn.textContent = moreLabel;

          // 重新判断是否还需要按钮（一般仍需要）
          updateClampButton(btn, target);
        } else {
          target.classList.remove("clamp-2");
          target.classList.add("clamp-off");
          btn.setAttribute("aria-expanded", "true");
          btn.textContent = lessLabel;

          // 展开状态下按钮一定需要保留（用于 Less）
          btn.hidden = false;
        }
      });
    });

    // 窗口尺寸变化时重新判断（响应式）
    window.addEventListener("resize", () => {
      buttons.forEach((btn) => {
        const target = document.getElementById(btn.dataset.target);
        if (!target) return;
        // 仅在“收起状态”下需要重新判断是否溢出
        if (btn.getAttribute("aria-expanded") !== "true") {
          updateClampButton(btn, target);
        }
      });
    });
  }

  function updateCounter(field, counterEl) {
    const max =
      parseInt(counterEl.dataset.max || field.getAttribute("maxlength") || "0", 10) || 0;
    const len = (field.value || "").length;

    counterEl.textContent = max ? `${len} / ${max}` : `${len}`;
    if (max && len >= max) counterEl.classList.add("text-danger");
    else counterEl.classList.remove("text-danger");
  }

  function initCounters() {
    const counters = document.querySelectorAll("[data-counter-for], [data-count-for]");
    counters.forEach((counterEl) => {
      const fieldId =
        counterEl.dataset.counterFor || counterEl.getAttribute("data-count-for");
      if (!fieldId) return;

      const field = document.getElementById(fieldId);
      if (!field) return;

      const handler = () => updateCounter(field, counterEl);
      field.addEventListener("input", handler);
      handler();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initClampToggles();
    initCounters();
  });
})();
