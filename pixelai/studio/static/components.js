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
    this.saveBlob(blob, filename);
  },
  saveDataURL(value, filename) {
    const [header, encoded] = value.split(",", 2);
    const bytes = Uint8Array.from(atob(encoded), character => character.charCodeAt(0));
    this.saveBlob(new Blob([bytes], {type: header.slice(5, header.indexOf(";"))}), filename);
  },
  saveBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
};
