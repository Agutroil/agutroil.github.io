const viewer = document.querySelector(".db-main dialog");
const shots = [...document.querySelectorAll(".db-gallery a")];
if (viewer?.showModal) {
  const image = viewer.querySelector("img");
  const caption = viewer.querySelector("span");
  let current = 0;
  function show(index) {
    current = (index + shots.length) % shots.length;
    const shot = shots[current];
    image.src = shot.href;
    image.alt = shot.querySelector("img").alt;
    caption.textContent = (current + 1) + " / " + shots.length + " · " + shot.textContent.trim();
  }
  shots.forEach((shot, index) => shot.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    show(index);
    viewer.showModal();
  }));
  viewer.querySelector("[data-prev]").onclick = () => show(current - 1);
  viewer.querySelector("[data-next]").onclick = () => show(current + 1);
  viewer.querySelector("[data-close]").onclick = () => viewer.close();
  viewer.addEventListener("keydown", event => {
    if (event.key === "ArrowRight") show(current + 1);
    if (event.key === "ArrowLeft") show(current - 1);
  });
}
