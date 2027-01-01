(() => {
  const viewer = document.querySelector(".studio-viewer");
  if (!viewer || typeof viewer.showModal !== "function") return;

  const caption = viewer.querySelector("strong");
  const image = viewer.querySelector("img");
  document.querySelectorAll(".studio-gallery a").forEach((link) => {
    link.setAttribute("aria-haspopup", "dialog");
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      image.src = link.href;
      image.alt = link.querySelector("img").alt;
      caption.textContent = link.textContent.trim();
      viewer.showModal();
    });
  });
  viewer.addEventListener("click", (event) => {
    if (event.target === viewer || event.target === image || event.target.closest("button")) {
      viewer.close();
    }
  });
})();
