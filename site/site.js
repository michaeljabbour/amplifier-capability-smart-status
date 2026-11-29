// Copy buttons. The page reads fully without JavaScript.
document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const source = document.getElementById(button.dataset.copy);
    const status = document.getElementById(button.dataset.status || "");
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      if (status) status.textContent = "Copied.";
    } catch (e) {
      if (status) status.textContent = "Select the text and copy it by hand.";
    }
  });
});
