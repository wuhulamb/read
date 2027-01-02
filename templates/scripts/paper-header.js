    (function () {
      var header = document.querySelector(".paper-header");
      if (!header) return;
      function updateOffset() {
        document.documentElement.style.setProperty(
          "--header-offset", header.offsetHeight + 16 + "px"
        );
      }
      var metaToggle = header.querySelector(".meta-toggle");
      var meta = document.getElementById("paper-meta");
      if (metaToggle && meta) {
        metaToggle.addEventListener("click", function () {
          var open = meta.hidden;
          meta.hidden = !open;
          metaToggle.setAttribute("aria-expanded", String(open));
          updateOffset();
        });
      }
      updateOffset();
      window.addEventListener("resize", updateOffset);
      window.addEventListener("load", updateOffset);
    })();
