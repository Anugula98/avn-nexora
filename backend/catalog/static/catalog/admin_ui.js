(function () {
  "use strict";

  const URL_INPUT_NAMES = new Set([
    "image_url",
    "thumbnail_url",
    "logo_url",
    "datasheet_url",
    "user_manual_url",
    "video_url",
    "thumb_url",
    "medium_url",
  ]);

  function enhanceUrlInputs() {
    document.querySelectorAll('input[type="url"], input[type="text"]').forEach((input) => {
      if (!URL_INPUT_NAMES.has(input.name) || input.dataset.avnEnhanced) return;
      input.dataset.avnEnhanced = "1";

      const toolbar = document.createElement("div");
      toolbar.className = "avn-url-toolbar";

      const openBtn = document.createElement("a");
      openBtn.className = "avn-btn";
      openBtn.textContent = "Open ↗";
      openBtn.target = "_blank";
      openBtn.rel = "noopener noreferrer";

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "avn-btn";
      copyBtn.textContent = "Copy URL";

      const clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.className = "avn-btn";
      clearBtn.textContent = "Clear";

      function syncState() {
        const val = (input.value || "").trim();
        const hasVal = /^https?:\/\//i.test(val) || val.startsWith("/");
        openBtn.href = hasVal ? val : "#";
        openBtn.style.pointerEvents = hasVal ? "auto" : "none";
        openBtn.style.opacity = hasVal ? "1" : "0.45";
        copyBtn.disabled = !val;
        clearBtn.disabled = !val;
      }

      copyBtn.addEventListener("click", () => {
        if (!input.value) return;
        navigator.clipboard?.writeText(input.value).then(() => {
          copyBtn.textContent = "Copied!";
          setTimeout(() => {
            copyBtn.textContent = "Copy URL";
          }, 1200);
        });
      });

      clearBtn.addEventListener("click", () => {
        input.value = "";
        input.dispatchEvent(new Event("input", { bubbles: true }));
        syncState();
      });

      input.addEventListener("input", syncState);
      syncState();

      toolbar.appendChild(openBtn);
      toolbar.appendChild(copyBtn);
      toolbar.appendChild(clearBtn);
      input.insertAdjacentElement("afterend", toolbar);
    });
  }

  function updateThumbnailPreview(file) {
    if (!file || !file.type.startsWith("image/")) return;
    const previewWrap = document.querySelector(
      ".field-image_preview_large .readonly, .field-logo_preview_large .readonly"
    );
    if (!previewWrap) return;
    const objectUrl = URL.createObjectURL(file);
    previewWrap.innerHTML =
      '<img src="' +
      objectUrl +
      '" alt="Pending upload preview" style="height:96px;width:96px;object-fit:cover;border-radius:6px;border:2px solid #0891b2;" />';
  }

  function enhanceFileInputs() {
    document
      .querySelectorAll('input[type="file"][name^="upload_"]')
      .forEach((fileInput) => {
        if (fileInput.dataset.avnEnhanced) return;
        fileInput.dataset.avnEnhanced = "1";

        // Unfold app.js expects a text input inside input.parentNode.parentNode.parentNode
        const scope = fileInput.parentNode?.parentNode?.parentNode;
        if (scope && !scope.querySelector('input[type="text"]')) {
          const dummy = document.createElement("input");
          dummy.type = "text";
          dummy.readOnly = true;
          dummy.tabIndex = -1;
          dummy.setAttribute("aria-hidden", "true");
          dummy.style.display = "none";
          scope.appendChild(dummy);
        }

        const pill = document.createElement("div");
        pill.className = "avn-file-pill";

        const chooseBtn = document.createElement("button");
        chooseBtn.type = "button";
        chooseBtn.className = "avn-btn avn-btn-primary";
        chooseBtn.textContent =
          fileInput.name === "upload_image" ? "Select Image" : "Select PDF";

        const status = document.createElement("span");
        status.textContent = "No file selected (auto-uploads on Save)";

        chooseBtn.addEventListener("click", () => fileInput.click());
        fileInput.addEventListener("change", () => {
          const file = fileInput.files && fileInput.files[0];
          if (file) {
            status.textContent = file.name + " (ready to upload on Save)";
            if (fileInput.name === "upload_image") updateThumbnailPreview(file);
          } else {
            status.textContent = "No file selected (auto-uploads on Save)";
          }
        });

        pill.appendChild(chooseBtn);
        pill.appendChild(status);
        fileInput.insertAdjacentElement("afterend", pill);
      });
  }

  function enhancePaginationPerPage() {
    const form = document.getElementById("changelist-form");
    if (!form || document.getElementById("avn-per-page-select")) return;

    const params = new URLSearchParams(window.location.search);
    const cookieMatch = document.cookie.match(/(?:^|;\s*)avn_admin_per_page=([^;]+)/);
    const current = (
      params.get("per_page") ||
      (cookieMatch ? decodeURIComponent(cookieMatch[1]) : "") ||
      "10"
    ).toLowerCase();

    const wrap = document.createElement("div");
    wrap.style.cssText =
      "display:inline-flex;align-items:center;gap:0.5rem;margin-left:auto;font-size:0.75rem;";

    const label = document.createElement("label");
    label.htmlFor = "avn-per-page-select";
    label.textContent = "Rows per page:";
    label.style.fontWeight = "600";

    const select = document.createElement("select");
    select.id = "avn-per-page-select";
    select.className = "avn-btn";
    [
      ["10", "10"],
      ["20", "20"],
      ["40", "40"],
      ["100", "100"],
      ["all", "All"],
    ].forEach(([val, text]) => {
      const opt = document.createElement("option");
      opt.value = val;
      opt.textContent = text;
      if (current === val) opt.selected = true;
      select.appendChild(opt);
    });

    select.addEventListener("change", () => {
      const next = new URLSearchParams(window.location.search);
      next.set("per_page", select.value);
      next.delete("p");
      window.location.assign(window.location.pathname + "?" + next.toString());
    });

    wrap.appendChild(label);
    wrap.appendChild(select);

    const paginator =
      document.querySelector(".paginator") ||
      form.querySelector("#changelist-search") ||
      form;
    if (paginator === form) {
      form.appendChild(wrap);
    } else {
      paginator.appendChild(wrap);
    }
  }

  function init() {
    enhanceUrlInputs();
    enhanceFileInputs();
    enhancePaginationPerPage();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
