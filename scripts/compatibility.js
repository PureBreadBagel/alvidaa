(() => {
  const explorer = document.querySelector("#explorer");
  const form = explorer.querySelector("form");
  const builds = Array.from(explorer.querySelectorAll(".build"), card => ({
    card,
    search: card.dataset.search.toLowerCase(),
    results: Array.from(card.querySelectorAll("[data-cap]"), el => el.dataset)
  }));
  const fields = form.querySelectorAll("[name]");
  const params = new URLSearchParams(location.search);
  for (const field of fields) {
    field.value = params.get(field.name) || "";
    if (field.selectedIndex === -1) field.selectedIndex = 0;
  }

  function filter() {
    const terms = form.elements.q.value.trim().toLowerCase().split(/\s+/);
    let shown = 0;
    for (const { card, search, results } of builds) {
      const matches = terms.every(term => search.includes(term)) &&
        results.every(({ cap, status }) => {
          const selected = form.elements[cap].value;
          return !selected || selected === status;
        });
      card.hidden = !matches;
      if (matches) shown++;
    }
    form.querySelector("output").textContent = shown + " of " + builds.length + " builds";
    explorer.querySelector("#no-results").hidden = shown !== 0;
    form.querySelector("button").disabled = !Array.from(fields).some(field => field.value);
    if (location.protocol !== "file:") {
      const url = new URL(location.href);
      for (const { name, value } of fields) {
        if (value) url.searchParams.set(name, value);
        else url.searchParams.delete(name);
      }
      history.replaceState(null, "", url);
    }
  }
  form.elements.q.addEventListener("input", filter);
  form.addEventListener("change", filter);
  form.addEventListener("submit", event => event.preventDefault());
  form.addEventListener("reset", () => setTimeout(filter, 0));
  form.hidden = false;
  filter();
})();
