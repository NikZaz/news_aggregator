"use strict";

// A missing third-party image leaves the local topic artwork visible.
for (const image of document.querySelectorAll(".cover img, .thumbnail img, .article-image")) {
  const hide = () => {
    image.hidden = true;
  };
  image.addEventListener("error", hide);
  if (image.complete && !image.naturalWidth) hide();
}

const active = document.querySelector(".menu a[aria-current]");
if (active) active.parentElement.scrollLeft = Math.max(0, active.offsetLeft - 24);
