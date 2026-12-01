/* Shared editor components and document actions. */
window.StudioUI = {
  field(name, value) {
    const label = document.createElement("label");
    label.className = "field";
    label.textContent = name;
    const input = document.createElement("input");
    input.value = typeof value === "string" ? value : JSON.stringify(value);
    label.append(input);
    return {label, input};
  },
  saveJSON(value, filename) {
    const blob = new Blob([JSON.stringify(value, null, 2)], {type: "application/json"});
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};
