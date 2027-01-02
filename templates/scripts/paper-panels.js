    (function () {
      var toggles = document.querySelectorAll(".panel-toggle");
      if (!toggles.length) return;
      function setOpen(toggle, panel, open, scroll) {
        panel.hidden = !open;
        toggle.setAttribute("aria-expanded", String(open));
        if (open) {
          try {
            history.replaceState(null, "", "#" + panel.id);
          } catch (err) {}
          if (scroll) panel.scrollIntoView({ behavior: "smooth", block: "start" });
        } else {
          if (location.hash === "#" + panel.id) {
            try {
              history.replaceState(null, "", location.pathname + location.search);
            } catch (err) {}
          }
          toggle.focus();
        }
      }
      toggles.forEach(function (toggle) {
        var panel = document.getElementById(toggle.getAttribute("aria-controls"));
        if (!panel) return;
        toggle.addEventListener("click", function () {
          setOpen(toggle, panel, panel.hidden, true);
        });
        if (location.hash === "#" + panel.id) setOpen(toggle, panel, true, false);
      });
    })();
