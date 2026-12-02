"use strict";

const field = document.getElementById("topic-search");
const statusLine = document.getElementById("search-status");
const groups = document.querySelectorAll(".topic-group");

function normalize(text) {
  return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase(document.documentElement.lang);
}

function showMatches() {
  const words = normalize(field.value).trim().split(/\s+/).filter(Boolean);
  let total = 0;
  for (const group of groups) {
    let visible = 0;
    for (const topic of group.querySelectorAll("[data-topic]")) {
      const label = normalize(topic.textContent);
      topic.hidden = !words.every(word => label.includes(word));
      if (!topic.hidden) visible += 1;
    }
    group.hidden = visible === 0;
    total += visible;
  }
  statusLine.textContent = !words.length ? "" : total ? `${statusLine.dataset.count} · ${total}` : statusLine.dataset.empty;
}

document.getElementById("search-controls").hidden = false;
field.addEventListener("input", showMatches);
