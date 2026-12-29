(() => {
  const viewer = document.querySelector("#viewer");
  if (!viewer?.showModal) return;

  const thumbs = [...document.querySelectorAll(".shots button")];
  const photo = viewer.querySelector("img");
  const counter = viewer.querySelector("span");
  const [previous, next, close] = viewer.querySelectorAll("button");
  let current = 0;

  function show(index) {
    current = (index + thumbs.length) % thumbs.length;
    const image = thumbs[current].querySelector("img");
    viewer.setAttribute("aria-labelledby", image.closest(".shots").getAttribute("aria-labelledby"));
    photo.src = image.src;
    photo.alt = image.alt;
    counter.textContent = (current + 1) + " / " + thumbs.length;
  }

  thumbs.forEach((button, index) => {
    button.addEventListener("click", () => {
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
