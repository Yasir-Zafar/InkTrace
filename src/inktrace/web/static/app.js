async function copyWatermarkedText(button) {
  const source = document.getElementById(button.dataset.copyTarget);
  const status = button.nextElementSibling;
  let copied = false;

  try {
    await navigator.clipboard.writeText(source.value);
    copied = true;
  } catch (_error) {
    source.focus();
    source.select();
    copied = document.execCommand("copy");
  }

  status.textContent = copied ? "Copied." : "Copy failed. Select the text and copy it manually.";
}

for (const button of document.querySelectorAll("[data-copy-target]")) {
  button.addEventListener("click", () => copyWatermarkedText(button));
}

for (const toggle of document.querySelectorAll("[data-reveal-toggle]")) {
  toggle.addEventListener("change", () => {
    for (const copy of document.querySelectorAll("[data-revealed-copy]")) {
      copy.hidden = !toggle.checked;
    }
  });
}
