const slider = document.querySelector<HTMLInputElement>("#compare-at");
const compare = document.querySelector<HTMLElement>("#compare");
slider?.addEventListener("input", () => compare?.style.setProperty("--at", `${slider.value}%`));
