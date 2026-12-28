(() => {
  const viewer = document.querySelector("#viewer");
  if (!viewer?.showModal) return;

  const links = [...document.querySelectorAll(".shots a")];
  const photo = viewer.querySelector("img");
  const counter = viewer.querySelector("span");
  const [previous, next, close] = viewer.querySelectorAll("button");
  let current = 0;

  function show(index) {
    current = (index + links.length) % links.length;
    const link = links[current];
    photo.src = link.href;
    photo.alt = link.querySelector("img").alt;
    counter.textContent = (current + 1) + " / " + links.length;
  }

  links.forEach((link, index) => {
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      show(index);
      viewer.showModal();
    });
  });
  previous.onclick = () => show(current - 1);
  next.onclick = () => show(current + 1);
  close.onclick = () => viewer.close();
  viewer.addEventListener("click", (event) => {
    if (event.target === viewer) viewer.close();
  });
  viewer.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") show(current - 1);
    if (event.key === "ArrowRight") show(current + 1);
  });
})();
